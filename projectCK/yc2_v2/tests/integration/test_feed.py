"""Exercise the collector with real SQLite, fake network responses and no credentials."""
from __future__ import annotations

import asyncio
import json
import logging
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock
from urllib.parse import urlencode

from yc2_v2.config import load_config
from yc2_v2.crawler import FEED_QUERY, FeedCollector, response_payloads
from yc2_v2.models import CrawlPlan
from yc2_v2.parser import parse_feed_payloads
from yc2_v2.policy import AccessPolicy, AuthenticationRequired, CrawlStopped, RateLimited
from yc2_v2.storage import Store

ROOT = Path(__file__).resolve().parents[2]
GROUP = "322453387859386"
IMAGE = {"uri": "https://scontent.fbcdn.net/test.jpg", "width": 800}


def story(pid):
    return {
        "__typename": "Story", "id": str(pid), "group_id": GROUP,
        "actors": [{"name": "Test"}], "creation_time": 1767225600,
        "comet_sections": {"content": {"story": {
            "message": {"text": "書法同好"},
            "attachments": [{"media": {"__typename": "Photo", "image": IMAGE.copy()}}],
        }}},
    }


def feed(*pids, end="P1"):
    return {"data": {"node": {"id": GROUP, "group_feed": {
        "edges": [{"node": story(x)} for x in pids],
        "page_info": {"has_next_page": bool(end), "end_cursor": end},
    }}}}


def parsed(*pids):
    return parse_feed_payloads([feed(*pids)], GROUP, scoped=True)


def response(cursor, obj):
    data = urlencode({"fb_api_req_friendly_name": FEED_QUERY,
                      "variables": json.dumps({"groupID": GROUP, "cursor": cursor})})
    return SimpleNamespace(
        status=200, headers={}, url="https://www.facebook.com/api/graphql/",
        request=SimpleNamespace(method="POST", url="https://www.facebook.com/api/graphql/",
                                resource_type="fetch", post_data_buffer=data.encode()),
        text=AsyncMock(return_value=obj if isinstance(obj, str) else json.dumps(obj)),
    )


class FeedTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.config = load_config(ROOT / "config.example.toml")
        self.store = Store(self.root / "db.sqlite3", GROUP)
        self.addCleanup(self.store.close)

    def collector(self, budget=10, goal=20):
        return FeedCollector(self.config, self.store, CrawlPlan(1, 0, goal, budget, 1),
                             AccessPolicy(self.store, budget, 1), logging.getLogger("test"))

    def drain(self, *responses, **kw):
        collector = self.collector(**kw)
        for item in responses:
            collector.observe(item)
        try:
            asyncio.run(collector.drain())
        except CrawlStopped:
            pass
        return collector

    def test_partial_page_goal_preserves_cursor(self):
        self.drain(response("start", feed(1, 2)), response("P1", feed(end="P2")), goal=1)
        self.assertEqual(self.store.count, 1)
        self.assertEqual(self.store.cursor(), ("start", False))
        self.drain(response("start", feed(1, 2)), response("P1", feed(3, end="P2")))
        self.assertEqual([p.post_id for p in self.store.posts()], ["1", "2", "3"])

    def test_damaged_first_page_does_not_advance(self):
        broken = json.dumps(feed(1)) + '\n{"data":'
        self.drain(response("start", broken), response("P1", feed(2, end="P2")))
        self.assertEqual(self.store.cursor(), ("", False))

    def test_budget_applies_to_queued_pages(self):
        fc = self.drain(response("start", feed(1)), response("P1", feed(2, end="P2")), budget=1)
        self.assertEqual(fc.policy.pages, 1)
        self.assertEqual(self.store.cursor(), ("P1", False))

    def test_queued_rate_error_takes_priority_over_auto_session(self):
        fc = self.collector(budget=1)
        fc.observe(response("start", feed(1)))
        fc.observe(response("P1", {"errors": [{"code": 1675004}]}))
        with self.assertRaises(RateLimited):
            asyncio.run(fc.drain())
        self.assertEqual(self.store.count, 1)
        self.assertEqual(self.store.cursor(), ("P1", False))
        self.assertGreater(self.store.status()["cooldown_until"], 0)

    def test_end_of_feed_survives_late_response(self):
        self.drain(response("start", feed(1)), response("P1", feed(2, end="")),
                   response("start", feed(1)))
        self.assertTrue(self.store.cursor()[1])

    def test_comments_cannot_end_feed(self):
        part = {"path": ["node", "group_feed", "edges", 0, "node", "feedback", "comments"],
                "data": {"page_info": {"has_next_page": False}}}
        self.drain(response("start", part))
        self.assertEqual(self.store.cursor(), ("", False))

    def test_reject_mismatched_data_group(self):
        parent = feed(1)["data"]["node"]
        parent["id"] = "999"
        del parent["group_feed"]["edges"][0]["node"]["group_id"]
        self.drain(response("start", {"data": {"group": parent}}))
        self.assertEqual(self.store.count, 0)
        self.assertEqual(self.store.cursor(), ("", False))

    def test_unscoped_request_cannot_skip_the_first_page(self):
        item = response("P1", feed(2, end="P2"))
        item.request.post_data_buffer = urlencode({
            "fb_api_req_friendly_name": FEED_QUERY, "variables": json.dumps({"cursor": "P1"}),
        }).encode()
        self.drain(item, response("start", feed(1)))
        self.assertEqual(self.store.count, 0)
        self.assertEqual(self.store.cursor(), ("", False))

    def test_nested_rate_error_prevents_commit(self):
        obj = feed(1)
        obj["incremental"] = [{"path": ["node", "group_feed", "edges", 0],
                               "errors": [{"code": 1675004}]}]
        self.drain(response("start", obj))
        self.assertEqual(self.store.count, 0)
        self.assertGreater(self.store.status()["cooldown_until"], 0)

    def test_group_navigation_honors_retry_after(self):
        ctx = AsyncMock()
        page = MagicMock()
        ctx.new_page.return_value = page
        page.route = AsyncMock()
        page.goto = AsyncMock(return_value=SimpleNamespace(
            status=429, headers={"retry-after": "120"}))
        page.close = AsyncMock()
        with self.assertRaises(RateLimited):
            asyncio.run(self.collector().run(ctx))
        self.assertGreater(self.store.status()["cooldown_until"], 0)

    def test_guard_checks_both_origin_and_exact_group(self):
        page = MagicMock()
        page.locator.return_value.first.is_visible = AsyncMock(return_value=False)
        fc = self.collector()
        bad = []
        for url in (f"https://outside.invalid/groups/{GROUP}/",
                    f"https://www.facebook.com/groups/{GROUP}99/"):
            page.url = url
            try:
                asyncio.run(fc.guard(page))
            except CrawlStopped:
                continue
            bad.append(url)
        self.assertEqual(bad, [])

    def test_checkpoint_redirect_while_waiting_prevents_auto_restart(self):
        ctx = AsyncMock()
        page = MagicMock(url=self.config.group_url)
        page.locator.return_value.first.is_visible = AsyncMock(return_value=False)
        ctx.new_page.return_value = page
        page.route = AsyncMock()
        page.goto = AsyncMock(return_value=SimpleNamespace(status=200, headers={}))
        page.close = AsyncMock()
        fc = self.collector(budget=1)

        async def redirect(_):
            fc.observe(response("start", feed(1)))
            page.url = "https://www.facebook.com/checkpoint/"

        page.wait_for_timeout = redirect
        with self.assertRaises(AuthenticationRequired):
            asyncio.run(fc.run(ctx))
        self.assertEqual(self.store.count, 0)
        page.close.assert_awaited_once()

    def test_saved_cursor_stays_on_expected_origin(self):
        self.store.commit_page(parsed(1))
        request = response("start", {}).request
        request.url = "https://outside.invalid/api/graphql/"
        request.resource_type = "fetch"
        route = SimpleNamespace(request=request, fallback=AsyncMock(), abort=AsyncMock())
        asyncio.run(self.collector().route(route))
        self.assertFalse(any("post_data" in call.kwargs for call in route.fallback.call_args_list))

    def test_post_id_is_recognized_without_id(self):
        obj = feed(1)
        node = obj["data"]["node"]["group_feed"]["edges"][0]["node"]
        node["post_id"] = node.pop("id")
        self.drain(response("start", obj))
        self.assertEqual(self.store.count, 1)

    def test_unicode_separator_is_valid_json_text(self):
        obj = feed(1)
        node = obj["data"]["node"]["group_feed"]["edges"][0]["node"]
        node["comet_sections"]["content"]["story"]["message"]["text"] = "書法\u2028同好"
        text = json.dumps(obj, ensure_ascii=False)
        self.assertEqual(response_payloads(text), ([obj], False))

    def test_bad_or_repeated_cursor_cannot_move_checkpoint(self):
        self.drain(response("start", feed(1)), response("P1", feed(2, end="P1")))
        self.assertEqual(self.store.count, 1)
        self.assertEqual(self.store.cursor(), ("P1", False))
        self.drain(response("P3", feed(3, end="P4")))
        self.assertEqual(self.store.cursor(), ("P1", False))

    def test_first_request_pins_cursor_before_any_response(self):
        fc = self.collector()
        first = response("start", feed(1))
        route = SimpleNamespace(request=first.request, fallback=AsyncMock())
        asyncio.run(fc.route(route))
        fc.observe(response("P1", feed(2, end="P2")))
        fc.observe(first)
        with self.assertRaises(CrawlStopped):
            asyncio.run(fc.drain())
        self.assertEqual(self.store.count, 0)
        self.assertEqual(self.store.cursor(), ("", False))

    def test_http_failure_with_parseable_body_does_not_commit(self):
        item = response("start", feed(1))
        item.status = 500
        self.drain(item)
        self.assertEqual(self.store.count, 0)
        self.assertEqual(self.store.cursor(), ("", False))

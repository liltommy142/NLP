"""Offline checks for the bounded group search worker."""
import json
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock
from urllib.parse import parse_qs, urlencode, urlsplit

from yc2_v2.policy import AccessPolicy, AuthenticationRequired, RateLimited
from yc2_v2.search import search_group

GROUP = "322453387859386"
QUERY = "行書 & 書法"


def story(pid, width=800, **fields):
    return {
        "__typename": "Story", "post_id": str(pid), "group_id": GROUP,
        "actors": [{"name": "Test"}], "creation_time": 1767225600,
        "message": {"text": "書法同好"}, "attachments": [{"media": {
            "__typename": "Photo", "image": {"width": width, "uri": "https://scontent.fbcdn.net/test.jpg"},
        }}], **fields,
    }


def results(*nodes):
    return {"data": {"serpResponse": {"results": {"edges": [{"node": n} for n in nodes]}}}}


def response(payload, query=QUERY, name="SearchCometResultsPaginatedResultsQuery"):
    body = urlencode({"fb_api_req_friendly_name": name, "variables": json.dumps({"args": {"text": query}})})
    return SimpleNamespace(
        url="https://www.facebook.com/api/graphql/", status=200, headers={},
        request=SimpleNamespace(method="POST", post_data_buffer=body.encode()),
        text=AsyncMock(return_value="for (;;);" + json.dumps(payload)),
    )


class SearchTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.config = SimpleNamespace(group_id=GROUP, group_url=f"https://www.facebook.com/groups/{GROUP}/",
                                      crawl=SimpleNamespace(max_idle_scrolls=10))
        self.policy = AccessPolicy(Mock(), 100, 30)
        self.page = Mock()
        self.nav = SimpleNamespace(status=200, headers={})
        self.responses = []
        self.scripts = []

        def goto(url, **kwargs):
            self.page.url = url
            for res in self.responses:
                self.page.on.call_args.args[1](res)
            return self.nav

        self.page.goto = AsyncMock(side_effect=goto)
        self.page.keyboard.press = AsyncMock()
        self.page.wait_for_timeout = AsyncMock()
        locator = self.page.locator.return_value
        locator.first.is_visible = AsyncMock(return_value=False)
        locator.all_text_contents = AsyncMock(return_value=self.scripts)
        self.pace = AsyncMock()
        self.save = Mock(return_value=True)

    async def search(self):
        try:
            return await search_group(self.page, self.config, self.policy, QUERY, pace=self.pace, on_page=self.save)
        finally:
            self.page.remove_listener.assert_called_once_with("response", self.page.on.call_args.args[1])
            self.page.close.assert_not_called()

    async def test_explicit_group_photo_and_only_direct_search_results(self):
        payload = results(
            story(1), story(2, width=400), story(3, group_id=None), story(4, group_id="42"),
            story(5, id="999"), story(6, width=1, shared_story=story(7)),
            {"__typename": "Comment", "story": story(8)}, {"recommended": story(9)},
            {"relay_rendering_strategy": {"view_model": {"story": story(10)}}},
        )
        self.scripts += ["broken", json.dumps({"require": [[{"__bbox": {"result": payload}}]]})]
        self.responses += [response(results(story(1))), response(results(story(11)), query="stale"),
                           response(results(story(12)), name="NotificationsQuery")]
        self.save.return_value = False
        self.assertEqual(await self.search(), 4)
        self.assertEqual([p.post_id for p in self.save.call_args.args[0]], ["1", "2", "6", "10"])
        self.assertEqual(parse_qs(urlsplit(self.page.url).query), {"q": [QUERY]})
        self.pace.assert_awaited_once()
        self.page.keyboard.press.assert_not_awaited()

    async def test_scroll_continuation_dedup_and_bounds(self):
        self.responses.append(response(results(story(1))))
        streamed = {"incremental": [{"path": ["results", "edges", 1], "items": [{"node": story(2)}]}]}
        self.page.keyboard.press.side_effect = lambda key: self.page.on.call_args.args[1](response(streamed))
        self.assertEqual(await self.search(), 2)
        self.assertEqual([call.args[0][0].post_id for call in self.save.call_args_list], ["1", "2"])
        self.assertEqual(self.page.keyboard.press.await_count, 5)
        self.assertEqual(self.pace.await_count, 6)

    async def test_unknown_layout_inconclusive(self):
        self.config.crawl.max_idle_scrolls = 1
        self.scripts.append(json.dumps({"data": {"feed": {"edges": [{"node": story(1)}]}}}))
        self.assertEqual(await self.search(), 0)
        self.assertEqual(self.pace.await_count, 2)
        self.save.assert_not_called()

    async def test_partial_json_cannot_add_posts(self):
        res = response(results(story(1)))
        res.text.return_value += "\n{"
        self.responses.append(res)
        self.assertEqual(await self.search(), 0)
        self.save.assert_not_called()

    async def test_login_wall(self):
        self.page.locator.return_value.first.is_visible.return_value = True
        with self.assertRaises(AuthenticationRequired):
            await self.search()
        self.page.keyboard.press.assert_not_awaited()

    async def test_http_cooldown(self):
        self.nav.status = 429
        with self.assertRaises(RateLimited):
            await self.search()
        self.policy.store.set_cooldown.assert_called_once()

    async def test_graphql_cooldown(self):
        self.responses.append(response({"errors": [{"code": 1675004}]}))
        with self.assertRaises(RateLimited):
            await self.search()
        self.policy.store.set_cooldown.assert_called_once()
        self.page.keyboard.press.assert_not_awaited()

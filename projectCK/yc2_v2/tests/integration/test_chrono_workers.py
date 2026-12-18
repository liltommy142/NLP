"""End-to-end scheduling and sorting checks with a temporary store and simulated tabs."""

import asyncio
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from dataclasses import replace
from io import StringIO
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch
from urllib.parse import urlencode

from yc2_v2 import cli
from yc2_v2.config import load_config
from yc2_v2.crawler import FEED_QUERY, FeedCollector, request_variables
from yc2_v2.legacy import import_archives
from yc2_v2.metrics import Discovery, discovery_stats
from yc2_v2.models import CrawlPlan
from yc2_v2.policy import AccessPolicy, CrawlStopped, PageBudgetExhausted, RateLimited
from yc2_v2.storage import Store
from yc2_v2.workers import Options, Pair, commit_review

from .test_feed import GROUP, ROOT, feed, response
from .test_legacy import page, post, write


STREAM = "feed_chronological"


def ordered(cursor, obj, order="CHRONOLOGICAL"):
    item = response(cursor, obj)
    item.request.post_data_buffer = urlencode({
        "fb_api_req_friendly_name": FEED_QUERY,
        "variables": json.dumps({"groupID": GROUP, "cursor": cursor, "sortingSetting": order}),
    }).encode()
    return item


class ChronoWorkers(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.path = root / "config.toml"
        self.path.write_bytes((ROOT / "config.example.toml").read_bytes())
        config = load_config(self.path)
        self.config = replace(config, crawl=replace(config.crawl, page_pause_seconds=.001))
        self.db = self.enterContext(Store(config.paths.database, GROUP))
        self.db.commit_page(page(post(1), cursor="old"))
        self.options = Options(1, 0, ("行書",), False, feed_pages=1)
        self.events = []
        self.tabs = []
        self.context = Mock(new_page=AsyncMock(side_effect=self.tab))
        self.search = self.enterContext(patch("yc2_v2.workers.search_group", return_value=0))

    def tab(self):
        tab = Mock()
        self.tabs.append(tab)
        tab.close = AsyncMock()
        tab.route = AsyncMock()
        tab.unroute = AsyncMock()
        tab.wait_for_timeout = AsyncMock()
        tab.locator.return_value.first.is_visible = AsyncMock(return_value=False)
        tab.locator.return_value.all_text_contents = AsyncMock(return_value=[])

        async def goto(url, **kwargs):
            self.assertEqual(url, self.config.group_url + "?sorting_setting=CHRONOLOGICAL")
            tab.url = url
            tab.on.call_args.args[1](self.events.pop(0))
            return SimpleNamespace(status=200, headers={})

        tab.goto = AsyncMock(side_effect=goto)
        return tab

    def run_batch(self):
        self.pair = Pair(self.config, self.db, self.options, Mock())
        return asyncio.run(self.pair.run(self.context))

    def collector(self):
        return FeedCollector(self.config, self.db, CrawlPlan(0, 1, 4, 1, 5, STREAM),
                             AccessPolicy(self.db, 1, 5), Mock())

    def test_new_ids_prefer_feed_then_resume_and_fall_back_on_known(self):
        self.events = [response("head", feed(2)), ordered("P1", feed(2, end="P2"))]
        self.assertEqual(self.run_batch(), "batch finished")
        self.search.assert_not_awaited()
        self.assertEqual(self.db.cursor(STREAM), ("P1", False))
        self.assertEqual(self.run_batch(), "batch finished")
        self.search.assert_awaited_once()
        self.tabs[-1].unroute.assert_awaited_once()
        self.assertIs(self.tabs[-1], self.search.await_args.args[0])
        self.assertEqual(self.db.cursor(STREAM), ("P2", False))
        self.assertEqual(self.db.cursor(), ("old", False))
        stats = discovery_stats(self.db)
        self.assertEqual(stats[STREAM]["known_percent"], 50)
        self.assertEqual(stats[STREAM]["new_posts"], 1)
        self.assertIsNone(stats["search"]["known_percent"])

    def test_end_of_history_uses_keywords_without_reopening_feed(self):
        self.db.commit_page(replace(page(post(1)), ended=True, next_cursor=""), source=STREAM)
        self.run_batch()
        self.tabs[0].goto.assert_not_awaited()
        self.search.assert_awaited_once()
        self.assertEqual(self.db.cursor(), ("old", False))

    def test_no_fallback_on_bad_sort_or_broken_page(self):
        for item in (ordered("head", feed(2), "RECENT_ACTIVITY"), response("head", "{")):
            self.events = [item]
            with self.assertRaises(CrawlStopped):
                self.run_batch()
            self.assertEqual(self.db.cursor(STREAM), ("", False))
            self.assertEqual(self.db.count, 1)
        self.search.assert_not_awaited()

    def test_limit_cancels_without_switching_to_search(self):
        self.events = [ordered("head", {"errors": [{"code": 1675004}]})]
        with self.assertRaises(RateLimited):
            self.run_batch()
        self.search.assert_not_awaited()
        with self.assertRaisesRegex(ValueError, "cooldown"):
            self.db.check_cooldown()
        self.assertEqual(self.db.cursor(), ("old", False))

    def test_cursor_is_only_reused_for_matching_order(self):
        self.db.commit_page(page(post(2), cursor="history"), source=STREAM)
        for order in (None, "RECENT_ACTIVITY", "CHRONOLOGICAL"):
            route = SimpleNamespace(request=ordered("head", {}, order).request, fallback=AsyncMock())
            asyncio.run(self.collector().route(route))
            args = route.fallback.await_args.kwargs
            if order != "CHRONOLOGICAL":
                self.assertEqual(args, {})
            else:
                variables = request_variables(args["post_data"])
                self.assertEqual(variables["cursor"], "history")
                self.assertEqual(variables["sortingSetting"], order)

    def test_explicit_changed_or_missing_sort_stops_before_commit(self):
        collector = self.collector()
        tab = self.tab()
        tab.url = self.config.group_url + "?sorting_setting=TOP_POSTS"
        with self.assertRaisesRegex(CrawlStopped, "order"):
            asyncio.run(collector.guard(tab))
        tab.url = self.config.group_url
        asyncio.run(collector.guard(tab))
        collector.observe(response("head", feed(7)))
        with self.assertRaisesRegex(CrawlStopped, "order"):
            asyncio.run(collector.drain())
        self.assertEqual(self.db.count, 1)

    def test_simultaneous_url_and_feed_share_goal_and_avoid_duplicate_promotion(self):
        import_archives(self.db, [write(self.path.parent / "old.jsonl", post(2), post(3))])
        self.config = replace(self.config, target_posts=3)
        self.options = replace(self.options, urls=1)
        entered = asyncio.Event()
        item = ordered("head", feed(4, 5))

        async def receive():
            await entered.wait()
            return json.dumps(feed(4, 5))

        async def verify(tab, config, policy, candidate):
            entered.set()
            return post(candidate.post_id)

        item.text = receive
        self.events = [item]
        with patch("yc2_v2.workers.verify_url", verify):
            self.assertEqual(self.run_batch(), "target reached")
        self.assertEqual(self.db.count, 3)
        self.assertEqual(self.db.legacy_status()["recovered"], 1)
        self.assertEqual(self.db.cursor(STREAM), ("head", False))
        self.assertEqual(self.db.cursor(), ("old", False))
        self.assertEqual(len(self.tabs), 2)
        self.assertEqual(self.pair.stats["new_posts"], 1)
        self.assertEqual(self.pair.stats["recovered"], 1)

    def test_feed_wins_race_with_late_url_result(self):
        import_archives(self.db, [write(self.path.parent / "old.jsonl", post(2))])
        self.db.commit_page(page(post(2)), source=STREAM)
        for evidence in (None, post(2)):
            self.assertEqual(commit_review(self.db, "legacy_pending", post(2), evidence), "already_processed")
        self.assertEqual(self.db.db.execute("SELECT count(*) FROM worker_retry").fetchone()[0], 0)
        self.assertEqual(self.db.legacy_status()["recovered"], 1)

    def test_stale_caption_cannot_gain_photo_proof(self):
        old = replace(post(3), photo_width=None, photo_format=None)
        self.db.commit_page(page(old))
        result = self.db.commit_page(page(post(3, caption="春風又綠")), source=STREAM)
        self.assertEqual(result.photo_backfilled, 0)
        self.assertEqual(self.db.status()["review_queue"]["v2_unverified"], 1)
        result = self.db.commit_page(page(post(3)), source=STREAM)
        self.assertEqual(result.photo_backfilled, 1)
        self.assertEqual(self.db.status()["review_queue"]["v2_unverified"], 0)

    def test_weighted_stats_and_cli_modes(self):
        def command(*args):
            return cli.execute(cli.parser().parse_args(["--config", str(self.path), *args]))

        self.enterContext(patch.object(cli, "configure_logging"))
        Discovery(new_posts=1, known_ids=3).record(self.db, Mock(), STREAM, 5)
        Discovery(new_posts=3, known_ids=1).record(self.db, Mock(), STREAM, 75)
        with redirect_stdout(StringIO()) as out:
            command("stats")
        stats = json.loads(out.getvalue())[STREAM]
        self.assertEqual((stats["new_posts_per_hour"], stats["known_percent"]), (180.0, 50.0))
        with patch.object(cli, "run_workers", return_value="ok") as pair, redirect_stdout(StringIO()):
            command("workers")
            self.assertEqual(pair.await_args.args[2].feed_pages, 5)
            command("workers", "--searches", "1")
            self.assertEqual(pair.await_args.args[2].feed_pages, 0)
            command("workers", "--feed-pages", "2", "--urls", "0", "--searches", "0")
            self.assertEqual(pair.await_args.args[2].feed_pages, 2)
            for amount in ("6", "-1"):
                with self.assertRaises(ValueError):
                    command("workers", "--feed-pages", amount)

    def test_auto_boundaries_use_chronological_cursor_and_keep_last_order(self):
        def command(*args):
            return cli.execute(cli.parser().parse_args(["--config", str(self.path), *args]))

        self.enterContext(patch.object(cli, "configure_logging"))
        seen = []

        async def run(config, store, plan, *args, **kwargs):
            seen.append((plan.stream, store.cursor(plan.stream)[0], plan.goal))
            store.commit_page(page(post(store.count + 1), cursor=f"C{store.count}"), source=plan.stream)
            raise PageBudgetExhausted("test boundary")

        with patch.object(cli, "run_collection", run), redirect_stdout(StringIO()):
            self.assertEqual(command("run", "--limit", "3"), 2)
            self.assertEqual(command("resume", "--auto"), 0)
        self.assertEqual(seen, [(STREAM, "", 4), (STREAM, "C1", 4), (STREAM, "C2", 4)])
        self.assertEqual(self.db.cursor(), ("old", False))
        self.assertEqual(self.db.status()["last_session"]["stream"], STREAM)

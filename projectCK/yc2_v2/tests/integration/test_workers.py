"""Exercise both workers against a real SQLite store and a simulated browser."""
import asyncio
import json
import tempfile
import time
import unittest
from contextlib import redirect_stdout
from dataclasses import replace
from io import StringIO
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

from yc2_v2 import cli
from yc2_v2.checkpoint import WriterLock
from yc2_v2.config import load_config
from yc2_v2.legacy import import_archives
from yc2_v2.models import SessionState
from yc2_v2.policy import AuthenticationRequired, CrawlStopped, RateLimited
from yc2_v2.storage import Store
from yc2_v2.workers import Options, Pair, commit_new, commit_review, next_keyword, next_review
from .test_legacy import GROUP, OTHER, page, post, write


class WorkersTests(unittest.TestCase):
    def setUp(self):
        folder = self.enterContext(tempfile.TemporaryDirectory())
        self.path = Path(folder) / "yc2_v2" / "config.toml"
        self.path.parent.mkdir()
        self.path.write_bytes((Path(__file__).resolve().parents[2] / "config.example.toml").read_bytes())
        config = load_config(self.path)
        self.config = replace(config, crawl=replace(config.crawl, page_pause_seconds=0.001))
        self.store = self.enterContext(Store(config.paths.database, GROUP))
        self.store.commit_page(page(replace(post(1), photo_width=None, photo_format=None)))
        self.archive = write(self.path.parent / "archives" / "merged_posts.jsonl",
                             post(1), post(2), post(3), post(4, OTHER))
        import_archives(self.store, [self.archive])
        plan = self.store.start_session(200000, 100, 30)
        self.store.finish_session(plan.session_id, SessionState.STOPPED, "Interrupted")
        self.session = self.store.status()["last_session"]
        self.options = Options(1, 1, ("行書", "草書", "隸書", "楷書"), False)
        self.context = Mock()
        self.pages = []

        def new_page():
            tab = Mock(close=AsyncMock())
            self.pages.append(tab)
            return tab

        self.context.new_page = AsyncMock(side_effect=new_page)

    def pair(self):
        return Pair(self.config, self.store, self.options, Mock())

    def run_pair(self, pair):
        async def main():
            return await asyncio.wait_for(pair.run(self.context), timeout=3)
        return asyncio.run(main())

    def test_queues_survive_reopen_and_preserve_feed(self):
        self.assertEqual(self.store.status()["review_queue"], {
            "v2_unverified": 1, "pending_photo_check": 2, "trusted_without_photo": 0,
            "deferred": 0, "ready": 3})
        pool, old = next_review(self.store)
        self.assertEqual(pool, "posts")
        self.assertEqual(commit_review(self.store, pool, old, post(1)), "photo_backfilled")
        self.assertEqual(self.store.count, 1)
        pool, legacy = next_review(self.store)
        self.assertEqual(pool, "legacy_pending")
        self.assertEqual(commit_review(self.store, pool, legacy, None), "inconclusive")
        with Store(self.config.paths.database, GROUP) as db:
            self.assertEqual(db.status()["review_queue"]["deferred"], 1)
            _, another = next_review(db)
            self.assertNotEqual(legacy.post_id, another.post_id)
            self.assertEqual(commit_review(db, pool, another, post(another.post_id)), "recovered")
            self.assertIsNone(next_review(db))
            with patch("yc2_v2.workers.time.time", return_value=time.time() + 86410):
                self.assertEqual(next_review(db), (pool, legacy))
            self.assertEqual(db.status()["last_session"], self.session)
            self.assertEqual(db.cursor(), ("p1", False))
            self.assertEqual(db.count, 2)
            self.assertEqual(db.status()["unique_known_ids"], 3)
            self.assertEqual(db.legacy_status()["recovered"], 1)

    def test_search_checks_both_stores_and_target(self):
        self.assertEqual(commit_new(self.store, (post(1), post(2), post(2), post(5), post(5), post(6)), 2),
                         (1, 4))
        status = self.store.status()
        self.assertEqual((status["complete_posts"], status["unique_known_ids"]), (2, 4))
        self.assertEqual(status["review_queue"]["v2_unverified"], 1)
        self.assertEqual(status["legacy"]["recovered"], 0)
        self.assertEqual(self.store.cursor(), ("p1", False))

    def test_invalid_evidence_never_promotes(self):
        pool, old = next_review(self.store)
        for bad in (post(1, OTHER), replace(post(1), photo_width=0), old, post(1, caption="字帖書法"), post(2)):
            with self.assertRaises(ValueError):
                commit_review(self.store, pool, old, bad)
        for bad in (post(8, OTHER), replace(post(8), photo_width=0), old):
            with self.assertRaises(ValueError):
                commit_new(self.store, (post(7), bad), 99)
        self.assertEqual(self.store.status()["review_queue"]["ready"], 3)
        self.assertEqual(self.store.count, 1)

    def test_feed_and_keyword_search_run_in_distinct_contexts_and_share_ids(self):
        self.options = replace(self.options, urls=0, feed_pages=1, mode="new")
        pair = self.pair()
        search_page = Mock(close=AsyncMock())
        search_context = Mock(new_page=AsyncMock(return_value=search_page))

        async def run():
            feed_ready = asyncio.Event()
            search_ready = asyncio.Event()
            feed_committed = asyncio.Event()

            async def feed(tab):
                self.assertIs(tab, self.pages[0])
                feed_ready.set()
                await search_ready.wait()
                self.store.commit_page(page(post(5)), source="feed_chronological")
                pair.stats["feed_pages"] += 1
                feed_committed.set()

            async def search(tab):
                self.assertIs(tab, search_page)
                search_ready.set()
                await feed_ready.wait()
                await feed_committed.wait()
                self.assertEqual(commit_new(self.store, (post(5), post(6)), 99), (1, 1))
                pair.stats["searches"] += 1

            with patch.object(pair, "chronological", side_effect=feed), patch.object(
                pair, "search_batch", side_effect=search,
            ):
                return await asyncio.wait_for(pair.run(self.context, search_context), timeout=3)

        self.assertEqual(asyncio.run(run()), "batch finished")
        self.assertEqual({p.post_id for p in self.store.posts()}, {"1", "5", "6"})
        search_context.on.assert_called_once_with("response", pair.inspect)
        search_context.remove_listener.assert_called_once_with("response", pair.inspect)
        search_page.close.assert_awaited_once()

    def test_simultaneous_tabs_and_fixed_goal(self):
        entered, reviewed = asyncio.Event(), asyncio.Event()

        async def search(tab, config, policy, keyword, *, pace, on_page):
            await pace()
            self.assertIs(tab, self.pages[0])
            entered.set()
            await reviewed.wait()
            self.assertFalse(on_page((post(5), post(2), post(6))))
            return 3

        async def check(tab, config, policy, candidate):
            self.assertIs(tab, self.pages[1])
            await entered.wait()
            reviewed.set()
            return post(candidate.post_id)

        self.config = replace(self.config, target_posts=2)
        pair = self.pair()
        with patch("yc2_v2.workers.search_group", search), patch("yc2_v2.workers.verify_url", check):
            self.assertEqual(self.run_pair(pair), "target reached")
        self.assertEqual(self.store.count, 2)
        self.assertEqual((pair.stats["new_posts"], pair.stats["photo_backfilled"]), (1, 1))
        self.assertEqual(self.store.status()["last_session"], self.session)
        self.assertEqual(next_keyword(self.store, self.options.keywords), "草書")
        for tab in self.pages:
            tab.close.assert_awaited_once()

    def test_stop_cancels_other_tab_and_saves_earlier_commit(self):
        entered, cancelled = asyncio.Event(), asyncio.Event()

        async def search(*args, on_page, **kwargs):
            on_page((post(9),))
            entered.set()
            try:
                await asyncio.Event().wait()
            finally:
                cancelled.set()

        async def check(tab, config, policy, candidate):
            await entered.wait()
            policy.inspect_payload({"errors": [{"code": 1675004}]})

        with patch("yc2_v2.workers.search_group", search), patch("yc2_v2.workers.verify_url", check):
            with self.assertRaises(RateLimited):
                self.run_pair(self.pair())
        self.assertTrue(cancelled.is_set())
        self.assertEqual(self.store.count, 2)
        self.assertEqual(self.store.status()["review_queue"]["ready"], 3)
        self.assertEqual(next_keyword(self.store, self.options.keywords), "行書")
        with self.assertRaisesRegex(ValueError, "cooldown"):
            self.store.check_cooldown()
        self.assertEqual(self.store.cursor(), ("p1", False))

    def test_login_interrupts_hung_navigation(self):
        async def check(*args):
            self.context.on.call_args.args[1](SimpleNamespace(
                url="https://www.facebook.com/login/", status=200,
                request=SimpleNamespace(resource_type="document")))
            await asyncio.Event().wait()

        self.options = replace(self.options, searches=0, auto=True)
        with patch("yc2_v2.workers.verify_url", check):
            with self.assertRaises(AuthenticationRequired):
                self.run_pair(self.pair())
        self.assertEqual(len(self.pages), 1)
        self.assertEqual(self.store.status()["review_queue"]["ready"], 3)
        self.context.remove_listener.assert_called_once()

    def test_auto_stops_on_three_idle_batches_then_no_keywords(self):
        self.options = replace(self.options, urls=0, auto=True)
        with patch("yc2_v2.workers.search_group", return_value=0) as search:
            with self.assertRaisesRegex(CrawlStopped, "3 batches"):
                self.run_pair(self.pair())
            self.assertEqual(search.await_count, 3)
            self.assertEqual(self.run_pair(self.pair()), "no eligible work")
            self.assertEqual(search.await_count, 4)
        self.assertIsNone(next_keyword(self.store, self.options.keywords))

    def test_http_limit_on_either_tab_blocks_restart(self):
        async def search(*args, **kwargs):
            self.context.on.call_args.args[1](SimpleNamespace(
                url="https://www.facebook.com/api/graphql/", status=429,
                headers={"retry-after": "90"}, request=SimpleNamespace(resource_type="xhr")))
            await asyncio.Event().wait()

        before = time.time()
        self.options = replace(self.options, auto=True)
        with patch("yc2_v2.workers.search_group", search), patch("yc2_v2.workers.verify_url") as check:
            with self.assertRaises(RateLimited):
                self.run_pair(self.pair())
            check.assert_not_awaited()
        self.assertGreaterEqual(self.store.status()["cooldown_until"], before + 90)
        with Store(self.config.paths.database, GROUP) as db:
            with self.assertRaisesRegex(ValueError, "cooldown"):
                db.check_cooldown()
        self.assertEqual(self.store.status()["last_session"], self.session)

    def test_time_limit_stops_both_tabs(self):
        async def stall(*args, **kwargs):
            await asyncio.Event().wait()

        self.config = replace(self.config, crawl=replace(self.config.crawl, max_minutes_per_run=0.001))
        with patch("yc2_v2.workers.search_group", stall), patch("yc2_v2.workers.verify_url", stall):
            with self.assertRaisesRegex(CrawlStopped, "[Tt]ime budget"):
                self.run_pair(self.pair())
        self.assertEqual(self.store.status()["review_queue"]["ready"], 3)
        for tab in self.pages:
            tab.close.assert_awaited_once()

    def test_cli_caps_batches_and_shares_single_writer(self):
        def command(*args):
            return cli.execute(cli.parser().parse_args(["--config", str(self.path), "workers", *args]))

        with patch("yc2_v2.cli.configure_logging"), patch("yc2_v2.cli.run_workers", return_value="batch finished") as run:
            for args in (("--urls", "-1"), ("--searches", "0", "--urls", "0"), ("--urls", "6"), ("--keyword", "")):
                with self.assertRaises(ValueError):
                    command(*args)
            with WriterLock(self.config.paths.session), self.assertRaisesRegex(ValueError, "writer"):
                command()
            run.assert_not_awaited()
            with redirect_stdout(StringIO()) as buf:
                self.assertEqual(command("--keyword", "行書", "--show"), 0)
            self.assertEqual(json.loads(buf.getvalue())["workers_result"], "batch finished")
            self.assertEqual(run.await_args.args[2], Options(1, 5, ("行書",), False))
            self.assertTrue(run.await_args.kwargs["show"])

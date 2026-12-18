"""Workers with linked, prefetched pages, real SQLite and no network."""

import asyncio
import json
import logging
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
from yc2_v2.config import load_config
from yc2_v2.console import ConsoleFormatter
from yc2_v2.crawler import MAX_FEED_QUEUE, cursor_tag
from yc2_v2.legacy import import_archives
from yc2_v2.policy import CrawlStopped, RateLimited
from yc2_v2.storage import Store
from yc2_v2.workers import Options, Pair

from .test_chrono_workers import STREAM, ordered
from .test_feed import GROUP, ROOT, feed
from .test_legacy import page, post, write


class FlowTests(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.path = root / "config.toml"
        self.path.write_bytes((ROOT / "config.example.toml").read_bytes())
        config = load_config(self.path)
        self.config = replace(config, crawl=replace(config.crawl, page_pause_seconds=.001))
        self.db = self.enterContext(Store(config.paths.database, GROUP))
        self.options = Options(0, 0, ("書法", "作品", "楷書", "草書"), True, feed_pages=1, mode="new")
        self.tabs = []
        self.events = []
        self.log = Mock()
        self.context = Mock(new_page=AsyncMock(side_effect=self.tab))
        self.search = self.enterContext(patch("yc2_v2.workers.search_group", return_value=0))

    def tab(self):
        tab = Mock(close=AsyncMock(), route=AsyncMock(), unroute=AsyncMock(), wait_for_timeout=AsyncMock())
        tab.locator.return_value.first.is_visible = AsyncMock(return_value=False)
        tab.locator.return_value.all_text_contents = AsyncMock(return_value=[])
        self.tabs.append(tab)

        async def open_feed(url, **kwargs):
            tab.url = url
            for event in self.events:
                tab.on.call_args.args[1](event)
            return SimpleNamespace(status=200, headers={})

        tab.goto = AsyncMock(side_effect=open_feed)
        return tab

    def collect(self):
        self.pair = Pair(self.config, self.db, self.options, self.log)
        return asyncio.run(self.pair.run(self.context))

    def fields(self, message):
        return [call.kwargs["extra"]["fields"] for call in self.log.info.call_args_list if call.args[0] == message]

    def test_backfills_do_not_reset_new_id_counter_and_cursor_chain_is_private(self):
        self.db.commit_page(page(*(replace(post(i), photo_width=None, photo_format=None) for i in range(4, 7))))
        self.events = [ordered(f"private-{i}", feed(i, end=f"private-{i+1}")) for i in range(4, 8)]
        self.events[0].request.timing = {"requestStart": 12, "responseEnd": 200}
        self.events[1].request.timing = {"requestStart": 3, "responseEnd": 103}
        # Simulate a low-resolution scheduler clock during very fast prefetched batches.
        with patch("yc2_v2.workers.time", wraps=time) as clock:
            clock.monotonic.return_value = time.monotonic()
            with self.assertRaisesRegex(CrawlStopped, "No new IDs in 3 batches"):
                self.collect()
        self.assertEqual(len(self.tabs), 1)
        self.tabs[0].goto.assert_awaited_once()
        self.tabs[0].unroute.assert_awaited_once()
        self.tabs[0].close.assert_awaited_once()
        self.assertEqual(self.db.cursor(STREAM), ("private-7", False))
        self.assertNotIn("private-", str(self.log.info.call_args_list))
        self.assertEqual(self.db.status()["review_queue"]["v2_unverified"], 0)
        pages = self.fields("page committed")
        self.assertEqual([p["page"] for p in pages], [1, 2, 3])
        self.assertEqual([p["request_tag"] for p in pages], [cursor_tag(f"private-{i}") for i in range(4, 7)])
        self.assertEqual(pages[0]["checkpoint_tag"], pages[1]["request_tag"])
        self.assertEqual([p["continued"] for p in self.fields("chronological feed started")], [False, True, True])
        batches = self.fields("batch saved")
        self.assertEqual(batches[0]["graphql_samples"], 2)
        self.assertEqual([b["graphql_mean_ms"] for b in batches], [144, None, None])
        self.assertEqual([b["idle_batches"] for b in batches], [1, 2, 3])
        for batch in batches:
            self.assertEqual(batch["photo_backfilled"], 1)
            self.assertEqual(batch["feed_duplicate_percent"], 100)
            self.assertEqual(batch["session_inserted"], 0)
            self.assertEqual(batch["new_posts_per_hour"], 0)
            self.assertIsNone(batch["eta_seconds"])
        for key in ("feed_wait_ms", "feed_parse_ms", "feed_commit_ms"):
            self.assertGreater(batches[0][key], 0)
        record = logging.makeLogRecord({"msg": "batch saved", "fields": batches[0]})
        pretty = ConsoleFormatter().format(record)
        for text in ("ID mới/giờ", "trùng 100%", "ETA chưa ước tính được", "1/3"):
            self.assertIn(text, pretty)
        # The next process must be able to replay the uncommitted fourth page.
        self.config = replace(self.config, target_posts=4)
        self.events = [self.events[-1]]
        self.assertEqual(self.collect(), "target reached")
        self.assertEqual(self.db.count, 4)
        self.assertEqual(self.db.cursor(STREAM), ("private-8", False))

    def test_new_mode_does_not_count_recovery_but_mixed_does(self):
        import_archives(self.db, [write(self.path.parent / "old.jsonl", post(1), post(2))])
        self.options = replace(self.options, idle_batches=1)
        self.events = [ordered("head", feed(1))]
        with self.assertRaisesRegex(CrawlStopped, "No new IDs"):
            self.collect()
        self.assertEqual(self.db.count, 1)
        self.options = replace(self.options, mode="mixed")
        self.events = [ordered("P1", feed(2, end="P2")), ordered("P2", feed(3, end="P3"))]
        self.config = replace(self.config, target_posts=3)
        self.assertEqual(self.collect(), "target reached")
        self.assertEqual([b["idle_batches"] for b in self.fields("batch saved")], [1, 0, 0])
        self.assertEqual(self.fields("batch saved")[-1]["session_inserted"], 2)
        self.assertEqual(self.fields("batch saved")[-1]["session_new_posts"], 1)

    def test_review_alone_counts_added_evidence(self):
        self.db.commit_page(page(*(replace(post(i), photo_width=None, photo_format=None) for i in range(1, 4))))
        self.options = Options(0, 1, (), True, mode="review", idle_batches=1)
        with patch("yc2_v2.workers.verify_url", side_effect=lambda *a: post(a[-1].post_id)):
            self.assertEqual(self.collect(), "no eligible work")
        self.assertEqual(self.db.status()["review_queue"]["v2_unverified"], 0)
        self.assertEqual(self.db.cursor(STREAM), ("", False))
        self.search.assert_not_awaited()

    def test_fallback_reuses_url_tab_and_suspends_after_three_known_only_queries(self):
        self.db.commit_page(page(post(1)))
        self.options = replace(self.options, mode="mixed", urls=1, searches=4, idle_batches=2)
        self.events = [ordered("head", feed(1)), ordered("P1", feed(1, end="P2"))]

        async def only_known(tab, *args, on_page, **kwargs):
            self.assertIs(tab, self.tabs[1])
            on_page((post(1),))
            return 1

        self.search.side_effect = only_known
        with self.assertRaisesRegex(CrawlStopped, "No insertions in 2 batches"):
            self.collect()
        self.assertEqual(self.search.await_count, 3)
        self.assertEqual(len(self.tabs), 3)  # one feed, one short-lived URL tab per batch
        self.tabs[0].goto.assert_awaited_once()
        self.assertGreater(float(self.db.meta("search_pause_until")), time.time() + 3500)
        self.options = replace(self.options, auto=False)
        self.events = [ordered("P2", feed(1, end="P3"))]
        self.assertEqual(self.collect(), "batch finished")
        self.assertEqual(self.search.await_count, 3)
        with self.db.db:
            self.db.set_meta("search_pause_until", 0)
        self.search.side_effect = None
        self.events = [ordered("P3", feed(1, end="P4"))]
        self.assertEqual(self.collect(), "batch finished")
        self.assertEqual(self.search.await_count, 4)

    def test_bad_prefetch_never_triggers_fallback(self):
        self.options = replace(self.options, searches=1)
        self.db.commit_page(page(post(1)))
        for cursor, end in (("wrong", "P2"), ("P1", "P1"), ("P1", "head")):
            with self.subTest(cursor=cursor, end=end):
                with self.db.db:
                    self.db.db.execute("DELETE FROM checkpoints WHERE stream=?", (STREAM,))
                self.events = [ordered("head", feed(1)), ordered(cursor, feed(2, end=end))]
                with self.assertRaisesRegex(CrawlStopped, "Unexpected|Repeated"):
                    self.collect()
                self.assertEqual(self.db.cursor(STREAM), ("P1", False))
                self.assertEqual(self.db.count, 1)
        self.search.assert_not_awaited()

    def test_late_graphql_limit_cancels_keyword_fallback(self):
        self.options = replace(self.options, mode="mixed", searches=1, urls=1)
        self.db.commit_page(page(post(1), replace(post(2), photo_width=None, photo_format=None)))
        self.events = [ordered("head", feed(1))]

        async def late_limit(*args):
            while not self.pair.feed_idle:
                await asyncio.sleep(.001)
            self.pair.collector.observe(ordered("P1", {"errors": [{"code": 1675004}]}))
            return None

        with patch("yc2_v2.workers.verify_url", side_effect=late_limit), self.assertRaises(RateLimited):
            self.collect()
        self.search.assert_not_awaited()
        self.assertGreater(self.db.status()["cooldown_until"], time.time())
        self.assertEqual(self.db.cursor(STREAM), ("P1", False))

    def test_queue_overflow_retains_checkpoint(self):
        self.events = [ordered(f"P{i}", feed(i+1, end=f"P{i+1}")) for i in range(MAX_FEED_QUEUE + 1)]
        with self.assertRaisesRegex(CrawlStopped, "queue full"):
            self.collect()
        self.assertEqual(self.db.count, 0)
        self.assertEqual(self.db.cursor(STREAM), ("", False))

    def test_cli_modes_and_daily_photo_export(self):
        def command(*args):
            with redirect_stdout(StringIO()) as output:
                cli.execute(cli.parser().parse_args(["--config", str(self.path), *args]))
            return output.getvalue().strip()

        with patch.object(cli, "configure_logging"), patch.object(cli, "run_workers", return_value="ok") as run:
            for mode, counts in (("mixed", (5, 1, 5)), ("new", (5, 0, 0)), ("review", (0, 0, 5))):
                command("workers", "--mode", mode, "--idle-batches", "4")
                opts = run.await_args.args[2]
                self.assertEqual((opts.feed_pages, opts.searches, opts.urls), counts)
                self.assertEqual(opts.idle_batches, 4)
            for flags in (("--mode", "new", "--urls", "1"), ("--mode", "review", "--keyword", "作品"),
                          ("--mode", "review", "--feed-pages", "1"), ("--idle-batches", "0")):
                with self.assertRaises(ValueError):
                    command("workers", *flags)
        self.db.commit_page(page(post(1), replace(post(2), photo_width=None, photo_format=None)))
        self.assertEqual(json.loads(command("validate", "--verified-only"))["complete_posts"], 1)
        folder = Path(command("export", "--verified-only"))
        self.assertEqual(json.loads((folder / "clean.jsonl").read_text(encoding="utf8")), post(1).as_dict())
        self.assertEqual(json.loads((folder / "report.json").read_text(encoding="utf8"))["excluded_unverified"], 1)

"""Exercise the recovery pipeline without cookies, a browser or network access."""

import asyncio
import json
import sqlite3
import sys
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import AsyncMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "code"))
import recover_legacy as r
from core.yc2_progress import Progress

k = r.search


def add(path, pid, caption="書法練習", year=2026):
    path.parent.mkdir(parents=True, exist_ok=True)
    Progress(path, k.GROUP_URL).append(pid, f"{k.GROUP_URL}posts/{pid}/", caption,
                                       date=f"{year}/02/03", author="A")


def browser():
    context = NS(add_cookies=AsyncMock(), close=AsyncMock())
    engine = NS(new_context=AsyncMock(return_value=context), close=AsyncMock())
    manager = AsyncMock()
    manager.__aenter__.return_value = NS(chromium=NS(launch=AsyncMock(return_value=engine)))
    return manager


class RecoveryTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.runs = self.root / r.PHOTO_RUNS
        self.output = self.runs / "yc2_recovery"
        self.base = self.runs.parent / "final_valid" / "clean.jsonl"
        self.old = self.runs.parent / "legacy_raw" / "merged_posts.jsonl"
        self.source = self.runs / "yc2_old" / "posts.jsonl"
        add(self.source, "1")
        r.publish(self.runs)
        for pid in ("1", "2", "3"):
            add(self.old, pid)
        add(self.old, "4", "山高水長", 2023)
        add(self.old, "5", "每日一字")
        add(self.old, "6", "字")
        self.snapshot = self.old.read_bytes()
        self.args = NS(dry_run=False, batch_size=5, max_pairs=None, min_gain=1, show=False, url_limit=20)
        (self.root / "cookies.json").write_text("[]")
        self.enterContext(patch.object(k, "async_playwright", return_value=browser()))
        self.tail_patch = patch.object(r.verify_legacy, "verify", new_callable=AsyncMock)
        self.tail = self.tail_patch.start()
        self.addCleanup(self.tail_patch.stop)

    def tearDown(self):
        self.assertEqual(self.old.read_bytes(), self.snapshot)

    def test_unique_gain_and_dynamic_ranking(self):
        index = {("甲乙", 2026): {1, 2, 3}, ("甲丁", 2026): {2, 3, 4}, ("乙丙", 2025): {5, 6}}
        pending = set(range(1, 7))
        plan = r.rank(index, pending, set(), 3, 2)
        self.assertEqual([p["extra"] for p in plan], [3, 2])
        self.assertEqual(len(pending), 6)
        self.assertEqual(r.rank(index, {3, 4, 5}, {("甲乙", 2026)}, 1, 2)[0]["keyword"], "甲丁")

    async def test_read_only_plan(self):
        self.args.dry_run = True
        (self.root / "cookies.json").unlink()
        with patch.object(r, "show_plan") as show:
            await r.recover(self.root, self.args)
        self.assertEqual([item["extra"] for item in show.call_args.args[0]], [2, 1])
        self.assertFalse(self.output.exists())
        self.tail.assert_not_awaited()

    async def test_exact_pairs_only_and_no_repeat_after_restart(self):
        attempts = []
        self.args.max_pairs = 2

        async def crawl(ctx, word, year, progress, checkpoint, state, seen, throttled):
            attempts.append((word, year))
            self.assertIn("1", seen)
            if year == 2026:
                for pid in ("2", "7"):
                    progress.append(pid, f"{k.GROUP_URL}posts/{pid}/", "書法練習", author="A", date="2026/02/03")
                    seen.add(pid)
            state.update(status="collected", verified_end=True)

        with patch.object(k, "crawl_year", side_effect=crawl):
            await r.recover(self.root, self.args)
            self.assertEqual(attempts, [("書法練習", 2026), ("山高水長", 2023)])
            self.assertEqual(r.photo_ids(self.runs), {"1", "2", "7"})
            report = json.loads((self.output / "last_batch.json").read_text())
            self.assertEqual((report["recovered"], report["new_posts"], report["pending_photo_check"]), (1, 1, 2))
            await r.recover(self.root, self.args)
            self.assertEqual(len(attempts), len(set(attempts)))
            self.assertEqual((self.output / "before_recovery.jsonl").read_bytes(), self.source.read_bytes())
            self.assertEqual(r.photo_ids(self.runs), {"1", "2", "7"})
        self.tail.assert_not_awaited()

    async def test_reranks_and_checks_only_unresolved_urls(self):
        self.args.batch_size = 1
        self.args.min_gain = 2
        async def partial(ctx, word, year, progress, checkpoint, state, seen, throttled):
            progress.append("2", f"{k.GROUP_URL}posts/2/", "書法練習", author="A", date="2026/02/03")
            state.update(status="collected", verified_end=True)
        with patch.object(k, "crawl_year", side_effect=partial) as crawl:
            await r.recover(self.root, self.args)
        self.assertEqual(crawl.await_count, 1)
        self.assertEqual(self.tail.await_args.args[1].limit, 2)
        self.assertFalse(self.tail.await_args.args[1].retry)

    async def test_limit_merges_before_pause_and_skips_tail(self):
        async def limited(ctx, word, year, progress, checkpoint, state, seen, throttled):
            progress.append("2", f"{k.GROUP_URL}posts/2/", "書法練習", author="A", date="2026/02/03")
            state["limit_signal"] = "HTTP 429"
            raise k.BrowserError("limit")
        with patch.object(k, "crawl_year", side_effect=limited) as crawl:
            with self.assertRaises(r.verify_legacy.Pause):
                await r.recover(self.root, self.args)
            self.assertEqual(r.photo_ids(self.runs), {"1", "2"})
            with self.assertRaisesRegex(SystemExit, "cooldown"):
                await r.recover(self.root, self.args)
            self.assertEqual(crawl.await_count, 1)
        self.assertIn(("書法練習", 2026), r.exclusions(self.runs))
        self.tail.assert_not_awaited()

    async def test_resume_after_unclean_exit(self):
        shard = k.keyword_folder(self.output, "書法練習") / "2026"
        add(shard / "posts.jsonl", "2")
        k.save_json(shard / "checkpoint.json", dict(keyword="書法練習", year=2026, status="crawling"))
        self.args.min_gain = 2
        await r.recover(self.root, self.args)
        self.assertEqual(r.photo_ids(self.runs), {"1", "2"})
        self.assertNotIn(("書法練習", 2026), r.exclusions(self.runs))
        self.assertEqual(self.tail.await_args.args[1].limit, 2)

    async def test_missing_source_cannot_shrink_archive(self):
        saved = self.base.read_bytes()
        self.source.unlink()
        add(self.output / "posts.jsonl", "9")
        self.args.min_gain = 20
        await r.recover(self.root, self.args)
        self.assertTrue(self.base.read_bytes().startswith(saved))
        self.assertEqual(r.photo_ids(self.runs), {"1", "9"})

    async def test_cycle_lock(self):
        with closing(sqlite3.connect(self.runs / "keyword_cycle.sqlite3")) as lock:
            lock.execute("BEGIN IMMEDIATE")
            with self.assertRaises(sqlite3.OperationalError):
                await r.recover(self.root, self.args)
        self.tail.assert_not_awaited()

    async def test_two_empty_batches_switch_to_urls_even_on_restart(self):
        self.args.batch_size = 1
        self.args.url_limit = 1
        async def empty(ctx, word, year, progress, checkpoint, state, seen, throttled):
            state.update(status="collected", verified_end=True)
        with patch.object(k, "crawl_year", side_effect=empty) as crawl:
            await r.recover(self.root, self.args)
            await r.recover(self.root, self.args)
        self.assertEqual(crawl.await_count, 2)
        self.assertEqual(self.tail.await_count, 2)
        self.assertEqual(self.tail.await_args.args[1].limit, 1)

    async def test_reject_invalid_source_before_replacing_merged(self):
        snapshot = self.base.read_bytes()
        add(self.output / "posts.jsonl", "7", "每日一字")
        with self.assertRaisesRegex(ValueError, "Invalid caption"):
            await r.recover(self.root, self.args)
        self.assertEqual(self.base.read_bytes(), snapshot)

    async def test_real_tail_queue_publishes_once_and_skips_deferred_on_restart(self):
        self.tail_patch.stop()
        self.args.min_gain = 20
        with patch.object(r.verify_legacy, "async_playwright", return_value=browser()), \
             patch.object(r.verify_legacy.asyncio, "sleep", new=AsyncMock()), \
             patch.object(r.verify_legacy, "check_page", side_effect=["verified", "no_photo_evidence", "verified"]) as check:
            await r.recover(self.root, self.args)
            await r.recover(self.root, self.args)
            self.assertEqual([call.args[1] for call in check.await_args_list], ["2", "3", "4"])
        self.assertEqual(r.photo_ids(self.runs), {"1", "2", "4"})

    def enable_parallel(self):
        self.args.parallel = True
        self.args.urls_per_batch = 1
        self.args.max_pairs = 1

    async def test_parallel_duplicate_while_url_in_flight(self):
        self.enable_parallel()
        checking, written = asyncio.Event(), asyncio.Event()

        async def check(ctx, pid, caption, runs, *, shared):
            self.assertEqual(pid, "4")  # outside the two predicted search hits
            checking.set()
            await asyncio.wait_for(written.wait(), 2)
            return "verified"

        async def crawl(ctx, word, year, progress, checkpoint, state, seen, throttled):
            await asyncio.wait_for(checking.wait(), 2)
            progress.append("4", f"{k.GROUP_URL}posts/4/", "山高水長", author="A", date="2023/02/03")
            seen.add("4")
            written.set()
            state.update(status="collected", verified_end=True)

        with patch.object(k, "crawl_year", side_effect=crawl), \
             patch.object(r.verify_legacy, "check_page", side_effect=check):
            await r.recover(self.root, self.args)
        self.assertTrue(written.is_set())
        self.assertEqual(r.photo_ids(self.runs), {"1", "4"})
        self.assertFalse((self.runs / "yc2_legacy_verified" / "posts.jsonl").exists())
        self.tail.assert_not_awaited()

    async def test_parallel_verification_shares_ids_and_url_budget(self):
        self.enable_parallel()
        self.args.max_pairs = None
        self.args.min_gain = 2
        self.args.url_limit = 1
        reports = []
        async def crawl(ctx, word, year, progress, checkpoint, state, seen, throttled):
            if (self.output / "last_batch.json").exists():
                reports.append(json.loads((self.output / "last_batch.json").read_text()))
            async def accepted():
                while "4" not in seen:
                    await asyncio.sleep(0)
            await asyncio.wait_for(accepted(), 2)
            state.update(status="collected", verified_end=True)

        with patch.object(k, "crawl_year", side_effect=crawl), \
             patch.object(r.verify_legacy, "check_page", return_value="verified") as check:
            await r.recover(self.root, self.args)
        self.assertEqual(check.await_count, 1)
        self.assertEqual(r.photo_ids(self.runs), {"1", "4"})
        reports.append(json.loads((self.output / "last_batch.json").read_text()))
        self.assertEqual([(item["recovered"], item["recovered_by_url"], item["empty_batches"])
                          for item in reports], [(1, 1, 1), (0, 0, 2)])
        self.tail.assert_not_awaited()

    async def test_parallel_url_pause_cancels_search_and_publishes_committed_row(self):
        self.enable_parallel()
        written, closed = asyncio.Event(), asyncio.Event()

        async def crawl(ctx, word, year, progress, checkpoint, state, seen, throttled):
            progress.append("2", f"{k.GROUP_URL}posts/2/", "書法練習", author="A", date="2026/02/03")
            seen.add("2")
            written.set()
            try:
                await asyncio.Event().wait()
            finally:
                closed.set()

        async def check(ctx, pid, caption, runs, *, shared):
            await asyncio.wait_for(written.wait(), 2)
            r.verify_legacy.note_limit(runs)
            raise r.verify_legacy.Pause("limit")

        with patch.object(k, "crawl_year", side_effect=crawl), \
             patch.object(r.verify_legacy, "check_page", side_effect=check):
            with self.assertRaises(r.verify_legacy.Pause):
                await asyncio.wait_for(r.recover(self.root, self.args), 5)
        self.assertTrue(closed.is_set())
        self.assertEqual(r.photo_ids(self.runs), {"1", "2"})
        self.assertGreater(r.cooldown_until(self.runs), 0)
        self.tail.assert_not_awaited()

    async def test_parallel_search_limit_stops_further_urls(self):
        self.enable_parallel()
        self.args.urls_per_batch = 3
        checking, stopped = asyncio.Event(), asyncio.Event()

        async def crawl(ctx, word, year, progress, checkpoint, state, seen, throttled):
            await asyncio.wait_for(checking.wait(), 2)
            throttled.set()
            stopped.set()
            raise k.BrowserError("limit")

        async def check(ctx, pid, caption, runs, *, shared):
            checking.set()
            await asyncio.wait_for(stopped.wait(), 2)
            return "verified"

        with patch.object(k, "crawl_year", side_effect=crawl), \
             patch.object(r.verify_legacy, "check_page", side_effect=check) as checks:
            with self.assertRaises(r.verify_legacy.Pause):
                await r.recover(self.root, self.args)
        self.assertEqual(checks.await_count, 1)
        self.assertEqual(r.photo_ids(self.runs), {"1", "4"})
        self.tail.assert_not_awaited()

    async def test_rate_response_signals_sibling_before_page_close(self):
        signal = asyncio.Event()
        shared = NS(stopped=signal.is_set, seen=set(), throttled=signal)
        page = AsyncMock()
        response = NS(url=k.GROUP_URL, status=429, request=NS(resource_type="document"),
                      headers={"retry-after": "120"})
        handlers = {}
        page.on = lambda name, callback: handlers.update({name: callback})
        page.remove_listener = lambda *args: None

        async def navigate(*args, **kwargs):
            handlers["response"](response)
            self.assertTrue(signal.is_set())
            return response

        page.goto.side_effect = navigate
        with self.assertRaises(r.verify_legacy.Pause):
            await r.verify_legacy.check_page(NS(new_page=AsyncMock(return_value=page)),
                                             "4", "山高水長", self.runs, shared=shared)
        self.assertGreater(r.cooldown_until(self.runs), 0)
        page.close.assert_awaited_once()

    async def test_parallel_single_browser_two_contexts(self):
        self.enable_parallel()
        manager = browser()
        launch = manager.__aenter__.return_value.chromium.launch
        contexts = [AsyncMock(), AsyncMock()]
        launch.return_value.new_context.side_effect = contexts

        async def crawl(ctx, word, year, progress, checkpoint, state, seen, throttled):
            state.update(status="collected", verified_end=True)

        with patch.object(k, "async_playwright", return_value=manager), \
             patch.object(k, "crawl_year", side_effect=crawl), \
             patch.object(r.verify_legacy, "check_page", return_value="verified"):
            await r.recover(self.root, self.args)
        launch.assert_awaited_once_with(headless=True, chromium_sandbox=True)
        for ctx in contexts:
            ctx.add_cookies.assert_awaited_once()
            ctx.close.assert_awaited_once()
        launch.return_value.close.assert_awaited_once()
        self.assertEqual(r.photo_ids(self.runs), {"1", "4"})

"""Failure-oriented YC2 tests. Never start Chromium or use live Facebook cookies."""

import asyncio
import csv
import json
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import AsyncMock, Mock, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "code"), str(ROOT / "keyword")]

import crawl_keywords as k
from core import crawler
import extract_keywords
import merge_runs
import run_basic
import run_keyword_cycle as cycle
from core import search_stats
import test_yc2_safety
from test_yc2_resume import Response, post
from core.yc2_progress import Progress, check_cooldown, respect_retry_after, save_cooldown


class ReliabilityTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.runs = self.root / ".runs" / "new_crawl"
        self.runs.mkdir(parents=True)
        (self.runs.parent / "legacy_raw").mkdir()
        (self.runs.parent / "final_valid").mkdir()
        self.base = self.runs.parent / "final_valid" / "clean.jsonl"
        self.base.touch()
        self.out = self.runs / "yc2_keyword_cycle_000004"
        self.out.mkdir()
        self.cookie = self.root / "cookies.json"
        self.cookie.write_text("[]")
        self.args = NS(base=self.base, output=self.out, cookies=self.cookie, new_only=True,
                       oldest_year=2025, newest_year=2026, concurrency=1, show=False,
                       limit=None, pause_minutes=0, target=200000)
        self.progress = Progress(self.out / "posts.jsonl", k.GROUP_URL)

    def add(self, progress, pid, author="A"):
        progress.append(pid, k.GROUP_URL + "posts/" + pid + "/", "書法練習", date="2026/03/01", author=author)

    def browser(self):
        context = NS(add_cookies=AsyncMock(), close=AsyncMock())
        browser = NS(new_context=AsyncMock(return_value=context), close=AsyncMock())
        manager = AsyncMock()
        manager.__aenter__.return_value = NS(chromium=NS(launch=AsyncMock(return_value=browser)))
        return patch.object(k, "async_playwright", return_value=manager)

    async def test_unrelated_and_contradictory_ends_rejected(self):
        scenarios = [
            [{"data": {"suggestions": {"page_info": {"has_next_page": False}}}}],
            [{"data": {"results": {"page_info": {"has_next_page": flag}}}} for flag in [False, True]],
        ]
        for payloads in scenarios:
            state = {"scrolls": 0}
            with self.assertRaisesRegex(k.BrowserError, "not verified"):
                await test_yc2_safety.SafetyTests().crawl_year(payloads, state)
            self.assertFalse(state.get("verified_end"))

    def test_connected_search_pages(self):
        first = (None, {"has_next_page": True, "end_cursor": "valid"})
        last = {"has_next_page": False}
        self.assertTrue(k.verified_search_end([first, ("valid", last)]))
        self.assertFalse(k.verified_search_end([first, ("stale", last)]))
        self.assertFalse(k.verified_search_end([("stale", last)]))

    async def test_wrong_group_and_unscoped_response(self):
        for target in (None, {"id": "999", "__typename": "Group"}):
            state = crawler.State("a", self.progress)
            res = Response("a", "b")
            res.request.post_data = "fb_api_req_friendly_name=SuggestedGroupsFeedQuery"
            item = post(1)
            item["node"]["to"] = target
            res.body = json.dumps({"edges": [item]})
            await crawler.handle_response(res, state, None)
        self.assertEqual(self.progress.total, 0)
        self.assertIsNone(crawler.yc2_post_id({"group_id": "999"}, "123", k.GROUP_ID, scoped_feed=True))

    async def test_caption_fallback_and_nested_date(self):
        item = post(1)
        node = item["node"]
        node["message"] = node["comet_sections"]["content"]["story"].pop("message")
        node["__typename"] = "Story"
        state = crawler.State("start", self.progress)
        res = Response("start", "end")
        res.body = json.dumps({"edges": [item]})
        await crawler.handle_response(res, state, None)
        self.assertEqual(self.progress.complete_total, 1)
        self.assertEqual(list(k.stories(item)), [node])
        self.assertEqual(crawler.extract_yc2_metadata(node)[1], "2024/01/01")
        self.assertEqual(crawler.yc2_caption({"attached_story": node}), "")

    async def test_feed_limits_stop_without_advancing(self):
        for status in [429, 200]:
            progress = Progress(self.out / "posts.jsonl", k.GROUP_URL)
            state = crawler.State("start", progress)
            res = Response("start", "end")
            res.status = status
            res.body = json.dumps({"errors": [{"code": 1675004}]})
            await crawler.handle_response(res, state, None)
            self.assertTrue(state.stop)
            self.assertEqual(progress.stop_reason, "rate_limit")
            self.assertIsNone(progress.load_cursor())

    def test_cooldown_survives_restart(self):
        with patch("core.yc2_progress.time.time", return_value=1000):
            respect_retry_after(self.runs, NS(headers={"retry-after": "60"}))
            respect_retry_after(self.runs, NS(headers={"retry-after": "5"}))
            with self.assertRaisesRegex(SystemExit, "61s"):
                check_cooldown(self.runs)
        with patch("core.yc2_progress.time.time", return_value=1061):
            check_cooldown(self.runs)

    def page(self, status):
        locator = NS(first=NS(click=AsyncMock(), wait_for=AsyncMock()))
        return NS(goto=AsyncMock(return_value=NS(status=status)), on=Mock(), remove_listener=Mock(),
                  close=AsyncMock(), get_by_text=Mock(return_value=locator), get_by_label=Mock(return_value=locator),
                  evaluate=AsyncMock(side_effect=range(100)), wait_for_timeout=AsyncMock(),
                  mouse=NS(move=AsyncMock(), wheel=AsyncMock()))

    async def test_navigation_429_and_moving_page_with_no_responses(self):
        for status, error in [(429, "rate limit"), (200, "No new search page")]:
            page = self.page(status)
            event = asyncio.Event()
            with patch.object(k, "check_login_failed", AsyncMock(return_value=False)):
                with self.assertRaisesRegex(k.BrowserError, error):
                    await k.crawl_year(NS(new_page=AsyncMock(return_value=page)), "A", 2026, self.progress,
                                       self.out / "checkpoint.json", {"scrolls": 0}, set(), event)
            self.assertEqual(event.is_set(), status == 429)
            self.assertEqual(page.mouse.wheel.await_count, 0 if status == 429 else k.MAX_STALE_SCROLLS)

    def test_torn_tail_repaired_before_history_merge(self):
        self.add(self.progress, "1")
        path = self.progress.output
        good = path.read_bytes()
        torn = b'{"post_id":"2","caption":"\xe4'
        path.write_bytes(good + torn)
        report = merge_runs.merge_history([path], self.base)
        self.assertEqual(report["complete_posts"], 1)
        self.assertEqual(path.read_bytes(), good + torn)
        with patch.object(run_basic, "ROOT", self.root), patch.object(sys, "argv", [
                "basic", str(self.out), "--include-history", "--target", "1"]), patch.object(run_basic.subprocess, "run") as cmd:
            self.assertEqual(run_basic.main(), 0)
            cmd.assert_not_called()
        self.assertEqual(path.read_bytes(), good)
        self.assertEqual(next(self.out.glob("torn-*.bak")).read_bytes(), torn)

    def test_never_remove_complete_last_line_or_interior_corruption(self):
        self.add(self.progress, "1")
        path = self.progress.output
        path.write_bytes(path.read_bytes().rstrip())
        self.assertEqual(Progress(path, k.GROUP_URL).total, 1)
        self.assertTrue(path.read_bytes().endswith(b"\n"))
        invalid = b"bad\n" + path.read_bytes()
        path.write_bytes(invalid)
        with self.assertRaisesRegex(ValueError, "line 1"):
            Progress(path, k.GROUP_URL)
        self.assertEqual(path.read_bytes(), invalid)

    async def test_priority_and_incomplete_base_replacement(self):
        self.add(Progress(self.base, k.GROUP_URL), "1", None)
        folder = k.keyword_folder(self.out, "A") / "2026"
        folder.mkdir(parents=True)
        k.save_json(folder / "checkpoint.json", {"status": "crawling", "deferred_reason": "search_error"})
        attempts = []

        async def crawl(ctx, word, year, progress, checkpoint, state, seen, event):
            if not attempts:
                self.assertNotIn("1", seen)
                self.add(progress, "1")
                seen.add("1")
            attempts.append((word, year))
            state.update(status="collected", verified_end=True)

        with self.browser(), patch.object(k, "crawl_year", side_effect=crawl):
            await k.collect_all(self.args, ["A", "B"])
        self.assertEqual(attempts, [("A", 2025), ("B", 2026), ("B", 2025), ("A", 2026)])
        self.assertEqual(k.validate_complete(self.progress.output)["complete_posts"], 1)

    def test_cycle_skips_browser_when_already_at_goal(self):
        self.add(Progress(self.base, k.GROUP_URL), "1")
        self.args.target = 1
        with patch.object(cycle.subprocess, "run") as run:
            cycle.cycle(self.root, self.args)
            run.assert_not_called()

    async def test_mid_page_goal_does_not_close_year(self):
        page = self.page(200)
        page.evaluate = AsyncMock(return_value=[0, 1])
        self.progress.target = 1
        state = {"scrolls": 0}
        def send(*args, **kwargs):
            if args[0] == "2026":
                stories = [{"__typename": "Story", "post_id": n, "group_id": k.GROUP_ID,
                            "attachments": [{"media": {"__typename": "Photo", "id": n}}],
                            "message": {"text": "書法練習"}, "author": {"name": "A"}, "creation_time": "2026-03-01"}
                           for n in ("1", "2")]
                payload = {"data": {"results": {"edges": stories, "page_info": {"has_next_page": False}}}}
                page.on.call_args.args[1](NS(status=200, url="/graphql", text=AsyncMock(return_value=json.dumps(payload)),
                                             request=NS(post_data="SearchCometResults")))
            return NS(first=NS(click=AsyncMock()))

        page.get_by_text.side_effect = send
        with patch.object(k, "check_login_failed", AsyncMock(return_value=False)):
            with self.assertRaises(k.TargetReached):
                await k.crawl_year(NS(new_page=AsyncMock(return_value=page)), "A", 2026, self.progress,
                                   self.out / "checkpoint.json", state, set(), asyncio.Event())
        self.assertEqual(self.progress.complete_total, 1)
        self.assertFalse(state.get("verified_end"))

    def test_persistent_failure_does_not_block_new_round_and_returns_later(self):
        current = datetime.now().year
        self.args.oldest_year = current
        checkpoint = self.runs / "keyword_cycle.json"
        k.save_json(checkpoint, {"stage": "crawl", "round": 4, "period": [current, current]})
        k.save_json(self.out / "keywords.json", {"keywords": [{"keyword": "A"}]})
        attempts = []

        def run(command, **kwargs):
            if command[4] == "keyword/extract_keywords.py":
                path = Path(command[command.index("--output") + 1])
                k.save_json(path, {"keywords": [{"keyword": "A"}, {"keyword": "B"}]})
            elif command[4] == "code/crawl_keywords.py":
                active = Path(command[command.index("--keywords") + 1])
                attempts.append(json.loads(active.read_text())["keywords"][0]["keyword"])
                if len(attempts) == 1:
                    folder = k.keyword_folder(self.out, "A") / str(current)
                    folder.mkdir(parents=True)
                    k.save_json(folder / "checkpoint.json", {"status": "crawling", "deferred_reason": "search_error",
                                                             "retry_after": 2000})
                    k.save_json(self.out / "retry_queue.json", {"deferred": [{"keyword": "A", "year": current}]})
                    raise subprocess.CalledProcessError(k.DEFERRED_EXIT, command)
                test_yc2_safety.mark_batch_merged(command)

        with patch.object(cycle.subprocess, "run", side_effect=run):
            with patch.object(cycle.time, "time", return_value=1000):
                cycle.cycle(self.root, self.args)
            self.assertEqual(attempts, ["A", "B"])
            self.assertNotIn("A", json.loads(checkpoint.read_text())["completed_ranges"])
            with patch.object(cycle.time, "time", return_value=2001):
                cycle.cycle(self.root, self.args)
        self.assertEqual(attempts, ["A", "B", "A"])
        self.assertEqual(json.loads(checkpoint.read_text())["backlog"], {})

    def test_sqlite_cache_equivalence_after_edit_and_removal(self):
        cache = self.runs / "cache.sqlite3"
        for captions in [("書法", "書法課程"), ("書法", "書法課程"), ("書法", "書法"), ("每日一字",), ()]:
            self.base.write_text("".join(json.dumps({"post_id": str(n), "caption": caption}) + "\n"
                                         for n, caption in enumerate(captions)))
            self.assertEqual(extract_keywords.extract([self.base], 1, None, cache),
                             extract_keywords.extract([self.base], 1, None))

    def test_stats_rebuild(self):
        folder = k.keyword_folder(self.out, "書法") / "2026"
        folder.mkdir(parents=True)
        k.save_json(folder / "checkpoint.json", {"keyword": "書法", "year": 2026, "attempts": 2,
                                                 "posts": 2, "seconds": 60, "measured_posts": 2,
                                                 "counts": {"duplicates": 9, "no_photo_evidence": 12}, "deferred_reason": "search_error"})
        for _ in range(2):
            self.assertEqual(search_stats.refresh(self.out), 1)
        with (self.out / "keyword_stats.csv").open(encoding="utf-8-sig") as src:
            row = next(csv.DictReader(src))
        self.assertEqual(row["no_photo_evidence"], "12")
        self.assertEqual((row["posts_per_hour"], row["duplicates"]), ("120.0", "9"))
        with sqlite3.connect(self.out / "jobs.sqlite3") as db:
            self.assertEqual(db.execute("SELECT status FROM jobs").fetchone()[0], "search_error")
        db.close()

    async def test_repeated_local_failures_require_review(self):
        self.args.oldest_year = 2026
        self.args.cycle_worker = True
        checkpoint = k.keyword_folder(self.out, "A") / "2026" / "checkpoint.json"
        with self.browser(), patch.object(k, "crawl_year", side_effect=k.BrowserError("filter")) as crawl:
            for now in (1000, 1601, 2802, 9000):
                with patch.object(k.time, "time", return_value=now):
                    with self.assertRaises(SystemExit) as result:
                        await k.collect_all(self.args, ["A"])
                    self.assertEqual(result.exception.code, k.DEFERRED_EXIT)
            self.assertEqual(crawl.await_count, 3)
            self.assertEqual(k.load_year_checkpoint(checkpoint)["deferred_reason"], "review_required")
            self.args.retry_review = True
            with self.assertRaises(SystemExit):
                await k.collect_all(self.args, ["A"])
            self.assertEqual(crawl.await_count, 4)

    async def test_unscoped_feed_without_source_and_auxiliary_cursor(self):
        res = Response("start", "end")
        res.request.post_data = res.request.post_data.split("&")[0]
        res.body = json.dumps({"edges": [post(1)], "comments": {"page_info": {"end_cursor": "bad"}}})
        state = crawler.State("start", self.progress)
        state.injected_request = res.request
        await crawler.handle_response(res, state, None)
        self.assertEqual(self.progress.total, 0)
        self.assertIsNone(self.progress.load_cursor())

    async def test_consecutive_browser_startup_failures_are_bounded(self):
        with patch.multiple(crawler, OUTPUT_DIR=self.out, POSTS_JSONL=self.progress.output, TARGET_POSTS=5,
                            DB_PATH=self.out / "history.db", YC2_JSONL_ONLY=True, DRY_RUN=False), \
             patch.object(crawler, "run_session", side_effect=k.BrowserError("offline")) as session, \
             patch.object(crawler.asyncio, "sleep", AsyncMock()):
            with self.assertRaisesRegex(SystemExit, "Three consecutive"):
                await crawler.main()
        self.assertEqual(session.await_count, 3)

    def saved_round(self):
        state = {"round": 4, "stage": "crawl", "period": [2024, 2026], "completed_ranges": {}}
        k.save_json(self.runs / "keyword_cycle.json", state)
        k.save_json(self.out / "keywords.json", {"keywords": [{"keyword": "各位"}]})
        return state

    def test_shared_limit_merges_and_pauses_without_waiting_or_restarting(self):
        state = self.saved_round()
        calls = []

        def run(cmd, **opts):
            calls.append(cmd[4])
            if cmd[4] == "code/crawl_keywords.py":
                save_cooldown(self.runs, 13600)
                raise subprocess.CalledProcessError(k.RATE_LIMIT_EXIT, cmd)

        with patch.object(cycle.subprocess, "run", side_effect=run), \
             patch.object(cycle.time, "time", return_value=10000), \
             patch.object(cycle.time, "sleep") as sleep, patch("builtins.print") as log:
            cycle.cycle(self.root, self.args)
            cycle.cycle(self.root, self.args)
        sleep.assert_not_called()
        messages = " ".join(str(c.args[0]) for c in log.call_args_list)
        self.assertNotIn("WAITING", messages)
        self.assertIn("PAUSED", messages)
        self.assertNotIn("Step failed", messages)
        self.assertEqual(calls, ["code/crawl_keywords.py", "code/merge_runs.py"])
        self.assertEqual(json.loads((self.runs / "keyword_cycle.json").read_text()), state)
        self.assertEqual(k.cooldown_until(self.runs), 13600)

    def test_previous_rate_queue_migrates_only_known_local_deadline(self):
        self.saved_round()
        folder = k.keyword_folder(self.out, "各位") / "2024"
        folder.mkdir(parents=True)
        path = folder / "checkpoint.json"
        k.save_json(path, {"deferred_reason": "rate_limit"})
        k.save_json(self.out / "retry_queue.json", {"deferred": [
            {"keyword": "各位", "year": 2024, "reason": "rate_limit"}]})
        deadline = path.stat().st_mtime + 3600
        save_cooldown(self.runs, deadline)
        cycle.migrate_local_deadline(self.runs, self.out)
        self.assertEqual(k.cooldown_until(self.runs), 0)
        self.assertEqual(k.load_year_checkpoint(path)["retry_after"], deadline)
        k.save_json(path, {"deferred_reason": "rate_limit"})
        save_cooldown(self.runs, deadline + 500)
        cycle.migrate_local_deadline(self.runs, self.out)
        self.assertEqual(k.cooldown_until(self.runs), deadline + 500)

    def test_merge_error_during_pause_remains_an_error(self):
        self.saved_round()
        with patch.object(cycle.subprocess, "run", side_effect=[
                subprocess.CalledProcessError(k.RATE_LIMIT_EXIT, ["worker"]),
                subprocess.CalledProcessError(1, ["merge"])]), self.assertRaises(subprocess.CalledProcessError) as error:
            cycle.cycle(self.root, self.args)
        self.assertEqual(error.exception.cmd, ["merge"])

    async def test_worker_rate_signal_and_longer_server_deadline(self):
        page = self.page(429)
        page.goto.return_value.headers = {"retry-after": "7200"}
        state = {"scrolls": 0}
        event = asyncio.Event()
        with patch.object(k.time, "time", return_value=10000):
            with self.assertRaisesRegex(k.BrowserError, "rate limit"):
                await k.crawl_year(NS(new_page=AsyncMock(return_value=page)), "各位", 2024, self.progress,
                                   self.runs / "checkpoint.json", state, set(), event)
            self.assertEqual(state["limit_signal"], "HTTP 429 (navigation)")
            self.assertEqual(k.cooldown_until(self.runs), 17200)
            self.args.cycle_worker = True
            with patch.object(k, "async_playwright") as browser, self.assertRaises(SystemExit) as stop:
                await k.collect_all(self.args, ["各位"])
            browser.assert_not_called()
            self.assertEqual(stop.exception.code, k.RATE_LIMIT_EXIT)

    async def test_unavailable_search_with_retry_after_pauses_before_filtering(self):
        page = self.page(503)
        page.goto.return_value.headers = {"retry-after": "180"}
        event = asyncio.Event()
        with patch.object(k.time, "time", return_value=1000), self.assertRaisesRegex(k.BrowserError, "rate limit"):
            await k.crawl_year(NS(new_page=AsyncMock(return_value=page)), "A", 2025, self.progress,
                               self.runs / "checkpoint.json", {"scrolls": 0}, set(), event)
        self.assertTrue(event.is_set())
        self.assertEqual(k.cooldown_until(self.runs), 1180)
        page.get_by_text.assert_not_called()

    @staticmethod
    def result_body(year, ids, error=None):
        stories = [{"__typename": "Story", "post_id": pid, "group_id": k.GROUP_ID,
                    "author": {"name": "A"}, "message": {"text": "書法練習"},
                    "attachments": [{"media": {"__typename": "Photo", "id": pid}}],
                    "creation_time": f"{year}-01-02"} for pid in ids]
        payload = {"data": {"results": {"edges": stories, "page_info": {"has_next_page": False}}}}
        if error:
            payload["errors"] = [{"code": error}]
        return json.dumps(payload)

    def search_page(self, year, body, status=200, headers=None):
        page = self.page(200)
        page.evaluate = AsyncMock(return_value=[0, 1])
        async def click(**kwargs):
            response = NS(status=status, url="/graphql", headers=headers or {}, request=NS(post_data="SearchCometResults"),
                          text=AsyncMock(return_value=body))
            page.on.call_args.args[1](response)
        page.get_by_text.side_effect = lambda label, **kwargs: NS(first=NS(
            click=click if label == str(year) else AsyncMock()))
        return page

    async def test_search_only_saves_eligible_captioned_photos(self):
        payload = json.loads(self.result_body(2026, ["1", "2", "3", "4", "5"]))
        items = payload["data"]["results"]["edges"]
        items[0].pop("attachments")
        items[1]["message"]["text"] = "書法"
        items[2]["message"]["text"] = "每日一字"
        items[3]["attachments"] = [{"media": {"__typename": "Video", "id": "99"}}]
        page = self.search_page(2026, json.dumps(payload))
        with patch.object(k, "check_login_failed", AsyncMock(return_value=False)):
            await k.crawl_year(NS(new_page=AsyncMock(return_value=page)), "A", 2026, self.progress,
                               self.out / "checkpoint.json", {"scrolls": 0}, set(), asyncio.Event())
        self.assertEqual(self.progress.ids, {"5"})
        self.assertEqual(self.progress.counts["no_photo_evidence"], 2)
        self.assertEqual(self.progress.counts["blacklist"], 1)
        self.assertEqual(self.progress.counts["too_few_han"], 1)

    def test_legacy_captions_are_only_seeds_and_leave_old_cycle_intact(self):
        old = self.runs.parent / "legacy_raw" / "merged_posts.jsonl"
        self.add(Progress(old, k.GROUP_URL), "1")
        old_state = self.runs.parent / "legacy_raw" / "keyword_cycle.json"
        old_state.write_text('{"round": 4, "stage": "crawl"}')
        self.base.unlink()
        self.args.target = 1
        commands = []

        def run(cmd, **opts):
            commands.append(cmd[4])
            if cmd[4] == "keyword/extract_keywords.py":
                self.assertEqual(cmd[5:7], [str(self.base), str(old)])
                k.save_json(self.runs / "keyword_candidates.json", {"keywords": [{"keyword": "A"}]})
            if cmd[4] == "code/crawl_keywords.py":
                self.assertEqual(cmd[cmd.index("--base") + 1], str(self.base))
                self.assertEqual(self.base.read_bytes(), b"")
                self.add(Progress(self.base, k.GROUP_URL), "1")

        with patch.object(cycle.subprocess, "run", side_effect=run):
            cycle.cycle(self.root, self.args)
        self.assertEqual(commands, ["keyword/extract_keywords.py", "code/crawl_keywords.py", "code/merge_runs.py"])
        self.assertEqual(json.loads(old_state.read_text()), {"round": 4, "stage": "crawl"})
        self.assertEqual(Progress(old, k.GROUP_URL).ids, {"1"})

    async def test_partial_search_moves_on_and_replays_only_missing_year(self):
        pages = [
            self.search_page(2026, self.result_body(2026, ["1"], error=1) + '\n{"broken"\n'
                             + self.result_body(2026, ["2", "1"]) + '\n' + self.result_body(2025, ["90"])),
            self.search_page(2025, self.result_body(2025, ["3"])),
            self.search_page(2026, self.result_body(2026, ["1", "2", "4"])),
        ]
        new_page = AsyncMock(side_effect=pages)
        self.args.cycle_worker = True
        folder = k.keyword_folder(self.out, "各位")
        queue = self.out / "retry_queue.json"
        with self.browser() as browser, patch.object(k, "check_login_failed", AsyncMock(return_value=False)):
            context = browser.return_value.__aenter__.return_value.chromium.launch.return_value.new_context.return_value
            context.new_page = new_page
            with patch.object(k.time, "time", return_value=1000), self.assertRaises(SystemExit) as stop:
                await k.collect_all(self.args, ["各位"])
            self.assertEqual(stop.exception.code, k.DEFERRED_EXIT)
            partial = k.load_year_checkpoint(folder / "2026" / "checkpoint.json")
            self.assertEqual(partial["posts"], 2)
            self.assertFalse(partial["verified_end"])
            self.assertEqual(partial["retry_after"], 1600)
            self.assertTrue(k.year_merged(k.load_year_checkpoint(folder / "2025" / "checkpoint.json")))
            self.assertEqual(json.loads(queue.read_text(encoding="utf-8"))["deferred"],
                             [{"keyword": "各位", "year": 2026, "reason": "partial_search"}])
            self.assertEqual(Progress(self.progress.output, k.GROUP_URL).ids, {"1", "2", "3"})
            with patch.object(k.time, "time", return_value=1599), self.assertRaises(SystemExit):
                await k.collect_all(self.args, ["各位"])
            self.assertEqual(new_page.await_count, 2)
            with patch.object(k.time, "time", return_value=1600):
                await k.collect_all(self.args, ["各位"])
        self.assertEqual(new_page.await_count, 3)
        self.assertTrue(k.year_merged(k.load_year_checkpoint(folder / "2026" / "checkpoint.json")))
        self.assertEqual(k.validate_complete(self.progress.output)["complete_posts"], 4)
        self.assertEqual(json.loads(queue.read_text())["deferred"], [])

    async def test_filtered_rate_error_preserves_rows_and_advances_without_global_wait(self):
        pages = [
            self.search_page(2026, self.result_body(2026, ["11"], error=1675004) + '\n{'),
            self.search_page(2025, self.result_body(2025, ["12"])),
        ]
        self.args.cycle_worker = True
        with self.browser() as browser, patch.object(k, "check_login_failed", AsyncMock(return_value=False)):
            context = browser.return_value.__aenter__.return_value.chromium.launch.return_value.new_context.return_value
            context.new_page = AsyncMock(side_effect=pages)
            with patch.object(k.time, "time", return_value=1000), self.assertRaises(SystemExit) as stop:
                await k.collect_all(self.args, ["A"])
            self.assertEqual(stop.exception.code, k.DEFERRED_EXIT)
            self.assertEqual(context.new_page.await_count, 2)
            self.assertEqual(Progress(self.progress.output, k.GROUP_URL).ids, {"11", "12"})
            saved = k.load_year_checkpoint(k.keyword_folder(self.out, "A") / "2026" / "checkpoint.json")
            self.assertEqual(saved["deferred_reason"], "rate_limit")
            self.assertEqual(saved["retry_after"], 4600)
            self.assertFalse(saved["verified_end"])
            self.assertEqual(k.cooldown_until(self.runs), 0)
            context.new_page = AsyncMock(return_value=self.search_page(2026, self.result_body(2026, ["11", "13"])))
            with patch.object(k.time, "time", return_value=4600):
                await k.collect_all(self.args, ["A"])
            context.new_page.assert_awaited_once()
            self.assertEqual(Progress(self.progress.output, k.GROUP_URL).ids, {"11", "12", "13"})
            self.assertEqual(json.loads((self.out / "retry_queue.json").read_text())["deferred"], [])

    async def test_two_filtered_429s_yield_to_next_keyword_then_finish_unused_year(self):
        self.args.oldest_year = 2024
        self.args.cycle_worker = True
        order = []
        original = k.crawl_year

        async def crawl(ctx, word, year, *args):
            order.append((word, year))
            status = 429 if word == "A" and year >= 2025 else 200
            ctx.new_page = AsyncMock(return_value=self.search_page(year, self.result_body(year, []), status))
            await original(ctx, word, year, *args)

        with self.browser(), patch.object(k, "check_login_failed", AsyncMock(return_value=False)), \
             patch.object(k, "crawl_year", side_effect=crawl), self.assertRaises(SystemExit) as stop:
            await k.collect_all(self.args, ["A", "B"])
        self.assertEqual(stop.exception.code, k.DEFERRED_EXIT)
        self.assertEqual(order, [("A", 2026), ("A", 2025), ("B", 2026), ("B", 2025), ("B", 2024), ("A", 2024)])
        self.assertEqual(k.cooldown_until(self.runs), 0)
        self.assertEqual(len(json.loads((self.out / "retry_queue.json").read_text())["deferred"]), 2)

    async def test_repeated_limits_pause_before_more_searches(self):
        self.args.cycle_worker = True
        pages = [self.search_page(year, "", 429) for year in (2026, 2025, 2026)]
        with self.browser() as browser, patch.object(k, "check_login_failed", AsyncMock(return_value=False)):
            context = browser.return_value.__aenter__.return_value.chromium.launch.return_value.new_context.return_value
            context.new_page = AsyncMock(side_effect=pages)
            with self.assertRaises(SystemExit) as stop:
                await k.collect_all(self.args, ["A", "B", "C"])
        self.assertEqual(stop.exception.code, k.RATE_LIMIT_EXIT)
        self.assertEqual(context.new_page.await_count, 3)
        self.assertEqual(k.cooldown_until(self.runs), 0)
        self.assertEqual(len(json.loads((self.out / "retry_queue.json").read_text())["deferred"]), 3)

    async def test_filtered_retry_after_preserves_partial_rows_and_stops_other_searches(self):
        self.args.cycle_worker = True
        page = self.search_page(2026, self.result_body(2026, ["21"]), 429, {"retry-after": "120"})
        with self.browser() as browser, patch.object(k, "check_login_failed", AsyncMock(return_value=False)):
            context = browser.return_value.__aenter__.return_value.chromium.launch.return_value.new_context.return_value
            context.new_page = AsyncMock(return_value=page)
            with patch.object(k.time, "time", return_value=1000), self.assertRaises(SystemExit) as stop:
                await k.collect_all(self.args, ["A", "B"])
        self.assertEqual(stop.exception.code, k.RATE_LIMIT_EXIT)
        context.new_page.assert_awaited_once()
        self.assertEqual(k.cooldown_until(self.runs), 1120)
        self.assertEqual(Progress(self.progress.output, k.GROUP_URL).ids, {"21"})
        saved = k.load_year_checkpoint(k.keyword_folder(self.out, "A") / "2026" / "checkpoint.json")
        self.assertFalse(saved["verified_end"])
        self.assertEqual(saved["retry_after"], 1120)

    async def test_partial_503_keeps_valid_records_without_marking_end(self):
        page = self.search_page(2026, self.result_body(2026, ["10"]), status=503)
        event = asyncio.Event()
        state = {"scrolls": 0}
        with patch.object(k, "check_login_failed", AsyncMock(return_value=False)):
            with self.assertRaisesRegex(k.BrowserError, "failed responses: 1"):
                await k.crawl_year(NS(new_page=AsyncMock(return_value=page)), "A", 2026, self.progress,
                                   self.out / "checkpoint.json", state, set(), event)
        self.assertFalse(event.is_set())
        self.assertFalse(state.get("verified_end"))
        self.assertEqual(self.progress.ids, {"10"})

    async def test_filter_timeout_drains_received_result_before_close(self):
        page = self.search_page(2026, self.result_body(2026, ["12"]))
        page.get_by_label.return_value.first.wait_for.side_effect = k.BrowserTimeoutError("filter timeout")
        with patch.object(k, "check_login_failed", AsyncMock(return_value=False)):
            with self.assertRaisesRegex(k.BrowserTimeoutError, "filter timeout"):
                await k.crawl_year(NS(new_page=AsyncMock(return_value=page)), "A", 2026, self.progress,
                                   self.out / "checkpoint.json", {"scrolls": 0}, set(), asyncio.Event())
        self.assertEqual(self.progress.ids, {"12"})
        page.close.assert_awaited_once()

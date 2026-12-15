import asyncio
import json
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "code"))

import crawl_keywords
import run_keyword_cycle
from core.yc2_progress import Progress, save_session_cookies


def mark_batch_merged(command):
    output = Path(command[command.index("--output") + 1])
    items = json.loads(Path(command[command.index("--keywords") + 1]).read_text())["keywords"]
    for item in items:
        for year in range(int(command[command.index("--oldest-year") + 1]),
                          int(command[command.index("--newest-year") + 1]) + 1):
            folder = crawl_keywords.keyword_folder(output, item["keyword"]) / str(year)
            folder.mkdir(parents=True, exist_ok=True)
            crawl_keywords.save_json(folder / "checkpoint.json", {"status": "merged", "verified_end": True})


class SafetyTests(unittest.IsolatedAsyncioTestCase):
    async def crawl_year(self, payloads, state, *, login_wall=False):
        page = SimpleNamespace(
            goto=AsyncMock(), close=AsyncMock(), wait_for_timeout=AsyncMock(), evaluate=AsyncMock(return_value=[0, 10]),
            mouse=SimpleNamespace(move=AsyncMock(), wheel=AsyncMock()),
            on=Mock(), remove_listener=Mock(),
            url="https://www.facebook.com/groups/322453387859386/search/",
            title=AsyncMock(return_value="Facebook"),
            query_selector=AsyncMock(side_effect=[object(), None] if login_wall else None, return_value=None),
        )

        async def select_year(**kwargs):
            listener = page.on.call_args.args[1]
            for payload in payloads:
                listener(SimpleNamespace(
                    status=200, url="https://www.facebook.com/api/graphql/",
                    request=SimpleNamespace(post_data="SearchCometResultsInitialResultsQuery"),
                    text=AsyncMock(return_value=json.dumps(payload)),
                ))

        page.get_by_text = Mock(side_effect=lambda text, **kwargs: SimpleNamespace(first=SimpleNamespace(
            click=select_year if text == "2026" else AsyncMock())))
        if login_wall:
            self.addCleanup(page.get_by_text.assert_not_called)
        page.get_by_label = lambda label: SimpleNamespace(first=SimpleNamespace(wait_for=AsyncMock()))
        context = SimpleNamespace(new_page=AsyncMock(return_value=page))
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp) / "posts.jsonl"
            await crawl_keywords.crawl_year(context, "keyword", 2026, Progress(output, crawl_keywords.GROUP_URL),
                                            output.with_name("checkpoint.json"), state, set(), asyncio.Event())

    async def test_year_without_confirmed_end_stays_incomplete(self):
        state = {"status": "crawling", "scrolls": 0}
        payload = {"data": {"results": {"page_info": {"has_next_page": True}}}}
        with self.assertRaisesRegex(crawl_keywords.BrowserError, "Search end not verified"):
            await self.crawl_year([payload], state)
        self.assertEqual(state["status"], "crawling")

    async def test_damaged_page_cannot_be_hidden_by_later_end(self):
        state = {"status": "crawling", "scrolls": 0}
        terminal = {"data": {"results": {"page_info": {"has_next_page": False}}}}
        with self.assertRaisesRegex(crawl_keywords.BrowserError, "failed responses: 1"):
            await self.crawl_year([{"errors": [{"code": 1}]}, terminal], state)
        await self.crawl_year([terminal], state)
        self.assertTrue(state["verified_end"])

    def test_invalid_session_keeps_existing_cookie_file(self):
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp) / "cookies.json"
            output.write_text("original", encoding="utf-8")
            cookies = [{"domain": ".facebook.com", "name": "c_user", "value": "test"}]
            with self.assertRaises(ValueError):
                save_session_cookies(output, cookies)
            self.assertEqual(output.read_text(encoding="utf-8"), "original")
            cookies.extend([
                {"domain": ".facebook.com", "name": "xs", "value": "test"},
                {"domain": "example.org", "name": "other", "value": "test"},
            ])
            save_session_cookies(output, cookies)
            self.assertEqual([item["name"] for item in json.loads(output.read_text())], ["c_user", "xs"])

    def test_expanding_year_range_crawls_keyword_again(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "keyword").mkdir()
            runs = root / ".runs" / "new_crawl"
            runs.mkdir(parents=True)
            (runs.parent / "final_valid").mkdir()
            (runs.parent / "final_valid" / "clean.jsonl").touch()
            year = datetime.now().year
            state = {"round": 1, "stage": "extract", "completed_ranges": {"term": [[2020, year]]}}
            (runs / "keyword_cycle.json").write_text(json.dumps(state))
            crawls = []

            def run(command, **options):
                if command[4] == "keyword/extract_keywords.py":
                    Path(command[command.index("--output") + 1]).write_text(json.dumps({"keywords": [{"keyword": "term"}]}))
                elif command[4] == "code/crawl_keywords.py":
                    mark_batch_merged(command)
                    crawls.append(command)

            with patch.object(run_keyword_cycle.subprocess, "run", side_effect=run):
                run_keyword_cycle.cycle(root, SimpleNamespace(limit=None, oldest_year=2020, pause_minutes=0, concurrency=1, show=False))
                self.assertEqual(crawls, [])
                run_keyword_cycle.cycle(root, SimpleNamespace(limit=None, oldest_year=2012, pause_minutes=0, concurrency=1, show=False))
            self.assertEqual(len(crawls), 1)
            self.assertIn("2012", crawls[0])

    def test_legacy_round_is_resumed_in_batches_of_ten(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "keyword").mkdir()
            runs = root / ".runs" / "new_crawl"
            output = runs / "yc2_keyword_cycle_000001"
            output.mkdir(parents=True)
            (runs.parent / "final_valid").mkdir()
            (runs.parent / "final_valid" / "clean.jsonl").touch()
            state = {"round": 1, "stage": "crawl", "period": [2012, datetime.now().year]}
            (runs / "keyword_cycle.json").write_text(json.dumps(state))
            saved = {"keywords": [{"keyword": f"term-{number}"} for number in range(100)]}
            (output / "keywords.json").write_text(json.dumps(saved))
            batches = []

            def run(command, **options):
                if command[4] == "keyword/extract_keywords.py":
                    Path(command[command.index("--output") + 1]).write_text(json.dumps(saved))
                elif command[4] == "code/crawl_keywords.py":
                    active = Path(command[command.index("--keywords") + 1])
                    self.assertEqual(active.parent, output)
                    mark_batch_merged(command)
                    batches.append(json.loads(active.read_text())["keywords"])

            with patch.object(run_keyword_cycle.subprocess, "run", side_effect=run):
                run_keyword_cycle.cycle(root, SimpleNamespace(limit=None, oldest_year=2012, pause_minutes=0, concurrency=1, show=False))
            self.assertEqual([len(batch) for batch in batches], [10] * 10)
            self.assertEqual(sum(batches, []), saved["keywords"])


    async def test_completed_keyword_years_need_no_browser_on_resume(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            base = root / "base.jsonl"
            base.touch()
            output = root / "output"
            checkpoint = crawl_keywords.keyword_folder(output, "term") / "2026" / "checkpoint.json"
            checkpoint.parent.mkdir(parents=True)
            checkpoint.write_text(json.dumps({"status": "merged", "verified_end": True}), encoding="utf-8")
            args = SimpleNamespace(output=output, base=base, new_only=True, oldest_year=2026, newest_year=2026)
            with patch.object(crawl_keywords, "async_playwright") as playwright:
                await crawl_keywords.collect_all(args, ["term"])
            playwright.assert_not_called()
            self.assertTrue((output / "validation.json").is_file())

    def test_interrupted_cycle_merges_saved_posts_and_retains_crawl_step(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            runs = root / ".runs" / "new_crawl"
            output = runs / "yc2_keyword_cycle_000003"
            output.mkdir(parents=True)
            (runs.parent / "final_valid").mkdir()
            (runs.parent / "final_valid" / "clean.jsonl").touch()
            checkpoint = runs / "keyword_cycle.json"
            original = {"round": 3, "stage": "crawl", "period": [2012, 2026], "completed_ranges": {}}
            checkpoint.write_text(json.dumps(original), encoding="utf-8")
            (output / "keywords.json").write_text(json.dumps({"keywords": [{"keyword": "term"}]}), encoding="utf-8")
            steps = []

            def run(command, **options):
                steps.append(command[4])
                if command[4] == "code/crawl_keywords.py":
                    self.assertIn("--show", command)
                    self.assertEqual(command[command.index("--concurrency") + 1], "1")
                    raise subprocess.CalledProcessError(1, command)

            args = SimpleNamespace(limit=None, oldest_year=2012, pause_minutes=0, concurrency=1, show=True)
            with patch.object(run_keyword_cycle.subprocess, "run", side_effect=run):
                with self.assertRaises(subprocess.CalledProcessError):
                    run_keyword_cycle.cycle(root, args)
            self.assertEqual(steps, ["code/crawl_keywords.py", "code/merge_runs.py"])
            self.assertEqual(json.loads(checkpoint.read_text(encoding="utf-8")), original)


    async def test_login_form_on_search_page_keeps_year_incomplete(self):
        state = {"status": "crawling", "scrolls": 0}
        with self.assertRaisesRegex(crawl_keywords.FacebookLoginRequired, r"code/login\.py"):
            await self.crawl_year([], state, login_wall=True)
        self.assertEqual(state["status"], "crawling")
        self.assertNotIn("verified_end", state)


    async def test_rate_limit_stops_remaining_keywords_with_one_slot(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            base = root / "base.jsonl"
            base.touch()
            cookies = root / "cookies.json"
            cookies.write_text("[]", encoding="utf-8")
            output = root / "output"
            output.mkdir()
            args = SimpleNamespace(
                output=output, base=base, new_only=True, oldest_year=2026, newest_year=2026,
                concurrency=1, cookies=cookies, show=False,
            )
            context = SimpleNamespace(add_cookies=AsyncMock(), close=AsyncMock())
            browser = SimpleNamespace(new_context=AsyncMock(return_value=context), close=AsyncMock())
            chromium = SimpleNamespace(launch=AsyncMock(return_value=browser))
            manager = AsyncMock()
            manager.__aenter__.return_value = SimpleNamespace(chromium=chromium)

            async def rate_limit(context, keyword, year, progress, checkpoint, state, seen, throttled):
                throttled.set()
                raise crawl_keywords.BrowserError("Facebook rate limit exceeded")

            with patch.object(crawl_keywords, "async_playwright", return_value=manager), \
                 patch.object(crawl_keywords, "crawl_year", side_effect=rate_limit) as crawl_year:
                with self.assertRaisesRegex(SystemExit, "rate limit"):
                    await crawl_keywords.collect_all(args, ["first", "second"])

            chromium.launch.assert_awaited_once()
            crawl_year.assert_awaited_once()
            first = crawl_keywords.keyword_folder(output, "first") / "2026" / "checkpoint.json"
            self.assertEqual(crawl_keywords.load_year_checkpoint(first)["status"], "crawling")
            report = json.loads((output / "retry_queue.json").read_text(encoding="utf-8"))
            self.assertEqual(report["deferred"], [{"keyword": "first", "year": 2026, "reason": "rate_limit"}])

    async def test_local_search_failure_defers_only_one_year(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            base = root / "base.jsonl"
            base.touch()
            cookies = root / "cookies.json"
            cookies.write_text("[]", encoding="utf-8")
            output = root / "output"
            output.mkdir()
            args = SimpleNamespace(
                output=output, base=base, new_only=True, oldest_year=2025, newest_year=2026,
                concurrency=1, cookies=cookies, show=False,
            )
            context = SimpleNamespace(add_cookies=AsyncMock(), close=AsyncMock())
            browser = SimpleNamespace(new_context=AsyncMock(return_value=context), close=AsyncMock())
            manager = AsyncMock()
            manager.__aenter__.return_value = SimpleNamespace(
                chromium=SimpleNamespace(launch=AsyncMock(return_value=browser)),
            )
            attempted = []

            async def crawl(context, keyword, year, progress, checkpoint, state, seen, throttled):
                pair = (keyword, year)
                first_attempt = pair not in attempted
                attempted.append(pair)
                if pair == ("first", 2026) and first_attempt:
                    raise crawl_keywords.BrowserTimeoutError("Filter did not load")
                state.update(status="collected", verified_end=True)

            with patch.object(crawl_keywords, "async_playwright", return_value=manager), \
                 patch.object(crawl_keywords, "crawl_year", side_effect=crawl):
                with self.assertRaisesRegex(SystemExit, "interrupted"):
                    await crawl_keywords.collect_all(args, ["first", "second"])
                self.assertEqual(attempted, [("first", 2026), ("first", 2025), ("second", 2026), ("second", 2025)])
                queue = output / "retry_queue.json"
                self.assertEqual(json.loads(queue.read_text())["deferred"], [
                    {"keyword": "first", "year": 2026, "reason": "search_error"},
                ])
                await crawl_keywords.collect_all(args, ["first", "second"])
                self.assertEqual(attempted[-2:], [("second", 2025), ("first", 2026)])
                self.assertEqual(json.loads(queue.read_text())["deferred"], [])

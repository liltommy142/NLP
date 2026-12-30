import asyncio
import json
import os
import unittest
from contextlib import asynccontextmanager, closing
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch
from urllib.parse import urlencode

from playwright.async_api import async_playwright

from crawler import parse_candidate
from live_pipeline import evaluate_saved, run_live
from main import export_jsonl
from member_feed_scan import scan_member
from storage import FINISHED_CRAWL_STATES, Store

GROUP = "456"
USER = "789"
LINK = f"https://www.facebook.com/groups/{GROUP}/user/{USER}/"


def story(post_id, caption="漢"):
    return {
        "__typename": "Story", "post_id": str(post_id), "actors": [{"id": USER}],
        "message": {"text": caption},
    }


def envelope(nodes, has_next, end=None):
    return {"data": {"node": {"id": GROUP, "group_member_feed": {
        "edges": [{"node": node} for node in nodes],
        "page_info": {"has_next_page": has_next, "end_cursor": end},
    }}}}


class FeedTests(unittest.IsolatedAsyncioTestCase):
    async def test_graphql_initial_page_is_accepted_and_html_duplicate_is_skipped(self):
        first = envelope([story(1)], True, "next")
        terminal = envelope([story(2)], False)
        cases = [
            ({}, [(USER, None, first), (USER, "next", terminal)], "complete", 2, 2),
            ({}, [(USER, None, envelope([], False))], "no_posts", 0, 1),
            (first, [(USER, None, first), (USER, "next", terminal)], "complete", 2, 2),
            ({}, [("777", None, terminal)], "incomplete", None, 0),
        ]
        async with async_playwright() as playwright:
            browser = await playwright.chromium.launch()
            try:
                for initial, responses, status, count, pages in cases:
                    page = await browser.new_page()
                    try:
                        requests = []
                        for index, (member_id, cursor, _) in enumerate(responses):
                            body = urlencode({"variables": json.dumps({
                                "id": GROUP, "memberID": member_id, "feedCursor": cursor,
                            })})
                            requests.append(
                                f'fetch("/api/graphql/?page={index}", {{method:"POST",body:{json.dumps(body)}}})'
                            )
                        document = (
                            f'<script type="application/json">{json.dumps(initial)}</script>'
                            f'<script>{",".join(requests)}</script>'
                        )

                        async def respond(route):
                            if route.request.method == "POST":
                                index = int(route.request.url.rsplit("=", 1)[1])
                                await route.fulfill(json=responses[index][2])
                            else:
                                await route.fulfill(content_type="text/html", body=document)

                        await page.route("**/*", respond)
                        report = await scan_member(page, LINK, max_scrolls=0)
                        self.assertEqual(
                            (report["status"], report["post_number"], report["linked_pages"]),
                            (status, count, pages),
                        )
                    finally:
                        await page.close()
            finally:
                await browser.close()

    async def test_linked_terminal_unlinked_terminal_and_profile_only(self):
        cases = [
            (envelope([{"__typename": "GroupsProfileLinkUnit"}], False), None, "no_posts", 0, False),
            (envelope([story(1)], True, "next"), "next", "complete", 2, False),
            (envelope([story(1)], True, "next"), "other", "incomplete", 2, True),
            ({}, "other", "incomplete", 1, False),
            ({}, None, "incomplete", None, False),
        ]
        async with async_playwright() as playwright:
            browser = await playwright.chromium.launch()
            for initial, incoming, status, count, capped in cases:
                with self.subTest(status=status):
                    page = await browser.new_page()

                    async def respond(route):
                        if route.request.url.endswith("/api/graphql/"):
                            await route.fulfill(json=envelope([story(2)], False))
                            return
                        document = '<script type="application/json">' + json.dumps(initial) + '</script>'
                        if incoming:
                            fields = urlencode({"variables": json.dumps({
                                "id": GROUP, "memberID": USER, "feedCursor": incoming,
                            })})
                            document += (
                                '<script>fetch("/api/graphql/", {method:"POST",'
                                f'body:{json.dumps(fields)}' + '});</script>'
                            )
                        await route.fulfill(content_type="text/html", body=document)

                    await page.route("**/*", respond)
                    report = await scan_member(page, LINK, max_scrolls=0)
                    self.assertEqual(report["status"], status)
                    self.assertEqual(report["post_number"], count)
                    self.assertEqual(report["hit_scroll_limit"], capped)
                    await page.close()
            await browser.close()


class ResumeTests(unittest.TestCase):
    def test_export_only_uses_saved_scores_while_the_crawl_lock_is_held(self):
        import fcntl

        with TemporaryDirectory() as root:
            database = Path(root) / "yc3.sqlite3"
            output = Path(root) / "result.jsonl"
            second = LINK.replace(f"/user/{USER}/", "/user/1234/")
            args = SimpleNamespace(database=database, output=output, export_only=True)
            with closing(Store(database)) as store, database.with_suffix(".sqlite3.lock").open("a") as lock:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                store.add_users([
                    {"user_id": USER, "user_link": LINK},
                    {"user_id": "1234", "user_link": second},
                ])
                with store.db:
                    store.db.execute("""
                        UPDATE users SET post_number=1,ocr_status='completed',percent=0.8 WHERE user_id=?
                    """, (USER,))
                with patch("live_pipeline.crawl") as crawl, patch("live_pipeline.evaluate_saved") as ocr:
                    result = run_live(args)
                    crawl.assert_not_called()
                    ocr.assert_not_called()
            selected = {"user_link": LINK, "post_number": 1, "percent": 0.8}
            self.assertEqual(json.loads(output.read_text()), selected)
            self.assertEqual([json.loads(line) for line in Path(result["all_output"]).read_text().splitlines()], [
                selected, {"user_link": second, "post_number": None, "percent": None},
            ])

    def test_parallel_scores_while_member_discovery_and_feeds_continue(self):
        ocr_started, second_feed_started = Event(), Event()
        context = SimpleNamespace(add_cookies=AsyncMock(), new_page=AsyncMock(
            side_effect=lambda: SimpleNamespace(close=AsyncMock())
        ))
        browser = SimpleNamespace(new_context=AsyncMock(return_value=context), close=AsyncMock())

        @asynccontextmanager
        async def playwright():
            yield SimpleNamespace(chromium=SimpleNamespace(launch=AsyncMock(return_value=browser)))

        second_link = LINK.replace(f"/user/{USER}/", "/user/1234/")

        async def discover(_page, store, *_limits, **_options):
            store.add_users([{"user_id": USER, "user_link": LINK}])
            self.assertTrue(await asyncio.to_thread(ocr_started.wait, 5))
            store.add_users([{"user_id": "1234", "user_link": second_link}])
            return {"observed": 2, "stop_reason": "no_new_links"}

        async def scan(_page, url, _budget, on_page):
            report = {"hit_scroll_limit": False, "stop_reason": "terminal_page"}
            if url == second_link:
                second_feed_started.set()
                return {**report, "status": "no_posts"}
            post, _ = parse_candidate(story(1), GROUP, USER, scoped=True)
            on_page([{**post, "image_urls": ["https://images.fbcdn.net/test.jpg"]}])
            return {**report, "status": "complete"}

        def score(_client, post, _model):
            ocr_started.set()
            self.assertTrue(second_feed_started.wait(6))
            return {**post, "status": "completed", "similarity": 0.8}

        client = SimpleNamespace(base_url="https://example.com/", close=Mock())
        with TemporaryDirectory() as root:
            args = SimpleNamespace(
                database=Path(root) / "yc3.sqlite3", output=Path(root) / "result.jsonl",
                parallel=True, ocr_only=False, collect_only=False, members_only=False,
                cookies=None, member_url=None, member_scrolls=None, member_limit=None,
                resume_members=True, post_scrolls=30, show=False,
            )
            with (patch.dict(os.environ, {"QWEN_MODEL": "test"}),
                  patch("live_pipeline.load_cookies", return_value=[]),
                  patch("live_pipeline.async_playwright", playwright),
                  patch("live_pipeline.discover_members", side_effect=discover),
                  patch("live_pipeline.scan_member", side_effect=scan),
                  patch("live_pipeline.create_ocr_client", return_value=client),
                  patch("live_pipeline.score_feed_post", side_effect=score)):
                report = run_live(args)
            self.assertEqual(report["crawl_states"], {"complete": 1, "no_posts": 1})
            self.assertEqual(report["exported_users"], 1)
            self.assertEqual(json.loads(args.output.read_text()), {
                "user_link": LINK, "post_number": 1, "percent": 0.8,
            })
            all_output = Path(report["all_output"])
            self.assertEqual(all_output.name, "result_all.jsonl")
            self.assertEqual([json.loads(line) for line in all_output.read_text().splitlines()], [
                {"user_link": LINK, "post_number": 1, "percent": 0.8},
                {"user_link": second_link, "post_number": 0, "percent": 0},
            ])

    def test_nullable_counts_track_completed_phases(self):
        with TemporaryDirectory() as root:
            database = Path(root) / "yc3.sqlite3"
            with closing(Store(database)) as store:
                store.add_users([{"user_id": USER, "user_link": LINK}])
                self.assertIsNone(store.users(USER)[0]["post_number"])
                store.start(USER)
                post, _ = parse_candidate(story(1, "hello"), GROUP, USER, scoped=True)
                store.save_posts(USER, [post])
                self.assertIsNone(store.users(USER)[0]["post_number"])
                report = {"status": "complete", "stop_reason": "terminal_page", "hit_scroll_limit": False}
                store.finish(USER, report, 30, {"1"})
                self.assertEqual(store.users(USER)[0]["post_number"], 0)
                self.assertIsNone(store.users(USER)[0]["percent"])
                self.assertEqual(evaluate_saved(store), [])
                self.assertEqual(store.users(USER)[0]["percent"], 0)
                with store.db:
                    store.db.execute("UPDATE users SET percent=NULL WHERE user_id=?", (USER,))
            with closing(Store(database)) as store:
                self.assertEqual(store.users(USER)[0]["percent"], 0)
                store.save_summary(USER, {"status": "incomplete", "percent": None})
                self.assertIsNone(store.users(USER)[0]["percent"])

    def test_partial_feed_finishes_with_a_verified_non_han_post(self):
        with TemporaryDirectory() as root:
            database = Path(root) / "yc3.sqlite3"
            with closing(Store(database)) as store:
                store.add_users([{"user_id": USER, "user_link": LINK}])
                post, _ = parse_candidate(story(1, "hello"), GROUP, USER, scoped=True)
                store.save_posts(USER, [post])
                report = {"status": "incomplete", "stop_reason": "pagination_stalled", "hit_scroll_limit": False}
                self.assertEqual(store.finish(USER, report, 30, set()), "partial_complete")
                self.assertEqual(store.users(USER)[0]["post_number"], 0)
                with store.db:
                    store.db.execute("UPDATE users SET crawl_state='incomplete' WHERE user_id=?", (USER,))
            with closing(Store(database)) as store:
                row = store.users(USER)[0]
                self.assertIn(row["crawl_state"], FINISHED_CRAWL_STATES)
                self.assertEqual(row["crawl_state"], "partial_complete")
                self.assertEqual(row["stop_reason"], "pagination_stalled")
                self.assertEqual(row["hit_scroll_limit"], 0)

    def test_scroll_cap_completes_even_without_posts_and_updates_existing_checkpoint(self):
        with TemporaryDirectory() as root:
            database = Path(root) / "yc3.sqlite3"
            report = {"status": "incomplete", "stop_reason": "scroll_limit", "hit_scroll_limit": True}
            with closing(Store(database)) as store:
                store.add_users([{"user_id": USER, "user_link": LINK}])
                other_error = {"status": "incomplete", "stop_reason": "pagination_stalled", "hit_scroll_limit": False}
                self.assertEqual(store.finish(USER, other_error, 30, set()), "incomplete")
                self.assertEqual(store.finish(USER, report, 30, set()), "capped_complete")
                with store.db:
                    store.db.execute("UPDATE users SET crawl_state='incomplete' WHERE user_id=?", (USER,))
            with closing(Store(database)) as store:
                row = store.users(USER)[0]
                self.assertEqual(row["crawl_state"], "capped_complete")
                self.assertEqual(row["post_number"], 0)
                self.assertEqual(row["hit_scroll_limit"], 1)

    def test_partial_feed_exports_observed_count_and_reuses_scores(self):
        with TemporaryDirectory() as root:
            database = Path(root) / "yc3.sqlite3"
            output = Path(root) / "result.jsonl"
            with closing(Store(database)) as store:
                store.add_users([{"user_id": USER, "user_link": LINK}])
                posts = [parse_candidate(story(index), GROUP, USER, scoped=True)[0] for index in range(1, 13)]
                for post in posts:
                    post["image_urls"] = ["https://images.fbcdn.net/test.jpg"]
                store.save_posts(USER, posts)
                store.finish(USER, {"status": "incomplete", "stop_reason": "scroll_limit",
                                    "hit_scroll_limit": True}, 3, set())
            with closing(Store(database)) as store:
                row = store.users(USER)[0]
                self.assertEqual(row["post_number"], 12)
                self.assertEqual(row["crawl_state"], "capped_complete")
                self.assertEqual(row["hit_scroll_limit"], 1)
                self.assertEqual(row["scroll_budget"], 3)

                def score(_client, post, _model):
                    score = 1.0 if int(post["post_id"]) >= 3 else 0.0
                    return {**post, "status": "completed", "similarity": score}

                client = SimpleNamespace(base_url="https://example.com/", close=Mock())
                with (patch.dict(os.environ, {"QWEN_MODEL": "test"}),
                      patch("live_pipeline.create_ocr_client", return_value=client),
                      patch("live_pipeline.score_feed_post", side_effect=score) as ocr):
                    self.assertEqual(export_jsonl(evaluate_saved(store), output), 1)
                    self.assertEqual(ocr.call_count, 12)

                new_client = SimpleNamespace(base_url="https://openrouter.ai/api/v1/", close=Mock())
                with (patch.dict(os.environ, {"QWEN_MODEL": "qwen/new-model"}),
                      patch("live_pipeline.create_ocr_client", return_value=new_client) as create_client,
                      patch("live_pipeline.score_feed_post", side_effect=score) as ocr):
                    self.assertEqual(export_jsonl(evaluate_saved(store), output), 1)
                    create_client.assert_not_called()
                    ocr.assert_not_called()

                    updated_post = {**posts[0], "caption": "新的文章"}
                    store.save_posts(USER, [updated_post])
                    self.assertEqual(export_jsonl(evaluate_saved(store), output), 1)
                    create_client.assert_called_once()
                    ocr.assert_called_once_with(new_client, updated_post, "qwen/new-model")
                self.assertEqual(json.loads(output.read_text()), {
                    "user_link": LINK, "post_number": 12, "percent": 1.0,
                })

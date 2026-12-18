"""Exercise automatic chronological batches in one offline Chromium tab."""

import asyncio
import json
import logging
import os
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch
from urllib.parse import parse_qs

from playwright.async_api import Error as BrowserError, Response, async_playwright

from yc2_v2.config import load_config
from yc2_v2.crawler import FEED_QUERY
from yc2_v2.storage import Store
from yc2_v2.workers import Options, Pair

from .test_feed import GROUP, ROOT, feed


@unittest.skipUnless(os.getenv("YC2_V2_BROWSER_TEST") == "1", "set YC2_V2_BROWSER_TEST=1")
class ContinuousBrowserTests(unittest.IsolatedAsyncioTestCase):
    async def test_cold_resume_keeps_prefetch_and_scroll_in_one_tab(self):
        await self.run_feed(lose_second_body=False)

    async def test_reopen_uses_last_committed_cursor_after_missing_response_body(self):
        await self.run_feed(lose_second_body=True)

    async def run_feed(self, *, lose_second_body):
        config = load_config(ROOT / "config.example.toml")
        config = replace(config, target_posts=3, crawl=replace(config.crawl, page_pause_seconds=.1))
        database = Path(self.enterContext(tempfile.TemporaryDirectory())) / "test.sqlite3"
        stream = "feed_chronological"
        saved = self.enterContext(Store(database, GROUP))
        with saved.db:
            saved.db.execute("INSERT INTO checkpoints VALUES(?, 'resume', 0, 0)", (stream,))

        # Observe the committed post and checkpoint together from a separate connection.
        commits = []

        def inserted(post):
            commits.append((post.post_id, saved.count, saved.cursor(stream)))

        landing = config.group_url + "?sorting_setting=CHRONOLOGICAL"
        graphql = "https://www.facebook.com/api/graphql/"
        variables = {"groupID": GROUP, "sortingSetting": "CHRONOLOGICAL"}
        html = f"""
            <script>
                async function nextPage(cursor) {{
                    const body = new URLSearchParams({{
                        fb_api_req_friendly_name: {json.dumps(FEED_QUERY)},
                        variables: JSON.stringify({{...{json.dumps(variables)}, cursor}})
                    }});
                    const response = await fetch("/api/graphql/", {{method: "POST", body}});
                    return (await response.json()).data.node.group_feed.page_info.end_cursor;
                }}
                const prefetched = nextPage("head").then(nextPage);
                addEventListener("keydown", event => {{
                    if (event.key === "PageDown") prefetched.then(nextPage);
                }}, {{once: true}});
            </script>
            <script defer src="/ready.js"></script>
        """
        replies = {"resume": feed(42), "P1": feed(43, end="P2"), "P2": feed(44, end="P3")}
        tabs = []
        documents = []
        requests = []
        prefetched = asyncio.Event()

        async def respond(route):
            request = route.request
            if request.resource_type == "document" and request.url == landing:
                documents.append(request.frame.page)
                await route.fulfill(content_type="text/html", body=html)
            elif request.method == "POST" and request.url == graphql:
                # The context route sees the collector's first-request cursor override.
                data = json.loads(parse_qs(request.post_data)["variables"][0])
                requests.append((request.frame.page, data))
                await route.fulfill(json=replies.get(data["cursor"], feed(end="")))
            elif request.url == "https://www.facebook.com/ready.js":
                # Queue both responses before the first one-page batch can finish.
                await prefetched.wait()
                await route.fulfill(content_type="text/javascript", body="")
            else:
                await route.abort()

        def received(response):
            if response.url == graphql and len(requests) == 2:
                prefetched.set()

        if lose_second_body:
            original = Response.text
            reads = 0

            async def read(response):
                nonlocal reads
                if response.url == graphql:
                    reads += 1
                    if reads == 2:
                        raise BrowserError("Simulated missing response body")
                return await original(response)

            self.enterContext(patch.object(Response, "text", read))

        async with async_playwright() as playwright:
            try:
                browser = await playwright.chromium.launch(chromium_sandbox=True)
            except BrowserError as exc:
                if "Executable doesn't exist" in str(exc):
                    self.skipTest("Playwright Chromium is not installed")
                raise
            try:
                context = await browser.new_context(offline=True, service_workers="block")
                await context.route("**/*", respond)
                context.on("page", lambda page: tabs.append(page))
                context.on("response", received)
                logger = logging.getLogger("continuous-browser-test")
                with Store(database, GROUP, on_insert=inserted) as store, self.assertLogs(logger) as logs:
                    pair = Pair(config, store, Options(0, 0, (), True, feed_pages=1), logger)
                    result = await asyncio.wait_for(pair.run(context), 20)
                self.assertEqual(result, "target reached")
                self.assertFalse(context.pages)
            finally:
                await browser.close()

        self.assertEqual(len(tabs), 2 if lose_second_body else 1)
        self.assertEqual(documents, tabs)
        expected = [(tabs[0], variables | {"cursor": c}) for c in ("resume", "P1")]
        if lose_second_body:
            expected.append((tabs[1], variables | {"cursor": "P1"}))
        expected.append((tabs[-1], variables | {"cursor": "P2"}))
        self.assertEqual(requests, expected)
        self.assertEqual(sum(r.msg == "initial HTML" for r in logs.records), len(tabs))
        self.assertEqual(sum(r.msg == "feed read retry" for r in logs.records), int(lose_second_body))
        self.assertEqual([r.fields["feed_pages"] for r in logs.records if r.msg == "batch saved"], [1, 1, 1])
        self.assertEqual(commits, [
            ("42", 1, ("P1", False)), ("43", 2, ("P2", False)), ("44", 3, ("P3", False)),
        ])
        self.assertEqual([p.post_id for p in saved.posts()], ["42", "43", "44"])
        self.assertEqual(saved.status()[stream]["pages"], 3)
        self.assertEqual(saved.cursor(), ("", False))

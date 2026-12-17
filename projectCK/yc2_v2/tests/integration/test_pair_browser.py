"""Exercise both workers against synthetic pages in offline Chromium."""

import asyncio
import json
import logging
import os
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from urllib.parse import urlencode

from playwright.async_api import Error as BrowserError, async_playwright

from yc2_v2.config import load_config
from yc2_v2.legacy import import_archives
from yc2_v2.storage import Store
from yc2_v2.workers import Options, Pair


@unittest.skipUnless(os.getenv("YC2_V2_BROWSER_TEST") == "1", "set YC2_V2_BROWSER_TEST=1")
class PairBrowserTests(unittest.IsolatedAsyncioTestCase):
    async def test_two_tabs_recover_legacy_and_add_new_post_without_touching_feed(self):
        config = load_config(Path(__file__).resolve().parents[2] / "config.example.toml")
        config = replace(config, crawl=replace(config.crawl, max_idle_scrolls=1, page_pause_seconds=.01))
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        store = self.enterContext(Store(root / "test.sqlite3", config.group_id))
        with store.db:
            store.db.execute("INSERT INTO checkpoints VALUES('feed','resume',0,0)")
        old = dict(post_id="42", url=config.group_url + "posts/42/", caption="書法同好",
                   date="2026/01/01", author="Test")
        archive = root / "old.jsonl"
        archive.write_text(json.dumps(old) + "\n", encoding="utf-8")
        import_archives(store, [archive])

        def story(pid):
            return {
                "__typename": "Story", "post_id": pid, "group_id": config.group_id,
                "actors": [{"name": "Test"}], "creation_time": 1767225600,
                "message": {"text": "書法同好"}, "attachments": [{"media": {
                    "__typename": "Photo", "image": {"uri": "https://scontent.fbcdn.net/test.jpg", "width": 800},
                }}],
            }

        options = Options(searches=1, urls=1, keywords=("楷書",), auto=False)
        pair = Pair(config, store, options, logging.getLogger("pair-browser-test"))
        search = config.group_url + "search/?" + urlencode({"q": "楷書"})
        documents = {
            search: {"data": {"results": {"edges": [{"node": story("42")}, {"node": story("43")}]}}},
            old["url"]: {"data": {"node": story("42")}},
        }
        visited = {}
        served = []
        both_started = asyncio.Event()

        async def respond(route):
            request = route.request
            if request.resource_type != "document" or request.url not in documents:
                await route.abort()
                return
            visited[request.url] = request.frame.page
            # Neither navigation can finish until both are in flight.
            if len(visited) == 2:
                both_started.set()
            await both_started.wait()
            body = f'<script type="application/json">{json.dumps(documents[request.url])}</script>'
            await route.fulfill(content_type="text/html", body=body)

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
                context.on("response", lambda response: served.append(response.url))
                result = await asyncio.wait_for(pair.run(context), 20)
                self.assertEqual(result, "batch finished")
                self.assertFalse(context.pages)
            finally:
                await browser.close()

        self.assertCountEqual(served, documents)
        self.assertIsNot(visited[search], visited[old["url"]])
        self.assertEqual(store.cursor(), ("resume", False))
        self.assertEqual(dict(store.db.execute("SELECT post_id,source FROM posts")), {"42": "url", "43": "search"})
        self.assertEqual(store.legacy_status()["recovered"], 1)
        self.assertEqual(pair.stats["new_posts"], 1)
        self.assertEqual(pair.stats["known_ids"], 1)
        self.assertEqual([post.photo_width for post in store.posts()], [800, 800])

"""Exercise chronological feed collection in offline Chromium."""

import asyncio
import json
import logging
import os
import tempfile
import unittest
from pathlib import Path
from urllib.parse import parse_qs, urlencode

from playwright.async_api import Error as BrowserError, async_playwright

from yc2_v2.config import load_config
from yc2_v2.crawler import FEED_QUERY, FeedCollector
from yc2_v2.models import CrawlPlan
from yc2_v2.policy import AccessPolicy, PageBudgetExhausted
from yc2_v2.storage import Store

from .test_feed import GROUP, ROOT, feed


@unittest.skipUnless(os.getenv("YC2_V2_BROWSER_TEST") == "1", "set YC2_V2_BROWSER_TEST=1")
class ChronologicalBrowserTests(unittest.IsolatedAsyncioTestCase):
    async def test_chronological_end_keeps_regular_feed_cursor(self):
        config = load_config(ROOT / "config.example.toml")
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        store = self.enterContext(Store(root / "test.sqlite3", GROUP))
        with store.db:
            store.db.execute("INSERT INTO checkpoints VALUES('feed','resume',0,0)")

        landing = config.group_url + "?sorting_setting=CHRONOLOGICAL"
        graphql = "https://www.facebook.com/api/graphql/"
        variables = {"groupID": GROUP, "cursor": "start", "sortingSetting": "CHRONOLOGICAL"}
        body = urlencode({"fb_api_req_friendly_name": FEED_QUERY, "variables": json.dumps(variables)})
        html = f"""
            <script>fetch("/api/graphql/", {{method: "POST", body: {json.dumps(body)}}})</script>
            <script defer src="/ready.js"></script>
        """
        seen = []
        fetched = asyncio.Event()

        async def respond(route):
            request = route.request
            if request.resource_type == "document" and request.url == landing:
                await route.fulfill(content_type="text/html", body=html)
            elif request.method == "POST" and request.url == graphql:
                seen.append(json.loads(parse_qs(request.post_data)["variables"][0]))
                if len(seen) == 1:
                    await route.fulfill(json=feed(42, end="history"))
                else:
                    await route.fulfill(json=feed(43, end=""))
            elif request.url == "https://www.facebook.com/ready.js":
                # Hold DOMContentLoaded until Chromium has received the feed response.
                await fetched.wait()
                await route.fulfill(content_type="text/javascript", body="")
            else:
                await route.abort()

        async def session(playwright):
            try:
                browser = await playwright.chromium.launch(chromium_sandbox=True)
            except BrowserError as exc:
                if "Executable doesn't exist" in str(exc):
                    self.skipTest("Playwright Chromium is not installed")
                raise
            try:
                context = await browser.new_context(offline=True, service_workers="block")
                await context.route("**/*", respond)
                context.on("response", lambda res: res.url == graphql and fetched.set())
                plan = CrawlPlan(1, 0, 20, 1, 1, stream="feed_chronological")
                policy = AccessPolicy(store, plan.max_pages, plan.max_minutes)
                collector = FeedCollector(config, store, plan, policy, logging.getLogger("chrono-browser-test"))
                result = await asyncio.wait_for(collector.run(context), 20)
                self.assertFalse(context.pages)
                return result
            finally:
                await browser.close()

        async with async_playwright() as playwright:
            with self.assertRaises(PageBudgetExhausted):
                await session(playwright)
            self.assertEqual(store.cursor("feed_chronological"), ("history", False))
            fetched.clear()
            result = await session(playwright)

        self.assertEqual(result, "feed ended")
        self.assertEqual(seen, [variables, variables | {"cursor": "history"}])
        self.assertEqual([post.post_id for post in store.posts()], ["42", "43"])
        self.assertEqual(store.cursor(), ("resume", False))
        self.assertEqual(store.cursor("feed_chronological"), ("", True))

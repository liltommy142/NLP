"""Exercise a preloaded group feed followed by a rate limit in offline Chromium."""

import asyncio
import json
import logging
import os
import tempfile
import time
import unittest
from pathlib import Path
from urllib.parse import urlencode

from playwright.async_api import Error as BrowserError, async_playwright

from yc2_v2.config import load_config
from yc2_v2.crawler import FEED_QUERY, FeedCollector
from yc2_v2.models import CrawlPlan
from yc2_v2.policy import AccessPolicy, RateLimited
from yc2_v2.storage import Store

from .test_feed import GROUP, ROOT, feed


@unittest.skipUnless(os.getenv("YC2_V2_BROWSER_TEST") == "1", "set YC2_V2_BROWSER_TEST=1")
class LandingBrowserTests(unittest.IsolatedAsyncioTestCase):
    async def test_landing_post_survives_first_pagination_rate_limit(self):
        config = load_config(ROOT / "config.example.toml")
        database = Path(self.enterContext(tempfile.TemporaryDirectory())) / "test.sqlite3"
        landing = config.group_url + "?sorting_setting=CHRONOLOGICAL"
        graphql = "https://www.facebook.com/api/graphql/"
        preload = {"require": [[{"__bbox": {"result": feed(42)}}]]}
        variables = {"groupID": GROUP, "cursor": "P1", "sortingSetting": "CHRONOLOGICAL"}
        body = urlencode({"fb_api_req_friendly_name": FEED_QUERY, "variables": json.dumps(variables)})
        html = f"""
            <script id="initial" type="application/json">{json.dumps(preload)}</script>
            <script>document.getElementById("initial").remove()</script>
            <script>fetch("/api/graphql/", {{method: "POST", body: {json.dumps(body)}}})</script>
            <script defer src="/ready.js"></script>
        """
        fetched = asyncio.Event()

        async def respond(route):
            request = route.request
            if request.resource_type == "document" and request.url == landing:
                await route.fulfill(content_type="text/html", body=html)
            elif request.method == "POST" and request.url == graphql:
                await route.fulfill(status=200, json={"errors": [{"code": 1675004}]})
            elif request.url == "https://www.facebook.com/ready.js":
                # Queue the rate limit before DOMContentLoaded so collection must handle both.
                await fetched.wait()
                await route.fulfill(content_type="text/javascript", body="")
            else:
                await route.abort()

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
                context.on("response", lambda res: res.url == graphql and fetched.set())
                plan = CrawlPlan(1, 0, 20, 1, 1, stream="feed_chronological")
                with Store(database, GROUP) as store:
                    policy = AccessPolicy(store, plan.max_pages, plan.max_minutes)
                    collector = FeedCollector(config, store, plan, policy, logging.getLogger("landing-browser-test"))
                    with self.assertRaisesRegex(RateLimited, "1675004"):
                        await asyncio.wait_for(collector.run(context), 20)
                self.assertFalse(context.pages)
            finally:
                await browser.close()

        with Store(database, GROUP) as saved:
            self.assertEqual([(p.post_id, p.photo_width, p.photo_format) for p in saved.posts()],
                             [("42", 800, "jpg")])
            self.assertEqual(saved.cursor("feed_chronological"), ("", False))
            self.assertEqual(saved.cursor(), ("", False))
            self.assertGreater(saved.status()["cooldown_until"], time.time())

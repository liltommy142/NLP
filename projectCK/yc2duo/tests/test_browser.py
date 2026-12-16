"""Exercise real Playwright events with all requests fulfilled by local fixtures."""
import asyncio
import json
import os
import unittest
from urllib.parse import parse_qs, urlencode
from unittest.mock import patch

from playwright.async_api import async_playwright
from test_duo import Collector, Fixture, duo, feed


@unittest.skipUnless(os.getenv("DUO_BROWSER_TEST") == "1", "requires sandboxed Chromium")
class BrowserTests(Fixture, unittest.IsolatedAsyncioTestCase):
    async def test_two_feeds_offline_and_resume(self):
        barrier = asyncio.Barrier(2)
        async with async_playwright() as pw:
            async def one(store):
                browser = await pw.chromium.launch(
                    chromium_sandbox=True, executable_path=os.environ.get("DUO_TEST_CHROMIUM")
                )
                try:
                    context = await browser.new_context(offline=True)
                    gid = store.gid
                    inputs = []
                    async def respond(route):
                        if route.request.resource_type == "document":
                            if not inputs:
                                await asyncio.wait_for(barrier.wait(), 15)
                            body = urlencode({"fb_api_req_friendly_name": "GroupsCometFeedRegularStoriesPaginationQuery",
                                              "variables": json.dumps(dict(groupID=gid, cursor="start"))})
                            html = f'<script>fetch("/api/graphql/",{{method:"POST",body:{json.dumps(body)}}})</script>'
                            await route.fulfill(content_type="text/html", body=html)
                        elif "graphql" in route.request.url:
                            data = json.loads(parse_qs(route.request.post_data)["variables"][0])
                            inputs.append(data["cursor"])
                            await route.fulfill(json=feed(gid, [len(inputs)], "cursor-" + str(len(inputs))))
                        else:
                            await route.abort()
                    await context.route("**/*", respond)
                    with store.db:
                        store.set("cursor", "resume")
                    for goal in (1, 2):
                        await asyncio.wait_for(Collector(store, self.session, goal).run(context), 30)
                        self.assertEqual(store.count, goal)
                        self.assertEqual(store.get("cursor"), "cursor-" + str(goal))
                    self.assertEqual(inputs, ["resume", "cursor-1"])
                finally:
                    await browser.close()
            await asyncio.gather(one(self.a), one(self.b))


@unittest.skipUnless(os.getenv("DUO_BROWSER_TEST") == "1", "requires sandboxed Chromium")
class WorkerBrowserTests(Fixture, unittest.TestCase):
    def test_production_workers_start_chromium_offline(self):
        cookie_file = self.root / "cookies.json"
        cookie_file.write_text(json.dumps([
            {"name": name, "value": "offline-test", "domain": ".facebook.com"}
            for name in ("c_user", "xs")
        ]), encoding="utf-8")
        selected = duo.settings()
        goals = {group["id"]: 0 for group in selected.values()}
        with patch.object(duo, "BASE", self.root), patch.object(duo, "SESSION", self.session.folder):
            results, paused, interrupted = duo.supervise(selected, goals, False, cookie_file, True)
        self.assertFalse(paused or interrupted)
        self.assertEqual(set(results), {"A", "B"})
        self.assertTrue(all(reason.startswith("Offline Chromium OK") for reason in results.values()), results)

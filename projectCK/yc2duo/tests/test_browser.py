"""Exercise real Playwright events with all requests fulfilled by local fixtures."""
import asyncio
import json
import os
import unittest
from urllib.parse import parse_qs, urlencode

from playwright.async_api import async_playwright
from test_duo import Collector, Fixture, feed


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

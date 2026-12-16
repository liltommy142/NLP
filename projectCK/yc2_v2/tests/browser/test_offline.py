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
from yc2_v2.crawler import FeedCollector
from yc2_v2.models import CrawlPlan
from yc2_v2.policy import AccessPolicy
from yc2_v2.storage import Store


ROOT = Path(__file__).resolve().parents[2]
GROUP = "322453387859386"


def payload(pid, cursor):
    story = {
        "__typename": "Story",
        "id": str(pid),
        "group_id": GROUP,
        "actors": [{"name": "Author"}],
        "creation_time": 1767225600,
        "comet_sections": {"content": {"story": {
            "message": {"text": "書法同好"},
            "attachments": [{"media": {"__typename": "Photo", "image": {
                "uri": "https://scontent.fbcdn.net/photo.jpg", "width": 600,
            }}}],
        }}},
    }
    return {"data": {"node": {"id": GROUP, "group_feed": {
        "edges": [{"node": story}],
        "page_info": {"has_next_page": True, "end_cursor": cursor},
    }}}}


@unittest.skipUnless(os.getenv("YC2_V2_BROWSER_TEST") == "1", "set YC2_V2_BROWSER_TEST=1")
class BrowserTests(unittest.IsolatedAsyncioTestCase):
    async def test_offline_feed_injects_saved_cursor(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        store = Store(Path(temporary.name) / "crawler.sqlite3", GROUP)
        self.addCleanup(store.close)
        with store.db:
            store.db.execute("INSERT INTO checkpoints VALUES('feed','resume',0,0)")
        config = load_config(ROOT / "config.example.toml")
        seen = []
        async with async_playwright() as playwright:
            try:
                browser = await playwright.chromium.launch(chromium_sandbox=True)
            except BrowserError as exc:
                if "Executable doesn't exist" in str(exc):
                    self.skipTest("Playwright Chromium is not installed")
                raise
            self.addAsyncCleanup(browser.close)
            context = await browser.new_context(offline=True)

            async def respond(route):
                request = route.request
                if request.resource_type == "document":
                    variables = json.dumps({"groupID": GROUP, "cursor": "start"})
                    body = urlencode({
                        "fb_api_req_friendly_name": "GroupsCometFeedRegularStoriesPaginationQuery",
                        "variables": variables,
                    })
                    html = f'<script>fetch("/api/graphql/",{{method:"POST",body:{json.dumps(body)}}})</script>'
                    await route.fulfill(content_type="text/html", body=html)
                elif "graphql" in request.url:
                    variables = json.loads(parse_qs(request.post_data)["variables"][0])
                    seen.append(variables["cursor"])
                    await route.fulfill(json=payload(1, "next"))
                else:
                    await route.abort()

            await context.route("**/*", respond)
            plan = CrawlPlan(1, 0, 1, 2, 1)
            policy = AccessPolicy(store, 2, 1)
            logger = logging.getLogger("browser-test")
            result = await asyncio.wait_for(FeedCollector(config, store, plan, policy, logger).run(context), 20)
        self.assertEqual(result, "target reached")
        self.assertEqual(seen, ["resume"])
        self.assertEqual(store.count, 1)
        self.assertEqual(store.cursor(), ("next", False))


if __name__ == "__main__":
    unittest.main()

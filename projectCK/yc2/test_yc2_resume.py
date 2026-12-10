import asyncio
import base64
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from urllib.parse import urlencode

import crawler
from yc2_progress import Progress


def post(number):
    pid = base64.b64encode(f"Post:{1000000000 + number}".encode()).decode()
    return {"node": {"id": pid, "comet_sections": {"content": {
        "story": {"message": {"text": f"Nội dung {number}"}}
    }, "context_layout": {"story": {"comet_sections": {
        "actor_photo": {"story": {"actors": [{"name": f"Người viết {number}"}]}},
        "metadata": [{"story": {"creation_time": 1704065400}}],
    }}}}}}


class Response:
    url = "https://www.facebook.com/api/graphql/"
    status = 200

    def __init__(self, cursor, next_cursor, *numbers, malformed=False):
        self.request = SimpleNamespace(method="POST", post_data=urlencode({
            "fb_api_req_friendly_name": "GroupsCometFeedRegularStoriesPaginationQuery",
            "variables": json.dumps({"cursor": cursor}),
        }))
        self.body = json.dumps({
            "edges": [post(number) for number in numbers],
            "page_info": {"end_cursor": next_cursor},
        }) + ("\nbroken" if malformed else "")

    async def text(self):
        await asyncio.sleep(0)
        return self.body


class ResumeTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.output = Path(directory.name) / "posts.jsonl"

    def progress(self, dry_run=False):
        return Progress(self.output, crawler.GROUP_URL, dry_run)

    async def test_cumulative_target_partial_page_and_restart(self):
        progress = self.progress()
        first = crawler.State("start", progress)
        with patch.object(crawler, "TARGET_POSTS", 3):
            await crawler.handle_response(Response("start", "page2", 1, 2), first, None)
            self.assertEqual((first.total, progress.load_cursor()), (2, "page2"))

            second = crawler.State(progress.load_cursor(), progress)
            page = Response("browser-cursor", "page3", 2, 3, 4)
            second.injected_request = page.request
            await crawler.handle_response(page, second, None)
            self.assertTrue(second.stop)
            self.assertEqual((second.total, progress.load_cursor()), (3, "page2"))

        # A new process rebuilds the index from JSONL and replays the partial page.
        reopened = self.progress()
        third = crawler.State(reopened.load_cursor(), reopened)
        with patch.object(crawler, "TARGET_POSTS", 5):
            await crawler.handle_response(Response("page2", "page3", 2, 3, 4), third, None)
            await crawler.handle_response(Response("page3", "page4", 4, 5), third, None)
        self.assertTrue(third.stop)
        self.assertEqual((third.total, reopened.load_cursor()), (5, "page4"))
        rows = [json.loads(line) for line in self.output.read_text(encoding="utf-8").splitlines()]
        self.assertEqual(len({row["post_id"] for row in rows}), 5)
        self.assertEqual({row["caption"] for row in rows}, {f"Nội dung {n}" for n in range(1, 6)})
        self.assertEqual({row["author"] for row in rows}, {f"Người viết {n}" for n in range(1, 6)})
        self.assertEqual({row["date"] for row in rows}, {"2024/01/01"})

    async def test_metadata_missing_or_from_embedded_story(self):
        node = {"attached_story": {"actors": [{"name": "Người viết bài gốc"}], "creation_time": 1704065400}}
        self.assertEqual(crawler.extract_yc2_metadata(node), (None, None))
        node.update(actors=[{"name": "Người chia sẻ"}], creation_time="1704065400000")
        self.assertEqual(crawler.extract_yc2_metadata(node), ("Người chia sẻ", "2024/01/01"))
        self.assertIsNone(crawler.post_date("invalid"))

    async def test_checkpoint_does_not_advance_for_stale_or_incomplete_response(self):
        progress = self.progress()
        progress.save_cursor("start")
        state = crawler.State("start", progress)
        with patch.object(crawler, "TARGET_POSTS", 0):
            await crawler.handle_response(Response("later", "late-end", 2), state, None)
            await crawler.handle_response(Response("start", "later", 1, malformed=True), state, None)
            self.assertEqual((state.total, progress.load_cursor()), (2, "start"))
            await crawler.handle_response(Response("start", "later", 1), state, None)
        self.assertEqual((state.total, progress.load_cursor()), (2, "later"))

    async def test_partial_write_recovery_and_dry_run(self):
        progress = self.progress()
        with patch.object(crawler, "TARGET_POSTS", 0):
            await crawler.handle_response(Response("start", "resume", 1), crawler.State("start", progress), None)
            original = self.output.read_bytes()
            with self.output.open("ab") as out:
                out.write(b'{"post_id":"unfinished')
            dry = self.progress(dry_run=True)
            await crawler.handle_response(Response("start", "ignored", 2), crawler.State("start", dry), None)
            self.assertEqual(dry.total, 2)
            self.assertTrue(self.output.read_bytes().endswith(b'"unfinished'))
            recovered = self.progress()
            self.assertEqual(self.output.read_bytes(), original)
            self.assertEqual((recovered.total, recovered.load_cursor()), (1, "resume"))

    async def test_main_skips_browser_if_existing_output_reaches_target(self):
        progress = self.progress()
        progress.append("existing", "url", "caption")
        with patch.multiple(crawler, OUTPUT_DIR=self.output.parent, POSTS_JSONL=self.output,
                            DB_PATH=self.output.with_name("history.db"), TARGET_POSTS=1,
                            YC2_JSONL_ONLY=True, DRY_RUN=False), patch.object(crawler, "run_session") as session:
            await crawler.main()
            session.assert_not_called()


if __name__ == "__main__":
    unittest.main()

import asyncio
import base64
import json
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from urllib.parse import urlencode

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "code"))

from core import crawler
from core.yc2_progress import Progress
from merge_runs import validate


def post(number):
    pid = base64.b64encode(f"Post:{1000000000 + number}".encode()).decode()
    return {"node": {"id": pid, "comet_sections": {"content": {
        "story": {"message": {"text": f"書法練習 {number}"},
                  "attachments": [{"media": {"__typename": "Photo", "id": str(number)}}]}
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
            "variables": json.dumps({"cursor": cursor, "groupID": crawler.GROUP_ID}),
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
        self.assertEqual({row["caption"] for row in rows}, {f"書法練習 {n}" for n in range(1, 6)})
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
        progress.append("123", f"https://www.facebook.com/groups/{progress.group_id}/posts/123/",
                        "書法練習", author="A", date="2025/01/01")
        with patch.multiple(crawler, OUTPUT_DIR=self.output.parent, POSTS_JSONL=self.output,
                            DB_PATH=self.output.with_name("history.db"), TARGET_POSTS=1,
                            YC2_JSONL_ONLY=True, DRY_RUN=False), patch.object(crawler, "run_session") as session:
            await crawler.main()
            session.assert_not_called()

    async def test_continuous_feed_waits_after_idle_and_stops_on_login_failure(self):
        reasons = iter(("no_new_posts", "feed_silent", "end_of_feed", "login_failed"))

        async def finish_session(conn, progress):
            progress.stop_reason = next(reasons)
            return True

        with patch.multiple(crawler, OUTPUT_DIR=self.output.parent, POSTS_JSONL=self.output,
                            DB_PATH=self.output.with_name("history.db"), TARGET_POSTS=0,
                            YC2_JSONL_ONLY=True, DRY_RUN=False, LOOP_FOREVER=True,
                            LOOP_SLEEP=600, _from_top=False, _empty_sessions=3):
            with patch.object(crawler, "run_session", side_effect=finish_session) as session:
                with patch.object(crawler.asyncio, "sleep") as sleep:
                    with self.assertRaises(SystemExit) as stopped:
                        await crawler.main()
                self.assertEqual(stopped.exception.code, 1)
                self.assertEqual(session.await_count, 4)
                self.assertEqual([call.args for call in sleep.await_args_list], [(600,)] * 3)
                self.assertTrue(crawler._from_top)

    async def test_complete_target_ignores_incomplete_posts(self):
        progress = self.progress()
        incomplete = post(1)
        incomplete["node"]["comet_sections"].pop("context_layout")
        response = Response("start", "next")
        response.body = json.dumps({"edges": [incomplete, post(2)]})
        state = crawler.State("start", progress)
        with patch.multiple(crawler, TARGET_POSTS=1, REQUIRE_COMPLETE=True):
            await crawler.handle_response(response, state, None)
        self.assertEqual(progress.ids, {"1000000002"})
        self.assertEqual(progress.complete_total, 1)
        self.assertTrue(state.stop)

    async def test_legacy_id_and_new_permalink_deduplicate_when_resumed(self):
        progress = self.progress()
        group = progress.group_id
        url = f"https://www.facebook.com/groups/{group}/posts/28894839340194076/"
        legacy = "UzpfSTEwMDAwMDI1Njc2NzI4NjpWSzoyODg5NDgzOTM0MDE5NDA3Ng=="
        progress.append(legacy, url, "Old caption", author="Người viết", date="2025/01/01")
        progress.save_cursor("start")
        reopened = self.progress()
        state = crawler.State(reopened.load_cursor(), reopened)
        duplicate = post(2)
        duplicate["node"].update(id="28894839340194076", permalink_url=url)
        invalid = post(3)
        invalid["node"]["permalink_url"] = "https://www.facebook.com/groups/555/posts/1000000003/"
        empty = post(4)
        empty["node"]["comet_sections"]["content"]["story"]["message"]["text"] = " "
        response = Response("start", "next")
        response.body = json.dumps({"edges": [duplicate, invalid, empty, post(5)],
                                    "page_info": {"end_cursor": "next"}})
        with patch.object(crawler, "TARGET_POSTS", 0):
            await crawler.handle_response(response, state, None)
        self.assertEqual(reopened.counts, {"duplicates": 1, "invalid_identity": 1, "empty_caption": 1,
                                          "saved": 1, "missing_author": 0, "missing_date": 0})
        self.assertEqual(reopened.ids, {"28894839340194076", "1000000005"})
        self.assertEqual(reopened.load_cursor(), "next")
        report = validate(self.output, group)
        self.assertEqual((report["unique_posts"], report["complete_posts"], report["errors"]), (2, 2, {}))

    async def test_duplicate_response_does_not_reset_progress_watchdog(self):
        progress = self.progress()
        state = crawler.State("start", progress)
        page = Response("start", "next", 1)
        with patch.object(crawler, "TARGET_POSTS", 0):
            await crawler.handle_response(page, state, None)
            saved = state.last_saved_t
            await crawler.handle_response(page, state, None)
            with patch.object(crawler.time, "monotonic", return_value=saved + crawler.NO_POST_STOP + 1):
                self.assertTrue(state.no_new_posts())
        self.assertEqual(state.last_saved_t, saved)

    async def test_only_current_complete_response_can_mark_end_of_feed(self):
        state = crawler.State("current", self.progress())
        stale = Response("stale", None)
        current = Response("current", None)
        stale.body = current.body = json.dumps({"edges": [], "page_info": {"has_next_page": False}})
        await crawler.handle_response(stale, state, None)
        self.assertFalse(state.feed_end)
        await crawler.handle_response(current, state, None)
        self.assertTrue(state.feed_end)

    def test_validator_checks_calendar_group_and_missing_fields(self):
        progress = self.progress()
        url = f"https://www.facebook.com/groups/{progress.group_id}/posts/"
        progress.append("1", url + "1/", "caption")
        progress.append("2", url + "2/", "caption", author="ABC", date="2026/02/30")
        progress.append("3", "https://www.facebook.com/groups/555/posts/3/", "caption",
                        author="ABC", date="2026/02/28")
        progress.append("4", url + "4/", "caption", author="ABC", date="2024/02/29")
        report = validate(self.output, progress.group_id)
        self.assertEqual((report["rows"], report["unique_posts"], report["complete_posts"]), (4, 3, 1))
        self.assertEqual((report["missing_author"], report["missing_date"]), (1, 1))
        self.assertEqual(report["errors"], {"invalid_identity": 1, "invalid_date": 1})


if __name__ == "__main__":
    unittest.main()

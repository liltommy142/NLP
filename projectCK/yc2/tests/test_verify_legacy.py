"""Verify legacy filtering and restart semantics with synthetic Facebook responses."""

import json
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import AsyncMock, Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "code"))
import verify_legacy as v
from merge_runs import audit
from core.yc2_progress import cooldown_until


def story(pid="1", caption="書法練習"):
    return {"__typename": "Story", "post_id": pid, "message": {"text": caption},
            "group_id": v.GROUP_ID, "attachments": [{"media": {"__typename": "Photo", "id": "5"}}]}


class LegacyTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.runs = self.root / v.PHOTO_RUNS
        self.runs.mkdir(parents=True)
        (self.runs.parent / "legacy_raw").mkdir()
        (self.runs.parent / "final_valid").mkdir()
        self.old = self.runs.parent / "legacy_raw" / "merged_posts.jsonl"
        history = v.Progress(self.old, v.GROUP_URL)
        for pid, caption in enumerate(["書法練習", "花好月圓", "每日一字", "一", "山高水長"], 1):
            history.append(str(pid), f"{v.GROUP_URL}posts/{pid}/", caption, author="A", date="2025/01/01")
        self.snapshot = self.old.read_bytes()
        self.db = sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        self.db.execute("CREATE TABLE deferred(id TEXT PRIMARY KEY, reason TEXT, checked REAL)")
        output = self.runs / "yc2_legacy_verified" / "posts.jsonl"
        output.parent.mkdir()
        self.progress = v.Progress(output, v.GROUP_URL)

    def test_only_exact_story_group_caption_and_photo(self):
        self.assertEqual(v.inspect_payloads([story("2")], "1", "書法練習"), "story_unavailable")
        self.assertEqual(v.inspect_payloads([dict(story(), group_id="999")], "1", "書法練習"), "story_unavailable")
        self.assertEqual(v.inspect_payloads([story()], "1", "山高水長"), "caption_changed")
        self.assertEqual(v.inspect_payloads([dict(story(), attachments=[]), story("2")], "1", "書法練習"),
                         "no_photo_evidence")
        self.assertEqual(v.inspect_payloads([{"data": {"node": story()}}], "1", "書法練習"), "verified")

    async def test_retry_and_merge_without_modifying_old_records(self):
        def queue(retry=False):
            return v.batch(self.root, self.db, self.progress.ids, retry, 2)

        tasks = queue()
        self.assertEqual([pid for pid, _ in tasks], ["1", "2"])
        with patch.object(v, "check_page", side_effect=["verified", "no_photo_evidence", "verified"]), \
             patch.object(v.asyncio, "sleep", new=AsyncMock()):
            await v.process(tasks, self.db, self.progress, None, self.runs)
            self.assertEqual([pid for pid, _ in queue()], ["5"])
            self.assertEqual([pid for pid, _ in queue(True)], ["2"])
            self.progress = v.Progress(self.progress.output, v.GROUP_URL)
            await v.process(queue(True), self.db, self.progress, None, self.runs)
        self.assertFalse(queue(True))
        for _ in range(2):
            self.assertEqual(v.publish(self.runs)["complete_posts"], 2)
        self.assertEqual(audit(self.root)["pending_photo_check"], 1)
        self.assertEqual(self.old.read_bytes(), self.snapshot)

    async def test_limit_stops_batch_and_keeps_unchecked_ids(self):
        tasks = v.batch(self.root, self.db, set(), False, 3)
        with patch.object(v, "check_page", side_effect=["verified", v.Pause("limit")]), \
             patch.object(v.asyncio, "sleep", new=AsyncMock()), self.assertRaises(v.Pause):
            await v.process(tasks, self.db, self.progress, None, self.runs)
        self.assertEqual(self.progress.ids, {"1"})
        self.assertEqual([pid for pid, _ in v.batch(self.root, self.db, self.progress.ids, False, 3)], ["2", "5"])

    async def test_verify_reads_page_data_publishes_and_resumes(self):
        (self.root / "cookies.json").write_text("[]")
        page = NS(url=v.GROUP_URL + "posts/1/", goto=AsyncMock(return_value=NS(status=200)),
                  on=Mock(), remove_listener=Mock(), wait_for_timeout=AsyncMock(), close=AsyncMock(),
                  locator=Mock(return_value=NS(all_text_contents=AsyncMock(return_value=[
                      json.dumps({"data": {"node": story()}})]))))
        context = NS(new_page=AsyncMock(return_value=page), add_cookies=AsyncMock())
        browser = NS(new_context=AsyncMock(return_value=context), close=AsyncMock())
        manager = AsyncMock()
        manager.__aenter__.return_value = NS(chromium=NS(launch=AsyncMock(return_value=browser)))
        with patch.object(v, "async_playwright", return_value=manager), \
             patch.object(v, "check_login_failed", AsyncMock(return_value=False)):
            await v.verify(self.root, NS(limit=1, show=False, retry=False))
        self.assertEqual(audit(self.root)["seen_with_photo"], 1)
        self.assertEqual(self.old.read_bytes(), self.snapshot)
        self.assertEqual(v.batch(self.root, self.db, set(), False, 1)[0][0], "2")

    async def test_retry_after_shared_with_crawler(self):
        page = AsyncMock()
        response = NS(url=v.GROUP_URL, status=429, request=NS(resource_type="document"),
                      headers={"retry-after": "120"})
        page.on = lambda event, handler: handler(response)
        page.remove_listener = lambda *args: None
        with patch.object(v.time, "time", return_value=1000), self.assertRaises(v.Pause):
            await v.check_page(NS(new_page=AsyncMock(return_value=page)), "1", "書法練習", self.runs)
        self.assertEqual(cooldown_until(self.runs.parent), 1120)
        page.close.assert_awaited_once()

import json
import tempfile
import unittest
from pathlib import Path

from yc2_v2.export import export_store, validate_store
from yc2_v2.checkpoint import WriterLock
from yc2_v2.models import ParsedPage, Post, Rejection, SessionState
from yc2_v2.storage import Store


GROUP = "322453387859386"


def post(pid):
    return Post(str(pid), f"https://www.facebook.com/groups/{GROUP}/posts/{pid}/",
                "書法同好", "2026/01/01", "Author")


class StorageTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.store = Store(self.root / "crawler.sqlite3", GROUP)
        self.addCleanup(self.store.close)

    def test_page_and_cursor_are_atomic(self):
        page = ParsedPage((post(1), post(2)), (Rejection("3", "blacklist"),), "next", False, True)
        result = self.store.commit_page(page)
        self.assertEqual((result.inserted, result.rejected), (2, 1))
        self.assertEqual(self.store.cursor(), ("next", False))
        replay = self.store.commit_page(page)
        self.assertEqual((replay.inserted, replay.duplicates), (0, 2))
        self.assertEqual(self.store.count, 2)

    def test_unverified_page_never_writes(self):
        page = ParsedPage((post(1),), (), None, False, False)
        with self.assertRaises(ValueError):
            self.store.commit_page(page)
        self.assertEqual(self.store.count, 0)
        self.assertEqual(self.store.cursor(), ("", False))

    def test_mid_page_goal_does_not_advance_cursor(self):
        page = ParsedPage((post(1), post(2), post(3)), (), "next", False, True)
        result = self.store.commit_page(page, max_new=2)
        self.assertEqual(result.inserted, 2)
        self.assertEqual(self.store.cursor(), ("", False))
        result = self.store.commit_page(page, max_new=2)
        self.assertEqual(result.inserted, 1)
        self.assertEqual(self.store.cursor(), ("next", False))

    def test_sessions_export_and_validation(self):
        plan = self.store.start_session(2, 5, 15)
        self.store.commit_page(ParsedPage((post(1), post(2)), (), "next", False, True))
        self.store.finish_session(plan.session_id, SessionState.COMPLETED, "target reached")
        self.assertEqual(validate_store(self.store)["complete_posts"], 2)
        destination = export_store(self.store, self.root / "exports")
        lines = (destination / "clean.jsonl").read_text(encoding="utf-8").splitlines()
        self.assertEqual([json.loads(line)["post_id"] for line in lines], ["1", "2"])

    def test_only_one_writer_lock_is_allowed(self):
        folder = self.root / "session"
        with WriterLock(folder):
            with self.assertRaisesRegex(ValueError, "already running"):
                with WriterLock(folder):
                    pass


if __name__ == "__main__":
    unittest.main()

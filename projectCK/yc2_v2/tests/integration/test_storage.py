import json
import sqlite3
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

from yc2_v2.checkpoint import WriterLock
from yc2_v2.export import export_store, validate_post, validate_store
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

    def test_failed_checkpoint_rolls_back_posts_and_evidence(self):
        self.store.db.execute("""
            CREATE TEMP TRIGGER abort_checkpoint BEFORE INSERT ON checkpoints
            BEGIN SELECT RAISE(ABORT, 'checkpoint failed'); END
        """)
        photo = replace(post(1), photo_width=601, photo_format="jpeg")
        page = ParsedPage((photo,), (), "next", False, True)
        with self.assertRaisesRegex(sqlite3.IntegrityError, "checkpoint failed"):
            self.store.commit_page(page)
        self.assertEqual(self.store.count, 0)
        self.assertEqual(self.store.cursor(), ("", False))
        self.assertIsNone(self.store.db.execute("SELECT 1 FROM photo_evidence").fetchone())

    def test_mid_page_goal_does_not_advance_cursor(self):
        page = ParsedPage((post(1), post(2), post(3)), (), "next", False, True)
        result = self.store.commit_page(page, max_new=2)
        self.assertEqual(result.inserted, 2)
        self.assertEqual(self.store.cursor(), ("", False))
        result = self.store.commit_page(page, max_new=2)
        self.assertEqual(result.inserted, 1)
        self.assertEqual(self.store.cursor(), ("next", False))

    def test_truncated_first_page_keeps_request_cursor_until_replayed(self):
        page = ParsedPage((post(1), post(2)), (), "", True, True)
        self.store.commit_page(page, max_new=1, request_cursor="initial")
        with Store(self.root / "crawler.sqlite3", GROUP) as reopened:
            self.assertEqual(reopened.cursor(), ("initial", False))
            # The first post is now a trailing duplicate at the exact limit.
            replay = replace(page, posts=(post(2), post(1)))
            result = reopened.commit_page(replay, max_new=1, request_cursor="initial")
            self.assertEqual((result.inserted, result.duplicates), (1, 1))
            self.assertEqual(reopened.cursor(), ("", True))
            self.assertEqual(list(reopened.posts()), [post(1), post(2)])

    def test_anonymous_rejections_count_each_position_once_per_page(self):
        page = ParsedPage((), (Rejection(None, "identity"),) * 2, "next", False, True)
        self.assertEqual(self.store.commit_page(page).rejected, 2)
        self.assertEqual(self.store.commit_page(page).rejected, 0)
        self.store.commit_page(replace(page, next_cursor="last"), request_cursor="next")
        self.assertEqual(self.store.status()["rejections"], {"identity": 4})

    def test_resume_never_reactivates_a_superseded_session(self):
        previous = self.store.start_session(10, 5, 15)
        self.store.finish_session(previous.session_id, SessionState.STOPPED)
        latest = self.store.start_session(1, 2, 3)
        self.store.finish_session(latest.session_id, SessionState.FAILED, "interrupted")
        self.assertEqual(self.store.resume_session(), latest)
        self.assertEqual(self.store.status()["last_session"]["state"], SessionState.RUNNING)
        self.store.commit_page(ParsedPage((post(1),), (), "next", False, True))
        self.store.finish_session(latest.session_id, SessionState.COMPLETED)
        with self.assertRaisesRegex(ValueError, "No resumable session"):
            self.store.resume_session()

    def test_resume_after_crash_at_goal_finishes_session(self):
        plan = self.store.start_session(1, 5, 15)
        self.store.commit_page(ParsedPage((post(1),), (), "next", False, True))
        with Store(self.root / "crawler.sqlite3", GROUP) as reopened:
            self.assertEqual(reopened.resume_session(), plan)
            self.assertEqual(reopened.status()["last_session"]["state"], SessionState.COMPLETED)

    def test_sessions_export_and_validation(self):
        plan = self.store.start_session(2, 5, 15)
        self.store.commit_page(ParsedPage((post(1), post(2)), (), "next", False, True))
        self.store.finish_session(plan.session_id, SessionState.COMPLETED, "target reached")
        self.assertEqual(validate_store(self.store)["complete_posts"], 2)
        destination = export_store(self.store, self.root / "exports")
        lines = (destination / "clean.jsonl").read_text(encoding="utf-8").splitlines()
        self.assertEqual([json.loads(line)["post_id"] for line in lines], ["1", "2"])

    def test_legacy_posts_export_and_gain_photo_evidence_on_replay(self):
        page = ParsedPage((post(1), post(2)), (), "next", False, True)
        self.store.commit_page(page)
        # Reopen the original v1 schema without the new evidence table.
        self.store.db.execute("DROP TABLE photo_evidence")
        with Store(self.root / "crawler.sqlite3", GROUP) as reopened:
            self.assertEqual(validate_store(reopened)["photos_unverified"], 2)
            photo = replace(post(1), photo_width=601, photo_format="png")
            replay = reopened.commit_page(replace(page, posts=(photo,)))
            self.assertEqual((replay.inserted, replay.duplicates), (0, 1))
            self.assertEqual(list(reopened.posts()), [photo, post(2)])
            destination = export_store(reopened, self.root / "exports")
        report = json.loads((destination / "report.json").read_text(encoding="utf-8"))
        self.assertEqual(report["photos_unverified"], 1)
        lines = (destination / "clean.jsonl").read_text(encoding="utf-8").splitlines()
        self.assertEqual([json.loads(line) for line in lines], [post(1).as_dict(), post(2).as_dict()])
        self.assertEqual(list(json.loads(lines[0])), ["post_id", "url", "caption", "date", "author"])

    def test_validate_rechecks_stored_photo_evidence(self):
        photo = replace(post(1), photo_width=401, photo_format="jpg")
        self.store.commit_page(ParsedPage((photo,), (), "next", False, True))
        self.assertEqual(validate_store(self.store)["photos_unverified"], 0)
        for width, extension in ((0, "png"), (401, "mp4")):
            with self.subTest(width=width, extension=extension):
                with self.store.db:
                    self.store.db.execute("UPDATE photo_evidence SET width=?,format=?", (width, extension))
                with self.assertRaisesRegex(ValueError, "Invalid photo evidence"):
                    validate_store(self.store)

    def test_invalid_caption_never_publishes_partial_export(self):
        self.store.commit_page(ParsedPage((post(1), post(2)), (), "next", False, True))
        folder = self.root / "exports"
        for caption in (b"invalid", b"also invalid"):
            with self.subTest(caption=caption):
                with self.store.db:
                    self.store.db.execute("UPDATE posts SET caption=? WHERE post_id='2'", (caption,))
                with self.assertRaisesRegex(ValueError, "Invalid caption"):
                    export_store(self.store, folder)
                self.assertEqual(list(folder.iterdir()), [])

    def test_export_uses_one_snapshot_while_writer_commits(self):
        self.store.commit_page(ParsedPage((post(1), post(2)), (), "next", False, True))
        with Store(self.root / "crawler.sqlite3", GROUP) as writer:
            def validate_and_append(item, group_id):
                validate_post(item, group_id)
                if item.post_id == "1":
                    writer.commit_page(ParsedPage((post(3),), (), "last", False, True))

            with patch("yc2_v2.export.validate_post", side_effect=validate_and_append):
                destination = export_store(self.store, self.root / "exports")
        report = json.loads((destination / "report.json").read_text(encoding="utf-8"))
        lines = (destination / "clean.jsonl").read_text(encoding="utf-8").splitlines()
        self.assertEqual(self.store.count, 3)
        self.assertEqual(report["complete_posts"], 2)
        self.assertEqual(len(lines), report["complete_posts"])

    def test_only_one_writer_lock_is_allowed(self):
        folder = self.root / "session"
        with WriterLock(folder):
            with self.assertRaisesRegex(ValueError, "already running"):
                with WriterLock(folder):
                    pass


if __name__ == "__main__":
    unittest.main()

import sqlite3
import tempfile
import unittest
from pathlib import Path

from yc2_v2.models import CrawlPlan, ParsedPage, Post, SessionState
from yc2_v2.storage import Store


GROUP = "322453387859386"
CHRONO = "feed_chronological"


def post(pid, date):
    return Post(str(pid), f"https://www.facebook.com/groups/{GROUP}/posts/{pid}/",
                "書法同好", date, "Test", photo_width=701, photo_format="jpg")


class ChronologicalStorageTests(unittest.TestCase):
    def setUp(self):
        self.path = Path(self.enterContext(tempfile.TemporaryDirectory())) / "crawler.sqlite3"
        self.store = self.enterContext(Store(self.path, GROUP))

    def test_date_range_includes_cross_stream_duplicates_and_legacy_recoveries(self):
        duplicate = post(1, "2026/03/12")
        recovered = post(2, "2021/12/31")
        self.store.commit_page(ParsedPage((duplicate, post(3, "2010/01/01")), (), "regular", False, True))
        with self.store.db:
            self.store.db.execute("INSERT INTO legacy_posts VALUES(?,?,?,?,?,'',0)",
                                  tuple(recovered.as_dict().values()))
        self.assertEqual(self.store.status()[CHRONO], {
            "cursor_saved": False, "ended": False, "newest_date": None, "oldest_date": None, "pages": 0,
        })
        batch = ParsedPage((duplicate, recovered), (), "time-ordered", False, True)
        result = self.store.commit_page(batch, source=CHRONO)
        self.assertEqual((result.duplicates, result.recovered, result.new_posts), (1, 1, 0))
        self.store.commit_page(batch, source=CHRONO)
        self.assertEqual(self.store.cursor(CHRONO), ("time-ordered", False))
        status = self.store.status()
        self.assertTrue(status["feed_cursor_saved"])
        self.assertFalse(status["feed_ended"])
        self.assertEqual(status[CHRONO], {
            "cursor_saved": True, "ended": False, "newest_date": duplicate.date,
            "oldest_date": recovered.date, "pages": 1,
        })
        self.assertNotIn("time-ordered", str(status))
        self.assertNotIn("regular", str(status))
        self.store.commit_page(ParsedPage((), (), "", True, True), source=CHRONO)
        with Store(self.path, GROUP) as reopened:
            self.assertEqual(reopened.cursor(), ("regular", False))
            self.assertEqual(reopened.cursor(CHRONO), ("", True))
            self.assertEqual(reopened.status()[CHRONO], status[CHRONO] | {
                "cursor_saved": False, "ended": True, "pages": 2,
            })

    def test_truncated_page_records_observations_but_advances_only_on_replay(self):
        batch = ParsedPage((post(1, "2025/02/01"), post(2, "2024/01/31")), (), "", True, True)
        self.store.commit_page(batch, source=CHRONO, max_new=1, request_cursor="start")
        self.assertEqual(self.store.cursor(), ("", False))
        self.assertEqual(self.store.cursor(CHRONO), ("start", False))
        self.assertEqual(self.store.status()[CHRONO], {
            "cursor_saved": True, "ended": False, "newest_date": "2025/02/01",
            "oldest_date": "2024/01/31", "pages": 0,
        })
        with Store(self.path, GROUP) as reopened:
            result = reopened.commit_page(batch, source=CHRONO, max_new=1, request_cursor="start")
            self.assertEqual((result.inserted, result.duplicates), (1, 1))
            self.assertEqual(reopened.cursor(CHRONO), ("", True))
            self.assertEqual(reopened.status()[CHRONO]["pages"], 1)

    def test_checkpoint_failure_rolls_back_dates_and_page_count(self):
        before = self.store.status()
        self.store.db.execute("""
            CREATE TEMP TRIGGER abort_checkpoint BEFORE INSERT ON checkpoints
            BEGIN SELECT RAISE(ABORT, 'checkpoint failed'); END
        """)
        batch = ParsedPage((post(1, "2026/02/28"),), (), "next", False, True)
        with self.assertRaisesRegex(sqlite3.IntegrityError, "checkpoint failed"):
            self.store.commit_page(batch, source=CHRONO)
        self.assertEqual(self.store.status(), before)

    def test_resume_uses_only_the_last_sessions_stream_including_untagged_v1(self):
        chronological = self.store.start_session(50, 10, 5, stream=CHRONO)
        self.store.finish_session(chronological.session_id, SessionState.STOPPED)
        with Store(self.path, GROUP) as reopened:
            self.assertEqual(reopened.meta("schema_version"), "1")
            self.assertEqual(reopened.status()["last_session"]["stream"], CHRONO)
            self.assertEqual(reopened.resume_session(), chronological)
            # Simulate a subsequent session written by the original v1 client.
            with reopened.db:
                old_id = reopened.db.execute(
                    "INSERT INTO sessions(started,start_count,goal,max_pages,max_minutes,state) "
                    "VALUES(0,0,20,8,2,'paused')"
                ).lastrowid
        self.assertEqual(self.store.status()["last_session"]["stream"], "feed")
        self.assertEqual(self.store.resume_session(), CrawlPlan(old_id, 0, 20, 8, 2))
        self.assertEqual(self.store.start_session(30, 5, 2).stream, "feed")

    def test_unknown_stream_does_not_supersede_latest_session(self):
        plan = self.store.start_session(50, 10, 5, stream=CHRONO)
        with self.assertRaisesRegex(ValueError, "Unknown feed stream"):
            self.store.start_session(20, 5, 2, stream="search")
        self.assertEqual(self.store.resume_session(), plan)

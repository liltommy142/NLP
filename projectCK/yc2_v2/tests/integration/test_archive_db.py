"""Read-only ingestion of older YC2 databases without running a browser."""

import base64
import json
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

from yc2_v2.archive_db import archive_rows
from yc2_v2.legacy_row import normalize_legacy

GROUP = "322453387859386"
OTHER = "1419233735117325"


def post(pid):
    return dict(post_id=str(pid), url=f"https://www.facebook.com/groups/{GROUP}/posts/{pid}/",
                caption="書法同好", date="2026/01/01", author="Test")


class ArchiveDbTests(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory())) / "old # 資料"
        root.mkdir()
        self.duo = root / "history.db"
        self.v2 = root / "crawler.sqlite3"

    def make_duo(self):
        db = self.enterContext(closing(sqlite3.connect(self.duo)))
        db.executescript("""
            PRAGMA journal_mode=WAL;
            CREATE TABLE meta(k TEXT PRIMARY KEY, v TEXT);
            CREATE TABLE posts(pid TEXT PRIMARY KEY, body TEXT);
            CREATE TABLE legacy(pid TEXT PRIMARY KEY, body TEXT);
        """)
        with db:
            db.execute("INSERT INTO meta VALUES('group', ?)", (GROUP,))
        return db

    def test_both_duo_tables_and_canonical_ids(self):
        db = self.make_duo()
        encoded = base64.b64encode(b"S:101:VK:27").decode().rstrip("=")
        with db:
            db.execute("INSERT INTO posts VALUES('27', ?)", (json.dumps(post(27) | {"post_id": encoded}),))
            db.execute("INSERT INTO legacy VALUES('42', ?)", (json.dumps(post(42)),))
        self.assertEqual(list(archive_rows(self.duo, OTHER)), [])
        rows = [normalize_legacy(row, GROUP)[0].as_dict() for row in archive_rows(self.duo, GROUP)]
        self.assertEqual(rows, [post(27), post(42)])

    def test_malformed_body_and_inconsistent_keys_are_invalid_candidates(self):
        db = self.make_duo()
        with db:
            db.executemany("INSERT INTO posts VALUES(?, ?)", [
                ("1", json.dumps(post(2))), ("2", "not-json"), ("3", "[]"), ("4", "{}"),
            ])
        self.assertEqual(list(archive_rows(self.duo, GROUP)), [{}] * 4)

    def test_durable_wal_commits_and_one_snapshot_across_tables(self):
        db = self.make_duo()
        with db:
            db.execute("INSERT INTO posts VALUES('1', ?)", (json.dumps(post(1)),))
        rows = archive_rows(self.duo, GROUP)
        self.assertEqual(next(rows), post(1))
        with db:
            db.execute("INSERT INTO legacy VALUES('2', ?)", (json.dumps(post(2)),))
        self.assertEqual(list(rows), [])
        changes = db.execute("PRAGMA data_version").fetchone()
        self.assertEqual(list(archive_rows(self.duo, GROUP)), [post(1), post(2)])
        self.assertEqual(db.execute("PRAGMA data_version").fetchone(), changes)

    def test_v2_without_and_with_legacy_table(self):
        with closing(sqlite3.connect(self.v2)) as db:
            db.executescript("""
                CREATE TABLE metadata(key TEXT PRIMARY KEY, value TEXT);
                CREATE TABLE posts(post_id TEXT, url TEXT, caption TEXT, date TEXT, author TEXT);
            """)
            with db:
                db.execute("INSERT INTO metadata VALUES('group_id', ?)", (GROUP,))
                db.execute("INSERT INTO posts VALUES(?,?,?,?,?)", tuple(post(1).values()))
            self.assertEqual(list(archive_rows(self.v2, GROUP)), [post(1)])
            self.assertEqual(list(archive_rows(self.v2, OTHER)), [])
            with db:
                db.execute("CREATE TABLE legacy_posts AS SELECT * FROM posts WHERE 0")
                db.execute("INSERT INTO legacy_posts VALUES(?,?,?,?,?)", tuple(post(2).values()))
            self.assertEqual(list(archive_rows(self.v2, GROUP)), [post(1), post(2)])

    def test_no_database_creation_and_invalid_schema_refused(self):
        with self.assertRaises(ValueError):
            list(archive_rows(self.duo, GROUP))
        self.assertFalse(self.duo.exists())
        db = self.make_duo()
        with db:
            db.execute("DELETE FROM meta")
        with self.assertRaises(ValueError):
            list(archive_rows(self.duo, GROUP))
        with db:
            db.execute("INSERT INTO meta VALUES('group', ?)", (GROUP,))
            db.execute("DROP TABLE legacy")
            db.execute("CREATE VIEW legacy AS SELECT * FROM posts")
        with self.assertRaises(ValueError):
            list(archive_rows(self.duo, GROUP))

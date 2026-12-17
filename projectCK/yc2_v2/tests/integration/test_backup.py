import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from yc2_v2.backup import backup, check_backup
from yc2_v2.checkpoint import WriterLock
from yc2_v2.config import load_config
from yc2_v2.models import ParsedPage, Post, SessionState
from yc2_v2.storage import Store


class BackupTests(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory())) / "archive # 資料"
        root.mkdir()
        config = root / "config.toml"
        config.write_bytes((Path(__file__).resolve().parents[2] / "config.example.toml").read_bytes())
        self.cfg = load_config(config)
        self.paths = self.cfg.paths
        self.group = self.cfg.group_id

    def test_consistent_wal_snapshot_and_secondary_group_without_credentials(self):
        self.paths.cookies.write_text("private", encoding="utf-8")
        secondary = self.paths.runs / "groups" / "222" / "crawler.sqlite3"
        with Store(secondary, "222"):
            pass
        with Store(self.paths.database, self.group) as store:
            store.db.execute("PRAGMA wal_autocheckpoint=0")
            plan = store.start_session(5317, 100, 30)
            post = Post("42", f"https://www.facebook.com/groups/{self.group}/posts/42/",
                        "書法同好", "2026/01/01", "Test", 701, "jpg")
            store.commit_page(ParsedPage((post,), (), "checkpoint", False, True))
            store.finish_session(plan.session_id, SessionState.STOPPED, "Interrupted")
            self.assertGreater(Path(str(self.paths.database) + "-wal").stat().st_size, 0)
            with store.db:
                store.db.executemany(
                    "INSERT INTO legacy_posts VALUES (?, 'url','text','2026/01/01','Test','',0)",
                    [("42",), ("43",)],
                )
            before = store.status()
            result = backup(self.cfg)
            self.assertEqual(store.status(), before)
            self.assertEqual(store.cursor(), ("checkpoint", False))
            self.assertTrue(result["verified"])
            self.assertEqual(result["groups"][self.group],
                             dict(complete_posts=1, unique_known_ids=2, last_goal=5317, feed_cursor_saved=True))
            self.assertEqual(result["groups"]["222"]["complete_posts"], 0)
            folder = Path(result["folder"])
            self.assertEqual({p.name for p in folder.iterdir()},
                             {f"{self.group}.sqlite3", "222.sqlite3", "manifest.json"})
            store.commit_page(ParsedPage((), (), "later", False, True))
            self.assertEqual(check_backup(self.cfg, folder), result)
            self.assertEqual(store.cursor(), ("later", False))
        # Simulate loss of the working DB. Verification must not recreate it.
        self.paths.database.rename(self.paths.runs / "old.db")
        self.assertEqual(check_backup(self.cfg, folder), result)
        self.assertFalse(self.paths.database.exists())

    def test_missing_database_and_writer_lock(self):
        with self.assertRaisesRegex(ValueError, "No YC2 V2"):
            backup(self.cfg)
        self.assertFalse(self.paths.database.exists())
        with WriterLock(self.paths.session), self.assertRaisesRegex(ValueError, "already running"):
            backup(self.cfg)

    def test_corrupt_file_and_path_traversal_are_rejected(self):
        with Store(self.paths.database, self.group):
            pass
        folder = Path(backup(self.cfg)["folder"])
        (folder / f"{self.group}.sqlite3").write_bytes(b"broken")
        with self.assertRaisesRegex(ValueError, "checksum"):
            check_backup(self.cfg, folder)
        manifest = folder / "manifest.json"
        data = json.loads(manifest.read_text(encoding="utf-8"))
        data["groups"] = {"../outside": "x", **data["groups"]}
        manifest.write_text(json.dumps(data), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "Invalid backup group"):
            check_backup(self.cfg, folder)

    def test_failed_restore_does_not_publish_or_replace_prior_snapshot(self):
        with Store(self.paths.database, self.group):
            pass
        first = backup(self.cfg)
        with patch("yc2_v2.backup._inspect", side_effect=ValueError("test")), self.assertRaises(ValueError):
            backup(self.cfg)
        folder = Path(first["folder"])
        self.assertEqual(list(folder.parent.iterdir()), [folder])
        self.assertEqual(check_backup(self.cfg, folder), first)

    def test_database_with_wrong_group_not_published(self):
        with Store(self.paths.database, "333"):
            pass
        with self.assertRaisesRegex(ValueError, "Unexpected group"):
            backup(self.cfg)
        self.assertFalse(list((self.paths.runs / "backups").iterdir()))

import json
import tempfile
import unittest
from dataclasses import replace
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

from yc2_v2.export import export_store, validate_store
from yc2_v2.legacy import import_archives
from yc2_v2.models import FIELDS, ParsedPage, Post
from yc2_v2.storage import Store
from yc2_v2.validation import validate_post


GROUP = "322453387859386"


def post(pid, *, verified=True):
    item = Post(str(pid), f"https://www.facebook.com/groups/{GROUP}/posts/{pid}/",
                "書法同好", "2026/01/01", "Author")
    return replace(item, photo_width=401, photo_format="png") if verified else item


def page(*items):
    return ParsedPage(items, (), "next", False, True)


def read_export(folder):
    report = json.loads((folder / "report.json").read_text(encoding="utf-8"))
    rows = (folder / "clean.jsonl").read_text(encoding="utf-8").splitlines()
    return report, [json.loads(row) for row in rows]


class VerifiedExportTests(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.path = root / "crawler.sqlite3"
        self.store = self.enterContext(Store(self.path, GROUP))
        self.exports = root / "exports"

    def test_verified_export_filters_v2_and_leaves_legacy_and_default_export_intact(self):
        archive = self.path.with_name("archive.jsonl")
        archive.write_text("".join(json.dumps(post(pid).as_dict()) + "\n" for pid in (3, 4)), encoding="utf-8")
        import_archives(self.store, [archive])
        items = (post(1), post(2, verified=False), post(3))
        self.store.commit_page(page(*items))
        before = self.store.status()
        self.assertEqual(before["legacy"]["pending_photo_check"], 1)
        self.assertEqual(before["legacy"]["recovered"], 1)

        report, rows = read_export(export_store(self.store, self.exports, verified_only=True))
        self.assertEqual(rows, [post(1).as_dict(), post(3).as_dict()])
        self.assertTrue(all(tuple(row) == FIELDS for row in rows))
        datetime.fromisoformat(report.pop("created_at"))
        self.assertEqual(report, {
            "group_id": GROUP, "verified_only": True,
            "source_complete_posts": 3, "excluded_unverified": 1,
            "complete_posts": len(rows), "photos_unverified": 0,
            "all_photos_verified": True, "valid": True, "empty": False,
        })
        self.assertEqual(self.store.status(), before)

        report, rows = read_export(export_store(self.store, self.exports))
        self.assertEqual(rows, [item.as_dict() for item in items])
        self.assertFalse(report["verified_only"])
        self.assertTrue(report["valid"])
        self.assertFalse(report["all_photos_verified"])
        self.assertEqual(report["complete_posts"], 3)
        self.assertEqual(report["photos_unverified"], 1)
        self.assertEqual(report["excluded_unverified"], 0)

    def test_empty_export_is_explicit_and_verified_only_publishes_nothing(self):
        report = validate_store(self.store)
        self.assertTrue(report["empty"])
        self.assertFalse(report["valid"])
        self.assertFalse(report["all_photos_verified"])
        previous = export_store(self.store, self.exports)
        exported, rows = read_export(previous)
        self.assertEqual(rows, [])
        self.assertEqual(exported, report | {"created_at": exported["created_at"]})
        for count in (0, 1):
            with self.subTest(accepted=count):
                if count:
                    self.store.commit_page(page(post(1, verified=False)))
                with self.assertRaisesRegex(ValueError, "No accepted posts"):
                    export_store(self.store, self.exports, verified_only=True)
                self.assertEqual(list(self.exports.iterdir()), [previous])

    def test_corrupt_evidence_and_invalid_excluded_post_abort_publication(self):
        self.store.commit_page(page(post(1), post(2, verified=False), post(3)))
        with self.store.db:
            self.store.db.execute("UPDATE photo_evidence SET width=400 WHERE post_id='3'")
        with self.assertRaisesRegex(ValueError, "Invalid photo evidence"):
            export_store(self.store, self.exports, verified_only=True)
        self.assertEqual(list(self.exports.iterdir()), [])
        with self.store.db:
            self.store.db.execute("UPDATE posts SET caption='書' WHERE post_id='2'")
        with self.assertRaisesRegex(ValueError, "Invalid caption"):
            export_store(self.store, self.exports, verified_only=True)
        self.assertEqual(list(self.exports.iterdir()), [])

    def test_report_and_rows_share_snapshot_during_insert_and_photo_backfill(self):
        self.store.commit_page(page(post(1), post(2, verified=False), post(3)))
        with Store(self.path, GROUP) as writer:
            def validate_and_commit(item, group_id):
                validate_post(item, group_id)
                if item.post_id == "1":
                    writer.commit_page(page(post(2), post(4)))

            with patch("yc2_v2.export.validate_post", side_effect=validate_and_commit):
                folder = export_store(self.store, self.exports, verified_only=True)

        self.assertEqual(list(self.store.posts()), [post(1), post(2), post(3), post(4)])
        report, rows = read_export(folder)
        self.assertEqual(rows, [post(1).as_dict(), post(3).as_dict()])
        self.assertEqual(report["complete_posts"], len(rows))
        self.assertEqual(report["source_complete_posts"], 3)
        self.assertEqual(report["excluded_unverified"], 1)

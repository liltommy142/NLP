"""Exercise the old-to-new layout without touching the user's runs or Facebook."""

import ast
import json
import sqlite3
import sys
import tempfile
import unittest
import zipfile
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "code"))
import crawl_keywords
import merge_runs
import verify_legacy
from core import crawler, layout, yc2_filter
from core.yc2_progress import cooldown_until


class LayoutTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name).resolve()
        self.base = self.root / ".runs"
        self.old = self.base / "photos"
        self.old.mkdir(parents=True)
        self.runs = self.root / layout.PHOTO_RUNS

    def write(self, relative, data):
        path = self.base / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        return path

    def row(self, pid):
        row = dict(post_id=str(pid), url=f"{crawl_keywords.GROUP_URL}posts/{pid}/",
                   caption="書法練習", author="Test", date="2026/01/02")
        return (json.dumps(row, ensure_ascii=False) + "\n").encode()

    def move(self):
        return layout.migrate(self.runs, merge_runs.validate_archive)

    def test_preserve_checkpoints_cooldown_and_raw_boundary(self):
        raw = self.row(1) + self.row(2)
        self.write("merged_posts.jsonl", raw)
        self.write("yc2_old/posts.jsonl", self.row(2))
        self.write("photos/clean.jsonl", self.row(1))
        self.write("photos/yc2_recovery/posts.jsonl", self.row(3))
        self.write("photos/yc2_recovery/shards/abc/2026/checkpoint.json", b'{"status":"crawling"}')
        self.write("photos/yc2_recovery/retry_queue.json", b'{"deferred":[]}')
        self.write("photos/keyword_cycle.json", b'{"round":12}')
        self.write("facebook_retry_after.txt", b"2100000000")
        with self.assertRaisesRegex(ValueError, "--migrate"):
            merge_runs.publish(self.runs)
        self.assertEqual(len(layout.migration_plan(self.runs)), 6)
        self.assertFalse(self.runs.exists())
        self.move()
        self.assertEqual({p.name for p in self.base.iterdir()}, set(layout.FOLDERS))
        self.assertEqual(cooldown_until(self.runs), 2100000000)
        self.assertEqual(layout.legacy_path(self.runs).read_bytes(), raw)
        self.assertEqual((self.runs / "keyword_cycle.json").read_bytes(), b'{"round":12}')
        recovery = self.runs / "yc2_recovery"
        self.assertEqual((recovery / "retry_queue.json").read_bytes(), b'{"deferred":[]}')
        self.assertEqual((recovery / "shards/abc/2026/checkpoint.json").read_bytes(), b'{"status":"crawling"}')
        self.assertEqual(merge_runs.publish(self.runs)["added_posts"], 1)
        self.assertEqual(layout.clean_path(self.runs).read_bytes(), self.row(1) + self.row(3))
        self.assertEqual(merge_runs.audit(self.root)["pending_photo_check"], 1)
        self.assertEqual(self.move(), 0)
        self.assertEqual(merge_runs.publish(self.runs)["added_posts"], 0)

    def test_no_overwrite_when_clean_names_collide(self):
        raw = self.write("merged_posts.jsonl", self.row(1))
        first = self.write("photos/clean.jsonl", self.row(2))
        second = self.write("photos/merged_posts.jsonl", self.row(3))
        with self.assertRaisesRegex(ValueError, "Conflicting destination"):
            self.move()
        self.assertFalse(self.runs.exists())
        self.assertTrue(raw.exists())
        self.assertEqual(first.read_bytes(), self.row(2))
        self.assertEqual(second.read_bytes(), self.row(3))
        layout.clean_path(self.runs).parent.mkdir()
        first.rename(layout.clean_path(self.runs))
        with self.assertRaisesRegex(ValueError, "Conflicting destination"):
            self.move()
        self.assertEqual(layout.clean_path(self.runs).read_bytes(), self.row(2))

    def test_stop_before_moving_locked_run(self):
        path = self.write("merged_posts.jsonl", self.row(1))
        with closing(sqlite3.connect(self.old / "keyword_cycle.sqlite3")) as db:
            db.execute("BEGIN IMMEDIATE")
            with self.assertRaisesRegex(ValueError, "Stop YC2"):
                self.move()
            self.assertTrue(path.exists())
        self.move()
        self.assertEqual(layout.legacy_path(self.runs).read_bytes(), self.row(1))

    def test_recover_after_interrupted_rename(self):
        raw = self.write("merged_posts.jsonl", self.row(1))
        source = self.write("photos/clean.jsonl", self.row(3))
        rename = Path.rename

        def fail_on_clean(path, dest):
            if path == source:
                raise PermissionError("File is open")
            return rename(path, dest)
        with patch.object(Path, "rename", fail_on_clean), self.assertRaises(PermissionError):
            self.move()
        self.assertTrue(raw.exists())
        self.assertTrue(source.exists())
        # A hard stop can leave only the first move on disk.
        raw.rename(layout.legacy_path(self.runs))
        self.move()
        self.assertEqual(layout.legacy_path(self.runs).read_bytes(), self.row(1))
        self.assertEqual(layout.clean_path(self.runs).read_bytes(), self.row(3))

    def test_reject_truncated_clean_before_first_move(self):
        raw = self.write("merged_posts.jsonl", self.row(1))
        clean = self.write("photos/clean.jsonl", b'{"post_id":')
        with self.assertRaisesRegex(ValueError, "Invalid clean"):
            self.move()
        self.assertTrue(raw.exists())
        self.assertTrue(clean.exists())

    def test_teacher_rules_and_shared_filter(self):
        # Only parse constants. Never execute code from the reference archive.
        with zipfile.ZipFile(ROOT.parent / "reference" / "code.zip") as archive:
            tree = ast.parse(archive.read("code/crawler.py"))
        rules = {node.targets[0].id: ast.literal_eval(node.value) for node in tree.body
                 if isinstance(node, ast.Assign)
                 and getattr(node.targets[0], "id", "") in ("MIN_CHINESE_CHARS", "SKIP_PATTERNS")}
        self.assertEqual(yc2_filter.MIN_CHINESE_CHARS, rules["MIN_CHINESE_CHARS"])
        self.assertEqual(yc2_filter.SKIP_PATTERNS, tuple(rules["SKIP_PATTERNS"]))
        for module in (crawler, crawl_keywords, verify_legacy):
            self.assertIs(module.post_issue, yc2_filter.post_issue)

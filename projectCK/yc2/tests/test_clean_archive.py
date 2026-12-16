"""Cumulative clean archive, using local fixtures only."""

import base64
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "code"))
from merge_runs import audit, export_pair
from merge_runs import GROUP_ID, publish, migrate, validate_archive
from core.yc2_progress import PHOTO_RUNS, load_known_ids


class CleanArchiveTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.runs = self.root / PHOTO_RUNS
        self.runs.mkdir(parents=True)
        (self.runs.parent / "legacy_raw").mkdir()
        (self.runs.parent / "final_valid").mkdir()
        self.raw = self.runs.parent / "legacy_raw" / "merged_posts.jsonl"
        self.previous = self.runs.parent / "photos" / "merged_posts.jsonl"
        self.clean = self.runs.parent / "final_valid" / "clean.jsonl"
        self.search = self.runs / "yc2_recovery" / "posts.jsonl"
        self.urls = self.runs / "yc2_legacy_verified" / "posts.jsonl"

    def add(self, file, pid, caption="書法練習", encoded=False):
        row = dict(post_id=base64.b64encode(f"Post:{pid}".encode()).decode() if encoded else str(pid),
                   url=f"https://www.facebook.com/groups/{GROUP_ID}/posts/{pid}/",
                   caption=caption, date="2026/02/03", author="A")
        file.parent.mkdir(parents=True, exist_ok=True)
        with file.open("a", encoding="utf-8", newline="\n") as stream:
            stream.write(json.dumps(row, ensure_ascii=False) + "\n")
        return row

    def test_upgrade_two_collectors_and_idempotent_replay(self):
        for pid in (1, 2, 3):
            self.add(self.raw, pid)
        raw = self.raw.read_bytes()
        first = self.add(self.previous, 1)
        self.add(self.search, 1, "不同內容", encoded=True)
        self.add(self.urls, 2)
        self.add(self.search, 2, encoded=True)
        self.add(self.search, 4)
        migrate(self.runs, validate_archive)
        report = publish(self.runs)
        self.assertEqual((report["previous_posts"], report["added_posts"], report["complete_posts"]), (1, 2, 3))
        self.assertEqual((report["already_clean"], report["duplicates_removed"]), (1, 1))
        self.assertFalse(self.previous.exists())
        snapshot = self.clean.read_bytes()
        self.assertEqual(json.loads(snapshot.splitlines()[0]), first)
        self.assertEqual(audit(self.root)["pending_photo_check"], 1)
        self.assertEqual(audit(self.root)["seen_with_photo"], 2)
        self.assertEqual(self.raw.read_bytes(), raw)
        self.assertEqual(load_known_ids(self.runs, self.search.parent, GROUP_ID), {"1", "2", "4"})
        stamp = self.clean.stat().st_mtime_ns
        self.assertEqual(publish(self.runs)["added_posts"], 0)
        self.assertEqual(self.clean.stat().st_mtime_ns, stamp)
        self.assertEqual(self.clean.read_bytes(), snapshot)

    def test_clean_survives_archiving_sources_and_adds_next_verified_id(self):
        self.add(self.urls, 2)
        publish(self.runs)
        original = self.clean.read_bytes()
        self.urls.unlink()
        self.assertEqual(publish(self.runs)["complete_posts"], 1)
        self.assertEqual(load_known_ids(self.runs, self.search.parent, GROUP_ID), {"2"})
        self.add(self.search, 7)
        report = publish(self.runs)
        self.assertEqual((report["complete_posts"], report["added_posts"], report["duplicates_removed"]), (2, 1, 0))
        self.assertTrue(self.clean.read_bytes().startswith(original))

    def test_export_partitions_by_canonical_id_and_keeps_rejected_legacy(self):
        self.add(self.raw, 1, encoded=True)
        pending = self.add(self.raw, 2)
        rejected = self.add(self.raw, 3, "每日一字")
        short = self.add(self.raw, 4, "書")
        self.add(self.clean, 1)
        self.add(self.clean, 5)
        before = self.raw.read_bytes(), self.clean.read_bytes()
        folder, counts = export_pair(self.runs)
        self.assertEqual(counts, dict(clean=2, notclean=3, pending_photo_check=1, excluded=2, total_unique=5))
        self.assertEqual({p.name for p in folder.iterdir()},
                         {"merged_posts_clean.jsonl", "merged_posts_notclean.jsonl"})
        self.assertEqual((folder / "merged_posts_clean.jsonl").read_bytes(), before[1])
        remaining = (folder / "merged_posts_notclean.jsonl").read_text(encoding="utf-8")
        self.assertEqual([json.loads(s) for s in remaining.splitlines()], [pending, rejected, short])
        self.assertEqual((self.raw.read_bytes(), self.clean.read_bytes()), before)
        self.add(self.clean, 2)
        next_folder, updated = export_pair(self.runs)
        self.assertNotEqual(next_folder, folder)
        self.assertEqual(updated["notclean"], 2)
        self.assertEqual((folder / "merged_posts_clean.jsonl").read_bytes(), before[1])

    def test_export_fails_without_publishing_half_a_pair(self):
        self.add(self.clean, 1)
        with self.assertRaises(ValueError):
            export_pair(self.runs)
        self.add(self.raw, 1)
        self.add(self.raw, 1, encoded=True)
        with self.assertRaises(ValueError):
            export_pair(self.runs)
        self.assertEqual(list(self.clean.parent.iterdir()), [self.clean])

    def test_raw_never_seeds_clean_even_with_valid_caption(self):
        self.add(self.raw, 9)
        self.assertEqual(publish(self.runs)["complete_posts"], 0)
        self.assertEqual(self.clean.read_bytes(), b"")
        self.assertEqual(audit(self.root)["pending_photo_check"], 1)

    def test_corrupt_clean_or_conflicting_migration_fails_closed(self):
        self.add(self.clean, 2)
        self.add(self.previous, 1)
        original = self.clean.read_bytes()
        with self.assertRaisesRegex(ValueError, "Conflicting"):
            migrate(self.runs, validate_archive)
        self.assertEqual(self.clean.read_bytes(), original)
        self.previous.unlink()
        self.previous.parent.rmdir()
        damaged = original + b'{"post_id":'
        self.clean.write_bytes(damaged)
        self.add(self.search, 8)
        with self.assertRaisesRegex(ValueError, "Invalid clean"):
            publish(self.runs)
        self.assertEqual(self.clean.read_bytes(), damaged)

    def test_uncommitted_id_or_invalid_caption_cannot_replace_archive(self):
        self.add(self.clean, 1)
        original = self.clean.read_bytes()
        with self.assertRaisesRegex(ValueError, "Missing committed"):
            publish(self.runs, preserve={"1", "2"})
        self.add(self.urls, 2, "每日一字")
        with self.assertRaisesRegex(ValueError, "Invalid caption"):
            publish(self.runs)
        self.assertEqual(self.clean.read_bytes(), original)
        self.assertFalse(self.previous.exists())

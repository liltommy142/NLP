"""Cross-archive deduplication against a live, single-group SQLite store."""

import json
import logging
import sqlite3
import tempfile
import unittest
from contextlib import redirect_stdout
from dataclasses import replace
from io import StringIO
from pathlib import Path
from unittest.mock import patch

from yc2_v2 import cli
from yc2_v2.checkpoint import WriterLock
from yc2_v2.config import load_config
from yc2_v2.export import export_store
from yc2_v2.legacy import import_archives, preview_archives, sources
from yc2_v2.models import FIELDS, ParsedPage, Post, Rejection, SessionState
from yc2_v2.storage import Store
from yc2_v2.workers import next_review


GROUP = "322453387859386"
OTHER = "1419233735117325"


def post(pid, group=GROUP, caption="書法同好"):
    return Post(str(pid), f"https://www.facebook.com/groups/{group}/posts/{pid}/",
                caption, "2026/01/01", "Test", photo_width=701, photo_format="jpg")


def page(*items, cursor="p1", rejected=()):
    return ParsedPage(items, rejected, cursor, False, True)


def write(path, *items):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig") as out:
        for item in items:
            out.write(json.dumps(item.as_dict() if isinstance(item, Post) else item,
                                 ensure_ascii=False) + "\n")
    return path


class LegacyTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.path = self.root / "yc2_v2" / "config.toml"
        self.path.parent.mkdir()
        self.path.write_bytes((Path(__file__).resolve().parents[2] / "config.example.toml").read_bytes())
        self.config = load_config(self.path)
        self.db = self.enterContext(Store(self.config.paths.database, GROUP))
        self.archive = self.root / "merged_posts_group_A.jsonl"
        self.output = self.enterContext(redirect_stdout(StringIO()))

    def command(self, *args):
        return cli.execute(cli.parser().parse_args(["--config", str(self.path), *map(str, args)]))

    def test_repeated_imports_are_cumulative_but_do_not_count_as_clean(self):
        write(self.archive, post(1), post(2, caption="書"), post(3, caption="每日一字"), post(4, OTHER))
        copy = write(self.root / "old" / "nested" / "posts.JSONL", post(1), post(2))
        before = self.db.status()
        run = self.db.start_session(20, 5, 15)
        self.db.finish_session(run.session_id, SessionState.STOPPED, "page budget")
        self.db.set_cooldown(2000000000, "test")
        info = self.db.status()
        report = import_archives(self.db, [self.archive, copy])
        self.assertEqual((report["added_ids"], report["duplicate_rows"], report["improved_ids"]), (3, 2, 0))
        self.assertEqual(report["outside_group"], 1)
        self.assertEqual(self.db.status()["last_session"], info["last_session"])
        self.assertEqual(self.db.status()["cooldown_until"], info["cooldown_until"])
        self.assertEqual(self.db.count, before["complete_posts"])
        self.assertEqual(self.db.cursor(), ("", False))
        self.assertEqual(self.db.legacy_status()["pending_photo_check"], 3)
        self.assertEqual(self.db.legacy_status()["excluded_caption"], 0)
        self.assertEqual(import_archives(self.db, [copy, self.archive])["unchanged_files"], 2)
        write(copy, post(1, caption="每日一字"), post(5))
        self.assertEqual(import_archives(self.db, [copy])["added_ids"], 1)
        self.assertEqual(self.db.legacy_status()["pending_photo_check"], 4)

    def test_trusted_import_accepts_previously_indexed_posts_without_photo_evidence(self):
        self.db.commit_page(page(post(1), cursor="saved"), source="feed_chronological")
        write(self.archive, post(1), post(2), post(3, OTHER))
        self.command("import-legacy", "--input", self.archive)
        self.output.seek(0)
        self.output.truncate()
        args = ("import-legacy", "--input", self.archive, "--trust-archive")
        self.command(*args, "--dry-run")
        self.assertEqual(json.loads(self.output.getvalue())["complete_posts"], 2)
        self.assertEqual(self.db.count, 1)
        self.command(*args)
        self.command(*args)
        status = self.db.status()
        self.assertEqual(status["complete_posts"], 2)
        self.assertEqual(status["unique_known_ids"], 2)
        self.assertEqual(status["review_queue"]["trusted_without_photo"], 1)
        self.assertEqual(status["review_queue"]["ready"], 0)
        self.assertIsNone(next_review(self.db))
        self.assertEqual(self.db.cursor("feed_chronological"), ("saved", False))
        output = export_store(self.db, self.config.paths.exports, verified_only=True) / "clean.jsonl"
        self.assertEqual([json.loads(line)["post_id"] for line in output.read_text().splitlines()], ["1"])

    def test_promotions_overlap_and_replay_keep_one_clean_record(self):
        self.db.commit_page(page(post(1), post(9)))
        write(self.archive, post(1), post(2), post(3), post(4, caption="每日一字"))
        report = import_archives(self.db, [self.archive])
        self.assertEqual(report["legacy"]["in_clean"], 1)
        self.assertEqual(report["legacy"]["recovered"], 0)
        self.assertEqual(self.db.status()["unique_known_ids"], 5)
        current = post(2, caption="書法新作品")
        batch = page(post(1), current, post(5), rejected=(Rejection("3", "no_photo"),))
        result = self.db.commit_page(batch)
        self.assertEqual((result.duplicates, result.inserted, result.recovered, result.new_posts), (1, 2, 1, 1))
        self.assertEqual(result.legacy_matches, 2)
        self.assertEqual(result.rejected, 1)
        replay = self.db.commit_page(batch)
        self.assertEqual((replay.duplicates, replay.inserted, replay.recovered, replay.new_posts), (3, 0, 0, 0))
        self.assertEqual(self.db.legacy_status(), {
            "indexed": 4, "in_clean": 2, "recovered": 1, "pending_photo_check": 1,
            "rejected_by_feed": 1, "excluded_caption": 0,
        })
        self.assertEqual(self.db.status()["unique_known_ids"], 6)
        output = export_store(self.db, self.config.paths.exports) / "clean.jsonl"
        rows = [json.loads(line) for line in output.read_text(encoding="utf-8").splitlines()]
        self.assertEqual([r["post_id"] for r in rows], ["1", "9", "2", "5"])
        self.assertEqual(rows[2]["caption"], current.caption)
        self.assertTrue(all(tuple(row) == FIELDS for row in rows))

    def test_existing_caption_and_size_rejections_return_to_photo_queue(self):
        write(self.archive, post(1, caption=""), post(2), post(3))
        import_archives(self.db, [self.archive])
        with self.db.db:
            self.db.db.execute("UPDATE legacy_posts SET issue='thieu chu Han' WHERE post_id='1'")
            self.db.db.execute("DELETE FROM metadata WHERE key='photo_only_policy'")
        self.db.commit_page(page(rejected=(Rejection("2", "no_large_photo"), Rejection("3", "no_photo"))))
        with Store(self.config.paths.database, GROUP) as reopened:
            self.assertEqual(reopened.legacy_status()["pending_photo_check"], 2)
            self.assertEqual(reopened.legacy_status()["rejected_by_feed"], 1)
            self.assertEqual(reopened.legacy_status()["excluded_caption"], 0)

    def test_invalid_or_unconfirmed_recovery_rolls_back_whole_page(self):
        write(self.archive, post(1).as_dict() | {"photo_width": 9999, "photo_format": "png"}, post(2))
        import_archives(self.db, [self.archive])
        for invalid in (replace(post(2), photo_width=None, photo_format=None),
                        post(2, OTHER), post(2, caption=b"invalid")):
            with self.assertRaises(ValueError):
                self.db.commit_page(page(post(1), invalid))
            self.assertEqual(self.db.count, 0)
            self.assertEqual(self.db.legacy_status()["recovered"], 0)
            self.assertEqual(self.db.legacy_status()["pending_photo_check"], 2)
            self.assertEqual(self.db.cursor(), ("", False))
        batch = page(post(1), post(2))
        self.assertEqual(self.db.commit_page(batch, max_new=1, request_cursor="start").recovered, 1)
        self.assertEqual(self.db.legacy_status()["pending_photo_check"], 1)
        self.assertEqual(self.db.cursor(), ("start", False))
        self.assertEqual(self.db.commit_page(batch, max_new=1, request_cursor="start").recovered, 1)
        self.assertEqual(self.db.legacy_status()["recovered"], 2)

    def test_dry_run_and_interrupted_import_leave_no_index_or_digest(self):
        write(self.archive, post(1))
        self.assertEqual(self.command("import-legacy", "--dry-run"), 0)
        self.assertEqual(json.loads(self.output.getvalue())["added_ids"], 1)
        self.assertEqual(self.db.legacy_status()["indexed"], 0)
        with self.assertRaises(FileNotFoundError):
            import_archives(self.db, [self.archive, self.root / "moved.jsonl"])
        self.assertEqual(self.db.legacy_status()["indexed"], 0)
        self.assertEqual(import_archives(self.db, [self.archive])["added_ids"], 1)

    def test_preview_of_fresh_install_does_not_bind_a_group(self):
        write(self.archive, post(1))
        fresh = self.root / "other" / "config.toml"
        fresh.parent.mkdir()
        fresh.write_bytes(self.path.read_bytes())
        config = load_config(fresh)
        self.assertEqual(preview_archives(config, [self.archive])["added_ids"], 1)
        self.assertFalse(config.paths.runs.exists())

    def test_status_is_one_snapshot_during_recovery(self):
        write(self.archive, post(1))
        import_archives(self.db, [self.archive])
        with Store(self.config.paths.database, GROUP) as writer:
            original = self.db.legacy_status

            def read_then_recover():
                counts = original()
                writer.commit_page(page(post(1)))
                return counts

            with patch.object(self.db, "legacy_status", read_then_recover):
                report = self.db.status()
        self.assertEqual(report["unique_known_ids"], 1)
        self.assertEqual(report["complete_posts"], 0)
        self.assertEqual(self.db.count, 1)
        self.assertEqual(self.db.status()["unique_known_ids"], 1)

    def test_scan_skips_local_exports_and_invalid_rows_without_printing_payloads(self):
        write(self.archive, post(1))
        file = write(self.root / "old" / "shard.JSONL", post(2), post(3, OTHER),
                     post(4).as_dict() | {"group_id": OTHER})
        with file.open("ab") as out:
            out.write(b'\xffprivate\nnot-json\n')
        write(self.config.paths.exports / "old" / "clean.jsonl", post(999))
        write(self.config.paths.logs / "crawler.jsonl", post(998))
        self.assertEqual(len(sources(self.config, [self.archive], [self.root, self.root])), 2)
        self.assertEqual(self.command("import-legacy", "--root", self.root, "--input", self.archive), 0)
        report = json.loads(self.output.getvalue())
        self.assertEqual((report["invalid_rows"], report["outside_group"], report["added_ids"]), (3, 1, 2))
        self.assertNotIn("private", self.output.getvalue())
        with WriterLock(self.config.paths.session), self.assertRaisesRegex(ValueError, "already running"):
            self.command("import-legacy")

    def test_run_and_resume_sync_new_archives_before_collection(self):
        write(self.archive, post(1))
        write(self.root / "merged_posts_group_B.jsonl", post(1, OTHER), post(3, OTHER))
        with patch.object(cli, "configure_logging", return_value=logging.getLogger("test")), \
                patch.object(cli, "run_collection", return_value="test stop"):
            self.assertEqual(self.command("run", "--limit", "10"), 2)
            self.assertEqual(self.db.legacy_status()["indexed"], 1)
            write(self.archive, post(1), post(2))
            self.assertEqual(self.command("resume", "--auto"), 2)
        self.assertEqual(self.db.legacy_status()["indexed"], 2)
        self.assertEqual(self.db.count, 0)
        self.assertEqual(self.db.status()["last_session"]["goal"], 10)

    def test_merge_unifies_interrupted_session_and_history_without_promoting_pending(self):
        write(self.archive, post(1), post(1), post(2), post(3), post(4, caption="書"), post(5))
        first = replace(post(1, caption="新書法作品"), photo_width=None, photo_format=None)
        plan = self.db.start_session(5317, 100, 30)
        self.db.commit_page(page(first, post(2), post(6), rejected=(Rejection("5", "no_photo"),)))
        self.db.finish_session(plan.session_id, SessionState.STOPPED, "Interrupted")
        before = self.db.status()
        self.assertEqual(self.command("merge"), 0)
        report = json.loads(self.output.getvalue())
        self.assertEqual(report["by_state"], {
            "v2_with_photo": 2, "v2_unverified": 1, "pending_photo_check": 2,
            "rejected_by_feed": 1,
        })
        self.assertEqual((report["rows"], report["complete_posts"]), (6, 3))
        path = Path(report["output"])
        original = path.read_bytes()
        rows = [json.loads(line) for line in original.splitlines()]
        self.assertTrue(all(tuple(row) == FIELDS for row in rows))
        self.assertEqual([r["post_id"] for r in rows], list("123456"))
        self.assertEqual(rows[0], first.as_dict())
        self.assertEqual(self.command("merge"), 0)
        self.assertEqual(path.read_bytes(), original)
        self.assertEqual(self.db.status()["last_session"], before["last_session"])
        self.assertEqual(self.db.cursor(), ("p1", False))
        self.assertEqual(self.db.resume_session(), plan)
        self.db.commit_page(page(post(3, caption="回收舊文章"), post(7)))
        self.assertEqual(self.command("merge"), 0)
        rows = [json.loads(line) for line in path.read_bytes().splitlines()]
        self.assertEqual([r["post_id"] for r in rows], list("1234567"))
        self.assertEqual(rows[2]["caption"], "回收舊文章")

    def test_both_groups_separate_and_include_unexported_duo_and_external_v2(self):
        seed = self.path.parent / "archives" / self.archive.name
        write(seed, post(1), post(1, OTHER))
        self.assertIn(seed.resolve(), sources(self.config))
        duo = self.root / "yc2duo" / ".runs" / "new_crawl" / GROUP / "history.db"
        duo.parent.mkdir(parents=True)
        db = sqlite3.connect(duo)
        try:
            db.executescript("CREATE TABLE meta(k TEXT, v TEXT); CREATE TABLE posts(pid TEXT,body TEXT);"
                             "CREATE TABLE legacy(pid TEXT,body TEXT);")
            db.execute("INSERT INTO meta VALUES('group',?)", (GROUP,))
            db.execute("INSERT INTO posts VALUES('2',?)", (json.dumps(post(2).as_dict()),))
            db.commit()
        finally:
            db.close()
        with Store(self.root / "backup" / ".runs" / "crawler.sqlite3", OTHER) as db:
            db.commit_page(page(post(3, OTHER)))
        # Older V1 journals only contain IDs. They must not be treated as Duo.
        v1 = self.root / "yc2" / ".runs" / "new_crawl" / "session" / "history.db"
        v1.parent.mkdir(parents=True)
        v1.write_bytes(b"unrelated")
        self.command("merge", "--both")
        report = json.loads(self.output.getvalue())
        for gid, ids in ((GROUP, ["1", "2"]), (OTHER, ["1", "3"])):
            rows = [json.loads(line) for line in Path(report[gid]["output"]).read_bytes().splitlines()]
            self.assertEqual([row["post_id"] for row in rows], ids)
            self.assertTrue(all(f"/groups/{gid}/" in row["url"] for row in rows))
            self.assertEqual(report[gid]["complete_posts"], 0)
        self.assertEqual(self.db.legacy_status()["indexed"], 2)
        self.assertEqual(len(sources(self.config, roots=[self.root], databases=True)), 3)

    def test_merge_preserves_previous_file_and_refuses_concurrent_writers(self):
        write(self.archive, post(1))
        with WriterLock(self.config.paths.session), self.assertRaisesRegex(ValueError, "already running"):
            self.command("merge")
        self.command("merge")
        path = Path(json.loads(self.output.getvalue())["output"])
        original = path.read_bytes()
        write(self.archive, post(2))
        with patch("yc2_v2.export.os.fsync", side_effect=OSError), self.assertRaises(OSError):
            self.command("merge")
        self.assertEqual(path.read_bytes(), original)
        self.command("merge")
        self.assertEqual(len(path.read_bytes().splitlines()), 2)
        with self.db.db:
            self.db.db.execute("DELETE FROM legacy_posts WHERE post_id='1'")
        with self.assertRaisesRegex(ValueError, "missing from SQLite"):
            self.command("merge")
        self.assertEqual(len(path.read_bytes().splitlines()), 2)

    def test_merge_list_is_read_only_and_never_reimports_output(self):
        write(self.archive, post(1))
        self.command("merge", "--list")
        self.assertEqual(json.loads(self.output.getvalue())["inputs"], [str(self.archive.resolve())])
        self.assertEqual(self.db.legacy_status()["indexed"], 0)
        self.assertFalse((self.config.paths.runs / "merged").exists())
        with self.assertRaisesRegex(ValueError, "into itself"):
            self.command("merge", "--input", self.config.paths.database)

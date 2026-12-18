"""Exercise worker output with real SQLite commits and no browser."""
import json
import logging
import sqlite3
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from dataclasses import replace
from io import StringIO
from pathlib import Path
from unittest.mock import patch

from yc2_v2 import cli
from yc2_v2.policy import AccessPolicy, PageBudgetExhausted
from .test_feed import ROOT
from .test_legacy import page, post


class ConsoleTests(unittest.TestCase):
    def setUp(self):
        folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.path = folder / "yc2_v2" / "config.toml"
        self.path.parent.mkdir()
        self.path.write_bytes((ROOT / "config.example.toml").read_bytes())
        self.item = replace(post(1), author="Minh\nAnh", caption="書法\r\n同好\x1b" + "山" * 300 + "END")
        self.stdout = self.enterContext(redirect_stdout(StringIO()))
        self.stderr = self.enterContext(redirect_stderr(StringIO()))
        logger = logging.getLogger("yc2_v2")
        self.enterContext(patch.object(logger, "handlers", []))
        self.addCleanup(logger.setLevel, logger.level)
        self.enterContext(patch.object(logger, "propagate", False))
        self.addCleanup(self.close_handlers, logger)

    @staticmethod
    def close_handlers(logger):
        for handler in logger.handlers[:]:
            logger.removeHandler(handler)
            handler.close()

    def workers(self, *args, commit=None):
        async def simulate(config, store, options, logger, *, show):
            if commit is None:
                store.commit_page(page(self.item))
            else:
                commit(store)
            logger.info("batch saved", extra={"fields": {"total": store.count}})
            return "batch finished"

        with patch.object(cli, "run_workers", simulate):
            command = cli.parser().parse_args(["--config", str(self.path), "workers", *args])
            self.assertEqual(cli.execute(command), 0)
        self.assertEqual(self.stderr.getvalue(), "")
        return self.stdout.getvalue()

    def test_previews_only_show_new_rows_and_stay_out_of_jsonl(self):
        def commit(store):
            store.commit_page(page(self.item))
            duplicate = replace(self.item, author="Replayed")
            skipped = replace(post(2), author="Skipped")
            result = store.commit_page(page(duplicate, post(3), skipped), max_new=1)
            self.assertEqual((result.inserted, result.duplicates), (1, 1))

        output = self.workers("--log-format", "pretty", "--show-posts", commit=commit)
        previews = [line for line in output.splitlines() if "[+]" in line]
        self.assertEqual(len(previews), 2)
        for part in (self.item.date, "Minh Anh", "書法同好", "山" * 16 + "…"):
            self.assertIn(part, previews[0])
        self.assertIn(post(3).author, previews[1])
        for part in ("Replayed", "Skipped", "\x1b", "END"):
            self.assertNotIn(part, output)

        path = self.path.parent / ".runs" / "logs" / "crawler.jsonl"
        records = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
        self.assertTrue(any(r["message"] == "batch saved" and r["total"] == 2 for r in records))
        for part in ("Minh", "書法", post(3).author, "[+]"):
            self.assertNotIn(part, str(records))

    def test_failed_checkpoint_never_displays_a_preview(self):
        def rollback(store):
            store.db.execute("""
                CREATE TEMP TRIGGER abort_checkpoint BEFORE INSERT ON checkpoints
                BEGIN SELECT RAISE(ABORT, 'checkpoint failed'); END
            """)
            with self.assertRaisesRegex(sqlite3.IntegrityError, "checkpoint failed"):
                store.commit_page(page(self.item))
            self.assertEqual(store.count, 0)

        output = self.workers("--log-format", "pretty", "--show-posts", commit=rollback)
        self.assertNotIn("[+]", output)
        self.assertNotIn("Minh", output)

    def test_pretty_summary_omits_post_details_by_default(self):
        output = self.workers("--log-format", "pretty")
        for part in ("✅", "Đã xong lượt", "Tổng"):
            self.assertIn(part, output)
        for part in ("[+]", "Minh", "書法", "workers_result", "complete_posts"):
            self.assertNotIn(part, output)

    def test_json_preserves_events_and_final_status(self):
        output = self.workers("--log-format", "json", "--show-posts")
        decoder = json.JSONDecoder()
        records = []
        while output.strip():
            output = output.lstrip()
            record, end = decoder.raw_decode(output)
            records.append(record)
            output = output[end:]
        self.assertIn("batch saved", [r["message"] for r in records[:-1]])
        self.assertEqual(records[-1]["workers_result"], "batch finished")
        self.assertEqual(records[-1]["complete_posts"], 1)
        self.assertNotIn("Minh", str(records))
        self.assertNotIn("書法", str(records))

    def test_auto_uses_icons_only_in_a_terminal(self):
        self.assertIn('"workers_result"', self.workers("--show-posts"))
        self.assertNotIn("Minh", self.stdout.getvalue())
        self.stdout.seek(0)
        self.stdout.truncate()
        with patch.object(sys.stdout, "isatty", return_value=True):
            output = self.workers()
        self.assertIn("▶ Phiên 1", output)
        self.assertIn("💾 Đã lưu lượt", output)
        self.assertNotIn("workers_result", output)

    def test_wait_shows_local_deadline_and_separates_inserts_from_feed_progress(self):
        async def limited(config, store, options, logger, *, show):
            store.commit_page(page(self.item, cursor=None), source="feed_chronological")
            AccessPolicy(store, 5, 15, limit_delay=options.limit_delay).inspect_payload(
                {"errors": [{"code": 1675004}]})

        with patch.object(cli, "run_workers", limited), patch("time.time", return_value=1_800_000_000), \
                patch("time.sleep", side_effect=KeyboardInterrupt):
            command = cli.parser().parse_args(["--config", str(self.path), "workers", "--wait-on-limit",
                                               "--log-format", "pretty"])
            with self.assertRaises(KeyboardInterrupt):
                cli.execute(command)
        output = self.stdout.getvalue()
        for part in ("1675004 (1/5)", "Đã lưu +1 bài", "Checkpoint giữ nguyên", "⏳ Nghỉ 300s", "Thử lại lúc"):
            self.assertIn(part, output)
        self.assertEqual(self.stderr.getvalue(), "")

    def test_run_and_resume_preview_only_committed_posts_and_status_stays_json(self):
        async def collect(config, store, plan, logger, *, show):
            store.commit_page(page(self.item, cursor="private-cursor"), source=plan.stream)
            if plan.session_id and store.count < plan.goal:
                raise PageBudgetExhausted("Page budget reached (1)")
            return "target reached"

        def command(*args):
            return cli.execute(cli.parser().parse_args(["--config", str(self.path), *args]))

        flags = ("--log-format", "pretty", "--show-posts")
        with patch.object(cli, "run_collection", collect):
            self.assertEqual(command("run", "--limit", "2", *flags), 2)
            self.assertEqual(command("resume", *flags), 2)
        output = self.stdout.getvalue()
        self.assertEqual(output.count("[+]"), 1)
        self.assertIn("Từ checkpoint", output)
        self.assertNotIn("private-cursor", output)
        with redirect_stdout(StringIO()) as report:
            self.assertEqual(command("status"), 0)
        self.assertEqual(json.loads(report.getvalue())["complete_posts"], 1)

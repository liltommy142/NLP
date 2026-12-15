"""Run real child processes on synthetic posts. No Facebook requests or user data."""

import json
import os
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

CODE = Path(__file__).resolve().parents[1] / "code"
sys.path.insert(0, str(CODE))
import run_workers as w


# Spawn the same entry point in all four processes. Substitute only the site
# interactions, and use blank real Chromium pages when installed in Windows CI.
HARNESS = r'''
import os, sys, asyncio
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock
sys.path.insert(0, CODE)
import run_workers as w
w.__file__ = __file__
w.ROOT = root = Path(__file__).parent
k = w.search

if not os.getenv("YC2_REAL_BROWSER"):
    k.async_playwright = w.verify.async_playwright = MagicMock
    k.chromium = w.chromium = MagicMock()
    k.new_context = w.new_context = AsyncMock()

async def mark(context, name):
    if os.getenv("YC2_REAL_BROWSER"):
        await context.set_offline(True)
        page = await context.new_page()
        await page.set_content("<b>" + name + "</b>")
        assert await page.inner_text("b") == name
    (root / name).write_text(str(os.getpid()))

async def wait(name):
    for _ in range(400):
        if (root / name).exists():
            return
        await asyncio.sleep(.05)
    raise ValueError("Worker overlap missing: " + name)

async def check(context, pid, caption, runs, *, shared):
    await mark(context, "url_open")
    await wait("search_open")
    if (root / "limit").exists():
        await wait("saved")
        shared.throttled.set()
        raise w.verify.Pause("simulated limit")
    # W1 must enter its second batch while this single URL is still open.
    await wait("second_batch")
    return "verified"

async def crawl(context, keyword, year, progress, checkpoint, state, seen, throttled):
    first = not (root / "search_open").exists()
    await mark(context, "search_open" if first else "second_batch")
    await wait("url_open")
    pid = "2"
    k.accept_post(progress, seen, pid, f"{k.GROUP_URL}posts/{pid}/", "書法練習",
                  author="B", date="2025/01/03")
    (root / "saved").touch()
    if (root / "limit").exists():
        try:
            await asyncio.sleep(30)
        finally:
            (root / "cancelled").touch()
    state.update(status="collected", verified_end=True)

k.crawl_year = crawl
w.verify.check_page = check
sys.exit(w.main(sys.argv[1:]))
'''


class WorkerTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.runs = self.root / w.PHOTO_RUNS
        self.runs.mkdir(parents=True)
        (self.runs.parent / "legacy_raw").mkdir()
        (self.runs.parent / "final_valid").mkdir()
        self.old = self.runs.parent / "legacy_raw" / "merged_posts.jsonl"
        w.Progress(self.old, w.search.GROUP_URL).append(
            "1", w.search.GROUP_URL + "posts/1/", "書法練習", author="A", date="2025/01/03")
        self.snapshot = self.old.read_bytes()
        (self.root / "cookies.json").write_text("[]")
        self.script = self.root / "offline.py"
        self.script.write_text(f"CODE = {str(CODE)!r}\n" + HARNESS, encoding="utf-8")

    def pilot(self):
        result = subprocess.run([sys.executable, "-X", "utf8", "-u", str(self.script),
                                 "--max-pairs", "2", "--batch-size", "1", "--min-gain", "1",
                                 "--url-limit", "1", "--merge-every", "1"],
                                capture_output=True, encoding="utf-8", timeout=75)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(self.old.read_bytes(), self.snapshot)
        self.assertIn("Final merge", result.stdout)
        self.assertTrue((self.runs.parent / "final_valid" / "clean.jsonl").is_file())
        self.assertFalse((self.runs / "merged_posts.jsonl").exists())
        self.assertNotEqual((self.root / "url_open").read_text(), (self.root / "search_open").read_text())
        return json.loads((self.runs.parent / "final_valid" / "merged_validation.json").read_text())

    def test_independent_batches(self):
        report = self.pilot()
        self.assertTrue((self.root / "second_batch").exists())
        self.assertEqual(report["complete_posts"], 2)
        self.assertEqual(report["errors"], {})

    def test_global_limit_cancels_other_browser_and_keeps_saved_post(self):
        (self.root / "limit").touch()
        report = self.pilot()
        self.assertTrue((self.root / "cancelled").exists())
        self.assertFalse((self.root / "second_batch").exists())
        self.assertEqual(report["complete_posts"], 1)
        self.assertGreater(w.cooldown_until(self.runs), w.time.time())
        self.assertEqual(w.recovery.photo_ids(self.runs), {"2"})

    def test_cross_connection_duplicate_and_target(self):
        with closing(w.Registry(self.root, w.SEARCH, 2)) as a, closing(w.Registry(self.root, w.URL, 2)) as b:
            a.seed(set())
            def save(reg, pid):
                return w.search.accept_post(w.Progress(self.root / reg.role, w.search.GROUP_URL),
                                            reg, pid, w.search.GROUP_URL + f"posts/{pid}/", "書法練習",
                                            author="A", date="2025/01/03")
            self.assertTrue(save(a, "1"))
            self.assertFalse(save(b, "1"))
            self.assertFalse((self.root / w.URL).exists())
            self.assertTrue(save(b, "2"))
            self.assertTrue(a.stopped())
            self.assertFalse(save(a, "3"))
            self.assertEqual(len(b), 2)

    def test_lost_supervisor(self):
        with closing(sqlite3.connect(self.root / "owner.sqlite3")) as db:
            db.execute("BEGIN IMMEDIATE")
            self.assertTrue(w.owner_alive(self.root))
        self.assertFalse(w.owner_alive(self.root))

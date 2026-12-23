import json
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import duo


class DuoTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())) / "yc2_duo_v2"
        self.root.mkdir()
        for _, filename in duo.GROUPS.values():
            (self.root / filename).write_bytes((duo.ROOT / filename).read_bytes())
        self.enterContext(patch.object(duo, "ROOT", self.root))
        self.output = self.enterContext(redirect_stdout(StringIO()))
        self.errors = self.enterContext(redirect_stderr(StringIO()))

    def cookies(self, number, account):
        data = [{"name": "c_user", "value": account}, {"name": "xs", "value": "example"}]
        (self.root / f"cookies{number}.json").write_text(json.dumps(data), encoding="utf-8")

    def test_status_calls_two_v2_stores_with_separate_group_ids(self):
        self.assertEqual(duo.main(["status"]), 0)
        for label, (group, _) in duo.GROUPS.items():
            self.assertIn(f'[{label}]   "group_id": "{group}"', self.output.getvalue())
        self.assertTrue((self.root / ".runs" / duo.GROUPS["A"][0] / "crawler.sqlite3").is_file())
        self.assertTrue((self.root / ".runs" / duo.GROUPS["B"][0] / "crawler.sqlite3").is_file())

    def test_launch_uses_distinct_accounts_and_checkpoints(self):
        self.cookies(1, "111")
        self.cookies(2, "222")
        with patch.object(duo, "run_groups", return_value=0) as run:
            self.assertEqual(duo.main(["run", "--mode", "new"]), 0)
        commands = run.call_args.args[0]
        self.assertEqual(list(commands), ["A", "B"])
        for label, (_, config) in duo.GROUPS.items():
            self.assertEqual(commands[label][-10:], ["--config", str(self.root / config), "workers",
                                                     "--log-format", "pretty", "--auto", "--wait-on-limit",
                                                     "--mode", "new", "--show-posts"])

    def test_duplicate_account_and_missing_cookie_fail_before_launch(self):
        self.cookies(1, "111")
        with patch.object(duo, "run_groups") as run:
            self.assertEqual(duo.main(["run"]), 1)
            self.cookies(2, "111")
            self.assertEqual(duo.main(["run"]), 1)
        run.assert_not_called()
        self.assertIn("distinct Facebook accounts", self.errors.getvalue())
        self.assertNotIn("111", self.errors.getvalue())

    def test_one_group_once_uses_existing_v2_worker_options(self):
        self.cookies(2, "222")
        with patch.object(duo, "run_groups", return_value=0) as run:
            self.assertEqual(duo.main(["run", "--group", "B", "--once", "--feed-pages", "1"]), 0)
        commands = run.call_args.args[0]
        self.assertEqual(list(commands), ["B"])
        self.assertNotIn("--auto", commands["B"])

    def test_group_b_two_accounts_keeps_the_existing_store(self):
        self.cookies(1, "111")
        self.cookies(2, "222")
        with patch.object(duo, "run_groups", return_value=0) as run:
            self.assertEqual(duo.main(["run", "--group", "B", "--two-accounts", "--once"]), 0)
        commands = run.call_args.args[0]
        self.assertEqual(list(commands), ["B"])
        args = duo.v2_parser().parse_args(commands["B"][6:])
        self.assertEqual(args.config, self.root / "group_b.toml")
        self.assertEqual(args.mode, "new")
        self.assertEqual(args.secondary_cookies, self.root / "cookies1.json")
        self.assertTrue((self.root / ".runs" / duo.GROUPS["B"][0] / "crawler.sqlite3").is_file())
        self.assertFalse((self.root / ".runs" / duo.GROUPS["A"][0]).exists())

    def test_children_really_overlap_and_one_failure_does_not_cancel_other(self):
        marker = self.root / "b-started"
        a = [sys.executable, "-u", "-c", """
import pathlib, sys, time
path = pathlib.Path(sys.argv[1])
until = time.monotonic() + 10
while not path.exists() and time.monotonic() < until:
    time.sleep(.05)
assert path.exists()
print('A saw B running')
sys.exit(2)
""", str(marker)]
        b = [sys.executable, "-u", "-c", """
import pathlib, sys, time
pathlib.Path(sys.argv[1]).touch()
time.sleep(.2)
print('B finished independently')
""", str(marker)]
        self.assertEqual(duo.run_groups({"A": a, "B": b}), 2)
        self.assertIn("[A] A saw B running", self.output.getvalue())
        self.assertIn("[B] B finished independently", self.output.getvalue())
        self.assertIn("A=2, B=0", self.output.getvalue())

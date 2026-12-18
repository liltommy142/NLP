"""Run the public commands against a temporary archive and simulated browser."""
import json
import logging
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path
from unittest.mock import patch

from playwright.async_api import Error as BrowserError

from yc2_v2 import cli
from yc2_v2.browser import load_cookies
from yc2_v2.config import load_config
from yc2_v2.crawler import FeedCollector
from yc2_v2.models import ParsedPage
from yc2_v2.policy import (
    AccessPolicy, AuthenticationRequired, BudgetExhausted, CrawlStopped, PageBudgetExhausted,
)
from yc2_v2.storage import Store
if __package__:
    from .test_feed import GROUP, ROOT, feed, response
else:  # unittest discover -s tests/integration
    from test_feed import GROUP, ROOT, feed, response


class SessionTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "config.toml"
        config = (ROOT / "config.example.toml").read_text(encoding="utf-8")
        self.path.write_text(config.replace("max_pages_per_run = 5", "max_pages_per_run = 1"),
                             encoding="utf-8")
        self.config = load_config(self.path)
        self.enterContext(patch.object(cli, "configure_logging", return_value=logging.getLogger("test")))
        self.enterContext(patch("yc2_v2.crawler.async_playwright", side_effect=AssertionError("offline only")))
        self.output = self.enterContext(redirect_stdout(StringIO()))
        self.enterContext(redirect_stderr(StringIO()))

    def command(self, *args):
        return cli.execute(cli.parser().parse_args(["--config", str(self.path), *args]))

    def test_one_manual_session_then_auto_continues_until_same_goal(self):
        seen = []

        async def collect(config, store, plan, logger, *, show):
            seen.append((store.cursor()[0], plan.goal))
            fc = FeedCollector(config, store, plan, AccessPolicy(store, plan.max_pages, 10), logger)
            start = len(seen)
            for pid in (start, start + 1):
                fc.observe(response(f"P{pid-1}", feed(pid, end=f"P{pid}")))
            await fc.drain()
            return "target reached"

        with patch.object(cli, "run_collection", collect):
            self.assertEqual(self.command("run", "--order", "default", "--limit", "4"), 2)
            self.assertEqual(seen, [("", 4)])
            self.assertEqual(self.command("resume", "--auto"), 0)
        self.assertEqual(seen, [("", 4), ("P1", 4), ("P2", 4), ("P3", 4)])
        with Store(self.config.paths.database, GROUP) as store:
            self.assertEqual(store.count, 4)
            self.assertEqual(store.status()["last_session"]["state"], "completed")
            self.assertEqual(store.cursor(), ("P4", False))

    def test_missing_cookie_pauses_and_resume_preserves_goal(self):
        self.assertEqual(self.command("run", "--limit", "123"), 2)
        with Store(self.config.paths.database, GROUP) as store:
            original = store.status()["last_session"]
            self.assertEqual(original["state"], "paused")
        with patch.object(cli, "run_collection", return_value="feed ended") as call:
            self.assertEqual(self.command("resume", "--auto"), 2)
            plan = call.call_args.args[2]
            self.assertEqual((plan.session_id, plan.goal), (original["id"], 123))
            self.assertEqual(call.call_count, 1)

    def test_non_page_stops_do_not_restart(self):
        for reason in (AuthenticationRequired("login"), BudgetExhausted("time"),
                       CrawlStopped("invalid feed"), BrowserError("private browser details")):
            with self.subTest(reason=type(reason)), patch.object(cli, "run_collection", side_effect=reason) as call:
                self.assertEqual(self.command("run", "--auto"), 2)
                self.assertEqual(call.call_count, 1)
        self.assertNotIn("private browser details", self.output.getvalue())

    def test_rate_limit_stops_all_automatic_and_manual_retries_during_cooldown(self):
        async def collect(config, store, *args, **kwargs):
            AccessPolicy(store, 5, 5).inspect_response(429, {"retry-after": "120"})

        with patch.object(cli, "run_collection", side_effect=collect) as call:
            self.assertEqual(self.command("run", "--auto"), 2)
            with self.assertRaisesRegex(ValueError, "cooldown"):
                self.command("resume", "--auto")
            self.assertEqual(call.call_count, 1)

    def test_auto_stops_on_empty_sessions_or_stale_checkpoint(self):
        async def empty(config, store, plan, *args, **kwargs):
            store.commit_page(ParsedPage((), (), f"P{plan.session_id}", False, True), source=plan.stream)
            raise PageBudgetExhausted("page limit")

        with patch.object(cli, "run_collection", side_effect=empty) as call:
            self.assertEqual(self.command("run", "--auto"), 2)
            self.assertEqual(call.call_count, 3)
        with patch.object(cli, "run_collection", side_effect=PageBudgetExhausted("page limit")) as call:
            self.assertEqual(self.command("resume", "--auto"), 2)
            self.assertEqual(call.call_count, 1)

    def test_cookies_exclude_other_origins(self):
        cookies = [{"name": name, "value": "mock", "domain": ".facebook.com"} for name in ("c_user", "xs")]
        cookies += [{"name": "unrelated", "value": "mock", "domain": "notfacebook.com"}]
        self.config.paths.cookies.write_text(json.dumps(cookies), encoding="utf-8")
        self.assertEqual(len(load_cookies(self.config.paths.cookies)), 2)
        cookies[0]["domain"] = "outside.invalid"
        self.config.paths.cookies.write_text(json.dumps(cookies), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "c_user"):
            load_cookies(self.config.paths.cookies)

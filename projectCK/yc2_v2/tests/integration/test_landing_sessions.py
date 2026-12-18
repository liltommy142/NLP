"""Reproduce the two teacher sessions without contacting Facebook or actually sleeping."""
import asyncio
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path
from unittest.mock import AsyncMock, Mock, patch

from yc2_v2 import cli
from yc2_v2.checkpoint import WriterLock
from yc2_v2.config import load_config
from yc2_v2.crawler import FeedCollector
from yc2_v2.metrics import discovery_stats
from yc2_v2.models import CrawlPlan, SessionState
from yc2_v2.policy import AccessPolicy, AuthenticationRequired, CrawlStopped, RateLimited
from yc2_v2.storage import Store
from yc2_v2.workers import Options, Pair

from .test_feed import GROUP, ROOT, feed, response
from .test_legacy import page, post

LIMIT = {"errors": [{"message": "Rate limit exceeded", "severity": "CRITICAL", "code": 1675004}]}
STREAM = "feed_chronological"


class LandingSessions(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.path = root / "config.toml"
        self.path.write_bytes((ROOT / "config.example.toml").read_bytes())
        self.config = load_config(self.path)
        self.db = self.enterContext(Store(self.config.paths.database, GROUP))
        self.clock = 1_800_000_000
        self.sleeps = []
        self.log = self.enterContext(patch.object(cli, "configure_logging")).return_value
        self.enterContext(patch("time.time", side_effect=lambda: self.clock))
        self.enterContext(patch("time.sleep", side_effect=self.sleep))
        self.enterContext(redirect_stdout(StringIO()))
        self.enterContext(redirect_stderr(StringIO()))

    def sleep(self, seconds):
        # Simulate a backup command taking the lock while Chromium is closed.
        with WriterLock(self.config.paths.session):
            self.sleeps.append(seconds)
            self.clock += seconds
            self.assertLessEqual(len(self.sleeps), 6)

    def workers(self, *args):
        return cli.execute(cli.parser().parse_args(["--config", str(self.path), "workers", *args]))

    async def session(self, db, delay, scripts, events, goal=100):
        tab = Mock(url=self.config.feed_url(STREAM))
        tab.route = AsyncMock()
        tab.wait_for_timeout = AsyncMock()
        tab.locator.return_value.first.is_visible = AsyncMock(return_value=False)
        tab.locator.return_value.all_text_contents = AsyncMock(return_value=scripts)

        async def goto(*args, **kwargs):
            for item in events:
                tab.on.call_args.args[1](item)
            return Mock(status=200, headers={}, text=AsyncMock(return_value=""))

        tab.goto = AsyncMock(side_effect=goto)
        policy = AccessPolicy(db, 5, 15, limit_delay=delay)
        plan = CrawlPlan(1, db.count, goal, 5, 15, STREAM)
        return await FeedCollector(self.config, db, plan, policy, self.log).collect(tab)

    def test_save_html_and_resume_same_cursor_even_when_repeatedly_limited(self):
        self.db.commit_page(page(post(1), cursor="history"), source=STREAM)
        plan = self.db.start_session(200000, 100, 30)
        self.db.finish_session(plan.session_id, SessionState.STOPPED, "Interrupted")
        before = self.db.status()
        attempts = []

        async def simulate(config, store, options, logger, **kwargs):
            attempts.append(options.limit_delay)
            # The HTML claims end-of-feed but must never change the pagination checkpoint.
            self.assertEqual(store.cursor(STREAM), ("history", False))
            return await self.session(store, options.limit_delay, [json.dumps(feed(42, end=""))],
                                      [response("history", LIMIT) for _ in range(3)])

        with patch.object(cli, "run_workers", simulate):
            self.assertEqual(self.workers("--auto", "--wait-on-limit"), 2)
        self.assertEqual(attempts, [300, 600, 1200, 2400, 3600])
        self.assertEqual(self.sleeps, [300, 600, 1200, 2400])
        status = self.db.status()
        self.assertEqual(status["complete_posts"], 2)
        self.assertEqual(status[STREAM]["pages"], before[STREAM]["pages"])
        self.assertEqual(status["last_session"], before["last_session"])
        self.assertEqual(status["cooldown_until"], self.clock + 3600)
        self.assertEqual(self.db.cursor(STREAM), ("history", False))
        reports = [c.kwargs["extra"]["fields"] for c in self.log.warning.call_args_list
                   if c.args[0] == "Facebook rate limit"]
        self.assertEqual([r["added_to_posts"] for r in reports], [1, 0, 0, 0, 0])
        self.assertFalse(any(r["feed_advanced"] for r in reports))
        self.assertFalse(reports[-1]["will_retry"])
        self.assertEqual(discovery_stats(self.db)[STREAM]["new_posts"], 1)
        self.assertEqual(discovery_stats(self.db)[STREAM]["known_ids"], 4)

    def test_html_and_pagination_deduplicate_without_consuming_the_page_budget(self):
        result = asyncio.run(self.session(self.db, None, [json.dumps(feed(4, end="untrusted"))],
                                          [response("head", feed(4, 5, end=""))]))
        self.assertEqual(result, "feed ended")
        self.assertEqual(self.db.count, 2)
        self.assertEqual(self.db.status()[STREAM]["pages"], 1)
        self.assertEqual(self.db.cursor(STREAM), ("", True))
        self.assertEqual(discovery_stats(self.db)[STREAM]["new_posts"], 2)

    def test_html_hits_goal_but_queued_rate_limit_is_still_honored(self):
        event = response("head", "for (;;);" + json.dumps(LIMIT))
        event.headers = {"retry-after": "1200"}
        with self.assertRaises(RateLimited):
            asyncio.run(self.session(self.db, 300, [json.dumps(feed(42, 43))], [event], goal=1))
        self.assertEqual(self.db.count, 1)
        self.assertEqual(self.db.cursor(STREAM), ("", False))
        self.assertEqual(self.db.status()["cooldown_until"], self.clock + 1200)

    def test_html_limit_prevents_scrolling_and_saves_default_cooldown(self):
        with self.assertRaises(RateLimited):
            asyncio.run(self.session(self.db, None, [json.dumps(LIMIT)], []))
        self.assertEqual(self.db.status()["cooldown_until"], self.clock + 3600)
        self.assertEqual(self.db.count, 0)

    def test_previous_cooldown_and_longer_server_deadline(self):
        self.db.set_cooldown(self.clock + 120, "earlier")
        calls = []

        async def limited_once(config, store, options, logger, **kwargs):
            store.check_cooldown()
            calls.append(self.clock)
            if len(calls) == 1:
                AccessPolicy(store, 5, 15, limit_delay=options.limit_delay).inspect_response(
                    429, {"retry-after": "900"})
            return "batch finished"

        with patch.object(cli, "run_workers", limited_once):
            self.assertEqual(self.workers("--wait-on-limit"), 0)
        self.assertEqual(self.sleeps, [120, 900])
        self.assertEqual(len(calls), 2)

    def test_login_and_broken_pages_do_not_retry(self):
        for exception in (AuthenticationRequired("login"), CrawlStopped("damaged")):
            with patch.object(cli, "run_workers", side_effect=exception) as runner:
                self.assertEqual(self.workers("--wait-on-limit", "--auto"), 2)
                runner.assert_awaited_once()
        self.assertEqual(self.sleeps, [])

    def test_login_overrides_a_concurrent_limit_but_keeps_its_deadline(self):
        login = Mock(url="https://www.facebook.com/login/", status=200)
        login.request.resource_type = "document"
        limit = Mock(url="https://www.facebook.com/api/graphql/", status=429, headers={"retry-after": "900"})
        for events in ((login, limit), (limit, login)):
            pair = Pair(self.config, self.db, Options(1, 1, ("作品",), True, limit_delay=300), self.log)
            for event in events:
                pair.inspect(event)
            with self.assertRaises(AuthenticationRequired):
                pair.guard()
            self.assertEqual(self.db.status()["cooldown_until"], self.clock + 900)

    def test_wait_must_be_explicit_and_ctrl_c_keeps_deadline(self):
        async def limit(config, store, options, logger, **kwargs):
            AccessPolicy(store, 5, 15, limit_delay=options.limit_delay).inspect_payload(LIMIT)

        with patch.object(cli, "run_workers", limit):
            self.assertEqual(self.workers("--auto"), 2)
        self.assertEqual(self.sleeps, [])
        with patch.object(cli, "run_workers") as runner, patch("time.sleep", side_effect=KeyboardInterrupt):
            with self.assertRaises(KeyboardInterrupt):
                self.workers("--wait-on-limit")
            runner.assert_not_awaited()
        self.assertEqual(self.db.status()["cooldown_until"], self.clock + 3600)

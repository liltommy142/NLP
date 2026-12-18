"""Exercise one-shot feed recovery with offline Playwright responses and real SQLite."""

import unittest
from dataclasses import replace
from types import SimpleNamespace
from unittest.mock import AsyncMock

from playwright.async_api import Error as BrowserError

from yc2_v2.crawler import cursor_tag, request_variables
from yc2_v2.policy import AuthenticationRequired, CrawlStopped, RateLimited

from . import test_flow
from .test_chrono_workers import STREAM, ordered
from .test_feed import feed


def unreadable(cursor, error=BrowserError):
    item = ordered(cursor, feed(2, end="final"))
    item.text.side_effect = error("cannot read body: private-response-detail")
    return item


class FeedRecoveryTests(unittest.TestCase):
    def setUp(self):
        flow = self.flow = test_flow.FlowTests()
        self.addCleanup(flow.doCleanups)
        flow.setUp()
        flow.config = replace(flow.config, target_posts=2)
        flow.options = replace(flow.options, feed_pages=5)
        flow.events = [ordered("head", feed(1, end="private-cursor")), unreadable("private-cursor")]
        self.retry = ordered("head", feed(2, end="final"))
        flow.context.new_page.side_effect = self.tab

    def tab(self):
        flow = self.flow
        self.assertLess(len(flow.tabs), 2, "only one automatic retry is allowed")
        tab = flow.tab()
        if len(flow.tabs) == 2:
            # The browser would start at the head without the saved cursor override.
            open_feed = tab.goto.side_effect

            async def resume(url, **kwargs):
                self.assertEqual(flow.db.cursor(STREAM), ("private-cursor", False))
                route = SimpleNamespace(request=self.retry.request, fallback=AsyncMock())
                await tab.route.await_args.args[1](route)
                body = route.fallback.await_args.kwargs["post_data"]
                self.assertEqual(request_variables(body)["cursor"], "private-cursor")
                self.retry.request.post_data_buffer = body.encode()
                flow.events = [self.retry]
                return await open_feed(url, **kwargs)

            tab.goto.side_effect = resume
        return tab

    def assert_private(self):
        rows = self.flow.db.db.execute("SELECT message, data FROM events")
        logs = str(self.flow.log.mock_calls) + str([tuple(row) for row in rows])
        self.assertNotIn("private-response-detail", logs)
        self.assertNotIn("private-cursor", logs)

    def test_partial_batch_resumes_on_fresh_tab_from_last_committed_cursor(self):
        self.assertEqual(self.flow.collect(), "target reached")
        self.assertEqual(len(self.flow.tabs), 2)
        for tab in self.flow.tabs:
            tab.goto.assert_awaited_once()
            tab.close.assert_awaited_once()
        self.assertEqual([p.post_id for p in self.flow.db.posts()], ["1", "2"])
        self.assertEqual(self.flow.db.cursor(STREAM), ("final", False))
        self.assertEqual([b["partial"] for b in self.flow.fields("batch saved")], [True, False])
        self.assertEqual(self.flow.fields("batch saved")[-1]["session_inserted"], 2)
        self.assertEqual([p["page"] for p in self.flow.fields("page committed")], [1, 2])
        event = self.flow.db.status()["last_feed_error"]
        self.assertEqual(event["stage"], "body")
        self.assertEqual(event["checkpoint_tag"], cursor_tag("private-cursor"))
        self.assert_private()

    def test_old_error_still_available_in_status(self):
        self.assertIsNone(self.flow.db.status()["last_feed_error"])
        self.flow.db.event("warning", "response_error", "Cannot read feed page", error="Error")
        event = self.flow.db.status()["last_feed_error"]
        self.assertEqual(event["error"], "Error")
        self.assertIsNone(event["stage"])
        self.assertIsNone(event["checkpoint_tag"])

    def test_invalid_encoding_preserves_checkpoint_without_retry(self):
        self.flow.events[1].text.side_effect = UnicodeDecodeError("utf-8", b"\xff", 0, 1, "bad byte")
        with self.assertRaisesRegex(CrawlStopped, "encoding"):
            self.flow.collect()
        self.assertEqual(len(self.flow.tabs), 1)
        self.assertEqual(self.flow.db.status()["last_feed_error"]["stage"], "decode")
        self.assertEqual(self.flow.db.cursor(STREAM), ("private-cursor", False))

    def test_access_hint_on_unreadable_response_prevents_immediate_retry(self):
        self.flow.events[1].headers = {"Retry-After": "90"}
        with self.assertRaises(RateLimited):
            self.flow.collect()
        self.assertEqual(len(self.flow.tabs), 1)
        self.assertGreater(self.flow.db.status()["cooldown_until"], 0)

    def test_queued_page_after_read_error_is_not_committed_over_gap(self):
        self.flow.events.append(ordered("later", feed(9, end="skipped")))
        self.assertEqual(self.flow.collect(), "target reached")
        self.assertEqual([p.post_id for p in self.flow.db.posts()], ["1", "2"])
        self.assertEqual(self.flow.db.cursor(STREAM), ("final", False))

    def test_second_read_failure_stops_at_previous_checkpoint(self):
        self.flow.events[1] = unreadable("private-cursor", TimeoutError)
        self.retry = unreadable("head", TimeoutError)
        with self.assertRaises(CrawlStopped) as stopped:
            self.flow.collect()
        self.assertNotIn("private-response-detail", str(stopped.exception))
        self.assertEqual(len(self.flow.tabs), 2)
        self.assertEqual(self.flow.db.count, 1)
        self.assertEqual(self.flow.db.cursor(STREAM), ("private-cursor", False))
        self.assert_private()

    def test_manual_batch_does_not_retry(self):
        self.flow.options = replace(self.flow.options, auto=False)
        with self.assertRaises(CrawlStopped):
            self.flow.collect()
        self.assertEqual(len(self.flow.tabs), 1)
        self.assertEqual(self.flow.db.cursor(STREAM), ("private-cursor", False))

    def test_rate_limit_skips_read_recovery(self):
        self.flow.events[1] = ordered("private-cursor", {"errors": [{"code": 1675004}]})
        with self.assertRaises(RateLimited):
            self.flow.collect()
        self.assertEqual(len(self.flow.tabs), 1)
        self.assertGreater(self.flow.db.status()["cooldown_until"], 0)

    def test_prefetched_rate_limit_after_broken_body_prevents_new_tab(self):
        self.flow.events.append(ordered("later", {"errors": [{"code": 1675004}]}))
        with self.assertRaises(RateLimited):
            self.flow.collect()
        self.assertEqual(len(self.flow.tabs), 1)
        self.assertGreater(self.flow.db.status()["cooldown_until"], 0)
        self.assertEqual(self.flow.db.cursor(STREAM), ("private-cursor", False))
        self.assert_private()

    def test_authentication_failure_skips_read_recovery(self):
        self.flow.events[1].status = 403
        with self.assertRaises(AuthenticationRequired):
            self.flow.collect()
        self.assertEqual(len(self.flow.tabs), 1)
        self.flow.events[1].text.assert_not_awaited()

    def test_malformed_response_stops_without_retry(self):
        self.flow.events[1] = ordered("private-cursor", "{")
        with self.assertRaises(CrawlStopped):
            self.flow.collect()
        self.assertEqual(len(self.flow.tabs), 1)
        self.assertEqual(self.flow.db.cursor(STREAM), ("private-cursor", False))

    def test_invalid_cursor_value_is_not_a_transient_read_error(self):
        self.flow.events[1] = ordered({"invalid": "private-response-detail"}, feed(2, end="final"))
        with self.assertRaises(CrawlStopped):
            self.flow.collect()
        self.assertEqual(len(self.flow.tabs), 1)
        self.assertEqual(self.flow.db.cursor(STREAM), ("private-cursor", False))
        self.assert_private()

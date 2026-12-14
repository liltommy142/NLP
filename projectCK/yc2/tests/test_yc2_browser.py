"""Local startup diagnostics never require a real Facebook session."""

import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "code"))
import yc2_browser as b


class BrowserTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.path = self.root / "cookies.json"
        self.secret = "redaction-test"
        self.data = [dict(name=name, value=self.secret, domain=".facebook.com", path="/")
                     for name in ("c_user", "xs")]
        self.path.write_text(json.dumps(self.data), encoding="utf-8-sig")
        manager = AsyncMock()
        self.launch = manager.__aenter__.return_value.chromium.launch
        self.browser = self.launch.return_value
        self.enterContext(patch.object(b, "async_playwright", return_value=manager))

    async def test_chromium_missing_is_not_a_login_error(self):
        self.launch.side_effect = b.BrowserError("Executable doesn't exist at " + self.secret)
        with self.assertRaisesRegex(b.StartupError, r"chromium/launch.*playwright install chromium") as caught:
            await b.check_browser(self.root, True, True)
        self.assertNotIn(self.secret, str(caught.exception))
        self.assertNotIn("login", str(caught.exception))

    async def test_offline_contexts_share_browser_without_touching_runs(self):
        contexts = [AsyncMock(), AsyncMock()]
        for ctx in contexts:
            ctx.cookies.return_value = self.data
        self.browser.new_context.side_effect = contexts
        await b.check_browser(self.root, True, True)
        self.launch.assert_awaited_once_with(headless=False, chromium_sandbox=True)
        self.assertEqual(self.browser.new_context.await_count, 2)
        self.assertTrue(all(call.kwargs["offline"] for call in self.browser.new_context.await_args_list))
        for ctx in contexts:
            ctx.add_cookies.assert_awaited_once_with(self.data)
            ctx.new_page.return_value.goto.assert_not_called()
        self.browser.close.assert_awaited_once()
        self.assertFalse((self.root / ".runs").exists())

    async def test_rejected_cookie_is_redacted_even_when_close_fails(self):
        ctx = self.browser.new_context.return_value
        ctx.add_cookies.side_effect = b.BrowserError("Invalid cookie " + self.secret)
        self.browser.close.side_effect = b.BrowserError("closed")
        with self.assertRaisesRegex(b.StartupError, "search/cookies") as caught:
            await b.check_browser(self.root, False, True)
        self.assertNotIn(self.secret, str(caught.exception))

    async def test_inactive_cookies_are_reported(self):
        self.browser.new_context.return_value.cookies.return_value = [self.data[0]]
        with self.assertRaisesRegex(b.StartupError, "expired"):
            await b.check_browser(self.root, False, False)

    def test_invalid_file_kept(self):
        self.path.write_text(self.secret)
        with self.assertRaisesRegex(b.StartupError, "cookies/read") as caught:
            b.load_cookies(self.path)
        self.assertNotIn(self.secret, str(caught.exception))
        self.assertEqual(self.path.read_text(), self.secret)

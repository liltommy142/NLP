"""Chromium startup for YC2 searches and URL checks. Never echo cookie contents."""

import asyncio
import json
from contextlib import asynccontextmanager, suppress

from playwright.async_api import Error as BrowserError, async_playwright


class StartupError(ValueError):
    """Safe for display even when Playwright includes cookie values in its error."""


def load_cookies(path):
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except FileNotFoundError:
        raise StartupError("[cookies/read] Missing cookies.json. Run python code/login.py.") from None
    except ValueError:
        raise StartupError("[cookies/read] Invalid JSON in cookies.json. Run python code/login.py.") from None
    if not isinstance(data, list) or not all(isinstance(item, dict) for item in data):
        raise StartupError("[cookies/read] Expected a cookie list. Run python code/login.py.")
    return data


def startup_error(stage, error):
    # Match only known error categories. Raw exceptions may include secrets.
    message = str(error).lower()
    if "executable doesn't exist" in message or "executable not found" in message:
        hint = "Missing Chromium. Run python -m playwright install chromium in the YC2 environment."
    elif "missing x server" in message or "without having a xserver" in message:
        hint = "Display unavailable. Retry without --show."
    elif "no usable sandbox" in message or "suid sandbox" in message:
        hint = "Chromium sandbox unavailable. Check the system Chromium installation."
    elif "closed" in message or "targetclosed" in type(error).__name__.lower():
        hint = "Chromium closed unexpectedly. Retry --check-browser without --show."
    elif stage.endswith("/cookies"):
        hint = "Chromium rejected the cookie data. Refresh cookies.json with python code/login.py."
    elif "eacces" in message or "access is denied" in message:
        hint = "Permission denied starting Chromium. Check executable permissions."
    else:
        hint = "Check the Playwright installation and retry --check-browser."
    return StartupError(f"[{stage}] {type(error).__name__}. {hint}")


@asynccontextmanager
async def chromium(playwright, show):
    try:
        browser = await playwright.chromium.launch(headless=not show, chromium_sandbox=True)
    except (BrowserError, OSError, TimeoutError) as error:
        raise startup_error("chromium/launch", error) from None
    try:
        yield browser
    finally:
        # Closing an already crashed browser must not mask the original error.
        with suppress(BrowserError, TimeoutError):
            await asyncio.wait_for(browser.close(), 30)


async def new_context(browser, cookies, worker, **options):
    try:
        context = await browser.new_context(**options)
    except BrowserError as error:
        raise startup_error(f"{worker}/context", error) from None
    try:
        await context.add_cookies(cookies)
    except (BrowserError, ValueError, TypeError, KeyError) as error:
        raise startup_error(f"{worker}/cookies", error) from None
    return context


async def check_browser(root, show, parallel):
    """Probe the same sandbox and isolated contexts on blank offline pages."""
    async with async_playwright() as pw, chromium(pw, show) as browser:
        print("[chromium/launch] OK", flush=True)
        cookies = load_cookies(root / "cookies.json")
        workers = ("search", "url") if parallel else ("search",)
        for worker in workers:
            context = await new_context(browser, cookies, worker, offline=True)
            try:
                await context.new_page()
                # cookies(url) queries Chromium's cookie jar without visiting the URL.
                active = await context.cookies("https://www.facebook.com/")
            except BrowserError as error:
                raise startup_error(f"{worker}/page", error) from None
            names = {item["name"] for item in active if item.get("value")}
            if not {"c_user", "xs"} <= names:
                raise StartupError(f"[{worker}/cookies] Missing or expired Facebook cookies. "
                                   "Run python code/login.py.")
            print(f"[{worker}] OK - blank page and local cookies", flush=True)
    print("Offline check passed. Facebook login and rate limits were not tested.")

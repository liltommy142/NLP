from __future__ import annotations

import json
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from playwright.async_api import Browser, BrowserContext, Error as BrowserError, Playwright, async_playwright

from .config import AppConfig


def _cookie(item: object, position: int) -> dict[str, Any]:
    if not isinstance(item, dict):
        raise ValueError(f"Cookie {position} must be an object")
    name, value = item.get("name"), item.get("value")
    if not isinstance(name, str) or not name or not isinstance(value, str):
        raise ValueError(f"Cookie {position} has an invalid name or value")
    result: dict[str, Any] = {"name": name, "value": value}
    domain = item.get("domain")
    path = item.get("path", "/")
    if isinstance(domain, str) and domain:
        result["domain"] = domain
        result["path"] = path if isinstance(path, str) and path else "/"
    elif isinstance(item.get("url"), str):
        result["url"] = item["url"]
    else:
        result["domain"] = ".facebook.com"
        result["path"] = "/"
    for source, target in (("expirationDate", "expires"), ("expires", "expires")):
        value_expiry = item.get(source)
        if isinstance(value_expiry, (int, float)) and not isinstance(value_expiry, bool):
            result[target] = float(value_expiry)
            break
    result["httpOnly"] = bool(item.get("httpOnly", False))
    result["secure"] = bool(item.get("secure", True))
    same_site = str(item.get("sameSite", "None")).lower().replace("_", "-")
    result["sameSite"] = {"lax": "Lax", "strict": "Strict", "none": "None",
                           "no-restriction": "None"}.get(same_site, "None")
    return result


def load_cookies(path: Path) -> list[dict[str, Any]]:
    if not path.is_file():
        raise ValueError(f"Missing cookie file: {path}")
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as exc:
        raise ValueError(f"Cannot read cookie file: {type(exc).__name__}") from None
    if isinstance(data, dict):
        data = data.get("cookies")
    if not isinstance(data, list):
        raise ValueError("Cookie file must contain a JSON list or a cookies list")
    cookies = []
    for index, item in enumerate(data, 1):
        cookie = _cookie(item, index)
        if "domain" in cookie:
            host = cookie["domain"].lstrip(".").lower()
        else:
            url = urlsplit(cookie["url"])
            if url.scheme != "https":
                continue
            host = url.hostname or ""
        if host == "facebook.com" or host.endswith(".facebook.com"):
            cookies.append(cookie)
    names = {item["name"] for item in cookies if item["value"]}
    if not {"c_user", "xs"} <= names:
        raise ValueError("Cookie file must contain non-empty c_user and xs cookies")
    return cookies


async def launch_context(
    playwright: Playwright, config: AppConfig, cookies: list[dict[str, Any]], *, show: bool, offline: bool = False
) -> tuple[Browser, BrowserContext]:
    browser = await playwright.chromium.launch(headless=not show, chromium_sandbox=True)
    try:
        return browser, await new_cookie_context(browser, config, cookies, offline=offline)
    except Exception:
        await browser.close()
        raise


async def new_cookie_context(
    browser: Browser, config: AppConfig, cookies: list[dict[str, Any]], *, offline: bool = False,
) -> BrowserContext:
    context = await browser.new_context(
        viewport={"width": config.browser.viewport_width, "height": config.browser.viewport_height},
        offline=offline,
    )
    try:
        await context.add_cookies(cookies)
    except BrowserError:
        raise ValueError("Chromium rejected the local Facebook cookies") from None
    active = await context.cookies("https://www.facebook.com/")
    if not {"c_user", "xs"} <= {item["name"] for item in active if item.get("value")}:
        raise ValueError("Required Facebook cookies were not accepted by Chromium")
    return context


async def doctor(config: AppConfig, *, show: bool = False) -> str:
    cookies = load_cookies(config.paths.cookies)
    async with async_playwright() as playwright:
        browser, context = await launch_context(playwright, config, cookies, show=show, offline=True)
        try:
            await context.new_page()
        finally:
            await browser.close()
    return "Offline Chromium and local cookies are valid; Facebook access was not tested."

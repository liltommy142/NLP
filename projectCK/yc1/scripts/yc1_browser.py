"""Local Facebook session and permalink helpers for YC1."""

from __future__ import annotations

import base64
import binascii
from dataclasses import dataclass
from email.utils import parsedate_to_datetime
import json
from pathlib import Path
import re
import time
import tomllib
from typing import Any
from urllib.parse import urlsplit

from playwright.async_api import Browser, BrowserContext, Error as BrowserError, Playwright

YC1_ROOT = Path(__file__).resolve().parents[1]
FACEBOOK_HOSTS = {"facebook.com", "www.facebook.com", "m.facebook.com", "mbasic.facebook.com"}
LOGIN_PATH = re.compile(r"/(login|checkpoint|recover|two_step_verification)")


@dataclass(frozen=True)
class FacebookConfig:
    group_id: str
    cookies: Path
    viewport_width: int
    viewport_height: int
    navigation_timeout_seconds: int


def load_config(path: Path) -> FacebookConfig:
    with path.open("rb") as source:
        config = tomllib.load(source)
    group = config.get("group", {})
    browser = config.get("browser", {})
    paths = config.get("paths", {})
    group_id = group.get("id")
    if not isinstance(group_id, str) or not re.fullmatch(r"[0-9]+", group_id):
        raise ValueError("Set a numeric group.id in the YC1 Facebook configuration")
    cookies = (path.parent / paths.get("cookies", "cookies.json")).resolve()
    if not cookies.is_relative_to(YC1_ROOT):
        raise ValueError("The Facebook cookie file must be inside YC1")
    viewport_width = browser.get("viewport_width", 1280)
    viewport_height = browser.get("viewport_height", 800)
    timeout = browser.get("navigation_timeout_seconds", 45)
    if any(type(value) is not int or value < 1 for value in (viewport_width, viewport_height, timeout)):
        raise ValueError("YC1 browser dimensions and timeout must be positive integers")
    return FacebookConfig(group_id, cookies, viewport_width, viewport_height, timeout)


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
    playwright: Playwright, config: FacebookConfig, cookies: list[dict[str, Any]], *, show: bool, offline: bool = False
) -> tuple[Browser, BrowserContext]:
    browser = await playwright.chromium.launch(headless=not show, chromium_sandbox=True)
    try:
        return browser, await new_cookie_context(browser, config, cookies, offline=offline)
    except Exception:
        await browser.close()
        raise


async def new_cookie_context(
    browser: Browser, config: FacebookConfig, cookies: list[dict[str, Any]], *, offline: bool = False,
) -> BrowserContext:
    context = await browser.new_context(
        viewport={"width": config.viewport_width, "height": config.viewport_height},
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


def facebook_path(url: str) -> str:
    parts = urlsplit(url)
    if parts.scheme == "https" and parts.netloc.lower() in FACEBOOK_HOSTS:
        return parts.path
    return ""


def response_payloads(text: str) -> tuple[list[dict[str, Any]], bool]:
    payloads: list[dict[str, Any]] = []
    damaged = False
    # Only LF separates JSON documents. U+2028 and U+0085 are valid in captions.
    for line in text.split("\n"):
        if not line.strip():
            continue
        try:
            payload = json.loads(line)
        except ValueError:
            damaged = True
            continue
        if not isinstance(payload, dict):
            damaged = True
            continue
        payloads.append(payload)
    return payloads, damaged or not payloads


def nested_object(node: Any, *keys: str) -> dict[str, Any]:
    for key in keys:
        if not isinstance(node, dict):
            return {}
        node = node.get(key)
    return node if isinstance(node, dict) else {}


def group_post_url_parts(url: object) -> tuple[str, str] | None:
    if not isinstance(url, str):
        return None
    try:
        parts = urlsplit(url)
    except ValueError:
        return None
    if parts.scheme != "https" or parts.netloc.lower() not in FACEBOOK_HOSTS:
        return None
    match = re.fullmatch(r"/groups/([0-9]+)/(?:posts|permalink)/([0-9]+)/?", parts.path)
    return match.groups() if match else None


def facebook_post_id(value: object) -> str | None:
    if type(value) is int and value > 0:
        return str(value)
    if not isinstance(value, str):
        return None
    if re.fullmatch(r"[0-9]+", value):
        return value
    try:
        decoded = base64.b64decode(value + "=" * (-len(value) % 4), validate=True).decode("ascii")
    except (binascii.Error, UnicodeError, ValueError):
        return None
    match = re.fullmatch(r"(?:Post:|S:[^:]+:VK:)([0-9]+)", decoded)
    return match.group(1) if match else None


def canonical_post_id(node: dict[str, Any], group_id: str, *, scoped: bool) -> str | None:
    story = nested_object(node, "comet_sections", "content", "story")
    ids = {pid for pid in (facebook_post_id(node.get("id")), facebook_post_id(node.get("post_id")),
                           facebook_post_id(story.get("id")), facebook_post_id(story.get("post_id"))) if pid}
    groups: set[str] = set()
    for source in (node, story):
        for field in ("permalink_url", "url", "wwwURL"):
            parts = group_post_url_parts(source.get(field))
            if parts:
                groups.add(parts[0])
                ids.add(parts[1])
        if source.get("group_id") is not None:
            groups.add(str(source["group_id"]))
        for field in ("group", "owning_group", "target", "to"):
            target = nested_object(source, field)
            if target.get("id") and (field in ("group", "owning_group") or target.get("__typename") == "Group"):
                groups.add(str(target["id"]))
    if len(ids) != 1 or (groups and groups != {group_id}):
        return None
    return next(iter(ids)) if groups or scoped else None


def retry_timestamp(value: str | None) -> float | None:
    if not value:
        return None
    value = value.strip()
    try:
        return time.time() + int(value) if value.isdecimal() else parsedate_to_datetime(value).timestamp()
    except (TypeError, ValueError, OverflowError):
        return None


def is_rate_payload(payload: object) -> bool:
    if not isinstance(payload, dict):
        return False
    errors = payload.get("errors")
    if isinstance(errors, list) and any(
        isinstance(error, dict) and str(error.get("code")) == "1675004" for error in errors
    ):
        return True
    for key in ("incremental", "completed"):
        chunks = payload.get(key)
        if isinstance(chunks, list) and any(is_rate_payload(chunk) for chunk in chunks):
            return True
    return False

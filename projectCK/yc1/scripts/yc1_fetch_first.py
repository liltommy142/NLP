"""Fetch first attached photos using the local YC1 Facebook session."""

import argparse
import asyncio
from datetime import datetime
from itertools import islice
import json
import os
from pathlib import Path
import sys
import time
from urllib.parse import urlsplit

from playwright.async_api import Error as BrowserError, async_playwright

from post_url import get_numeric_post_id, is_numeric_id
from yc1_browser import (
    LOGIN_PATH, YC1_ROOT, canonical_post_id, facebook_path, group_post_url_parts,
    is_rate_payload, launch_context, load_config, load_cookies, nested_object,
    response_payloads, retry_timestamp,
)
from yc1_photo_order import FirstPhotoUnavailable, first_attached_photo

STORY_WRAPPERS = {"require", "__bbox", "result", "payload", "response", "preload", "data", "node", "node_v2",
                  "nodes", "story", "post", "permalink", "permalink_story", "group_post", "story_by_fbid",
                  "group", "viewer", "incremental", "items", "completed"}
PHOTO_SUFFIXES = {".jpg", ".jpeg", ".png", ".webp"}

class FacebookAccessError(RuntimeError):
    """Stop on a Facebook access or service limit."""


class FacebookRateLimit(FacebookAccessError):
    def __init__(self, reason, until):
        super().__init__(reason)
        self.until = until


def inspect_status(status, headers):
    if status in (429, 503):
        raise FacebookRateLimit(f"Facebook returned HTTP {status}.", retry_timestamp(headers.get("retry-after")))
    if status in (401, 403):
        raise FacebookAccessError(f"Facebook returned HTTP {status}.")


def select_photo(payloads, group_id, post_id, retry_after=None):
    pending = list(reversed(payloads))
    first_photo = None
    while pending:
        node = pending.pop()
        if isinstance(node, list):
            pending.extend(reversed(node))
        elif isinstance(node, dict):
            if is_rate_payload(node):
                raise FacebookRateLimit("Facebook limited access (1675004).", retry_after)
            path = node.get("path", [])
            if node.get("errors") or not isinstance(path, list) or any(
                not isinstance(key, str) or key not in STORY_WRAPPERS for key in path
            ):
                continue
            kind = node.get("__typename")
            if kind not in (None, "Story", "Post", "GroupPost", "Group", "Viewer", "Query"):
                continue
            if canonical_post_id(node, group_id, scoped=True) != post_id:
                pending.extend(value for key, value in node.items() if key in STORY_WRAPPERS)
                continue
            if first_photo is None:
                story = nested_object(node, "comet_sections", "content", "story") or node
                try:
                    first_photo = first_attached_photo(story.get("attachments"))
                except FirstPhotoUnavailable:
                    pass
    return first_photo


async def post_photo(page, group_id, post_id, timeout_ms):
    responses = []

    def observe(response):
        if facebook_path(response.url).rstrip("/") == "/api/graphql":
            responses.append(response)

    page.on("response", observe)
    try:
        url = f"https://www.facebook.com/groups/{group_id}/posts/{post_id}/"
        navigation = await page.goto(url, wait_until="domcontentloaded", timeout=timeout_ms)
        if navigation is None:
            return None
        inspect_status(navigation.status, navigation.headers)
        if LOGIN_PATH.search(facebook_path(page.url)) or await page.locator(
            'form#login_form, input[name="pass"]'
        ).first.is_visible():
            raise FacebookAccessError("Facebook requires login or account verification.")
        if navigation.status != 200 or group_post_url_parts(page.url) != (group_id, post_id):
            return None

        # Permalink attachments can arrive in a deferred response after the main document.
        await page.wait_for_timeout(2000)
        payloads = []
        retry_after = retry_timestamp(navigation.headers.get("retry-after"))
        for script in await page.locator('script[type="application/json"]').all_text_contents():
            try:
                payloads.append(json.loads(script))
            except (ValueError, RecursionError):
                continue
        for response in tuple(responses):
            inspect_status(response.status, response.headers)
            hint = retry_timestamp(response.headers.get("retry-after"))
            if hint is not None and (retry_after is None or hint > retry_after):
                retry_after = hint
            if response.status == 200:
                try:
                    body = await asyncio.wait_for(response.text(), timeout=6)
                    parts, damaged = response_payloads(body.removeprefix("for (;;);"))
                except (BrowserError, TimeoutError, RecursionError):
                    continue
                if not damaged:
                    payloads.extend(parts)
        return select_photo(payloads, group_id, post_id, retry_after)
    finally:
        page.remove_listener("response", observe)


async def save_photo(context, url, directory, source_line):
    target = urlsplit(url)
    if (target.scheme != "https" or target.username is not None
            or target.port not in (None, 443) or not (target.hostname or "").endswith(".fbcdn.net")):
        raise ValueError("Unexpected CDN URL")
    response = await context.request.get(url, max_redirects=0, timeout=15000)
    try:
        if response.status in (429, 503):
            inspect_status(response.status, response.headers)
        if not response.ok:
            raise ValueError(f"CDN HTTP {response.status}")
        suffix = {"image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp"}.get(
            response.headers.get("content-type", "").split(";")[0]
        )
        if not suffix:
            raise ValueError("Unsupported CDN photo type")
        data = await response.body()
        if not 0 < len(data) <= 10 * 1024 * 1024:
            raise ValueError("Photo outside size limit")
        destination = directory / f"{source_line}{suffix}"
        temporary = destination.with_suffix(".partial")
        temporary.write_bytes(data)
        temporary.replace(destination)
    finally:
        await response.dispose()


def local_time(timestamp):
    return datetime.fromtimestamp(timestamp).astimezone().isoformat(timespec="seconds")


async def run(args):
    config = load_config(args.config.resolve())
    args.images_dir.mkdir(parents=True, exist_ok=True)
    cooldown = args.images_dir / "facebook_cooldown.json"
    if cooldown.is_file():
        until = json.loads(cooldown.read_text(encoding="utf-8"))["retry_until"]
        if until > time.time():
            raise FacebookAccessError(f"Facebook cooldown is active until {local_time(until)}.")
    saved_lines = {int(path.stem) for path in args.images_dir.iterdir()
                   if path.is_file() and path.suffix in PHOTO_SUFFIXES and is_numeric_id(path.stem)}
    start = args.start
    if args.continue_after_saved:
        latest = max((line for line in saved_lines if args.start <= line <= args.end), default=args.start - 1)
        start = latest + 1
        print(f"Continuing at source line {start}. Earlier missing lines are deferred.", flush=True)
    if start > args.end:
        return
    os.environ["PLAYWRIGHT_BROWSERS_PATH"] = str(YC1_ROOT / ".cache" / "ms-playwright")
    async with async_playwright() as playwright:
        browser, context = await launch_context(playwright, config, load_cookies(config.cookies), show=False)
        try:
            page = await context.new_page()
            with args.manifest.open(encoding="utf-8-sig") as source:
                for line_number, line in enumerate(islice(source, start - 1, args.end), start):
                    if line_number in saved_lines:
                        continue
                    post_id = get_numeric_post_id(json.loads(line).get("post_id"))
                    if not post_id:
                        print(f"{line_number}: invalid_post_id", flush=True)
                        continue
                    photo = await post_photo(page, config.group_id, post_id, config.navigation_timeout_seconds * 1000)
                    if photo is None:
                        print(f"{line_number}: attachment_order_unavailable", flush=True)
                        continue
                    try:
                        await save_photo(context, photo, args.images_dir, line_number)
                    except ValueError as error:
                        print(f"{line_number}: {error}", flush=True)
                    else:
                        print(f"{line_number}: first_photo_saved", flush=True)
        except FacebookRateLimit as error:
            if error.until is None:
                raise FacebookAccessError(f"{error} Facebook did not specify a retry time.") from None
            temporary = cooldown.with_suffix(".partial")
            temporary.write_text(json.dumps({
                "retry_until": error.until, "reason": str(error), "source": "Retry-After",
            }), encoding="utf-8")
            temporary.replace(cooldown)
            raise FacebookAccessError(f"{error} Retry after {local_time(error.until)}.") from None
        finally:
            await browser.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--config", type=Path, default=YC1_ROOT / "facebook.toml", help="YC1 Facebook configuration")
    parser.add_argument("--start", type=int, required=True)
    parser.add_argument("--end", type=int, required=True)
    parser.add_argument("--images-dir", type=Path, required=True)
    parser.add_argument("--continue-after-saved", action="store_true",
                        help="Start after the highest saved source line; defer earlier missing photos")
    args = parser.parse_args()
    if args.start < 1 or args.end < args.start:
        parser.error("Supply a valid inclusive line range")
    asyncio.run(run(args))


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, FacebookAccessError) as error:
        sys.exit(str(error))
    except BrowserError:
        sys.exit("Chromium could not read the Facebook page. Photos already saved are kept.")
    except KeyboardInterrupt:
        sys.exit("Stopped. Re-run to continue from the photos already saved.")

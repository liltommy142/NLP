"""Match a single archived post to its own photo on a Facebook permalink."""

from __future__ import annotations

import asyncio
import json
from collections.abc import Iterator
from dataclasses import replace
from typing import Any

from playwright.async_api import Error as BrowserError, Page, Response

from .config import AppConfig
from .crawler import LOGIN_PATH, facebook_path, response_payloads
from .models import Post
from .parser import _photo_evidence, canonical_post_id, extract_metadata, group_post_url_parts, nested_object
from .policy import AccessPolicy, AuthenticationRequired
from .validation import validate_post


# Follow only known document wrappers. A Story under comments, recommendations,
# other attachments or a deferred fragment of an unrelated connection is not proof.
_WRAPPERS = {
    "require", "__bbox", "result", "payload", "response", "preload", "data",
    "node", "nodes", "story", "post", "permalink", "permalink_story", "group_post",
    "story_by_fbid", "group", "viewer", "incremental", "items", "completed",
}


def _stories(payload: object, policy: AccessPolicy) -> Iterator[dict[str, Any]]:
    todo = [payload]
    while todo:
        node = todo.pop()
        if isinstance(node, list):
            todo.extend(node)
        elif isinstance(node, dict):
            policy.inspect_payload(node)
            path = node.get("path", [])
            if node.get("errors") or not isinstance(path, list) or any(
                not isinstance(key, str) or key not in _WRAPPERS for key in path
            ):
                continue
            kind = node.get("__typename")
            if kind in ("Story", "Post", "GroupPost") or (
                kind is None and ("comet_sections" in node or "message" in node and "attachments" in node)
            ):
                yield node
            elif kind in (None, "Group", "Viewer", "Query"):
                todo.extend(value for key, value in node.items() if key in _WRAPPERS)


def _match(node: dict[str, Any], group_id: str, candidate: Post) -> Post | None:
    if canonical_post_id(node, group_id, scoped=False) != candidate.post_id:
        return None
    story = nested_object(node, "comet_sections", "content", "story") or node
    caption = nested_object(story, "message").get("text")
    if caption is None:
        caption = ""
    if not isinstance(caption, str) or caption.split() != candidate.caption.split():
        return None
    author, date = extract_metadata(node)
    if (author and author != candidate.author.strip()) or (date and date != candidate.date):
        return None
    photo = _photo_evidence(story)
    if photo:
        return replace(candidate, photo_width=photo[0], photo_format=photo[1])
    return None


async def verify_url(page: Page, config: AppConfig, policy: AccessPolicy, candidate: Post) -> Post | None:
    """Never promote an inconclusive result. A challenge must pause both workers."""
    try:
        validate_post(candidate, config.group_id)
    except ValueError:
        return None

    responses: list[Response] = []

    def observe(response: Response) -> None:
        if facebook_path(response.url).rstrip("/") == "/api/graphql":
            responses.append(response)

    page.on("response", observe)
    try:
        # Never navigate to an arbitrary URL supplied by an archive.
        url = f"https://www.facebook.com/groups/{config.group_id}/posts/{candidate.post_id}/"
        nav = await page.goto(url, wait_until="domcontentloaded",
                              timeout=config.browser.navigation_timeout_seconds * 1000)
        if nav:
            policy.inspect_response(nav.status, nav.headers)
        await page.wait_for_timeout(2000)
        texts = await page.locator('script[type="application/json"]').all_text_contents()
        result = None
        for text in texts:
            try:
                data = json.loads(text)
            except (ValueError, RecursionError):
                continue
            for node in _stories(data, policy):
                result = result or _match(node, config.group_id, candidate)
        # A late service limit overrides any earlier match.
        for response in tuple(responses):
            policy.inspect_response(response.status, response.headers)
            if response.status != 200:
                continue
            try:
                body = await asyncio.wait_for(response.text(), timeout=10)
                parts, damaged = response_payloads(body.removeprefix("for (;;);"))
            except (BrowserError, TimeoutError, RecursionError):
                continue
            for part in parts:
                for node in _stories(part, policy):
                    if not damaged and result is None:
                        result = _match(node, config.group_id, candidate)
        if LOGIN_PATH.search(facebook_path(page.url)) or await page.locator(
            'form#login_form, input[name="pass"]'
        ).first.is_visible():
            raise AuthenticationRequired("Facebook login or checkpoint required")
        if nav and nav.status == 200 and group_post_url_parts(page.url) == (config.group_id, candidate.post_id):
            return result
        return None
    finally:
        page.remove_listener("response", observe)

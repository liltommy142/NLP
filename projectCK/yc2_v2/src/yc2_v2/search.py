"""Bounded discovery on the configured group's normal search page."""
from __future__ import annotations

import asyncio
import json
from collections import deque
from collections.abc import Awaitable, Callable, Iterator
from urllib.parse import parse_qs, urlencode, urlsplit

from playwright.async_api import Page, Response

from .config import AppConfig
from .crawler import LOGIN_PATH, facebook_path, request_variables, response_payloads
from .models import Post
from .parser import nested_object, parse_candidate
from .policy import AccessPolicy, AuthenticationRequired, CrawlStopped


_CONNECTIONS = (
    ("results",), ("search_results",), ("search_serp", "see_more_query"),
    ("search_serp", "results"), ("serpResponse", "results"),
    ("serpResponse", "see_more_query"), ("search", "results"),
)


def _edges(payload: dict) -> Iterator[dict]:
    """Follow only search-result edges and their streamed continuations."""
    data = payload.get("data")
    path = payload.get("path", [])
    if not isinstance(path, list):
        return
    for keys in _CONNECTIONS:
        if not path:
            connection = nested_object(data, *keys)
        elif path == list(keys):
            connection = nested_object(data)
        elif path[:len(keys) + 1] == [*keys, "edges"] and (
            len(path) == len(keys) + 1 or len(path) == len(keys) + 2 and type(path[-1]) is int
        ):
            connection = {"edges": payload.get("items", data if isinstance(data, list) else [data])}
        else:
            continue
        edges = connection.get("edges")
        if isinstance(edges, list):
            yield from (edge for edge in edges if isinstance(edge, dict))
    parts = payload.get("incremental")
    if isinstance(parts, list):
        for part in parts:
            if isinstance(part, dict):
                yield from _edges(part)


def _stories(edge: dict) -> Iterator[dict]:
    # Never walk arbitrary nested stories, shared posts, comments or suggestions.
    kind = edge.get("__typename")
    if kind in ("Story", "Post", "GroupPost") or "comet_sections" in edge or "post_id" in edge:
        yield edge
        return
    if kind is not None and (not isinstance(kind, str) or "Search" not in kind
                             or any(x in kind for x in ("Comment", "Suggested", "Recommendation"))):
        return
    for key in ("node", "relay_rendering_strategy", "view_model", "story", "result"):
        child = edge.get(key)
        if isinstance(child, dict):
            yield from _stories(child)


def _embedded(value: object) -> Iterator[dict]:
    """Locate Relay preloads, stopping at the GraphQL document boundary."""
    if isinstance(value, list):
        for child in value:
            yield from _embedded(child)
    elif isinstance(value, dict):
        if "data" in value or "errors" in value:
            yield value
            return
        for key in ("require", "__bbox", "result", "payload", "response", "preload"):
            yield from _embedded(value.get(key))


async def search_group(
    page: Page, config: AppConfig, policy: AccessPolicy, keyword: str, *,
    pace: Callable[[], Awaitable[None]], on_page: Callable[[tuple[Post, ...]], bool],
) -> int:
    """Return unique, valid results observed. Zero does not certify exhaustion."""
    pending: deque[Response] = deque()
    seen: set[str] = set()

    def observe(response: Response) -> None:
        if facebook_path(response.url).rstrip("/") != "/api/graphql":
            return
        if response.status != 200:
            pending.append(response)
            return
        body = (response.request.post_data_buffer or b"").decode("utf-8", errors="replace")
        name = parse_qs(body).get("fb_api_req_friendly_name", [""])[0]
        if "SearchCometResults" not in name:
            return
        try:
            variables = request_variables(body)
        except ValueError:
            return
        text = nested_object(variables, "args").get("text") or variables.get("query")
        group = variables.get("groupID") or variables.get("groupId") or variables.get("group_id")
        if (not text or text == keyword) and (not group or str(group) == config.group_id):
            pending.append(response)

    async def guard() -> None:
        path = facebook_path(page.url)
        if LOGIN_PATH.search(path) or await page.locator('form#login_form, input[name="pass"]').first.is_visible():
            raise AuthenticationRequired("Facebook search requires login or checkpoint")
        query = parse_qs(urlsplit(page.url).query).get("q")
        if path.rstrip("/") != f"/groups/{config.group_id}/search" or query and query != [keyword]:
            raise AuthenticationRequired("Search left the configured group or query")

    def collect(payload: dict, batch: dict[str, Post]) -> None:
        policy.inspect_payload(payload)
        for edge in _edges(payload):
            for node in _stories(edge):
                post, _ = parse_candidate(node, config.group_id, scoped=False)
                if post and post.post_id not in seen:
                    batch.setdefault(post.post_id, post)

    await pace()
    page.on("response", observe)
    try:
        url = config.group_url + "search/?" + urlencode({"q": keyword})
        nav = await page.goto(url, wait_until="domcontentloaded")
        if nav:
            policy.inspect_response(nav.status, nav.headers)
        if not nav or nav.status != 200:
            raise CrawlStopped("Group search unavailable")
        for step in range(1 + min(5, config.crawl.max_idle_scrolls)):
            if step:
                await pace()
                await guard()
                await page.keyboard.press("PageDown")
            await page.wait_for_timeout(1500)
            await guard()
            batch: dict[str, Post] = {}
            if step == 0:
                scripts = await page.locator('script[type="application/json"]').all_text_contents()
                for text in scripts:
                    try:
                        document = json.loads(text)
                    except (ValueError, RecursionError):
                        continue
                    for payload in _embedded(document):
                        collect(payload, batch)
            while pending:
                response = pending.popleft()
                policy.inspect_response(response.status, response.headers)
                if response.status != 200:
                    continue
                try:
                    text = await asyncio.wait_for(response.text(), 15)
                except TimeoutError:
                    raise CrawlStopped("Group search response timed out") from None
                payloads, damaged = response_payloads(text.removeprefix("for (;;);"))
                for payload in payloads:
                    if damaged:
                        policy.inspect_payload(payload)
                    else:
                        collect(payload, batch)
            await guard()
            if batch:
                seen.update(batch)
                if not on_page(tuple(batch.values())):
                    break
        return len(seen)
    finally:
        page.remove_listener("response", observe)

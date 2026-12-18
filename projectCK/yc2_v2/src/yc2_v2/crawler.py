from __future__ import annotations

import asyncio
import json
import re
import time
from collections.abc import Awaitable, Callable
from typing import Any
from urllib.parse import parse_qs, urlencode, urlsplit

from playwright.async_api import BrowserContext, Error as BrowserError, Page, Response, Route, async_playwright

from .browser import launch_context, load_cookies
from .config import AppConfig
from .landing import document_scripts, parse_landing
from .metrics import Discovery
from .models import CommitResult, CrawlPlan, ParsedPage
from .parser import FACEBOOK_HOSTS, parse_feed_payloads
from .policy import AccessPolicy, AuthenticationRequired, CrawlStopped, PageBudgetExhausted, RateLimited
from .storage import Store


FEED_QUERY = "GroupsCometFeedRegularStoriesPaginationQuery"
LOGIN_PATH = re.compile(r"/(login|checkpoint|recover|two_step_verification)")


def facebook_path(url: str) -> str:
    parts = urlsplit(url)
    if parts.scheme == "https" and parts.netloc.lower() in FACEBOOK_HOSTS:
        return parts.path
    return ""


def feed_body(request, url: str) -> str:
    if request.method != "POST" or facebook_path(url).rstrip("/") != "/api/graphql":
        return ""
    body = (request.post_data_buffer or b"").decode("utf-8", errors="replace")
    if parse_qs(body).get("fb_api_req_friendly_name") == [FEED_QUERY]:
        return body
    return ""


def request_variables(body: str) -> dict[str, Any]:
    try:
        value = json.loads(parse_qs(body).get("variables", ["{}"])[0])
    except (ValueError, TypeError):
        raise ValueError("Invalid GraphQL variables") from None
    if not isinstance(value, dict):
        raise ValueError("GraphQL variables must be an object")
    return value


def request_group(data: dict[str, Any]) -> str:
    return str(data.get("groupID") or data.get("groupId") or data.get("group_id") or data.get("id") or "")


def _chronological(variables: dict[str, Any], sorted_url: bool) -> bool:
    orders = [variables[key] for key in ("sortingSetting", "sorting_setting")
              if variables.get(key) is not None]
    return all(x == "CHRONOLOGICAL" for x in orders) if orders else sorted_url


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


class FeedCollector:
    def __init__(self, config: AppConfig, store: Store, plan: CrawlPlan, policy: AccessPolicy, logger):
        self.config = config
        self.store = store
        self.plan = plan
        self.policy = policy
        self.logger = logger
        self.cursor, self.ended = store.cursor(plan.stream)
        self.total = store.count
        self.sample = Discovery()
        self.chronological = plan.stream == "feed_chronological"
        self.sorted_url = False
        self.first_request = True
        self.expected = self.cursor or None
        self.consumed: set[str] = set()
        self.responses: asyncio.Queue[Response] = asyncio.Queue()
        self.received = 0
        self.html_candidates = 0

    def observe(self, response: Response) -> None:
        if feed_body(response.request, response.url):
            self.responses.put_nowait(response)

    async def route(self, route: Route) -> None:
        request = route.request
        if request.resource_type in {"image", "media", "font"}:
            await route.abort()
            return
        body = feed_body(request, request.url) if self.first_request else ""
        if body:
            try:
                variables = request_variables(body)
                if request_group(variables) == self.config.group_id:
                    if self.chronological and self.cursor:
                        # The first request can precede DOMContentLoaded and guard().
                        url = getattr(getattr(request, "frame", None), "url", "")
                        order = parse_qs(urlsplit(url).query, keep_blank_values=True).get("sorting_setting")
                        if (order is not None and order != ["CHRONOLOGICAL"]) or not _chronological(
                            variables, order == ["CHRONOLOGICAL"] or self.sorted_url
                        ):
                            await route.fallback()
                            return
                    # Pin the first request before responses can arrive out of order.
                    self.first_request = False
                    if not self.cursor:
                        self.expected = variables.get("cursor") or ""
                        await route.fallback()
                        return
                    parsed = parse_qs(body, keep_blank_values=True)
                    variables["cursor"] = self.cursor
                    parsed["variables"] = [json.dumps(variables, separators=(",", ":"))]
                    await route.fallback(post_data=urlencode(parsed, doseq=True))
                    return
            except ValueError:
                pass
        await route.fallback()

    async def guard(self, page) -> None:
        path = facebook_path(page.url)
        login_visible = await page.locator('form#login_form, input[name="pass"]').first.is_visible()
        if LOGIN_PATH.search(path) or login_visible:
            raise AuthenticationRequired("Facebook login or checkpoint required")
        if path.rstrip("/") != f"/groups/{self.config.group_id}":
            raise AuthenticationRequired("Group is inaccessible or the page left the configured group")
        if self.chronological:
            order = parse_qs(urlsplit(page.url).query, keep_blank_values=True).get("sorting_setting")
            if order is not None and order != ["CHRONOLOGICAL"]:
                raise CrawlStopped("Facebook changed the feed order. Checkpoint retained.")
            self.sorted_url = bool(order)

    def save(self, batch: ParsedPage, request_cursor: str = "") -> CommitResult:
        # The URL tab can promote an old ID while the feed response is loading.
        self.total = self.store.count
        remaining = self.plan.goal - self.total
        if remaining <= 0:
            return CommitResult(0, 0, 0)
        result = self.store.commit_page(batch, source=self.plan.stream, max_new=remaining,
                                        request_cursor=request_cursor)
        self.sample.new_posts += result.new_posts
        self.sample.known_ids += result.duplicates + result.recovered
        self.sample.recovered += result.recovered
        self.sample.photo_backfilled += result.photo_backfilled
        self.total += result.inserted
        return result

    async def read_landing(self, page: Page, navigation: Response) -> None:
        """Save initial HTML independently of the pagination cursor and page budget."""
        scripts = await page.locator('script[type="application/json"]').all_text_contents()
        if "text/html" in navigation.headers.get("content-type", "").lower():
            try:
                # Read the existing response, never fetch the group a second time.
                html = await asyncio.wait_for(navigation.text(), 10)
                scripts = list(dict.fromkeys([*scripts, *document_scripts(html)]))
            except (BrowserError, TimeoutError, ValueError):
                # Chromium may have evicted the response. The DOM can still contain preloads.
                pass
        await self.guard(page)
        try:
            batch = parse_landing(scripts, self.config.group_id)
        except RateLimited:
            self.policy.graphql_limit()
        self.policy.check_budget()
        self.html_candidates = len(batch.posts)
        result = self.save(batch) if batch.posts else CommitResult(0, 0, 0)
        self.logger.info("initial HTML", extra={"fields": {
            "stream": self.plan.stream, "resuming": bool(self.cursor),
            "candidates": self.html_candidates, "inserted": result.inserted,
            "new_posts": result.new_posts, "recovered": result.recovered,
            "photo_backfilled": result.photo_backfilled, "duplicates": result.duplicates,
            "total": self.total,
        }})

    async def drain(self) -> int:
        committed = 0
        while not self.responses.empty():
            response = self.responses.get_nowait()
            self.policy.inspect_response(response.status, response.headers)
            if response.status != 200:
                raise CrawlStopped(f"Feed HTTP {response.status}. Checkpoint retained.")
            try:
                # A prefetched page can report a service limit even when the
                # previous page just used the last slot of the session.
                text = await asyncio.wait_for(response.text(), 15)
                payloads, damaged = response_payloads(text.removeprefix("for (;;);"))
                for payload in payloads:
                    self.policy.inspect_payload(payload)
                if self.ended or self.total >= self.plan.goal:
                    continue
                body = (response.request.post_data_buffer or b"").decode("utf-8", errors="replace")
                variables = request_variables(body)
                group = request_group(variables)
                if not group:
                    raise CrawlStopped("Feed request lacks group identity. Checkpoint retained.")
                if group != self.config.group_id:
                    continue
                if self.chronological and not _chronological(variables, self.sorted_url):
                    raise CrawlStopped("Chronological feed order unavailable. Checkpoint retained.")
                requested_cursor = variables.get("cursor") or ""
                if not isinstance(requested_cursor, str):
                    raise ValueError("Invalid cursor")
                if requested_cursor in self.consumed:
                    continue
                if self.expected is not None and requested_cursor != self.expected:
                    raise CrawlStopped("Unexpected feed page. Checkpoint retained.")
                page = parse_feed_payloads(payloads, self.config.group_id, scoped=True)
                self.logger.debug("GraphQL diagnostics", extra={"fields": {
                    "http_status": response.status,
                    "response_length": len(text),
                    "payload_count": len(payloads),
                    "decode_damaged": damaged,
                    "page_complete": page.complete,
                    "has_graphql_errors": any(bool(x.get("errors")) for x in payloads),
                }})
                if damaged or not page.complete:
                    self.store.event("warning", "damaged_page", "Page boundary was not committed")
                    raise CrawlStopped("Incomplete feed response. Checkpoint retained.")
                if not page.ended and (page.next_cursor == requested_cursor or page.next_cursor in self.consumed):
                    raise CrawlStopped("Repeated feed cursor. Checkpoint retained.")
                self.policy.check_budget()
                result = self.save(page, requested_cursor)
                committed += result.inserted
                self.cursor, self.ended = self.store.cursor(self.plan.stream)
                self.expected = self.cursor
                self.consumed.add(requested_cursor)
                self.received += 1
                self.logger.info("page committed", extra={"fields": {
                    "stream": self.plan.stream, "page": self.received,
                    "inserted": result.inserted, "duplicates": result.duplicates,
                    "new_posts": result.new_posts, "recovered": result.recovered,
                    "photo_backfilled": result.photo_backfilled,
                    "legacy_matches": result.legacy_matches,
                    "rejected": result.rejected, "total": self.total,
                }})
                self.policy.committed_page()
            except (ValueError, BrowserError, TimeoutError) as exc:
                self.store.event("warning", "response_error", "Cannot read feed page", error=type(exc).__name__)
                raise CrawlStopped("Cannot read feed page. Checkpoint retained.") from None
        return committed

    async def run(self, context: BrowserContext) -> str:
        if self.total >= self.plan.goal:
            return "target reached"
        if self.ended:
            return "feed already ended"
        page = await context.new_page()
        try:
            return await self.collect(page)
        finally:
            await page.close()

    async def collect(self, page: Page, *, pace: Callable[[], Awaitable[None]] | None = None) -> str:
        """Run on an owned tab or borrow the discovery tab from the worker pair."""
        page.set_default_timeout(self.config.browser.navigation_timeout_seconds * 1000)
        handler = self.route
        await page.route("**/*", handler)
        page.on("response", self.observe)
        started = time.monotonic()
        try:
            if pace:
                await pace()
            navigation = await page.goto(self.config.feed_url(self.plan.stream), wait_until="domcontentloaded")
            if navigation:
                self.policy.inspect_response(navigation.status, navigation.headers)
            if not navigation or navigation.status != 200:
                raise CrawlStopped("Group navigation failed. Checkpoint retained.")
            await self.guard(page)
            await page.wait_for_timeout(2000)
            await self.guard(page)
            await self.read_landing(page, navigation)
            await self.drain()
            idle = 0
            step = 0
            while self.total < self.plan.goal and not self.ended:
                self.policy.check_budget()
                before = self.received
                if pace:
                    await pace()
                    await self.guard(page)
                await page.keyboard.press("PageDown")
                await page.keyboard.press("PageDown")
                await page.wait_for_timeout(int(self.config.crawl.page_pause_seconds * 1000))
                await self.guard(page)
                await self.drain()
                if self.ended or self.total >= self.plan.goal:
                    break
                idle = idle + 1 if before == self.received else 0
                step += 1
                if idle >= self.config.crawl.max_idle_scrolls:
                    return "feed produced no new GraphQL pages"
                if step % self.config.crawl.dom_prune_every == 0:
                    await page.evaluate("""() => {
                        const rows = document.querySelectorAll('div[role="feed"] > div');
                        for (let i = 0; i < rows.length - 20; i++) rows[i].remove();
                    }""")
            return "target reached" if self.total >= self.plan.goal else "feed ended"
        except PageBudgetExhausted:
            # A challenge can appear while we are reading response bodies.
            # Never authorize auto-resume from a login/checkpoint page.
            await self.guard(page)
            raise
        finally:
            page.remove_listener("response", self.observe)
            if self.received or self.html_candidates:
                self.sample.record(self.store, self.logger, self.plan.stream, time.monotonic() - started)
            if pace:
                await page.unroute("**/*", handler)


async def run_collection(config: AppConfig, store: Store, plan: CrawlPlan, logger, *, show: bool) -> str:
    try:
        cookies = load_cookies(config.paths.cookies)
    except ValueError as exc:
        raise AuthenticationRequired(str(exc)) from None
    policy = AccessPolicy(store, plan.max_pages, plan.max_minutes)
    async with async_playwright() as playwright:
        try:
            browser, context = await launch_context(playwright, config, cookies, show=show)
        except ValueError as exc:
            raise AuthenticationRequired(str(exc)) from None
        try:
            return await FeedCollector(config, store, plan, policy, logger).run(context)
        finally:
            await browser.close()

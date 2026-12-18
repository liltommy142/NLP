from __future__ import annotations

import asyncio
import hashlib
import json
import re
import time
from collections import Counter, deque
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


MAX_FEED_QUEUE = 32


class FeedReadError(CrawlStopped):
    """The browser could not deliver a response body. Its contents are unknown."""


def cursor_tag(cursor: str) -> str:
    """Correlate checkpoints without exposing a replayable Facebook cursor."""
    return hashlib.sha256(cursor.encode("utf-8")).hexdigest()[:12] if cursor else "start"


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
        self.consumed: set[bytes] = set()
        self.responses: deque[Response] = deque()
        self.prefetched: deque[tuple[str, ParsedPage]] = deque()
        self.arrived = asyncio.Event()
        self.overflow = False
        self.bound_page: Page | None = None
        self.received = self.session_pages = self.steps = 0
        self.html_candidates = 0
        self.stats: Counter[str] = Counter()
        self.reject_reasons: Counter[str] = Counter()

    def observe(self, response: Response) -> None:
        if feed_body(response.request, response.url):
            if len(self.responses) + len(self.prefetched) >= MAX_FEED_QUEUE:
                self.overflow = True
            else:
                self.responses.append(response)
            self.arrived.set()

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
        start = time.perf_counter()
        result = self.store.commit_page(batch, source=self.plan.stream, max_new=remaining,
                                        request_cursor=request_cursor)
        self.stats["feed_commit_ms"] += (time.perf_counter() - start) * 1000
        # Rejection rows are deduplicated in SQLite, but rates measure each encounter.
        self.stats.update(feed_duplicates=result.duplicates, feed_rejected=len(batch.rejections),
                          feed_inserted=result.inserted, feed_total=len(batch.posts) + len(batch.rejections))
        self.reject_reasons.update(item.reason for item in batch.rejections)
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
            start = time.perf_counter()
            batch = parse_landing(scripts, self.config.group_id)
            self.stats["feed_parse_ms"] += (time.perf_counter() - start) * 1000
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

    def _stage(self, requested: str, page: ParsedPage) -> None:
        # Validate the entire chain even when this page belongs to a later batch.
        queued = {key for key, _ in self.prefetched}
        if requested in queued:
            return
        expected = self.expected
        if self.prefetched:
            previous = self.prefetched[-1][1]
            if previous.ended:
                return
            expected = previous.next_cursor
        if expected is not None and requested != expected:
            self.logger.warning("cursor mismatch", extra={"fields": {
                "expected_tag": cursor_tag(expected), "request_tag": cursor_tag(requested),
            }})
            raise CrawlStopped("Unexpected feed page. Checkpoint retained.")
        if not page.ended and (not page.next_cursor or page.next_cursor == requested
                               or page.next_cursor in queued
                               or hashlib.sha256(page.next_cursor.encode()).digest() in self.consumed):
            raise CrawlStopped("Repeated feed cursor. Checkpoint retained.")
        self.prefetched.append((requested, page))

    def _save_ready(self) -> int:
        """Commit only the next linked pages within this batch's budget."""
        committed = 0
        while self.prefetched and self.policy.pages < self.policy.max_pages:
            if self.ended or self.total >= self.plan.goal:
                self.prefetched.clear()
                break
            self.policy.check_budget()
            requested, page = self.prefetched.popleft()
            try:
                result = self.save(page, requested)
            except ValueError as exc:
                self._read_failure("commit", exc)
                raise CrawlStopped("Invalid feed data. Checkpoint retained.") from None
            committed += result.inserted
            self.cursor, self.ended = self.store.cursor(self.plan.stream)
            self.expected = self.cursor
            self.consumed.add(hashlib.sha256(requested.encode()).digest())
            self.received += 1
            self.session_pages += 1
            self.policy.committed_page()
            self.logger.info("page committed", extra={"fields": {
                "stream": self.plan.stream, "page": self.session_pages, "batch_page": self.received,
                "request_tag": cursor_tag(requested),
                "checkpoint_tag": "end" if self.ended else cursor_tag(self.cursor),
                "feed_advanced": self.ended or self.cursor != requested,
                "inserted": result.inserted, "duplicates": result.duplicates,
                "new_posts": result.new_posts, "recovered": result.recovered,
                "photo_backfilled": result.photo_backfilled, "legacy_matches": result.legacy_matches,
                "rejected": result.rejected, "rejection_counts": dict(Counter(r.reason for r in page.rejections)),
                "total": self.total,
            }})
        return committed

    def _read_failure(self, stage: str, exc: Exception) -> None:
        # Browser exceptions can contain URLs, request data or cookies.
        fields = {"stream": self.plan.stream, "stage": stage, "error": type(exc).__name__,
                  "checkpoint_tag": cursor_tag(self.cursor), "pages_saved": self.session_pages}
        self.store.event("warning", "response_error", "Cannot read feed page", **fields)
        self.logger.warning("feed response error", extra={"fields": fields})

    async def _payloads(self, response: Response) -> tuple[list[dict[str, Any]], bool, int]:
        self.policy.inspect_response(response.status, response.headers)
        if response.status != 200:
            raise CrawlStopped(f"Feed HTTP {response.status}. Checkpoint retained.")
        start = time.perf_counter()
        try:
            text = await asyncio.wait_for(response.text(), 15)
        except (BrowserError, TimeoutError) as exc:
            self._read_failure("body", exc)
            raise FeedReadError("Cannot read feed page. Checkpoint retained.") from None
        except ValueError as exc:
            self._read_failure("decode", exc)
            raise CrawlStopped("Invalid feed encoding. Checkpoint retained.") from None
        finally:
            self.stats["feed_wait_ms"] += (time.perf_counter() - start) * 1000
        # Playwright reports offsets from request start, including for prefetched bodies.
        timing = getattr(response.request, "timing", {})
        sent, finished = timing.get("requestStart", -1), timing.get("responseEnd", -1)
        if 0 <= sent <= finished:
            self.stats["graphql_samples"] += 1
            self.stats["graphql_total_ms"] += finished - sent
        start = time.perf_counter()
        payloads, damaged = response_payloads(text.removeprefix("for (;;);"))
        for payload in payloads:
            self.policy.inspect_payload(payload)
        self.stats["feed_parse_ms"] += (time.perf_counter() - start) * 1000
        return payloads, damaged, len(text)

    async def discard_after_gap(self) -> None:
        """Do not step past a missing page. Still honor access errors in later responses."""
        while self.responses:
            try:
                await self._payloads(self.responses.popleft())
            except FeedReadError:
                continue
        if self.overflow:
            raise CrawlStopped("Feed queue full. Checkpoint retained.")
        self.prefetched.clear()
        self.arrived.clear()

    async def drain(self, *, stage_only: bool = False) -> int:
        # Do not discard a page fetched ahead of the budget. Inspect even surplus
        # responses for access limits before the scheduler starts another batch.
        if self.overflow:
            raise CrawlStopped("Feed queue full. Checkpoint retained.")
        committed = 0 if stage_only else self._save_ready()
        while self.responses:
            response = self.responses.popleft()
            try:
                payloads, damaged, length = await self._payloads(response)
            except FeedReadError:
                await self.discard_after_gap()
                raise
            stage = "request"
            try:
                start = time.perf_counter()
                if self.overflow:
                    raise CrawlStopped("Feed queue full. Checkpoint retained.")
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
                requested = variables.get("cursor") or ""
                if not isinstance(requested, str):
                    raise ValueError("Invalid cursor")
                if hashlib.sha256(requested.encode()).digest() in self.consumed:
                    continue
                stage = "parse"
                page = parse_feed_payloads(payloads, self.config.group_id, scoped=True)
                self.stats["feed_parse_ms"] += (time.perf_counter() - start) * 1000
                self.logger.debug("GraphQL diagnostics", extra={"fields": {
                    "http_status": response.status, "response_length": length,
                    "payload_count": len(payloads), "decode_damaged": damaged,
                    "page_complete": page.complete,
                    "has_graphql_errors": any(bool(x.get("errors")) for x in payloads),
                }})
                if damaged or not page.complete:
                    self.store.event("warning", "damaged_page", "Page boundary was not committed")
                    raise CrawlStopped("Incomplete feed response. Checkpoint retained.")
                self._stage(requested, page)
            except ValueError as exc:
                self._read_failure(stage, exc)
                raise CrawlStopped("Invalid feed data. Checkpoint retained.") from None
            if not stage_only:
                committed += self._save_ready()
        self.arrived.clear()
        if self.prefetched and not stage_only:
            self.policy.check_budget()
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

    async def detach(self) -> None:
        if self.bound_page is not None:
            page, self.bound_page = self.bound_page, None
            page.remove_listener("response", self.observe)
            await page.unroute("**/*", self.route)

    async def prepare_reopen(self) -> None:
        """Keep the durable boundary and session history, reset only tab-specific state."""
        if self.bound_page is None or self.store.cursor(self.plan.stream) != (self.cursor, self.ended):
            raise CrawlStopped("Feed checkpoint changed outside the active tab.")
        await self.guard(self.bound_page)
        await self.detach()
        await self.discard_after_gap()
        if self.policy.retry_after > time.time():
            reason = "Facebook HTTP Retry-After"
            self.store.set_cooldown(self.policy.retry_after, reason)
            raise RateLimited(reason)
        self.first_request = True
        self.expected = self.cursor or None
        self.sorted_url = False
        self.steps = 0

    async def _open(self, page: Page, pace) -> None:
        page.set_default_timeout(self.config.browser.navigation_timeout_seconds * 1000)
        await page.route("**/*", self.route)
        page.on("response", self.observe)
        self.bound_page = page
        if pace:
            await pace()
        start = time.perf_counter()
        navigation = await page.goto(self.config.feed_url(self.plan.stream), wait_until="domcontentloaded")
        if navigation:
            self.policy.inspect_response(navigation.status, navigation.headers)
        if not navigation or navigation.status != 200:
            raise CrawlStopped("Group navigation failed. Checkpoint retained.")
        await self.guard(page)
        await page.wait_for_timeout(2000)
        self.stats["feed_wait_ms"] += (time.perf_counter() - start) * 1000
        await self.guard(page)
        await self.read_landing(page, navigation)

    async def collect(self, page: Page, *, pace: Callable[[], Awaitable[None]] | None = None,
                      keep_open: bool = False) -> str:
        """Read one batch. Automatic workers retain the page, listener and prefetched responses."""
        started = time.perf_counter()
        if self.bound_page is not None:
            if self.bound_page is not page or self.store.cursor(self.plan.stream) != (self.cursor, self.ended):
                raise CrawlStopped("Feed checkpoint changed outside the active tab.")
        self.policy.started = time.monotonic()
        self.policy.pages = self.received = self.html_candidates = 0
        self.sample = Discovery()
        self.stats.clear()
        self.reject_reasons.clear()
        self.total = self.store.count
        try:
            if self.bound_page is None:
                await self._open(page, pace)
            else:
                await self.guard(page)
            await self.drain()
            idle = 0
            while self.total < self.plan.goal and not self.ended:
                self.policy.check_budget()
                before = self.received
                if pace:
                    await pace()
                    await self.guard(page)
                    # Prefetch may have arrived while the URL worker held the pacing slot.
                    if self.responses:
                        await self.drain()
                        if self.received != before:
                            idle = 0
                            continue
                start = time.perf_counter()
                await page.keyboard.press("PageDown")
                await page.keyboard.press("PageDown")
                pause = self.config.crawl.page_pause_seconds
                if pace:
                    # The shared scheduler still enforces the full interval before the next action.
                    try:
                        await asyncio.wait_for(self.arrived.wait(), timeout=pause)
                    except TimeoutError:
                        pass
                else:
                    await page.wait_for_timeout(int(pause * 1000))
                self.stats["feed_wait_ms"] += (time.perf_counter() - start) * 1000
                await self.guard(page)
                await self.drain()
                if self.ended or self.total >= self.plan.goal:
                    break
                idle = idle + 1 if before == self.received else 0
                self.steps += 1
                if idle >= self.config.crawl.max_idle_scrolls:
                    return "feed produced no new GraphQL pages"
                if self.steps % self.config.crawl.dom_prune_every == 0:
                    await page.evaluate("""() => {
                        const rows = document.querySelectorAll('div[role="feed"] > div');
                        for (let i = 0; i < rows.length - 20; i++) rows[i].remove();
                    }""")
            return "target reached" if self.total >= self.plan.goal else "feed ended"
        except PageBudgetExhausted:
            await self.guard(page)
            raise
        finally:
            if self.received or self.html_candidates:
                self.sample.record(self.store, self.logger, self.plan.stream, time.perf_counter() - started)
            if not keep_open:
                if pace:
                    await self.detach()
                else:
                    page.remove_listener("response", self.observe)
                    self.bound_page = None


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

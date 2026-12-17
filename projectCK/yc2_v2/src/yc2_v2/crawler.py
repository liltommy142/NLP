from __future__ import annotations

import asyncio
import json
import re
from typing import Any
from urllib.parse import parse_qs, urlencode, urlsplit

from playwright.async_api import BrowserContext, Error as BrowserError, Response, Route, async_playwright

from .browser import launch_context, load_cookies
from .config import AppConfig
from .models import CrawlPlan
from .parser import FACEBOOK_HOSTS, parse_feed_payloads
from .policy import AccessPolicy, AuthenticationRequired, CrawlStopped, PageBudgetExhausted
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
        self.cursor, self.ended = store.cursor()
        self.total = store.count  # The CLI holds the single-writer lock.
        self.first_request = True
        self.expected = self.cursor or None
        self.consumed: set[str] = set()
        self.responses: asyncio.Queue[Response] = asyncio.Queue()
        self.received = 0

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

    async def drain(self) -> int:
        committed = 0
        while not self.responses.empty():
            response = self.responses.get_nowait()
            self.policy.inspect_response(response.status, response.headers)
            if self.ended or self.total >= self.plan.goal:
                break
            if response.status != 200:
                raise CrawlStopped(f"Feed HTTP {response.status}. Checkpoint retained.")
            try:
                # A prefetched page can report a service limit even when the
                # previous page just used the last slot of the session.
                text = await asyncio.wait_for(response.text(), 15)
                payloads, damaged = response_payloads(text)
                for payload in payloads:
                    self.policy.inspect_payload(payload)
                body = (response.request.post_data_buffer or b"").decode("utf-8", errors="replace")
                variables = request_variables(body)
                group = request_group(variables)
                if not group:
                    raise CrawlStopped("Feed request lacks group identity. Checkpoint retained.")
                if group != self.config.group_id:
                    continue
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
                remaining = self.plan.goal - self.total
                result = self.store.commit_page(page, max_new=remaining, request_cursor=requested_cursor)
                committed += result.inserted
                self.total += result.inserted
                self.cursor, self.ended = self.store.cursor()
                self.expected = self.cursor
                self.consumed.add(requested_cursor)
                self.received += 1
                self.logger.info("page committed", extra={"fields": {
                    "inserted": result.inserted, "duplicates": result.duplicates,
                    "new_posts": result.new_posts, "recovered": result.recovered,
                    "legacy_matches": result.legacy_matches,
                    "rejected": result.rejected, "total": self.total,
                }})
                self.policy.committed_page()
                if self.ended or self.total >= self.plan.goal:
                    break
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
        page.set_default_timeout(self.config.browser.navigation_timeout_seconds * 1000)
        await page.route("**/*", self.route)
        page.on("response", self.observe)
        try:
            navigation = await page.goto(self.config.group_url, wait_until="domcontentloaded")
            if navigation:
                self.policy.inspect_response(navigation.status, navigation.headers)
            if not navigation or navigation.status != 200:
                raise CrawlStopped("Group navigation failed. Checkpoint retained.")
            await self.guard(page)
            await page.wait_for_timeout(2000)
            await self.guard(page)
            await self.drain()
            idle = 0
            step = 0
            while self.total < self.plan.goal and not self.ended:
                self.policy.check_budget()
                before = self.received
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
            await page.close()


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

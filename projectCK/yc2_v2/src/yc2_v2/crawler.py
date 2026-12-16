from __future__ import annotations

import asyncio
import json
import re
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlencode, urlsplit

from playwright.async_api import BrowserContext, Error as BrowserError, Response, Route, async_playwright

from .browser import launch_context, load_cookies
from .config import AppConfig
from .models import CrawlPlan
from .parser import parse_feed_payloads
from .policy import AccessPolicy, AuthenticationRequired
from .storage import Store


FEED_QUERY = "GroupsCometFeedRegularStoriesPaginationQuery"
LOGIN_PATH = re.compile(r"/(login|checkpoint|recover|two_step_verification)")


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
    for line in text.splitlines():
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
        self.injected = False
        self.responses: asyncio.Queue[Response] = asyncio.Queue()
        self.received = 0

    def observe(self, response: Response) -> None:
        request = response.request
        host = (urlsplit(response.url).hostname or "").lower()
        if ((host == "facebook.com" or host.endswith(".facebook.com")) and "graphql" in response.url
                and request.method == "POST" and FEED_QUERY in ((request.post_data_buffer or b"").decode("utf-8", errors="replace"))):
            self.responses.put_nowait(response)

    async def route(self, route: Route) -> None:
        request = route.request
        if request.resource_type in {"image", "media", "font"}:
            await route.abort()
            return
        body = (request.post_data_buffer or b"").decode("utf-8", errors="replace")
        if (self.cursor and not self.injected and "graphql" in request.url and request.method == "POST"
                and FEED_QUERY in body):
            try:
                parsed = parse_qs(body, keep_blank_values=True)
                variables = request_variables(body)
                if request_group(variables) == self.config.group_id and "cursor" in variables:
                    variables["cursor"] = self.cursor
                    parsed["variables"] = [json.dumps(variables, separators=(",", ":"))]
                    self.injected = True
                    await route.fallback(post_data=urlencode(parsed, doseq=True))
                    return
            except ValueError:
                pass
        await route.fallback()

    async def guard(self, page) -> None:
        path = urlsplit(page.url).path
        login_visible = await page.locator('form#login_form, input[name="pass"]').first.is_visible()
        if LOGIN_PATH.search(path) or login_visible:
            raise AuthenticationRequired("Facebook login or checkpoint required")
        if not path.startswith(f"/groups/{self.config.group_id}"):
            raise AuthenticationRequired("Group is inaccessible or the page left the configured group")

    async def drain(self) -> int:
        committed = 0
        while not self.responses.empty():
            response = self.responses.get_nowait()
            self.policy.inspect_response(response.status, response.headers)
            try:
                body = (response.request.post_data_buffer or b"").decode("utf-8", errors="replace")
                variables = request_variables(body)
                group = request_group(variables)
                if group and group != self.config.group_id:
                    continue
                requested_cursor = variables.get("cursor") or ""
                if self.cursor and requested_cursor != self.cursor:
                    continue
                text = await asyncio.wait_for(response.text(), 15)
                payloads, damaged = response_payloads(text)
                for payload in payloads:
                    self.policy.inspect_payload(payload)
                page = parse_feed_payloads(payloads, self.config.group_id, scoped=group == self.config.group_id)
                self.logger.info("GraphQL diagnostics", extra={"fields": {
                    "http_status": response.status,
                    "response_length": len(text),
                    "payload_count": len(payloads),
                    "decode_damaged": damaged,
                    "page_complete": page.complete,
                    "payload_keys": [list(x.keys()) for x in payloads[:5]],
                    "has_graphql_errors": any(bool(x.get("errors")) for x in payloads),
                }})
                if damaged or not page.complete:
                    self.store.event("warning", "damaged_page", "Page boundary was not committed")
                    continue
                remaining = self.plan.goal - self.store.count
                result = self.store.commit_page(page, max_new=max(remaining, 0))
                committed += result.inserted
                self.cursor, self.ended = self.store.cursor()
                self.received += 1
                self.logger.info("page committed", extra={"fields": {
                    "inserted": result.inserted, "duplicates": result.duplicates,
                    "rejected": result.rejected, "total": self.store.count,
                }})
                self.policy.committed_page()
            except (ValueError, BrowserError, TimeoutError) as exc:
                self.store.event("warning", "response_error", str(exc), error=type(exc).__name__)
        return committed

    async def run(self, context: BrowserContext) -> str:
        if self.ended:
            return "feed already ended"
        page = await context.new_page()
        page.set_default_timeout(self.config.browser.navigation_timeout_seconds * 1000)
        await page.route("**/*", self.route)
        page.on("response", self.observe)
        try:
            navigation = await page.goto(self.config.group_url, wait_until="domcontentloaded")
            if not navigation or navigation.status != 200:
                raise BrowserError("Group navigation failed")
            await self.guard(page)
            await page.wait_for_timeout(2000)
            await self.drain()
            idle = 0
            step = 0
            while self.store.count < self.plan.goal and not self.ended:
                self.policy.check_budget()
                before = self.received
                await page.keyboard.press("PageDown")
                await page.keyboard.press("PageDown")
                await page.wait_for_timeout(int(self.config.crawl.page_pause_seconds * 1000))
                await self.guard(page)
                await self.drain()
                idle = idle + 1 if before == self.received else 0
                step += 1
                if idle >= self.config.crawl.max_idle_scrolls:
                    return "feed produced no new GraphQL pages"
                if step % self.config.crawl.dom_prune_every == 0:
                    await page.evaluate("""() => {
                        const rows = document.querySelectorAll('div[role="feed"] > div');
                        for (let i = 0; i < rows.length - 20; i++) rows[i].remove();
                    }""")
            return "target reached" if self.store.count >= self.plan.goal else "feed ended"
        finally:
            page.remove_listener("response", self.observe)
            await page.close()


async def run_collection(config: AppConfig, store: Store, plan: CrawlPlan, logger, *, show: bool) -> str:
    cookies = load_cookies(config.paths.cookies)
    policy = AccessPolicy(store, plan.max_pages, plan.max_minutes)
    async with async_playwright() as playwright:
        browser, context = await launch_context(playwright, config, cookies, show=show)
        try:
            return await FeedCollector(config, store, plan, policy, logger).run(context)
        finally:
            await browser.close()

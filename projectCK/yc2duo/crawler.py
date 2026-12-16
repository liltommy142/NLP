"""Playwright feed and checkpoint loop adapted from reference/code.zip (code/crawler.py)."""
import asyncio
import json
import re
import time
from email.utils import parsedate_to_datetime
from urllib.parse import parse_qs, urlencode, urlsplit

from playwright.async_api import Error as BrowserError

from teacher import (candidate, extract_cursor, feed_nodes, feed_page_info, find_has_next,
                     is_rate_error, nested_object, search_connections, stories, verified_search_end)

FEED = "GroupsCometFeedRegularStoriesPaginationQuery"
SCROLL_PAUSE = 3.0
DOM_PRUNE_EVERY = 50
DATE_LABEL = re.compile(r"^(Date posted|Ngày đăng)$", re.I)


class Pause(Exception):
    """Both groups share one account."""


class Unavailable(Exception):
    """A problem confined to one group or page."""


def is_facebook(url):
    host = urlsplit(url).hostname or ""
    return host == "facebook.com" or host.endswith(".facebook.com")


def variables(body):
    data = json.loads(parse_qs(body).get("variables", ["{}"])[0])
    if not isinstance(data, dict):
        raise ValueError("Invalid page variables")
    return data


def request_group(data, feed):
    return str(data.get("groupID") or data.get("groupId") or data.get("group_id")
               or (data.get("id") if feed else "") or "")


class Session:
    def __init__(self, folder):
        self.folder = folder
        self.stop = asyncio.Event()
        self.reason = ""

    def pause(self, reason, retry=None):
        if retry is not None:
            self.folder.mkdir(parents=True, exist_ok=True)
            path = self.folder / "facebook_retry_after.txt"
            until = time.time() + 3600
            try:
                if retry:
                    until = time.time() + int(retry) if retry.isdecimal() else parsedate_to_datetime(retry).timestamp()
            except (ValueError, TypeError, OverflowError):
                pass
            until = max(time.time()+60, until, float(path.read_text()) if path.exists() else 0)
            tmp = path.with_suffix(".tmp")
            tmp.write_text(str(until))
            tmp.replace(path)
        self.reason = reason
        self.stop.set()

    def check(self):
        if self.stop.is_set():
            raise Pause(self.reason)


def parse_body(text, session):
    payloads = []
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
        if is_rate_error(payload):
            session.pause("Facebook rate limit", "")
            session.check()
        damaged |= bool(payload.get("errors"))
        payloads.append(payload)
    return payloads, damaged or not payloads


class Collector:
    """Consume responses in order. Never advance a cursor across a failed page."""
    def __init__(self, store, session, goal, *, pair=None, expected=None):
        self.store, self.session, self.goal = store, session, goal
        self.pair, self.expected = pair, expected
        self.mode = "search" if pair else "url" if expected else "feed"
        self.gid = store.gid
        self.base = f"https://www.facebook.com/groups/{self.gid}/"
        self.cursor = store.get("cursor") if self.mode == "feed" else ""
        self.injected = False
        self.damaged = False
        self.ended = False
        self.selected = False
        self.initial = set()
        self.pages = []
        self.queue = asyncio.Queue()
        self.received = 0

    def inspect_status(self, response):
        if response.status in (429, 503):
            self.session.pause(f"Facebook HTTP {response.status}", response.headers.get("retry-after", ""))
        elif response.status in (401, 403):
            self.session.pause("Login or access check required")

    def observe(self, response):
        if not is_facebook(response.url):
            return
        if "graphql" in response.url or response.request.resource_type == "document":
            self.inspect_status(response)
        if "graphql" not in response.url or response.request.method != "POST":
            return
        req = response.request
        body = req.post_data or ""
        if self.mode == "feed" and FEED not in body:
            return
        if self.pair and "SearchCometResults" not in body:
            return
        selected = not self.pair or (self.selected and req not in self.initial)
        self.queue.put_nowait((response, selected))

    async def intercept_route(self, route):
        req = route.request
        if req.resource_type in ("image", "media", "font") or self.session.stop.is_set():
            await route.abort()
            return
        if self.pair and not self.selected and "graphql" in req.url:
            self.initial.add(req)
        if (self.cursor and not self.injected and is_facebook(req.url) and "graphql" in req.url
                and req.method == "POST" and FEED in (req.post_data or "")):
            try:
                parsed = parse_qs(req.post_data, keep_blank_values=True)
                data = variables(req.post_data)
                if request_group(data, True) == self.gid and "cursor" in data:
                    data["cursor"] = self.cursor
                    parsed["variables"] = [json.dumps(data)]
                    self.injected = True
                    await route.fallback(post_data=urlencode(parsed, doseq=True))
                    return
            except ValueError:
                self.damaged = True
        await route.fallback()

    def consume(self, payloads, data, damaged=False):
        self.session.check()
        if self.store.count >= self.goal:
            return
        feed = self.mode == "feed"
        group = request_group(data, feed)
        if group and group != self.gid:
            return
        if self.pair:
            query = nested_object(data, "args").get("text") or data.get("query")
            if query and query != self.pair[0]:
                return
            if data.get("year") and str(data["year"]) != str(self.pair[1]):
                return
        self.damaged |= damaged
        rows, infos = [], []
        scoped_page = bool(group)
        for obj in payloads:
            parent = nested_object(obj, "data", "node")
            source = parent.get("id") if "group_feed" in parent else None
            if feed and source and str(source) != self.gid:
                self.damaged = True
                continue
            scoped_page |= bool(source)
            if feed:
                info = feed_page_info(obj)
                if info:
                    infos.append(info)
            elif self.pair:
                infos.extend(c["page_info"] for c in search_connections(obj) if isinstance(c.get("page_info"), dict))
            nodes = feed_nodes(obj) if feed else stories(obj)
            for node in nodes:
                row, reason = candidate(node, self.gid, scoped=bool(self.expected or (feed and (group or source))),
                                        year=self.pair[1] if self.pair else None, expected=self.expected)
                if row:
                    rows.append(row)
                else:
                    self.store.metrics[reason] += 1
        self.received += 1
        cursor = None
        if infos and any(value != infos[0] for value in infos):
            self.damaged = True
        if feed:
            # Only the feed's own page_info can advance the checkpoint.
            info = {"page_info": infos[0]} if infos else {}
            following = find_has_next(info)
            end = extract_cursor(info)
            current = data.get("cursor") or ""
            if (not self.damaged and (not self.cursor or current == self.cursor) and scoped_page
                    and (following is False or (following is True and isinstance(end, str) and end))):
                self.ended = following is False
                cursor = "" if self.ended else end
        elif self.pair and infos:
            self.pages.append((data.get("cursor"), infos[0]))
        self.store.ingest(rows, self.mode, self.goal, cursor=cursor)
        if cursor is not None:
            self.cursor = cursor
            self.injected = True

    async def drain(self):
        while not self.queue.empty():
            self.session.check()
            response, selected = self.queue.get_nowait()
            try:
                payloads, damaged = parse_body(await asyncio.wait_for(response.text(), 15), self.session)
                if not selected:
                    continue
                data = variables(response.request.post_data or "")
            except (ValueError, BrowserError, TimeoutError):
                self.damaged = True
                continue
            self.consume(payloads, data, damaged or response.status != 200)

    async def guard(self, page):
        self.session.check()
        path = urlsplit(page.url).path
        if (not is_facebook(page.url) or re.search(r"/(login|checkpoint|recover|two_step_verification)", path)
                or await page.locator('form#login_form, input[name="pass"]').first.is_visible()):
            self.session.pause("Facebook login or checkpoint required")
            self.session.check()
        if not path.startswith(f"/groups/{self.gid}/"):
            raise Unavailable("Wrong group or inaccessible page")

    async def visit(self, page):
        url = self.base
        if self.pair:
            url += "search/?" + urlencode({"q": self.pair[0]})
        elif self.expected:
            url += f"posts/{self.expected[0]}/"
        await page.route("**/*", self.intercept_route)
        page.on("response", self.observe)
        nav = await page.goto(url, wait_until="domcontentloaded", timeout=45000)
        await self.guard(page)
        if not nav or nav.status != 200:
            raise Unavailable("Page unavailable")
        if self.expected and urlsplit(page.url).path.rstrip("/") != urlsplit(url).path.rstrip("/"):
            raise Unavailable("Post redirect")
        if self.pair:
            await self.drain()
            await page.get_by_text(DATE_LABEL).first.click(timeout=15000)
            self.selected = True
            await page.get_by_text(str(self.pair[1]), exact=True).first.click(timeout=5000)
            label = re.compile(rf"(Date posted|Ngày đăng).*{self.pair[1]}", re.I)
            await page.get_by_label(label).first.wait_for(timeout=10000)
        await page.wait_for_timeout(2000)
        await self.guard(page)
        if self.expected or (not self.pair and not self.cursor):
            for text in await page.locator('script[type="application/json"]').all_text_contents():
                if "comet_sections" in text:
                    try:
                        payload = json.loads(text)
                    except ValueError:
                        continue
                    docs = payload if isinstance(payload, list) else [payload]
                    docs = [doc for doc in docs if isinstance(doc, dict)]
                    if docs:
                        self.consume(docs, {})
        await self.drain()
        if self.expected:
            return
        idle = 0
        for step in range(1, 101):
            self.session.check()
            if self.ended or self.store.count >= self.goal or idle >= 5:
                break
            before = self.received
            await page.keyboard.press("PageDown")
            await page.keyboard.press("PageDown")
            await page.wait_for_timeout(int(SCROLL_PAUSE * 1000))
            await self.guard(page)
            await self.drain()
            idle = idle + 1 if before == self.received else 0
            if step % DOM_PRUNE_EVERY == 0:
                await page.evaluate("""() => {
                    const f = document.querySelectorAll('div[role="feed"] > div');
                    for (let i = 0; i < f.length - 20; i++) f[i].remove();
                }""")
        await self.drain()
        if (self.pair and idle >= 5 and not self.damaged and self.store.count < self.goal
                and verified_search_end(self.pages)):
            self.store.ingest([], "search", self.goal, completed=self.pair)

    async def run(self, context):
        page = await context.new_page()
        try:
            try:
                await self.visit(page)
            except BrowserError:
                if not page.is_closed():
                    await self.guard(page)
                    await self.drain()
                raise
        finally:
            page.remove_listener("response", self.observe)
            await page.close()

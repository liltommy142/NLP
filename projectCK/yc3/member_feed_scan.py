"""Verify the visible pagination chain of one member's group feed."""

import argparse
import asyncio
import json
from collections import Counter, deque
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from playwright.async_api import Error as BrowserError
from playwright.async_api import async_playwright

from crawler import load_cookies, nested_object, parse_candidate
from graphql_probe import decode_payloads
from member_feed_probe import HOSTS, member_ids


def embedded_feeds(scripts, group_id):
    for script in scripts:
        if "group_member_feed" not in script:
            continue
        try:
            stack = [json.loads(script)]
        except ValueError:
            continue
        while stack:
            node = stack.pop()
            if isinstance(node, list):
                stack.extend(node)
            elif isinstance(node, dict):
                feed = node.get("group_member_feed")
                if isinstance(feed, dict) and str(node.get("id")) == group_id:
                    yield feed
                stack.extend(node.values())


def response_feeds(body, request_body, group_id, user_id):
    fields = parse_qs(request_body or "")
    try:
        variables = json.loads(fields.get("variables", ["{}"])[0])
    except ValueError:
        return
    if not isinstance(variables, dict) or (
        str(variables.get("id")), str(variables.get("memberID"))
    ) != (group_id, user_id):
        return
    if "feedCursor" not in variables:
        return
    cursor = variables["feedCursor"]
    if cursor is not None and (not isinstance(cursor, str) or not cursor):
        return
    payloads, errors = decode_payloads(body)
    if errors:
        return
    for payload in payloads:
        for document in payload if isinstance(payload, list) else [payload]:
            group = nested_object(document, "data", "node")
            feed = group.get("group_member_feed")
            if str(group.get("id")) == group_id and isinstance(feed, dict):
                yield cursor, feed


class MemberScan:
    def __init__(self, group_id, user_id, on_page=None):
        self.group_id = group_id
        self.user_id = user_id
        self.pages = 0
        self.next_cursor = None
        self.terminal = False
        self.seen_cursors = set()
        self.posts = {}
        self.rejections = Counter()
        self.profile_units = 0
        self.on_page = on_page
        self.problem = None

    def add_page(self, feed):
        info = nested_object(feed, "page_info")
        has_next = info.get("has_next_page")
        end = info.get("end_cursor")
        edges = feed.get("edges")
        if isinstance(edges, list):
            self.record_posts(edges)
        if type(has_next) is not bool or not isinstance(edges, list):
            self.problem = "invalid_page"
            return
        if has_next and (not isinstance(end, str) or not end or end in self.seen_cursors):
            self.problem = "invalid_or_repeated_end_cursor"
            return

        self.pages += 1
        self.terminal = not has_next
        self.next_cursor = end if has_next else None
        if has_next:
            self.seen_cursors.add(end)

    def record_posts(self, edges):
        added = []
        for edge in edges:
            node = nested_object(edge, "node")
            if node.get("__typename") == "GroupsProfileLinkUnit":
                self.profile_units += 1
                continue
            try:
                post, reason = parse_candidate(node, self.group_id, self.user_id, scoped=True)
            except (TypeError, ValueError, OverflowError, RecursionError):
                post, reason = None, "parser_error"
            if post is None:
                self.rejections[reason or "unknown"] += 1
            elif post["post_id"] not in self.posts:
                self.posts[post["post_id"]] = post
                added.append(post)
            elif self.posts[post["post_id"]]["caption"] != post["caption"]:
                self.rejections["conflicting_caption"] += 1
        if self.on_page:
            self.on_page(added)

    def summary(self, reason, waiting=0):
        han = sum(post["contains_han"] for post in self.posts.values())
        if self.problem:
            reason = self.problem
        complete = reason == "terminal_page" and self.terminal and not self.rejections
        if reason == "terminal_page" and self.rejections:
            reason = "terminal_page_with_unresolved_edges"
        hit_scroll_limit = reason == "scroll_limit"
        return {
            "user_link": f"https://www.facebook.com/groups/{self.group_id}/user/{self.user_id}/",
            "status": ("complete" if self.posts else "no_posts") if complete else "incomplete",
            "hit_scroll_limit": hit_scroll_limit,
            "stop_reason": reason,
            "linked_pages": self.pages,
            "unlinked_pages_observed": waiting,
            "posts_observed": len(self.posts),
            "han_posts_observed": han,
            "post_number": han if complete or hit_scroll_limit or self.posts else None,
            "profile_units_skipped": self.profile_units,
            "rejections": dict(self.rejections),
        }


async def scan_member(page, url, max_scrolls, on_page=None):
    group_id, user_id = member_ids(url)
    url = f"https://www.facebook.com/groups/{group_id}/user/{user_id}/"
    scan = MemberScan(group_id, user_id, on_page)
    queue = deque()
    pending = {}
    consumed = set()
    blocked = False
    overflow = False
    read_failed = False

    def observe(response):
        nonlocal blocked, overflow
        address = urlsplit(response.url)
        if (response.request.method != "POST" or address.scheme != "https"
            or address.netloc not in HOSTS or address.path.rstrip("/") != "/api/graphql"):
            return
        if response.status in (401, 403, 429):
            blocked = True
        elif response.status == 200:
            if len(queue) == 128:
                overflow = True
            else:
                queue.append(response)

    def on_member_page():
        try:
            return member_ids(page.url) == (group_id, user_id)
        except ValueError:
            return False

    def save_unlinked():
        for feed in pending.values():
            edges = feed.get("edges")
            if isinstance(edges, list):
                scan.record_posts(edges)

    page.on("response", observe)
    try:
        navigation = await page.goto(url, wait_until="domcontentloaded", timeout=30000)
        if navigation is None or navigation.status != 200 or not on_member_page():
            return scan.summary("navigation_failed")
        scripts = await page.locator('script[type="application/json"]').all_text_contents()
        initial = list(embedded_feeds(scripts, group_id))
        if blocked:
            return scan.summary("http_access_or_rate_limit")
        initial_missing = len(initial) != 1
        if not initial_missing:
            scan.add_page(initial[0])
            consumed.add(None)

        idle_steps = 0
        for step in range(max_scrolls + 1):
            before = scan.pages
            if not scan.terminal and not scan.problem:
                await page.wait_for_timeout(2000)
            if blocked:
                return scan.summary("http_access_or_rate_limit", len(pending))
            if overflow:
                return scan.summary("response_queue_overflow", len(pending))
            if not on_member_page():
                return scan.summary("left_member_page", len(pending))
            if initial_missing and step == 0:
                scripts = await page.locator('script[type="application/json"]').all_text_contents()
                delayed = list(embedded_feeds(scripts, group_id))
                if len(delayed) == 1:
                    scan.add_page(delayed[0])
                    consumed.add(None)
            while queue and not scan.terminal and not scan.problem and not blocked and not overflow:
                response = queue.popleft()
                try:
                    body = await asyncio.wait_for(response.text(), timeout=5)
                    for cursor, feed in response_feeds(body, response.request.post_data, group_id, user_id):
                        if cursor in consumed:
                            continue
                        if cursor in pending and pending[cursor] != feed:
                            scan.problem = "conflicting_pages_for_cursor"
                            break
                        pending[cursor] = feed
                    while scan.next_cursor in pending and not scan.problem and not scan.terminal:
                        cursor = scan.next_cursor
                        consumed.add(cursor)
                        scan.add_page(pending.pop(cursor))
                except (BrowserError, TimeoutError, UnicodeError, RecursionError):
                    read_failed = True
            if blocked:
                return scan.summary("http_access_or_rate_limit", len(pending))
            if overflow:
                return scan.summary("response_queue_overflow", len(pending))
            if initial_missing and not scan.pages and not scan.problem:
                save_unlinked()
                return scan.summary("missing_or_ambiguous_initial_page", len(pending))
            if scan.problem or scan.terminal:
                reason = "response_read_failed" if read_failed else "terminal_page"
                return scan.summary(reason, len(pending))
            idle_steps = 0 if scan.pages > before else idle_steps + 1
            if idle_steps >= 5 and step < max_scrolls:
                save_unlinked()
                return scan.summary("pagination_stalled", len(pending))
            if step < max_scrolls:
                await page.mouse.wheel(0, 1400)
        save_unlinked()
        return scan.summary("scroll_limit", len(pending))
    finally:
        page.remove_listener("response", observe)


async def run(args):
    cookies = load_cookies(args.cookies)
    async with async_playwright() as playwright:
        browser = await playwright.chromium.launch(headless=args.headless)
        try:
            context = await browser.new_context()
            await context.add_cookies(cookies)
            return await scan_member(await context.new_page(), args.member_url, args.max_scrolls)
        finally:
            await browser.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("member_url")
    parser.add_argument("--cookies", type=Path, default=Path("cookies.json"))
    parser.add_argument("--max-scrolls", type=int, choices=range(11), default=3)
    parser.add_argument("--headless", action="store_true")
    args = parser.parse_args()
    try:
        member_ids(args.member_url)
        print(json.dumps(asyncio.run(run(args)), indent=2, sort_keys=True))
    except (OSError, ValueError, BrowserError) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()

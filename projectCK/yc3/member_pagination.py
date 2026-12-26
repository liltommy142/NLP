"""Checkpoint the member pages requested by the normal Facebook UI."""

import asyncio
import json
from collections import deque
from urllib.parse import parse_qs, urlencode, urlsplit

from playwright.async_api import Error as BrowserError

from crawler import nested_object
from graphql_probe import decode_payloads


QUERY = "GroupsCometMembersPageNewMembersSectionRefetchQuery"


class MemberPagination:
    def __init__(self, store, group_id):
        self.store = store
        self.group_id = group_id
        saved = store.member_checkpoint(group_id)
        self.cursor = saved["cursor"] if saved else None
        self.resume_cursor = self.cursor
        self.finished = bool(saved and not saved["has_next"])
        self.rewritten_request = None
        self.pages = 0
        self.responses = deque()
        self.seen_cursors = {self.cursor}

    def request_fields(self, request):
        url = urlsplit(request.url)
        if (request.method != "POST" or url.scheme != "https"
            or url.netloc != "www.facebook.com" or url.path.rstrip("/") != "/api/graphql"):
            return None
        fields = parse_qs(request.post_data or "", keep_blank_values=True)
        if fields.get("fb_api_req_friendly_name") != [QUERY]:
            return None
        try:
            variables = json.loads(fields.get("variables", ["{}"])[0])
        except ValueError:
            return None
        if (
            not isinstance(variables, dict)
            or self.group_id not in {str(value) for value in variables.values()}
            or "cursor" not in variables
        ):
            return None
        return fields, variables

    async def resume(self, route):
        if not self.resume_cursor or self.rewritten_request is not None:
            return False
        request = self.request_fields(route.request)
        if request is None:
            return False
        fields, variables = request
        variables["cursor"] = self.resume_cursor
        fields["variables"] = [json.dumps(variables, separators=(",", ":"))]
        self.rewritten_request = route.request
        await route.continue_(post_data=urlencode(fields, doseq=True))
        return True

    def observe(self, response):
        if response.status != 200:
            return
        request = self.request_fields(response.request)
        if request is not None:
            cursor = self.resume_cursor if response.request == self.rewritten_request else request[1]["cursor"]
            self.responses.append((cursor, response))

    def read_page(self, body):
        payloads, errors = decode_payloads(body)
        if errors:
            return None
        feeds = []
        for payload in payloads:
            for document in payload if isinstance(payload, list) else [payload]:
                group = nested_object(document, "data", "node")
                feed = group.get("new_members")
                if str(group.get("id")) == self.group_id and isinstance(feed, dict):
                    feeds.append(feed)
        if len(feeds) != 1:
            return None
        feed = feeds[0]
        page_info = nested_object(feed, "page_info")
        edges = feed.get("edges")
        end = page_info.get("end_cursor")
        has_next = page_info.get("has_next_page")
        if type(has_next) is not bool or not isinstance(edges, list):
            return None
        members = []
        for edge in edges:
            node = nested_object(edge, "node")
            user_id = node.get("id")
            if (node.get("__typename") != "User" or not isinstance(user_id, str)
                or not user_id.isascii() or not user_id.isdigit() or user_id.startswith("0")):
                return None
            members.append({
                "user_id": user_id,
                "user_link": f"https://www.facebook.com/groups/{self.group_id}/user/{user_id}/",
            })
        return members, end, has_next

    async def save_received(self):
        added = 0
        while self.responses and not self.finished:
            incoming, response = self.responses.popleft()
            if (incoming is not None and not isinstance(incoming, str)) or (
                (self.pages or self.resume_cursor) and incoming != self.cursor
            ):
                continue
            try:
                body = await asyncio.wait_for(response.text(), 4)
            except (BrowserError, TimeoutError):
                continue
            page = self.read_page(body)
            if page is None:
                continue
            members, end, has_next = page
            if has_next and (not isinstance(end, str) or not end or end == incoming or end in self.seen_cursors):
                continue
            added += self.store.add_users(members, checkpoint=(self.group_id, end if has_next else None, has_next))
            self.cursor = end if has_next else None
            self.seen_cursors.add(self.cursor)
            self.pages += 1
            self.finished = not has_next
        return added

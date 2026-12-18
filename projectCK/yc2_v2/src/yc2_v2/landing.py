"""Read complete stories from a group landing page without inferring pagination."""
from __future__ import annotations

import json
from collections.abc import Iterable, Iterator
from html.parser import HTMLParser

from .models import ParsedPage, Post
from .parser import nested_object, parse_candidate
from .policy import RateLimited, is_rate_payload


_WRAPPERS = ("require", "__bbox", "result", "payload", "response", "preload")
_EDGE_TYPES = (None, "GroupFeedEdge", "GroupFeedUnitsEdge")


class _HTMLScripts(HTMLParser):
    """Collect JSON only, including scripts removed by the frontend during startup."""

    def __init__(self):
        super().__init__()
        self.scripts: list[str] = []
        self.in_json = False

    def handle_starttag(self, tag, attrs):
        if tag == "script":
            self.in_json = (dict(attrs).get("type") or "").lower() == "application/json"

    def handle_data(self, data):
        if self.in_json:
            self.scripts.append(data)

    def handle_endtag(self, tag):
        if tag == "script":
            self.in_json = False


def document_scripts(html: str) -> list[str]:
    reader = _HTMLScripts()
    reader.feed(html)
    reader.close()
    return reader.scripts


def _roots(document: object) -> Iterator[dict]:
    """Follow Relay wrappers only, stopping at each GraphQL data boundary."""
    pending = [(document, True)]
    while pending:
        value, usable = pending.pop()
        if isinstance(value, list):
            pending.extend((item, usable) for item in reversed(value))
        elif isinstance(value, dict):
            root = nested_object(value.get("data", value))
            if is_rate_payload(value) or (root is not value and is_rate_payload(root)):
                raise RateLimited("Facebook rate limit 1675004")
            # Keep inspecting wrappers for limits even inside a failed preload.
            usable = usable and not value.get("errors") and value.get("path", []) == []
            pending.extend((value[key], usable) for key in _WRAPPERS if key in value)
            if usable and not root.get("errors") and root.get("path", []) == []:
                yield root


def _posts(root: dict, group_id: str) -> Iterator[Post]:
    if root.get("__typename") not in (None, "Group", "Query"):
        return
    for parent in (nested_object(root, "node"), nested_object(root, "group"), root):
        if parent.get("__typename") not in (None, "Group"):
            continue
        scoped = parent.get("id") is not None
        if scoped and str(parent["id"]) != group_id:
            continue
        edges = nested_object(parent, "group_feed").get("edges")
        if not isinstance(edges, list):
            continue
        for edge in edges:
            if not isinstance(edge, dict) or edge.get("__typename") not in _EDGE_TYPES:
                continue
            node = nested_object(edge, "node")
            if node:
                # Without a parent ID the story must independently prove its group.
                post, _ = parse_candidate(node, group_id, scoped=scoped)
                if post:
                    yield post


def parse_landing(scripts: Iterable[str], group_id: str) -> ParsedPage:
    """Collect qualifying posts only. Partial preloads never establish rejections or a cursor."""
    posts: dict[str, Post | None] = {}
    for script in scripts:
        try:
            document = json.loads(script)
            candidates = [post for root in _roots(document) for post in _posts(root, group_id)]
        except (ValueError, RecursionError):
            continue
        for post in candidates:
            previous = posts.setdefault(post.post_id, post)
            if previous and previous.as_dict() != post.as_dict():
                # Conflicting metadata makes this ID inconclusive for the entire page.
                posts[post.post_id] = None
    return ParsedPage(tuple(post for post in posts.values() if post), (), None, False, True)

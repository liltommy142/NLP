from __future__ import annotations

import base64
import binascii
import re
from datetime import datetime, timedelta, timezone
from typing import Any, Iterable
from urllib.parse import urlsplit

from .models import ParsedPage, Post, Rejection
from .rules import should_skip_caption

POST_TIMEZONE = timezone(timedelta(hours=7))
FACEBOOK_HOSTS = {"facebook.com", "www.facebook.com", "m.facebook.com", "mbasic.facebook.com"}


def nested_object(node: Any, *keys: str) -> dict[str, Any]:
    for key in keys:
        if not isinstance(node, dict):
            return {}
        node = node.get(key)
    return node if isinstance(node, dict) else {}


def group_post_url_parts(url: object) -> tuple[str, str] | None:
    if not isinstance(url, str):
        return None
    try:
        parts = urlsplit(url)
    except ValueError:
        return None
    if parts.scheme != "https" or parts.netloc.lower() not in FACEBOOK_HOSTS:
        return None
    match = re.fullmatch(r"/groups/([0-9]+)/(?:posts|permalink)/([0-9]+)/?", parts.path)
    return match.groups() if match else None


def facebook_post_id(value: object) -> str | None:
    if type(value) is int and value > 0:
        return str(value)
    if not isinstance(value, str):
        return None
    if re.fullmatch(r"[0-9]+", value):
        return value
    try:
        decoded = base64.b64decode(value + "=" * (-len(value) % 4), validate=True).decode("ascii")
    except (binascii.Error, UnicodeError, ValueError):
        return None
    match = re.fullmatch(r"(?:Post:|S:[^:]+:VK:)([0-9]+)", decoded)
    return match.group(1) if match else None


def post_date(value: object) -> str | None:
    try:
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            timestamp = value / 1000 if value >= 100_000_000_000 else value
            published = datetime.fromtimestamp(timestamp, POST_TIMEZONE)
        elif isinstance(value, str) and value.isascii() and value.isdecimal():
            return post_date(int(value))
        elif isinstance(value, str) and value:
            published = datetime.fromisoformat(value)
            if published.tzinfo is not None:
                published = published.astimezone(POST_TIMEZONE)
        else:
            return None
        return published.strftime("%Y/%m/%d")
    except (OverflowError, OSError, ValueError):
        return None


def extract_metadata(node: dict[str, Any]) -> tuple[str | None, str | None]:
    story = nested_object(node, "comet_sections", "content", "story")
    context = nested_object(node, "comet_sections", "context_layout", "story")
    header = nested_object(context, "comet_sections")
    sources = [node, story, context, nested_object(header, "actor_photo", "story"),
               nested_object(header, "title", "story")]
    metadata = header.get("metadata")
    if isinstance(metadata, list):
        sources.extend(nested_object(item, "story") for item in metadata)
    author = date = None
    for source in sources:
        if author is None:
            actors = source.get("actors")
            name = nested_object(actors[0]).get("name") if isinstance(actors, list) and actors else None
            if not isinstance(name, str) or not name.strip():
                name = nested_object(source, "author").get("name")
            if isinstance(name, str) and name.strip():
                author = name.strip()
        if date is None:
            date = post_date(source.get("creation_time")) or post_date(source.get("publish_time"))
        if author and date:
            break
    return author, date


def canonical_post_id(node: dict[str, Any], group_id: str, *, scoped: bool) -> str | None:
    story = nested_object(node, "comet_sections", "content", "story")
    ids = {pid for pid in (facebook_post_id(node.get("id")), facebook_post_id(node.get("post_id")),
                           facebook_post_id(story.get("id")), facebook_post_id(story.get("post_id"))) if pid}
    groups: set[str] = set()
    for source in (node, story):
        for field in ("permalink_url", "url", "wwwURL"):
            parts = group_post_url_parts(source.get(field))
            if parts:
                groups.add(parts[0])
                ids.add(parts[1])
        if source.get("group_id") is not None:
            groups.add(str(source["group_id"]))
        for field in ("group", "owning_group", "target", "to"):
            target = nested_object(source, field)
            if target.get("id") and (field in ("group", "owning_group") or target.get("__typename") == "Group"):
                groups.add(str(target["id"]))
    if len(ids) != 1 or (groups and groups != {group_id}):
        return None
    return next(iter(ids)) if groups or scoped else None


def _image_urls(story: dict[str, Any]) -> tuple[str, ...]:
    found: set[str] = set()

    def walk(value: Any) -> None:
        if isinstance(value, list):
            for item in value:
                walk(item)
            return
        if not isinstance(value, dict):
            return
        kind = value.get("__typename")
        target_kind = nested_object(value, "target").get("__typename")
        if kind in {"Video", "Reel", "Story", "User", "Page", "Comment", "Link", "ExternalUrl"}:
            return
        if target_kind in {"Video", "Reel", "Story", "ExternalUrl", "Link"}:
            return
        if value.get("is_video") or value.get("playable_url"):
            return
        uri = value.get("uri")
        if isinstance(uri, str):
            try:
                url = urlsplit(uri)
                host = (url.hostname or "").lower()
                lower = uri.lower()
                width = float(value.get("width", 0))
                if (url.scheme == "https" and host.endswith((".fbcdn.net", ".facebook.com"))
                        and ("scontent" in host or "fbcdn" in host)
                        and any(ext in lower for ext in (".jpg", ".jpeg", ".png")) and width > 400):
                    found.add(uri)
            except (TypeError, ValueError, OverflowError):
                pass
        for key in ("styles", "attachment", "media", "all_subattachments", "subattachments",
                    "nodes", "edges", "node", "image", "large_image", "photo_image", "viewer_image"):
            walk(value.get(key))
        if target_kind == "Photo":
            walk(value.get("target"))

    walk(story.get("attachments"))
    return tuple(sorted(found))


def parse_candidate(node: dict[str, Any], group_id: str, *, scoped: bool) -> tuple[Post | None, Rejection | None]:
    pid = canonical_post_id(node, group_id, scoped=scoped)
    if not pid:
        return None, Rejection(None, "identity")
    story = nested_object(node, "comet_sections", "content", "story") or node
    message = nested_object(story, "message").get("text")
    caption = message if isinstance(message, str) else ""
    reason = should_skip_caption(caption)
    if reason:
        return None, Rejection(pid, reason)
    if not _image_urls(story):
        return None, Rejection(pid, "no_large_photo")
    author, date = extract_metadata(node)
    if not author:
        return None, Rejection(pid, "missing_author")
    if not date:
        return None, Rejection(pid, "missing_date")
    return Post(pid, f"https://www.facebook.com/groups/{group_id}/posts/{pid}/", caption, date, author), None


def feed_nodes(value: Any) -> Iterable[dict[str, Any]]:
    if isinstance(value, list):
        for item in value:
            yield from feed_nodes(item)
    elif isinstance(value, dict):
        node = value.get("node")
        if isinstance(node, dict) and "comet_sections" in node and node.get("id"):
            yield node
            return
        for key in ("data", "node", "group", "group_feed", "feed", "edges", "items", "incremental"):
            if key in value:
                yield from feed_nodes(value[key])


def feed_page_info(payload: dict[str, Any]) -> dict[str, Any]:
    paths = (
        (),
        ("data",),
        ("data", "node", "group_feed"),
        ("data", "group", "group_feed"),
        ("data", "group_feed"),
        ("data", "feed"),
    )

    for path in paths:
        info = nested_object(payload, *path, "page_info")
        if info:
            return info

    fragment_path = payload.get("path")
    data = payload.get("data")

    if isinstance(fragment_path, list) and isinstance(data, dict):
        allowed = (
            ["node", "group_feed"],
            ["group", "group_feed"],
            ["group_feed"],
            ["feed"],
        )

        for path in allowed:
            if fragment_path == path:
                info = data.get("page_info")
                if isinstance(info, dict):
                    return info

            if fragment_path == path + ["page_info"]:
                return data

    return {}



def parse_feed_payloads(payloads: Iterable[dict[str, Any]], group_id: str, *, scoped: bool) -> ParsedPage:
    posts: dict[str, Post] = {}
    rejections: list[Rejection] = []
    infos: list[dict[str, Any]] = []
    damaged = False
    page_scoped = scoped
    for payload in payloads:
        if not isinstance(payload, dict) or payload.get("errors"):
            damaged = True
            continue
        parent = nested_object(payload, "data", "node")
        source = str(parent.get("id")) if "group_feed" in parent and parent.get("id") else ""
        if source:
            page_scoped = True
            if source != group_id:
                damaged = True
                continue
        info = feed_page_info(payload)
        if info:
            infos.append(info)
        for node in feed_nodes(payload):
            post, rejection = parse_candidate(node, group_id, scoped=page_scoped)
            if post:
                posts[post.post_id] = post
            elif rejection:
                rejections.append(rejection)
    if not infos or any(info != infos[0] for info in infos[1:]):
        damaged = True
    info = infos[0] if infos else {}
    has_next = info.get("has_next_page")
    cursor = info.get("end_cursor")
    valid_boundary = page_scoped and (has_next is False or (has_next is True and isinstance(cursor, str) and cursor))
    complete = bool(not damaged and valid_boundary)
    if not complete:
        print("[PARSER DEBUG]", {
            "infos_count": len(infos),
            "infos_consistent": bool(infos) and all(
                x == infos[0] for x in infos
            ),
            "damaged": damaged,
            "page_scoped": page_scoped,
            "has_next_page": has_next,
            "cursor_exists": bool(cursor),
            "cursor_type": type(cursor).__name__,
            "valid_boundary": bool(valid_boundary),
        })
    return ParsedPage(tuple(posts.values()), tuple(rejections),
                      "" if complete and has_next is False else cursor if complete else None,
                      bool(complete and has_next is False), complete)

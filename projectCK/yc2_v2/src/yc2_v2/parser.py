from __future__ import annotations

import base64
import binascii
import re
from collections import deque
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


def _photo_size(image: dict[str, Any]) -> tuple[int, str] | None:
    uri = image.get("uri")
    if not isinstance(uri, str):
        return None
    try:
        url = urlsplit(uri)
        host = url.hostname or ""
        width = float(image.get("width", 0))
    except (TypeError, ValueError, OverflowError):
        return None
    if url.scheme != "https" or url.username is not None:
        return None
    facebook_cdn = host.endswith(".facebook.com") and host.startswith(("scontent.", "scontent-", "fbcdn.", "fbcdn-"))
    if not (host.endswith(".fbcdn.net") or facebook_cdn):
        return None
    extension = url.path.rpartition(".")[2].lower()
    if extension not in ("jpg", "jpeg", "png") or not width.is_integer() or not 400 < width < 2**63:
        return None
    return int(width), extension


def _photo_evidence(story: dict[str, Any]) -> tuple[int, str] | None:
    """Keep dimensions and format for one qualifying photo, never its signed URL."""
    excluded = ("Video", "Reel", "Story", "User", "Page", "Comment", "Link", "ExternalUrl", "Profile")

    def walk(value: Any, *, photo: bool = False) -> Iterable[tuple[int, str]]:
        if isinstance(value, list):
            for item in value:
                yield from walk(item, photo=photo)
            return
        if not isinstance(value, dict):
            return
        media = nested_object(value, "media")
        target = nested_object(value, "target")
        # Video previews and profile pictures can be siblings of media or target.
        for source in (value, media, target):
            if source.get("__typename") in excluded or source.get("is_video") or source.get("playable_url"):
                return
        photo = photo or any(source.get("__typename") == "Photo" for source in (value, media, target))
        if photo and (evidence := _photo_size(value)):
            yield evidence
        if media:
            # Some feeds omit __typename on the attachment's own media.
            yield from walk(media, photo=media.get("__typename") in (None, "Photo"))
        if target.get("__typename") == "Photo":
            yield from walk(target)
        for key in ("image", "large_image", "photo_image", "viewer_image"):
            if key in value and (photo or key == "photo_image"):
                yield from walk(value[key], photo=True)
        for key in ("styles", "attachment", "all_subattachments", "subattachments", "nodes", "edges", "node"):
            if key in value:
                yield from walk(value[key])

    return max(walk(story.get("attachments")), default=None)


def parse_candidate(node: dict[str, Any], group_id: str, *, scoped: bool) -> tuple[Post | None, Rejection | None]:
    if node.get("__typename") not in (None, "Story", "Post", "GroupPost"):
        return None, Rejection(None, "identity")
    pid = canonical_post_id(node, group_id, scoped=scoped)
    if not pid:
        return None, Rejection(None, "identity")
    story = nested_object(node, "comet_sections", "content", "story") or node
    message = nested_object(story, "message").get("text")
    caption = message if isinstance(message, str) else ""
    reason = should_skip_caption(caption)
    if reason:
        return None, Rejection(pid, reason)
    photo = _photo_evidence(story)
    if not photo:
        return None, Rejection(pid, "no_large_photo")
    author, date = extract_metadata(node)
    if not author:
        return None, Rejection(pid, "missing_author")
    if not date:
        return None, Rejection(pid, "missing_date")
    return Post(pid, f"https://www.facebook.com/groups/{group_id}/posts/{pid}/", caption, date, author,
                photo_width=photo[0], photo_format=photo[1]), None


FEED_PATHS = (("node", "group_feed"), ("group", "group_feed"), ("group_feed",), ("feed",))


def _feed_connections(fragment: dict[str, Any]) -> Iterable[tuple[tuple[str, ...] | None, Any]]:
    """Normalize only the feed itself and its direct edges, never nested connections."""
    path = fragment.get("path", [])
    data = fragment.get("data", fragment if not path else None)
    if path in ([], ["node"], ["group"]):
        root = data if not path else {path[0]: data}
        for connection in FEED_PATHS:
            parent = nested_object(root, *connection[:-1])
            if connection[-1] in parent:
                yield connection, parent[connection[-1]]
        # A request-scoped connection can also be returned without a wrapper.
        if isinstance(root, dict) and ("edges" in root or "items" in root):
            yield (), root
        elif isinstance(root, dict) and "page_info" in root and root.keys() <= {
            "page_info", "extensions", "hasNext", "path", "incremental", "label", "errors", "completed",
        }:
            # A standalone page_info must be paired with exactly one feed below.
            yield None, root
        return

    if not isinstance(path, list):
        return
    for connection in FEED_PATHS:
        if tuple(path[:len(connection)]) != connection:
            continue
        suffix = path[len(connection):]
        if not suffix:
            yield connection, data
        elif suffix == ["page_info"]:
            yield connection, {"page_info": data}
        elif suffix == ["edges"]:
            yield connection, {"edges": fragment.get("items", data)}
        elif (len(suffix) in (2, 3) and suffix[0] == "edges" and type(suffix[1]) is int
              and suffix[1] >= 0 and suffix[2:] in ([], ["node"])):
            # @stream returns items, while a deferred edge or node returns data.
            edges = fragment.get("items", data if isinstance(data, list) else [data])
            yield connection, {"edges": edges}
        return


def parse_feed_payloads(payloads: Iterable[dict[str, Any]], group_id: str, *, scoped: bool) -> ParsedPage:
    incomplete = ParsedPage((), (), None, False, False)
    fragments = deque(payloads)
    pending = False
    sources: dict[str, set[str]] = {"node": set(), "group": set()}
    path: tuple[str, ...] | None = None
    info: dict[str, Any] | None = None
    saw_edges = False
    nodes: list[dict[str, Any]] = []

    while fragments:
        fragment = fragments.popleft()
        if not isinstance(fragment, dict) or fragment.get("errors"):
            return incomplete
        if "hasNext" in fragment:
            # This is the transport flag, independent of page_info.has_next_page.
            pending = fragment["hasNext"]
            if not isinstance(pending, bool):
                return incomplete
        # A deferred operation may also report an error when it completes.
        for field in ("incremental", "completed"):
            if field not in fragment:
                continue
            parts = fragment[field]
            if not isinstance(parts, list):
                return incomplete
            fragments.extendleft(reversed(parts))

        # Resolve the parent across all fragments, even if its ID arrives last.
        fragment_path = fragment.get("path", [])
        for key in sources:
            if fragment_path == []:
                parent = nested_object(fragment.get("data", fragment), key)
            elif fragment_path == [key]:
                parent = nested_object(fragment, "data")
            else:
                continue
            if parent.get("id") is not None:
                sources[key].add(str(parent["id"]))

        for connection, chunk in _feed_connections(fragment):
            if not isinstance(chunk, dict):
                return incomplete
            if connection is None:
                if not scoped:
                    return incomplete
            elif path is not None and path != connection:
                return incomplete
            else:
                path = connection
            if "page_info" in chunk:
                value = chunk["page_info"]
                if not isinstance(value, dict) or (info is not None and info != value):
                    return incomplete
                info = value
            if "edges" not in chunk and "items" not in chunk:
                continue
            edges = chunk.get("edges", chunk.get("items"))
            if not isinstance(edges, list):
                return incomplete
            saw_edges = True
            for edge in edges:
                if not isinstance(edge, dict):
                    return incomplete
                node = edge.get("node", edge)
                if not isinstance(node, dict) or not node:
                    return incomplete
                nodes.append(node)

    if pending or not saw_edges or not info:
        return incomplete
    groups = sources[path[0]] if path and path[0] in sources else set()
    if (groups and groups != {group_id}) or not (groups or scoped):
        return incomplete
    has_next = info.get("has_next_page")
    cursor = info.get("end_cursor")
    if has_next is False:
        cursor = ""
    elif has_next is not True or not isinstance(cursor, str) or not cursor.strip():
        return incomplete

    posts: dict[str, Post] = {}
    rejections: list[Rejection] = []
    for node in nodes:
        post, rejection = parse_candidate(node, group_id, scoped=True)
        if post:
            posts[post.post_id] = post
        elif rejection:
            rejections.append(rejection)
    return ParsedPage(tuple(posts.values()), tuple(rejections), cursor, has_next is False, True)

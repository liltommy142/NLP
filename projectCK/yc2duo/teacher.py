"""YC2 Duo. Adapted from projectCK/reference/code.zip, code/crawler.py.

The original caption rules and pagination helpers are kept verbatim.
Only the post's own photo attachments may supply a large image.
"""
import base64
import re
from datetime import datetime, timedelta, timezone
from math import isfinite
from urllib.parse import urlsplit

MIN_CHINESE_CHARS = 4

SKIP_PATTERNS = [
    r"週[一二三四五六日末].{0,6}[課練]",
    r"毎日一字",
    r"每日一字",
    r"老師.*作品|國畫.*詩意|買鴻鈞",
    r"讀字時光",
]

def filter_chinese(text):
    return "".join(re.findall(r"[一-鿿㐀-䶿]+", text or ""))

def should_skip_caption(caption):
    """Tra ve ly do bo qua, hoac None neu caption dat (giong he thong chinh)."""
    if len(filter_chinese(caption)) < MIN_CHINESE_CHARS:
        return "thieu chu Han"
    for pat in SKIP_PATTERNS:
        if re.search(pat, caption):
            return "blacklist"
    return None


def find_has_next(obj):
    """Tra ve gia tri page_info.has_next_page dau tien tim thay (True/False) hoac None."""
    if isinstance(obj, dict):
        pi = obj.get("page_info")
        if isinstance(pi, dict) and "has_next_page" in pi:
            return pi["has_next_page"]
        for v in obj.values():
            r = find_has_next(v)
            if r is not None: return r
    elif isinstance(obj, list):
        for it in obj:
            r = find_has_next(it)
            if r is not None: return r
    return None

def extract_cursor(obj):
    if isinstance(obj, dict):
        pi = obj.get("page_info")
        if isinstance(pi, dict) and pi.get("end_cursor"):
            return pi["end_cursor"]
        for v in obj.values():
            r = extract_cursor(v)
            if r: return r
    elif isinstance(obj, list):
        for it in obj:
            r = extract_cursor(it)
            if r: return r
    return None



def extract_post_info(node, *, photo_evidence=None):
    story = nested_object(node, "comet_sections", "content", "story")
    caption = nested_object(story, "message").get("text") or nested_object(node, "message").get("text")
    images = set()

    def find_images(obj):
        if isinstance(obj, list):
            for child in obj:
                find_images(child)
        elif isinstance(obj, dict):
            kind = obj.get("__typename")
            if kind in ("Video", "Reel", "Story", "User", "Page", "Comment", "Link", "ExternalUrl"):
                return
            if obj.get("is_video") or obj.get("playable_url"):
                return
            if nested_object(obj, "target").get("__typename") in ("Video", "Reel", "Story", "ExternalUrl", "Link"):
                return
            uri = obj.get("uri")
            if isinstance(uri, str):
                try:
                    url = urlsplit(uri)
                    host = url.hostname or ""
                    width = float(obj.get("width", 0))
                    if (url.scheme == "https" and host.endswith((".fbcdn.net", ".facebook.com"))
                            and ("scontent" in host or "fbcdn" in host)
                            and url.path.lower().endswith((".jpg", ".jpeg", ".png"))
                            and isfinite(width) and width > 400):
                        images.add(uri)
                        if photo_evidence is not None and width > photo_evidence.get("width", 0):
                            photo_evidence.update(host=host, width=width)
                except (TypeError, ValueError, OverflowError):
                    pass
            for key in ("styles", "attachment", "media", "all_subattachments", "subattachments",
                        "nodes", "edges", "node", "image", "large_image", "photo_image", "viewer_image"):
                find_images(obj.get(key))
            if nested_object(obj, "target").get("__typename") == "Photo":
                find_images(obj["target"])

    find_images(story.get("attachments") or node.get("attachments"))
    return caption if isinstance(caption, str) else "", sorted(images)


# Metadata and canonical Facebook IDs adapted from the YC2 V1 helpers.
POST_DATE_TIMEZONE = timezone(timedelta(hours=7))

def group_post_url_parts(url):
    if not isinstance(url, str):
        return None
    try:
        parts = urlsplit(url)
    except ValueError:
        return None
    if parts.scheme != "https" or parts.netloc.lower() not in {
        "www.facebook.com", "facebook.com", "m.facebook.com", "mbasic.facebook.com",
    }:
        return None
    match = re.fullmatch(r"/groups/([0-9]+)/(?:posts|permalink)/([0-9]+)/?", parts.path)
    return match.groups() if match else None


def facebook_post_id(value):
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
    return match[1] if match else None


def is_rate_error(payload):
    return isinstance(payload, dict) and any(
        isinstance(error, dict) and str(error.get("code")) == "1675004"
        for error in (payload.get("errors") or [])
    )


def nested_object(node, *keys):
    for key in keys:
        if not isinstance(node, dict):
            return {}
        node = node.get(key)
    return node if isinstance(node, dict) else {}


def post_date(value):
    try:
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            timestamp = value / 1000 if value >= 100_000_000_000 else value
            published = datetime.fromtimestamp(timestamp, POST_DATE_TIMEZONE)
        elif isinstance(value, str) and value.isascii() and value.isdecimal():
            return post_date(int(value))
        elif isinstance(value, str) and value:
            published = datetime.fromisoformat(value)
            if published.tzinfo is not None:
                published = published.astimezone(POST_DATE_TIMEZONE)
        else:
            return None
        return published.strftime("%Y/%m/%d")
    except (OverflowError, OSError, ValueError):
        return None


def extract_yc2_metadata(node):
    """Read the post's own actor and time, excluding attachments and comments."""
    content = nested_object(node, "comet_sections", "content", "story")
    context = nested_object(node, "comet_sections", "context_layout", "story")
    header = nested_object(context, "comet_sections")
    sources = [node, content, context, nested_object(header, "actor_photo", "story"),
               nested_object(header, "title", "story")]
    metadata = header.get("metadata")
    if isinstance(metadata, list):
        sources.extend(nested_object(entry, "story") for entry in metadata)

    author, date = None, None
    for source in sources:
        if author is None:
            actors = source.get("actors")
            if isinstance(actors, list) and actors:
                name = nested_object(actors[0]).get("name")
            else:
                name = None
            if not isinstance(name, str) or not name.strip():
                name = nested_object(source, "author").get("name")
            if isinstance(name, str) and name.strip():
                author = name.strip()
        if date is None:
            date = post_date(source.get("creation_time")) or post_date(source.get("publish_time"))
        if author and date:
            break
    return author, date


def yc2_post_id(node, raw_id, group_id, *, scoped_feed=False):
    """Require consistent post and group evidence before constructing a URL."""
    ids = {pid for pid in (facebook_post_id(raw_id), facebook_post_id(node.get("post_id"))) if pid}
    groups = set()
    for source in (node, nested_object(node, "comet_sections", "content", "story")):
        for field in ("permalink_url", "url", "wwwURL"):
            parts = group_post_url_parts(source.get(field))
            if parts is not None:
                groups.add(parts[0])
                ids.add(parts[1])
        if source.get("group_id") is not None:
            groups.add(str(source["group_id"]))
        for field in ("to", "group", "target", "owning_group"):
            target = nested_object(source, field)
            if target.get("id") and (field in ("group", "owning_group") or target.get("__typename") == "Group"):
                groups.add(str(target["id"]))
    if not group_id or len(ids) != 1 or (groups and groups != {group_id}):
        return None
    return next(iter(ids)) if groups or scoped_feed else None


def feed_nodes(obj):
    """Do not descend into attachments, recommendations or nested shared stories."""
    if isinstance(obj, list):
        for value in obj:
            yield from feed_nodes(value)
    elif isinstance(obj, dict):
        if "comet_sections" in obj and obj.get("id"):
            yield obj
            return
        node = obj.get("node")
        if isinstance(node, dict) and "comet_sections" in node and node.get("id"):
            yield node
            return
        for field in ("data", "node", "group", "group_feed", "feed", "edges", "items"):
            if field in obj:
                yield from feed_nodes(obj[field])


FEED_PATHS = (("node", "group_feed"), ("group", "group_feed"), ("group_feed",), ("feed",))


def feed_fragments(payload):
    """Yield envelopes and feed-only incremental fragments, as in YC2 V2 work."""
    path = payload.get("path")
    if path is None:
        yield payload
    elif isinstance(path, list):
        for connection in FEED_PATHS:
            if tuple(path[:len(connection)]) != connection:
                continue
            suffix = path[len(connection):]
            if not suffix:
                yield {"data": payload.get("data")}
            elif suffix == ["page_info"]:
                yield {"page_info": payload.get("data")}
            elif (suffix[:1] == ["edges"] and len(suffix) in (2, 3) and type(suffix[1]) is int
                  and suffix[2:] in ([], ["node"])):
                yield {"data": payload.get("items", payload.get("data"))}
            break
    incremental = payload.get("incremental")
    if isinstance(incremental, list):
        for fragment in incremental:
            if isinstance(fragment, dict):
                yield from feed_fragments(fragment)


def feed_page_info(payload, *, scoped):
    # Allow bare page_info only for a verified group feed response.
    paths = [("data", *connection) for connection in FEED_PATHS]
    if scoped:
        paths.extend(((), ("data",)))
    for path in paths:
        info = nested_object(payload, *path, "page_info")
        if info:
            yield info


def stories(value):
    if isinstance(value, dict):
        if value.get("__typename") == "Story" and ("comet_sections" in value or value.get("post_id")):
            yield value
            return
        for child in value.values():
            yield from stories(child)
    elif isinstance(value, list):
        for child in value:
            yield from stories(child)


def search_connections(payload):
    """Only known search-result connections may confirm the end of a year."""
    data = nested_object(payload, "data")
    for path in (("results",), ("search_results",), ("search_serp", "see_more_query"),
                 ("search_serp", "results"), ("serpResponse", "results"),
                 ("serpResponse", "see_more_query"), ("search", "results")):
        connection = nested_object(data, *path)
        if connection:
            yield connection
    # Deferred GraphQL fragments can carry their connection path separately.
    path = payload.get("path") if isinstance(payload, dict) else None
    if isinstance(path, list) and path and path[-1] in ("results", "see_more_query") and (
        len(path) == 1 or path[:-1] in (["search_serp"], ["serpResponse"], ["search"])
    ):
        yield data


def verified_search_end(pages):
    if not pages or pages[0][0]:
        return False
    cursors = set()
    for (cursor, info), (following, _) in zip(pages, pages[1:]):
        if info.get("has_next_page") is not True or not following or following in cursors:
            return False
        if info.get("end_cursor") != following:
            return False
        cursors.add(following)
    return pages[-1][1].get("has_next_page") is False


def candidate(node, gid, *, scoped=False, year=None, expected=None, photo_evidence=None):
    """A matching URL alone never proves that the referenced post has a photo."""
    pid = yc2_post_id(node, node.get("id"), gid, scoped_feed=scoped)
    if not pid or (expected and pid != expected[0]):
        return None, "identity"
    caption, images = extract_post_info(node, photo_evidence=photo_evidence)
    reason = should_skip_caption(caption)
    if reason or not images:
        return None, reason or "no_large_photo"
    if expected and caption.split() != expected[1].split():
        return None, "caption_changed"
    author, date = extract_yc2_metadata(node)
    if not author or not date or (year and date[:4] != str(year)):
        return None, "metadata"
    return dict(post_id=pid, url=f"https://www.facebook.com/groups/{gid}/posts/{pid}/",
                caption=caption, date=date, author=author), None

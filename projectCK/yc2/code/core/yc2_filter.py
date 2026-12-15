"""YC2 admission rules. Only inspect the post's own attachments, never the entire GraphQL tree."""

import re
from urllib.parse import urlsplit


MIN_CHINESE_CHARS = 4
# Same exclusions as reference/code.zip, plus supplementary Han used by chữ Nôm.
HAN = re.compile(r"[㐀-䶿一-鿿\U00020000-\U0002A6DF\U0002A700-\U0002EE5F\U00030000-\U000323AF]")
SKIP_PATTERNS = (
    r"週[一二三四五六日末].{0,6}[課練]",
    r"毎日一字",
    r"每日一字",
    r"老師.*作品|國畫.*詩意|買鴻鈞",
    r"讀字時光",
)


def caption_issue(caption):
    if not isinstance(caption, str) or not caption.strip():
        return "empty_caption"
    if len(HAN.findall(caption)) < MIN_CHINESE_CHARS:
        return "too_few_han"
    if any(re.search(pattern, caption) for pattern in SKIP_PATTERNS):
        return "blacklist"
    return None


def _cdn_image(image):
    """Fallback for media without a Photo ID. Ignore small icons and external URLs."""
    if not isinstance(image, dict) or not isinstance(image.get("uri"), str):
        return False
    try:
        url = urlsplit(image["uri"])
        return (url.scheme == "https" and (url.hostname or "").endswith((".fbcdn.net", ".facebook.com"))
                and url.path.lower().endswith((".jpg", ".jpeg", ".png", ".webp"))
                and int(image.get("width", 0)) > 400)
    except (ValueError, TypeError, OverflowError):
        return False


def _photo_media(media, *, allow_untyped=False):
    if not isinstance(media, dict):
        return False
    kind = media.get("__typename")
    if media.get("is_video") or media.get("playable_url"):
        return False
    if kind == "Photo":
        pid = media.get("id")
        if isinstance(pid, (str, int)) and not isinstance(pid, bool) and str(pid).strip():
            return True
    elif kind or not allow_untyped:
        return False
    return any(_cdn_image(media.get(key)) for key in ("image", "photo_image", "large_image", "viewer_image"))


def _has_photo(item):
    if isinstance(item, list):
        return any(_has_photo(child) for child in item)
    if not isinstance(item, dict):
        return False
    kind = item.get("__typename")
    if kind in ("Video", "Reel", "Link", "ExternalUrl", "Story", "User", "Page", "Comment"):
        return False
    target = item.get("target")
    if isinstance(target, dict) and target.get("__typename") in ("Link", "ExternalUrl", "Video", "Reel"):
        return False
    if _photo_media(item) or _photo_media(target) or _photo_media(item.get("media"), allow_untyped=True):
        return True
    # Restrict recursion to attachment and album wrappers. Never follow actors,
    # shared stories, comments, link previews, or video thumbnails.
    return any(_has_photo(item[key]) for key in (
        "styles", "attachment", "all_subattachments", "subattachments", "nodes", "edges", "node"
    ) if key in item)


def post_issue(node, caption):
    reason = caption_issue(caption)
    if reason:
        return reason
    story = node
    for key in ("comet_sections", "content", "story"):
        story = story.get(key) if isinstance(story, dict) else None
    for source in (story, node):
        if isinstance(source, dict) and _has_photo(source.get("attachments")):
            return None
    return "no_photo_evidence"

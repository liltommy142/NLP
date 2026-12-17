"""Normalize a decoded YC2 archive row without trusting its photo metadata."""

from __future__ import annotations

import re
from datetime import date

from .models import Post
from .parser import facebook_post_id, group_post_url_parts
from .rules import should_skip_caption


def _id_text(value: object, error: str) -> str:
    if isinstance(value, str):
        return value.strip()
    if type(value) is int:
        try:
            return str(value)
        except ValueError:
            raise ValueError(error) from None
    raise ValueError(error)


def _identity(row: dict) -> tuple[str, str]:
    """Require one consistent group and post across every supplied alias."""
    identity = None
    for field in ("url", "post_url", "permalink", "permalink_url", "wwwURL"):
        url = row.get(field)
        if url is None:
            continue
        # urlsplit silently removes some control characters from malformed URLs.
        if not isinstance(url, str) or re.search(r"[\s\x00-\x1f\x7f]", url):
            raise ValueError("invalid_url")
        parts = group_post_url_parts(url)
        if not parts or (identity is not None and parts != identity):
            raise ValueError("invalid_url")
        identity = parts
    if identity is None:
        raise ValueError("invalid_url")
    group, pid = identity
    if group.startswith("0"):
        raise ValueError("invalid_group_id")
    if pid.startswith("0"):
        raise ValueError("invalid_post_id")
    for field in ("group_id", "groupID", "groupId"):
        declared = row.get(field)
        if declared is not None and _id_text(declared, "invalid_group_id") != group:
            raise ValueError("invalid_group_id")
    for field in ("post_id", "id"):
        declared = row.get(field)
        if declared is not None:
            # The old merger accepted both standard and URL-safe GraphQL IDs.
            raw = _id_text(declared, "invalid_post_id").replace("-", "+").replace("_", "/")
            if facebook_post_id(raw) != pid:
                raise ValueError("invalid_post_id")
    return group, pid


def _posted(value: object) -> str:
    if not isinstance(value, str) or not re.fullmatch(r"[0-9]{4}([/-])[0-9]{2}\1[0-9]{2}", value):
        raise ValueError("invalid_date")
    try:
        return date.fromisoformat(value.replace("/", "-")).isoformat().replace("-", "/")
    except ValueError:
        raise ValueError("invalid_date") from None


def normalize_legacy(row: object, group_id: str) -> tuple[Post, str]:
    """Return a canonical post and its caption exclusion reason, or an empty string."""
    if not isinstance(row, dict):
        raise ValueError("invalid_row")
    # JSON escape sequences can decode to lone surrogates that SQLite cannot store.
    try:
        for value in row.values():
            if isinstance(value, str):
                value.encode("utf-8")
    except UnicodeEncodeError:
        raise ValueError("invalid_unicode") from None

    group, pid = _identity(row)
    caption = row.get("caption")
    label = row.get("label")
    if caption is None or caption == "":
        caption = label
    if not isinstance(caption, str) or not caption.strip():
        raise ValueError("invalid_caption")
    if label is not None and (not isinstance(label, str) or label.strip() != caption.strip()):
        raise ValueError("invalid_caption")
    author = row.get("author")
    if not isinstance(author, str) or not author.strip():
        raise ValueError("invalid_author")
    posted = _posted(row.get("date"))
    if group != group_id:
        raise ValueError("outside_group")
    url = f"https://www.facebook.com/groups/{group}/posts/{pid}/"
    return Post(pid, url, caption, posted, author.strip()), should_skip_caption(caption) or ""

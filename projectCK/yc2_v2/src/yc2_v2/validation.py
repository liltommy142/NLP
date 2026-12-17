"""Shared admission checks for a live recovery and a JSONL export."""

import re
from datetime import datetime

from .models import Post
from .parser import group_post_url_parts
from .rules import should_skip_caption


def validate_photo_evidence(post: Post) -> None:
    if post.photo_width is None and post.photo_format is None:
        return  # Records collected before photo evidence was stored.
    if (type(post.photo_width) is not int or post.photo_width <= 400
            or post.photo_format not in ("jpg", "jpeg", "png")):
        raise ValueError(f"Invalid photo evidence for post {post.post_id}")


def validate_post(post: Post, group_id: str) -> None:
    if group_post_url_parts(post.url) != (group_id, post.post_id):
        raise ValueError(f"Inconsistent URL for post {post.post_id}")
    reason = should_skip_caption(post.caption)
    if reason:
        raise ValueError(f"Invalid caption for post {post.post_id}: {reason}")
    if not post.author.strip():
        raise ValueError(f"Missing author for post {post.post_id}")
    if not re.fullmatch(r"\d{4}/\d{2}/\d{2}", post.date):
        raise ValueError(f"Invalid date for post {post.post_id}")
    datetime.strptime(post.date, "%Y/%m/%d")
    validate_photo_evidence(post)

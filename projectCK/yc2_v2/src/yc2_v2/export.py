from __future__ import annotations

import json
import os
import re
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import TextIO

from .models import FIELDS, Post
from .parser import group_post_url_parts
from .rules import should_skip_caption
from .storage import Store, validate_photo_evidence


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


def validate_store(store: Store, *, output: TextIO | None = None) -> dict[str, object]:
    """Validate and optionally export the same SQLite SELECT snapshot."""
    seen: set[str] = set()
    photos_unverified = 0
    for post in store.posts():
        validate_post(post, store.group_id)
        if post.post_id in seen:
            raise ValueError(f"Duplicate post ID: {post.post_id}")
        seen.add(post.post_id)
        if post.photo_width is None:
            photos_unverified += 1
        record = post.as_dict()
        if tuple(record) != FIELDS:
            raise ValueError("Unexpected export field order")
        if output is not None:
            output.write(json.dumps(record, ensure_ascii=False, separators=(",", ":")) + "\n")
    return {
        "group_id": store.group_id,
        "complete_posts": len(seen),
        "photos_unverified": photos_unverified,
        "all_photos_verified": photos_unverified == 0,
        "valid": True,
    }


def export_store(store: Store, folder: Path) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    destination = folder / datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    with TemporaryDirectory(dir=folder) as temporary:
        stage = Path(temporary) / "export"
        stage.mkdir()
        output = stage / "clean.jsonl"
        with output.open("w", encoding="utf-8", newline="\n") as stream:
            report = validate_store(store, output=stream)
            stream.flush()
            os.fsync(stream.fileno())
        (stage / "report.json").write_text(
            json.dumps(report | {"created_at": datetime.now().isoformat()}, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        stage.rename(destination)
    return destination

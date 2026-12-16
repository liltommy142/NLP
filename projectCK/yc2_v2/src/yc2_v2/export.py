from __future__ import annotations

import json
import os
import re
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory

from .models import FIELDS, Post
from .parser import group_post_url_parts
from .storage import Store


def validate_post(post: Post, group_id: str) -> None:
    if group_post_url_parts(post.url) != (group_id, post.post_id):
        raise ValueError(f"Inconsistent URL for post {post.post_id}")
    if not post.caption.strip() or not post.author.strip():
        raise ValueError(f"Missing caption or author for post {post.post_id}")
    if not re.fullmatch(r"\d{4}/\d{2}/\d{2}", post.date):
        raise ValueError(f"Invalid date for post {post.post_id}")
    datetime.strptime(post.date, "%Y/%m/%d")


def validate_store(store: Store) -> dict[str, object]:
    seen: set[str] = set()
    for post in store.posts():
        validate_post(post, store.group_id)
        if post.post_id in seen:
            raise ValueError(f"Duplicate post ID: {post.post_id}")
        seen.add(post.post_id)
        if tuple(post.as_dict()) != FIELDS:
            raise ValueError("Unexpected export field order")
    return {"group_id": store.group_id, "complete_posts": len(seen), "valid": True}


def export_store(store: Store, folder: Path) -> Path:
    report = validate_store(store)
    folder.mkdir(parents=True, exist_ok=True)
    destination = folder / datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    with TemporaryDirectory(dir=folder) as temporary:
        stage = Path(temporary) / "export"
        stage.mkdir()
        output = stage / "clean.jsonl"
        with output.open("w", encoding="utf-8", newline="\n") as stream:
            for post in store.posts():
                stream.write(json.dumps(post.as_dict(), ensure_ascii=False, separators=(",", ":")) + "\n")
            stream.flush()
            os.fsync(stream.fileno())
        (stage / "report.json").write_text(
            json.dumps(report | {"created_at": datetime.now().isoformat()}, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        stage.rename(destination)
    return destination

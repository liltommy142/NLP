from __future__ import annotations

import json
import os
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import TextIO

from .models import FIELDS
from .storage import Store
from .validation import validate_post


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

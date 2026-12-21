from __future__ import annotations

import json
import os
from collections import Counter
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import TextIO

from .legacy_row import normalize_legacy
from .models import FIELDS, Post
from .storage import Store
from .validation import validate_post


def validate_store(
    store: Store, *, output: TextIO | None = None, verified_only: bool = False,
) -> dict[str, object]:
    """Validate every accepted post and count the selected rows in one SQLite snapshot."""
    seen: set[str] = set()
    photos_unverified = 0
    excluded_unverified = 0
    for post in store.posts():
        validate_post(post, store.group_id)
        if post.post_id in seen:
            raise ValueError(f"Duplicate post ID: {post.post_id}")
        seen.add(post.post_id)
        if post.photo_width is None:
            if verified_only:
                excluded_unverified += 1
                continue
            photos_unverified += 1
        record = post.as_dict()
        if tuple(record) != FIELDS:
            raise ValueError("Unexpected export field order")
        if output is not None:
            output.write(json.dumps(record, ensure_ascii=False, separators=(",", ":")) + "\n")
    complete_posts = len(seen) - excluded_unverified
    return {
        "group_id": store.group_id,
        "verified_only": verified_only,
        "source_complete_posts": len(seen),
        "excluded_unverified": excluded_unverified,
        "complete_posts": complete_posts,
        "photos_unverified": photos_unverified,
        "all_photos_verified": complete_posts > 0 and photos_unverified == 0,
        "valid": complete_posts > 0,
        "empty": complete_posts == 0,
    }


def export_store(store: Store, folder: Path, *, verified_only: bool = False, group_filename: bool = False) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    destination = folder / datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    with TemporaryDirectory(dir=folder) as temporary:
        stage = Path(temporary) / "export"
        stage.mkdir()
        output = stage / (f"posts_{store.group_id}.jsonl" if group_filename else "clean.jsonl")
        with output.open("w", encoding="utf-8", newline="\n") as stream:
            report = validate_store(store, output=stream, verified_only=verified_only)
            if verified_only and report["empty"]:
                raise ValueError("No accepted posts with verified photo evidence to export")
            stream.flush()
            os.fsync(stream.fileno())
        (stage / "report.json").write_text(
            json.dumps(report | {"created_at": datetime.now().isoformat()}, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        stage.rename(destination)
    return destination


def export_merged(store: Store, folder: Path, expected: int, *, group_filename: bool = False) -> dict[str, object]:
    """Publish one cumulative, five-field archive per group under the writer lock."""
    folder.mkdir(parents=True, exist_ok=True)
    prefix = "posts" if group_filename else "all_posts"
    destination = folder / f"{prefix}_{store.group_id}.jsonl"
    if destination.is_symlink():
        raise ValueError("Refusing to replace a linked archive")
    if expected == 0 and not destination.exists():
        return {"output": None, "rows": 0, "by_state": {}}
    counts: Counter[str] = Counter()
    seen: set[str] = set()
    with TemporaryDirectory(dir=folder) as temporary:
        stage = Path(temporary) / destination.name
        with stage.open("w", encoding="utf-8", newline="\n") as output:
            for row in store.db.execute("SELECT * FROM all_posts ORDER BY post_id"):
                post = Post(**{key: row[key] for key in FIELDS},
                            photo_width=row["photo_width"], photo_format=row["photo_format"])
                if row["state"].startswith("v2_"):
                    validate_post(post, store.group_id)
                else:
                    # Recheck ID, group and metadata. Explicitly retain excluded captions.
                    normalize_legacy(post.as_dict(), store.group_id)
                if post.post_id in seen:
                    raise ValueError("Duplicate ID in merged archive")
                seen.add(post.post_id)
                counts[row["state"]] += 1
                output.write(json.dumps(post.as_dict(), ensure_ascii=False, separators=(",", ":")) + "\n")
            output.flush()
            os.fsync(output.fileno())
        if not seen or len(seen) != expected:
            raise ValueError("Empty or incomplete archive. Previous file preserved.")
        # A moved/reset database must never shrink a previously published archive.
        if destination.exists():
            with destination.open(encoding="utf-8-sig") as previous:
                for line in previous:
                    record = json.loads(line)
                    if not isinstance(record, dict) or str(record.get("post_id")) not in seen:
                        raise ValueError("Previous archive has IDs missing from SQLite. Previous file preserved.")
        stage.replace(destination)
    return {"output": str(destination), "rows": len(seen), "by_state": dict(counts)}

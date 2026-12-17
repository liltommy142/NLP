"""Offline, cumulative index of old YC2 JSONL files for one group."""

from __future__ import annotations

import hashlib
import json
import os
import sqlite3
import time
from collections import Counter
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

from .config import AppConfig
from .legacy_row import normalize_legacy
from .storage import Store


def _raise_walk_error(error: OSError) -> None:
    raise error


def sources(config: AppConfig, inputs: list[Path] | None = None, roots: list[Path] | None = None) -> list[Path]:
    """Prefer explicit files. Never recursively ingest V2's own exports or logs."""
    paths: dict[Path, None] = {}
    for path in inputs or ():
        if not path.is_file() or path.suffix.lower() != ".jsonl":
            raise ValueError(f"Expected a JSONL file: {path}")
        paths[path.resolve()] = None
    if not inputs and not roots:
        for path in sorted(config.paths.root.parent.glob("merged_posts*.jsonl")):
            if path.is_file() and not path.is_symlink():
                paths[path.resolve()] = None
    for root in roots or ():
        if not root.is_dir():
            raise ValueError(f"Missing archive folder: {root}")
        for directory, folders, files in os.walk(root.resolve(), onerror=_raise_walk_error):
            folder = Path(directory)
            if folder.is_relative_to(config.paths.runs) or (
                folder.name == "logs" and folder.parent.name == ".runs"
            ):
                folders.clear()
                continue
            folders[:] = sorted(name for name in folders if not (
                name in {".git", "__pycache__", "node_modules"} or name.startswith(".venv")
                or (folder / name).is_symlink() or (folder / name).is_junction()
            ))
            for name in sorted(files):
                path = folder / name
                if path.suffix.lower() == ".jsonl" and not path.is_symlink() and path.is_file():
                    paths[path.resolve()] = None
    return list(paths)


def preview_archives(config: AppConfig, paths: list[Path]) -> dict[str, object]:
    """Avoid creating a real store or migrating an existing one during a preview."""
    db = config.paths.database
    with TemporaryDirectory() as folder:
        snapshot = Path(folder) / "preview.sqlite3"
        if db.exists():
            # SQLite's backup includes commits in the WAL and permits concurrent readers.
            with closing(sqlite3.connect(db.as_uri() + "?mode=ro", uri=True)) as source, \
                    closing(sqlite3.connect(snapshot)) as target:
                source.backup(target)
        with Store(snapshot, config.group_id) as store:
            return import_archives(store, paths) | {"dry_run": True}


def import_archives(store: Store, paths: list[Path]) -> dict[str, object]:
    """Index rows only. Posts, sessions and feed checkpoints are never written here."""
    counts = dict(files=len(paths), unchanged_files=0, rows_read=0, invalid_rows=0,
                  outside_group=0, added_ids=0, duplicate_rows=0, improved_ids=0)
    issues: Counter[str] = Counter()
    with store.db:
        store.db.execute("BEGIN IMMEDIATE")
        for path in paths:
            with path.open("rb") as stream:
                digest = hashlib.file_digest(stream, "sha256").hexdigest()
                if store.db.execute("SELECT 1 FROM legacy_imports WHERE digest=?", (digest,)).fetchone():
                    counts["unchanged_files"] += 1
                    continue
                stream.seek(0)
                actual = hashlib.sha256()
                for line in stream:
                    actual.update(line)
                    if not line.strip():
                        continue
                    counts["rows_read"] += 1
                    try:
                        row = json.loads(line.decode("utf-8-sig"))
                    except (ValueError, RecursionError):
                        counts["invalid_rows"] += 1
                        issues["invalid_json"] += 1
                        continue
                    try:
                        post, issue = normalize_legacy(row, store.group_id)
                    except ValueError as exc:
                        code = str(exc)
                        if code == "outside_group":
                            counts["outside_group"] += 1
                        else:
                            counts["invalid_rows"] += 1
                            issues[code] += 1
                        continue

                    values = (post.post_id, post.url, post.caption, post.date, post.author, issue)
                    inserted = store.db.execute(
                        "INSERT INTO legacy_posts(post_id,url,caption,date,author,issue) "
                        "VALUES(?,?,?,?,?,?) ON CONFLICT(post_id) DO NOTHING", values,
                    ).rowcount
                    counts["added_ids"] += inserted
                    if not inserted:
                        counts["duplicate_rows"] += 1
                        if not issue:
                            # Keep the first valid record. A bad caption must not block a better copy.
                            counts["improved_ids"] += store.db.execute(
                                "UPDATE legacy_posts SET caption=?,date=?,author=?,issue='' "
                                "WHERE post_id=? AND issue<>''",
                                (post.caption, post.date, post.author, post.post_id),
                            ).rowcount
                if actual.hexdigest() != digest:
                    raise ValueError(f"Archive changed during import. Please retry: {path}")
                store.db.execute("INSERT INTO legacy_imports VALUES(?,?)", (digest, time.time()))
        legacy = store.legacy_status()
        clean = store.count
        report = {"group_id": store.group_id, "dry_run": False, **counts,
                  "invalid_reasons": dict(issues), "legacy": legacy, "complete_posts": clean,
                  "unique_known_ids": clean + legacy["indexed"] - legacy["in_clean"]}
    return report

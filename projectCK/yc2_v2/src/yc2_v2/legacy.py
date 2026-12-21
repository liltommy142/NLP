"""Offline, cumulative index of YC2 archives for one group."""

from __future__ import annotations

import hashlib
import json
import os
import sqlite3
import time
from collections import Counter
from collections.abc import Iterator
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

from .archive_db import archive_rows
from .config import AppConfig
from .legacy_row import normalize_legacy
from .storage import Store


def _raise_walk_error(error: OSError) -> None:
    raise error


def _archive_db(path: Path) -> bool:
    # V1 also has history.db files, but these only hold a set of already seen IDs.
    return (path.name == "history.db" and path.parent.name.isdecimal()
            and path.parent.parent.name == "new_crawl") or (
        path.name == "crawler.sqlite3" and path.parent.name == ".runs"
    )


def sources(config: AppConfig, inputs: list[Path] | None = None, roots: list[Path] | None = None,
            *, databases: bool = False) -> list[Path]:
    """Prefer explicit files. Never recursively ingest V2's own exports or logs."""
    paths: dict[Path, None] = {}
    for path in inputs or ():
        if not path.is_file() or not (path.suffix.lower() == ".jsonl" or databases and _archive_db(path)):
            raise ValueError(f"Invalid archive path: {path}")
        if databases and path.resolve().is_relative_to(config.paths.runs):
            raise ValueError("Cannot merge the current store into itself")
        paths[path.resolve()] = None
    if not inputs and not roots:
        for folder in (config.paths.root / "archives", config.paths.root.parent):
            for path in sorted(folder.glob("merged_posts*.jsonl")):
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
                if (path.suffix.lower() == ".jsonl" or databases and _archive_db(path)) and (
                    not path.is_symlink() and path.is_file()
                ):
                    paths[path.resolve()] = None
    return list(paths)


def preview_archives(config: AppConfig, paths: list[Path], *, trust_archive: bool = False) -> dict[str, object]:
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
            return import_archives(store, paths, trust_archive=trust_archive) | {"dry_run": True}


def _rows(store: Store, path: Path, counts: dict[str, int], issues: Counter[str],
          *, trust_archive: bool) -> Iterator[object]:
    if path.suffix.lower() != ".jsonl":
        yield from archive_rows(path, store.group_id)
        return
    with path.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
        if not trust_archive and store.db.execute(
            "SELECT 1 FROM legacy_imports WHERE digest=?", (digest,)
        ).fetchone():
            counts["unchanged_files"] += 1
            return
        stream.seek(0)
        actual = hashlib.sha256()
        for line in stream:
            actual.update(line)
            if not line.strip():
                continue
            try:
                yield json.loads(line.decode("utf-8-sig"))
            except (ValueError, RecursionError):
                counts["rows_read"] += 1
                counts["invalid_rows"] += 1
                issues["invalid_json"] += 1
    if actual.hexdigest() != digest:
        raise ValueError(f"Archive changed during import. Please retry: {path}")
    store.db.execute("INSERT OR IGNORE INTO legacy_imports VALUES(?,?)", (digest, time.time()))


def import_archives(store: Store, paths: list[Path], *, trust_archive: bool = False) -> dict[str, object]:
    """Index archive rows and accept posts from explicitly trusted JSONL files."""
    counts = dict(files=len(paths), unchanged_files=0, rows_read=0, invalid_rows=0,
                  outside_group=0, added_ids=0, duplicate_rows=0, improved_ids=0)
    issues: Counter[str] = Counter()
    if trust_archive and any(path.suffix.lower() != ".jsonl" for path in paths):
        raise ValueError("Trusted archives must be JSONL files")
    admitted = 0
    imported_at = time.time()
    with store.db:
        store.db.execute("BEGIN IMMEDIATE")
        for path in paths:
            for row in _rows(store, path, counts, issues, trust_archive=trust_archive):
                counts["rows_read"] += 1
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
                if trust_archive and not issue:
                    admitted += store.db.execute(
                        "INSERT INTO posts VALUES(?,?,?,?,?,?,?) ON CONFLICT(post_id) DO NOTHING",
                        (*values[:5], "trusted_archive", imported_at),
                    ).rowcount
                    store.db.execute(
                        "INSERT OR IGNORE INTO trusted_archive_posts VALUES(?)", (post.post_id,),
                    )
        legacy = store.legacy_status()
        clean = store.count
        report = {"group_id": store.group_id, "dry_run": False, **counts,
                  "invalid_reasons": dict(issues), "legacy": legacy, "complete_posts": clean,
                  "unique_known_ids": clean + legacy["indexed"] - legacy["in_clean"]}
        if trust_archive:
            report["accepted_into_posts"] = admitted
    return report

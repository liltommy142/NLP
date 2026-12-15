"""YC2 data boundaries and one-time migration from .runs/photos."""

import os
import sqlite3
from contextlib import closing
from pathlib import Path


LEGACY = "legacy_raw"
CRAWL = "new_crawl"
FINAL = "final_valid"
FOLDERS = (LEGACY, CRAWL, FINAL)
PHOTO_RUNS = Path(".runs") / CRAWL
CLEAN_NAME = "clean.jsonl"
REPORT_NAME = "merged_validation.json"
COOLDOWN = "facebook_retry_after.txt"


def legacy_path(runs):
    return runs.parent / LEGACY / "merged_posts.jsonl"


def clean_path(runs):
    return runs.parent / FINAL / CLEAN_NAME


def report_path(runs):
    return runs.parent / FINAL / REPORT_NAME


def check_directory(path):
    if path.is_symlink() or getattr(path, "is_junction", lambda: False)():
        raise ValueError(f"Refusing linked data directory: {path}")
    if path.exists() and not path.is_dir():
        raise ValueError(f"Expected a directory: {path}")


def check_layout(runs):
    if not runs.match(str(PHOTO_RUNS)):
        raise ValueError(f"Expected a YC2 .runs/{CRAWL} directory: {runs}")
    base = runs.parent
    check_directory(base)
    for name in FOLDERS:
        check_directory(base / name)
    if (base.exists() and any(p.name not in FOLDERS for p in base.iterdir())) or any(
            (runs / name).exists() for name in (CLEAN_NAME, REPORT_NAME, "merged_posts.jsonl")):
        raise ValueError("Old layout found. Stop YC2 and run python code/merge_runs.py --migrate first.")


def ensure_layout(runs):
    check_layout(runs)
    for name in FOLDERS:
        (runs.parent / name).mkdir(parents=True, exist_ok=True)


def migration_plan(runs):
    """Plan same-volume renames. No raw path can become a crawler input shard."""
    if not runs.match(str(PHOTO_RUNS)):
        raise ValueError(f"Expected a YC2 .runs/{CRAWL} directory: {runs}")
    base = runs.parent
    check_directory(base)
    for name in (*FOLDERS, "photos"):
        check_directory(base / name)
    moves = []
    old = base / "photos"
    for item in sorted(base.iterdir()) if base.exists() else ():
        if item.name in FOLDERS or item == old:
            continue
        destination = runs if item.name == COOLDOWN else base / LEGACY
        moves.append((item, destination / item.name))
    for item in sorted(old.iterdir()) if old.exists() else ():
        if item.name in (CLEAN_NAME, "merged_posts.jsonl"):
            target = clean_path(runs)
        elif item.name == REPORT_NAME:
            target = report_path(runs)
        else:
            target = runs / item.name
        moves.append((item, target))

    for path in (legacy_path(runs), clean_path(runs), report_path(runs)):
        if path.is_symlink():
            raise ValueError(f"Refusing linked archive: {path}")
    if any((runs / name).exists() for name in (CLEAN_NAME, REPORT_NAME, "merged_posts.jsonl")):
        raise ValueError(f"Unexpected archive in {runs}. Check its source before migrating.")
    targets = set()
    for source, target in moves:
        if source.is_symlink() or getattr(source, "is_junction", lambda: False)():
            raise ValueError(f"Refusing linked source: {source}")
        if target in targets or os.path.lexists(target):
            raise ValueError(f"Conflicting destination: {target}. No files moved.")
        targets.add(target)
    return moves


def check_idle(folder):
    """Probe the locks used by earlier Windows versions, then close before renaming."""
    if not folder.exists():
        return
    locks = [folder / name for name in ("keyword_cycle.sqlite3", "merge_writer.sqlite3", "history.db")]
    for name in ("writer.sqlite3", "history.db"):
        locks.extend(folder.glob(f"yc2_*/{name}"))
    for path in locks:
        if path.is_file():
            try:
                with closing(sqlite3.connect(path.as_uri() + "?mode=rw", uri=True, timeout=0)) as db:
                    db.execute("BEGIN IMMEDIATE")
            except sqlite3.Error as exc:
                raise ValueError(f"Stop YC2 and check the database before migrating: {path}") from exc


def migrate(runs, validate_archive):
    """Never overwrite a destination. After a hard stop the remaining plan is resumable."""
    runs = runs.absolute()
    base = runs.parent
    old = base / "photos"
    migration_plan(runs)  # Fail before creating directories on conflicts.
    runs.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(runs / "layout.sqlite3", timeout=0)) as lock:
        lock.execute("BEGIN IMMEDIATE")
        moves = migration_plan(runs)
        for folder in (base, old, runs):
            check_idle(folder)
        inputs = {dst: src for src, dst in moves}
        for path in (legacy_path(runs), clean_path(runs)):
            source = inputs.get(path, path)
            if source.exists():
                validate_archive(source, path == clean_path(runs))
        for name in FOLDERS:
            (base / name).mkdir(exist_ok=True)
        moved = []
        try:
            for source, target in moves:
                if os.path.lexists(target):
                    raise FileExistsError(target)
                source.rename(target)
                moved.append((source, target))
            if old.exists():
                old.rmdir()  # Only an empty folder can be removed.
        except OSError:
            for source, target in reversed(moved):
                if not os.path.lexists(source):
                    target.rename(source)
            raise
        return len(moved)

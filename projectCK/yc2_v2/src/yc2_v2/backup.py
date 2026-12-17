"""Offline SQLite backups. A restore check never writes to the working database."""

from __future__ import annotations

import hashlib
import json
import re
import shutil
import sqlite3
from contextlib import closing
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory

from .checkpoint import WriterLock
from .config import AppConfig
from .storage import SCHEMA_VERSION


def _sha256(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def _inspect(path: Path, group: str) -> dict:
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as db:
        db.execute("PRAGMA trusted_schema=OFF")
        if db.execute("PRAGMA integrity_check").fetchall() != [("ok",)] or db.execute(
            "PRAGMA foreign_key_check"
        ).fetchone():
            raise ValueError(f"SQLite integrity check failed for group {group}")
        metadata = dict(db.execute("SELECT key,value FROM metadata"))
        if metadata.get("group_id") != group or metadata.get("schema_version") != SCHEMA_VERSION:
            raise ValueError(f"Unexpected group or schema for {group}")
        last = db.execute("SELECT goal FROM sessions ORDER BY id DESC LIMIT 1").fetchone()
        cursor = db.execute("SELECT cursor FROM checkpoints WHERE stream='feed'").fetchone()
        complete = db.execute("SELECT count(*) FROM posts").fetchone()[0]
        known = complete
        if db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='legacy_posts'").fetchone():
            known += db.execute(
                "SELECT count(*) FROM legacy_posts l WHERE NOT EXISTS "
                "(SELECT 1 FROM posts p WHERE p.post_id=l.post_id)"
            ).fetchone()[0]
        return {
            "complete_posts": complete,
            "unique_known_ids": known,
            "last_goal": last[0] if last else None,
            "feed_cursor_saved": bool(cursor and cursor[0]),
        }


def check_backup(config: AppConfig, folder: Path) -> dict:
    """Restore each standalone backup in a disposable directory, even if the live DB is lost."""
    folder = folder.resolve()
    manifest = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
    if not isinstance(manifest, dict) or manifest.get("version") != 1 or (
        manifest.get("primary") != config.group_id
    ):
        raise ValueError("Wrong backup format or primary group")
    groups = manifest.get("groups")
    if not isinstance(groups, dict) or config.group_id not in groups:
        raise ValueError("Missing primary database in backup")
    if not all(re.fullmatch(r"[0-9]+", group) for group in groups):
        raise ValueError("Invalid backup group ID")
    if {path.stem for path in folder.glob("*.sqlite3")} != set(groups):
        raise ValueError("Database files do not match the backup manifest")
    report = {}
    with TemporaryDirectory() as temporary:
        for group, digest in groups.items():
            source = folder / f"{group}.sqlite3"
            if source.is_symlink() or not source.is_file():
                raise ValueError(f"Missing or linked database for group {group}")
            restored = Path(temporary).resolve() / source.name
            shutil.copyfile(source, restored)
            if _sha256(restored) != digest:
                raise ValueError(f"Backup checksum mismatch for group {group}")
            report[group] = _inspect(restored, group)
    return {"verified": True, "folder": str(folder), "groups": report}


def backup(config: AppConfig) -> dict:
    """Hold the same lock as merge and crawl. Publish only after test restoration."""
    paths = config.paths
    with WriterLock(paths.session):
        if not paths.database.is_file():
            raise ValueError("No YC2 V2 database to back up")
        databases = {config.group_id: paths.database}
        for source in sorted((paths.runs / "groups").glob("*/crawler.sqlite3")):
            group = source.parent.name
            if group in databases or not re.fullmatch(r"[0-9]+", group):
                raise ValueError("Duplicate or invalid secondary group ID")
            databases[group] = source

        root = paths.runs / "backups"
        root.mkdir(exist_ok=True)
        destination = root / datetime.now().strftime("%Y%m%d_%H%M%S_%f")
        with TemporaryDirectory(dir=root) as temporary:
            stage = Path(temporary) / "snapshot"
            stage.mkdir()
            digests = {}
            for group, source in databases.items():
                target = stage / f"{group}.sqlite3"
                # SQLite's online copy includes committed WAL pages, unlike copying the main file.
                with closing(sqlite3.connect(source.as_uri() + "?mode=ro", uri=True)) as db, \
                        closing(sqlite3.connect(target)) as snapshot:
                    db.backup(snapshot)
                    snapshot.execute("PRAGMA journal_mode=DELETE")
                digests[group] = _sha256(target)
            manifest = {"version": 1, "primary": config.group_id, "groups": digests}
            (stage / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
            report = check_backup(config, stage)
            stage.rename(destination)
        return report | {"folder": str(destination)}

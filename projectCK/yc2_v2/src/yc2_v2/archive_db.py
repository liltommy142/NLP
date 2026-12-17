"""Read other YC2 journals as unverified archive candidates, including WAL commits."""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Iterator
from contextlib import closing
from pathlib import Path

from .models import FIELDS
from .parser import facebook_post_id


def _duo_row(pid: str, body: str) -> dict:
    # Return an invalid candidate for the importer's counters, never a forged ID.
    try:
        row = json.loads(body)
    except (ValueError, TypeError, RecursionError):
        return {}
    if not isinstance(row, dict) or not pid or facebook_post_id(row.get("post_id")) != pid:
        return {}
    return row


def archive_rows(path: Path, group_id: str) -> Iterator[dict]:
    """Caller must run normalize_legacy on every row before indexing it."""
    duo = path.name == "history.db"
    if not duo and path.name != "crawler.sqlite3":
        raise ValueError("Unsupported YC2 database")
    if duo:
        metadata, extra = "meta", "legacy"
        query = "SELECT v FROM meta WHERE k='group' LIMIT 2"
    else:
        metadata, extra = "metadata", "legacy_posts"
        query = "SELECT value FROM metadata WHERE key='group_id' LIMIT 2"
    try:
        with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)) as db:
            db.execute("PRAGMA trusted_schema=OFF")
            # A single read transaction keeps metadata and both sources consistent.
            db.execute("BEGIN")
            kinds = {r[1]: r[2] for r in db.execute("PRAGMA main.table_list")}
            tables = ("posts", extra) if duo or extra in kinds else ("posts",)
            if any(kinds.get(name) != "table" for name in (metadata, *tables)):
                raise ValueError("Invalid YC2 archive schema")
            groups = db.execute(query).fetchall()
            if len(groups) != 1 or not isinstance(groups[0][0], str) or not groups[0][0].isascii() \
                    or not groups[0][0].isdigit():
                raise ValueError("Invalid YC2 archive group metadata")
            if groups[0][0] != group_id:
                return
            for table in tables:  # Names from the fixed allowlist above.
                if duo:
                    for pid, body in db.execute(f"SELECT pid, body FROM {table}"):
                        yield _duo_row(pid, body)
                else:
                    for row in db.execute(f"SELECT post_id, url, caption, date, author FROM {table}"):
                        yield dict(zip(FIELDS, row)) if row[0] else {}
    except sqlite3.Error:
        raise ValueError("Unable to read YC2 archive database") from None

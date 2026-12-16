from __future__ import annotations

import sqlite3
from contextlib import AbstractContextManager
from pathlib import Path


class WriterLock(AbstractContextManager["WriterLock"]):
    """A cross-process SQLite lock that still permits readers on crawler.sqlite3."""

    def __init__(self, folder: Path):
        self.folder = folder
        self.connection: sqlite3.Connection | None = None

    def __enter__(self) -> "WriterLock":
        self.folder.mkdir(parents=True, exist_ok=True)
        connection = sqlite3.connect(self.folder / "owner.sqlite3", timeout=0)
        connection.execute("CREATE TABLE IF NOT EXISTS owner(singleton INTEGER PRIMARY KEY CHECK(singleton=1))")
        try:
            connection.execute("BEGIN IMMEDIATE")
            connection.execute("INSERT OR REPLACE INTO owner VALUES(1)")
        except sqlite3.OperationalError:
            connection.close()
            raise ValueError("Another YC2 V2 writer is already running") from None
        self.connection = connection
        return self

    def __exit__(self, exc_type, exc, traceback) -> None:
        if self.connection is not None:
            self.connection.rollback()
            self.connection.close()
            self.connection = None

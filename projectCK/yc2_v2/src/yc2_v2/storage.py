from __future__ import annotations

import hashlib
import json
import sqlite3
import time
from pathlib import Path
from typing import Iterable

from .models import CommitResult, CrawlPlan, ParsedPage, Post, SessionState


SCHEMA_VERSION = "1"


def validate_photo_evidence(post: Post) -> None:
    if post.photo_width is None and post.photo_format is None:
        return  # Records collected before photo evidence was stored.
    if (type(post.photo_width) is not int or post.photo_width <= 400
            or post.photo_format not in ("jpg", "jpeg", "png")):
        raise ValueError(f"Invalid photo evidence for post {post.post_id}")


class Store:
    def __init__(self, path: Path, group_id: str):
        path.parent.mkdir(parents=True, exist_ok=True)
        self.group_id = group_id
        self.db = sqlite3.connect(path, timeout=5)
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA foreign_keys=ON")
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("PRAGMA synchronous=FULL")
        self.db.executescript("""
            CREATE TABLE IF NOT EXISTS metadata(key TEXT PRIMARY KEY, value TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS posts(
                post_id TEXT PRIMARY KEY,
                url TEXT NOT NULL,
                caption TEXT NOT NULL,
                date TEXT NOT NULL,
                author TEXT NOT NULL,
                source TEXT NOT NULL,
                first_seen REAL NOT NULL
            );
            CREATE TABLE IF NOT EXISTS photo_evidence(
                post_id TEXT PRIMARY KEY REFERENCES posts(post_id),
                width INTEGER NOT NULL,
                format TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS rejections(
                post_id TEXT NOT NULL,
                reason TEXT NOT NULL,
                detail TEXT NOT NULL,
                first_seen REAL NOT NULL,
                PRIMARY KEY(post_id, reason, detail)
            );
            CREATE TABLE IF NOT EXISTS checkpoints(
                stream TEXT PRIMARY KEY,
                cursor TEXT NOT NULL,
                ended INTEGER NOT NULL,
                updated REAL NOT NULL
            );
            CREATE TABLE IF NOT EXISTS sessions(
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                started REAL NOT NULL,
                finished REAL,
                start_count INTEGER NOT NULL,
                goal INTEGER NOT NULL,
                max_pages INTEGER NOT NULL,
                max_minutes INTEGER NOT NULL,
                state TEXT NOT NULL,
                reason TEXT NOT NULL DEFAULT ''
            );
            CREATE TABLE IF NOT EXISTS events(
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                created REAL NOT NULL,
                level TEXT NOT NULL,
                kind TEXT NOT NULL,
                message TEXT NOT NULL,
                data TEXT NOT NULL
            );
        """)
        with self.db:
            self.db.execute("INSERT OR IGNORE INTO metadata VALUES('schema_version',?)", (SCHEMA_VERSION,))
            self.db.execute("INSERT OR IGNORE INTO metadata VALUES('group_id',?)", (group_id,))
        if self.meta("schema_version") != SCHEMA_VERSION:
            self.close()
            raise ValueError("Unsupported database schema")
        if self.meta("group_id") != group_id:
            self.close()
            raise ValueError("Database belongs to a different Facebook group")

    def __enter__(self) -> "Store":
        return self

    def __exit__(self, exc_type, exc, traceback) -> None:
        self.close()

    def close(self) -> None:
        self.db.close()

    def meta(self, key: str, default: str = "") -> str:
        row = self.db.execute("SELECT value FROM metadata WHERE key=?", (key,)).fetchone()
        return str(row[0]) if row else default

    def set_meta(self, key: str, value: object) -> None:
        self.db.execute("INSERT OR REPLACE INTO metadata VALUES(?,?)", (key, str(value)))

    @property
    def count(self) -> int:
        return int(self.db.execute("SELECT count(*) FROM posts").fetchone()[0])

    def cursor(self, stream: str = "feed") -> tuple[str, bool]:
        row = self.db.execute("SELECT cursor,ended FROM checkpoints WHERE stream=?", (stream,)).fetchone()
        return (str(row[0]), bool(row[1])) if row else ("", False)

    def commit_page(
        self, page: ParsedPage, *, source: str = "feed", max_new: int | None = None,
        request_cursor: str = "",
    ) -> CommitResult:
        if not page.complete:
            raise ValueError("Refusing to commit a page without a verified boundary")
        inserted = duplicates = rejected = 0
        truncated = False
        now = time.time()
        with self.db:
            for post in page.posts:
                if max_new is not None and inserted >= max_new:
                    # A trailing duplicate does not leave any work for the next run.
                    if not self.db.execute("SELECT 1 FROM posts WHERE post_id=?", (post.post_id,)).fetchone():
                        truncated = True
                        continue
                    rowcount = 0
                else:
                    rowcount = self.db.execute(
                        "INSERT INTO posts VALUES(?,?,?,?,?,?,?) ON CONFLICT(post_id) DO NOTHING",
                        (post.post_id, post.url, post.caption, post.date, post.author, source, now),
                    ).rowcount
                inserted += rowcount
                duplicates += int(not rowcount)
                validate_photo_evidence(post)
                if post.photo_width is not None:
                    # Backfill evidence on replay without replacing the original post.
                    self.db.execute(
                        "INSERT INTO photo_evidence(post_id,width,format) VALUES(?,?,?) "
                        "ON CONFLICT(post_id) DO UPDATE SET width=excluded.width, format=excluded.format",
                        (post.post_id, post.photo_width, post.photo_format),
                    )
            page_key = None
            for index, item in enumerate(page.rejections):
                detail = item.detail
                if not item.post_id:
                    # Distinguish anonymous rejects while keeping replays idempotent.
                    if page_key is None:
                        boundary = json.dumps([source, request_cursor, page.next_cursor])
                        page_key = hashlib.sha256(boundary.encode()).hexdigest()[:24]
                    detail = f"{page_key}:{index}:{detail}"
                rejected += self.db.execute(
                    "INSERT OR IGNORE INTO rejections VALUES(?,?,?,?)",
                    (item.post_id or "", item.reason, detail, now),
                ).rowcount
            if truncated and request_cursor:
                # The very first request can already have a nonempty cursor.
                self.db.execute(
                    "INSERT OR IGNORE INTO checkpoints VALUES(?,?,0,?)",
                    (source, request_cursor, now),
                )
            elif not truncated and page.next_cursor is not None:
                self.db.execute(
                    "INSERT OR REPLACE INTO checkpoints VALUES(?,?,?,?)",
                    (source, page.next_cursor, int(page.ended), now),
                )
        return CommitResult(inserted, duplicates, rejected)

    def start_session(self, goal: int, max_pages: int, max_minutes: int) -> CrawlPlan:
        start = self.count
        if goal <= start:
            raise ValueError("Session goal must be greater than the current post count")
        with self.db:
            cursor = self.db.execute(
                "INSERT INTO sessions(started,start_count,goal,max_pages,max_minutes,state) VALUES(?,?,?,?,?,?)",
                (time.time(), start, goal, max_pages, max_minutes, SessionState.RUNNING),
            )
        return CrawlPlan(int(cursor.lastrowid), start, goal, max_pages, max_minutes)

    def resume_session(self) -> CrawlPlan:
        row = self.db.execute(
            "SELECT id,start_count,goal,max_pages,max_minutes FROM sessions "
            "WHERE id=(SELECT max(id) FROM sessions) AND state IN (?,?,?,?)",
            (SessionState.RUNNING, SessionState.STOPPED, SessionState.PAUSED, SessionState.FAILED),
        ).fetchone()
        if not row:
            raise ValueError("No resumable session. Start with run.")
        plan = CrawlPlan(*map(int, row))
        if self.count >= plan.goal:
            # A crash after the final page commit may leave a running session.
            self.finish_session(plan.session_id, SessionState.COMPLETED, "target reached")
            return plan
        with self.db:
            self.db.execute(
                "UPDATE sessions SET finished=NULL,state=?,reason='' WHERE id=?",
                (SessionState.RUNNING, plan.session_id),
            )
        return plan

    def finish_session(self, session_id: int, state: SessionState, reason: str = "") -> None:
        with self.db:
            self.db.execute(
                "UPDATE sessions SET finished=?,state=?,reason=? WHERE id=?",
                (time.time(), state, reason, session_id),
            )

    def event(self, level: str, kind: str, message: str, **data: object) -> None:
        with self.db:
            self.db.execute(
                "INSERT INTO events(created,level,kind,message,data) VALUES(?,?,?,?,?)",
                (time.time(), level, kind, message, json.dumps(data, ensure_ascii=False, sort_keys=True)),
            )

    def set_cooldown(self, until: float, reason: str) -> None:
        with self.db:
            current = float(self.meta("cooldown_until", "0"))
            self.set_meta("cooldown_until", max(current, until))
            self.set_meta("cooldown_reason", reason)

    def check_cooldown(self) -> None:
        until = float(self.meta("cooldown_until", "0"))
        remaining = until - time.time()
        if remaining > 0:
            raise ValueError(f"Crawler cooldown is active for at least {int(remaining) + 1}s")

    def posts(self) -> Iterable[Post]:
        for row in self.db.execute(
            "SELECT p.post_id,p.url,p.caption,p.date,p.author,e.width,e.format "
            "FROM posts p LEFT JOIN photo_evidence e ON e.post_id=p.post_id ORDER BY p.rowid"
        ):
            yield Post(*row)

    def status(self) -> dict[str, object]:
        rejection_counts = {row[0]: row[1] for row in self.db.execute(
            "SELECT reason,count(*) FROM rejections GROUP BY reason ORDER BY reason"
        )}
        last = self.db.execute(
            "SELECT id,started,finished,start_count,goal,state,reason FROM sessions ORDER BY id DESC LIMIT 1"
        ).fetchone()
        cursor, ended = self.cursor()
        return {
            "group_id": self.group_id,
            "complete_posts": self.count,
            "feed_cursor_saved": bool(cursor),
            "feed_ended": ended,
            "rejections": rejection_counts,
            "cooldown_until": float(self.meta("cooldown_until", "0")),
            "last_session": dict(last) if last else None,
        }

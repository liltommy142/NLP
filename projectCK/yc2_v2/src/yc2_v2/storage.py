from __future__ import annotations

import hashlib
import json
import sqlite3
import time
from collections.abc import Callable
from datetime import datetime
from pathlib import Path
from typing import Iterable

from .models import CommitResult, CrawlPlan, ParsedPage, Post, SessionState
from .validation import validate_photo_evidence, validate_post


SCHEMA_VERSION = "1"


class Store:
    def __init__(self, path: Path, group_id: str, *, on_insert: Callable[[Post], None] | None = None):
        path.parent.mkdir(parents=True, exist_ok=True)
        self.group_id = group_id
        self.on_insert = on_insert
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
            CREATE TABLE IF NOT EXISTS trusted_archive_posts(
                post_id TEXT PRIMARY KEY REFERENCES posts(post_id)
            );
            CREATE TABLE IF NOT EXISTS rejections(
                post_id TEXT NOT NULL,
                reason TEXT NOT NULL,
                detail TEXT NOT NULL,
                first_seen REAL NOT NULL,
                PRIMARY KEY(post_id, reason, detail)
            );
            CREATE TABLE IF NOT EXISTS legacy_posts(
                post_id TEXT PRIMARY KEY,
                url TEXT NOT NULL,
                caption TEXT NOT NULL,
                date TEXT NOT NULL,
                author TEXT NOT NULL,
                issue TEXT NOT NULL,
                recovered INTEGER NOT NULL DEFAULT 0
            );
            CREATE TABLE IF NOT EXISTS legacy_imports(
                digest TEXT PRIMARY KEY,
                imported_at REAL NOT NULL
            );
            CREATE TABLE IF NOT EXISTS worker_retry(
                kind TEXT NOT NULL,
                task TEXT NOT NULL,
                retry_after REAL NOT NULL,
                PRIMARY KEY(kind, task)
            );
            CREATE VIEW IF NOT EXISTS legacy_pending AS
                SELECT post_id,url,caption,date,author FROM legacy_review
                WHERE state='pending_photo_check';
            CREATE VIEW IF NOT EXISTS all_posts AS
                SELECT p.post_id,p.url,p.caption,p.date,p.author,
                       CASE WHEN e.post_id IS NULL THEN 'v2_unverified'
                            ELSE 'v2_with_photo' END AS state,
                       e.width AS photo_width,e.format AS photo_format
                FROM posts p LEFT JOIN photo_evidence e ON e.post_id=p.post_id
                UNION ALL
                SELECT post_id,url,caption,date,author,state,NULL,NULL
                FROM legacy_review WHERE state <> 'in_clean';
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
        if self.meta("photo_only_policy") != "1":
            with self.db:
                self.db.execute("BEGIN IMMEDIATE")
                self.db.execute("DROP VIEW IF EXISTS legacy_review")
                self.db.execute("""
                    CREATE VIEW legacy_review AS
                        SELECT l.*,
                            CASE WHEN p.post_id IS NOT NULL THEN 'in_clean'
                                 WHEN EXISTS (
                                     SELECT 1 FROM rejections r WHERE r.post_id=l.post_id
                                     AND r.reason NOT IN ('thieu chu Han', 'blacklist', 'no_large_photo')
                                 ) THEN 'rejected_by_feed'
                                 ELSE 'pending_photo_check' END AS state
                        FROM legacy_posts l LEFT JOIN posts p ON p.post_id=l.post_id
                """)
                self.set_meta("photo_only_policy", "1")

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

    def _record_chronological_page(self, page: ParsedPage, truncated: bool) -> None:
        # Parsed YYYY/MM/DD dates include duplicates, recoveries and posts awaiting replay.
        if page.posts:
            dates = [post.date for post in page.posts]
            oldest = self.meta("feed_chronological_oldest_date", dates[0])
            newest = self.meta("feed_chronological_newest_date", dates[0])
            self.set_meta("feed_chronological_oldest_date", min(oldest, min(dates)))
            self.set_meta("feed_chronological_newest_date", max(newest, max(dates)))
        # Count only advancing boundaries, once a page has been fully processed.
        if truncated or page.next_cursor is None:
            return
        if (page.next_cursor, page.ended) != self.cursor("feed_chronological"):
            self.set_meta("feed_chronological_pages", int(self.meta("feed_chronological_pages", "0")) + 1)

    def commit_page(
        self, page: ParsedPage, *, source: str = "feed", max_new: int | None = None,
        request_cursor: str = "",
    ) -> CommitResult:
        if not page.complete:
            raise ValueError("Refusing to commit a page without a verified boundary")
        inserted = duplicates = rejected = recovered = legacy_matches = backfilled = 0
        saved = []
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
                if rowcount and self.on_insert:
                    saved.append(post)
                duplicates += int(not rowcount)
                validate_photo_evidence(post)
                if self.db.execute("SELECT 1 FROM legacy_posts WHERE post_id=?", (post.post_id,)).fetchone():
                    legacy_matches += 1
                    if rowcount:
                        # A promotion requires a validated record with photo evidence.
                        validate_post(post, self.group_id)
                        if post.photo_width is None:
                            raise ValueError("Cannot recover a legacy post without photo evidence")
                        self.db.execute("UPDATE legacy_posts SET recovered=1 WHERE post_id=?", (post.post_id,))
                        recovered += 1
                if post.photo_width is not None:
                    # A replay must not certify a stale caption or overwrite existing proof.
                    if not rowcount:
                        old = self.db.execute(
                            "SELECT p.caption,p.date,p.author FROM posts p LEFT JOIN photo_evidence e "
                            "ON p.post_id=e.post_id WHERE p.post_id=? AND e.post_id IS NULL",
                            (post.post_id,),
                        ).fetchone()
                        if (not old or old["caption"].split() != post.caption.split()
                                or old["date"] != post.date or old["author"].strip() != post.author.strip()):
                            continue
                        backfilled += 1
                    self.db.execute(
                        "INSERT INTO photo_evidence(post_id,width,format) VALUES(?,?,?)",
                        (post.post_id, post.photo_width, post.photo_format),
                    )
                    self.db.execute("DELETE FROM worker_retry WHERE kind='url' AND task=?", (post.post_id,))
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
            if source == "feed_chronological":
                self._record_chronological_page(page, truncated)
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
        # Only preview successful inserts, never a rolled-back page or a duplicate.
        if self.on_insert:
            for post in saved:
                self.on_insert(post)
        return CommitResult(inserted, duplicates, rejected, recovered, legacy_matches, backfilled)

    def _session_stream(self, session_id: int) -> str:
        # Original v1 sessions have no stream tag and always use the default feed.
        return self.meta(f"session_stream:{session_id}", "feed")

    def start_session(self, goal: int, max_pages: int, max_minutes: int, stream: str = "feed") -> CrawlPlan:
        start = self.count
        if goal <= start:
            raise ValueError("Session goal must be greater than the current post count")
        with self.db:
            cursor = self.db.execute(
                "INSERT INTO sessions(started,start_count,goal,max_pages,max_minutes,state) VALUES(?,?,?,?,?,?)",
                (time.time(), start, goal, max_pages, max_minutes, SessionState.RUNNING),
            )
            plan = CrawlPlan(int(cursor.lastrowid), start, goal, max_pages, max_minutes, stream)
            if stream != "feed":
                self.set_meta(f"session_stream:{plan.session_id}", stream)
        return plan

    def resume_session(self) -> CrawlPlan:
        row = self.db.execute(
            "SELECT id,start_count,goal,max_pages,max_minutes FROM sessions "
            "WHERE id=(SELECT max(id) FROM sessions) AND state IN (?,?,?,?)",
            (SessionState.RUNNING, SessionState.STOPPED, SessionState.PAUSED, SessionState.FAILED),
        ).fetchone()
        if not row:
            raise ValueError("No resumable session. Start with run.")
        plan = CrawlPlan(*map(int, row), stream=self._session_stream(row["id"]))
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

    def legacy_status(self) -> dict[str, int]:
        counts = dict(indexed=0, in_clean=0, pending_photo_check=0, excluded_caption=0,
                      rejected_by_feed=0, recovered=0)
        for state, total, recovered in self.db.execute(
            "SELECT state,count(*),sum(recovered) FROM legacy_review GROUP BY state"
        ):
            counts[state] = total
            counts["indexed"] += total
            counts["recovered"] += recovered
        return counts

    def review_queue(self, pending: int, clean: int) -> dict[str, int]:
        unverified = clean - self.db.execute("SELECT count(*) FROM photo_evidence").fetchone()[0]
        trusted = self.db.execute("""
            SELECT count(*) FROM trusted_archive_posts t
            WHERE NOT EXISTS (SELECT 1 FROM photo_evidence e WHERE e.post_id=t.post_id)
        """).fetchone()[0]
        sleeping = self.db.execute("""
            SELECT count(*) FROM worker_retry r
            WHERE kind='url' AND retry_after>? AND (
                EXISTS (
                    SELECT 1 FROM posts p WHERE p.post_id=r.task
                    AND NOT EXISTS (SELECT 1 FROM photo_evidence e WHERE e.post_id=p.post_id)
                    AND NOT EXISTS (SELECT 1 FROM trusted_archive_posts t WHERE t.post_id=p.post_id)
                )
                OR EXISTS (SELECT 1 FROM legacy_pending WHERE post_id=r.task)
            )
        """, (time.time(),)).fetchone()[0]
        return {"v2_unverified": unverified, "pending_photo_check": pending,
                "trusted_without_photo": trusted, "deferred": sleeping,
                "ready": pending + unverified - trusted - sleeping}

    def status(self) -> dict[str, object]:
        # An ID may move from pending to clean while another process reads status.
        self.db.execute("SAVEPOINT status_snapshot")
        try:
            return self._status()
        finally:
            self.db.execute("RELEASE status_snapshot")

    def _status(self) -> dict[str, object]:
        rejection_counts = {row[0]: row[1] for row in self.db.execute(
            "SELECT reason,count(*) FROM rejections GROUP BY reason ORDER BY reason"
        )}
        last = self.db.execute(
            "SELECT id,started,finished,start_count,goal,state,reason FROM sessions ORDER BY id DESC LIMIT 1"
        ).fetchone()
        cursor, ended = self.cursor()
        chronological_cursor, chronological_ended = self.cursor("feed_chronological")
        failure = self.db.execute(
            "SELECT created,data FROM events WHERE kind='response_error' ORDER BY id DESC LIMIT 1"
        ).fetchone()
        last_feed_error = None
        if failure:
            # Older releases recorded only the exception class. Never expose the raw response.
            details = json.loads(failure["data"])
            last_feed_error = {
                "time": datetime.fromtimestamp(failure["created"]).astimezone().isoformat(timespec="seconds"),
                "error": details.get("error"), "stage": details.get("stage"),
                "checkpoint_tag": details.get("checkpoint_tag"),
            }
        legacy = self.legacy_status()
        clean = self.count
        return {
            "group_id": self.group_id,
            "complete_posts": clean,
            "legacy": legacy,
            "unique_known_ids": clean + legacy["indexed"] - legacy["in_clean"],
            "review_queue": self.review_queue(legacy["pending_photo_check"], clean),
            "feed_cursor_saved": bool(cursor),
            "feed_ended": ended,
            "feed_chronological": {
                "cursor_saved": bool(chronological_cursor),
                "ended": chronological_ended,
                "oldest_date": self.meta("feed_chronological_oldest_date") or None,
                "newest_date": self.meta("feed_chronological_newest_date") or None,
                "pages": int(self.meta("feed_chronological_pages", "0")),
            },
            "rejections": rejection_counts,
            "cooldown_until": float(self.meta("cooldown_until", "0")),
            "last_feed_error": last_feed_error,
            "last_session": dict(last, stream=self._session_stream(last["id"])) if last else None,
        }

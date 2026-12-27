"""Local checkpoints and resumable scores for a YC3 crawl."""

import json
import sqlite3
from pathlib import Path
from urllib.parse import urlsplit


TERMINAL_CRAWL_STATES = {"complete", "no_posts"}
FINISHED_CRAWL_STATES = TERMINAL_CRAWL_STATES | {"capped_complete", "partial_complete"}
UNSCORABLE_OCR_STATES = {"no_han_posts", "no_scorable_posts"}


def source_signature(post):
    photos = [urlsplit(url).path for url in post.get("image_urls", [])]
    return json.dumps([post["caption"], sorted(set(photos))], ensure_ascii=False)


class Store:
    def __init__(self, path: Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(path)
        self.db.row_factory = sqlite3.Row
        self.db.executescript("""
            PRAGMA foreign_keys = ON;
            PRAGMA journal_mode = WAL;
            CREATE TABLE IF NOT EXISTS users (
                user_id TEXT PRIMARY KEY,
                user_link TEXT NOT NULL,
                crawl_state TEXT NOT NULL DEFAULT 'queued',
                scroll_budget INTEGER NOT NULL DEFAULT 0,
                hit_scroll_limit INTEGER NOT NULL DEFAULT 0,
                post_number INTEGER,
                stop_reason TEXT,
                ocr_status TEXT,
                percent REAL
            );
            CREATE TABLE IF NOT EXISTS posts (
                user_id TEXT NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
                post_id TEXT NOT NULL,
                raw TEXT NOT NULL,
                source TEXT NOT NULL,
                contains_han INTEGER NOT NULL,
                model TEXT,
                score REAL,
                PRIMARY KEY (user_id, post_id)
            );
            CREATE TABLE IF NOT EXISTS member_discovery (
                group_id TEXT PRIMARY KEY,
                cursor TEXT,
                has_next INTEGER NOT NULL,
                pages INTEGER NOT NULL
            );
        """)
        with self.db:
            self.db.execute("""
                UPDATE users SET crawl_state='capped_complete'
                WHERE crawl_state='incomplete' AND hit_scroll_limit=1
            """)
            self.db.execute("""
                UPDATE users SET crawl_state='partial_complete',post_number=(
                    SELECT count(*) FROM posts WHERE posts.user_id=users.user_id AND contains_han=1
                )
                WHERE crawl_state='incomplete'
                AND EXISTS (SELECT 1 FROM posts WHERE posts.user_id=users.user_id)
            """)
            states = tuple(sorted(FINISHED_CRAWL_STATES))
            placeholders = ", ".join("?" for _ in states)
            self.db.execute(f"""
                UPDATE users SET post_number=NULL,ocr_status=NULL,percent=NULL
                WHERE crawl_state NOT IN ({placeholders})
                AND (post_number IS NOT NULL OR ocr_status IS NOT NULL OR percent IS NOT NULL)
            """, states)
            self.db.execute(f"""
                UPDATE users SET post_number=(
                    SELECT count(*) FROM posts WHERE posts.user_id=users.user_id AND contains_han=1
                )
                WHERE crawl_state IN ({placeholders}) AND post_number IS NULL
            """, states)
            self.db.execute("""
                UPDATE users SET percent=0
                WHERE post_number IS NOT NULL AND percent IS NULL
                AND ocr_status IN ('no_han_posts','no_scorable_posts')
            """)
            self.db.execute("""
                UPDATE users SET percent=NULL
                WHERE percent IS NOT NULL AND (ocr_status IS NULL OR ocr_status='incomplete')
            """)

    def close(self):
        self.db.close()

    def add_users(self, members, checkpoint=None):
        with self.db:
            added = self.db.executemany(
                "INSERT OR IGNORE INTO users(user_id, user_link) VALUES(?, ?)",
                [(member["user_id"], member["user_link"]) for member in members],
            ).rowcount
            if checkpoint is not None:
                self.db.execute("""
                    INSERT INTO member_discovery(group_id,cursor,has_next,pages)
                    VALUES(?,?,?,1)
                    ON CONFLICT(group_id) DO UPDATE SET
                    cursor=excluded.cursor,has_next=excluded.has_next,pages=member_discovery.pages+1
                """, checkpoint)
        return added

    def member_checkpoint(self, group_id):
        return self.db.execute("SELECT * FROM member_discovery WHERE group_id=?", (group_id,)).fetchone()

    def users(self, user_id=None):
        if user_id is not None:
            return self.db.execute("SELECT * FROM users WHERE user_id=?", (user_id,)).fetchall()
        return self.db.execute("SELECT * FROM users ORDER BY rowid").fetchall()

    def pending_members(self, after_rowid):
        return self.db.execute("""
            SELECT rowid,* FROM users WHERE rowid>? AND post_number IS NULL ORDER BY rowid LIMIT 128
        """, (after_rowid,)).fetchall()

    def pending_count(self, after_rowid):
        return self.db.execute("""
            SELECT count(*) FROM users WHERE rowid>? AND post_number IS NULL
        """, (after_rowid,)).fetchone()[0]

    def pending_ocr_ids(self):
        return (
            row["user_id"] for row in self.db.execute("""
                SELECT user_id FROM users WHERE post_number IS NOT NULL AND percent IS NULL ORDER BY rowid
            """)
        )

    def export_summaries(self):
        rows = self.db.execute("""
            SELECT user_id,user_link,post_number,percent,ocr_status AS status
            FROM users WHERE ocr_status='completed' AND percent IS NOT NULL ORDER BY rowid
        """)
        return [dict(row) for row in rows]

    def start(self, user_id):
        with self.db:
            self.db.execute(
                """UPDATE users SET crawl_state='incomplete',stop_reason='interrupted',
                    post_number=NULL,ocr_status=NULL,percent=NULL WHERE user_id=?""",
                (user_id,),
            )

    def save_posts(self, user_id, posts):
        if not posts:
            return
        with self.db:
            self.db.executemany("""
                INSERT INTO posts(user_id,post_id,raw,source,contains_han) VALUES(?,?,?,?,?)
                ON CONFLICT(user_id,post_id) DO UPDATE SET
                    raw=excluded.raw, contains_han=excluded.contains_han,
                    score=CASE WHEN posts.source=excluded.source THEN posts.score ELSE NULL END,
                    model=CASE WHEN posts.source=excluded.source THEN posts.model ELSE NULL END,
                    source=excluded.source
            """, [
                (user_id, post["post_id"], json.dumps(post, ensure_ascii=False),
                 source_signature(post), post["contains_han"]) for post in posts
            ])

    def finish(self, user_id, report, budget, seen):
        crawl_state = report["status"]
        with self.db:
            if crawl_state in TERMINAL_CRAWL_STATES:
                obsolete = [
                    (user_id, row["post_id"])
                    for row in self.db.execute("SELECT post_id FROM posts WHERE user_id=?", (user_id,))
                    if row["post_id"] not in seen
                ]
                self.db.executemany("DELETE FROM posts WHERE user_id=? AND post_id=?", obsolete)
            saved, count = self.db.execute("""
                SELECT count(*), coalesce(sum(contains_han),0) FROM posts WHERE user_id=?
            """, (user_id,)).fetchone()
            if crawl_state == "incomplete" and report["hit_scroll_limit"]:
                crawl_state = "capped_complete"
            elif crawl_state == "incomplete" and saved:
                crawl_state = "partial_complete"
            self.db.execute("""
                UPDATE users SET crawl_state=?,post_number=?,hit_scroll_limit=?,stop_reason=?,
                scroll_budget=?,ocr_status=NULL,percent=NULL WHERE user_id=?
            """, (crawl_state, count if crawl_state in FINISHED_CRAWL_STATES else None, report["hit_scroll_limit"],
                  report["stop_reason"], budget if report["hit_scroll_limit"] else 0, user_id))
        return crawl_state

    def han_posts(self, user_id):
        return self.db.execute(
            "SELECT * FROM posts WHERE user_id=? AND contains_han=1 ORDER BY post_id", (user_id,)
        ).fetchall()

    def save_score(self, row, model, score):
        with self.db:
            self.db.execute("""
                UPDATE posts SET model=?,score=? WHERE user_id=? AND post_id=? AND source=?
            """, (model, score, row["user_id"], row["post_id"], row["source"]))

    def save_summary(self, user_id, summary):
        status = summary["status"]
        percent = summary["percent"] if status == "completed" else None
        if status in UNSCORABLE_OCR_STATES:
            percent = 0.0
        with self.db:
            self.db.execute("""
                UPDATE users SET ocr_status=?,percent=? WHERE user_id=? AND post_number IS NOT NULL
            """, (status, percent, user_id))

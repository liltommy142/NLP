"""One SQLite journal per group. Never modify the original YC2 archives."""
import json
import os
import re
import shutil
import sqlite3
import time
from collections import Counter
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory

from teacher import facebook_post_id, group_post_url_parts, should_skip_caption

FIELDS = ("post_id", "url", "caption", "date", "author")


def identity(row, gid, clean=True):
    if not isinstance(row, dict) or set(row) != set(FIELDS):
        raise ValueError("Expected post_id, url, caption, date, author")
    pid = facebook_post_id(row["post_id"])
    if not pid or group_post_url_parts(row["url"]) != (gid, pid):
        raise ValueError("Wrong group or inconsistent post ID")
    if not isinstance(row["caption"], str) or not row["caption"].strip():
        raise ValueError("Missing caption")
    if clean:
        if not isinstance(row["author"], str) or not row["author"].strip():
            raise ValueError("Missing author")
        if not isinstance(row["date"], str) or not re.fullmatch(r"\d{4}/\d{2}/\d{2}", row["date"]):
            raise ValueError("Expected YYYY/MM/DD")
        datetime.strptime(row["date"], "%Y/%m/%d")
    return pid


def encode(row):
    return json.dumps({k: row[k] for k in FIELDS}, ensure_ascii=False)


def checked_lines(path, gid, clean):
    seen = set()
    with path.open(encoding="utf-8-sig") as src:
        for number, line in enumerate(src, 1):
            try:
                row = json.loads(line)
                pid = identity(row, gid, clean)
                if pid in seen:
                    raise ValueError("Duplicate post ID")
            except ValueError as exc:
                raise ValueError(f"{path.name} line {number}: {exc}") from None
            seen.add(pid)
            yield pid, row


class Store:
    def __init__(self, base, gid):
        self.gid = gid
        self.work = base / "new_crawl" / gid
        self.final = base / "final_valid" / gid
        self.raw = base / "legacy_raw" / gid
        for path in (self.work, self.final, self.raw):
            path.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(self.work / "history.db", timeout=3)
        self.db.executescript("""
            PRAGMA journal_mode=WAL;
            PRAGMA synchronous=FULL;
            CREATE TABLE IF NOT EXISTS posts(pid TEXT PRIMARY KEY, body TEXT, source TEXT);
            CREATE TABLE IF NOT EXISTS photos(pid TEXT PRIMARY KEY, host TEXT NOT NULL, width REAL NOT NULL);
            CREATE TABLE IF NOT EXISTS legacy(pid TEXT PRIMARY KEY, body TEXT, state TEXT, retry REAL);
            CREATE INDEX IF NOT EXISTS pending ON legacy(state,retry);
            CREATE TABLE IF NOT EXISTS meta(k TEXT PRIMARY KEY,v TEXT);
            CREATE TABLE IF NOT EXISTS searches(term TEXT, year INTEGER, done INTEGER, retry REAL,
                PRIMARY KEY(term,year));
        """)
        with self.db:
            self.db.execute("INSERT OR IGNORE INTO meta VALUES('group',?)", (gid,))
        if self.get("group") != gid:
            self.db.close()
            raise ValueError("Wrong group database")
        self.metrics = Counter()
        self.ranking = None
        self.count = self.db.execute("SELECT count(*) FROM posts").fetchone()[0]

    def close(self):
        self.db.close()

    def get(self, key, default=""):
        found = self.db.execute("SELECT v FROM meta WHERE k=?", (key,)).fetchone()
        return found[0] if found else default

    def set(self, key, value):
        self.db.execute("INSERT OR REPLACE INTO meta VALUES(?,?)", (key, value))

    def ingest(self, rows, source, goal, cursor=None, completed=None, *, evidence=None):
        """Stop mid-page without advancing past the uncommitted suffix."""
        added = duplicates = recovered = 0
        with self.db:
            for row in rows:
                if goal is not None and self.count + added >= goal:
                    break
                pid = identity(row, self.gid)
                if should_skip_caption(row["caption"]):
                    raise ValueError("Rejected caption cannot enter the archive")
                inserted = self.db.execute("INSERT OR IGNORE INTO posts VALUES(?,?,?)",
                                           (pid, encode(row), source)).rowcount
                if evidence and (photo := evidence.get(pid)):
                    self.db.execute("INSERT OR IGNORE INTO photos VALUES(?,?,?)",
                                    (pid, photo["host"], photo["width"]))
                if not inserted:
                    duplicates += 1
                    continue
                added += 1
                recovered += self.db.execute("UPDATE legacy SET state='clean' WHERE pid=?", (pid,)).rowcount
            else:
                if cursor is not None:
                    self.set("cursor", cursor)
                    self.set("feed_ended", "0" if cursor else "1")
                if completed:
                    self.db.execute("INSERT OR REPLACE INTO searches VALUES(?,?,1,0)", completed)
        self.count += added
        self.metrics.update(added=added, duplicates=duplicates, recovered=recovered, new=added-recovered)
        return added

    def import_v1(self, runs):
        if self.gid != "322453387859386":
            raise ValueError("V1 belongs to group 322453387859386 only")
        raw, clean = runs / "legacy_raw/merged_posts.jsonl", runs / "final_valid/clean.jsonl"
        if not raw.stat().st_size or not clean.stat().st_size:
            raise ValueError("V1 archives must not be empty")
        with TemporaryDirectory(dir=self.raw) as temp:
            snapshot = Path(temp) / raw.name
            shutil.copyfile(raw, snapshot)
            with self.db:
                for pid, row in checked_lines(snapshot, self.gid, False):
                    state = "excluded" if should_skip_caption(row["caption"]) else "pending"
                    try:
                        identity(row, self.gid)
                    except ValueError:
                        state = "excluded"
                    self.db.execute("INSERT OR IGNORE INTO legacy VALUES(?,?,?,0)", (pid, encode(row), state))
                for pid, row in checked_lines(clean, self.gid, True):
                    # Existing validated V1 rows have no stored width. Keep their provenance.
                    self.db.execute("INSERT OR IGNORE INTO posts VALUES(?,?,'v1')", (pid, encode(row)))
                self.db.execute("UPDATE legacy SET state='clean' WHERE pid IN (SELECT pid FROM posts)")
                self.set("imported", "1")
            snapshot.replace(self.raw / raw.name)
        self.count = self.db.execute("SELECT count(*) FROM posts").fetchone()[0]

    def next_url(self):
        row = self.db.execute("SELECT pid,body FROM legacy WHERE state='pending' AND retry<=? "
                              "ORDER BY retry LIMIT 1", (time.time(),)).fetchone()
        if row:
            return row[0], json.loads(row[1])["caption"]

    def defer_url(self, pid):
        with self.db:
            self.db.execute("UPDATE legacy SET retry=? WHERE pid=? AND state='pending'",
                            (time.time()+86400, pid))

    def next_search(self, keywords, oldest):
        blocked = {(word, year) for word, year in self.db.execute(
            "SELECT term,year FROM searches WHERE done OR retry>?", (time.time(),))}
        if not keywords:
            return None
        # Rebuild a bounded sample only when the archive has grown substantially.
        if self.ranking is None or self.count - self.ranking[0] >= 250:
            scores = Counter()
            for query, weight in (("SELECT body FROM legacy WHERE state='pending' LIMIT 2000", 2),
                                  ("SELECT body FROM posts ORDER BY rowid DESC LIMIT 1000", 1)):
                for (body,) in self.db.execute(query):
                    row = json.loads(body)
                    year = int(row["date"][:4])
                    if not oldest <= year <= datetime.now().year:
                        continue
                    chunks = re.findall(r"[一-鿿㐀-䶿]+", row["caption"][:100])
                    terms = {s[i:i+n] for s in chunks for n in (2, 3, 4) for i in range(len(s)-n+1)}
                    for word in sorted(terms):
                        scores[word, year] += weight
            ranked = [pair for pair, hits in scores.most_common(200) if hits >= 5]
            self.ranking = self.count, ranked
        seeds = [(word, year) for year in range(datetime.now().year, oldest-1, -1) for word in keywords]
        ranked = self.ranking[1]
        # Periodically try configured seeds to avoid concentrating on one corpus.
        choices = seeds + ranked if len(blocked) % 4 == 3 else ranked + seeds
        return next((p for p in choices if p not in blocked), None)

    def defer_search(self, pair):
        with self.db:
            self.db.execute("INSERT OR IGNORE INTO searches VALUES(?,?,0,0)", pair)
            self.db.execute("UPDATE searches SET retry=? WHERE term=? AND year=? AND NOT done",
                            (time.time()+1800, *pair))

    def status(self):
        sources = dict(self.db.execute("SELECT source,count(*) FROM posts GROUP BY source"))
        states = dict(self.db.execute("SELECT state,count(*) FROM legacy GROUP BY state"))
        return dict(group=self.gid, complete_posts=sum(sources.values()), sources=sources,
                    notclean=states.get("pending", 0)+states.get("excluded", 0),
                    pending=states.get("pending", 0), excluded=states.get("excluded", 0),
                    feed_checkpoint=bool(self.get("cursor")), feed_ended=self.get("feed_ended") == "1",
                    with_photo_evidence=self.db.execute("SELECT count(*) FROM photos").fetchone()[0])

    def validate(self):
        count = 0
        for pid, body in self.db.execute("SELECT pid,body FROM posts"):
            row = json.loads(body)
            if identity(row, self.gid) != pid or should_skip_caption(row["caption"]):
                raise ValueError(f"Invalid clean post {pid}")
            count += 1
        return {"group": self.gid, "complete_posts": count, "valid": True}

    def publish(self, pair=False):
        self.validate()
        stats = self.status()
        with TemporaryDirectory(dir=self.final) as tmp:
            stage = Path(tmp) / "files"
            stage.mkdir()
            def write(name, query, expected, clean):
                path = stage / name
                with path.open("w", encoding="utf-8", newline="\n") as stream:
                    for (body,) in self.db.execute(query):
                        stream.write(body + "\n")
                    stream.flush()
                    os.fsync(stream.fileno())
                ids = {pid for pid, _ in checked_lines(path, self.gid, clean)}
                if len(ids) != expected:
                    raise ValueError("Export count mismatch")
                return ids
            clean = write("clean.jsonl", "SELECT body FROM posts ORDER BY rowid", stats["complete_posts"], True)
            if pair:
                other = write("merged_posts_notclean.jsonl", "SELECT body FROM legacy WHERE state!='clean'",
                              stats["notclean"], False)
                if clean & other:
                    raise ValueError("Overlapping exports")
                (stage / "clean.jsonl").rename(stage / "merged_posts_clean.jsonl")
                dest = self.final / datetime.now().strftime("drive_%Y%m%d_%H%M%S_%f")
                stage.rename(dest)
                return dest
            report = stage / "merged_validation.json"
            report.write_text(json.dumps(stats, indent=2), encoding="utf-8")
            for file in (stage / "clean.jsonl", report):
                file.replace(self.final / file.name)
            return self.final

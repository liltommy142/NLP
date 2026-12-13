"""Durable JSONL records and page-boundary checkpoints for YC2."""

import base64
import binascii
import json
import os
import re
from collections import Counter
from urllib.parse import urlsplit


def group_post_url_parts(url):
    if not isinstance(url, str):
        return None
    try:
        parts = urlsplit(url)
    except ValueError:
        return None
    if parts.scheme != "https" or parts.netloc.lower() not in {
        "www.facebook.com", "facebook.com", "m.facebook.com", "mbasic.facebook.com",
    }:
        return None
    match = re.fullmatch(r"/groups/([0-9]+)/(?:posts|permalink)/([0-9]+)/?", parts.path)
    return match.groups() if match else None


def facebook_post_id(value):
    if not isinstance(value, str):
        return None
    if re.fullmatch(r"[0-9]+", value):
        return value
    try:
        decoded = base64.b64decode(value + "=" * (-len(value) % 4), validate=True).decode("ascii")
    except (binascii.Error, UnicodeError, ValueError):
        return None
    match = re.fullmatch(r"(?:Post:|S:[^:]+:VK:)([0-9]+)", decoded)
    return match[1] if match else None


def history_post_files(history):
    paths = set(history.glob("yc2_*/posts.jsonl"))
    paths.update(history.glob("yc2_search_pilot_*/trial_*.jsonl"))
    for shards in history.glob("yc2_*/shards"):
        paths.update(shards.rglob("posts.jsonl"))
    return paths


def load_known_ids(history, output, group_id):
    paths = history_post_files(history)
    paths.update(output.glob("shards/*/posts.jsonl"))
    ids = set()
    for path in paths:
        with path.open("rb") as source:
            for line in source:
                if not line.endswith(b"\n"):
                    break
                row = json.loads(line)
                pid = facebook_post_id(row["post_id"])
                if pid and group_post_url_parts(row["url"]) == (group_id, pid):
                    ids.add(pid)
    return ids


class Progress:
    def __init__(self, output, group_url, dry_run=False):
        self.output = output
        self.checkpoint = output.with_name("yc2_checkpoint.json")
        self.group_url = group_url
        self.group_id = urlsplit(group_url).path.strip("/").split("/")[-1]
        self.dry_run = dry_run
        self.ids = set()
        self.known_ids = set()
        self.counts = Counter()
        self.stop_reason = None
        self.load_records()

    def load_records(self):
        if not self.output.exists():
            return
        with self.output.open("rb" if self.dry_run else "r+b") as source:
            while line := source.readline():
                complete = line.endswith(b"\n")
                if not complete:
                    # A newline commits a record. Replay any interrupted append.
                    if not self.dry_run:
                        source.truncate(source.tell() - len(line))
                        source.flush()
                        os.fsync(source.fileno())
                    break
                row = json.loads(line.decode("utf-8-sig"))
                pid = facebook_post_id(row["post_id"])
                if not pid or group_post_url_parts(row.get("url")) != (self.group_id, pid):
                    raise ValueError(f"Invalid post ID or URL in {self.output}: {row['post_id']!r}")
                if pid in self.ids:
                    raise ValueError(f"Duplicate canonical post ID in {self.output}: {pid}")
                self.ids.add(pid)

    @property
    def total(self):
        return len(self.ids)

    def load_cursor(self):
        if self.dry_run or not self.checkpoint.exists():
            return None
        try:
            saved = json.loads(self.checkpoint.read_text(encoding="utf-8"))
        except (UnicodeError, ValueError):
            return None
        if (isinstance(saved, dict) and saved.get("group_url") == self.group_url
                and type(saved.get("total")) is int and 0 <= saved["total"] <= self.total
                and isinstance(saved.get("cursor"), str)):
            return saved["cursor"]
        return None

    def save_cursor(self, cursor):
        if self.dry_run:
            return
        temporary = self.checkpoint.with_suffix(".tmp")
        with temporary.open("w", encoding="utf-8") as out:
            json.dump({"group_url": self.group_url, "cursor": cursor, "total": self.total}, out)
            out.flush()
            os.fsync(out.fileno())
        temporary.replace(self.checkpoint)

    def append(self, pid, url, caption, *, author=None, date=None):
        if not self.dry_run:
            row = {"post_id": pid, "url": url, "caption": caption, "date": date, "author": author}
            line = (json.dumps(row, ensure_ascii=False) + "\n").encode("utf-8")
            with self.output.open("ab", buffering=0) as out:
                if out.write(line) != len(line):
                    raise OSError(f"Incomplete write to {self.output}")
                os.fsync(out.fileno())
        self.ids.add(pid)

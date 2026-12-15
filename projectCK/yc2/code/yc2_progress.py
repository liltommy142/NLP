"""Durable JSONL records and page-boundary checkpoints for YC2."""

import base64
import binascii
import json
import os
import re
import time
from email.utils import parsedate_to_datetime
from collections import Counter
from datetime import date
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.parse import urlsplit


# Five-field legacy rows have no proof of a photo. Keep data and cursors separate.
PHOTO_RUNS = Path(".runs") / "photos"
CLEAN_NAME = "clean.jsonl"


def clean_path(runs):
    """Read the pre-upgrade photo archive until the first locked publish."""
    clean = runs / CLEAN_NAME
    previous = runs / "merged_posts.jsonl"
    return previous if not clean.exists() and previous.is_file() else clean


def shared_limits(folder):
    """Both generations of the crawler use the original .runs rate-limit file."""
    if folder.name == "photos" and folder.parent.name == ".runs":
        return folder.parent
    return folder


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


def valid_date(value):
    if not isinstance(value, str) or not re.fullmatch(r"[0-9]{4}/[0-9]{2}/[0-9]{2}", value):
        return False
    try:
        date.fromisoformat(value.replace("/", "-"))
    except ValueError:
        return False
    return True


def complete_metadata(author, date_value):
    return isinstance(author, str) and bool(author.strip()) and valid_date(date_value)


def complete_post(caption, author, date_value):
    return isinstance(caption, str) and bool(caption.strip()) and complete_metadata(author, date_value)


def save_session_cookies(path, cookies):
    facebook = [cookie for cookie in cookies
                if cookie["domain"].lstrip(".") == "facebook.com"
                or cookie["domain"].endswith(".facebook.com")]
    if not {"c_user", "xs"} <= {cookie["name"] for cookie in facebook if cookie["value"]}:
        raise ValueError("No authenticated Facebook session; existing cookies were kept")
    temporary = None
    try:
        with NamedTemporaryFile("w", encoding="utf-8", dir=path.parent, delete=False) as output:
            temporary = Path(output.name)
            json.dump(facebook, output)
            output.flush()
            os.fsync(output.fileno())
        temporary.replace(path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def history_post_files(history):
    paths = set(history.glob("yc2_*/posts.jsonl"))
    paths.update(history.glob("yc2_search_pilot_*/trial_*.jsonl"))
    for shards in history.glob("yc2_*/shards"):
        paths.update(shards.rglob("posts.jsonl"))
    return paths


def committed_lines(stream):
    """Read a snapshot without modifying a potentially active writer's file."""
    for line in stream:
        if not line.endswith(b"\n"):
            try:
                json.loads(line)
            except (UnicodeError, ValueError):
                return
        yield line.decode("utf-8-sig")


def load_known_ids(history, output, group_id, *, complete_only=False):
    paths = history_post_files(history)
    if history.parts[-2:] == PHOTO_RUNS.parts and clean_path(history).is_file():
        paths.add(clean_path(history))
    paths.update(output.glob("shards/*/posts.jsonl"))
    ids = set()
    for path in paths:
        with path.open("rb") as source:
            for line in committed_lines(source):
                row = json.loads(line)
                pid = facebook_post_id(row["post_id"])
                if (pid and group_post_url_parts(row["url"]) == (group_id, pid)
                        and (not complete_only or complete_post(row.get("caption"), row.get("author"), row.get("date")))):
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
        self.complete_total = 0
        self.counts = Counter()
        self.stop_reason = None
        self.load_records()

    def load_records(self):
        if not self.output.exists():
            return
        with self.output.open("rb" if self.dry_run else "r+b") as source:
            while line := source.readline():
                try:
                    row = json.loads(line.decode("utf-8-sig"))
                except (ValueError, UnicodeError):
                    if line.endswith(b"\n"):
                        raise ValueError(f"Invalid JSON in {self.output} at line {self.total + 1}") from None
                    if not self.dry_run:
                        # Only the writer holding this run's lock may repair a torn append.
                        with NamedTemporaryFile("wb", dir=self.output.parent, prefix="torn-", suffix=".bak",
                                                delete=False) as backup:
                            backup.write(line)
                            backup.flush()
                            os.fsync(backup.fileno())
                        source.truncate(source.tell() - len(line))
                        source.flush()
                        os.fsync(source.fileno())
                        print(f"Recovered {self.output}. Interrupted tail saved to {backup.name}", flush=True)
                    break
                if not line.endswith(b"\n") and not self.dry_run:
                    source.seek(0, os.SEEK_END)
                    source.write(b"\n")
                    source.flush()
                    os.fsync(source.fileno())
                pid = facebook_post_id(row["post_id"])
                if not pid or group_post_url_parts(row.get("url")) != (self.group_id, pid):
                    raise ValueError(f"Invalid post ID or URL in {self.output}: {row['post_id']!r}")
                if pid in self.ids:
                    raise ValueError(f"Duplicate canonical post ID in {self.output}: {pid}")
                self.ids.add(pid)
                self.complete_total += complete_post(row.get("caption"), row.get("author"), row.get("date"))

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
        self.complete_total += complete_post(caption, author, date)


def accept_post(progress, seen, pid, url, caption, *, author, date):
    """Serialize ID admission and the durable append across independent collectors."""
    if hasattr(seen, "commit_post"):
        return seen.commit_post(progress, pid, url, caption, author=author, date=date)
    progress.append(pid, url, caption, author=author, date=date)
    if seen is not None:
        seen.add(pid)
    return True


def is_rate_error(payload):
    return isinstance(payload, dict) and any(
        isinstance(error, dict) and str(error.get("code")) == "1675004"
        for error in (payload.get("errors") or [])
    )


def respect_retry_after(folder, response):
    """Share server-provided cooldowns between basic and keyword runs."""
    header = getattr(response, "headers", {}).get("retry-after")
    if not header:
        return
    try:
        until = time.time() + int(header) if header.isdecimal() else parsedate_to_datetime(header).timestamp()
    except (ValueError, TypeError, OverflowError):
        return
    save_cooldown(folder, until)


def cooldown_until(folder):
    path = shared_limits(folder) / "facebook_retry_after.txt"
    return float(path.read_text()) if path.exists() else 0.0


def save_cooldown(folder, until):
    folder.mkdir(parents=True, exist_ok=True)
    path = shared_limits(folder) / "facebook_retry_after.txt"
    if cooldown_until(folder) < until:
        with NamedTemporaryFile("w", dir=folder, delete=False) as out:
            out.write(str(until))
        Path(out.name).replace(path)


def check_cooldown(folder):
    seconds = cooldown_until(folder) - time.time()
    if seconds > 0:
        raise SystemExit(f"Facebook cooldown active. Wait at least {int(seconds) + 1}s before resuming.")

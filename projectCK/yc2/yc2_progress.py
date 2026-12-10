"""Durable JSONL records and page-boundary checkpoints for YC2."""

import json
import os


class Progress:
    def __init__(self, output, group_url, dry_run=False):
        self.output = output
        self.checkpoint = output.with_name("yc2_checkpoint.json")
        self.group_url = group_url
        self.dry_run = dry_run
        self.ids = set()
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
                pid = row["post_id"]
                if not isinstance(pid, str) or not pid or pid in self.ids:
                    raise ValueError(f"Invalid or duplicate post_id in {self.output}: {pid!r}")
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

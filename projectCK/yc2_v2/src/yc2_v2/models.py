from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


FIELDS = ("post_id", "url", "caption", "date", "author")


@dataclass(frozen=True, slots=True)
class Post:
    post_id: str
    url: str
    caption: str
    date: str
    author: str
    # Local evidence only. Keep signed CDN URLs and internal fields out of JSONL.
    photo_width: int | None = None
    photo_format: str | None = None

    def as_dict(self) -> dict[str, str]:
        return {name: getattr(self, name) for name in FIELDS}


@dataclass(frozen=True, slots=True)
class Rejection:
    post_id: str | None
    reason: str
    detail: str = ""


@dataclass(frozen=True, slots=True)
class ParsedPage:
    posts: tuple[Post, ...]
    rejections: tuple[Rejection, ...]
    next_cursor: str | None
    ended: bool
    complete: bool


@dataclass(frozen=True, slots=True)
class CommitResult:
    inserted: int
    duplicates: int
    rejected: int
    recovered: int = 0
    legacy_matches: int = 0
    photo_backfilled: int = 0

    @property
    def new_posts(self) -> int:
        return self.inserted - self.recovered


@dataclass(frozen=True, slots=True)
class CrawlPlan:
    session_id: int
    start_count: int
    goal: int
    max_pages: int
    max_minutes: int
    stream: str = "feed"

    def __post_init__(self) -> None:
        if self.stream not in ("feed", "feed_chronological"):
            raise ValueError("Unknown feed stream")


class SessionState(StrEnum):
    RUNNING = "running"
    COMPLETED = "completed"
    STOPPED = "stopped"
    PAUSED = "paused"
    FAILED = "failed"

"""Comparable discovery counters. URL verification never adds unseen IDs."""

from __future__ import annotations

import json
import sys
from collections.abc import Mapping
from dataclasses import asdict, dataclass
from math import ceil

from .storage import Store


def _windows_rss_bytes() -> int | None:
    import ctypes
    from ctypes import wintypes

    class ProcessMemoryCounters(ctypes.Structure):
        _fields_ = [
            ("cb", wintypes.DWORD),
            ("PageFaultCount", wintypes.DWORD),
            ("PeakWorkingSetSize", ctypes.c_size_t),
            ("WorkingSetSize", ctypes.c_size_t),
            ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
            ("QuotaPagedPoolUsage", ctypes.c_size_t),
            ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
            ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
            ("PagefileUsage", ctypes.c_size_t),
            ("PeakPagefileUsage", ctypes.c_size_t),
        ]

    kernel = ctypes.windll.kernel32
    kernel.GetCurrentProcess.restype = wintypes.HANDLE
    process = wintypes.HANDLE(kernel.GetCurrentProcess())
    counters = ProcessMemoryCounters()
    counters.cb = ctypes.sizeof(counters)
    if kernel.K32GetProcessMemoryInfo(process, ctypes.byref(counters), counters.cb):
        return counters.WorkingSetSize
    return None


def process_rss_mib() -> float | None:
    """Current resident memory of the Python process, excluding browser processes."""
    try:
        if sys.platform == "win32":
            size = _windows_rss_bytes()
            return round(size / 1024**2, 1) if size is not None else None
        if sys.platform == "linux":
            with open("/proc/self/status", encoding="ascii", errors="replace") as status:
                for line in status:
                    if line.startswith("VmRSS:"):
                        return round(int(line.split()[1]) / 1024, 1)
    except Exception:
        # Optional diagnostics must never interrupt the workers after a commit.
        return None
    return None


@dataclass
class BatchMetrics:
    """Combine completed batches using wall time shared by the two workers."""

    seconds: float = 0.0
    new_posts: int = 0
    inserted: int = 0

    def record(self, stats: Mapping[str, int | float], elapsed: float, total: int,
               goal: int) -> dict[str, int | float | None]:
        new = int(stats.get("new_posts", 0))
        inserted = new + int(stats.get("recovered", 0))
        self.new_posts += new
        self.inserted += inserted
        self.seconds += elapsed

        def per_hour(count: int) -> float | None:
            return round(3600 * count / self.seconds, 1) if self.seconds > 0 else None

        def feed_percent(key: str) -> float | None:
            observed = stats.get("feed_total", 0)
            return round(100 * stats.get(key, 0) / observed, 2) if observed else None

        eta = None
        if total >= goal:
            eta = 0
        elif self.inserted and self.seconds > 0:
            eta = ceil((goal - total) * self.seconds / self.inserted)
        return {
            "batch_seconds": round(elapsed, 2),
            "batch_inserted": inserted,
            "session_seconds": round(self.seconds, 2),
            "session_new_posts": self.new_posts,
            "session_inserted": self.inserted,
            "new_posts_per_hour": per_hour(self.new_posts),
            "inserted_per_hour": per_hour(self.inserted),
            "eta_seconds": eta,
            "feed_duplicate_percent": feed_percent("feed_duplicates"),
            "feed_rejected_percent": feed_percent("feed_rejected"),
            "feed_inserted_percent": feed_percent("feed_inserted"),
            "graphql_mean_ms": (round(stats["graphql_total_ms"] / stats["graphql_samples"], 2)
                                if stats.get("graphql_samples") else None),
            "process_rss_mib": process_rss_mib(),
        }


@dataclass
class Discovery:
    new_posts: int = 0
    known_ids: int = 0
    recovered: int = 0
    photo_backfilled: int = 0
    seconds: float = 0.0

    def report(self) -> dict:
        accepted = self.new_posts + self.known_ids
        return {
            **asdict(self),
            "seconds": round(self.seconds, 2),
            "new_posts_per_hour": round(3600 * self.new_posts / self.seconds, 1) if self.seconds else None,
            "known_percent": round(100 * self.known_ids / accepted, 2) if accepted else None,
        }

    def record(self, store: Store, logger, stream: str, elapsed: float) -> None:
        self.seconds = elapsed
        store.event("info", "discovery", stream, **asdict(self))
        logger.info("discovery sample", extra={"fields": {"stream": stream, **self.report()}})


def discovery_stats(store: Store) -> dict:
    """Use totals, not an average of rates over batches of different lengths."""
    totals = {}
    for stream, raw in store.db.execute("SELECT message,data FROM events WHERE kind='discovery'"):
        fields = json.loads(raw)
        total = totals.setdefault(stream, Discovery())
        total.new_posts += fields["new_posts"]
        total.known_ids += fields["known_ids"]
        total.recovered += fields["recovered"]
        total.photo_backfilled += fields.get("photo_backfilled", 0)
        total.seconds += fields["seconds"]
    return {stream: total.report() for stream, total in totals.items()}

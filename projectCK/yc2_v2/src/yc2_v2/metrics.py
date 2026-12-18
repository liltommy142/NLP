"""Comparable discovery counters. URL verification never adds unseen IDs."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass

from .storage import Store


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

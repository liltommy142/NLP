"""Rebuild the per-year queue and performance report from durable YC2 checkpoints."""

import argparse
import csv
import json
import sqlite3
from contextlib import closing
from pathlib import Path


def refresh(output):
    fields = ("keyword", "year", "status", "attempts", "posts", "seconds", "posts_per_hour",
              "stories", "duplicates", "empty_caption", "too_few_han", "blacklist", "no_photo_evidence",
              "invalid_identity", "missing_author",
              "missing_date", "wrong_year", "retry_after")
    rows = []
    for path in output.glob("shards/*/*/checkpoint.json"):
        state = json.loads(path.read_text(encoding="utf-8"))
        if not state.get("keyword") or not state.get("year"):
            continue
        seconds = state.get("seconds", 0)
        posts = state.get("posts", 0)
        counts = state.get("counts", {})
        status = state.get("deferred_reason") or state.get("status", "pending")
        if status == "merged" and not state.get("verified_end"):
            status = "pending"
        rows.append((state["keyword"], state["year"], status, state.get("attempts", 0), posts,
                     seconds, round(3600 * state.get("measured_posts", 0) / seconds, 2) if seconds else None,
                     *(counts.get(name, 0) for name in fields[7:-1]), state.get("retry_after")))
    # Rebuildable index. The per-year checkpoint always wins after a crash.
    with closing(sqlite3.connect(output / "jobs.sqlite3")) as db, db:
        db.execute("BEGIN IMMEDIATE")
        db.execute("DROP TABLE IF EXISTS jobs")
        db.execute(f"CREATE TABLE jobs ({','.join(fields)}, PRIMARY KEY(keyword, year))")
        db.executemany(f"INSERT INTO jobs VALUES ({','.join('?' for _ in fields)})", rows)
        report = output / "keyword_stats.csv"
        tmp = report.with_suffix(".csv.tmp")
        with tmp.open("w", encoding="utf-8-sig", newline="") as stream:
            writer = csv.writer(stream)
            writer.writerow(fields)
            writer.writerows(db.execute("SELECT * FROM jobs ORDER BY posts DESC, keyword, year DESC"))
        tmp.replace(report)
    return len(rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="one keyword cycle directory")
    args = parser.parse_args()
    if not (args.output / "shards").is_dir():
        parser.error("expected a run directory containing shards")
    print(f"Indexed {refresh(args.output)} keyword-year checkpoints into {args.output}")

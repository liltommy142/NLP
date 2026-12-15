"""Read-only comparison of old YC2 captions and IDs observed by the photo crawler."""

import json
from collections import Counter
from pathlib import Path

from merge_runs import GROUP_ID, ROOT
from validate_yc2 import validate
from yc2_filter import caption_issue
from yc2_progress import PHOTO_RUNS, clean_path, complete_metadata, facebook_post_id


def records(path):
    report = validate(path, GROUP_ID)
    if report["errors"]:
        raise ValueError(f"Invalid merged data in {path}: {report['errors']}")
    with path.open(encoding="utf-8-sig") as source:
        for line in source:
            yield json.loads(line)


def classified(root, *, photos=None):
    runs = root / PHOTO_RUNS
    photos = photos or clean_path(runs)
    old = runs.parent / "merged_posts.jsonl"
    verified = set()
    if photos.is_file():
        verified = {facebook_post_id(row["post_id"]) for row in records(photos)
                    if complete_metadata(row["author"], row["date"]) and not caption_issue(row["caption"])}
    for row in records(old):
        pid = facebook_post_id(row["post_id"])
        if pid in verified:
            status = "seen_with_photo"
        elif issue := caption_issue(row["caption"]):
            status = issue
        elif not complete_metadata(row["author"], row["date"]):
            status = "incomplete_metadata"
        else:
            status = "pending_photo_check"
        yield pid, row, status


def audit(root):
    counts = Counter(legacy_posts=0, seen_with_photo=0, too_few_han=0, blacklist=0,
                     incomplete_metadata=0, pending_photo_check=0)
    for _, _, status in classified(root):
        counts["legacy_posts"] += 1
        counts[status] += 1
    return counts


if __name__ == "__main__":
    try:
        print(json.dumps(audit(ROOT), indent=2))
    except (OSError, ValueError) as error:
        raise SystemExit(str(error)) from None

"""Validate and merge the saved YC2 runs without starting the crawler."""

import argparse
import json
import sqlite3
from contextlib import closing
from pathlib import Path
from tempfile import NamedTemporaryFile

from validate_yc2 import validate, validate_lines
from yc2_filter import caption_issue
from yc2_progress import PHOTO_RUNS, committed_lines, facebook_post_id, history_post_files


ROOT = Path(__file__).resolve().parents[1]
GROUP_ID = "322453387859386"


def merge_history(sources, output, *, preserve=None):
    rows = {}
    input_rows = 0
    for source in sources:
        with source.open("rb") as stream:
            lines = list(committed_lines(stream))
        report = validate_lines(lines, GROUP_ID)
        if report["errors"].keys() - {"duplicate_post"}:
            raise ValueError(f"Invalid history file: {source}: {report['examples']}")
        for line in lines:
            row = json.loads(line)
            input_rows += 1
            pid = facebook_post_id(row["post_id"])
            previous = rows.get(pid)
            metadata_count = sum(row[field] is not None for field in ("author", "date"))
            if previous is None or metadata_count > previous[0]:
                rows[pid] = (metadata_count, row)

    if preserve is not None:
        if any(pid not in rows or rows[pid][0] < 2 for pid in preserve):
            raise ValueError("Photo source runs are missing complete records. Existing archive kept.")
        if any(count < 2 or caption_issue(row["caption"]) for count, row in rows.values()):
            raise ValueError("Invalid caption or metadata in photo sources. Existing archive kept.")
    temporary = None
    try:
        with NamedTemporaryFile("w", encoding="utf-8", newline="\n", dir=output.parent, delete=False) as stream:
            temporary = Path(stream.name)
            for _, row in rows.values():
                stream.write(json.dumps(row, ensure_ascii=False) + "\n")
        report = validate(temporary, GROUP_ID)
        if report["errors"] or report["rows"] != report["unique_posts"]:
            raise ValueError(f"Merged file failed validation: {report['errors']}")
        temporary.replace(output)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
    return {
        **report,
        "source_files": len(sources),
        "source_rows": input_rows,
        "duplicates_removed": input_rows - report["unique_posts"],
    }


def publish(runs, *, preserve=None):
    output = runs / "merged_posts.jsonl"
    validation = runs / "merged_validation.json"
    with closing(sqlite3.connect(runs / "merge_writer.sqlite3", timeout=0)) as lock:
        lock.execute("BEGIN IMMEDIATE")
        sources = sorted(history_post_files(runs))
        if not sources:
            raise ValueError(f"No YC2 JSONL files found in {runs}")
        report = merge_history(sources, output, preserve=preserve)
        temporary = validation.with_suffix(".tmp")
        temporary.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        temporary.replace(validation)
        return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runs", type=Path, default=ROOT / PHOTO_RUNS, help="directory containing saved YC2 runs")
    args = parser.parse_args()
    runs = args.runs.resolve()
    try:
        report = publish(runs)
    except (OSError, ValueError, sqlite3.Error) as error:
        parser.exit(1, f"{error}\n")
    print(json.dumps(report, indent=2))
    print(f"Merged data: {runs / 'merged_posts.jsonl'}\nValidation: {runs / 'merged_validation.json'}")


if __name__ == "__main__":
    main()

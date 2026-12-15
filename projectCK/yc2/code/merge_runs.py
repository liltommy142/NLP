"""Validate and merge the saved YC2 runs without starting the crawler."""

import argparse
import json
import os
import sqlite3
from contextlib import closing
from pathlib import Path
from tempfile import NamedTemporaryFile

from validate_yc2 import validate, validate_lines
from yc2_filter import caption_issue
from yc2_progress import CLEAN_NAME, PHOTO_RUNS, clean_path, committed_lines, facebook_post_id, history_post_files


ROOT = Path(__file__).resolve().parents[1]
GROUP_ID = "322453387859386"


def merge_history(sources, output, *, preserve=None, cumulative=False):
    # In clean mode the archive is authoritative, including rows whose original
    # session files are no longer present. Never treat a torn archive as a shard.
    rows = {}
    archive_report = None
    if cumulative and output.is_file():
        with output.open(encoding="utf-8-sig") as stream:
            lines = list(stream)
        archive_report = validate_lines(lines, GROUP_ID)
        if archive_report["errors"] or archive_report["complete_posts"] != archive_report["rows"]:
            raise ValueError(f"Invalid clean archive: {output}. Existing archive kept.")
        for line in lines:
            row = json.loads(line)
            rows[facebook_post_id(row["post_id"])] = (2, row)
        del lines
    previous_count = len(rows)
    source_ids = set()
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
            source_ids.add(pid)
            previous = rows.get(pid)
            metadata_count = sum(row[field] is not None for field in ("author", "date"))
            if previous is None or metadata_count > previous[0]:
                rows[pid] = (metadata_count, row)

    if cumulative or preserve is not None:
        if preserve is not None and not preserve.issubset(rows):
            raise ValueError("Missing committed posts. Existing archive kept.")
        if any(count < 2 or caption_issue(row["caption"]) for count, row in rows.values()):
            raise ValueError("Invalid caption or metadata in photo sources. Existing archive kept.")
    added = len(rows) - previous_count
    if archive_report is None or added:
        report = write_archive(output, rows)
    else:
        # Every source record was already known. Do not replace the user's file.
        report = archive_report
    return {
        **report,
        "source_files": len(sources),
        "source_rows": input_rows,
        "duplicates_removed": input_rows - len(source_ids),
        **({"previous_posts": previous_count, "added_posts": added,
            "already_clean": len(source_ids) - added} if cumulative else {}),
    }


def write_archive(output, rows):
    temporary = None
    try:
        with NamedTemporaryFile("w", encoding="utf-8", newline="\n", dir=output.parent, delete=False) as stream:
            temporary = Path(stream.name)
            for _, row in rows.values():
                stream.write(json.dumps(row, ensure_ascii=False) + "\n")
            stream.flush()
            os.fsync(stream.fileno())
        report = validate(temporary, GROUP_ID)
        if report["errors"] or report["rows"] != report["unique_posts"]:
            raise ValueError(f"Merged file failed validation: {report['errors']}")
        temporary.replace(output)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
    return report


def publish(runs, *, preserve=None):
    cumulative = runs.parts[-2:] == PHOTO_RUNS.parts
    validation = runs / "merged_validation.json"
    with closing(sqlite3.connect(runs / "merge_writer.sqlite3", timeout=0)) as lock:
        lock.execute("BEGIN IMMEDIATE")
        sources = sorted(history_post_files(runs))
        output = runs / "merged_posts.jsonl"
        if cumulative:
            clean = runs / CLEAN_NAME
            if output.exists() and clean.exists():
                raise ValueError(f"Both {output} and {clean} exist. Resolve the two archives before merging.")
            output = clean_path(runs)
        elif not sources:
            raise ValueError(f"No YC2 JSONL files found in {runs}")
        report = merge_history(sources, output, preserve=preserve, cumulative=cumulative)
        # Upgrade the validated photo-only file once, inside the writer lock.
        # The raw sibling .runs/merged_posts.jsonl is never a clean source.
        if cumulative and output.name != CLEAN_NAME:
            output.rename(runs / CLEAN_NAME)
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
    output = clean_path(runs) if runs.parts[-2:] == PHOTO_RUNS.parts else runs / "merged_posts.jsonl"
    print(f"Merged data: {output}\nValidation: {runs / 'merged_validation.json'}")


if __name__ == "__main__":
    main()

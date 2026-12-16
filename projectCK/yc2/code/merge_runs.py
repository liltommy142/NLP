"""Offline YC2 commands for migration, validation, legacy audit and publication."""

import argparse
import json
import os
import shutil
import sqlite3
from collections import Counter
from contextlib import closing
from datetime import datetime
from pathlib import Path
from tempfile import NamedTemporaryFile, TemporaryDirectory

from core.layout import (PHOTO_RUNS, check_layout, clean_path, ensure_layout, legacy_path, migrate,
                         migration_plan, report_path)
from core.yc2_filter import caption_issue
from core.yc2_progress import (committed_lines, complete_metadata, facebook_post_id, group_post_url_parts,
                               history_post_files, valid_date)


ROOT = Path(__file__).resolve().parents[1]
GROUP_ID = "322453387859386"


FIELDS = {"post_id", "url", "caption", "date", "author"}


def validate(path, group_id):
    with path.open(encoding="utf-8-sig") as source:
        return validate_lines(source, group_id)


def validate_lines(lines, group_id):
    counts = dict.fromkeys(("rows", "unique_posts", "complete_posts", "missing_author", "missing_date"), 0)
    errors = Counter()
    examples = []
    ids = set()
    for number, line in enumerate(lines, 1):
        counts["rows"] += 1
        try:
            row = json.loads(line)
        except ValueError:
            row = None
        issues = []
        if not isinstance(row, dict) or row.keys() != FIELDS:
            issues.append("invalid_fields_or_json")
        else:
            pid = facebook_post_id(row["post_id"])
            if pid is None or group_post_url_parts(row["url"]) != (group_id, pid):
                issues.append("invalid_identity")
            elif pid in ids:
                issues.append("duplicate_post")
            else:
                ids.add(pid)

            if not isinstance(row["caption"], str) or not row["caption"].strip():
                issues.append("empty_or_invalid_caption")
            if row["date"] is None:
                counts["missing_date"] += 1
            elif not valid_date(row["date"]):
                issues.append("invalid_date")
            if row["author"] is None:
                counts["missing_author"] += 1
            elif not isinstance(row["author"], str) or not row["author"].strip():
                issues.append("invalid_author")
            if not issues and row["date"] is not None and row["author"] is not None:
                counts["complete_posts"] += 1
        errors.update(issues)
        if issues and len(examples) < 20:
            examples.append({"line": number, "errors": issues})

    counts["unique_posts"] = len(ids)
    return {**counts, "errors": dict(errors), "examples": examples}


def records(path):
    report = validate(path, GROUP_ID)
    if report["errors"]:
        raise ValueError(f"Invalid merged data in {path}: {report['errors']}")
    with path.open(encoding="utf-8-sig") as source:
        for line in source:
            yield json.loads(line)


def classified(root, *, photos=None):
    runs = root / PHOTO_RUNS
    check_layout(runs)
    photos = photos or clean_path(runs)
    old = legacy_path(runs)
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
    ensure_layout(runs)
    output = clean_path(runs)
    validation = report_path(runs)
    with closing(sqlite3.connect(runs / "merge_writer.sqlite3", timeout=0)) as lock:
        lock.execute("BEGIN IMMEDIATE")
        sources = sorted(history_post_files(runs))
        report = merge_history(sources, output, preserve=preserve, cumulative=True)
        temporary = validation.with_suffix(".tmp")
        temporary.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        temporary.replace(validation)
        return report


def validate_archive(path, is_clean):
    if is_clean:
        # A clean file must also satisfy the caption and complete metadata rules.
        merge_history([], path, cumulative=True)
    elif validate(path, GROUP_ID)["errors"]:
        raise ValueError(f"Invalid legacy data. Check {path} before moving files.")


def export_pair(runs):
    """Export a snapshot of clean and its legacy complement without editing either source."""
    check_layout(runs)
    clean = clean_path(runs)
    raw = legacy_path(runs)
    for path in (clean, raw):
        if not path.is_file() or path.is_symlink() or not path.stat().st_size:
            raise ValueError(f"Expected a nonempty local archive: {path}")
    destination = clean.parent / datetime.now().strftime("drive_%Y%m%d_%H%M%S_%f")
    with TemporaryDirectory(dir=clean.parent, prefix=".export-") as temp:
        stage = Path(temp) / "pair"
        stage.mkdir()
        snapshot = stage / "merged_posts_clean.jsonl"
        remaining = stage / "merged_posts_notclean.jsonl"
        # W4 can replace clean.jsonl during an export. Classify only against our copy.
        shutil.copyfile(clean, snapshot)
        report = merge_history([], snapshot, cumulative=True)
        if not report["complete_posts"]:
            raise ValueError("No clean posts to export.")
        counts = Counter()
        with remaining.open("w", encoding="utf-8", newline="\n") as stream:
            for _, row, status in classified(runs.parent.parent, photos=snapshot):
                counts[status] += 1
                if status != "seen_with_photo":
                    stream.write(json.dumps(row, ensure_ascii=False) + "\n")
        check = validate(remaining, GROUP_ID)
        if check["errors"] or check["rows"] != sum(counts.values()) - counts["seen_with_photo"]:
            raise ValueError("Invalid legacy complement. Export cancelled.")
        stage.rename(destination)
    return destination, dict(clean=report["complete_posts"], notclean=check["rows"],
                             pending_photo_check=counts["pending_photo_check"],
                             excluded=check["rows"] - counts["pending_photo_check"],
                             total_unique=report["complete_posts"] + check["rows"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group()
    action.add_argument("--plan", action="store_true", help="preview migration without writing")
    action.add_argument("--migrate", action="store_true", help="move the old layout and merge saved results")
    action.add_argument("--export", action="store_true", help="export clean and remaining legacy JSONL for Drive")
    action.add_argument("--audit", action="store_true", help="compare legacy IDs against clean.jsonl")
    action.add_argument("--validate", type=Path, metavar="FILE", help="check one JSONL file")
    parser.add_argument("--group-id", default=GROUP_ID)
    parser.add_argument("--expected", type=int)
    parser.add_argument("--report", type=Path)
    parser.add_argument("--runs", type=Path, default=ROOT / PHOTO_RUNS, help="YC2 .runs/new_crawl directory")
    args = parser.parse_args()
    runs = args.runs.absolute()
    if not runs.match(str(PHOTO_RUNS)):
        parser.error("Use .runs/new_crawl for --runs")
    if (args.report or args.expected is not None or args.group_id != GROUP_ID) and not args.validate:
        parser.error("--report, --group-id and --expected require --validate FILE")
    try:
        if args.validate:
            report = validate(args.validate, args.group_id)
            if args.expected is not None:
                report.update(expected=args.expected,
                              target_reached=report["complete_posts"] == args.expected and not report["errors"])
            payload = json.dumps(report, indent=2)
            print(payload)
            if args.report:
                if args.report.resolve() == args.validate.resolve() or args.report.suffix.lower() == ".jsonl":
                    parser.error("Choose a separate JSON report path")
                args.report.write_text(payload + "\n", encoding="utf-8")
            return int(not report["rows"] or bool(report["errors"]) or not report.get("target_reached", True))
        if args.plan:
            moves = migration_plan(runs)
            for source, target in moves:
                print(f"{source.relative_to(runs.parent)} -> {target.relative_to(runs.parent)}")
            print(f"Planned moves: {len(moves)}. No changes made.")
            return 0
        if args.export:
            folder, counts = export_pair(runs)
            print(json.dumps(counts, indent=2))
            print(f"Export folder: {folder}")
            return 0
        if args.audit:
            print(json.dumps(audit(runs.parent.parent), indent=2))
            return 0
        if args.migrate:
            count = migrate(runs, validate_archive)
            print(f"Moved {count} entries. Raw data: {legacy_path(runs)}")
        report = publish(runs)
    except (OSError, ValueError, sqlite3.Error) as error:
        parser.exit(1, f"{error}\n")
    print(json.dumps(report, indent=2))
    print(f"Merged data: {clean_path(runs)}\nValidation: {report_path(runs)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

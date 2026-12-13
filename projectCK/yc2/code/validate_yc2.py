"""Check a YC2 JSONL file without opening Facebook."""

import argparse
import json
import re
from collections import Counter
from datetime import date
from pathlib import Path

from yc2_progress import facebook_post_id, group_post_url_parts


FIELDS = {"post_id", "url", "caption", "date", "author"}


def valid_date(value):
    if not isinstance(value, str) or not re.fullmatch(r"[0-9]{4}/[0-9]{2}/[0-9]{2}", value):
        return False
    try:
        date.fromisoformat(value.replace("/", "-"))
    except ValueError:
        return False
    return True


def validate(path, group_id):
    counts = dict.fromkeys(("rows", "unique_posts", "complete_posts", "missing_author", "missing_date"), 0)
    errors = Counter()
    examples = []
    ids = set()
    with path.open(encoding="utf-8-sig") as source:
        for number, line in enumerate(source, 1):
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


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("--group-id", default="322453387859386")
    parser.add_argument("--expected", type=int)
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    report = validate(args.input, args.group_id)
    if args.expected is not None:
        report["expected"] = args.expected
        report["target_reached"] = report["rows"] == report["unique_posts"] == args.expected
    payload = json.dumps(report, indent=2)
    print(payload)
    if args.report:
        args.report.write_text(payload + "\n", encoding="utf-8")
    return int(not report["rows"] or bool(report["errors"]) or not report.get("target_reached", True))


if __name__ == "__main__":
    raise SystemExit(main())

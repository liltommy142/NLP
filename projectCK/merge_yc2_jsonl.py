"""Merge local YC2 JSONL archives from independent checkouts."""

import argparse
import base64
import binascii
import json
import os
import re
import sys
from collections import Counter
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import urlsplit

PROJECT_GROUPS = ("322453387859386", "1419233735117325")


def discover(root):
    for folder, dirs, files in os.walk(root):
        dirs[:] = [name for name in dirs if name not in {".git", "__pycache__", "legacy_raw"}
                   and not name.startswith((".venv", "venv"))]
        for name in files:
            if name in {"clean.jsonl", "merged_posts_clean.jsonl"} or (
                name == "merged_posts.jsonl" and Path(folder).name == "photos"
            ):
                yield Path(folder, name).resolve()


def post_id(value):
    value = str(value).strip()
    if re.fullmatch(r"[0-9]+", value):
        return value
    encoded = value + "=" * (-len(value) % 4)
    try:
        decoded = base64.b64decode(encoded, altchars=b"-_", validate=True).decode("ascii")
    except (ValueError, binascii.Error):
        return None
    match = re.fullmatch(r"(?:Post:|S:[^:]+:VK:)([0-9]+)", decoded)
    return match.group(1) if match else None


def normalize(row):
    if not isinstance(row, dict):
        raise ValueError("expected a JSON object")
    url = row.get("url") or row.get("post_url") or ""
    if not isinstance(url, str):
        raise ValueError("invalid URL")
    parsed = urlsplit(url)
    match = re.fullmatch(r"/groups/([0-9]+)/(?:posts|permalink)/([0-9]+)/?", parsed.path)
    if parsed.scheme != "https" or parsed.netloc.lower() not in {
        "facebook.com", "www.facebook.com", "m.facebook.com", "mbasic.facebook.com"
    } or not match:
        raise ValueError("expected a numeric Facebook group post URL")
    group, pid = match.groups()
    declared_group = row.get("group_id")
    if declared_group is not None and str(declared_group).strip() != group:
        raise ValueError("group_id does not match the URL")
    raw_id = row.get("post_id") or row.get("id")
    if raw_id and post_id(raw_id) != pid:
        raise ValueError("post_id does not match the URL")
    caption = row.get("caption") or row.get("label")
    author = row.get("author")
    if not all(isinstance(text, str) and text.strip() for text in (caption, author)):
        raise ValueError("missing caption or author")
    posted = row.get("date")
    if not isinstance(posted, str) or not re.fullmatch(r"[0-9]{4}[-/][0-9]{2}[-/][0-9]{2}", posted):
        raise ValueError("missing or invalid date")
    try:
        posted = date.fromisoformat(posted.replace("/", "-")).isoformat().replace("-", "/")
    except ValueError:
        raise ValueError("invalid date") from None
    return group, {"post_id": pid, "url": f"https://www.facebook.com/groups/{group}/posts/{pid}/",
                   "caption": caption, "date": posted, "author": author.strip()}


def merge(paths, output, allowed_groups):
    seen = {}
    counts, groups, excluded_groups = Counter(), Counter(), Counter()
    errors = []
    with TemporaryDirectory(dir=output.parent) as temp:
        staged = Path(temp) / output.name
        with staged.open("w", encoding="utf-8", newline="\n") as dest:
            for path in paths:
                with path.open(encoding="utf-8-sig") as source:
                    for line_no, line in enumerate(source, 1):
                        counts["input_rows"] += 1
                        try:
                            gid, row = normalize(json.loads(line))
                        except ValueError as error:
                            counts["invalid_rows"] += 1
                            if len(errors) < 20:
                                errors.append(f"{path}:{line_no}: {error}")
                            continue
                        if gid not in allowed_groups:
                            counts["outside_group"] += 1
                            excluded_groups[gid] += 1
                            continue
                        pid = row["post_id"]
                        if pid in seen:
                            counts["duplicates_removed"] += 1
                            counts["duplicate_group_conflicts"] += seen[pid] != gid
                            continue
                        seen[pid] = gid
                        groups[gid] += 1
                        dest.write(json.dumps(row, ensure_ascii=False) + "\n")
        summary = dict(counts) | {
            "unique_posts": len(seen), "groups": groups, "allowed_groups": sorted(allowed_groups),
            "excluded_groups": excluded_groups, "invalid_examples": errors,
        }
        if not seen:
            print(json.dumps(summary, ensure_ascii=False), file=sys.stderr)
            raise ValueError("No valid posts matched the requested inputs and groups")
        staged.replace(output)
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", action="append", type=Path, default=[], help="Scan a checkout or backup folder")
    parser.add_argument("--input", action="append", type=Path, default=[], help="Read a specific JSONL first")
    parser.add_argument("--group", action="append",
                        help="Keep a specific group (repeatable). Default: the two configured YC2 groups.")
    parser.add_argument("--output", type=Path, default=Path("merged_posts_all.jsonl"))
    parser.add_argument("--list", action="store_true", help="Show the selected inputs without writing an output")
    args = parser.parse_args()
    allowed_groups = set(args.group or PROJECT_GROUPS)
    if any(not re.fullmatch(r"[1-9][0-9]*", group) for group in allowed_groups):
        parser.error("Group IDs must be positive integers")
    output = args.output.resolve()
    explicit = [path.resolve() for path in args.input]
    if output in explicit:
        parser.error("The output path is also an explicit input")
    for path in explicit:
        if not path.is_file():
            parser.error(f"Missing input file: {path}")
    roots = args.root or ([] if explicit else [Path.cwd()])
    for root in roots:
        if not root.is_dir():
            parser.error(f"Missing input folder: {root}")
    discovered = {path for root in roots for path in discover(root)} - {output}
    ordered = sorted(discovered, key=lambda path: (-path.stat().st_mtime_ns, str(path)))
    paths = list(dict.fromkeys(explicit + ordered))
    if not paths:
        parser.error("No JSONL inputs found. Use --input to add files by path.")
    for path in paths:
        print(f"Input: {path}")
    print(f"Allowed groups: {', '.join(sorted(allowed_groups))}")
    if args.list:
        return
    output.parent.mkdir(parents=True, exist_ok=True)
    summary = merge(paths, output, allowed_groups)
    print(json.dumps(summary | {"source_files": len(paths), "output": str(output)}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError) as error:
        sys.exit(str(error))

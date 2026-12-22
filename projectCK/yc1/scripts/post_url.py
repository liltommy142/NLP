"""Add Facebook group post URLs to a YC1 JSONL manifest."""

import argparse
import base64
import json
from pathlib import Path


def is_numeric_id(value):
    return isinstance(value, str) and value.isascii() and value.isdecimal()


def get_numeric_post_id(post_id):
    if is_numeric_id(post_id):
        return post_id
    if not isinstance(post_id, str):
        return None

    try:
        padded = post_id + "=" * (-len(post_id) % 4)
        decoded = base64.b64decode(padded, validate=True).decode("utf-8")
    except ValueError:
        return None

    prefix, marker, numeric_id = decoded.rpartition(":VK:")
    return numeric_id if prefix and marker and is_numeric_id(numeric_id) else None


def add_post_urls(manifest, output, group_id):
    with manifest.open(encoding="utf-8-sig") as source:
        destination = output.open("x", encoding="utf-8")
        try:
            with destination:
                count = 0
                for line_number, line in enumerate(source, 1):
                    try:
                        record = json.loads(line)
                    except ValueError as error:
                        raise ValueError(f"Line {line_number}: invalid JSON") from error
                    if not isinstance(record, dict):
                        raise ValueError(f"Line {line_number}: expected a JSON object")
                    numeric_id = get_numeric_post_id(record.get("post_id"))
                    if numeric_id is None:
                        raise ValueError(f"Line {line_number}: invalid post_id")
                    url = f"https://www.facebook.com/groups/{group_id}/posts/{numeric_id}/"
                    existing = record.get("url")
                    if existing and (not isinstance(existing, str) or existing.rstrip("/") != url.rstrip("/")):
                        raise ValueError(f"Line {line_number}: existing URL does not match the generated permalink")
                    record["url"] = url
                    destination.write(json.dumps(record, ensure_ascii=False) + "\n")
                    count += 1
                if not count:
                    raise ValueError("The input manifest has no records")
        except BaseException:
            output.unlink()
            raise
    return count


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--group-id", required=True, help="Numeric ID of the Facebook group")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if not is_numeric_id(args.group_id):
        parser.error("--group-id must contain only ASCII digits")
    try:
        count = add_post_urls(args.manifest, args.output, args.group_id)
    except (OSError, ValueError) as error:
        parser.exit(1, f"{error}\n")
    print(f"{args.output}: {count} URLs")


if __name__ == "__main__":
    main()

"""Report aggregate parser outcomes for saved GraphQL response bodies."""

import argparse
import json
import re
from collections import Counter
from collections.abc import Iterable, Iterator
from pathlib import Path
from typing import Any

from crawler import parse_candidate


def decode_payloads(text: str) -> tuple[list[dict | list], int]:
    """Decode a JSON document, or salvage independent LF-delimited records."""
    text = text.lstrip("\ufeff").strip()
    if not text:
        return [], 0

    try:
        payload = json.loads(text.removeprefix("for (;;);"))
    except ValueError:
        pass
    else:
        return ([payload], 0) if isinstance(payload, (dict, list)) else ([], 1)

    payloads = []
    errors = 0
    # LF separates records. Other Unicode line separators can occur in captions.
    for line in text.split("\n"):
        line = line.strip().removeprefix("for (;;);").strip()
        if not line:
            continue
        try:
            payload = json.loads(line)
        except ValueError:
            errors += 1
            continue
        if isinstance(payload, (dict, list)):
            payloads.append(payload)
        else:
            errors += 1
    return payloads, errors


def iter_stories(value: Any) -> Iterator[dict]:
    """Yield outer candidate nodes and leave each node's internals to the parser."""
    stack = [value]
    while stack:
        current = stack.pop()
        if isinstance(current, list):
            stack.extend(reversed(current))
        elif isinstance(current, dict):
            kind = current.get("__typename")
            if kind in ("Story", "Post", "GroupPost") or (
                kind is None and ("post_id" in current or "comet_sections" in current)
            ):
                yield current
                continue
            stack.extend(reversed(current.values()))


def probe_responses(
    responses: Iterable[str], group_id: str, user_id: str
) -> dict[str, Any]:
    totals = dict(
        responses=0,
        payloads=0,
        decode_errors=0,
        incremental_payloads=0,
        candidates=0,
        accepted=0,
        duplicates=0,
        parser_errors=0,
    )
    statuses: Counter[str] = Counter()
    rejections: Counter[str] = Counter()
    error_types: Counter[str] = Counter()
    seen: set[str] = set()

    for response in responses:
        totals["responses"] += 1
        payloads, errors = decode_payloads(response)
        totals["payloads"] += len(payloads)
        totals["decode_errors"] += errors
        for payload in payloads:
            documents = payload if isinstance(payload, list) else [payload]
            for document in documents:
                if isinstance(document, dict):
                    if isinstance(document.get("path"), list):
                        totals["incremental_payloads"] += 1
                        continue
                    if "incremental" in document:
                        totals["incremental_payloads"] += 1
                        document = document.get("data")

                for node in iter_stories(document):
                    totals["candidates"] += 1
                    try:
                        record, rejection = parse_candidate(node, group_id, user_id)
                    except Exception as exc:
                        # Continue probing and report the type, which contains no payload data.
                        totals["parser_errors"] += 1
                        error_types[type(exc).__name__] += 1
                        continue
                    if record is None:
                        rejections[rejection or "unknown"] += 1
                        continue
                    if record["post_id"] in seen:
                        totals["duplicates"] += 1
                        continue
                    seen.add(record["post_id"])
                    totals["accepted"] += 1
                    statuses[record["status"]] += 1

    return {
        **totals,
        "rejected": sum(rejections.values()),
        "rejections": dict(rejections),
        "statuses": dict(statuses),
        "parser_error_types": dict(error_types),
    }


def positive_id(value: str) -> str:
    if not re.fullmatch(r"[1-9][0-9]*", value):
        raise argparse.ArgumentTypeError("expected a positive numeric ID")
    return value


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--group-id", required=True, type=positive_id)
    parser.add_argument("--user-id", required=True, type=positive_id)
    parser.add_argument("responses", nargs="+", type=Path, help="saved UTF-8 response bodies")
    args = parser.parse_args()
    try:
        report = probe_responses(
            (path.read_text(encoding="utf-8-sig") for path in args.responses),
            args.group_id,
            args.user_id,
        )
    except (OSError, UnicodeError):
        parser.error("could not read a response body as UTF-8")
    print(json.dumps(report, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()

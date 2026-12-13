"""Validate and merge the saved YC2 runs without starting the crawler."""

import argparse
import json
from pathlib import Path

from validate_yc2 import validate
from yc2_progress import facebook_post_id, history_post_files


ROOT = Path(__file__).resolve().parents[1]
GROUP_ID = "322453387859386"


def merge_history(sources, output):
    rows = {}
    input_rows = 0
    for source in sources:
        report = validate(source, GROUP_ID)
        if report["errors"].keys() - {"duplicate_post"}:
            raise ValueError(f"Invalid history file: {source}: {report['errors']}")
        with source.open(encoding="utf-8-sig") as stream:
            for line in stream:
                row = json.loads(line)
                input_rows += 1
                pid = facebook_post_id(row["post_id"])
                previous = rows.get(pid)
                metadata_count = sum(row[field] is not None for field in ("author", "date"))
                if previous is None or metadata_count > previous[0]:
                    rows[pid] = (metadata_count, row)

    temporary = output.with_suffix(".tmp")
    with temporary.open("w", encoding="utf-8", newline="\n") as stream:
        for _, row in rows.values():
            stream.write(json.dumps(row, ensure_ascii=False) + "\n")
    report = validate(temporary, GROUP_ID)
    if report["errors"] or report["rows"] != report["unique_posts"]:
        raise ValueError(f"Merged file failed validation: {report['errors']}")
    temporary.replace(output)
    return {
        **report,
        "source_files": len(sources),
        "source_rows": input_rows,
        "duplicates_removed": input_rows - report["unique_posts"],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runs", type=Path, default=ROOT / ".runs", help="directory containing saved YC2 runs")
    args = parser.parse_args()
    runs = args.runs.resolve()
    sources = sorted(history_post_files(runs))
    if not sources:
        parser.exit(1, f"No YC2 JSONL files found in {runs}\n")
    output = runs / "merged_posts.jsonl"
    validation = runs / "merged_validation.json"
    try:
        report = merge_history(sources, output)
        temporary = validation.with_suffix(".tmp")
        temporary.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        temporary.replace(validation)
    except (OSError, ValueError) as error:
        parser.exit(1, f"{error}\n")
    print(json.dumps(report, indent=2))
    print(f"Merged data: {output}\nValidation: {validation}")


if __name__ == "__main__":
    main()

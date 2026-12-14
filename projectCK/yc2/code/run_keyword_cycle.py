"""Repeat keyword extraction, group search, and validation of all saved runs."""

import argparse
import json
import os
import sqlite3
import subprocess
import sys
import time
from contextlib import closing
from datetime import datetime
from pathlib import Path

from crawl_keywords import MAX_CONCURRENT_KEYWORDS, add_concurrency_option

ROOT = Path(__file__).resolve().parents[1]


def save_json(path, data):
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(data, ensure_ascii=False) + "\n", encoding="utf-8")
    temporary.replace(path)


def cycle(root, args):
    runs = root / ".runs"
    runs.mkdir(exist_ok=True)
    state_path = runs / "keyword_cycle.json"
    merged = runs / "merged_posts.jsonl"
    keywords = root / "keyword" / "keywords.json"
    env = os.environ.copy()
    local = env.get("LOCALAPPDATA")
    if local and "PLAYWRIGHT_BROWSERS_PATH" not in env:
        browsers = Path(local) / "ms-playwright"
        if browsers.is_dir():
            env["PLAYWRIGHT_BROWSERS_PATH"] = str(browsers)

    def run(script, *options):
        subprocess.run([sys.executable, "-X", "utf8", "-u", script, *map(str, options)],
                       cwd=root, env=env, check=True)

    with closing(sqlite3.connect(runs / "keyword_cycle.sqlite3", timeout=0)) as lock:
        lock.execute("BEGIN IMMEDIATE")
        state = (json.loads(state_path.read_text(encoding="utf-8")) if state_path.exists()
                 else dict(round=1, stage="extract"))
        round_number = state["round"]
        stage = state["stage"]
        completed = state.get("completed_ranges", {})
        period = state.get("period")

        def checkpoint(next_stage):
            save_json(state_path, dict(round=round_number, stage=next_stage, completed_ranges=completed, period=period))

        def pending_keywords(items):
            return [item for item in items
                    if not any(oldest <= period[0] and newest >= period[1]
                               for oldest, newest in completed.get(item["keyword"], []))]

        if stage not in {"extract", "crawl", "merge"}:
            raise ValueError(f"Invalid cycle stage: {stage}")
        if stage != "extract" and period is None:
            period = [args.oldest_year, datetime.now().year]
            stage = "crawl"
            checkpoint(stage)
        if not merged.is_file():
            run("code/merge_runs.py")

        while True:
            output = runs / f"yc2_keyword_cycle_{round_number:06}"
            snapshot = output / "keywords.json"
            active = output / "active_keywords.json"
            if stage == "extract":
                print(f"Round {round_number} | Extract keywords", flush=True)
                limit = ("--limit", args.limit) if args.limit is not None else ()
                run("keyword/extract_keywords.py", merged, "--output", keywords, *limit)
                candidates = json.loads(keywords.read_text(encoding="utf-8"))
                period = [args.oldest_year, datetime.now().year]
                pending = pending_keywords(candidates["keywords"])
                if not pending:
                    print(f"No uncrawled keywords remain. Completed: {len(completed):,}.", flush=True)
                    return
                output.mkdir(exist_ok=True)
                save_json(snapshot, {**candidates, "keywords": pending[:MAX_CONCURRENT_KEYWORDS]})
                print(f"Selected {min(len(pending), MAX_CONCURRENT_KEYWORDS)} of {len(pending):,} pending keywords.", flush=True)
                checkpoint("crawl")
                stage = "crawl"
            if stage == "crawl":
                saved = json.loads(snapshot.read_text(encoding="utf-8"))
                pending = pending_keywords(saved["keywords"])
                batch = pending[:MAX_CONCURRENT_KEYWORDS]
                save_json(active, {**saved, "keywords": batch})
                print(f"Round {round_number} | Crawl {len(batch)} keywords ({len(pending)} pending in this round)", flush=True)
                display = ("--show",) if args.show else ()
                try:
                    run("code/crawl_keywords.py", "--keywords", active, "--base", merged,
                        "--output", output, "--oldest-year", period[0], "--newest-year", period[1],
                        "--new-only", "--concurrency", args.concurrency, *display)
                except subprocess.CalledProcessError:
                    print("Search interrupted. Validating and merging saved posts without completing this round.",
                          flush=True)
                    try:
                        run("code/merge_runs.py")
                    except subprocess.CalledProcessError:
                        print("The saved progress could not be merged. See the validation error above.",
                              file=sys.stderr)
                    raise
                checkpoint("merge")
                stage = "merge"
            if stage == "merge":
                print(f"Round {round_number} | Validate and merge all runs", flush=True)
                run("code/merge_runs.py")
                batch_file = active if active.is_file() else snapshot
                batch = json.loads(batch_file.read_text(encoding="utf-8"))["keywords"]
                for item in batch:
                    completed.setdefault(item["keyword"], []).append(period)
                saved = json.loads(snapshot.read_text(encoding="utf-8"))["keywords"]
                if pending_keywords(saved):
                    checkpoint("crawl")
                    stage = "crawl"
                    continue
                round_number += 1
                period = None
                checkpoint("extract")
                stage = "extract"
                if args.pause_minutes:
                    print(f"Next round in {args.pause_minutes} minutes.", flush=True)
                    time.sleep(args.pause_minutes * 60)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--limit", type=int, help="maximum candidates to extract (default: all eligible keywords)")
    parser.add_argument("--oldest-year", type=int, default=2012,
                        help="last year to scan (default: 2012, the group's creation year)")
    parser.add_argument("--pause-minutes", type=int, default=0)
    add_concurrency_option(parser)
    parser.add_argument("--show", action="store_true", help="show Chromium for the crawl step")
    args = parser.parse_args()
    if (args.limit is not None and args.limit < 1) or args.pause_minutes < 0 or not 2004 <= args.oldest_year <= datetime.now().year:
        parser.error("invalid keyword limit, pause, or oldest year")
    try:
        cycle(ROOT, args)
    except KeyboardInterrupt:
        print("Stopped. Run the same command to resume.", file=sys.stderr)
        return 130
    except subprocess.CalledProcessError as error:
        print(f"Step failed: {error.cmd[4]}. Run the same command to resume.", file=sys.stderr)
        return error.returncode or 1
    except (OSError, ValueError, sqlite3.Error) as error:
        print(f"Cannot continue: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())

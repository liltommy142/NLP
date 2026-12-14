"""Start or resume a basic YC2 feed crawl in the current console."""

import argparse
import json
import os
import subprocess
import sqlite3
from contextlib import closing
import sys
from datetime import datetime
from pathlib import Path

from merge_runs import GROUP_ID, merge_history
from validate_yc2 import validate
from yc2_progress import PHOTO_RUNS, Progress, history_post_files


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_TARGET_POSTS = 200000


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run_directory", nargs="?", type=Path, help="existing run to resume")
    parser.add_argument("--target", type=int,
                        help=f"total complete unique posts (default: {DEFAULT_TARGET_POSTS})")
    parser.add_argument("--overnight", action="store_true", help="rescan every 10 minutes without a post target")
    parser.add_argument("--include-history", action="store_true", help="count only photo-filtered runs toward the target")
    parser.add_argument("--show", action="store_true", help="show Chromium and load media")
    args = parser.parse_args()
    if args.target is not None and not 1 <= args.target <= 200000:
        parser.error("--target must be between 1 and 200000")
    if args.overnight and args.target is not None:
        parser.error("--overnight cannot be combined with --target")
    if args.overnight and args.include_history:
        parser.error("--include-history is for a basic crawl with a target")
    target = 0 if args.overnight else (args.target or DEFAULT_TARGET_POSTS)
    run = args.run_directory
    if run is not None and not run.is_dir():
        parser.error(f"run directory does not exist: {run}")
    if run is not None and run.resolve().parent != (ROOT / PHOTO_RUNS).resolve():
        parser.error("Use a run from .runs/photos or omit the run directory to start a new photo crawl.")
    cookies = ROOT / "cookies.json"
    if not cookies.is_file():
        parser.error("missing cookies.json; run code/login.py first")
    if run is None:
        run = ROOT / PHOTO_RUNS / datetime.now().strftime("yc2_basic_%Y%m%d_%H%M%S_%f")
        run.mkdir(parents=True)
    run = run.resolve()

    env = os.environ.copy()
    env.pop("YC2_HISTORY_DIR", None)
    if args.overnight or args.include_history:
        env["YC2_HISTORY_DIR"] = str(ROOT / PHOTO_RUNS)
    local_app_data = env.get("LOCALAPPDATA")
    if local_app_data and "PLAYWRIGHT_BROWSERS_PATH" not in env:
        browsers = Path(local_app_data) / "ms-playwright"
        if browsers.is_dir():
            env["PLAYWRIGHT_BROWSERS_PATH"] = str(browsers)
    env.update(
        GROUP_URL=f"https://www.facebook.com/groups/{GROUP_ID}/",
        OUTPUT_DIR=str(run), TARGET_POSTS=str(target), YC2_JSONL_ONLY="1", YC2_REQUIRE_COMPLETE="1",
        YC2_COOKIES_FILE=str(cookies),
        DRY_RUN="0", HEADLESS="0" if args.show else "1", LOOP_FOREVER="1" if args.overnight else "0",
        LOOP_SLEEP="600",
        MAX_RESTARTS="0", PYTHONIOENCODING="utf-8",
    )
    print(f"Run directory: {run}", flush=True)
    print(f"Target: {target:,} unique posts" if target else "Overnight: rescan every 10 minutes", flush=True)
    posts = run / "posts.jsonl"
    merged = run / "merged_posts.jsonl"
    sources = sorted(path for path in history_post_files(ROOT / PHOTO_RUNS) if path.resolve() != posts)
    run_crawler = True
    if args.include_history:
        with closing(sqlite3.connect(run / "history.db", timeout=0)) as lock:
            lock.execute("BEGIN IMMEDIATE")
            current = Progress(posts, env["GROUP_URL"]).complete_total
        combined = merge_history([*sources, *([posts] if posts.is_file() else [])], merged)["complete_posts"]
        missing = max(0, target - combined)
        print(f"Validated history and this run: {combined:,} complete unique posts; remaining: {missing:,}", flush=True)
        run_crawler = missing > 0
        env["TARGET_POSTS"] = str(current + missing)

    exit_code = 0
    try:
        if run_crawler:
            result = subprocess.run([sys.executable, "-X", "utf8", "-u", str(ROOT / "code" / "crawler.py")], env=env)
            exit_code = result.returncode
    except KeyboardInterrupt:
        print("Stopped. Resume with the same run directory.", flush=True)
        exit_code = 130

    if args.include_history:
        report = merge_history([*sources, *([posts] if posts.is_file() else [])], merged)
    elif posts.is_file():
        report = validate(posts, GROUP_ID)
    else:
        print("No posts saved.", file=sys.stderr)
        return exit_code or 1
    reached = report["complete_posts"] >= target and not report["errors"]
    if target:
        report.update(target=target, target_reached=reached)
    validation = run / ("merged_validation.json" if args.include_history else "validation.json")
    validation.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    goal = f"/{target:,}" if target else ""
    print(f"Complete unique posts: {report['complete_posts']:,}{goal}\nValidation: {validation}", flush=True)
    return exit_code or int(bool(report["errors"]) or (target > 0 and not reached))


if __name__ == "__main__":
    raise SystemExit(main())

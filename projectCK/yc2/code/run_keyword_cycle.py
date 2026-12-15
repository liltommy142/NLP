"""Repeat keyword extraction, group search, and validation of all saved runs."""

import argparse
import json
import os
import sqlite3
import subprocess
import sys
import time
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

from validate_yc2 import validate
from yc2_progress import PHOTO_RUNS, shared_limits, cooldown_until, history_post_files
from crawl_keywords import (DEFAULT_TARGET, GROUP_ID, TARGET_EXIT, DEFERRED_EXIT, RATE_LIMIT_EXIT,
                            LOCAL_COOLDOWN, MAX_CONCURRENT_KEYWORDS, add_concurrency_option,
                            keyword_folder, load_year_checkpoint, pending_years, save_json)

ROOT = Path(__file__).resolve().parents[1]


class GoalReached(Exception):
    pass


class CyclePaused(Exception):
    """A deliberate stop with the current round still open."""


def migrate_local_deadline(runs, folder):
    """Version 6bbc654 synthesized a deadline from the old checkpoint mtime."""
    queue = folder / "retry_queue.json"
    if not queue.is_file():
        return
    runs = shared_limits(runs)
    shared = cooldown_until(runs)
    local = False
    for item in json.loads(queue.read_text(encoding="utf-8")).get("deferred", []):
        if item.get("reason") != "rate_limit":
            continue
        path = keyword_folder(folder, item["keyword"]) / str(item["year"]) / "checkpoint.json"
        saved = load_year_checkpoint(path)
        if saved.get("deferred_reason") != "rate_limit" or "retry_after" in saved:
            continue
        until = path.stat().st_mtime + LOCAL_COOLDOWN
        if until > time.time():
            # Only migrate the exact legacy fallback. Keep unknown/server times intact.
            local |= shared == until and "limit_signal" not in saved
            save_json(path, {**saved, "retry_after": until})
    if local and cooldown_until(runs) == shared:
        (runs / "facebook_retry_after.txt").replace(runs / "legacy_local_deadline.txt")


def cycle(root, args):
    try:
        run_cycle(root, args)
    except GoalReached:
        return
    except CyclePaused as pause:
        print(f"PAUSED | {pause}", flush=True)


def run_cycle(root, args):
    runs = root / PHOTO_RUNS
    runs.mkdir(parents=True, exist_ok=True)
    legacy = runs.parent / "merged_posts.jsonl"
    state_path = runs / "keyword_cycle.json"
    merged = runs / "merged_posts.jsonl"
    keywords = runs / "keyword_candidates.json"
    target = getattr(args, "target", DEFAULT_TARGET)

    def verify_target():
        report = validate(merged, GROUP_ID)
        if report["errors"]:
            raise ValueError(f"Invalid merged data: {report['examples']}")
        print(f"Photo-filtered posts: {report['complete_posts']:,}/{target:,}", flush=True)
        if report["complete_posts"] >= target:
            print(f"Target reached: {report['complete_posts']:,}/{target:,} complete posts.", flush=True)
            raise GoalReached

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

        backlog = state.get("backlog", {})
        reviewed = set()

        def checkpoint(next_stage):
            save_json(state_path, dict(round=round_number, stage=next_stage, completed_ranges=completed,
                                       period=period, backlog=backlog))

        def pending_keywords(items):
            parked = {word for entry in backlog.values() for word in entry["words"]}
            return [item for item in items if item["keyword"] not in parked
                    and not any(oldest <= period[0] and newest >= period[1]
                                for oldest, newest in completed.get(item["keyword"], []))]

        def pause_for_limit():
            until = cooldown_until(runs)
            message = "Check Facebook access before resuming."
            if until > time.time():
                when = datetime.fromtimestamp(until, timezone.utc).astimezone().isoformat(timespec="seconds")
                message = f"Check again after {when}."
            raise CyclePaused(f"Facebook rate limit. Round {round_number} saved. {message}")

        def search(folder, active_file, span):
            options = ["--show"] if args.show else []
            if getattr(args, "retry_review", False):
                options.append("--retry-review")
            migrate_local_deadline(runs, folder)
            if cooldown_until(runs) > time.time():
                pause_for_limit()
            try:
                run("code/crawl_keywords.py", "--keywords", active_file, "--base", merged,
                    "--output", folder, "--oldest-year", span[0], "--newest-year", span[1],
                    "--new-only", "--cycle-worker", "--target", target, "--concurrency", args.concurrency, *options)
                return
            except subprocess.CalledProcessError as error:
                if error.returncode == RATE_LIMIT_EXIT:
                    print("RATE LIMIT | Validating saved posts and keeping the round open.", flush=True)
                    run("code/merge_runs.py")
                    verify_target()
                    pause_for_limit()
                if error.returncode == TARGET_EXIT:
                    run("code/merge_runs.py")
                    verify_target()
                    raise ValueError("The worker count differs from the verified merge. Check the source files.")
                if error.returncode == DEFERRED_EXIT and (folder / "retry_queue.json").is_file():
                    return
                print("Search interrupted. Merging saved posts without completing this round.", flush=True)
                try:
                    run("code/merge_runs.py")
                except subprocess.CalledProcessError:
                    print("Failed to merge saved progress. See the validation error above.", file=sys.stderr)
                raise

        def record_batch(folder, items, span):
            # Reconstruct from durable per-year state, including after a crash during merge.
            entry = backlog.setdefault(folder.name, {"period": span, "words": {}})
            for item in items:
                word = item["keyword"]
                remaining = pending_years(folder, word, range(span[0], span[1] + 1))
                if remaining:
                    entry["words"][word] = list(remaining)
                else:
                    entry["words"].pop(word, None)
                    completed.setdefault(word, []).append(span)
            if not entry["words"]:
                del backlog[folder.name]

        def retry_due():
            for name, entry in list(backlog.items()):
                folder = runs / name
                due = []
                for word, years in entry["words"].items():
                    for year in years:
                        path = keyword_folder(folder, word) / str(year) / "checkpoint.json"
                        saved = load_year_checkpoint(path)
                        review = saved.get("deferred_reason") == "review_required"
                        if review and (not getattr(args, "retry_review", False) or (name, word) in reviewed):
                            continue
                        if saved.get("retry_after", 0) <= time.time():
                            due.append({"keyword": word})
                            reviewed.add((name, word))
                            break
                    if len(due) == MAX_CONCURRENT_KEYWORDS:
                        break
                if due:
                    retry_file = folder / "retry_keywords.json"
                    save_json(retry_file, {"keywords": due})
                    print(f"Retrying {len(due)} deferred keywords in {name}.", flush=True)
                    search(folder, retry_file, entry["period"])
                    run("code/merge_runs.py")
                    verify_target()
                    record_batch(folder, due, entry["period"])
                    checkpoint("extract")
                    return True
            return False

        if stage not in {"extract", "crawl", "merge"}:
            raise ValueError(f"Invalid cycle stage: {stage}")
        if stage != "extract" and period is None:
            period = [args.oldest_year, datetime.now().year]
            stage = "crawl"
            checkpoint(stage)
        # A prior hard stop may have committed new rows without reaching the merge stage.
        merged_time = merged.stat().st_mtime_ns if merged.is_file() else None
        sources = history_post_files(runs)
        if sources and (merged_time is None or any(path.stat().st_mtime_ns > merged_time for path in sources)):
            run("code/merge_runs.py")
        elif merged_time is None:
            merged.touch()
        if legacy.is_file():
            print("Using legacy captions for keyword extraction only. Photo results: " + str(runs), flush=True)

        verify_target()
        while True:
            output = runs / f"yc2_keyword_cycle_{round_number:06}"
            snapshot = output / "keywords.json"
            active = output / "active_keywords.json"
            if stage == "extract":
                print(f"Round {round_number} | Extract keywords", flush=True)
                limit = ("--limit", args.limit) if args.limit is not None else ()
                # A legacy ID must not block a new observation with a photo.
                seeds = [merged, legacy] if legacy.is_file() else [merged]
                run("keyword/extract_keywords.py", *seeds, "--output", keywords, "--cache",
                    runs / "keyword_cache.sqlite3", "--quiet", *limit)
                candidates = json.loads(keywords.read_text(encoding="utf-8"))
                period = [args.oldest_year, datetime.now().year]
                pending = pending_keywords(candidates["keywords"])
                if not pending:
                    if retry_due():
                        continue
                    waiting = sum(len(years) for entry in backlog.values() for years in entry["words"].values())
                    print(f"No new keywords. Completed: {len(completed):,}. Deferred pairs: {waiting}.", flush=True)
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
                search(output, active, period)
                checkpoint("merge")
                stage = "merge"
            if stage == "merge":
                print(f"Round {round_number} | Validate and merge all runs", flush=True)
                run("code/merge_runs.py")
                verify_target()
                batch_file = active if active.is_file() else snapshot
                batch = json.loads(batch_file.read_text(encoding="utf-8"))["keywords"]
                record_batch(output, batch, period)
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
                retry_due()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target", type=int, default=DEFAULT_TARGET)
    parser.add_argument("--limit", type=int, help="maximum candidates to extract (default: all eligible keywords)")
    parser.add_argument("--oldest-year", type=int, default=2012,
                        help="last year to scan (default: 2012, the group's creation year)")
    parser.add_argument("--pause-minutes", type=int, default=0)
    parser.add_argument("--no-wait", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--retry-review", action="store_true", help="retry searches parked for review")
    add_concurrency_option(parser)
    parser.add_argument("--show", action="store_true", help="show Chromium for the crawl step")
    args = parser.parse_args()
    if not 1 <= args.target <= DEFAULT_TARGET:
        parser.error("--target must be between 1 and 200000")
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

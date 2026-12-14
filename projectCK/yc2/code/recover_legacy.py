"""Recover legacy YC2 posts by ranked keyword-year searches, then check remaining URLs."""

import argparse
import asyncio
import heapq
import shutil
import sqlite3
import sys
import time
from collections import Counter, defaultdict
from contextlib import closing
from types import SimpleNamespace

import crawl_keywords as search
import verify_legacy
from audit_legacy import classified, records
from merge_runs import ROOT, publish
from yc2_browser import check_browser, new_context, startup_error
from yc2_filter import caption_issue
from yc2_progress import (PHOTO_RUNS, check_cooldown, complete_metadata, cooldown_until,
                          facebook_post_id, history_post_files, save_cooldown)

sys.path.insert(0, str(ROOT / "keyword"))
from extract_keywords import terms


def build_index(pending, minimum):
    """Two passes keep rare n-grams out of the much larger inverted index."""
    counts = Counter()
    for row in pending.values():
        counts.update(terms(row["caption"]))
    eligible = {word for word, count in counts.items() if count >= minimum}
    del counts
    index = defaultdict(set)
    for pid, row in pending.items():
        year = int(row["date"][:4])
        for word in terms(row["caption"]) & eligible:
            index[word, year].add(pid)
    return {pair: ids for pair, ids in index.items() if len(ids) >= minimum}


def rank(index, pending, excluded, size, minimum):
    # A gain is only a prediction within this batch. Never remove an ID from
    # pending on the strength of a caption match or a finished query.
    queue = [(-len(ids), -len(pair[0]), pair) for pair, ids in index.items() if pair not in excluded]
    heapq.heapify(queue)
    covered = set()
    plan = []
    while queue and len(plan) < size:
        negative, length, pair = heapq.heappop(queue)
        ids = (index[pair] & pending) - covered
        if len(ids) < minimum:
            continue
        if len(ids) != -negative:
            heapq.heappush(queue, (-len(ids), length, pair))
            continue
        covered.update(ids)
        plan.append(dict(keyword=pair[0], year=pair[1], extra=len(ids)))
    return plan


def exclusions(runs):
    """Only photo searches with a confirmed end are done. Respect pending retries."""
    excluded = set()
    for path in runs.glob("yc2_*/shards/*/*/checkpoint.json"):
        state = search.load_year_checkpoint(path)
        if search.year_merged(state) or state.get("deferred_reason") == "review_required" or (
                state.get("retry_after", 0) > time.time()):
            excluded.add((state["keyword"], state["year"]))
    return excluded


def photo_ids(runs):
    path = runs / "merged_posts.jsonl"
    if not path.is_file():
        return set()
    verified = set()
    for row in records(path):
        if caption_issue(row["caption"]) or not complete_metadata(row["author"], row["date"]):
            raise ValueError(f"Check the photo archive before recovery: {path}")
        verified.add(facebook_post_id(row["post_id"]))
    return verified


def show_plan(plan):
    print(f"Projected coverage: {sum(item['extra'] for item in plan):,} pending IDs (estimate only).")
    for item in plan:
        print(f"  {item['keyword']} {item['year']}  +{item['extra']:,}")


class UrlWorker:
    """Bounded direct checks under the recovery lock. Only the parent merges."""

    def __init__(self, runs, candidates, pending, covered, limit):
        self.runs = runs
        self.limit = limit
        self.checked = self.accepted = 0
        self.candidates = candidates
        self.pending = pending
        self.covered = covered

    async def __call__(self, browser, cookies, seen, stopped, target, throttled):
        self.throttled = throttled
        self.seen, self.stopped, self.target = seen, stopped, target
        folder = self.runs / "yc2_legacy_verified"
        folder.mkdir(exist_ok=True)
        with closing(sqlite3.connect(folder / "review.sqlite3")) as db:
            db.execute("CREATE TABLE IF NOT EXISTS deferred(id TEXT PRIMARY KEY, reason TEXT, checked REAL)")
            deferred = {pid for pid, in db.execute("SELECT id FROM deferred")}
            tasks = []
            for overlap in (False, True):
                for pid, row in self.candidates.items():
                    if len(tasks) >= self.limit:
                        break
                    if (pid in self.pending and pid not in seen and pid not in deferred
                            and (pid in self.covered) == overlap):
                        tasks.append((pid, row))
            if not tasks or stopped():
                return
            progress = verify_legacy.Progress(folder / "posts.jsonl", search.GROUP_URL)
            print(f"Parallel URL checks: up to {len(tasks)}.", flush=True)
            context = await new_context(browser, cookies, "url")
            try:
                await verify_legacy.process(tasks, db, progress, context, self.runs, shared=self)
            finally:
                await asyncio.wait_for(context.close(), 30)


async def search_batch(root, output, plan, show, companion=None, *, registry=None):
    schedule = {}
    for item in plan:
        schedule.setdefault(item["keyword"], []).append(item["year"])
    worker = SimpleNamespace(year_plan=schedule, new_only=True, cycle_worker=True, concurrency=1,
                             stop_on_limit=True, companion=companion, show=show, cookies=root / "cookies.json",
                             output=output, base=output.parent / "merged_posts.jsonl")
    if registry is not None:
        worker.registry = registry
        worker.target = registry.target
        worker.base = registry.folder / "base.jsonl"
    try:
        await search.run(worker)
    except SystemExit as exc:
        if exc.code == search.RATE_LIMIT_EXIT:
            if cooldown_until(output.parent) <= time.time():
                save_cooldown(output.parent, time.time() + search.LOCAL_COOLDOWN)
            raise verify_legacy.Pause("Facebook rate limit. Check the cooldown before resuming.") from None
        if exc.code == search.TARGET_EXIT:
            return
        if exc.code == search.DEFERRED_EXIT:
            print("Partial results saved. Deferred pairs remain in retry_queue.json.")
            return
        raise


def prepare_archive(runs):
    output = runs / "yc2_recovery"
    base = runs / "merged_posts.jsonl"
    before = photo_ids(runs)
    snapshot = output / "before_recovery.jsonl"
    if before and not snapshot.exists():
        output.mkdir(exist_ok=True)
        temporary = snapshot.with_suffix(".tmp")
        shutil.copyfile(base, temporary)
        temporary.replace(snapshot)
    if history_post_files(runs):
        publish(runs, preserve=before)
    elif before:
        raise ValueError("Restore the source photo runs before merging. Existing file kept.")
    else:
        base.touch(exist_ok=True)


async def recover_searches(root, args):
    runs = root / PHOTO_RUNS
    output = runs / "yc2_recovery"
    if not args.dry_run:
        prepare_archive(runs)
    candidates = {}
    legacy = set()
    for pid, row, status in classified(root):
        legacy.add(pid)
        if status == "pending_photo_check":
            candidates[pid] = row
    pending = set(candidates)
    photos = photo_ids(runs)
    print(f"Photo archive: {len(photos):,} | Legacy pending: {len(pending):,}", flush=True)
    if not pending or len(photos) >= search.DEFAULT_TARGET:
        return 0

    budget = args.max_pairs
    last = search.load_year_checkpoint(output / "last_batch.json")
    empty_batches = last.get("empty_batches", 0) if budget is None else 0
    if empty_batches < 2:
        excluded = exclusions(runs)
        index = build_index(candidates, args.min_gain)
    urls_left = args.url_limit
    parallel = getattr(args, "parallel", False)
    while pending and len(photos) < search.DEFAULT_TARGET and empty_batches < 2:
        size = min(args.batch_size, budget) if budget is not None else args.batch_size
        plan = rank(index, pending, excluded, size, args.min_gain)
        if not plan:
            break

        show_plan(plan)
        if args.dry_run:
            return 0
        check_cooldown(runs)
        output.mkdir(exist_ok=True)
        search.save_json(output / "plan.json", {"pending": len(pending), "pairs": plan})
        pairs = {(item["keyword"], item["year"]) for item in plan}
        companion = None
        if parallel and urls_left:
            covered = set().union(*(index[pair] for pair in pairs))
            companion = UrlWorker(runs, candidates, pending, covered,
                                  min(args.urls_per_batch, urls_left))
        try:
            await search_batch(root, output, plan, args.show, companion)
        finally:
            # Even an aborted page may already have committed complete rows.
            if history_post_files(runs):
                publish(runs, preserve=photos)
            current = photo_ids(runs)
            recovered = pending & current
            new = current - photos - legacy
            pending.difference_update(current)
            photos = current
            completed = all(search.year_merged(search.load_year_checkpoint(
                search.keyword_folder(output, word) / str(year) / "checkpoint.json")) for word, year in pairs)
            checked = companion.checked if companion else 0
            direct = companion.accepted if companion else 0
            urls_left -= checked
            empty_batches = empty_batches + 1 if completed and len(recovered) == direct else 0
            summary = dict(empty_batches=empty_batches, recovered=len(recovered), new_posts=len(new),
                           urls_checked=checked, recovered_by_url=direct,
                           pending_photo_check=len(pending), complete_posts=len(photos))
            search.save_json(output / "last_batch.json", summary)
            print(f"Batch: {summary}", flush=True)

        excluded.update(pairs)
        if not completed and len(recovered) == direct and not new:
            raise verify_legacy.Pause("Incomplete search batch with no additions. Check retry_queue.json.")
        if budget is not None:
            budget -= len(plan)
            if budget == 0:
                break
    if budget is not None:
        print("Pilot finished. Skipping the final URL queue.")
        return 0
    if empty_batches >= 2:
        print("Two completed batches without recovered IDs. Switching to URL checks.")
    limit = min(len(pending), urls_left, search.DEFAULT_TARGET - len(photos))
    if args.dry_run:
        print(f"Would check up to {limit:,} unchecked URLs.")
        return 0
    return max(0, limit)


async def recover(root, args):
    if args.dry_run:
        await recover_searches(root, args)
        return
    runs = root / PHOTO_RUNS
    runs.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(runs / "keyword_cycle.sqlite3", timeout=0)) as lock:
        lock.execute("BEGIN IMMEDIATE")
        limit = await recover_searches(root, args)
    if limit:
        # verify() takes the same lock and rebuilds its queue from current IDs.
        print(f"Direct verification: up to {limit:,} unchecked URLs.", flush=True)
        await verify_legacy.verify(root, SimpleNamespace(limit=limit, show=args.show, retry=False),
                                   preserve=photo_ids(runs))
        remaining = sum(status == "pending_photo_check" for _, _, status in classified(root))
        print(f"Still pending (including deferred IDs): {remaining:,}. See code/audit_legacy.py.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true", help="preview one batch offline without writing")
    parser.add_argument("--show", action="store_true", help="show Chromium")
    parser.add_argument("--check-browser", action="store_true",
                        help="check local Chromium and cookie loading offline, without reading or writing runs")
    parser.add_argument("--parallel", action="store_true", help="check old URLs alongside each keyword batch")
    parser.add_argument("--urls-per-batch", type=int, default=10, help="parallel URL checks per batch (default 10)")
    parser.add_argument("--max-pairs", type=int, help="pilot: limit keyword-year pairs and skip final URL queue")
    parser.add_argument("--batch-size", type=int, default=5, help="re-rank after this many searches")
    parser.add_argument("--min-gain", type=int, default=20, help="minimum additional pending IDs per pair")
    parser.add_argument("--url-limit", type=int, default=search.DEFAULT_TARGET, help="total URL checks across parallel batches and the final queue")
    args = parser.parse_args()
    if min(args.batch_size, args.min_gain, args.url_limit, args.urls_per_batch) < 1 or (
            args.max_pairs is not None and args.max_pairs < 1):
        parser.error("limits must be positive")
    try:
        if args.check_browser:
            asyncio.run(check_browser(ROOT, args.show, args.parallel))
        else:
            asyncio.run(recover(ROOT, args))
    except (verify_legacy.Pause, KeyboardInterrupt) as error:
        reason = (str(error) or "Interrupted").rstrip(".")
        print(f"PAUSED | {reason}. Resume with the same command.")
    except search.BrowserError as error:
        parser.exit(1, f"{startup_error('playwright/runtime', error)} Saved rows are kept.\n")
    except (OSError, ValueError, sqlite3.Error) as error:
        parser.exit(1, f"Cannot recover: {error}\n")


if __name__ == "__main__":
    main()

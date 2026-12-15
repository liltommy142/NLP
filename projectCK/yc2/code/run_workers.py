"""YC2 independent search, permalink, planning and publishing processes."""

import argparse
import asyncio
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import time
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace

import crawl_keywords as search
import recover_legacy as recovery
import verify_legacy as verify
from audit_legacy import records
from merge_runs import ROOT, publish
from yc2_browser import chromium, load_cookies, new_context, startup_error
from yc2_filter import caption_issue
from yc2_progress import (CLEAN_NAME, PHOTO_RUNS, Progress, check_cooldown, complete_metadata, cooldown_until,
                          facebook_post_id, history_post_files)


SEARCH, URL, PLAN, MERGE = "W1-search", "W2-urls", "W3-plan", "W4-merge"


def log(role, message):
    print(f"[{time.strftime('%H:%M:%S')} {role} PID {os.getpid()}] {message}", flush=True)


class RateSignal(asyncio.Event):
    def __init__(self, registry):
        super().__init__()
        self.registry = registry

    def set(self):
        super().set()
        self.registry.stop("Facebook rate limit. Check cooldown before restarting.")
        verify.note_limit(self.registry.folder.parent)


class Registry:
    """Session-only index. Durable JSONL, never this index, is the restart source."""

    def __init__(self, folder, role, target):
        self.folder, self.role, self.target = folder, role, target
        self.db = sqlite3.connect(folder / "ids.sqlite3", timeout=15)
        self.throttled = RateSignal(self)

    def close(self):
        self.db.close()

    def log(self, message):
        log(self.role, message)

    def seed(self, ids):
        with self.db:
            self.db.execute("CREATE TABLE accepted(pid TEXT UNIQUE, source TEXT)")
            self.db.executemany("INSERT INTO accepted VALUES(?, 'base')", ((pid,) for pid in ids))

    def __contains__(self, pid):
        return self.db.execute("SELECT 1 FROM accepted WHERE pid=?", (pid,)).fetchone() is not None

    def __len__(self):
        # Insert only, with no ignored conflicts or deletions.
        return self.db.execute("SELECT coalesce(max(rowid),0) FROM accepted").fetchone()[0]

    def commit_post(self, progress, pid, *args, **kwargs):
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            if pid in self or len(self) >= self.target:
                return False
            progress.append(pid, *args, **kwargs)
            self.db.execute("INSERT INTO accepted VALUES(?,?)", (pid, self.role))
        return True

    def stop(self, message):
        try:
            with (self.folder / "stop").open("x", encoding="utf-8") as f:
                f.write(message)
        except FileExistsError:
            pass

    def stopped(self):
        return (self.folder / "stop").exists() or not self.folder.exists() or len(self) >= self.target


def plan_jobs(reg, args):
    runs = reg.folder.parent
    corpus = {}
    for path in (runs.parent / "merged_posts.jsonl", reg.folder / "base.jsonl"):
        for row in records(path):
            if not caption_issue(row["caption"]) and complete_metadata(row["author"], row["date"]):
                corpus[facebook_post_id(row["post_id"])] = row
    reg.log(f"Indexing {len(corpus):,} eligible captions")
    index = recovery.build_index(corpus, args.min_gain)
    excluded = recovery.exclusions(runs)
    ids = set(corpus)
    del corpus
    queue = reg.folder / "plan.json"
    count = 0
    while not reg.stopped() and owner_alive(reg.folder) and not (reg.folder / "search_done").exists():
        if args.max_pairs and count >= args.max_pairs:
            break
        if queue.exists():
            time.sleep(.25)
            continue
        size = min(args.batch_size, args.max_pairs - count) if args.max_pairs else args.batch_size
        plan = recovery.rank(index, ids, excluded, size, args.min_gain)
        if not plan:
            break
        excluded.update((item["keyword"], item["year"]) for item in plan)
        count += len(plan)
        search.save_json(queue, plan)
        (reg.folder / "ready").touch()
        reg.log(f"Queued {len(plan)} keyword-years ({count} total)")
    (reg.folder / "planned").touch()
    (reg.folder / "ready").touch()


async def search_jobs(reg, args):
    queue = reg.folder / "plan.json"
    output = reg.folder.parent / "yc2_recovery"
    while not reg.stopped():
        if not queue.exists():
            if (reg.folder / "planned").exists() and not queue.exists():
                return
            await asyncio.sleep(.25)
            continue
        plan = json.loads(queue.read_text(encoding="utf-8"))
        queue.unlink()
        check_cooldown(output.parent)
        await recovery.search_batch(ROOT, output, plan, args.show, registry=reg)


async def url_jobs(reg, args):
    runs = reg.folder.parent
    folder = runs / "yc2_legacy_verified"
    folder.mkdir(exist_ok=True)
    with closing(sqlite3.connect(folder / "review.sqlite3")) as db:
        db.execute("CREATE TABLE IF NOT EXISTS deferred(id TEXT PRIMARY KEY, reason TEXT, checked REAL)")
        progress = Progress(folder / "posts.jsonl", search.GROUP_URL)
        tasks = verify.batch(ROOT, db, progress.ids, False, args.url_limit, photos=reg.folder / "base.jsonl")
        if not tasks or reg.stopped():
            reg.log("No eligible URLs or target already reached")
            return
        check_cooldown(runs)
        shared = SimpleNamespace(seen=reg, stopped=reg.stopped, target=reg.target,
                                 throttled=reg.throttled, checked=0, accepted=0)
        reg.log(f"Starting {len(tasks):,} old URLs, one at a time")
        cookies = load_cookies(ROOT / "cookies.json")
        async with verify.async_playwright() as pw, chromium(pw, args.show) as browser:
            context = await new_context(browser, cookies, "url")
            await verify.process(tasks, db, progress, context, runs, shared=shared)
        reg.log(f"Checked {shared.checked}, accepted {shared.accepted}")


def owner_alive(folder):
    # The main process holds this OS-backed lock even during long merges.
    with closing(sqlite3.connect(folder / "owner.sqlite3", timeout=0)) as db:
        try:
            db.execute("BEGIN IMMEDIATE")
        except sqlite3.OperationalError as exc:
            if exc.sqlite_errorcode == sqlite3.SQLITE_BUSY:
                return True
            raise
    return False


async def collect(reg, args):
    task = asyncio.current_task()

    async def watch():
        while True:
            await asyncio.sleep(.25)
            if reg.throttled.is_set():  # Let this collector finish its own rate-limit checkpoint.
                return
            if reg.stopped() or not owner_alive(reg.folder) or cooldown_until(reg.folder.parent) > time.time():
                task.cancel()
                return

    watcher = asyncio.create_task(watch())
    try:
        # Start the two browsers together after the CPU-only initial index.
        # No per-batch barrier, even when one collector runs out of work.
        reg.log("Waiting for the initial index")
        while not (reg.folder / "ready").exists():
            await asyncio.sleep(.2)
        if reg.stopped():
            return
        if reg.role == SEARCH:
            if not (reg.folder / "plan.json").exists():
                reg.log("No eligible keyword-years")
                return
            async with search.async_playwright() as pw, chromium(pw, args.show) as browser:
                reg.browser = browser
                await search_jobs(reg, args)
        else:
            await url_jobs(reg, args)
    except asyncio.CancelledError:
        reg.log("Stopping, saved rows retained")
    finally:
        watcher.cancel()
        await asyncio.gather(watcher, return_exceptions=True)


def worker(args):
    if os.name == "nt":
        import ctypes
        ctypes.windll.kernel32.SetConsoleTitleW(f"YC2 {args.role}")
    with closing(Registry(args.session, args.role, args.target)) as reg:
        if not owner_alive(args.session):
            raise ValueError("Missing worker supervisor.")
        reg.log("Started")
        try:
            if args.role == PLAN:
                plan_jobs(reg, args)
            else:
                asyncio.run(collect(reg, args))
        except (verify.Pause, SystemExit, KeyboardInterrupt) as exc:
            reg.stop(f"{args.role}: {str(exc) or 'Interrupted'}")
        except search.BrowserError as exc:
            reg.stop(str(startup_error(args.role, exc)))
            return 1
        except (ValueError, OSError, sqlite3.Error) as exc:
            reg.stop(f"{args.role}: {exc}")
            return 1
        finally:
            if args.role == SEARCH:
                (args.session / "search_done").touch()
        reg.log("Finished")
        return 0


def supervise(reg, args, argv, ids):
    runs = reg.folder.parent
    children = {}
    published = len(ids)
    try:
        for role in (PLAN, SEARCH, URL):
            command = [sys.executable, "-X", "utf8", "-u", str(Path(__file__).resolve()), *argv,
                       "--role", role, "--session", str(reg.folder)]
            child = subprocess.Popen(command, creationflags=subprocess.CREATE_NEW_CONSOLE if os.name == "nt" else 0,
                                     start_new_session=os.name != "nt")
            children[role] = child
            reg.log(f"{role} launched PID {child.pid}")
        last_merge = time.monotonic()
        last_log = 0
        while children and not reg.stopped():
            for role, child in list(children.items()):
                code = child.poll()
                if code is not None:
                    reg.log(f"{role} finished (exit {code})")
                    if code:
                        reg.stop(f"{role} exited with code {code}")
                        return 1
                    del children[role]
            now = time.monotonic()
            if now - last_log >= 10:
                counts = dict(reg.db.execute("SELECT source,count(*) FROM accepted GROUP BY source"))
                reg.log(f"Search +{counts.get(SEARCH, 0)} | URL +{counts.get(URL, 0)} | "
                        f"Total {len(reg):,}/{reg.target:,} | Active: {', '.join(children)}")
                last_log = now
            if now - last_merge >= args.merge_every and len(reg) > published:
                snapshot = {pid for pid, in reg.db.execute("SELECT pid FROM accepted")}
                report = publish(runs, preserve=snapshot)
                published = report["complete_posts"]
                reg.log(f"Published {published:,} complete posts")
                last_merge = time.monotonic()
            time.sleep(.25)
    except KeyboardInterrupt:
        reg.stop("Interrupted by user")
    finally:
        if children and not reg.stopped():
            reg.stop("Supervisor stopping")
        deadline = time.monotonic() + 25
        for child in children.values():
            try:
                child.wait(timeout=max(0, deadline - time.monotonic()))
            except subprocess.TimeoutExpired:
                child.kill()
                child.wait()
        if history_post_files(runs):
            report = publish(runs, preserve={pid for pid, in reg.db.execute("SELECT pid FROM accepted")})
            total = report["complete_posts"]
            reg.log(f"Final merge: {total:,} complete posts | session +{total - len(ids):,} | {runs / CLEAN_NAME}")
        if (reg.folder / "stop").exists():
            reg.log("PAUSED | " + (reg.folder / "stop").read_text(encoding="utf-8"))
    return int(any(child.returncode for child in children.values()))


def launch(args, argv):
    runs = ROOT / PHOTO_RUNS
    runs.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(runs / "keyword_cycle.sqlite3", timeout=0)) as lock:
        lock.execute("BEGIN IMMEDIATE")
        recovery.prepare_archive(runs)
        ids = recovery.photo_ids(runs)
        log(MERGE, f"Archive {len(ids):,}/{args.target:,}")
        if len(ids) >= args.target:
            return 0
        check_cooldown(runs)
        load_cookies(ROOT / "cookies.json")
        if not (runs.parent / "merged_posts.jsonl").is_file():
            raise ValueError("Missing legacy .runs/merged_posts.jsonl")
        with TemporaryDirectory(dir=runs, prefix="workers_") as tmp, \
             closing(sqlite3.connect(Path(tmp) / "owner.sqlite3")) as owner, \
             closing(Registry(Path(tmp), MERGE, args.target)) as reg:
            owner.execute("BEGIN IMMEDIATE")
            reg.seed(ids)
            shutil.copyfile(runs / CLEAN_NAME, reg.folder / "base.jsonl")
            return supervise(reg, args, argv, ids)


def main(argv):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--show", action="store_true", help="show both Chromium browsers")
    parser.add_argument("--max-pairs", type=int, help="limit W1 keyword-years for a pilot")
    parser.add_argument("--url-limit", type=int, default=search.DEFAULT_TARGET, help="maximum W2 candidate URLs")
    parser.add_argument("--target", type=int, default=search.DEFAULT_TARGET, help="total complete posts")
    parser.add_argument("--batch-size", type=int, default=5)
    parser.add_argument("--min-gain", type=int, default=20)
    parser.add_argument("--merge-every", type=int, default=60, help="seconds between merges when data changed")
    parser.add_argument("--role", choices=(SEARCH, URL, PLAN), help=argparse.SUPPRESS)
    parser.add_argument("--session", type=Path, help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    if min(args.url_limit, args.batch_size, args.min_gain, args.merge_every, args.target) < 1 or (
            args.max_pairs is not None and args.max_pairs < 1) or args.target > search.DEFAULT_TARGET:
        parser.error("limits must be positive and target cannot exceed 200000")
    if bool(args.role) != bool(args.session):
        parser.error("worker role and session must be provided together")
    try:
        return worker(args) if args.role else launch(args, argv)
    except (ValueError, OSError, sqlite3.Error) as exc:
        parser.exit(1, f"Cannot run workers: {exc}\n")


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

"""YC2 Duo CLI. One account, two independent group archives, one writer per group."""
import argparse
import asyncio
import json
import multiprocessing as mp
import os
import signal
import sqlite3
import sys
import time
import tomllib
from contextlib import ExitStack, closing, contextmanager
from datetime import datetime
from pathlib import Path
from queue import Empty

from playwright.async_api import Error as BrowserError, async_playwright

from browser import load_cookies
from crawler import Budget, BudgetExhausted, Collector, Pause, Session, Unavailable
from storage import Store

ROOT = Path(__file__).resolve().parent
V1 = ROOT.parent / "yc2"
BASE = ROOT / ".runs"
SESSION = BASE / "new_crawl" / "session"


def settings():
    with (ROOT / "groups.toml").open("rb") as src:
        groups = tomllib.load(src)["groups"]
    if set(groups) != {"A", "B"}:
        raise ValueError("Configure A and B")
    for cfg in groups.values():
        gid = cfg["id"]
        if not isinstance(gid, str) or not gid.isascii() or not gid.isdigit():
            raise ValueError("Expected numeric group ID")
        words = cfg["keywords"]
        if not isinstance(words, list) or not all(isinstance(w, str) and w.strip() for w in words):
            raise ValueError("Expected a list of keywords")
        if "target" in cfg and (type(cfg["target"]) is not int or cfg["target"] <= 0):
            raise ValueError("Expected a positive target")
        for key, default in (("max_responses", 1000), ("max_minutes", 120)):
            cfg.setdefault(key, default)
            if type(cfg[key]) is not int or cfg[key] <= 0:
                raise ValueError(f"Expected a positive {key}")
    if groups["A"]["id"] == groups["B"]["id"]:
        raise ValueError("Duplicate groups")
    return groups


@contextmanager
def writer(folder=None):
    folder = folder or SESSION
    folder.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(folder / "owner.sqlite3", timeout=0)) as owner:
        try:
            owner.execute("BEGIN IMMEDIATE")
        except sqlite3.OperationalError:
            raise ValueError("Duo is already running. Use status or stop it before writing.") from None
        yield


def cookies():
    override = os.environ.get("YC2_COOKIES_FILE")
    local = ROOT / "cookies.json"
    path = (Path(override) if override else local if local.is_file() else V1 / "cookies.json").resolve()
    print(f"Session file: {path}", flush=True)
    load_cookies(path)
    return path


def cooldown():
    seconds = 0
    for folder in (SESSION, V1 / ".runs/new_crawl", V1 / ".runs"):
        path = folder / "facebook_retry_after.txt"
        if path.is_file():
            seconds = max(seconds, float(path.read_text()) - time.time())
    if seconds:
        raise ValueError(f"Facebook cooldown. Wait at least {int(seconds)+1}s.")


def targets(stores, groups, args):
    path = SESSION / "goals.json"
    if args.command == "resume":
        if not path.exists():
            raise ValueError("No saved run. Start with run --new-per-group 10.")
        goals = json.loads(path.read_text(encoding="utf-8"))
        if (not isinstance(goals, dict) or set(goals) != {s.gid for s in stores.values()}
                or any(n is not None and (type(n) is not int or n <= 0) for n in goals.values())):
            raise ValueError("Group selection differs from the saved run")
        return goals
    goals = {}
    for name, store in stores.items():
        target = groups[name].get("target")
        if args.configured:
            goals[store.gid] = target
        else:
            goal = store.count + args.new_per_group
            goals[store.gid] = min(goal, target) if target else goal
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(goals), encoding="utf-8")
    tmp.replace(path)
    return goals


def reached(store, goal):
    return goal is not None and store.count >= goal


async def collect(context, store, session, cfg, goal, emit, budget):
    """Rotate three discovery turns with one pending legacy check."""
    turn = 0
    feed = store.get("feed_ended") != "1"
    stale = 0
    while not reached(store, goal):
        session.check()
        budget.check()
        pair = expected = None
        if turn % 4 == 3:
            expected = store.next_url()
        if not expected and (not feed or turn % 4 in (1, 2)):
            pair = store.next_search(cfg["keywords"], 2012)
        if not expected and not pair and not feed:
            expected = store.next_url()
            if not expected:
                return "No eligible jobs left in this pass"
        job = Collector(store, session, goal, pair=pair, expected=expected, budget=budget)
        before = store.count
        cursor_before = store.get("cursor") if job.mode == "feed" else None
        emit(f"{job.mode} {pair or ''} | {before:,}/{goal if goal is not None else 'open-ended'}")
        try:
            await asyncio.wait_for(job.run(context), timeout=480)
        except Unavailable:
            if job.mode == "feed":
                return "Check access to this group"
        except (BrowserError, TimeoutError) as error:
            if not context.browser.is_connected():
                raise
            emit(f"Deferred {job.mode} ({type(error).__name__})")
        except (Pause, BudgetExhausted, asyncio.CancelledError):
            if pair:
                store.defer_search(pair)
            raise
        session.check()
        if pair:
            store.defer_search(pair)
        elif expected:
            store.defer_url(expected[0])
        else:
            feed = not job.ended and (store.count > before or store.get("cursor") != cursor_before)
        stale = stale + 1 if before == store.count else 0
        if stale >= 10:
            return "No progress in 10 jobs, checkpoints saved"
        turn += 1
        if not reached(store, goal):
            await asyncio.sleep(3)
    return "Target reached"


async def worker(store, session, cfg, goal, show, items, check, emit):
    if reached(store, goal) and not check:
        return "Target reached"
    budget = Budget(cfg["max_responses"], cfg["max_minutes"])
    for attempt in range(2):
        try:
            session.check()
            async with async_playwright() as pw:
                browser = await pw.chromium.launch(headless=not show, chromium_sandbox=True)
                try:
                    context = await browser.new_context(viewport={"width": 1280, "height": 800}, offline=check)
                    try:
                        await context.add_cookies(items)
                    except BrowserError:
                        session.pause("Chromium rejected the Facebook cookie file")
                        session.check()
                    active = await context.cookies("https://www.facebook.com/")
                    if not {"xs", "c_user"} <= {c["name"] for c in active if c["value"]}:
                        session.pause("Missing or expired Facebook cookies")
                    session.check()
                    if check:
                        await context.new_page()
                        return "Offline Chromium OK. Facebook login not tested."
                    return await collect(context, store, session, cfg, goal, emit, budget)
                finally:
                    await browser.close()
        except (Pause, BudgetExhausted) as error:
            return str(error)
        except (BrowserError, TimeoutError) as error:
            if attempt or session.stop.is_set():
                return f"Chromium stopped ({type(error).__name__}). Check browser and cookies."
            emit("Restarting Chromium once")
            await asyncio.sleep(3)


async def watch_worker(task, session, progress):
    next_report = time.monotonic() + 10
    try:
        while not task.done() and not session.stop.is_set():
            await asyncio.wait({task}, timeout=0.2)
            if time.monotonic() >= next_report:
                progress()
                next_report += 10
        if task.done():
            return task.result()
        return session.reason or "Stopped by the coordinator"
    finally:
        if not task.done():
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)


def worker_process(name, config, goal, show, cookie_path, check, base, folder, stopped, pause_lock, results):
    signal.signal(signal.SIGINT, signal.SIG_IGN)
    session = Session(folder, stopped, pause_lock)
    gid = config["id"]
    with writer(base / "new_crawl" / gid), closing(Store(base, gid)) as store:
        started = time.monotonic()
        with (store.work / "worker.log").open("a", encoding="utf-8", buffering=1) as log:
            def emit(message):
                line = f"[{name} PID {os.getpid()}] {message}"
                print(f"{datetime.now().isoformat(timespec='seconds')} {line}", file=log)
                print(line, flush=True)

            def progress():
                m = store.metrics
                rate = 3600 * m["added"] / max(time.monotonic() - started, 1)
                emit(f"{store.count:,} clean | +{m['new']} new +{m['recovered']} recovered | "
                     f"{m['duplicates']} duplicates | {rate:.0f} posts/h")

            async def run():
                items = load_cookies(cookie_path)
                task = asyncio.create_task(worker(store, session, config, goal, show, items, check, emit))
                return await watch_worker(task, session, progress)

            emit("Worker started")
            reason = asyncio.run(run())
            if not check:
                progress()
                emit(f"Counters: {dict(store.metrics)}")
            emit(reason)
            results.put((name, reason))


def supervise(selected, goals, show, cookie_path, check, *, process_target=worker_process):
    context = mp.get_context("spawn")
    stopped, pause_lock, messages = context.Event(), context.Lock(), context.Queue()
    workers = {}
    results = {}
    interrupted = False
    try:
        for name, config in selected.items():
            process = context.Process(name=f"YC2-{name}", target=process_target, args=(
                name, config, goals[config["id"]], show, cookie_path, check, BASE, SESSION, stopped, pause_lock, messages,
            ))
            process.start()
            workers[name] = process
        deadline = None
        while any(process.is_alive() for process in workers.values()):
            if stopped.is_set():
                deadline = deadline or time.monotonic() + 15
                if time.monotonic() >= deadline:
                    break
            try:
                name, reason = messages.get(timeout=0.2)
                results[name] = reason
            except Empty:
                continue
    except KeyboardInterrupt:
        interrupted = True
        stopped.set()
    except BaseException:
        stopped.set()
        raise
    finally:
        deadline = time.monotonic() + 15
        for process in workers.values():
            process.join(timeout=max(0, deadline - time.monotonic()))
        for name, process in workers.items():
            if process.is_alive():
                stopped.set()
                process.terminate()
                process.join(timeout=5)
                if process.is_alive():
                    process.kill()
                    process.join()
            if process.exitcode:
                results[name] = f"Worker exited with code {process.exitcode}; committed pages are saved"
            process.close()
        while True:
            try:
                name, reason = messages.get_nowait()
                results.setdefault(name, reason)
            except Empty:
                break
        messages.close()
    return results, stopped.is_set(), interrupted


def execute(args):
    groups = settings()
    selected = {k: v for k, v in groups.items() if not args.group or args.group == k}
    if args.command == "plan":
        print(json.dumps(selected, indent=2, ensure_ascii=False))
        return 0
    with ExitStack() as stack:
        if args.command != "status":
            stack.enter_context(writer())
        stores = {name: stack.enter_context(closing(Store(BASE, cfg["id"]))) for name, cfg in selected.items()}
        if args.command in ("import-v1", "export", "status", "validate"):
            if args.command == "export" and any(not s.count for s in stores.values()):
                raise ValueError("Empty archive. Select a group with data via --group A or --group B.")
            for name, store in stores.items():
                if args.command == "import-v1":
                    with writer(store.work):
                        store.import_v1(V1 / ".runs")
                        store.publish()
                elif args.command == "export":
                    with writer(store.work):
                        print(store.publish(pair=True))
                elif args.command == "validate":
                    print(name, json.dumps(store.validate()))
                    continue
                print(name, json.dumps(store.status()))
            if len(stores) == 2:
                ids = {pid for store in stores.values() for (pid,) in store.db.execute("SELECT pid FROM posts")}
                print(f"Distinct IDs across groups: {len(ids):,} (separate from A's target)")
            return 0
        check = args.command == "check-browser"
        if not check:
            cooldown()
            for store in stores.values():
                if (store.gid == "322453387859386" and (V1 / ".runs/final_valid/clean.jsonl").exists()
                        and not store.get("imported")):
                    raise ValueError("Run import-v1 --group A before starting the existing archive")
        cookie_path = cookies()
        goals = {s.gid: 0 for s in stores.values()} if check else targets(stores, groups, args)
        try:
            results, stopped, interrupted = supervise(selected, goals, args.show, cookie_path, check)
        finally:
            if not check:
                for name, store in stores.items():
                    with writer(store.work):
                        print(f"[{name}] Saved {store.publish()}", flush=True)
        for name in selected:
            print(f"[{name}] {results.get(name, 'No result from worker')}")
        if interrupted:
            print("Stopped. Use resume to continue the saved goals.")
            return 130
        if stopped:
            print("PAUSED | See worker results above. Saved goals are available for resume.")
            return 2
        if check:
            return 0 if all(results.get(name, "").startswith("Offline") for name in selected) else 2
        return 0 if all(
            results.get(name) == "Target reached" or (
                goals[store.gid] is None and results.get(name) == "No eligible jobs left in this pass"
            ) for name, store in stores.items()
        ) else 2


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for action in ("plan", "status", "validate", "import-v1", "run", "resume", "export", "check-browser"):
        cmd = commands.add_parser(action)
        cmd.add_argument("--group", choices=["A"] if action == "import-v1" else ["A", "B"],
                         default="A" if action == "import-v1" else None)
        if action in ("run", "resume", "check-browser"):
            cmd.add_argument("--show", action="store_true")
        if action == "run":
            mode = cmd.add_mutually_exclusive_group()
            mode.add_argument("--new-per-group", type=int, default=10)
            mode.add_argument("--configured", action="store_true")
    args = parser.parse_args()
    if getattr(args, "new_per_group", 1) < 1:
        parser.error("--new-per-group must be positive")
    try:
        return execute(args)
    except KeyboardInterrupt:
        print("Stopped. Use resume with the same group selection.")
        return 130
    except (KeyError, ValueError, OSError, sqlite3.Error) as exc:
        parser.exit(1, f"YC2 Duo: {exc}\n")


if __name__ == "__main__":
    sys.exit(main())

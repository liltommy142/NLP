"""YC2 Duo CLI. One account, two independent group archives, one writer per group."""
import argparse
import asyncio
import json
import os
import sqlite3
import sys
import time
import tomllib
from contextlib import ExitStack, closing, contextmanager
from datetime import datetime
from pathlib import Path

from playwright.async_api import Error as BrowserError, async_playwright

from crawler import Collector, Pause, Session, Unavailable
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
    if groups["A"]["id"] == groups["B"]["id"]:
        raise ValueError("Duplicate groups")
    return groups


@contextmanager
def writer():
    SESSION.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(SESSION / "owner.sqlite3", timeout=0)) as owner:
        try:
            owner.execute("BEGIN IMMEDIATE")
        except sqlite3.OperationalError:
            raise ValueError("Duo is already running. Use status or stop it before writing.") from None
        yield


def cookies():
    # Read only the shared Playwright/Cookie-Editor importer. No V1 crawler state.
    override = os.environ.get("YC2_COOKIES_FILE")
    local = ROOT / "cookies.json"
    path = (Path(override) if override else local if local.is_file() else V1 / "cookies.json").resolve()
    print(f"Session file: {path}", flush=True)
    sys.path.insert(0, str(V1 / "code"))
    try:
        from core.yc2_browser import load_cookies
        items = load_cookies(path)
    finally:
        sys.path.pop(0)
    if not {"xs", "c_user"} <= {item["name"] for item in items if item.get("value")}:
        raise ValueError("Missing Facebook session. Run code/login.py from the yc2 folder.")
    return items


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
        if set(goals) != {s.gid for s in stores.values()} or any(type(n) is not int or n <= 0 for n in goals.values()):
            raise ValueError("Group selection differs from the saved run")
        return goals
    goals = {}
    for name, store in stores.items():
        target = groups[name].get("target")
        if args.configured:
            if not target:
                raise ValueError(f"Set groups.{name}.target before using --configured")
            goals[store.gid] = target
        else:
            goal = store.count + args.new_per_group
            goals[store.gid] = min(goal, target) if target else goal
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(goals), encoding="utf-8")
    tmp.replace(path)
    return goals


async def collect(name, context, store, session, cfg, goal, factory=Collector):
    """Rotate three discovery turns with one pending legacy check."""
    turn = 0
    feed = True
    stale = 0
    while store.count < goal:
        session.check()
        pair = expected = None
        if turn % 4 == 3:
            expected = store.next_url()
        if not expected and (not feed or turn % 4 in (1, 2)):
            pair = store.next_search(cfg["keywords"], 2012)
        if not expected and not pair and not feed:
            expected = store.next_url()
            if not expected:
                return "No eligible jobs left in this pass"
        job = factory(store, session, goal, pair=pair, expected=expected)
        before = store.count
        print(f"[{name}] {job.mode} {pair or ''} | {before:,}/{goal:,}", flush=True)
        try:
            await asyncio.wait_for(job.run(context), timeout=480)
        except Unavailable:
            if job.mode == "feed":
                return "Check access to this group"
        except (BrowserError, TimeoutError) as error:
            if not context.browser.is_connected():
                raise
            print(f"[{name}] Deferred {job.mode} ({type(error).__name__})", flush=True)
        session.check()
        if pair:
            store.defer_search(pair)
        elif expected:
            store.defer_url(expected[0])
        else:
            feed = not job.ended and store.count > before
        stale = stale + 1 if before == store.count else 0
        if stale >= 10:
            return "No progress in 10 jobs, checkpoints saved"
        turn += 1
        if store.count < goal:
            try:
                await asyncio.wait_for(session.stop.wait(), 3)
            except TimeoutError:
                pass
    return "Target reached"


async def worker(name, store, session, cfg, goal, show, items, check):
    if store.count >= goal and not check:
        return "Target already reached"
    for attempt in range(2):
        try:
            session.check()
            async with async_playwright() as pw:
                browser = await pw.chromium.launch(headless=not show, chromium_sandbox=True)
                try:
                    context = await browser.new_context(viewport={"width": 1280, "height": 800}, offline=check)
                    await context.add_cookies(items)
                    active = await context.cookies("https://www.facebook.com/")
                    if not {"xs", "c_user"} <= {c["name"] for c in active if c["value"]}:
                        session.pause("Missing or expired Facebook cookies")
                    session.check()
                    if check:
                        await context.new_page()
                        return "Offline Chromium OK. Facebook login not tested."
                    return await collect(name, context, store, session, cfg, goal)
                finally:
                    await browser.close()
        except Pause:
            return session.reason
        except (BrowserError, TimeoutError) as error:
            if attempt or session.stop.is_set():
                return f"Chromium stopped ({type(error).__name__}). Check browser and cookies."
            print(f"[{name}] Restarting Chromium once", flush=True)
            await asyncio.sleep(3)


async def supervise(stores, session, launch):
    tasks = {asyncio.create_task(launch(name, store)): name for name, store in stores.items()}
    started = time.monotonic()
    results = {}
    try:
        while tasks:
            done, _ = await asyncio.wait(tasks, timeout=10, return_when=asyncio.FIRST_COMPLETED)
            for task in done:
                name = tasks.pop(task)
                results[name] = task.result()
                print(f"[{name}] {results[name]}", flush=True)
            elapsed = max(time.monotonic()-started, 1)
            for name, store in stores.items():
                m = store.metrics
                print(f"[{name}] {store.count:,} clean | +{m['new']} new +{m['recovered']} recovered "
                      f"| {m['duplicates']} duplicates | {3600*m['added']/elapsed:.0f} posts/h", flush=True)
            if session.stop.is_set():
                break
    finally:
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
    return results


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
        if args.command in ("import-v1", "export", "status"):
            if args.command == "export" and any(not s.count for s in stores.values()):
                raise ValueError("Empty archive. Select a group with data via --group A or --group B.")
            for name, store in stores.items():
                if args.command == "import-v1":
                    store.import_v1(V1 / ".runs")
                    store.publish()
                elif args.command == "export":
                    print(store.publish(pair=True))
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
        items = cookies()
        goals = {s.gid: 0 for s in stores.values()} if check else targets(stores, groups, args)
        session = Session(SESSION)
        def launch(name, store):
            return worker(name, store, session, groups[name], goals[store.gid], args.show, items, check)
        try:
            results = asyncio.run(supervise(stores, session, launch))
        finally:
            if not check:
                for name, store in stores.items():
                    print(f"[{name}] Saved {store.publish()}", flush=True)
                    print(f"[{name}] This run: {dict(store.metrics)}", flush=True)
        if session.reason:
            print(f"PAUSED | {session.reason}")
            return 2
        if check:
            return int(any(not result.startswith("Offline") for result in results.values()))
        return 0 if all(s.count >= goals[s.gid] for s in stores.values()) else 2


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for action in ("plan", "status", "import-v1", "run", "resume", "export", "check-browser"):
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

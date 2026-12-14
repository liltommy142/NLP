"""Check a bounded batch of old YC2 permalinks and publish only matching photos."""

import argparse
import asyncio
import json
import sqlite3
import time
from collections import Counter
from contextlib import closing
from urllib.parse import urlsplit

from playwright.async_api import Error as BrowserError, async_playwright

from audit_legacy import classified
from crawl_keywords import GROUP_URL, LOCAL_COOLDOWN, stories
from crawler import check_login_failed, yc2_caption, yc2_post_id
from merge_runs import GROUP_ID, ROOT, publish
from yc2_filter import post_issue
from yc2_progress import (PHOTO_RUNS, Progress, check_cooldown, group_post_url_parts,
                          history_post_files, is_rate_error, respect_retry_after, cooldown_until, save_cooldown)


class Pause(Exception):
    """Shared Facebook limit or login required. Keep the current ID pending."""


def inspect_payloads(payloads, pid, caption):
    reason = "story_unavailable"
    for payload in payloads:
        for node in stories(payload):
            if yc2_post_id(node, node.get("id"), GROUP_ID, scoped_feed=True) != pid:
                continue
            current = yc2_caption(node)
            if not current:
                continue
            if current.split() != caption.split():
                if reason == "story_unavailable":
                    reason = "caption_changed"
                continue
            reason = post_issue(node, current)
            if not reason:
                return "verified"
    return reason


def note_limit(runs):
    if cooldown_until(runs) <= time.time():
        save_cooldown(runs, time.time() + LOCAL_COOLDOWN)


async def check_page(context, pid, caption, runs, *, shared=None):
    page = await context.new_page()
    responses = []

    def observe(response):
        parts = urlsplit(response.url)
        if parts.hostname not in ("www.facebook.com", "facebook.com", "m.facebook.com"):
            return
        if "graphql" in parts.path or response.request.resource_type == "document":
            responses.append(response)
            if shared and response.status in (429, 503):
                shared.throttled.set()
                respect_retry_after(runs, response)

    page.on("response", observe)
    try:
        if shared and (shared.stopped() or pid in shared.seen):
            return "skipped"
        nav = await page.goto(f"{GROUP_URL}posts/{pid}/", wait_until="domcontentloaded", timeout=30000)
        await page.wait_for_timeout(2000)
        page.remove_listener("response", observe)
        limited = [response for response in responses if response.status in (429, 503)]
        if limited:
            for response in limited:
                respect_retry_after(runs, response)
            note_limit(runs)
            raise Pause(f"Facebook HTTP {limited[0].status}. Resume when available.")
        if not nav or nav.status in (401, 403) or await check_login_failed(page):
            raise Pause("Check access to the group and the Facebook login in code/login.py.")
        if nav.status != 200 or group_post_url_parts(page.url) != (GROUP_ID, pid):
            return "page_unavailable"
        # The initial Story can be embedded in the page or delivered by GraphQL.
        texts = await page.locator('script[type="application/json"]').all_text_contents()
        for response in responses:
            if "graphql" in urlsplit(response.url).path and response.status == 200:
                body = await asyncio.wait_for(response.text(), 10)
                texts.extend(body.splitlines())
        payloads = []
        for text in texts:
            try:
                data = json.loads(text)
            except (ValueError, RecursionError):
                continue
            if is_rate_error(data):
                if shared:
                    shared.throttled.set()
                note_limit(runs)
                raise Pause("Facebook search limit. Resume when available.")
            payloads.append(data)
        return inspect_payloads(payloads, pid, caption)
    finally:
        await page.close()


def batch(root, db, accepted, retry, limit):
    deferred = dict(db.execute("SELECT id, checked FROM deferred"))
    candidates = []
    for pid, row, status in classified(root):
        if status != "pending_photo_check" or pid in accepted or (pid in deferred) != retry:
            continue
        candidates.append((pid, row))
        if not retry and len(candidates) == limit:
            break
    if retry:
        candidates.sort(key=lambda pair: deferred[pair[0]])
    return candidates[:limit]


async def process(tasks, db, progress, context, runs, *, shared=None):
    counts = Counter()
    failures = 0
    for index, (pid, row) in enumerate(tasks, 1):
        if shared and (shared.stopped() or len(shared.seen) >= shared.target):
            break
        if shared and pid in shared.seen:
            continue
        if index > 1:
            await asyncio.sleep(3)
        if shared:
            if shared.stopped() or len(shared.seen) >= shared.target:
                break
            if pid in shared.seen:
                continue
            if cooldown_until(runs) > time.time():
                raise Pause("Facebook cooldown active")
            shared.checked += 1
        else:
            check_cooldown(runs)
        try:
            options = {"shared": shared} if shared else {}
            status = await asyncio.wait_for(check_page(context, pid, row["caption"], runs, **options), 50)
        except (BrowserError, TimeoutError):
            status = "page_error"
        # The other worker may have accepted this ID while the URL was loading.
        # Recheck and commit without yielding, just like the search collector.
        if shared and (status == "skipped" or pid in shared.seen or len(shared.seen) >= shared.target):
            continue
        if status == "verified":
            progress.append(pid, f"{GROUP_URL}posts/{pid}/", row["caption"],
                            author=row["author"], date=row["date"])
            if shared:
                shared.seen.add(pid)
                shared.accepted += 1
            db.execute("DELETE FROM deferred WHERE id=?", (pid,))
        else:
            db.execute("INSERT OR REPLACE INTO deferred VALUES(?,?,?)", (pid, status, time.time()))
        db.commit()
        counts[status] += 1
        print(f"[{index}/{len(tasks)}] {pid} {status}", flush=True)
        failures = failures + 1 if status in ("story_unavailable", "page_error", "page_unavailable") else 0
        if failures >= 3:
            raise Pause("Three pages could not be read. Check access and the page format.")
    print(dict(counts))


async def verify(root, args, *, preserve=None):
    runs = root / PHOTO_RUNS
    folder = runs / "yc2_legacy_verified"
    folder.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(runs / "keyword_cycle.sqlite3", timeout=0)) as lock, \
         closing(sqlite3.connect(folder / "review.sqlite3")) as db:
        lock.execute("BEGIN IMMEDIATE")
        db.execute("CREATE TABLE IF NOT EXISTS deferred(id TEXT PRIMARY KEY, reason TEXT, checked REAL)")
        progress = Progress(folder / "posts.jsonl", GROUP_URL)
        # Recover rows saved just before a crash, including other photo runs.
        if history_post_files(runs):
            publish(runs, preserve=preserve)
        elif (runs / "merged_posts.jsonl").exists() and (runs / "merged_posts.jsonl").stat().st_size:
            raise ValueError("Photo source files missing. Restore the photo runs before merging.")
        tasks = batch(root, db, progress.ids, args.retry, args.limit)
        if not tasks:
            print("No eligible posts in this queue. Use --retry for previously deferred IDs.")
            return
        check_cooldown(runs)
        cookies = json.loads((root / "cookies.json").read_text(encoding="utf-8-sig"))
        before = progress.total
        try:
            async with async_playwright() as pw:
                browser = await pw.chromium.launch(headless=not args.show, chromium_sandbox=True)
                try:
                    context = await browser.new_context()
                    await context.add_cookies(cookies)
                    await process(tasks, db, progress, context, runs)
                finally:
                    await browser.close()
        finally:
            if progress.total > before:
                report = publish(runs, preserve=preserve)
                print(f"Newly verified: {progress.total - before}. Merged complete posts: {report['complete_posts']:,}.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--limit", type=int, default=10, help="maximum permalinks checked this run")
    parser.add_argument("--show", action="store_true")
    parser.add_argument("--retry", action="store_true", help="recheck deferred IDs only, oldest first")
    args = parser.parse_args()
    if args.limit < 1:
        parser.error("--limit must be positive")
    try:
        asyncio.run(verify(ROOT, args))
    except (Pause, KeyboardInterrupt) as exc:
        print(f"PAUSED | {str(exc) or 'Interrupted'}. Saved rows are kept.")
    except BrowserError:
        parser.exit(1, "Browser error. Check Chromium installation and refresh the session via code/login.py.\n")
    except (ValueError, OSError, sqlite3.Error) as exc:
        parser.exit(1, f"Cannot verify: {exc}\n")


if __name__ == "__main__":
    main()

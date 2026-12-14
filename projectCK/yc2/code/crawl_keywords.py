"""Crawl group searches in parallel, checkpointing and merging one keyword-year at a time."""

import argparse
import asyncio
import hashlib
import json
import os
import re
import sqlite3
from contextlib import closing
from datetime import datetime
from pathlib import Path
from urllib.parse import urlencode

from playwright.async_api import Error as BrowserError, TimeoutError as BrowserTimeoutError, async_playwright

from crawler import check_login_failed, extract_yc2_metadata, nested_object
from validate_yc2 import validate
from yc2_progress import Progress, facebook_post_id, group_post_url_parts


GROUP_ID = "322453387859386"
GROUP_URL = f"https://www.facebook.com/groups/{GROUP_ID}/"
DATE_LABEL = re.compile(r"^(Date posted|Ngày đăng)$", re.IGNORECASE)
MAX_CONCURRENT_KEYWORDS = 10
DEFAULT_CONCURRENCY = 1


class FacebookLoginRequired(BrowserError):
    def __init__(self):
        super().__init__("Facebook requires login. Run code/login.py and resume with the same command.")


def add_concurrency_option(parser):
    parser.add_argument(
        "--concurrency", type=int, choices=range(1, MAX_CONCURRENT_KEYWORDS + 1),
        default=DEFAULT_CONCURRENCY, metavar="N",
        help=f"maximum open search sessions, 1–{MAX_CONCURRENT_KEYWORDS} (default: {DEFAULT_CONCURRENCY})",
    )


def save_json(path, data):
    temp = path.with_suffix(".tmp")
    with temp.open("w", encoding="utf-8") as target:
        json.dump(data, target, ensure_ascii=False, indent=2)
        target.write("\n")
        target.flush()
        os.fsync(target.fileno())
    temp.replace(path)


def stories(value):
    if isinstance(value, dict):
        if value.get("__typename") == "Story" and value.get("creation_time") and "comet_sections" in value:
            yield value
            return
        for child in value.values():
            yield from stories(child)
    elif isinstance(value, list):
        for child in value:
            yield from stories(child)


def search_page_flags(payload):
    if not isinstance(payload, dict):
        return set()
    info = payload.get("page_info")
    if isinstance(info, dict) and isinstance(info.get("has_next_page"), bool):
        return {info["has_next_page"]}
    flags = set()
    for key, value in payload.items():
        if key not in {"edges", "node", "story", "feed_unit", "comet_sections"}:
            flags.update(search_page_flags(value))
    return flags


def append_unique(source, export):
    added = set()
    with source.open("rb") as rows, export.output.open("ab") as target:
        for line in rows:
            row = json.loads(line)
            pid = facebook_post_id(row["post_id"])
            if pid in export.ids or pid in added:
                continue
            target.write(line.rstrip(b"\r\n") + b"\n")
            added.add(pid)
        target.flush()
        os.fsync(target.fileno())
    export.ids.update(added)
    return len(added)


def validate_complete(path):
    report = validate(path, GROUP_ID)
    if report["errors"] or report["rows"] != report["complete_posts"]:
        raise ValueError(f"Invalid or incomplete posts: {path}: {report}")
    return report


def log_year(folder, message):
    with (folder / "crawl.log").open("a", encoding="utf-8") as log:
        log.write(f"{datetime.now().isoformat(timespec='seconds')} {message}\n")
    print(message, flush=True)


def keyword_folder(output, keyword):
    key = hashlib.sha256(keyword.encode("utf-8")).hexdigest()[:20]
    return output / "shards" / key


def load_year_checkpoint(checkpoint):
    return json.loads(checkpoint.read_text(encoding="utf-8")) if checkpoint.exists() else {}


def year_merged(state):
    return state.get("status") == "merged" and state.get("verified_end") is True


def pending_years(output, keyword, years):
    folder = keyword_folder(output, keyword)
    pending = {}
    for year in years:
        state = load_year_checkpoint(folder / str(year) / "checkpoint.json")
        if not year_merged(state):
            pending[year] = state.get("deferred_reason")
    return pending


async def crawl_year(context, keyword, year, progress, checkpoint, state, seen, throttled):
    page = await context.new_page()
    pending = set()
    responses = 0
    failed_pages = 0
    explicit_end = False

    async def capture(response):
        nonlocal responses, failed_pages, explicit_end
        request = response.request
        request_data = request.post_data or ""
        if "graphql" not in response.url or "SearchCometResults" not in request_data:
            return
        if response.status == 429:
            throttled.set()
            return
        if response.status != 200:
            failed_pages += 1
            return
        body = await response.text()
        try:
            payloads = [json.loads(line) for line in body.splitlines() if line.strip()]
        except json.JSONDecodeError:
            failed_pages += 1
            return
        if any(error.get("code") == 1675004
               for item in payloads if isinstance(item, dict) for error in (item.get("errors") or [])
               if isinstance(error, dict)):
            throttled.set()
            return
        if not payloads or any(isinstance(item, dict) and item.get("errors") for item in payloads):
            failed_pages += 1
            return
        if "ParallelFetchQuery" not in request_data:
            flags = set().union(*(search_page_flags(item) for item in payloads))
            if flags == {False}:
                explicit_end = True
        responses += 1
        for payload in payloads:
            for story in stories(payload):
                pid = facebook_post_id(story.get("post_id"))
                if not pid or pid in seen or group_post_url_parts(story.get("permalink_url")) != (GROUP_ID, pid):
                    continue
                author, date = extract_yc2_metadata(story)
                caption = (nested_object(story, "comet_sections", "content", "story", "message").get("text")
                           or nested_object(story, "message").get("text"))
                if author and date and date[:4] == str(year) and isinstance(caption, str) and caption.strip():
                    progress.append(pid, f"{GROUP_URL}posts/{pid}/", caption, author=author, date=date)
                    seen.add(pid)

    def listen(response):
        if "SearchCometResults" in (response.request.post_data or ""):
            pending.add(asyncio.create_task(capture(response)))

    def save_progress():
        state["posts"] = progress.total
        save_json(checkpoint, state)

    try:
        await page.goto(f"{GROUP_URL}search/?{urlencode({'q': keyword})}", wait_until="domcontentloaded", timeout=45000)
        if await check_login_failed(page):
            raise FacebookLoginRequired()
        try:
            await page.get_by_text(DATE_LABEL).first.click(timeout=15000)
        except BrowserTimeoutError:
            if await check_login_failed(page):
                raise FacebookLoginRequired() from None
            screenshot = checkpoint.with_name("date_filter.png")
            try:
                await page.screenshot(path=str(screenshot), timeout=5000)
                print(f"{keyword} {year}: date filter diagnostic saved to {screenshot}", flush=True)
            except BrowserError:
                pass
            raise
        page.on("response", listen)
        await page.get_by_text(str(year), exact=True).first.click(timeout=5000)
        await page.get_by_label(re.compile(rf"(Date posted|Ngày đăng).*{year}", re.IGNORECASE)).first.wait_for(timeout=10000)
        await page.wait_for_timeout(3500)
        idle = 0
        while idle < 5 and not throttled.is_set():
            before = await page.evaluate("[window.scrollY, document.documentElement.scrollHeight]")
            await page.mouse.move(780, 540)
            await page.mouse.wheel(0, 2800)
            await page.wait_for_timeout(2400)
            ready = {task for task in pending if task.done()}
            pending.difference_update(ready)
            await asyncio.gather(*ready)
            after = await page.evaluate("[window.scrollY, document.documentElement.scrollHeight]")
            idle = idle + 1 if before == after else 0
            state["scrolls"] += 1
            save_progress()
        page.remove_listener("response", listen)
        await asyncio.gather(*pending)
        if await check_login_failed(page):
            raise FacebookLoginRequired()
        if throttled.is_set():
            raise BrowserError("Facebook rate limit exceeded. Wait before resuming this round.")
        if not responses:
            raise BrowserError("No successful search response after setting the year filter")
        if failed_pages or not explicit_end:
            raise BrowserError(f"Search end not verified (failed responses: {failed_pages}); checkpoint kept for replay")
        state["status"] = "collected"
        state["verified_end"] = True
        save_progress()
    finally:
        await page.close()
        await asyncio.gather(*pending, return_exceptions=True)


async def run(args):
    payload = json.loads(args.keywords.read_text(encoding="utf-8-sig"))
    keywords = list(dict.fromkeys(row["keyword"].strip() for row in payload["keywords"] if row["keyword"].strip()))
    if not keywords:
        raise ValueError("The keyword file contains no keywords")
    args.output.mkdir(parents=True, exist_ok=True)
    # One process owns the shards and merged export. The OS releases the lock on interruption.
    with closing(sqlite3.connect(args.output / "writer.sqlite3", timeout=0)) as lock:
        lock.execute("BEGIN IMMEDIATE")
        await collect_all(args, keywords)


async def collect_all(args, keywords):
    export = Progress(args.output / "posts.jsonl", GROUP_URL)
    if args.base.resolve() == export.output.resolve() or args.base.resolve().is_relative_to(args.output.resolve()):
        raise ValueError("The base file must be outside the output directory")
    validate_complete(args.base)
    seen = set(export.ids)
    if args.new_only:
        seen.update(Progress(args.base, GROUP_URL, dry_run=True).ids)
        export.output.touch(exist_ok=True)
    else:
        append_unique(args.base, export)
        seen.update(export.ids)
    for path in args.output.glob("shards/*/*/posts.jsonl"):
        seen.update(Progress(path, GROUP_URL).ids)
    years = range(args.newest_year, args.oldest_year - 1, -1)
    work = {keyword: pending_years(args.output, keyword, years) for keyword in keywords}

    def save_retry_queue():
        deferred = []
        for keyword in keywords:
            for year, reason in pending_years(args.output, keyword, years).items():
                if reason:
                    deferred.append({"keyword": keyword, "year": year, "reason": reason})
        save_json(args.output / "retry_queue.json", {"deferred": deferred})
        return len(deferred)

    pending_keywords = sorted(
        (keyword for keyword in keywords if work[keyword]),
        key=lambda keyword: all(work[keyword].values()),
    )
    if not pending_keywords:
        print("All keyword-years already verified and merged.", flush=True)
        save_retry_queue()
        save_json(args.output / "validation.json", validate_complete(export.output))
        return

    concurrency = min(len(pending_keywords), args.concurrency)
    print(f"Loaded {len(seen):,} known posts; {len(pending_keywords)} unfinished of {len(keywords)} keywords; "
          f"concurrent search limit: {concurrency}.", flush=True)
    cookies = json.loads(args.cookies.read_text(encoding="utf-8-sig"))
    throttled = asyncio.Event()
    login_required = asyncio.Event()

    async def keyword_session(browser, keyword):
        shard = keyword_folder(args.output, keyword)
        context = await browser.new_context(viewport={"width": 1280, "height": 800})
        await context.add_cookies(cookies)
        finished_keyword = True
        try:
            # During a resume, give untried years precedence over previously deferred years.
            for year in sorted(work[keyword], key=lambda year: bool(work[keyword][year])):
                if throttled.is_set() or login_required.is_set():
                    return False
                folder = shard / str(year)
                folder.mkdir(parents=True, exist_ok=True)
                checkpoint = folder / "checkpoint.json"
                state = load_year_checkpoint(checkpoint) or dict(
                    keyword=keyword, year=year, status="crawling", scrolls=0, posts=0,
                )
                if year_merged(state):
                    continue
                progress = Progress(folder / "posts.jsonl", GROUP_URL)
                if state["status"] != "collected" or not state.get("verified_end"):
                    state["scrolls"] = 0
                    state["status"] = "crawling"
                    save_json(checkpoint, state)
                    try:
                        await crawl_year(context, keyword, year, progress, checkpoint, state, seen, throttled)
                    except FacebookLoginRequired as error:
                        login_required.set()
                        log_year(folder, f"{keyword} {year}: {error}")
                        return False
                    except (BrowserError, json.JSONDecodeError) as error:
                        reason = "rate_limit" if throttled.is_set() else "search_error"
                        state.update(status="crawling", posts=progress.total, deferred_reason=reason)
                        save_json(checkpoint, state)
                        log_year(folder, f"{keyword} {year}: deferred ({reason}): {error}")
                        if throttled.is_set() or login_required.is_set():
                            return False
                        finished_keyword = False
                        continue
                progress.output.touch(exist_ok=True)
                log_year(folder, f"{keyword} {year}: checkpoint saved; {progress.total} new posts; validating.")
                report = validate_complete(progress.output)
                save_json(folder / "validation.json", report)
                added = append_unique(progress.output, export)
                state.update(status="merged", merged_total=export.total)
                state.pop("deferred_reason", None)
                save_json(checkpoint, state)
                log_year(folder, f"{keyword} {year}: merged +{added}; total {export.total:,}.")
        finally:
            await context.close()
        return finished_keyword

    async with async_playwright() as playwright:
        slots = asyncio.Semaphore(concurrency)

        async def with_slot(word):
            async with slots:
                if throttled.is_set() or login_required.is_set():
                    return False
                browser = await playwright.chromium.launch(headless=not args.show, chromium_sandbox=True)
                try:
                    return await keyword_session(browser, word)
                finally:
                    await browser.close()

        finished = await asyncio.gather(*(with_slot(word) for word in pending_keywords))
    deferred = save_retry_queue()
    if deferred:
        print(f"Saved {deferred} deferred keyword-years to {args.output / 'retry_queue.json'}.", flush=True)
    save_json(args.output / "validation.json", validate_complete(export.output))
    if login_required.is_set():
        raise SystemExit(str(FacebookLoginRequired()))
    if throttled.is_set():
        raise SystemExit("Facebook rate limit exceeded. Wait before resuming the saved round.")
    if not all(finished):
        raise SystemExit("Some searches were interrupted. Run the same command to resume.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--keywords", type=Path, default=Path("keyword/keywords.json"))
    parser.add_argument("--base", type=Path, default=Path(".runs/yc2_parallel_50000/posts.jsonl"))
    parser.add_argument("--output", type=Path, default=Path(".runs/yc2_keyword_search"))
    parser.add_argument("--cookies", type=Path, default=Path("cookies.json"))
    parser.add_argument("--oldest-year", "--start-year", type=int, default=2012,
                        help="last year to scan (default: 2012, the group's creation year)")
    parser.add_argument("--newest-year", type=int, default=datetime.now().year,
                        help="first year to scan (default: current year)")
    add_concurrency_option(parser)
    parser.add_argument("--show", action="store_true")
    parser.add_argument("--new-only", action="store_true", help="use the base for duplicate checks without copying its posts")
    args = parser.parse_args()
    if not 2004 <= args.oldest_year <= args.newest_year <= datetime.now().year:
        parser.error("years must satisfy 2004 <= oldest <= newest <= current year")
    asyncio.run(run(args))


if __name__ == "__main__":
    main()

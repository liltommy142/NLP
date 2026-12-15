"""Crawl group searches in parallel, checkpointing and merging one keyword-year at a time."""

import argparse
import asyncio
import hashlib
import json
import os
import re
import sqlite3
import time
from contextlib import closing, nullcontext
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlencode

from playwright.async_api import Error as BrowserError, TimeoutError as BrowserTimeoutError, async_playwright

from core.crawler import check_login_failed, extract_yc2_metadata, nested_object, request_variables, yc2_post_id, yc2_caption
from core.layout import CRAWL, ensure_layout
from core.yc2_browser import chromium, load_cookies, new_context
from core.yc2_filter import post_issue
from core.search_stats import refresh
from merge_runs import publish, validate
from core.yc2_progress import (PHOTO_RUNS, Progress, accept_post, clean_path, facebook_post_id, check_cooldown, cooldown_until,
                          is_rate_error, respect_retry_after)


GROUP_ID = "322453387859386"
GROUP_URL = f"https://www.facebook.com/groups/{GROUP_ID}/"
DATE_LABEL = re.compile(r"^(Date posted|Ngày đăng)$", re.IGNORECASE)
MAX_CONCURRENT_KEYWORDS = 10
DEFAULT_CONCURRENCY = 1
DEFERRED_EXIT = 3
TARGET_EXIT = 4
RATE_LIMIT_EXIT = 5
LOCAL_COOLDOWN = 3600
MAX_CONSECUTIVE_LIMITS = 3
DEFAULT_TARGET = 200_000
MAX_LOCAL_FAILURES = 3
YEAR_TIMEOUT = 900
MAX_STALE_SCROLLS = 20
RESPONSE_TIMEOUT = 15


class TargetReached(Exception):
    """Stop mid-page without marking the year complete."""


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
        if value.get("__typename") == "Story" and ("comet_sections" in value or value.get("post_id")):
            yield value
            return
        for child in value.values():
            yield from stories(child)
    elif isinstance(value, list):
        for child in value:
            yield from stories(child)


def search_connections(payload):
    """Only known search-result connections may confirm the end of a year."""
    data = nested_object(payload, "data")
    for path in (("results",), ("search_results",), ("search_serp", "see_more_query"),
                 ("search_serp", "results"), ("serpResponse", "results"),
                 ("serpResponse", "see_more_query"), ("search", "results")):
        connection = nested_object(data, *path)
        if connection:
            yield connection
    # Deferred GraphQL fragments can carry their connection path separately.
    path = payload.get("path") if isinstance(payload, dict) else None
    if isinstance(path, list) and path and path[-1] in ("results", "see_more_query") and (
        len(path) == 1 or path[:-1] in (["search_serp"], ["serpResponse"], ["search"])
    ):
        yield data


def verified_search_end(pages):
    if not pages or pages[0][0]:
        return False
    cursors = set()
    for (cursor, info), (following, _) in zip(pages, pages[1:]):
        if info.get("has_next_page") is not True or not following or following in cursors:
            return False
        if info.get("end_cursor") != following:
            return False
        cursors.add(following)
    return pages[-1][1].get("has_next_page") is False


def append_unique(source, export):
    added = set()
    with source.open("rb") as rows, export.output.open("ab") as target:
        for line in rows:
            row = json.loads(line)
            pid = facebook_post_id(row["post_id"])
            if not row.get("author") or not row.get("date") or pid in export.ids or pid in added:
                continue
            target.write(line.removeprefix(b"\xef\xbb\xbf").rstrip(b"\r\n") + b"\n")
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
    pages = []

    filtered = False
    initial_requests = []
    cooldown = getattr(progress, "cooldown_dir", checkpoint.parent)

    def rate_limited(response, signal, *, selected=False):
        respect_retry_after(cooldown, response)
        state["limit_signal"] = signal
        # Before the year filter there is no individual year to defer.
        # An explicit Retry-After applies to all sessions sharing this crawler.
        if getattr(progress, "stop_on_limit", False) or not selected or cooldown_until(cooldown) > time.time():
            throttled.set()

    def limited():
        return throttled.is_set() or bool(state.get("limit_signal"))

    def observe_request(request):
        if not filtered and "graphql" in request.url:
            initial_requests.append(request)

    async def capture(response, selected):
        nonlocal responses, failed_pages
        request = response.request
        request_data = request.post_data or ""
        if "graphql" not in response.url or "SearchCometResults" not in request_data:
            return
        variables = request_variables(request_data)
        query = nested_object(variables, "args").get("text") or variables.get("query")
        if isinstance(query, str) and query.strip() != keyword:
            return
        if variables.get("year") and str(variables["year"]) != str(year):
            return
        group = variables.get("groupID") or variables.get("groupId") or variables.get("group_id")
        if group and str(group) != GROUP_ID:
            return
        page_info = {}
        if selected and "ParallelFetchQuery" not in request_data:
            pages.append((variables.get("cursor"), page_info))
        # Keep intact GraphQL fragments even when another line is truncated
        # or Facebook returns partial data alongside an error.
        try:
            body = await asyncio.wait_for(response.text(), RESPONSE_TIMEOUT)
        except (BrowserError, TimeoutError, UnicodeError):
            failed_pages += int(selected)
            return
        payloads = []
        damaged = response.status != 200
        for line in body.splitlines():
            if not line.strip():
                continue
            try:
                item = json.loads(line)
            except json.JSONDecodeError:
                damaged = True
                continue
            if not isinstance(item, dict):
                damaged = True
                continue
            if is_rate_error(item):
                rate_limited(response, "GraphQL 1675004", selected=selected)
            if item.get("errors"):
                damaged = True
            payloads.append(item)
        if not selected:
            return
        if damaged or not payloads:
            failed_pages += 1
        if not payloads:
            return
        for payload in payloads:
            for connection in search_connections(payload):
                info = nested_object(connection, "page_info")
                if isinstance(info.get("has_next_page"), bool):
                    if page_info and page_info != info:
                        failed_pages += 1
                    page_info.update(info)
        responses += 1
        for payload in payloads:
            for story in stories(payload.get("data")):
                progress.counts["stories"] += 1
                pid = yc2_post_id(story, story.get("post_id") or story.get("id"), GROUP_ID)
                if not pid:
                    progress.counts["invalid_identity"] += 1
                    continue
                if pid in seen:
                    progress.counts["duplicates"] += 1
                    continue
                author, date = extract_yc2_metadata(story)
                caption = yc2_caption(story)
                reason = post_issue(story, caption)
                if reason:
                    progress.counts[reason] += 1
                elif not author or not date:
                    progress.counts["missing_author"] += int(not author)
                    progress.counts["missing_date"] += int(not date)
                elif date[:4] != str(year):
                    progress.counts["wrong_year"] += 1
                else:
                    if len(seen) >= getattr(progress, "target", DEFAULT_TARGET):
                        raise TargetReached
                    if not accept_post(progress, seen, pid, f"{GROUP_URL}posts/{pid}/", caption,
                                       author=author, date=date):
                        progress.counts["duplicates"] += 1
                    if len(seen) >= getattr(progress, "target", DEFAULT_TARGET):
                        raise TargetReached

    def listen(response):
        if "graphql" not in response.url:
            return
        search = "SearchCometResults" in (response.request.post_data or "")
        selected = search and filtered and response.request not in initial_requests
        if response.status == 429:
            rate_limited(response, "HTTP 429 (GraphQL)", selected=selected)
        elif response.status == 503 and getattr(response, "headers", {}).get("retry-after"):
            rate_limited(response, "HTTP 503 (GraphQL)")
        if search:
            pending.add(asyncio.create_task(capture(response, selected)))

    def save_progress():
        state["posts"] = progress.total
        save_json(checkpoint, state)

    page.on("request", observe_request)
    page.on("response", listen)
    listening = True
    try:
        navigation = await page.goto(f"{GROUP_URL}search/?{urlencode({'q': keyword})}", wait_until="domcontentloaded", timeout=45000)
        if navigation and navigation.status == 429:
            rate_limited(navigation, "HTTP 429 (navigation)")
        elif navigation and navigation.status == 503 and getattr(navigation, "headers", {}).get("retry-after"):
            rate_limited(navigation, "HTTP 503 (navigation)")
        if limited():
            raise BrowserError("Facebook rate limit while opening search")
        if await check_login_failed(page):
            raise FacebookLoginRequired()
        if navigation and isinstance(navigation.status, int) and navigation.status >= 500:
            raise BrowserError(f"Search page unavailable (HTTP {navigation.status})")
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
        if limited():
            raise BrowserError("Facebook rate limit before year selection")
        filtered = True
        await page.get_by_text(str(year), exact=True).first.click(timeout=5000)
        await page.get_by_label(re.compile(rf"(Date posted|Ngày đăng).*{year}", re.IGNORECASE)).first.wait_for(timeout=10000)
        await page.wait_for_timeout(3500)
        idle = stale = 0
        last_count = 0
        while idle < 5 and not limited() and not failed_pages:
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
            completed_pages = sum(bool(info) for _, info in pages)
            stale = stale + 1 if completed_pages == last_count else 0
            last_count = completed_pages
            if stale >= MAX_STALE_SCROLLS:
                raise BrowserTimeoutError("No new search page during 20 scrolls")
        page.remove_listener("response", listen)
        listening = False
        await asyncio.gather(*pending)
        if await check_login_failed(page):
            raise FacebookLoginRequired()
        if limited():
            raise BrowserError("Facebook rate limit on search.")
        if not responses and not failed_pages:
            raise BrowserError("No successful search response after setting the year filter")
        if failed_pages or not verified_search_end(pages):
            raise BrowserError(f"Search end not verified (failed responses: {failed_pages}); checkpoint kept for replay")
        state["status"] = "collected"
        state["verified_end"] = True
        save_progress()
    except (BrowserError, TimeoutError):
        # A filter/scroll action can fail while already received results are being read.
        # Their body reads are bounded by RESPONSE_TIMEOUT. Do not open another page yet.
        if listening:
            page.remove_listener("response", listen)
            listening = False
            await asyncio.gather(*pending)
        raise
    finally:
        if listening:
            page.remove_listener("response", listen)
        page.remove_listener("request", observe_request)
        for task in pending:
            if not task.done():
                task.cancel()
        await asyncio.gather(*pending, return_exceptions=True)
        await asyncio.wait_for(page.close(), 15)


async def run(args):
    if hasattr(args, "year_plan"):
        keywords = list(args.year_plan)
    else:
        payload = json.loads(args.keywords.read_text(encoding="utf-8-sig"))
        keywords = list(dict.fromkeys(row["keyword"].strip() for row in payload["keywords"] if row["keyword"].strip()))
    if not keywords:
        raise ValueError("The keyword file contains no keywords")
    args.output.mkdir(parents=True, exist_ok=True)
    # One process owns the shards and merged export. The OS releases the lock on interruption.
    with closing(sqlite3.connect(args.output / "writer.sqlite3", timeout=0)) as lock:
        lock.execute("BEGIN IMMEDIATE")
        try:
            await collect_all(args, keywords)
        finally:
            try:
                refresh(args.output)
            except (OSError, sqlite3.Error, ValueError) as error:
                print(f"Could not update keyword_stats.csv: {error}. Rebuild with code/core/search_stats.py.", flush=True)


async def collect_all(args, keywords):
    export = Progress(args.output / "posts.jsonl", GROUP_URL)
    if args.base.resolve() == export.output.resolve() or args.base.resolve().is_relative_to(args.output.resolve()):
        raise ValueError("The base file must be outside the output directory")
    base_report = validate(args.base, GROUP_ID)
    if base_report["errors"]:
        raise ValueError(f"Invalid base file: {args.base}: {base_report['examples']}")
    target = getattr(args, "target", DEFAULT_TARGET)
    seen = set(export.ids)
    if export.total != export.complete_total:
        raise ValueError("Incomplete keyword export. Rebuild from the year files before resuming.")
    export.output.touch(exist_ok=True)
    if args.new_only:
        with args.base.open(encoding="utf-8-sig") as src:
            for line in src:
                row = json.loads(line)
                if row["author"] and row["date"]:
                    seen.add(facebook_post_id(row["post_id"]))
    else:
        append_unique(args.base, export)
        seen.update(export.ids)
    for path in args.output.glob("shards/*/*/posts.jsonl"):
        previous = Progress(path, GROUP_URL)
        if previous.complete_total != previous.total:
            raise ValueError(f"Incomplete keyword shard: {path}")
        seen.update(previous.ids)
    registry = getattr(args, "registry", None)
    if registry is not None:
        seen = registry
    if len(seen) >= target:
        for path in args.output.glob("shards/*/*/posts.jsonl"):
            append_unique(path, export)
        save_json(args.output / "validation.json", validate_complete(export.output))
        print(f"Target reached: {len(seen):,} complete posts.", flush=True)
        if getattr(args, "cycle_worker", False):
            raise SystemExit(TARGET_EXIT)
        return
    if hasattr(args, "year_plan"):
        schedule = args.year_plan
    else:
        years = range(args.newest_year, args.oldest_year - 1, -1)
        schedule = dict.fromkeys(keywords, years)
    work = {word: pending_years(args.output, word, years) for word, years in schedule.items()}

    # A retry may cover only a subset of this directory's keywords.
    other = []
    for path in args.output.glob("shards/*/*/checkpoint.json"):
        saved = load_year_checkpoint(path)
        if saved.get("keyword") and saved.get("deferred_reason") and not year_merged(saved):
            if saved["year"] not in schedule.get(saved["keyword"], ()):
                other.append({"keyword": saved["keyword"], "year": saved["year"], "reason": saved["deferred_reason"]})

    def save_retry_queue():
        deferred = [{"keyword": word, "year": year, "reason": reason}
                    for word, remaining in work.items() for year, reason in remaining.items() if reason]
        save_json(args.output / "retry_queue.json", {"deferred": other + deferred})
        return len(deferred)

    # Snapshot the two passes. A failure cannot be retried in the same invocation.
    batches = [{}, {}]
    for word, remaining in work.items():
        for year, reason in remaining.items():
            if reason:
                state = load_year_checkpoint(keyword_folder(args.output, word) / str(year) / "checkpoint.json")
                if reason == "review_required" and not getattr(args, "retry_review", False):
                    continue
                if state.get("retry_after", 0) > time.time():
                    continue
            batches[int(bool(reason))].setdefault(word, []).append(year)
    pending_keywords = [word for word in keywords if work[word]]
    save_retry_queue()
    if not pending_keywords:
        print("All keyword-years already verified and merged.", flush=True)
        save_json(args.output / "validation.json", validate_complete(export.output))
        return

    if not any(batches):
        print("No pairs due yet. Check retry_queue.json and keyword_stats.csv.", flush=True)
        if getattr(args, "cycle_worker", False):
            raise SystemExit(DEFERRED_EXIT)
        raise SystemExit("Only deferred searches remain. Check retry_queue.json and retry times.")
    concurrency = min(len(pending_keywords), args.concurrency)
    print(f"Loaded {len(seen):,} known posts; {len(pending_keywords)} unfinished of {len(keywords)} keywords; "
          f"concurrent search limit: {concurrency}.", flush=True)
    cooldown = args.output.parent if args.output.parent.name in (".runs", CRAWL) else args.output
    if getattr(args, "cycle_worker", False) and cooldown_until(cooldown) > time.time():
        raise SystemExit(RATE_LIMIT_EXIT)
    check_cooldown(cooldown)
    cookies = load_cookies(args.cookies)
    throttled = registry.throttled if registry is not None else asyncio.Event()
    login_required = asyncio.Event()
    stalled = asyncio.Event()
    reached = asyncio.Event()
    consecutive_errors = 0
    consecutive_limits = 0

    def stopped():
        return len(seen) >= target or any(event.is_set() for event in (throttled, login_required, stalled, reached))

    async def keyword_session(browser, keyword, scheduled):
        nonlocal consecutive_errors, consecutive_limits
        keyword_limits = 0
        shard = keyword_folder(args.output, keyword)
        context = await new_context(browser, cookies, "search", viewport={"width": 1280, "height": 800})
        try:
            for index, year in enumerate(scheduled):
                if stopped():
                    return
                folder = shard / str(year)
                folder.mkdir(parents=True, exist_ok=True)
                checkpoint = folder / "checkpoint.json"
                state = load_year_checkpoint(checkpoint) or dict(
                    keyword=keyword, year=year, status="crawling", scrolls=0, posts=0,
                )
                if year_merged(state):
                    continue
                progress = Progress(folder / "posts.jsonl", GROUP_URL)
                progress.target = target
                progress.cooldown_dir = cooldown
                progress.stop_on_limit = getattr(args, "stop_on_limit", False)
                if state["status"] != "collected" or not state.get("verified_end"):
                    state.update(keyword=keyword, year=year, scrolls=0)
                    start = time.monotonic()
                    if registry is not None:
                        registry.log(f"Starting {keyword} {year}")
                    initial_posts = progress.total
                    state.update(status="crawling", verified_end=False, attempts=state.get("attempts", 0) + 1)
                    state.pop("retry_after", None)
                    state.pop("limit_signal", None)
                    save_json(checkpoint, state)
                    try:
                        await asyncio.wait_for(
                            crawl_year(context, keyword, year, progress, checkpoint, state, seen, throttled),
                            YEAR_TIMEOUT,
                        )
                        consecutive_errors = consecutive_limits = keyword_limits = 0
                    except TargetReached:
                        reached.set()
                        state.update(posts=progress.total, status="crawling", verified_end=False)
                        save_json(checkpoint, state)
                        return
                    except FacebookLoginRequired as error:
                        login_required.set()
                        work[keyword][year] = "login_required"
                        state.update(posts=progress.total, deferred_reason="login_required")
                        save_json(checkpoint, state)
                        save_retry_queue()
                        log_year(folder, f"{keyword} {year}: {error}")
                        return
                    except (BrowserError, json.JSONDecodeError, TimeoutError) as error:
                        gained = progress.total - initial_posts
                        if throttled.is_set() or state.get("limit_signal"):
                            reason = "rate_limit"
                            consecutive_limits = 0 if gained else consecutive_limits + 1
                            keyword_limits += 1
                            deadline = cooldown_until(cooldown)
                            state["retry_after"] = deadline if deadline > time.time() else time.time() + LOCAL_COOLDOWN
                            if getattr(args, "stop_on_limit", False):
                                throttled.set()
                            if consecutive_limits >= MAX_CONSECUTIVE_LIMITS:
                                print("Repeated rate limits across searches. Saving the batch.", flush=True)
                                throttled.set()
                        elif gained:
                            consecutive_limits = keyword_limits = 0
                            reason = "partial_search"
                            consecutive_errors = 0
                            state["local_failures"] = 0
                            if getattr(args, "cycle_worker", False):
                                state["retry_after"] = int(time.time()) + 600
                        else:
                            consecutive_limits = keyword_limits = 0
                            reason = "search_error"
                            consecutive_errors += 1
                            if consecutive_errors >= 5:
                                stalled.set()
                            failures = state.get("local_failures", 0) + 1
                            state["local_failures"] = failures
                            if failures >= MAX_LOCAL_FAILURES:
                                reason = "review_required"
                            elif getattr(args, "cycle_worker", False):
                                state["retry_after"] = int(time.time()) + 600 * failures
                        work[keyword][year] = reason
                        state.update(status="crawling", verified_end=False, posts=progress.total, deferred_reason=reason)
                        save_json(checkpoint, state)
                        save_retry_queue()
                        # Publishing the valid subset does not certify the end of this year.
                        if progress.total:
                            validate_complete(progress.output)
                            append_unique(progress.output, export)
                        detail = state.get("limit_signal", str(error) or type(error).__name__)
                        if state.get("retry_after"):
                            due = datetime.fromtimestamp(
                                state["retry_after"], timezone.utc,
                            ).astimezone().isoformat(timespec="seconds")
                            detail += f" (retry after {due})"
                        log_year(folder, f"{keyword} {year}: saved +{gained} ({progress.total} total), "
                                         f"deferred ({reason}): {detail}")
                        if stopped():
                            return
                        if keyword_limits >= 2 and index + 1 < len(scheduled):
                            # Give other keywords a turn before the remaining untried years.
                            return scheduled[index + 1:]
                        continue
                    finally:
                        state["seconds"] = round(state.get("seconds", 0) + time.monotonic() - start, 3)
                        state["measured_posts"] = state.get("measured_posts", 0) + progress.total - initial_posts
                        state["posts"] = progress.total
                        state["counts"] = dict(Counter(state.get("counts", {})) + progress.counts)
                        save_json(checkpoint, state)
                if not state.get("verified_end"):
                    raise ValueError(f"Unverified year cannot be merged: {keyword} {year}")
                progress.output.touch(exist_ok=True)
                log_year(folder, f"{keyword} {year}: checkpoint saved; {progress.total} new posts; validating.")
                report = validate_complete(progress.output)
                save_json(folder / "validation.json", report)
                added = append_unique(progress.output, export)
                state.update(status="merged", merged_total=export.total)
                was_deferred = state.pop("deferred_reason", None)
                save_json(checkpoint, state)
                work[keyword].pop(year, None)
                if was_deferred:
                    save_retry_queue()
                log_year(folder, f"{keyword} {year}: merged +{added}; total {export.total:,}.")
        finally:
            await asyncio.wait_for(context.close(), 30)

    # W1 owns one browser across batches. Standalone commands own their browser here.
    shared_browser = registry.browser if registry is not None else None
    async with (nullcontext() if shared_browser is not None else async_playwright()) as playwright:
        slots = asyncio.Semaphore(concurrency)

        async def with_slot(word, scheduled):
            async with slots:
                if stopped():
                    return
                if shared_browser is not None:
                    return await keyword_session(shared_browser, word, scheduled)
                async with chromium(playwright, args.show) as browser:
                    return await keyword_session(browser, word, scheduled)

        async def searches():
            for batch in batches:
                while batch and not stopped():
                    if concurrency == 1 and getattr(args, "companion", None) is not None:
                        remaining = [await with_slot(word, years) for word, years in batch.items()]
                    else:
                        remaining = await asyncio.gather(*(with_slot(word, years) for word, years in batch.items()))
                    batch = {word: years for word, years in zip(batch, remaining) if years}

        companion = getattr(args, "companion", None)
        if companion is None:
            await searches()
        else:
            # Both collectors share one event loop and canonical ID set. Wait
            # for both to close their writers before recovery publishes a batch.
            # One Chromium process, separate contexts. Neither worker closes the other's browser.
            async with chromium(playwright, args.show) as shared_browser:
                tasks = [asyncio.create_task(searches()), asyncio.create_task(
                    companion(shared_browser, cookies, seen, stopped, target, throttled))]
                try:
                    await asyncio.gather(*tasks)
                finally:
                    for task in tasks:
                        task.cancel()
                    await asyncio.gather(*tasks, return_exceptions=True)
    deferred = save_retry_queue()
    if deferred:
        print(f"Saved {deferred} deferred keyword-years to {args.output / 'retry_queue.json'}.", flush=True)
    save_json(args.output / "validation.json", validate_complete(export.output))
    if reached.is_set() or len(seen) >= target:
        for path in args.output.glob("shards/*/*/posts.jsonl"):
            append_unique(path, export)
        save_json(args.output / "validation.json", validate_complete(export.output))
        print(f"Target reached: {len(seen):,} complete posts.", flush=True)
        if getattr(args, "cycle_worker", False):
            raise SystemExit(TARGET_EXIT)
        return
    if login_required.is_set():
        raise SystemExit(str(FacebookLoginRequired()))
    if throttled.is_set():
        if getattr(args, "cycle_worker", False):
            raise SystemExit(RATE_LIMIT_EXIT)
        raise SystemExit("Facebook rate limit exceeded. Wait before resuming the saved round.")
    if stalled.is_set():
        raise SystemExit("Five consecutive search failures. Check connectivity and year filters before resuming.")
    if deferred:
        if getattr(args, "cycle_worker", False):
            raise SystemExit(DEFERRED_EXIT)
        raise SystemExit("Some searches were interrupted. Run the same command to resume.")


def main():
    photos = Path(__file__).resolve().parents[1] / PHOTO_RUNS
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target", type=int, default=DEFAULT_TARGET)
    parser.add_argument("--keywords", type=Path, default=Path("keyword/keywords.json"))
    parser.add_argument("--base", type=Path, default=clean_path(photos))
    parser.add_argument("--output", type=Path, default=photos / "yc2_keyword_search")
    parser.add_argument("--cookies", type=Path, default=Path("cookies.json"))
    parser.add_argument("--oldest-year", "--start-year", type=int, default=2012,
                        help="last year to scan (default: 2012, the group's creation year)")
    parser.add_argument("--newest-year", type=int, default=datetime.now().year,
                        help="first year to scan (default: current year)")
    parser.add_argument("--cycle-worker", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--retry-review", action="store_true", help="retry searches parked after repeated local errors")
    add_concurrency_option(parser)
    parser.add_argument("--show", action="store_true")
    parser.add_argument("--new-only", action="store_true", help="use the base for duplicate checks without copying its posts")
    args = parser.parse_args()
    if not 1 <= args.target <= DEFAULT_TARGET:
        parser.error("--target must be between 1 and 200000")
    if not 2004 <= args.oldest_year <= args.newest_year <= datetime.now().year:
        parser.error("years must satisfy 2004 <= oldest <= newest <= current year")
    ensure_layout(photos)
    if ((args.base.resolve() != clean_path(photos) and not args.base.resolve().is_relative_to(photos))
            or args.output.resolve().parent != photos):
        parser.error("Use final_valid/clean.jsonl or a filtered base and a run directory under .runs/new_crawl.")
    if args.base.resolve() == clean_path(photos) and not args.base.exists():
        photos.mkdir(parents=True, exist_ok=True)
        args.base.touch()
    try:
        asyncio.run(run(args))
    finally:
        if not args.cycle_worker and args.output.name.startswith("yc2_") and args.output.is_dir():
            publish(photos)


if __name__ == "__main__":
    main()

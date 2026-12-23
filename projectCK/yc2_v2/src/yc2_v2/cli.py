from __future__ import annotations

import argparse
import asyncio
import json
import math
import sqlite3
import sys
import time
from dataclasses import replace
from datetime import datetime
from pathlib import Path

from playwright.async_api import Error as BrowserError

from .backup import backup, check_backup
from .browser import doctor
from .checkpoint import WriterLock
from .config import AppConfig, load_config
from .console import Console
from .crawler import run_collection
from .export import export_merged, export_store, validate_store
from .legacy import import_archives, preview_archives, sources
from .logging import configure_logging
from .metrics import discovery_stats
from .models import CrawlPlan, SessionState
from .policy import CrawlStopped, PageBudgetExhausted, RateLimited
from .storage import Store
from .workers import KEYWORDS, Options, run_workers


def _print(value: object) -> None:
    print(json.dumps(value, ensure_ascii=False, indent=2, default=str))


def _report(console: Console, store: Store, goal: int, code: int, *, workers_result: str | None = None) -> int:
    status = store.status()
    workers = workers_result is not None
    reason = workers_result if workers else status["last_session"]["reason"]
    if console.pretty:
        console.finish(status, reason, goal, paused=bool(code))
    else:
        if code and (workers or status["last_session"]["state"] == SessionState.PAUSED):
            print(f"PAUSED: {reason}", file=sys.stderr)
        _print(status | {("workers_result" if workers else "result"): reason})
    return code


def run_session(config: AppConfig, store: Store, plan: CrawlPlan, logger, show: bool) -> tuple[int, bool]:
    """Return the exit code and whether the stop was a planned page boundary."""
    page_limit = False
    try:
        if store.count >= plan.goal:
            reason = "target reached"
        elif store.cursor(plan.stream)[1]:
            reason = "feed already ended"
        else:
            reason = asyncio.run(run_collection(config, store, plan, logger, show=show))
        state = SessionState.COMPLETED if store.count >= plan.goal else SessionState.STOPPED
    except CrawlStopped as exc:
        reason = str(exc)
        state = SessionState(exc.state)
        page_limit = isinstance(exc, PageBudgetExhausted)
        if page_limit and store.count >= plan.goal:
            state, reason, page_limit = SessionState.COMPLETED, "target reached", False
    except BrowserError:
        # Playwright errors can include request or session data.
        reason = "Chromium unavailable or disconnected. Check doctor, then resume."
        state = SessionState.PAUSED
    except KeyboardInterrupt:
        store.finish_session(plan.session_id, SessionState.STOPPED, "Interrupted")
        raise
    except Exception as exc:
        store.finish_session(plan.session_id, SessionState.FAILED, type(exc).__name__)
        raise
    store.finish_session(plan.session_id, state, reason)
    if state == SessionState.PAUSED:
        store.event("warning", "paused", reason)
    return (0 if state == SessionState.COMPLETED else 2), page_limit


def sync_archives(config: AppConfig, store: Store, logger) -> None:
    archives = sources(config)
    if archives:
        summary = import_archives(store, archives)
        logger.info("Legacy archives synchronized", extra={"fields": summary})


LIMIT_DELAYS = (300, 600, 1200, 2400, 3600)


def _wait_for_access(until: float, logger) -> None:
    remaining = math.ceil(until - time.time())
    if remaining > 0:
        logger.warning("waiting for Facebook cooldown", extra={"fields": {
            "seconds": remaining, "retry_at": datetime.fromtimestamp(until).astimezone().isoformat(timespec="seconds"),
        }})
        time.sleep(remaining)


def paired_collection(config: AppConfig, args: argparse.Namespace) -> int:
    limit = config.crawl.max_pages_per_run
    secondary = args.secondary_cookies
    if secondary and (args.mode != "new" or args.feed_pages == 0 or args.searches == 0):
        raise ValueError("--secondary-cookies requires --mode new with feed and keyword search enabled")
    if args.idle_batches < 1:
        raise ValueError("--idle-batches must be positive")
    if args.mode == "review" and (args.keyword or args.feed_pages or args.searches):
        raise ValueError("--mode review only checks URLs. Omit --feed-pages, --searches and --keyword")
    if args.mode == "new" and args.urls:
        raise ValueError("--mode new does not check URLs. Omit --urls or use --mode mixed")
    pages, searches, urls = args.feed_pages, args.searches, args.urls
    if urls is None:
        urls = 0 if args.mode == "new" else min(5, limit)
    if pages is None:
        # Before --mode, specifying keywords/searches selected keyword-only discovery.
        legacy_search = args.mode == "mixed" and (args.keyword or searches is not None)
        pages = 0 if args.mode == "review" or legacy_search else min(5, limit)
    if searches is None:
        searches = 1 if args.mode == "mixed" or args.keyword or secondary else 0
    counts = (pages, searches, urls)
    if not all(0 <= n <= limit for n in counts) or not any(counts):
        raise ValueError(f"Use 0 to {limit} feed pages, searches and URLs per batch, with at least one enabled")
    keywords = tuple(dict.fromkeys(term.strip() for term in (args.keyword or KEYWORDS)))
    if any(not term or len(term) > 80 or not term.isprintable() for term in keywords):
        raise ValueError("Each keyword must contain 1 to 80 printable characters")
    options = Options(searches, urls, keywords, args.auto, feed_pages=pages,
                      mode=args.mode, idle_batches=args.idle_batches, secondary_cookies=secondary)
    console = Console(args.log_format, args.show_posts)
    logger = configure_logging(config.paths.logs, verbose=args.verbose, pretty=console.pretty)
    show = args.show or not config.browser.headless
    limited = 0
    while True:
        with WriterLock(config.paths.session), Store(
            config.paths.database, config.group_id, on_insert=console.on_insert
        ) as store:
            until = float(store.meta("cooldown_until", "0"))
            if not args.wait_on_limit:
                store.check_cooldown()
            if until <= time.time() or store.count >= config.target_posts:
                if store.count >= config.target_posts:
                    return _report(console, store, config.target_posts, 0, workers_result="target reached")
                if not limited:
                    sync_archives(config, store, logger)
                if args.wait_on_limit:
                    options = replace(options, limit_delay=LIMIT_DELAYS[limited])
                before = store.count
                checkpoint = store.cursor("feed_chronological")
                use_feed = pages and not checkpoint[1]
                console.start(limited + 1, before, config.target_posts,
                              config.feed_url("feed_chronological") if use_feed else config.group_url,
                              bool(checkpoint[0]) if use_feed else None)
                retry = False
                code = 0
                try:
                    reason = asyncio.run(run_workers(config, store, options, logger, show=show))
                except RateLimited as exc:
                    limited += 1
                    code, reason = 2, str(exc)
                    until = float(store.meta("cooldown_until", "0"))
                    retry = (args.wait_on_limit and limited < len(LIMIT_DELAYS)
                             and store.count < config.target_posts and until > time.time())
                    logger.warning("Facebook rate limit", extra={"fields": {
                        "reason": reason, "limited_sessions": limited, "will_retry": retry,
                        "max_limited_sessions": len(LIMIT_DELAYS) if args.wait_on_limit else 1,
                        "added_to_posts": store.count - before, "total": store.count,
                        "feed_advanced": store.cursor("feed_chronological") != checkpoint,
                        "cooldown_until": until,
                    }})
                except CrawlStopped as exc:
                    code, reason = 2, str(exc)
                except BrowserError:
                    code, reason = 2, "Chromium disconnected or timed out. Check doctor and rerun workers."
                if not retry:
                    return _report(console, store, config.target_posts, code, workers_result=reason)
        # Both tabs, Chromium and the writer lock have been released. Recheck
        # the persisted deadline under the lock before starting any new request.
        _wait_for_access(until, logger)


def run_crawler(config: AppConfig, args: argparse.Namespace, *, resume: bool) -> int:
    config.paths.session.mkdir(parents=True, exist_ok=True)
    console = Console(args.log_format, args.show_posts)
    logger = configure_logging(config.paths.logs, verbose=args.verbose, pretty=console.pretty)
    with WriterLock(config.paths.session), Store(
        config.paths.database, config.group_id, on_insert=console.on_insert
    ) as store:
        store.check_cooldown()
        sync_archives(config, store, logger)
        if resume:
            plan = store.resume_session()
        else:
            amount = args.limit if args.limit is not None else config.crawl.max_posts_per_run
            if amount <= 0:
                raise ValueError("--limit must be positive")
            goal = min(store.count + amount, config.target_posts)
            stream = "feed_chronological" if args.order == "chronological" else "feed"
            plan = store.start_session(goal, config.crawl.max_pages_per_run, config.crawl.max_minutes_per_run,
                                       stream=stream)
        show = args.show or not config.browser.headless
        empty_sessions = 0
        boundaries = {store.cursor(plan.stream)[0]}
        while True:
            before = store.count
            cursor, ended = store.cursor(plan.stream)
            if before < plan.goal and not ended:
                console.start(plan.session_id, before, plan.goal, config.feed_url(plan.stream), bool(cursor))
            result, page_limit = run_session(config, store, plan, logger, show)
            cursor, ended = store.cursor(plan.stream)
            total = store.count
            if not (args.auto and page_limit and not ended and total < plan.goal):
                break
            empty_sessions = empty_sessions + 1 if total == before else 0
            if not cursor or cursor in boundaries or empty_sessions >= 3:
                reason = "Repeated checkpoint" if not cursor or cursor in boundaries else "No new posts in 3 sessions"
                store.finish_session(plan.session_id, SessionState.STOPPED, reason)
                break
            store.check_cooldown()
            boundaries.add(cursor)
            logger.info("Page budget reached. Continuing from checkpoint", extra={"fields": {
                "session": plan.session_id, "total": total, "goal": plan.goal,
            }})
            plan = store.start_session(plan.goal, plan.max_pages, plan.max_minutes, stream=plan.stream)
        return _report(console, store, plan.goal, result)


def merge(config: AppConfig, args: argparse.Namespace) -> int:
    groups = [config.group_id]
    if args.both:
        pair = ("322453387859386", "1419233735117325")
        if config.group_id not in pair:
            raise ValueError("--both is only available for the two YC2 groups")
        groups.extend(group for group in pair if group != config.group_id)
    roots = args.root or ([] if args.input else [config.paths.root.parent])
    paths = sources(config, args.input, roots, databases=True)
    if args.list:
        _print({"database": config.paths.database, "groups": groups, "inputs": paths})
        return 0
    reports = {}
    folder = config.paths.runs / "merged"
    with WriterLock(config.paths.session):
        for group in groups:
            database = config.paths.database
            if group != config.group_id:
                database = config.paths.runs / "groups" / group / "crawler.sqlite3"
            with Store(database, group) as store:
                report = import_archives(store, paths)
                expected = report["unique_known_ids"]
                result = export_merged(store, folder, expected)
                reports[group] = report | result
    if not any(report["rows"] for report in reports.values()):
        raise ValueError("No valid posts found in SQLite or selected archives.")
    _print(reports if args.both else reports[config.group_id])
    return 0


def execute(args: argparse.Namespace) -> int:
    config = load_config(args.config)
    if args.command == "backup":
        _print(backup(config))
        return 0
    if args.command == "check-backup":
        _print(check_backup(config, args.folder))
        return 0
    if args.command == "workers":
        return paired_collection(config, args)
    if args.command == "doctor":
        print(asyncio.run(doctor(config, show=args.show or not config.browser.headless)))
        return 0
    if args.command == "plan":
        _print({
            "group_id": config.group_id,
            "group_url": config.group_url,
            "default_feed_url": config.feed_url("feed_chronological"),
            "target_posts": config.target_posts,
            "default_run_posts": config.crawl.max_posts_per_run,
            "max_pages": config.crawl.max_pages_per_run,
            "max_minutes": config.crawl.max_minutes_per_run,
            "database": config.paths.database,
            "automatic_archives": sources(config),
        })
        return 0
    if args.command in {"run", "resume"}:
        return run_crawler(config, args, resume=args.command == "resume")
    if args.command == "merge":
        return merge(config, args)
    if args.command == "import-legacy":
        if args.trust_archive and (not args.input or args.root):
            raise ValueError("--trust-archive requires explicit --input JSONL files")
        paths = sources(config, args.input, args.root)
        if not paths:
            raise ValueError("No legacy JSONL files found. Specify --input FILE or --root FOLDER.")
        if args.dry_run:
            _print(preview_archives(config, paths, trust_archive=args.trust_archive))
            return 0
        with WriterLock(config.paths.session), Store(config.paths.database, config.group_id) as store:
            _print(import_archives(store, paths, trust_archive=args.trust_archive))
        return 0
    with Store(config.paths.database, config.group_id) as store:
        if args.command == "status":
            _print(store.status())
        elif args.command == "stats":
            _print(discovery_stats(store))
        elif args.command == "validate":
            _print(validate_store(store, verified_only=args.verified_only))
        elif args.command == "export":
            print(export_store(store, config.paths.exports, verified_only=args.verified_only,
                               group_filename=args.group_filename))
        return 0


def parser() -> argparse.ArgumentParser:
    root = argparse.ArgumentParser(description="YC2 V2 single-group collector")
    root.add_argument("--config", type=Path, default=Path.cwd() / "config.toml")
    root.add_argument("--verbose", action="store_true")
    commands = root.add_subparsers(dest="command", required=True)
    commands.add_parser("plan")
    commands.add_parser("status")
    commands.add_parser("stats", help="Compare unseen IDs per hour and known-ID percentages by source")
    for name in ("validate", "export"):
        commands.add_parser(name).add_argument(
            "--verified-only", action="store_true", help="Select only posts with verified photo evidence")
    commands.choices["export"].add_argument("--group-filename", action="store_true",
                                          help="Name the exported JSONL posts_<group_id>.jsonl")
    commands.add_parser("backup", help="Back up the primary and secondary stores and test restoration")
    check = commands.add_parser("check-backup", help="Test restoring a snapshot without replacing live data")
    check.add_argument("folder", type=Path)
    pair = commands.add_parser("workers", help="Discover unseen posts and verify old photo evidence together")
    pair.add_argument("--mode", choices=("mixed", "new", "review"), default="mixed",
                      help="Mixed (default), find new IDs with the feed, or only verify old URLs")
    pair.add_argument("--idle-batches", type=int, default=3,
                      help="Stop automatic collection after this many batches without progress (default 3)")
    pair.add_argument("--feed-pages", type=int,
                      help="Chronological pages per batch (default up to 5, 0 for keyword mode)")
    pair.add_argument("--searches", type=int,
                      help="Keywords per batch (mixed defaults to 1, new to 0). Fallback when feed is enabled")
    pair.add_argument("--urls", type=int, help="Permalinks per batch (up to 5 by default, 0 in new mode)")
    pair.add_argument("--keyword", action="append", help="Use custom keywords instead of defaults (repeatable)")
    pair.add_argument("--secondary-cookies", type=Path,
                      help="Use a second account for keyword search alongside the feed in new mode")
    pair.add_argument("--show", action="store_true")
    pair.add_argument("--auto", action="store_true", help="Continue while making progress and access is allowed")
    pair.add_argument("--wait-on-limit", action="store_true",
                      help="Wait out a saved cooldown and stop after five rate-limited sessions")
    legacy = commands.add_parser("import-legacy", help="Index legacy JSONL for this group offline")
    combined = commands.add_parser("merge", help="Unify old archives and the active V2 database offline")
    combined.add_argument("--both", action="store_true", help="Process both YC2 groups separately")
    combined.add_argument("--list", action="store_true", help="List inputs without writing any data")
    for command in (legacy, combined):
        command.add_argument("--input", type=Path, action="append", help="Specific archive (repeatable)")
        command.add_argument("--root", type=Path, action="append", help="Scan a folder recursively (repeatable)")
    legacy.add_argument("--dry-run", action="store_true", help="Report projected counts on a temporary snapshot")
    legacy.add_argument("--trust-archive", action="store_true",
                        help="Accept records in explicit JSONL inputs without revisiting their URLs")
    doctor_cmd = commands.add_parser("doctor")
    doctor_cmd.add_argument("--show", action="store_true")
    run = commands.add_parser("run")
    run.add_argument("--order", choices=("chronological", "default"), default="chronological",
                     help="Feed order for a new session. Resume preserves the original order")
    run.add_argument("--limit", type=int, help="Additional posts, capped at group.target_posts")
    resume = commands.add_parser("resume")
    for command in (pair, run, resume):
        command.add_argument("--log-format", choices=("auto", "pretty", "json"), default="auto",
                             help="Vietnamese console in a terminal, JSON when redirected (default: auto)")
        command.add_argument("--show-posts", action="store_true",
                             help="Preview newly saved date, author and Han text on the pretty console only")
    for command in (run, resume):
        command.add_argument("--show", action="store_true")
        command.add_argument("--auto", action="store_true",
                             help="Start the next session only on a page limit, keeping the same goal")
    return root


def main() -> int:
    args = parser().parse_args()
    console = Console(getattr(args, "log_format", "json"), False)
    try:
        return execute(args)
    except KeyboardInterrupt:
        if console.pretty:
            console.write("⏹ Đã dừng · Các bài ghi thành công vẫn được lưu")
        else:
            print("Stopped. Completed transactions are saved.", file=sys.stderr)
        return 130
    except BrowserError:
        if console.pretty:
            console.write("❌ Chromium không khởi động được hoặc không nhận cookie · Chạy doctor để kiểm tra")
        else:
            print("YC2 V2: Chromium could not start or accept cookies. Check the local setup.", file=sys.stderr)
        return 1
    except (ValueError, OSError, sqlite3.Error, CrawlStopped) as exc:
        if console.pretty:
            console.error(str(exc))
        else:
            print(f"YC2 V2: {exc}", file=sys.stderr)
        return 1

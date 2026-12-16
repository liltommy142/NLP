from __future__ import annotations

import argparse
import asyncio
import json
import sqlite3
import sys
from pathlib import Path

from .browser import doctor
from .checkpoint import WriterLock
from .config import AppConfig, load_config
from .crawler import run_collection
from .export import export_store, validate_store
from .logging import configure_logging
from .models import SessionState
from .policy import AuthenticationRequired, BudgetExhausted, CrawlStopped, RateLimited
from .storage import Store


ROOT = Path(__file__).resolve().parents[2]


def _print(value: object) -> None:
    print(json.dumps(value, ensure_ascii=False, indent=2, default=str))


def run_crawler(config: AppConfig, args: argparse.Namespace, *, resume: bool) -> int:
    config.paths.session.mkdir(parents=True, exist_ok=True)
    logger = configure_logging(config.paths.logs, verbose=args.verbose)
    with WriterLock(config.paths.session), Store(config.paths.database, config.group_id) as store:
        store.check_cooldown()
        if resume:
            plan = store.resume_session()
        else:
            amount = args.limit if args.limit is not None else config.crawl.max_posts_per_run
            if amount <= 0:
                raise ValueError("--limit must be positive")
            goal = min(store.count + amount, config.target_posts)
            plan = store.start_session(goal, config.crawl.max_pages_per_run, config.crawl.max_minutes_per_run)
        try:
            show = args.show or not config.browser.headless
            reason = asyncio.run(run_collection(config, store, plan, logger, show=show))
            complete = store.count >= plan.goal
            state = SessionState.COMPLETED if complete else SessionState.STOPPED
            store.finish_session(plan.session_id, state, reason)
            _print(store.status() | {"result": reason})
            return 0 if complete else 2
        except (AuthenticationRequired, RateLimited) as exc:
            store.finish_session(plan.session_id, SessionState.PAUSED, str(exc))
            store.event("error", "paused", str(exc), error=type(exc).__name__)
            print(f"PAUSED: {exc}", file=sys.stderr)
            return 2
        except BudgetExhausted as exc:
            store.finish_session(plan.session_id, SessionState.STOPPED, str(exc))
            _print(store.status() | {"result": str(exc)})
            return 2
        except BaseException as exc:
            state = SessionState.STOPPED if isinstance(exc, KeyboardInterrupt) else SessionState.FAILED
            store.finish_session(plan.session_id, state, str(exc) or type(exc).__name__)
            raise


def execute(args: argparse.Namespace) -> int:
    config = load_config(args.config)
    if args.command == "doctor":
        print(asyncio.run(doctor(config, show=args.show or not config.browser.headless)))
        return 0
    if args.command == "plan":
        _print({
            "group_id": config.group_id,
            "group_url": config.group_url,
            "target_posts": config.target_posts,
            "default_run_posts": config.crawl.max_posts_per_run,
            "max_pages": config.crawl.max_pages_per_run,
            "max_minutes": config.crawl.max_minutes_per_run,
            "database": config.paths.database,
        })
        return 0
    if args.command in {"run", "resume"}:
        return run_crawler(config, args, resume=args.command == "resume")
    with Store(config.paths.database, config.group_id) as store:
        if args.command == "status":
            _print(store.status())
        elif args.command == "validate":
            _print(validate_store(store))
        elif args.command == "export":
            print(export_store(store, config.paths.exports))
        return 0


def parser() -> argparse.ArgumentParser:
    root = argparse.ArgumentParser(description="YC2 V2 single-group collector")
    root.add_argument("--config", type=Path, default=ROOT / "config.toml")
    root.add_argument("--verbose", action="store_true")
    commands = root.add_subparsers(dest="command", required=True)
    commands.add_parser("plan")
    commands.add_parser("status")
    commands.add_parser("validate")
    commands.add_parser("export")
    doctor_cmd = commands.add_parser("doctor")
    doctor_cmd.add_argument("--show", action="store_true")
    run = commands.add_parser("run")
    run.add_argument("--limit", type=int)
    run.add_argument("--show", action="store_true")
    resume = commands.add_parser("resume")
    resume.add_argument("--show", action="store_true")
    return root


def main() -> int:
    args = parser().parse_args()
    try:
        return execute(args)
    except KeyboardInterrupt:
        print("Stopped safely. Use resume to continue the saved goal.", file=sys.stderr)
        return 130
    except (ValueError, OSError, sqlite3.Error, CrawlStopped) as exc:
        print(f"YC2 V2: {exc}", file=sys.stderr)
        return 1

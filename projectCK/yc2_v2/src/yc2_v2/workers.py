"""Chronological discovery, keyword fallback and URL review share one session."""

from __future__ import annotations

import asyncio
import time
from collections import Counter
from contextlib import suppress
from dataclasses import dataclass, replace

from playwright.async_api import Error as BrowserError, async_playwright

from .browser import launch_context, load_cookies
from .config import AppConfig
from .crawler import LOGIN_PATH, FeedCollector, facebook_path
from .metrics import Discovery
from .models import CrawlPlan, ParsedPage, Post
from .permalink import verify_url
from .policy import AccessPolicy, AuthenticationRequired, CrawlStopped, PageBudgetExhausted, RateLimited
from .search import search_group
from .storage import Store
from .validation import validate_post

# Group searches use subject terms, never personal names harvested from the archive.
KEYWORDS = tuple("楷書 行書 隸書 草書 篆書 書法 作品 習作 毛筆 臨摹 金文 甲骨文 行草 章草 "
                 "小篆 隸書習作 瘦金體 書藝 臨帖 詩詞 春聯 題字 狂草 篆刻 硬筆 書畫".split())


@dataclass(frozen=True)
class Options:
    searches: int
    urls: int
    keywords: tuple[str, ...]
    auto: bool
    feed_pages: int = 0
    limit_delay: int | None = None


def next_keyword(store: Store, keywords: tuple[str, ...]) -> str | None:
    delayed = dict(store.db.execute("SELECT task,retry_after FROM worker_retry WHERE kind='search'"))
    now = time.time()
    return min((q for q in keywords if delayed.get(q, 0) <= now),
               key=lambda q: delayed.get(q, 0), default=None)


def defer(store: Store, kind: str, task: str, seconds: int) -> None:
    with store.db:
        store.db.execute("INSERT OR REPLACE INTO worker_retry VALUES(?,?,?)",
                         (kind, task, time.time() + seconds))


def next_review(store: Store) -> tuple[str, Post] | None:
    # Derive unfinished work from actual evidence. No duplicate queue of post bodies.
    pools = ("posts", "legacy_pending")
    if store.meta("next_review") == "legacy_pending":
        pools = pools[::-1]
    for pool in pools:
        row = store.db.execute(f"""
            SELECT p.post_id,p.url,p.caption,p.date,p.author FROM {pool} p
            LEFT JOIN worker_retry r ON r.kind='url' AND r.task=p.post_id
            WHERE NOT EXISTS (SELECT 1 FROM photo_evidence WHERE post_id=p.post_id)
              AND (r.task IS NULL OR r.retry_after<=?)
            ORDER BY r.retry_after LIMIT 1
        """, (time.time(),)).fetchone()
        if row:
            candidate = Post(*row)
            validate_post(candidate, store.group_id)
            return pool, candidate
    return None


def commit_new(store: Store, posts: tuple[Post, ...], target: int) -> tuple[int, int]:
    """Only unseen IDs enter through search. Verification owns the existing IDs."""
    fresh = {}
    for post in posts:
        validate_post(post, store.group_id)
        if post.photo_width is None:
            raise ValueError("Search result lacks photo evidence")
        if not store.db.execute("""
            SELECT 1 FROM posts WHERE post_id=?
            UNION ALL SELECT 1 FROM legacy_posts WHERE post_id=? LIMIT 1
        """, (post.post_id, post.post_id)).fetchone():
            fresh[post.post_id] = post
    page = ParsedPage(tuple(fresh.values()), (), None, False, True)
    result = store.commit_page(page, source="search", max_new=max(0, target - store.count))
    return result.new_posts, len(posts) - len(fresh)


def commit_review(store: Store, pool: str, candidate: Post, evidence: Post | None) -> str:
    # A feed commit can arrive while the other tab is loading this post.
    if not store.db.execute(
        "SELECT 1 FROM all_posts WHERE post_id=? AND state IN ('v2_unverified','pending_photo_check')",
        (candidate.post_id,),
    ).fetchone():
        return "already_processed"
    if evidence is None:
        defer(store, "url", candidate.post_id, 86400)
        outcome = "inconclusive"
    else:
        validate_post(evidence, store.group_id)
        if (evidence.photo_width is None or candidate.post_id != evidence.post_id
                or candidate.caption.split() != evidence.caption.split()):
            raise ValueError("Evidence does not match the requested post")
        verified = replace(candidate, photo_width=evidence.photo_width, photo_format=evidence.photo_format)
        result = store.commit_page(ParsedPage((verified,), (), None, False, True), source="url")
        outcome = "recovered" if result.inserted else "photo_backfilled"
    # Rotation is only a scheduling hint. The committed post or retry determines eligibility.
    with store.db:
        store.set_meta("next_review", "legacy_pending" if pool == "posts" else "posts")
    return outcome


class Pair:
    def __init__(self, config: AppConfig, store: Store, options: Options, logger):
        self.config = config
        self.store = store
        self.options = options
        self.logger = logger
        self.policy = AccessPolicy(store, config.crawl.max_pages_per_run, config.crawl.max_minutes_per_run,
                                   limit_delay=options.limit_delay)
        self.lock = asyncio.Lock()
        self.next_start = 0.0
        self.stop: CrawlStopped | None = None
        self.stop_signal = asyncio.Event()
        self.stats: Counter[str] = Counter()
        self.boundaries = {store.cursor("feed_chronological")[0]}
        self.search_sample = Discovery()

    def emit(self, message: str, **fields) -> None:
        self.logger.info(message, extra={"fields": {**fields, "total": self.store.count}})

    def inspect(self, response) -> None:
        # Interrupt the other tab before the first tab finishes reading a response body.
        path = facebook_path(response.url)
        if not path:
            return
        document = response.request.resource_type == "document"
        if document and LOGIN_PATH.search(path):
            self.stop = AuthenticationRequired("Facebook login or checkpoint required")
            self.stop_signal.set()
        elif response.status in (401, 403, 429, 503) and (document or path.rstrip("/") == "/api/graphql"):
            try:
                self.policy.inspect_response(response.status, response.headers)
            except CrawlStopped as exc:
                # A later 429 from the other tab must not turn a login wall into an automatic retry.
                if not isinstance(self.stop, AuthenticationRequired):
                    self.stop = exc
                self.stop_signal.set()

    def guard(self) -> None:
        if self.stop:
            raise self.stop
        # The other tab may already have saved a GraphQL cooldown while it closes.
        if float(self.store.meta("cooldown_until", "0")) > time.time():
            raise RateLimited(self.store.meta("cooldown_reason", "Facebook rate limit"))
        self.policy.check_budget()

    async def pace(self) -> None:
        # Only space out actions. Waiting for a result does not hold this lock.
        async with self.lock:
            self.guard()
            await asyncio.sleep(max(0, self.next_start - time.monotonic()))
            self.guard()
            self.next_start = time.monotonic() + self.config.crawl.page_pause_seconds

    def reached_goal(self) -> bool:
        return self.store.count >= self.config.target_posts

    def on_page(self, posts: tuple[Post, ...]) -> bool:
        self.guard()
        added, known = commit_new(self.store, posts, self.config.target_posts)
        self.search_sample.new_posts += added
        self.search_sample.known_ids += known
        self.stats.update(new_posts=added, known_ids=known)
        self.emit("search results", new_posts=added, known_ids=known)
        return not self.reached_goal()

    async def chronological(self, page) -> bool:
        """Allow keyword fallback only at end or after a verified batch without new IDs."""
        stream = "feed_chronological"
        if self.store.cursor(stream)[1]:
            return True
        plan = CrawlPlan(0, self.store.count, self.config.target_posts, self.options.feed_pages,
                         self.config.crawl.max_minutes_per_run, stream=stream)
        # Only the feed consumes its page budget. Both tabs share the cooldown and batch deadline.
        policy = AccessPolicy(self.store, plan.max_pages, plan.max_minutes, limit_delay=self.options.limit_delay)
        collector = FeedCollector(self.config, self.store, plan, policy, self.logger)
        self.emit("chronological feed started", max_pages=plan.max_pages)
        try:
            result = await collector.collect(page, pace=self.pace)
        except PageBudgetExhausted:
            result = "page budget reached"
        self.guard()
        sample = collector.sample
        self.stats.update(feed_pages=collector.received, new_posts=sample.new_posts,
                          known_ids=sample.known_ids, recovered=sample.recovered,
                          photo_backfilled=sample.photo_backfilled)
        if self.reached_goal():
            return False
        cursor, ended = self.store.cursor(stream)
        if not collector.received:
            raise CrawlStopped("No pagination confirmed. Initial HTML results saved, checkpoint retained.")
        if not ended and (not cursor or cursor in self.boundaries):
            raise CrawlStopped("Repeated chronological checkpoint")
        self.boundaries.add(cursor)
        self.emit("chronological batch", pages=collector.received, result=result)
        return ended or sample.new_posts == 0

    async def discover(self, page) -> None:
        if self.options.feed_pages and not await self.chronological(page):
            return
        for _ in range(self.options.searches):
            self.guard()
            keyword = next_keyword(self.store, self.options.keywords)
            if not keyword or self.reached_goal():
                break
            self.emit("search started")
            started = time.monotonic()
            self.search_sample = Discovery()
            count = None
            try:
                count = await search_group(page, self.config, self.policy, keyword,
                                           pace=self.pace, on_page=self.on_page)
            finally:
                if count is not None or self.search_sample.known_ids or self.search_sample.new_posts:
                    self.search_sample.record(self.store, self.logger, "search", time.monotonic() - started)
            self.guard()
            # A sample is never a claim that a keyword has been exhausted.
            defer(self.store, "search", keyword, 86400 if count else 3600)
            self.stats["searches"] += 1
            self.emit("search sampled", candidates=count)

    async def review(self, page) -> None:
        for _ in range(self.options.urls):
            self.guard()
            item = next_review(self.store)
            if not item or self.reached_goal():
                break
            pool, post = item
            await self.pace()
            if self.reached_goal():
                break
            evidence = await verify_url(page, self.config, self.policy, post)
            self.guard()
            if self.reached_goal() and pool == "legacy_pending":
                break
            outcome = commit_review(self.store, pool, post, evidence)
            self.stats["urls"] += 1
            self.stats[outcome] += 1
            self.emit("URL checked", pool=pool, outcome=outcome)

    async def batch(self, context) -> None:
        self.policy.started = time.monotonic()
        lanes = []
        tasks = []
        try:
            discovery = self.options.feed_pages or self.options.searches
            for enabled, worker in ((discovery, self.discover), (self.options.urls, self.review)):
                if enabled:
                    page = await context.new_page()
                    lanes.append((worker, page))
                    page.set_default_timeout(self.config.browser.navigation_timeout_seconds * 1000)
            self.guard()
            tasks = [asyncio.create_task(worker(page)) for worker, page in lanes]
            stop = asyncio.create_task(self.stop_signal.wait())
            tasks.append(stop)
            pending = set(tasks)
            while pending != {stop}:
                done, pending = await asyncio.wait(pending, return_when=asyncio.FIRST_COMPLETED)
                if self.stop:
                    raise self.stop
                for task in done:
                    task.result()
                if self.reached_goal():
                    break
        finally:
            for task in tasks:
                task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)
            for _, page in lanes:
                with suppress(BrowserError):
                    await page.close()
        self.guard()

    async def run(self, context) -> str:
        context.on("response", self.inspect)
        idle = 0
        try:
            while not self.reached_goal():
                self.stats.clear()
                try:
                    async with asyncio.timeout(self.config.crawl.max_minutes_per_run * 60):
                        await self.batch(context)
                except TimeoutError:
                    raise CrawlStopped("Worker time budget reached") from None
                self.emit("batch saved", **self.stats)
                if self.reached_goal():
                    break
                if not (self.stats["urls"] or self.stats["searches"] or self.stats["feed_pages"]):
                    return "no eligible work"
                if not self.options.auto:
                    return "batch finished"
                progressed = any(self.stats[k] for k in ("new_posts", "recovered", "photo_backfilled"))
                idle = 0 if progressed else idle + 1
                if idle >= 3:
                    raise CrawlStopped("No new ID or photo evidence in 3 batches")
            return "target reached"
        finally:
            context.remove_listener("response", self.inspect)


async def run_workers(config: AppConfig, store: Store, options: Options, logger, show: bool) -> str:
    store.check_cooldown()
    if store.count >= config.target_posts:
        return "target reached"
    try:
        cookies = load_cookies(config.paths.cookies)
    except ValueError as exc:
        raise AuthenticationRequired(str(exc)) from None
    async with async_playwright() as playwright:
        browser, context = await launch_context(playwright, config, cookies, show=show)
        try:
            return await Pair(config, store, options, logger).run(context)
        finally:
            with suppress(BrowserError):
                await browser.close()

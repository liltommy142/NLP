"""Chronological discovery, keyword fallback and URL review share one session."""

from __future__ import annotations

import asyncio
import time
from collections import Counter
from contextlib import suppress
from dataclasses import dataclass, replace
from pathlib import Path

from playwright.async_api import Error as BrowserError, async_playwright

from .browser import launch_context, load_cookies, new_cookie_context
from .config import AppConfig
from .crawler import LOGIN_PATH, FeedCollector, FeedReadError, cursor_tag, facebook_path
from .metrics import BatchMetrics, Discovery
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
    mode: str = "mixed"
    idle_batches: int = 3
    secondary_cookies: Path | None = None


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
              AND NOT EXISTS (SELECT 1 FROM trusted_archive_posts WHERE post_id=p.post_id)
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
        self.search_sample = Discovery()
        self.metrics = BatchMetrics()
        self.batch_no = 0
        self.collector: FeedCollector | None = None
        self.feed_tab = None
        self.feed_idle = False
        self.fallback = False
        self.search_misses = 0
        self.search_pause = float(store.meta("search_pause_until", "0")) if options.feed_pages else 0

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
            await self.check_feed()
            self.guard()
            self.next_start = time.monotonic() + self.config.crawl.page_pause_seconds

    async def check_feed(self) -> None:
        # HTTP 200 may contain a GraphQL limit even while the URL/search lane is active.
        # During collect(), the feed itself is the only reader of the queue.
        if self.feed_idle and self.collector and (self.collector.responses or self.collector.overflow):
            await self.collector.drain(stage_only=True)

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
        start, ended = self.store.cursor(stream)
        if ended:
            return True
        if self.collector is None:
            plan = CrawlPlan(0, self.store.count, self.config.target_posts, self.options.feed_pages,
                             self.config.crawl.max_minutes_per_run, stream=stream)
            # Only the feed consumes its page budget. Both tabs share cooldowns and the batch deadline.
            policy = AccessPolicy(self.store, plan.max_pages, plan.max_minutes, limit_delay=self.options.limit_delay)
            self.collector = FeedCollector(self.config, self.store, plan, policy, self.logger)
        collector = self.collector
        self.feed_idle = False
        self.emit("chronological feed started", max_pages=self.options.feed_pages, batch=self.batch_no,
                  continued=collector.bound_page is not None, start_tag=cursor_tag(start))
        try:
            result = await collector.collect(page, pace=self.pace, keep_open=self.options.auto)
        except PageBudgetExhausted:
            result = "page budget reached"
        finally:
            # The other lane may reach the goal and cancel this one after a successful commit.
            sample = collector.sample
            self.stats.update(feed_pages=collector.received, new_posts=sample.new_posts,
                              known_ids=sample.known_ids, recovered=sample.recovered,
                              photo_backfilled=sample.photo_backfilled)
            self.feed_idle = True
        self.guard()
        cursor, ended = self.store.cursor(stream)
        if ended:
            await collector.detach()
        self.emit("chronological batch", pages=collector.received, result=result, start_tag=cursor_tag(start),
                  checkpoint_tag="end" if ended else cursor_tag(cursor), feed_advanced=ended or start != cursor,
                  prefetched=len(collector.prefetched))
        if self.reached_goal():
            return False
        if not collector.received:
            raise CrawlStopped("No pagination confirmed. Initial HTML results saved, checkpoint retained.")
        if not ended and (not cursor or cursor == start):
            raise CrawlStopped("Repeated chronological checkpoint")
        return ended or sample.new_posts == 0

    async def discover(self, page) -> None:
        if self.options.feed_pages and not await self.chronological(page):
            return
        if not self.options.searches or self.search_pause > time.time():
            return
        if page is self.feed_tab:
            # Never navigate the active feed tab away. Borrow the URL tab once its work ends.
            self.fallback = next_keyword(self.store, self.options.keywords) is not None
            return
        await self.search_batch(page)

    async def search_batch(self, page) -> None:
        for _ in range(self.options.searches):
            self.guard()
            keyword = next_keyword(self.store, self.options.keywords)
            if not keyword or self.reached_goal():
                break
            self.emit("search started")
            started = time.perf_counter()
            self.search_sample = Discovery()
            count = None
            try:
                count = await search_group(page, self.config, self.policy, keyword,
                                           pace=self.pace, on_page=self.on_page)
            finally:
                if count is not None or self.search_sample.known_ids or self.search_sample.new_posts:
                    self.search_sample.record(self.store, self.logger, "search", time.perf_counter() - started)
            self.guard()
            # A sample is never a claim that a keyword has been exhausted.
            defer(self.store, "search", keyword, 86400 if count else 3600)
            self.stats["searches"] += 1
            self.emit("search sampled", candidates=count)
            self.search_misses = 0 if self.search_sample.new_posts else self.search_misses + 1
            if self.search_misses >= 3:
                self.search_misses = 0
                self.search_pause = time.time() + 3600
                if self.options.feed_pages:
                    with self.store.db:
                        self.store.set_meta("search_pause_until", self.search_pause)
                self.emit("search paused", seconds=3600, retry_at=self.search_pause)
                break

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

    async def batch(self, context, search_context=None) -> None:
        self.policy.started = time.monotonic()
        self.fallback = False
        pages = []
        tasks = []

        async def new_tab(browser_context=context):
            tab = await browser_context.new_page()
            pages.append(tab)
            tab.set_default_timeout(self.config.browser.navigation_timeout_seconds * 1000)
            return tab

        try:
            feed = self.options.feed_pages and not self.store.cursor("feed_chronological")[1]
            discovery = self.feed_tab
            search = self.options.searches and self.search_pause <= time.time()
            if discovery is None and (feed or (search and search_context is None)):
                discovery = await new_tab()
                if feed and self.options.auto:
                    self.feed_tab = discovery
            review = await new_tab() if self.options.urls else None
            self.guard()
            if discovery is not None:
                discover = self.discover if search_context is None else self.chronological
                tasks.append(asyncio.create_task(discover(discovery)))
            if search and search_context is not None:
                search_tab = await new_tab(search_context)
                tasks.append(asyncio.create_task(self.search_batch(search_tab)))
            if review is not None:
                tasks.append(asyncio.create_task(self.review(review)))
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
                if pending == {stop} and self.fallback:
                    self.fallback = False
                    await self.check_feed()
                    self.guard()
                    tab = review if review is not None else await new_tab()
                    tasks.append(asyncio.create_task(self.search_batch(tab)))
                    pending.add(tasks[-1])
        finally:
            for task in tasks:
                task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)
            for page in pages:
                if page is self.feed_tab:
                    continue
                with suppress(BrowserError):
                    await page.close()
            if self.feed_tab is not None and self.collector and self.collector.ended:
                with suppress(BrowserError):
                    await self.feed_tab.close()
                self.feed_tab = None
        await self.check_feed()
        self.guard()

    def progress_key(self) -> tuple[str, int]:
        if self.options.mode == "new":
            return "new IDs", self.stats["new_posts"]
        if not (self.options.feed_pages or self.options.searches):
            return "verified photos", self.stats["recovered"] + self.stats["photo_backfilled"]
        return "insertions", self.stats["new_posts"] + self.stats["recovered"]

    async def run(self, context, search_context=None) -> str:
        contexts = (context,) if search_context is None else (context, search_context)
        for browser_context in contexts:
            browser_context.on("response", self.inspect)
        idle = 0
        retry_available = self.options.auto
        try:
            while not self.reached_goal():
                self.stats.clear()
                self.batch_no += 1
                interrupted = False
                # On Python 3.12 for Windows a prefetched batch can fit inside one monotonic tick.
                started = time.perf_counter()
                try:
                    async with asyncio.timeout(self.config.crawl.max_minutes_per_run * 60):
                        try:
                            if search_context is None:
                                await self.batch(context)
                            else:
                                await self.batch(context, search_context)
                        except FeedReadError:
                            # batch() has joined both lanes. Do not retry navigation, authentication,
                            # rate limits, parsing, validation or database errors.
                            self.guard()
                            if (not retry_available or self.feed_tab is None or self.collector is None
                                    or self.collector.ended or self.reached_goal()):
                                raise
                            await self.collector.prepare_reopen()
                            await self.feed_tab.close()
                            self.feed_tab = None
                            self.guard()
                            retry_available = False
                            interrupted = True
                            self.emit("feed read retry", checkpoint_tag=cursor_tag(self.collector.cursor),
                                      pages_saved=self.collector.session_pages)
                except TimeoutError:
                    raise CrawlStopped("Worker time budget reached") from None
                if not (interrupted or self.stats["urls"] or self.stats["searches"] or self.stats["feed_pages"]
                        or self.reached_goal()):
                    return "no eligible work"
                goal, progress = self.progress_key()
                if progress:
                    idle = 0
                elif not interrupted:
                    idle += 1
                if self.collector and "feed_pages" in self.stats:
                    self.stats.update(self.collector.stats)
                    for field in ("feed_wait_ms", "feed_parse_ms", "feed_commit_ms"):
                        self.stats[field] = round(self.stats[field], 3)
                metrics = self.metrics.record(self.stats, time.perf_counter() - started,
                                              self.store.count, self.config.target_posts)
                reasons = dict(self.collector.reject_reasons) if self.collector and self.stats["feed_total"] else {}
                self.emit("batch saved", batch=self.batch_no, mode=self.options.mode, partial=interrupted,
                          idle_batches=idle,
                          idle_limit=self.options.idle_batches, feed_rejection_counts=reasons, **self.stats, **metrics)
                if "feed_pages" in self.stats:
                    self.logger.debug("feed timing", extra={"fields": {
                        "feed_wait_ms": self.stats["feed_wait_ms"], "feed_parse_ms": self.stats["feed_parse_ms"],
                        "feed_commit_ms": self.stats["feed_commit_ms"], "process_rss_mib": metrics["process_rss_mib"],
                    }})
                if self.reached_goal():
                    break
                if not self.options.auto:
                    return "batch finished"
                if idle >= self.options.idle_batches:
                    raise CrawlStopped(f"No {goal} in {idle} batches")
            return "target reached"
        finally:
            for browser_context in contexts:
                browser_context.remove_listener("response", self.inspect)
            if self.collector is not None:
                with suppress(BrowserError):
                    await self.collector.detach()
            if self.feed_tab is not None:
                with suppress(BrowserError):
                    await self.feed_tab.close()


async def run_workers(config: AppConfig, store: Store, options: Options, logger, show: bool) -> str:
    store.check_cooldown()
    if store.count >= config.target_posts:
        return "target reached"
    try:
        cookies = load_cookies(config.paths.cookies)
        secondary = load_cookies(options.secondary_cookies) if options.secondary_cookies else None
        if secondary is not None:
            accounts = [{item["value"] for item in jar if item["name"] == "c_user" and item["value"]}
                        for jar in (cookies, secondary)]
            if any(len(account) != 1 for account in accounts) or accounts[0] == accounts[1]:
                raise ValueError("Feed and keyword search require distinct Facebook accounts")
    except ValueError as exc:
        raise AuthenticationRequired(str(exc)) from None
    async with async_playwright() as playwright:
        browser, context = await launch_context(playwright, config, cookies, show=show)
        try:
            search_context = await new_cookie_context(browser, config, secondary) if secondary is not None else None
            return await Pair(config, store, options, logger).run(context, search_context)
        finally:
            with suppress(BrowserError):
                await browser.close()

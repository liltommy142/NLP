"""Run the YC3 member discovery, feed crawl, and OCR with local checkpoints."""

import asyncio
import fcntl
import json
import os
import sqlite3
from collections import Counter
from contextlib import ExitStack, closing
from itertools import count
from pathlib import Path
from tempfile import NamedTemporaryFile, TemporaryDirectory
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, build_opener

from playwright.async_api import Error as BrowserError
from playwright.async_api import async_playwright

from crawler import load_cookies, normalize_member_link
from main import GROUP_ID, GROUP_URL, evaluate_post, export_jsonl, summarize_user
from matching import create_ocr_client
from member_feed_scan import member_ids, scan_member
from member_pagination import MemberPagination
from storage import FINISHED_CRAWL_STATES, Store


OBSERVE_MEMBER_LINKS = r"""(groupPath) => {
    const selector = "a[href*='/user/']";
    const seen = new Set();
    const pending = [];
    function readLink(link) {
        const path = link.pathname.replace(/\/$/, "");
        if (!path.startsWith(groupPath + "/user/") ||
            !["facebook.com", "www.facebook.com"].includes(link.hostname)) {
            return;
        }
        const id = path.slice(groupPath.length + 6);
        if (/^[1-9][0-9]*$/.test(id) && !seen.has(id)) {
            seen.add(id);
            pending.push(link.href);
        }
    }
    function readNode(node) {
        if (node.nodeType !== Node.ELEMENT_NODE) return;
        if (node.matches(selector)) readLink(node);
        for (const link of node.querySelectorAll(selector)) readLink(link);
    }
    const observer = new MutationObserver(records => {
        for (const record of records) {
            if (record.type === "attributes" && record.target.matches(selector)) {
                readLink(record.target);
            }
            for (const node of record.addedNodes) readNode(node);
        }
    });
    observer.observe(document.body, {
        childList: true, subtree: true, attributes: true, attributeFilter: ["href"]
    });
    readNode(document.body);
    window.yc3DrainMemberLinks = () => pending.splice(0);
}"""


async def discover_members(page, store, max_scrolls, limit, resume=False):
    """Save new member links on every pass, including from virtualized lists."""
    url = GROUP_URL + "members/"
    blocked = False
    pagination = MemberPagination(store, GROUP_ID) if resume else None
    if pagination and pagination.finished:
        return {"observed": 0, "stop_reason": "checkpoint_end", "checkpoint_pages": 0}

    def observe(response):
        nonlocal blocked
        host = urlsplit(response.url).hostname or ""
        if (host == "facebook.com" or host.endswith(".facebook.com")) and response.status in (401, 403, 429):
            blocked = True
        elif pagination:
            pagination.observe(response)

    async def members_assets(route):
        if route.request.resource_type in {"image", "media"}:
            await route.abort()
        elif not pagination or not await pagination.resume(route):
            await route.fallback()

    await page.route("**/*", members_assets)
    page.on("response", observe)
    print("[YC3] 👥 Members: đang mở danh sách thành viên", flush=True)
    if pagination and pagination.resume_cursor:
        print("[YC3] 💾 Members: tiếp tục từ checkpoint phân trang", flush=True)
    try:
        response = await page.goto(url, wait_until="domcontentloaded", timeout=30000)
        if not response or response.status != 200:
            raise RuntimeError("Không tải được trang Members")
        seen = set()
        quiet = 0
        new_saved = 0
        steps = count() if max_scrolls is None else range(max_scrolls + 1)
        group_path = f"/groups/{GROUP_ID}"
        await page.evaluate(OBSERVE_MEMBER_LINKS, group_path)
        for step in steps:
            await page.wait_for_timeout(450)
            if blocked:
                raise RuntimeError("Facebook giới hạn truy cập trang Members")
            current = urlsplit(page.url)
            if (current.hostname not in {"www.facebook.com", "facebook.com"}
                or current.path.rstrip("/") != f"/groups/{GROUP_ID}/members"):
                raise RuntimeError("Đã rời trang Members của nhóm")
            links = await page.evaluate("() => window.yc3DrainMemberLinks()")
            if not links and not blocked:
                await page.wait_for_timeout(1350)
                links = await page.evaluate("() => window.yc3DrainMemberLinks()")
            if blocked:
                raise RuntimeError("Facebook giới hạn truy cập trang Members")
            checkpoint_advanced = False
            if pagination:
                previous_pages = pagination.pages
                new_saved += await pagination.save_received()
                checkpoint_advanced = pagination.pages > previous_pages
                if blocked:
                    raise RuntimeError("Facebook giới hạn truy cập trang Members")
            batch = []
            for href in links:
                link = normalize_member_link(href, GROUP_URL)
                if link:
                    _, user_id = member_ids(link)
                    if user_id not in seen:
                        seen.add(user_id)
                        batch.append({"user_id": user_id, "user_link": link})
                        if limit is not None and len(seen) >= limit:
                            break
            new_saved += store.add_users(batch)
            quiet = 0 if batch or checkpoint_advanced else quiet + 1
            stop_reason = None
            if pagination and pagination.finished:
                stop_reason = "checkpoint_end"
            elif limit is not None and len(seen) >= limit:
                stop_reason = "member_limit"
            elif quiet == 5:
                if pagination and pagination.resume_cursor and not pagination.pages:
                    stop_reason = "checkpoint_not_resumed"
                else:
                    stop_reason = "no_new_links"
            elif step == max_scrolls:
                stop_reason = "scroll_limit"

            if batch or checkpoint_advanced or step % 5 == 0 or stop_reason:
                state = f" | dừng={stop_reason}" if stop_reason else ""
                if pagination:
                    state += f" | checkpoint: {pagination.pages} trang"
                scroll = str(step) if max_scrolls is None else f"{step}/{max_scrolls}"
                print(
                    f"[YC3] 👥 Members: cuộn {scroll} | "
                    f"đã thấy {len(seen)} URL | lưu mới {new_saved}{state}",
                    flush=True,
                )
            if stop_reason:
                result = {"observed": len(seen), "stop_reason": stop_reason}
                if pagination:
                    result["checkpoint_pages"] = pagination.pages
                return result
            await page.mouse.wheel(0, 1400)
    finally:
        page.remove_listener("response", observe)
        await page.unroute("**/*", members_assets)


def allowed_image(url):
    address = urlsplit(url)
    host = address.hostname or ""
    return address.scheme == "https" and address.username is None and address.port in (None, 443) and (
        host.endswith(".fbcdn.net") or
        (host.endswith(".facebook.com") and host.startswith(("scontent.", "scontent-", "fbcdn.", "fbcdn-")))
    )


class CDNRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not allowed_image(newurl):
            raise ValueError("Đích chuyển hướng ảnh nằm ngoài CDN Facebook")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def score_feed_post(client, post, model):
    if not post.get("image_urls"):
        return {**post, "status": "no_image"}
    opener = build_opener(CDNRedirect())
    with TemporaryDirectory(prefix="yc3-images-") as folder:
        images = []
        for index, url in enumerate(dict.fromkeys(post["image_urls"])):
            try:
                suffix = Path(urlsplit(url).path).suffix.lower()
                if not allowed_image(url) or suffix not in {".jpg", ".jpeg", ".png", ".webp"}:
                    raise ValueError("URL ảnh không hợp lệ")
                with opener.open(url, timeout=20) as response:
                    maximum = 20 * 1024 * 1024
                    raw = response.read(maximum + 1)
                    if not raw or len(raw) > maximum:
                        raise ValueError("Kích thước ảnh ngoài giới hạn")
                image = Path(folder) / f"{index}{suffix}"
                image.write_bytes(raw)
                images.append(str(image))
            except (OSError, ValueError):
                return {**post, "status": "error", "similarity": None}
        result = evaluate_post(client, {**post, "status": "pending", "images": images}, folder, model)
        return {**post, "status": result["status"], "similarity": result["similarity"]}


async def crawl_feeds(context, store, args, pending, offset=0, total=None, on_ready=None):
    total = len(pending) if total is None else total
    for index, row in enumerate(pending, offset + 1):
        user_id = row["user_id"]
        budget = row["scroll_budget"] + args.post_scrolls
        seen = set()
        pages_saved = 0
        print(f"[YC3] 📄 {index}/{total} feed=đang duyệt | giới hạn cuộn {budget}", flush=True)

        def save_page(posts):
            nonlocal pages_saved
            pages_saved += 1
            store.save_posts(user_id, posts)
            seen.update(post["post_id"] for post in posts)
            if pages_saved == 1 or pages_saved % 10 == 0:
                print(
                    f"[YC3] 📄 {index}/{total} feed={pages_saved} trang | {len(seen)} bài đã thấy",
                    flush=True,
                )

        store.start(user_id)
        page = await context.new_page()
        try:
            report = await scan_member(page, row["user_link"], budget, on_page=save_page)
        except BrowserError:
            report = {
                "status": "incomplete", "hit_scroll_limit": False,
                "stop_reason": "browser_error",
            }
        finally:
            await page.close()
        state = store.finish(user_id, report, budget, seen)
        if on_ready and state in FINISHED_CRAWL_STATES:
            on_ready(user_id)
        icon = "✅" if state in FINISHED_CRAWL_STATES else "⚠️"
        print(f"[YC3] {icon} {index}/{total} feed={state} | dừng={report['stop_reason']}", flush=True)
        if report["stop_reason"] in {
            "http_access_or_rate_limit", "navigation_failed", "left_member_page", "browser_error",
        }:
            return False
        await asyncio.sleep(0.5)
    return True


async def crawl_members_page(context, store, args):
    page = await context.new_page()
    try:
        return await discover_members(
            page, store, args.member_scrolls, args.member_limit, resume=args.resume_members,
        )
    finally:
        await page.close()


async def crawl_parallel(context, store, args, on_ready):
    async def crawl_pending(discovery):
        position = 0
        processed = 0
        while True:
            pending = store.pending_members(position)
            if pending:
                if not await crawl_feeds(
                    context, store, args, pending, offset=processed,
                    total=store.pending_count(position) + processed, on_ready=on_ready,
                ):
                    discovery.cancel()
                    return
                position = pending[-1]["rowid"]
                processed += len(pending)
            elif discovery.done():
                return
            else:
                await asyncio.wait({discovery}, timeout=1)

    async with asyncio.TaskGroup() as tasks:
        discovery = tasks.create_task(crawl_members_page(context, store, args))
        tasks.create_task(crawl_pending(discovery))
    if discovery.cancelled():
        return {"stop_reason": "feed_stopped"}
    return discovery.result()


async def crawl(store, args, on_ready=None):
    cookies = load_cookies(args.cookies)
    async with async_playwright() as playwright:
        browser = await playwright.chromium.launch(headless=not args.show)
        try:
            context = await browser.new_context()
            await context.add_cookies(cookies)
            if args.parallel:
                return await crawl_parallel(context, store, args, on_ready)
            user_id = None
            discovery = None
            if args.member_url:
                group_id, user_id = member_ids(args.member_url)
                if group_id != GROUP_ID:
                    raise ValueError("URL thành viên thuộc sai nhóm")
                canonical = f"{GROUP_URL}user/{user_id}/"
                store.add_users([{"user_id": user_id, "user_link": canonical}])
            elif not args.skip_members:
                discovery = await crawl_members_page(context, store, args)

            if args.members_only:
                return discovery

            rows = store.users(user_id)
            if args.member_limit:
                rows = rows[:args.member_limit]
            if not rows:
                raise RuntimeError("Chưa thu được URL thành viên")
            pending = [row for row in rows if row["post_number"] is None]
            pending.sort(key=lambda row: row["crawl_state"] != "queued")
            total = len(pending)
            print(f"[YC3] 📄 Feed: bỏ qua {len(rows) - total} đã xong | cần duyệt {total}", flush=True)
            await crawl_feeds(context, store, args, pending)
            return discovery
        finally:
            await browser.close()


async def evaluate_users(store, users, collect_summaries=True):
    summaries = []
    client = None
    index = 0
    with ExitStack() as clients:
        async for user in users:
            index += 1
            user_id = user["user_id"]
            if user["post_number"] and client is None:
                client = clients.enter_context(closing(create_ocr_client()))
                model = os.environ["QWEN_MODEL"].strip()
                cache_namespace = json.dumps([str(client.base_url), model, "yc3-max-image-v1"])
            scored = []
            has_previous_percent = user["percent"] is not None
            posts = store.han_posts(user_id) if user["post_number"] else []
            for post_index, row in enumerate(posts, 1):
                post = json.loads(row["raw"])
                if row["model"] == cache_namespace and row["score"] is not None:
                    result = {**post, "status": "completed", "similarity": row["score"]}
                else:
                    if post.get("image_urls"):
                        if has_previous_percent:
                            store.save_summary(user_id, {"status": "incomplete", "percent": None})
                            has_previous_percent = False
                        print(
                            f"[YC3] 🔍 {index} OCR: bài {post_index}/{len(posts)} "
                            f"| {len(post['image_urls'])} ảnh",
                            flush=True,
                        )
                    scoring = asyncio.create_task(asyncio.to_thread(score_feed_post, client, post, model))
                    try:
                        result = await asyncio.shield(scoring)
                    except asyncio.CancelledError:
                        await scoring
                        raise
                    if result["status"] == "completed":
                        store.save_score(row, cache_namespace, result["similarity"])
                scored.append(result)
            summary = summarize_user(user_id, user["user_link"], scored)
            store.save_summary(user_id, summary)
            if collect_summaries:
                summaries.append(summary)
            if scored:
                icon = "⚠️" if summary["status"] == "incomplete" else "🔍"
                print(f"[YC3] {icon} {index} OCR={summary['status']}", flush=True)
    return summaries


def evaluate_saved(store, user_id=None, limit=None):
    eligible = [user for user in store.users(user_id)[:limit] if user["post_number"] is not None]
    print(f"[YC3] 🔍 OCR: kiểm tra {len(eligible)} thành viên đã thu thập", flush=True)
    if not any(user["post_number"] for user in eligible):
        for user in eligible:
            store.save_summary(user["user_id"], {"status": "no_han_posts", "percent": None})
        return []

    async def eligible_users():
        for user in eligible:
            yield user

    return asyncio.run(evaluate_users(store, eligible_users()))


async def run_parallel(store, args):
    ready = asyncio.Queue()
    for user_id in store.pending_ocr_ids():
        ready.put_nowait(user_id)

    async def crawl_and_close_queue():
        result = await crawl(store, args, on_ready=ready.put_nowait)
        ready.put_nowait(None)
        return result

    async def eligible_users():
        while (user_id := await ready.get()) is not None:
            yield store.users(user_id)[0]

    async with asyncio.TaskGroup() as tasks:
        crawler = tasks.create_task(crawl_and_close_queue())
        tasks.create_task(evaluate_users(store, eligible_users(), collect_summaries=False))
    return crawler.result()


def export_all_users(users, path):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary_file = NamedTemporaryFile(
        mode="w", encoding="utf-8", dir=path.parent, prefix=f".{path.name}.", delete=False,
    )
    temporary = Path(temporary_file.name)
    try:
        with temporary_file as file:
            for user in users:
                record = {
                    "user_link": user["user_link"],
                    "post_number": user["post_number"],
                    "percent": user["percent"],
                }
                json.dump(record, file, ensure_ascii=False, allow_nan=False)
                file.write("\n")
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


def export_outputs(summaries, rows, output, all_output):
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.with_name(f".{output.name}.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        with TemporaryDirectory(dir=output.parent, prefix=".yc3-export-") as directory:
            staged = Path(directory)
            filtered = staged / output.name
            all_users = staged / all_output.name
            exported = export_jsonl(summaries, filtered)
            export_all_users(rows, all_users)
            filtered.replace(output)
            all_users.replace(all_output)
    print(f"[YC3] 💾 JSONL: đã xuất {exported} thành viên | {output}", flush=True)
    print(f"[YC3] 💾 JSONL: đã xuất toàn bộ {len(rows)} thành viên | {all_output}", flush=True)
    return exported


def run_live(args):
    database = args.database.expanduser().resolve()
    output = args.output.expanduser().resolve()
    all_output = output.with_name(f"{output.stem}_all.jsonl")
    if output.suffix.lower() != ".jsonl" or database in (output, all_output.resolve()):
        raise ValueError("Đường dẫn SQLite và JSONL phải khác nhau, đầu ra phải có đuôi .jsonl")
    if getattr(args, "export_only", False):
        with closing(sqlite3.connect(database.as_uri() + "?mode=ro", uri=True)) as db:
            db.row_factory = sqlite3.Row
            rows = db.execute("""
                SELECT user_id,user_link,post_number,percent,ocr_status AS status FROM users ORDER BY rowid
            """).fetchall()
        summaries = [dict(row) for row in rows if row["status"] == "completed"]
        exported = export_outputs(summaries, rows, output, all_output)
        return {
            "database": str(database), "output": str(output), "all_output": str(all_output),
            "members_saved": len(rows), "exported_users": exported,
        }
    database.parent.mkdir(parents=True, exist_ok=True)
    with database.with_suffix(database.suffix + ".lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise RuntimeError("Một tiến trình YC3 khác đang dùng SQLite này") from None
        with closing(Store(database)) as store:
            discovery = None
            if args.parallel:
                discovery = asyncio.run(run_parallel(store, args))
            elif not args.ocr_only:
                discovery = asyncio.run(crawl(store, args))
            exported = None
            if not (args.collect_only or args.members_only):
                user_id = member_ids(args.member_url)[1] if args.member_url else None
                summaries = store.export_summaries() if args.parallel else evaluate_saved(store, user_id, args.member_limit)
            rows = store.users()
            if not (args.collect_only or args.members_only):
                exported = export_outputs(summaries, rows, output, all_output)
            return {
                "database": str(database), "output": str(output) if exported is not None else None,
                "all_output": str(all_output) if exported is not None else None,
                "discovery": discovery, "members_saved": len(rows),
                "crawl_states": dict(Counter(row["crawl_state"] for row in rows)),
                "ocr_states": dict(Counter(row["ocr_status"] or "pending" for row in rows)),
                "hit_scroll_limit": sum(row["hit_scroll_limit"] for row in rows),
                "exported_users": exported,
            }

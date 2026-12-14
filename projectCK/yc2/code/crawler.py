# -*- coding: utf-8 -*-
"""
Bo cao Facebook cho Docker — ban ON DINH LAU DAI.
Chi lay caption (label) + anh, luu ra JSON. Giu dung cach tiep can va cac co che
chong sap cua he thong chinh:
  - Chan bat (intercept) response GraphQL (khong parse HTML).
  - Don DOM dinh ky   -> khong phinh bo nho khi cao lau (tranh tran RAM).
  - Con tro checkpoint -> dung/crash roi chay lai la nhay tiep vao vung cu.
  - Khu trung lap SQLite ben vung -> khong tai lai bai da co.
  - Tu khoi dong lai   -> phien trinh duyet chet thi tu dung lai va cao tiep.

Toan bo trang thai (checkpoint, db, cookies, ket qua) nam trong OUTPUT_DIR — mount
volume tu ngoai vao de song sot qua cac lan khoi dong lai container.

Cau hinh qua bien moi truong:
  GROUP_URL       URL group (mac dinh: group thu phap trong de tai)
  TARGET_POSTS    So bai roi dung (mac dinh 0 = cao vo han toi het)
  OUTPUT_DIR      Thu muc trang thai + ket qua (mac dinh /data)
  HEADLESS        "1" chay an trinh duyet (mac dinh 1)
  MAX_DUPES_STOP  Dung han khi gap N bai trung lien tiep (mac dinh 300 = cham vung da cao)
  MAX_RESTARTS    So lan tu khoi dong lai toi da (mac dinh 0 = khong gioi han)
  TELEGRAM_BOT_TOKEN  Token bot Telegram
  TELEGRAM_CHAT_ID    Chat ID nhan thong bao

Khi TARGET_POSTS=1: bo qua cursor/checkpoint, chi lay bai dau tien tu dau feed.
"""
import asyncio, html, json, os, re, sys, base64, sqlite3, time, urllib.parse
from datetime import datetime, timedelta, timezone
from pathlib import Path
import aiohttp
from playwright.async_api import async_playwright
from dotenv import load_dotenv
from yc2_progress import (Progress, complete_metadata, facebook_post_id, group_post_url_parts,
                          load_known_ids, save_session_cookies, is_rate_error, respect_retry_after, check_cooldown)
# from ocr_api.clc_ocr import clc_ocr, clc_ocr_compare
# from util.utils import update_data
# from util.multiple_api import call_api

load_dotenv()

if getattr(sys.stdout, "encoding", "").lower() not in ("utf-8", "utf8"):
    try: sys.stdout.reconfigure(encoding="utf-8")
    except Exception: pass

# ---------------- Cau hinh ----------------
GROUP_URL      = os.getenv("GROUP_URL",
    "https://www.facebook.com/groups/322453387859386/")
TARGET_POSTS   = int(os.getenv("TARGET_POSTS", "0"))     # 0 = vo han
OUTPUT_DIR     = Path(os.getenv("OUTPUT_DIR", "/data")).resolve()  # luon absolute
HEADLESS       = os.getenv("HEADLESS", "1") != "0"
MAX_DUPES_STOP = int(os.getenv("MAX_DUPES_STOP", "300"))
MAX_RESTARTS   = int(os.getenv("MAX_RESTARTS", "0"))     # 0 = khong gioi han
IMAGE_PATH = Path(os.getenv("IMAGE_PATH", "/data")).resolve()  # luon absolute

# Telegram
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")
TELEGRAM_CHAT_ID   = os.getenv("TELEGRAM_CHAT_ID", "")

COOKIES_FILE      = Path(os.getenv("YC2_COOKIES_FILE", str(OUTPUT_DIR / "cookies.json")))
DB_PATH           = OUTPUT_DIR / "history.db"
CHECKPOINT_FILE   = OUTPUT_DIR / "checkpoint.txt"
POSTS_JSONL       = OUTPUT_DIR / "posts.jsonl"
YC2_JSONL_ONLY    = os.getenv("YC2_JSONL_ONLY", "0") == "1"
REQUIRE_COMPLETE  = os.getenv("YC2_REQUIRE_COMPLETE", "0") == "1"

SCROLL_PAUSE      = 3.0
SCROLL_PAUSE_FAST = 0.8
FEED_SILENCE_STOP = int(os.getenv("FEED_SILENCE_STOP", "120"))     # khong co response GraphQL nao qua N giay -> khoi dong lai phien
NO_POST_STOP      = int(os.getenv("NO_POST_STOP", "300"))          # co response nhung KHONG thay id bai nao qua N giay -> khoi dong lai
EMPTY_SESSIONS_MAX = int(os.getenv("EMPTY_SESSIONS_MAX", "3"))     # N phien lien tiep khong thay bai nao -> bao Telegram va DUNG (khong lap im lang)
DRY_RUN           = os.getenv("DRY_RUN", "0") == "1"               # chi dem bai: khong tai anh, khong luu, khong danh dau da cao, khong ghi checkpoint
INJECT_WAIT       = int(os.getenv("INJECT_WAIT", "60"))                # cho toi da N giay de chen cursor; qua han thi bo
_empty_sessions = 0
MIN_CHINESE_CHARS = 4
DOM_PRUNE_EVERY   = 50      # don DOM moi N buoc cuon
CALL_TIMEOUT      = int(os.getenv("CALL_TIMEOUT", "90"))    # 1 lan goi OCR/phonetic (blocking) toi da N giay
POST_TIMEOUT      = int(os.getenv("POST_TIMEOUT", "600"))    # deadline toi thieu cho xu ly mot bai
OCR_CONCURRENCY   = int(os.getenv("OCR_CONCURRENCY", "3"))  # so lan goi OCR/phonetic dong thoi
CALL_RETRIES      = 2
LOOP_FOREVER      = os.getenv("LOOP_FOREVER", "0") == "1"      # het feed/cham vung cu -> nghi roi cao lai tu dau feed
LOOP_SLEEP        = int(os.getenv("LOOP_SLEEP", "600"))         # nghi N giay truoc khi quet lai
SESSION_MAX_MIN   = int(os.getenv("SESSION_MAX_MIN", "30"))     # phien song toi da N phut roi tu mo lai (chong ro ri RAM)
_from_top = False   # True: phien ke tiep bo qua checkpoint, quet tu dau feed de lay bai moi
_sem = None

async def blocking(fn, *args):
    """Chay ham dong bo (requests/SDK) o thread rieng + timeout -> khong chan event loop,
    khong treo vo han. Tra ve (ket_qua, None) hoac (None, loi). Thu lai CALL_RETRIES lan."""
    global _sem
    if _sem is None: _sem = asyncio.Semaphore(OCR_CONCURRENCY)
    err = None
    for a in range(CALL_RETRIES):
        try:
            async with _sem:
                return await asyncio.wait_for(asyncio.to_thread(fn, *args), CALL_TIMEOUT), None
        except Exception as e:
            err = e if str(e) else TimeoutError(f"{fn.__name__} qua {CALL_TIMEOUT}s")
            await asyncio.sleep(2 * (a + 1))
    return None, err

# Blacklist caption: loai bai tap dinh ky / quang cao (giong he thong chinh)
SKIP_PATTERNS = [
    r"週[一二三四五六日末].{0,6}[課練]",
    r"毎日一字",
    r"每日一字",
    r"老師.*作品|國畫.*詩意|買鴻鈞",
    r"讀字時光",
]

GROUP_ID = re.search(r"/groups/(\d+)", GROUP_URL)
GROUP_ID = GROUP_ID.group(1) if GROUP_ID else ""


# ---------------- Telegram ----------------
async def send_telegram(message: str):
    """Gửi tin nhắn Telegram. Im lặng nếu chưa cấu hình."""
    if YC2_JSONL_ONLY:
        return
    if not TELEGRAM_BOT_TOKEN or not TELEGRAM_CHAT_ID:
        print("⚠ TELEGRAM_BOT_TOKEN / TELEGRAM_CHAT_ID chưa cấu hình — bỏ qua gửi Telegram", flush=True)
        return
    url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"
    payload = {
        "chat_id": TELEGRAM_CHAT_ID,
        "text": message,
        "parse_mode": "HTML",
        "disable_web_page_preview": True,
    }
    try:
        async with aiohttp.ClientSession() as session:
            async with session.post(url, json=payload, timeout=aiohttp.ClientTimeout(total=15)) as r:
                if r.status == 200:
                    print("📨 Đã gửi Telegram thành công", flush=True)
                else:
                    print(f"⚠ Gửi Telegram thất bại ({r.status})", flush=True)
    except Exception as e:
        print(f"⚠ Lỗi gửi Telegram: {type(e).__name__}", flush=True)

async def send_error_telegram(context: str, error: Exception):
    detail = html.escape(str(error) or type(error).__name__)[:3000]
    await send_telegram(
        f"🚨 <b>Crawler gặp lỗi</b>\n"
        f"Vị trí: <code>{html.escape(context)}</code>\n"
        f"<pre>{detail}</pre>\n"
        f"Thời gian: {time.strftime('%Y-%m-%d %H:%M:%S')}"
    )

async def run_background_task(awaitable, context: str, timeout=POST_TIMEOUT, on_failure=None):
    try:
        await asyncio.wait_for(awaitable, timeout)
    except Exception as e:
        e = e if str(e) else TimeoutError(f"qua {timeout}s")
        print(f"⚠ Lỗi {context}: {e!r}", flush=True)
        if on_failure:
            on_failure()
        await send_error_telegram(context, e)


def save_post_timeout(image_count):
    retry_delay = sum(2 * (attempt + 1) for attempt in range(CALL_RETRIES))
    per_image = 2 * (CALL_TIMEOUT * CALL_RETRIES + retry_delay) + 75
    return max(POST_TIMEOUT, image_count * per_image)


# ---------------- CSDL khu trung lap ----------------
def init_db():
    conn = sqlite3.connect(DB_PATH)
    conn.execute("CREATE TABLE IF NOT EXISTS scraped (post_id TEXT PRIMARY KEY)")
    conn.commit()
    return conn

def is_scraped(conn, pid):
    return conn.execute("SELECT 1 FROM scraped WHERE post_id=?", (pid,)).fetchone() is not None

def mark_scraped(conn, pid):
    conn.execute("INSERT OR IGNORE INTO scraped (post_id) VALUES (?)", (pid,))
    conn.commit()

def unmark_scraped(conn, pid):
    conn.execute("DELETE FROM scraped WHERE post_id=?", (pid,))
    conn.commit()


# ---------------- Trich xuat ----------------
def filter_chinese(text):
    return "".join(re.findall(r"[一-鿿㐀-䶿]+", text or ""))

def should_skip_caption(caption):
    """Tra ve ly do bo qua, hoac None neu caption dat (giong he thong chinh)."""
    if len(filter_chinese(caption)) < MIN_CHINESE_CHARS:
        return "thieu chu Han"
    for pat in SKIP_PATTERNS:
        if re.search(pat, caption):
            return "blacklist"
    return None

def extract_post_info(node):
    caption = ""
    try:
        caption = (node.get("comet_sections", {}).get("content", {})
                   .get("story", {}).get("message", {}).get("text", "")) or ""
    except Exception:
        pass
    images = set()
    attachments = (node.get("comet_sections", {}).get("content", {})
                   .get("story", {}).get("attachments", []))
    def find_images(obj):
        if isinstance(obj, dict):
            uri = obj.get("uri")
            if isinstance(uri, str) and ("scontent" in uri or "fbcdn" in uri) \
                    and (".jpg" in uri or ".png" in uri or "jpg" in uri):
                if obj.get("width", 0) > 400:
                    images.add(uri)
            for v in obj.values():
                find_images(v)
        elif isinstance(obj, list):
            for it in obj:
                find_images(it)
    find_images(attachments)
    return caption, list(images)


POST_DATE_TIMEZONE = timezone(timedelta(hours=7))


def nested_object(node, *keys):
    for key in keys:
        if not isinstance(node, dict):
            return {}
        node = node.get(key)
    return node if isinstance(node, dict) else {}


def post_date(value):
    try:
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            timestamp = value / 1000 if value >= 100_000_000_000 else value
            published = datetime.fromtimestamp(timestamp, POST_DATE_TIMEZONE)
        elif isinstance(value, str) and value.isascii() and value.isdecimal():
            return post_date(int(value))
        elif isinstance(value, str) and value:
            published = datetime.fromisoformat(value)
            if published.tzinfo is not None:
                published = published.astimezone(POST_DATE_TIMEZONE)
        else:
            return None
        return published.strftime("%Y/%m/%d")
    except (OverflowError, OSError, ValueError):
        return None


def yc2_caption(node):
    for source in (nested_object(node, "comet_sections", "content", "story"), node):
        value = nested_object(source, "message").get("text")
        if isinstance(value, str) and value.strip():
            return value
    return ""


def extract_yc2_metadata(node):
    """Read the post's own actor and time, excluding attachments and comments."""
    content = nested_object(node, "comet_sections", "content", "story")
    context = nested_object(node, "comet_sections", "context_layout", "story")
    header = nested_object(context, "comet_sections")
    sources = [node, content, context, nested_object(header, "actor_photo", "story"),
               nested_object(header, "title", "story")]
    metadata = header.get("metadata")
    if isinstance(metadata, list):
        sources.extend(nested_object(entry, "story") for entry in metadata)

    author, date = None, None
    for source in sources:
        if author is None:
            actors = source.get("actors")
            if isinstance(actors, list) and actors:
                name = nested_object(actors[0]).get("name")
            else:
                name = None
            if not isinstance(name, str) or not name.strip():
                name = nested_object(source, "author").get("name")
            if isinstance(name, str) and name.strip():
                author = name.strip()
        if date is None:
            date = post_date(source.get("creation_time")) or post_date(source.get("publish_time"))
        if author and date:
            break
    return author, date

def get_node_from_id(obj, target_id):
    if isinstance(obj, dict):
        node = obj.get("node")
        if isinstance(node, dict) and str(node.get("id")) == str(target_id):
            return node
        for v in obj.values():
            r = get_node_from_id(v, target_id)
            if r: return r
    elif isinstance(obj, list):
        for it in obj:
            r = get_node_from_id(it, target_id)
            if r: return r
    return None

def search_post_ids(obj, found=None):
    if found is None:
        found = set()
    if isinstance(obj, dict):
        node = obj.get("node")
        if isinstance(node, dict) and "comet_sections" in node and node.get("id"):
            found.add(str(node["id"]))
        for v in obj.values():
            search_post_ids(v, found)
    elif isinstance(obj, list):
        for it in obj:
            search_post_ids(it, found)
    return found

def find_has_next(obj):
    """Tra ve gia tri page_info.has_next_page dau tien tim thay (True/False) hoac None."""
    if isinstance(obj, dict):
        pi = obj.get("page_info")
        if isinstance(pi, dict) and "has_next_page" in pi:
            return pi["has_next_page"]
        for v in obj.values():
            r = find_has_next(v)
            if r is not None: return r
    elif isinstance(obj, list):
        for it in obj:
            r = find_has_next(it)
            if r is not None: return r
    return None

def extract_cursor(obj):
    if isinstance(obj, dict):
        pi = obj.get("page_info")
        if isinstance(pi, dict) and pi.get("end_cursor"):
            return pi["end_cursor"]
        for v in obj.values():
            r = extract_cursor(v)
            if r: return r
    elif isinstance(obj, list):
        for it in obj:
            r = extract_cursor(it)
            if r: return r
    return None

def post_url_of(pid):
    try:
        s = base64.b64decode(pid + "=" * (-len(pid) % 4)).decode("utf-8", "replace")
        for part in s.split(":"):
            if part.isdigit() and len(part) > 8:
                return f"https://www.facebook.com/groups/{GROUP_ID}/posts/{part}/"
    except Exception:
        pass
    return None


# ---------------- Tai anh ----------------
async def download_images(urls, folder: Path):
    """Tai anh vao folder, tra ve list duong dan tuyet doi (str)."""
    saved = []
    folder.mkdir(parents=True, exist_ok=True)
    async with aiohttp.ClientSession() as session:
        for i, url in enumerate(urls):
            path = folder / f"image_{i:03d}.jpg"
            for attempt in range(3):
                try:
                    async with session.get(url, timeout=aiohttp.ClientTimeout(total=20)) as r:
                        if r.status == 200:
                            path.write_bytes(await r.read())
                            # luon tra ve duong dan tuyet doi
                            saved.append(str(path.resolve()))
                            break
                except Exception as e:
                    if attempt < 2:
                        await asyncio.sleep(2 ** attempt)
                    else:
                        await send_error_telegram(f"download_images: {path.name}", e)
    return saved


async def safe_close(browser):
    try: await asyncio.wait_for(browser.close(), 30)
    except Exception: pass


# ---------------- Trang thai mot phien ----------------
class State:
    def __init__(self, saved_cursor, progress=None):
        self.seen = set()               # id da xu ly trong phien nay
        self.dupe_streak = 0
        self.progress = progress
        self.expected_cursor = saved_cursor
        self.pagination_started = bool(saved_cursor)
        self.injected_request = None
        self.storage_error = None
        self.total = progress.total if progress else 0                  # so bai (post) da luu
        self.stop = False               # dung han (het feed / du target)
        self.tasks = []
        self.post_timeout = POST_TIMEOUT
        self.last_response_t = time.time()
        self.last_post_t = time.time()   # lan cuoi thay 1 id bai (moi hoac trung)
        self.last_saved_t = time.monotonic()
        self.n_resp = 0                  # so response GraphQL phan trang da nhan
        self.n_ids = 0                   # so id bai da parse duoc
        self.names = {}                  # ten truy van GraphQL (fb_api_req_friendly_name) -> so lan thay
        self.odd = set()                 # ten truy van la nhung co chua bai
        self.feed_end = False            # thay has_next_page=false o response khong con bai
        self.samples = 0                 # so mau response "khong co id" da in
        self.t0 = time.time()
        # Khi TARGET_POSTS=1: bo qua cursor, chi lay bai dau tien
        if TARGET_POSTS == 1 and progress is None:
            self.saved_cursor = None
            self.should_inject = False
            self.has_injected = True
        else:
            self.saved_cursor = saved_cursor
            self.should_inject = bool(saved_cursor)
            self.has_injected  = not bool(saved_cursor)

    def no_new_posts(self):
        return self.progress is not None and time.monotonic() - self.last_saved_t > NO_POST_STOP


async def save_post(conn, pid, caption, image_urls, state):
    """
    Schema:
      {
        "id": "<post_id GraphQL hien tai>",
        "post_id": "<post_url>",
        "label": "<caption>",
        "image": "/absolute/path/to/xxx.jpg"
      }
    """
    # thu muc con theo pid de tranh trung ten file
    safe_pid = pid.replace(":", "_").replace("=", "_")
    folder = OUTPUT_DIR / safe_pid

    files = await download_images(image_urls, folder)
    if not files:
        return

    post_url = post_url_of(pid) or ""
    records_written = 0

    with open(POSTS_JSONL, "a", encoding="utf-8") as f:
        for img_path in files:
            ocr_text = []
            record = {
                "id": pid,              # post_id cu (GraphQL id)
                "post_id": post_url,    # post_url
                "caption": caption,
                "image": img_path,
                "ocr_text": ocr_text
            }
            # record, err = await blocking(update_data, record)  # <-- thêm phonetic + ground_truth
            # if err:
            #     failed = True
            #     print(f"  [!] update_data loi {pid} | {Path(img_path).name}: {err!r}", flush=True)
            #     continue
            # if not str(record.get("ground_truth") or "").strip():
            #     print(f"  [-] Bỏ record ground_truth rỗng: {pid} | {img_path}", flush=True)
            #     continue

            json.dump(record, f, ensure_ascii=False)
            f.write("\n")
            f.flush()
            records_written += 1
            await send_telegram(
                f"✅ <b>Đã thêm record</b>\n"
                f"Bài: <code>{html.escape(pid)}</code>\n"
                f"Caption: {html.escape(caption[:500])}\n"
                f"Ảnh: <code>{html.escape(img_path)}</code>"
            )

    if not records_written:
        return

    state.total += 1
    print(f"  [+] {state.total}  {pid}  | {len(files)} anh | "
          f"{filter_chinese(caption)[:20]!r}", flush=True)
    if TARGET_POSTS and state.total >= TARGET_POSTS:
        print(f"🎯 Du {TARGET_POSTS} bai — dung.", flush=True)
        state.stop = True


def request_variables(post_data):
    encoded = urllib.parse.parse_qs(post_data).get("variables", ["{}"])[0]
    return json.loads(encoded)


def yc2_post_id(node, raw_id, group_id, *, scoped_feed=False):
    """Require consistent post and group evidence before constructing a URL."""
    ids = {pid for pid in (facebook_post_id(raw_id), facebook_post_id(node.get("post_id"))) if pid}
    groups = set()
    for source in (node, nested_object(node, "comet_sections", "content", "story")):
        for field in ("permalink_url", "url", "wwwURL"):
            parts = group_post_url_parts(source.get(field))
            if parts is not None:
                groups.add(parts[0])
                ids.add(parts[1])
        if source.get("group_id") is not None:
            groups.add(str(source["group_id"]))
        for field in ("to", "group", "target", "owning_group"):
            target = nested_object(source, field)
            if target.get("id") and (field in ("group", "owning_group") or target.get("__typename") == "Group"):
                groups.add(str(target["id"]))
    if not group_id or len(ids) != 1 or (groups and groups != {group_id}):
        return None
    return next(iter(ids)) if groups or scoped_feed else None


def feed_nodes(obj):
    """Do not descend into attachments, recommendations or nested shared stories."""
    if isinstance(obj, list):
        for value in obj:
            yield from feed_nodes(value)
    elif isinstance(obj, dict):
        node = obj.get("node")
        if isinstance(node, dict) and "comet_sections" in node and node.get("id"):
            yield node
            return
        for field in ("data", "node", "group", "group_feed", "feed", "edges", "items", "incremental"):
            if field in obj:
                yield from feed_nodes(obj[field])


def target_count(progress):
    return progress.complete_total if REQUIRE_COMPLETE else progress.total


def process_yc2_response(state, request, is_feed, parsed_lines, best_cursor, complete, empty_end):
    if state.stop:
        return
    requested_group = None
    if is_feed:
        variables = request_variables(request.post_data or "")
        requested_group = (variables.get("groupID") or variables.get("group_id")
                           or variables.get("groupId") or variables.get("id"))
        if requested_group and str(requested_group) != state.progress.group_id:
            state.progress.counts["wrong_group"] += 1
            return
    for obj in parsed_lines:
        source = nested_object(obj, "data", "node")
        source_group = source.get("id") if "group_feed" in source else None
        if source_group and str(source_group) != state.progress.group_id:
            state.progress.counts["wrong_group"] += 1
            return
        scoped_feed = is_feed and bool(requested_group or source_group)
        for node in feed_nodes(obj):
            raw_id = str(node["id"])
            state.n_ids += 1
            state.last_post_t = time.time()
            if state.stop:
                return
            group_id = state.progress.group_id
            pid = yc2_post_id(node, raw_id, group_id, scoped_feed=scoped_feed)
            if pid is None:
                state.progress.counts["invalid_identity"] += 1
                continue
            if pid in state.progress.ids or pid in state.progress.known_ids:
                state.progress.counts["duplicates"] += 1
                continue
            caption = yc2_caption(node)
            if not caption.strip():
                state.progress.counts["empty_caption"] += 1
                continue
            url = f"https://www.facebook.com/groups/{group_id}/posts/{pid}/"
            author, date = extract_yc2_metadata(node)
            state.progress.counts["missing_author"] += author is None
            state.progress.counts["missing_date"] += date is None
            if REQUIRE_COMPLETE and not complete_metadata(author, date):
                continue
            state.progress.append(pid, url, caption, author=author, date=date)
            state.last_saved_t = time.monotonic()
            state.progress.counts["saved"] += 1
            state.total = state.progress.total
            print(f"  [+] {state.total} {pid}", flush=True)
            if TARGET_POSTS and target_count(state.progress) >= TARGET_POSTS:
                state.stop = True

    # Only an intact page on the active pagination chain can advance the cursor.
    if is_feed and complete and state.pagination_started:
        cursor = (state.saved_cursor if request is state.injected_request else
                  request_variables(request.post_data or "").get("cursor"))
        if cursor == state.expected_cursor:
            if best_cursor:
                state.progress.save_cursor(best_cursor)
                state.expected_cursor = best_cursor
            state.feed_end = empty_end


def feed_page_info(payload):
    # Comments and suggestions may have independent pagination metadata.
    for path in ((), ("data",), ("data", "node", "group_feed"), ("data", "group", "group_feed"),
                 ("data", "group_feed"), ("data", "feed")):
        info = nested_object(payload, *path, "page_info")
        if info:
            return info
    return {}


def cooldown_folder():
    return OUTPUT_DIR.parent if OUTPUT_DIR.parent.name == ".runs" else OUTPUT_DIR


def stop_for_limit(state, response):
    state.stop = True
    state.progress.stop_reason = "rate_limit"
    respect_retry_after(cooldown_folder(), response)
    print("Facebook rate limit. Saved progress. Wait before resuming.", flush=True)


async def handle_response(response, state, conn):
    if state.stop:
        return
    req = response.request
    if state.progress is not None and response.status == 429 and "graphql" in response.url:
        stop_for_limit(state, response)
        return
    if req.method != "POST" or "graphql" not in response.url or response.status != 200:
        return
    pd = req.post_data or ""
    m = re.search(r"fb_api_req_friendly_name=([^&]+)", pd)
    name = urllib.parse.unquote(m.group(1)) if m else "?"
    state.names[name] = state.names.get(name, 0) + 1
    is_feed = "GroupsCometFeedRegularStoriesPaginationQuery" in pd
    if not is_feed and not re.search(r"Feed|Stor|Group", name, re.I):   # truy van la: chi doc neu ten giong feed
        return
    try:
        body = await response.text()
    except Exception as e:
        await send_error_telegram("đọc nội dung GraphQL response", e)
        return
    if not is_feed:                                       # FB co the doi ten truy van -> nhan theo NOI DUNG
        if '"comet_sections"' not in body:
            return
        if name not in state.odd:
            state.odd.add(name); print(f"  [!] bai nam trong truy van ten khac: {name}", flush=True)
    state.last_response_t = time.time()
    state.n_resp += 1

    parsed_lines, best_cursor = [], None
    complete = True
    for line in body.split("\n"):
        if not line.strip():
            continue
        try:
            obj = json.loads(line)
        except ValueError:
            complete = False
            continue
        if state.progress is not None and is_rate_error(obj):
            stop_for_limit(state, response)
            return
        if isinstance(obj, dict) and obj.get("errors"):
            complete = False
        parsed_lines.append(obj)
        c = feed_page_info(obj).get("end_cursor") if state.progress is not None else extract_cursor(obj)
        if c:
            best_cursor = c

    empty_end = False
    if not any(search_post_ids(o) for o in parsed_lines):     # response ve nhung khong parse ra bai nao
        if state.progress is not None:
            flags = [feed_page_info(obj).get("has_next_page") for obj in parsed_lines]
            empty_end = False in flags and True not in flags
        else:
            empty_end = find_has_next(next(iter(parsed_lines), {})) is False
        if state.progress is None and empty_end:
            state.feed_end = True
        if state.samples < 3:
            state.samples += 1
            print(f"  [!] response khong co id bai: name={name} bytes={len(body)} dong_json={len(parsed_lines)} "
                  f"has_next={find_has_next(next(iter(parsed_lines), {}))}", flush=True)
    if state.progress is not None:
        try:
            process_yc2_response(state, req, is_feed, parsed_lines, best_cursor, complete, empty_end)
        except OSError as e:
            state.storage_error = e
            state.stop = True
        return
    for obj in parsed_lines:
        for pid in search_post_ids(obj):
            state.n_ids += 1; state.last_post_t = time.time()
            if state.stop or pid in state.seen:
                continue
            state.seen.add(pid)

            if is_scraped(conn, pid):                # da cao o lan truoc
                state.dupe_streak += 1
                if state.dupe_streak >= MAX_DUPES_STOP:
                    print(f"🚨 {MAX_DUPES_STOP} bai trung lien tiep — het feed / cham vung da cao. Dung.",
                          flush=True)
                    state.stop = True
                continue

            state.dupe_streak = 0
            if best_cursor and TARGET_POSTS != 1 and not DRY_RUN:    # khong ghi checkpoint khi chi lay 1 bai / dry-run
                CHECKPOINT_FILE.write_text(best_cursor)

            node = get_node_from_id(obj, pid) or {}
            caption, images = extract_post_info(node)
            if not DRY_RUN: mark_scraped(conn, pid)
            if not images or should_skip_caption(caption):
                continue
            if DRY_RUN:
                state.total += 1
                if state.total % 100 == 0: print(f"  [dry] {state.total} bai", flush=True)
                if TARGET_POSTS and state.total >= TARGET_POSTS:
                    print(f"🎯 [dry] du {state.total} bai (ids={state.n_ids}) — dung.", flush=True); state.stop = True
                continue
            timeout = save_post_timeout(len(images))
            state.post_timeout = max(state.post_timeout, timeout)
            state.tasks.append(asyncio.create_task(
                run_background_task(
                    save_post(conn, pid, caption, images, state), f"save_post {pid}",
                    timeout=timeout, on_failure=lambda: unmark_scraped(conn, pid),
                )
            ))


async def check_login_failed(page) -> bool:
    """
    Kiểm tra xem đã login thất bại chưa.
    Trả về True nếu đang ở trang login / chưa đăng nhập.
    """
    try:
        url = page.url.lower()
        # URL chứa login hoặc checkpoint
        if any(x in url for x in ["/login", "/checkpoint", "login.php", "recover"]):
            return True

        # Có form đăng nhập email/password
        login_form = await page.query_selector('form[data-testid="royal_login_form"], #login_form, input[name="email"]')
        if login_form:
            # Thêm kiểm tra xem có đang ở group feed không
            feed = await page.query_selector('div[role="feed"]')
            if not feed:
                return True

        # Tiêu đề trang chứa "Log in" / "Đăng nhập"
        title = (await page.title()).lower()
        if "log in" in title or "đăng nhập" in title or "login" in title:
            feed = await page.query_selector('div[role="feed"]')
            if not feed:
                return True

    except Exception as e:
        print(f"⚠ Lỗi khi check login: {e}", flush=True)
        await send_error_telegram("check_login_failed", e)
    return False


async def diag(page, state, tag):
    """In trang thai trang + chup man hinh de biet vi sao khong co bai (chua join group, bi chan, FB doi giao dien...)."""
    try:
        txt = (await page.inner_text("body"))[:4000]
        join = any(k in txt for k in ("Join group", "Join Group", "Tham gia nhóm", "加入社團", "加入社团"))
        feed = await page.query_selector('div[role="feed"]') is not None
        print(f"  [diag:{tag}] url={page.url[:90]} title={(await page.title())[:40]!r} feed={feed} co_chu_join={join}(chi goi y, co the sai vi muc 'nhom goi y') "
              f"resp={state.n_resp} ids={state.n_ids} inject_cho={state.should_inject and not state.has_injected} feed_end={state.feed_end}", flush=True)
        top = sorted(state.names.items(), key=lambda x: -x[1])[:8]
        print(f"  [diag:{tag}] truy van GraphQL da thay: {top}", flush=True)
        shot = OUTPUT_DIR / f"diag_.png"
        await page.screenshot(path=str(shot), timeout=8000)   # timeout ngan: route abort font lam screenshot cho font -> treo 30s
        print(f"  [diag:{tag}] anh chup: {shot}", flush=True)
    except Exception as e:
        print(f"  [diag:{tag}] loi: {e!r}", flush=True)


async def run_session(conn, progress=None):
    """Chay 1 phien trinh duyet. Tra ve True neu dung han, False neu can khoi dong lai."""
    global _from_top, _empty_sessions
    if _from_top:
        saved_cursor, _from_top = None, False
        print("🔁 Quet lai tu dau feed (bo qua checkpoint) de lay bai moi.", flush=True)
    elif TARGET_POSTS == 1 and progress is None:
        saved_cursor = None
        print("🎯 TARGET_POSTS=1 — bo qua cursor, chi lay bai dau tien.", flush=True)
    elif progress is not None:
        saved_cursor = progress.load_cursor()
    else:
        saved_cursor = CHECKPOINT_FILE.read_text().strip() if CHECKPOINT_FILE.exists() else None
    state = State(saved_cursor, progress)
    starting_total = state.total

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=HEADLESS, chromium_sandbox=True)
        async def close_session(reason=None):
            if progress is not None:
                state.stop = True
                if reason and progress.stop_reason != "rate_limit":
                    progress.stop_reason = reason
            await safe_close(browser)
            if state.storage_error is not None:
                raise state.storage_error

        context = await browser.new_context(
            viewport={"width": 1280, "height": 800},
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                       "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")
        if COOKIES_FILE.exists():
            await context.add_cookies(json.loads(COOKIES_FILE.read_text(encoding="utf-8-sig")))
            print(f"🍪 Da nap cookies tu {COOKIES_FILE}", flush=True)
        page = await context.new_page()

        async def intercept_route(route):
            req = route.request
            if HEADLESS and req.resource_type in ("image", "media", "font"):
                await route.abort(); return
            if ("graphql" in req.url and req.method == "POST" and req.post_data
                    and "GroupsCometFeedRegularStoriesPaginationQuery" in req.post_data):
                try:
                    variables = request_variables(req.post_data)
                    if "cursor" in variables:
                        if state.should_inject and not state.has_injected:
                            parsed = urllib.parse.parse_qs(req.post_data)
                            variables["cursor"] = state.saved_cursor
                            parsed["variables"] = [json.dumps(variables)]
                            state.should_inject = False
                            state.has_injected = True
                            state.injected_request = req
                            print("⚡ Da chen cursor — nhay vao vung cu.", flush=True)
                            await route.continue_(post_data=urllib.parse.urlencode(parsed, doseq=True))
                            return
                        if progress is not None and not state.pagination_started:
                            state.expected_cursor = variables["cursor"]
                            state.pagination_started = True
                except Exception as e:
                    await send_error_telegram("intercept_route", e)
                    state.should_inject = False
                    state.has_injected = True
            await route.continue_()

        await page.route("**/*", intercept_route)
        page.on("response", lambda r: asyncio.create_task(
            run_background_task(handle_response(r, state, conn), "handle_response")
        ))

        print(f"🌐 Mo group: {GROUP_URL}", flush=True)
        try:
            navigation = await page.goto(GROUP_URL, timeout=60000)
            if progress is not None and navigation and navigation.status == 429:
                stop_for_limit(state, navigation)
                await close_session()
                return True
        except Exception:
            await close_session("navigation_error")
            raise

        # ---------- KIỂM TRA LOGIN THẤT BẠI ----------
        await asyncio.sleep(3)  # đợi trang load ổn định
        if await check_login_failed(page):
            msg = (
                f"🚨 <b>Facebook Login thất bại</b>\n"
                f"Group: <code>{GROUP_URL}</code>\n"
                f"Cookies: {'có' if COOKIES_FILE.exists() else 'không có'}\n"
                f"Thời gian: {time.strftime('%Y-%m-%d %H:%M:%S')}"
            )
            print("🚨 Login thất bại — gửi Telegram...", flush=True)
            await send_telegram(msg)
            await close_session("login_failed")
            return True   # dừng hẳn, không restart nữa

        if not COOKIES_FILE.exists() and not HEADLESS:
            print("⏳ Doi 90s de dang nhap thu cong...", flush=True)
            await asyncio.sleep(90)
            try:
                save_session_cookies(COOKIES_FILE, await context.cookies())
            except ValueError:
                await close_session("login_failed")
                return True
            # check lại sau khi login thủ công
            if await check_login_failed(page):
                await send_telegram(
                    f"🚨 <b>Login thủ công vẫn thất bại</b>\n"
                    f"Group: <code>{GROUP_URL}</code>\n"
                    f"Thời gian: {time.strftime('%Y-%m-%d %H:%M:%S')}"
                )
                await close_session("login_failed")
                return True

        print("🔥 Bat dau cuon...", flush=True)
        step = 0
        t_start = time.time()
        try:
            while not state.stop:
                if time.time() - t_start > SESSION_MAX_MIN * 60:
                    print(f"♻ Phien chay {SESSION_MAX_MIN} phut — mo lai de giai phong RAM.", flush=True)
                    await close_session("session_time_limit")
                    return False
                made_progress = state.total > starting_total if progress is not None else state.n_ids
                if made_progress:
                    _empty_sessions = 0
                if step == 10: await diag(page, state, "step10")
                if state.should_inject and not state.has_injected and time.time() - state.t0 > INJECT_WAIT:
                    print(f"⚠ {INJECT_WAIT}s khong co request phan trang de chen cursor — bo chen cursor, cao tu dau feed.", flush=True)
                    state.should_inject = False; state.has_injected = True
                    if progress is not None:
                        state.pagination_started = False
                if state.feed_end and time.time() - state.last_post_t > 60:
                    print("🏁 Het feed (has_next_page=false, khong con bai moi) — dung.", flush=True)
                    await diag(page, state, "het_feed")
                    if progress is not None:
                        progress.stop_reason = "end_of_feed"
                    state.stop = True
                    break
                if step % 10 == 0:
                    await page.keyboard.press("Escape")                      # dong hop thoai/overlay neu co
                if time.time() - state.last_response_t > 45 and step % 5 == 0:   # giat cuon: len roi xuong de kich lai viec tai them
                    await page.mouse.move(640, 400); await page.mouse.wheel(0, -900); await asyncio.sleep(1); await page.mouse.wheel(0, 2500)
                if time.time() - state.last_response_t > FEED_SILENCE_STOP:   # BO dieu kien has_injected: truoc day inject cho hoai thi watchdog tat vinh vien
                    print(f"📭 Feed im {FEED_SILENCE_STOP}s — khoi dong lai phien (phien sau quet tu dau feed).", flush=True)
                    await diag(page, state, "feed_im")
                    if not made_progress:
                        _empty_sessions += 1
                    _from_top = _empty_sessions >= 2 or bool(progress is not None and saved_cursor and not made_progress)
                    await close_session("feed_silent")
                    if progress is not None and LOOP_FOREVER:
                        return True
                    if _empty_sessions >= EMPTY_SESSIONS_MAX:
                        await send_telegram("🚨 <b>Crawler khong thay bai nao</b> sau %d phien lien tiep (feed im).%sGroup: <code>%s</code>%sKiem tra da join group chua / cookies / giao dien FB." % (EMPTY_SESSIONS_MAX, chr(10), GROUP_URL, chr(10)))
                        print(f"⏹ {_empty_sessions} phien rong lien tiep — dung han (khong lap im lang).", flush=True)
                        return True
                    return False                       # -> khoi dong lai
                no_progress = state.no_new_posts()
                if no_progress or (progress is None and time.time() - state.last_post_t > NO_POST_STOP):
                    _empty_sessions += 1
                    print(f"🈳 {NO_POST_STOP}s khong them bai moi (resp={state.n_resp}) — phien {_empty_sessions}/{EMPTY_SESSIONS_MAX}.", flush=True)
                    await diag(page, state, "khong_bai")
                    _from_top = _empty_sessions >= 2 or bool(progress is not None and saved_cursor and not made_progress)
                    await close_session("no_new_posts")
                    if progress is not None and LOOP_FOREVER:
                        return True
                    if _empty_sessions >= EMPTY_SESSIONS_MAX:
                        await send_telegram(f"🚨 <b>Crawler khong thay bai nao</b> sau {EMPTY_SESSIONS_MAX} phien lien tiep.\nGroup: <code>{GROUP_URL}</code>\nKiem tra da join group chua / cookies / giao dien FB.")
                        return True                    # dung han, khong lap im lang
                    return False
                await page.keyboard.press("PageDown")
                await page.keyboard.press("PageDown")
                await asyncio.sleep(SCROLL_PAUSE_FAST if state.dupe_streak > 5 else SCROLL_PAUSE)
                step += 1
                if step % DOM_PRUNE_EVERY == 0:        # DON DOM -> khong tran bo nho
                    await page.evaluate("""() => {
                        const f = document.querySelectorAll('div[role="feed"] > div');
                        for (let i = 0; i < f.length - 20; i++) f[i].remove();
                    }""")
                    state.tasks = [t for t in state.tasks if not t.done()]
                    print(f"  [step {step}] tong={state.total} dupe_streak={state.dupe_streak} "
                          f"dl={len(state.tasks)} resp={state.n_resp} ids={state.n_ids}", flush=True)
        except Exception as e:
            print(f"⚠ Loi phien ({str(e)[:80]}) — khoi dong lai.", flush=True)
            await send_error_telegram("vòng lặp phiên crawl", e)
            await close_session("session_error")
            return False                               # -> khoi dong lai

        pending = [t for t in state.tasks if not t.done()]
        if pending:
            await asyncio.wait(pending, timeout=state.post_timeout)
        await close_session()
    if progress is None and LOOP_FOREVER and not (TARGET_POSTS and state.total >= TARGET_POSTS):
        print(f"😴 Cham vung da cao — nghi {LOOP_SLEEP}s roi quet lai tu dau feed.", flush=True)
        _from_top = True
        await asyncio.sleep(LOOP_SLEEP)
        return False
    return True                                        # dung han


async def main():
    global _empty_sessions, _from_top
    conn = None
    try:
        OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
        conn = init_db()
        progress = None
        if YC2_JSONL_ONLY:
            # Hold a process-wide writer lock; SQLite releases it on termination.
            conn.execute("BEGIN IMMEDIATE")
            progress = Progress(POSTS_JSONL, GROUP_URL, DRY_RUN)
            history = os.getenv("YC2_HISTORY_DIR")
            if history:
                progress.known_ids = load_known_ids(Path(history), OUTPUT_DIR, progress.group_id,
                                                    complete_only=REQUIRE_COMPLETE)
                print(f"Loaded {len(progress.known_ids):,} known YC2 post IDs", flush=True)
        restarts = 0
        failures = 0
        while not (progress is not None and TARGET_POSTS and target_count(progress) >= TARGET_POSTS):
            try:
                if progress is not None:
                    check_cooldown(cooldown_folder())
                    progress.stop_reason = None
                done = await run_session(conn, progress)
                failures = failures + 1 if progress and progress.stop_reason == "session_error" else 0
            except Exception as e:
                if progress is not None and isinstance(e, OSError):
                    print(f"YC2 result: storage_error; saved: {progress.total}", file=sys.stderr, flush=True)
                    raise
                print(f"⚠ Lỗi run_session: {e}", flush=True)
                await send_error_telegram("run_session", e)
                failures += 1
                done = False
            if progress and progress.stop_reason == "rate_limit":
                break
            if progress and failures >= 3:
                raise SystemExit("Three consecutive browser failures. Check connectivity and Chromium before resuming.")
            if done:
                if (not LOOP_FOREVER or progress is None
                        or progress.stop_reason not in {"end_of_feed", "feed_silent", "no_new_posts"}
                        or (TARGET_POSTS and target_count(progress) >= TARGET_POSTS)):
                    break
                print(f"YC2: {progress.stop_reason}; saved: {progress.total}. Rescan in {LOOP_SLEEP}s.", flush=True)
                _empty_sessions = 0
                _from_top = True
                restarts = 0
                await asyncio.sleep(LOOP_SLEEP)
                continue
            restarts += 1
            if MAX_RESTARTS and restarts > MAX_RESTARTS:
                print(f"⏹ Da khoi dong lai {MAX_RESTARTS} lan — dung.", flush=True)
                break
            print(f"🔄 Khoi dong lai lan {restarts} (cho 5s)...", flush=True)
            await asyncio.sleep(5)
        if progress is not None:
            total = progress.total
            reached_target = TARGET_POSTS and target_count(progress) >= TARGET_POSTS
            reason = "target_reached" if reached_target else progress.stop_reason or "stopped"
            print(f"YC2 result: {reason}; counters: {json.dumps(progress.counts, sort_keys=True)}", flush=True)
            if DRY_RUN:
                print(f"[dry] {total} unique posts including existing records", flush=True)
                return
        elif POSTS_JSONL.exists():
            with POSTS_JSONL.open(encoding="utf-8") as out:
                total = sum(1 for _ in out)
        else:
            total = 0
        print("=" * 50, flush=True)
        unit = "bai" if YC2_JSONL_ONLY else "anh"
        print(f"🛑 XONG — tong cong {total} dong (moi dong = 1 {unit}) -> {POSTS_JSONL}", flush=True)
        if progress is not None and progress.stop_reason in {"login_failed", "rate_limit"}:
            raise SystemExit(1)
        if progress is not None and TARGET_POSTS and target_count(progress) < TARGET_POSTS:
            print(f"Chua du muc tieu: {target_count(progress)}/{TARGET_POSTS} bai.", file=sys.stderr)
            raise SystemExit(1)
    except Exception as e:
        await send_error_telegram("main", e)
        raise
    finally:
        if conn:
            conn.close()


if __name__ == "__main__":
    asyncio.run(main())

"""Human-readable progress for interactive crawls. Never write previews to log files."""
from __future__ import annotations

import logging
import sys
import time
import unicodedata
from datetime import datetime

from .models import Post
from .rules import filter_chinese


def _number(n: int) -> str:
    return f"{n:,}".replace(",", ".")


def _line(text: str, stamp: datetime) -> str:
    # Untrusted text must not move the cursor or insert fake log lines.
    text = "".join(c if c.isprintable() else " " for c in text)
    line = f"[{stamp:%H:%M:%S}] {text}"
    encoding = sys.stdout.encoding or "utf-8"
    try:
        line.encode(encoding)
    except UnicodeEncodeError:
        # Some legacy Windows terminals cannot display emoji or Vietnamese accents.
        plain = unicodedata.normalize("NFKD", line.replace("đ", "d").replace("Đ", "D"))
        line = "".join(c for c in plain if not unicodedata.combining(c))
        line = line.encode(encoding, "replace").decode(encoding)
    return line


def _progress(fields: dict) -> str:
    parts = [f"+{fields.get('new_posts', 0)} mới"]
    for key, label in (("recovered", "bài cũ đạt chuẩn"), ("duplicates", "trùng"),
                       ("photo_backfilled", "bổ sung ảnh"), ("rejected", "bị loại")):
        if fields.get(key):
            parts.append(f"{fields[key]} {label}")
    parts.append(f"Tổng {_number(fields['total'])}")
    return " · ".join(parts)


_URL_RESULTS = {
    "recovered": "✅ Bài cũ đạt chuẩn · +1 bài",
    "photo_backfilled": "🖼 Đã xác minh ảnh · Số bài giữ nguyên",
    "inconclusive": "⏳ Chưa đủ thông tin ảnh · Hoãn 24 giờ",
    "already_processed": "↪ Bài đã được xử lý",
}

_REASONS = {
    "target reached": "Đã đạt mục tiêu",
    "batch finished": "Đã xong lượt",
    "no eligible work": "Đã hết việc đến hạn",
    "feed ended": "Đã hết bảng tin",
    "feed already ended": "Đã hết bảng tin",
    "feed produced no new GraphQL pages": "Bảng tin chưa trả thêm trang",
    "Facebook login or checkpoint required": "Facebook yêu cầu đăng nhập hoặc xác minh tài khoản",
    "Facebook search requires login or checkpoint": "Facebook yêu cầu đăng nhập hoặc xác minh tài khoản",
    "Unexpected feed page. Checkpoint retained.": "Trang trả về không nối tiếp trang trước · Giữ checkpoint",
    "Repeated feed cursor. Checkpoint retained.": "Facebook trả lại vị trí đã đọc · Giữ checkpoint",
    "Feed queue full. Checkpoint retained.": "Quá nhiều trang tải trước · Giữ checkpoint",
    "Feed checkpoint changed outside the active tab.": "Checkpoint đã đổi bên ngoài tab đang chạy",
    "Cannot read feed page. Checkpoint retained.": "Chưa đọc được phản hồi bảng tin · Đã giữ checkpoint",
    "Invalid feed encoding. Checkpoint retained.": "Không giải mã được phản hồi bảng tin · Đã giữ checkpoint",
    "Invalid feed data. Checkpoint retained.": "Dữ liệu bảng tin không hợp lệ · Đã giữ checkpoint",
    "Incomplete feed response. Checkpoint retained.": "Phản hồi bảng tin chưa đầy đủ · Đã giữ checkpoint",
    "No new posts in 3 sessions": "3 phiên liên tiếp chưa thêm bài",
    "Repeated checkpoint": "Vị trí phân trang bị lặp",
    "Repeated chronological checkpoint": "Vị trí phân trang theo thời gian bị lặp",
    "No pagination confirmed. Initial HTML results saved, checkpoint retained.":
        "Đã lưu kết quả HTML · Chưa phân trang được, giữ nguyên checkpoint",
    "Worker time budget reached": "Đã hết thời gian của lượt",
    "Chromium disconnected or timed out. Check doctor and rerun workers.":
        "Chromium mất kết nối hoặc hết giờ · Chạy doctor rồi thử lại",
    "Chromium unavailable or disconnected. Check doctor, then resume.":
        "Chromium mất kết nối · Chạy doctor rồi resume",
}


def _reason(reason: str) -> str:
    for key, message in (("new IDs", "chưa tìm được ID mới"), ("insertions", "chưa tăng số bài"),
                         ("verified photos", "chưa xác minh thêm ảnh")):
        prefix = f"No {key} in "
        if reason.startswith(prefix):
            return f"{reason.removeprefix(prefix).split()[0]} lượt liên tiếp {message}"
    if reason.startswith("Page budget reached"):
        return "Đã đạt giới hạn trang của phiên"
    if reason.startswith("Missing cookie file"):
        return "Thiếu tệp cookies.json · Kiểm tra đường dẫn trong config.toml"
    if reason.startswith(("Facebook rate limit", "Facebook HTTP")):
        return reason.replace("Facebook rate limit", "Facebook giới hạn truy cập")
    return _REASONS.get(reason, reason)


def _eta(seconds: int | None) -> str:
    if seconds is None:
        return "chưa ước tính được"
    if seconds == 0:
        return "đã đạt mục tiêu"
    hours, minutes = divmod((seconds + 59) // 60, 60)
    days, hours = divmod(hours, 24)
    if days:
        return f"≈ {days} ngày {hours} giờ"
    return f"≈ {hours} giờ {minutes} phút" if hours else f"≈ {minutes} phút"


def _event(message: str, f: dict) -> str:
    match message:
        case "Legacy archives synchronized":
            return f"📚 Kho cũ · {f['files']} tệp · Thêm {_number(f['added_ids'])} ID vào chỉ mục"
        case "chronological feed started":
            action = "Tiếp tục trên cùng tab" if f.get("continued") else "Bảng tin mới đến cũ"
            return f"📖 {action} · Tối đa {f['max_pages']} trang"
        case "initial HTML":
            return f"📥 HTML đầu trang · {f['candidates']} bài đạt bộ lọc · {_progress(f)}"
        case "page committed":
            return f"📄 Trang {f.get('page', '')} · {_progress(f)}"
        case "chronological batch":
            position = f" · {f['start_tag']} → {f['checkpoint_tag']}" if "start_tag" in f else ""
            return f"📑 Bảng tin · Đã xử lý {f['pages']} trang{position}"
        case "cursor mismatch":
            return f"⚠️ Sai thứ tự trang · Chờ {f['expected_tag']} · Nhận {f['request_tag']}"
        case "feed response error":
            stage = {"body": "đọc phản hồi", "decode": "giải mã", "request": "kiểm tra yêu cầu",
                     "parse": "phân tích bài", "commit": "ghi dữ liệu"}[f["stage"]]
            return f"⚠️ Lỗi {stage} ({f['error']}) · Checkpoint {f['checkpoint_tag']}"
        case "feed read retry":
            return f"🔄 Mở lại bảng tin từ {f['checkpoint_tag']} · Thử lại 1/1"
        case "search paused":
            return "⏸ 3 từ khóa liên tiếp không có ID mới · Tạm nghỉ tìm kiếm 1 giờ"
        case "search started":
            return "🔎 Bắt đầu tìm theo từ khóa"
        case "search results":
            return f"🔎 Tìm kiếm · +{f['new_posts']} mới · {f['known_ids']} ID đã biết · Tổng {_number(f['total'])}"
        case "search sampled":
            return f"🔎 Đã xem {f['candidates']} bài từ tìm kiếm"
        case "URL checked":
            pool = "kho cũ" if f["pool"] == "legacy_pending" else "V2"
            return f"{_URL_RESULTS.get(f['outcome'], f['outcome'])} · URL {pool} · Tổng {_number(f['total'])}"
        case "discovery sample":
            source = "Tìm kiếm" if f["stream"] == "search" else "Bảng tin"
            rate = f.get("new_posts_per_hour")
            speed = f" · ≈ {_number(round(rate))} ID mới/giờ" if rate is not None else ""
            return f"📊 {source} · {f['seconds']:g}s · {f['new_posts']} ID mới · {f['known_ids']} đã biết{speed}"
        case "batch saved":
            n = f" {f['batch']}" if "batch" in f else ""
            if f.get("partial"):
                n += " (dở dang)"
            urls = f" · {f['urls']} URL đã kiểm tra" if f.get("urls") else ""
            idle = f" · Chưa tiến triển {f['idle_batches']}/{f['idle_limit']}" if f.get("idle_batches") else ""
            return f"💾 Đã lưu lượt{n}{urls} · {_progress(f)}{idle}"
        case "session speed":
            parts = []
            if f.get("new_posts_per_hour") is not None:
                parts.append(f"{_number(round(f['new_posts_per_hour']))} ID mới/giờ")
                parts.append(f"Kho tăng {_number(round(f['inserted_per_hour']))} bài/giờ")
            if f.get("feed_duplicate_percent") is not None:
                parts.append(f"Bảng tin trùng {f['feed_duplicate_percent']:g}% · Loại {f['feed_rejected_percent']:g}%")
            parts.append(f"ETA {_eta(f.get('eta_seconds'))}")
            return "📈 " + " · ".join(parts)
        case "feed timing":
            rss = f" · Python {f['process_rss_mib']} MiB" if f.get("process_rss_mib") is not None else ""
            return (f"⏱ Chờ trang {f['feed_wait_ms']:.0f} ms · Phân tích {f['feed_parse_ms']:.1f} ms"
                    f" · Ghi SQLite {f['feed_commit_ms']:.1f} ms{rss}")
        case "Page budget reached. Continuing from checkpoint":
            return f"🔄 Phiên {f['session']} đủ số trang · Tiếp tục từ checkpoint"
        case "Facebook rate limit":
            count = f"{f['limited_sessions']}/{f.get('max_limited_sessions', 1)}"
            status = "đã cập nhật" if f["feed_advanced"] else "giữ nguyên"
            return (f"⚠️ {_reason(f['reason'])} ({count}) · Đã lưu +{f['added_to_posts']} bài"
                    f" · Checkpoint {status} · Tổng {_number(f['total'])}")
        case "waiting for Facebook cooldown":
            retry = datetime.fromisoformat(f["retry_at"])
            return f"⏳ Nghỉ {f['seconds']}s · Thử lại lúc {retry:%H:%M:%S ngày %d/%m} · Ctrl+C để dừng"
        case "GraphQL diagnostics":
            result = "Đủ dữ liệu" if f["page_complete"] else "Thiếu dữ liệu"
            return f"🔧 GraphQL · HTTP {f['http_status']} · {f['payload_count']} gói · {result}"
        case _:
            return message


class ConsoleFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        message = record.getMessage()
        fields = getattr(record, "fields", None)
        stamp = datetime.fromtimestamp(record.created)
        if message == "batch saved" and fields and "eta_seconds" in fields:
            return "\n".join(_line(_event(event, fields), stamp) for event in (message, "session speed"))
        if fields:
            message = _event(message, fields)
        return _line(message, stamp)


class Console:
    """One counter for the command, including automatic restarts."""

    def __init__(self, mode: str, show_posts: bool):
        self.pretty = mode == "pretty" or (mode == "auto" and sys.stdout.isatty())
        self.on_insert = self._preview if self.pretty and show_posts else None
        self.saved = 0

    def write(self, text: str) -> None:
        if self.pretty:
            print(_line(text, datetime.now()), flush=True)

    def error(self, message: str) -> None:
        if message.startswith("Crawler cooldown is active"):
            seconds = message.split()[-1]
            message = f"Facebook đang giới hạn · Còn ít nhất {seconds} · Dùng workers --wait-on-limit để tự chờ"
        self.write(f"⚠️ YC2 V2 · {message}")

    def _preview(self, post: Post) -> None:
        self.saved += 1
        author = " ".join(post.author.split())[:32]
        caption = filter_chinese(post.caption)
        excerpt = caption[:20] + ("…" if len(caption) > 20 else "")
        self.write(f"  [+] {self.saved} · {post.date} · {author} · {excerpt}")

    def start(self, session: int, total: int, goal: int, url: str, resuming: bool | None) -> None:
        position = "" if resuming is None else (" · Từ checkpoint" if resuming else " · Từ đầu bảng tin")
        self.write(f"▶ Phiên {session} · {_number(total)}/{_number(goal)} bài{position}")
        self.write(f"🌐 {url}")

    def finish(self, status: dict, reason: str, goal: int, *, paused: bool) -> None:
        header = "⏸ Tạm dừng · " if paused else "✅ "
        self.write(f"{header}{_reason(reason)} · Tổng {_number(status['complete_posts'])}/{_number(goal)} bài")
        queue = status["review_queue"]
        needs_review = queue["v2_unverified"] - queue.get("trusted_without_photo", 0)
        self.write(f"📋 Chờ kiểm tra ảnh · V2 {_number(needs_review)}"
                   f" · Kho cũ {_number(queue['pending_photo_check'])}")
        if status["cooldown_until"] > time.time():
            until = datetime.fromtimestamp(status["cooldown_until"])
            self.write(f"⏳ Không tự thử lại · Chờ ít nhất đến {until:%H:%M:%S ngày %d/%m}")

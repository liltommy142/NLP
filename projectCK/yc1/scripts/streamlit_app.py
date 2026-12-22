"""Load public posts or images, review OCR regions, and export YC1 annotations."""

import base64
import io
import json
import math
import os
import re
from collections import defaultdict
from functools import lru_cache
from html import escape
from html.parser import HTMLParser
from urllib.parse import urlsplit
from urllib.request import build_opener
from pathlib import Path
from time import perf_counter
from unicodedata import normalize

import streamlit as st
from opencc import OpenCC
from PIL import Image, ImageDraw, ImageFont
from streamlit.errors import StreamlitSecretNotFoundError

from yc1_clean_labels import clean_caption, stage
from yc1_verify_jsonl import label_from_caption, ordered_record, serialize_records, verify_image
from yc1_ocr import (
    REVIEW_THRESHOLD, TOKEN_PLAN_QWEN_MAX, NoRedirect,
    analyze_regions, han, token_plan_vision,
)

TEACHER_LIST = Path(__file__).resolve().parents[2] / "reference" / "詩情畫意筆墨結緣.txt"
POST_URL = re.compile(r"https://www\.facebook\.com/groups/[0-9]+/posts/([0-9]+)/?")
MAX_IMAGE_BYTES = 10 * 1024 * 1024
MAX_IMAGE_PIXELS = 24_000_000
OCR_MAX_IMAGE_EDGE = 1800
DEMO_BOXES = [("天", [29, 74, 116, 157])]
TRADITIONAL_TO_SIMPLIFIED = OpenCC("t2s")
MARKED_TITLE = re.compile(r"《([^《》/／]+)(?:[/／][^《》]*)?》")


APP_CSS = """
<style>
    [data-testid="stApp"] {
        --yc1-ink: light-dark(#2b241e, #f3eae0);
        --yc1-muted: light-dark(#6e5e50, #beac9f);
        --yc1-line: light-dark(#d8cfc1, #514138);
        --yc1-paper: light-dark(#fffdf8, #241e1b);
        --yc1-accent: light-dark(#a13b2d, #f2a38c);
    }
    .block-container { max-width: 1240px; padding-top: 3.75rem; }
    .yc1-preview { margin: 0; }
    .yc1-preview img { display: block; max-width: 100%; max-height: 70vh; margin-inline: auto; border-radius: .5rem; }
    .yc1-caption-match { white-space: pre-wrap; overflow-wrap: anywhere; }
    .yc1-caption-match mark, .yc1-box-unmatched mark, .yc1-box-match { background: #d1fae5; color: #064e3b; border-radius: .2rem; padding: .08rem .18rem; }
    .yc1-box-unmatched { background: #ffedd5; color: #7c2d12; border-radius: .2rem; padding: .08rem .18rem; }
    @media (max-width: 680px) {
        [class*="st-key-yc1_result_"] [data-testid="stHorizontalBlock"] { flex-wrap: wrap; }
        [class*="st-key-yc1_result_"] [data-testid="stColumn"] { flex: 1 1 100%; }
    }
    .yc1-theme-switch {
        display: inline-flex;
        align-items: center;
        gap: .55rem;
        padding: .42rem .6rem;
        border: 1px solid var(--yc1-line);
        border-radius: 2rem;
        background: var(--yc1-paper);
        color: var(--yc1-ink);
        font-size: .82rem;
        font-weight: 600;
        cursor: pointer;
    }
    .yc1-theme-switch:disabled { display: none; }
    .yc1-theme-label { color: var(--yc1-muted); }
    .yc1-theme-switch[aria-checked="false"] .yc1-theme-label-light,
    .yc1-theme-switch[aria-checked="true"] .yc1-theme-label-dark { color: var(--yc1-accent); }
    .st-key-yc1_theme_control { text-align: right; }
    .yc1-theme-switch:focus-visible { outline: 2px solid currentColor; outline-offset: 3px; }
    .yc1-theme-track {
        display: flex;
        width: 1.85rem;
        padding: .17rem;
        border-radius: 1rem;
        background: light-dark(#e2d6c9, #6e473b);
    }
    .yc1-theme-track::after {
        content: "";
        width: .7rem;
        height: .7rem;
        border-radius: 50%;
        background: var(--yc1-accent);
    }
    .yc1-theme-switch[aria-checked="true"] .yc1-theme-track { justify-content: flex-end; }
    [data-testid="stAppDeployButton"], footer { display: none; }
    body:has(.yc1-theme-switch:not(:disabled)) [data-testid="stMainMenuButton"] { visibility: hidden; }
    body:has(.yc1-theme-switch[data-switching]) .stMainMenuPopover { visibility: hidden !important; }
</style>
"""


# Use Streamlit's theme menu so inputs, alerts and canvas tables share the same theme.
THEME_SWITCH = """
<button class="yc1-theme-switch" type="button" role="switch" aria-label="Giao diện tối" aria-checked="false"
        title="App chọn nền theo giờ địa phương khi bạn chưa đổi thủ công" disabled>
    <span class="yc1-theme-label yc1-theme-label-light" aria-hidden="true">Sáng</span>
    <span class="yc1-theme-track" aria-hidden="true"></span>
    <span class="yc1-theme-label yc1-theme-label-dark" aria-hidden="true">Tối</span>
</button>
<script>
(() => {
    const button = document.querySelector(".yc1-theme-switch");
    const app = button?.closest('[data-testid="stApp"]');
    if (!app || button.dataset.initialized) return;
    button.dataset.initialized = "true";
    const preferenceKey = "yc1-theme-manual";
    const legacyKey = "yc1-theme-selected";
    const menu = () => document.querySelector('[data-testid="stMainMenuButton"]');
    const sync = () => {
        button.disabled = !menu();
        button.setAttribute("aria-checked", String(getComputedStyle(app).colorScheme === "dark"));
    };
    sync();
    new MutationObserver(sync).observe(app, { attributes: true, attributeFilter: ["class", "style"] });
    const selectTheme = (theme, manual) => {
        const mainMenu = menu();
        if (!mainMenu || button.hasAttribute("aria-busy")) return;
        button.dataset.switching = "true";
        button.setAttribute("aria-busy", "true");
        const finish = () => {
            if (mainMenu.getAttribute("aria-expanded") === "true") mainMenu.click();
            delete button.dataset.switching;
            button.removeAttribute("aria-busy");
            sync();
            if (manual) button.focus();
        };
        const observer = new MutationObserver(() => {
            const choice = document.querySelector(`[data-testid="stMainMenuItem-theme-${theme}"]`);
            if (!choice) return;
            observer.disconnect();
            clearTimeout(timeout);
            choice.click();
            if (manual) localStorage.setItem(preferenceKey, "true");
            requestAnimationFrame(finish);
        });
        const timeout = setTimeout(() => {
            observer.disconnect();
            finish();
        }, 1000);
        observer.observe(document.body, { childList: true, subtree: true });
        mainMenu.click();
    };
    button.addEventListener("click", () => {
        selectTheme(button.getAttribute("aria-checked") === "true" ? "Light" : "Dark", true);
    });
    const isDark = button.getAttribute("aria-checked") === "true";
    // The previous version applied Light automatically, so only its Dark choice can be migrated.
    if (localStorage.getItem(legacyKey)) {
        if (isDark) localStorage.setItem(preferenceKey, "true");
        localStorage.removeItem(legacyKey);
    }
    if (!localStorage.getItem(preferenceKey)) {
        const hour = new Date().getHours();
        const useDark = hour < 6 || hour >= 18;
        if (useDark !== isDark) selectTheme(useDark ? "Dark" : "Light", false);
    }
})();
</script>
"""


def demo_image():
    image = Image.new("RGB", (230, 146), "#f8f2e4")
    pen = ImageDraw.Draw(image)
    for stroke in (
        [(92, 37), (138, 37)],
        [(81, 65), (151, 65)],
        [(116, 38), (114, 71), (105, 91), (82, 109)],
        [(114, 72), (124, 91), (150, 109)],
    ):
        pen.line(stroke, fill="#26221c", width=4, joint="curve")
    return image


def read_image(data):
    if len(data) > MAX_IMAGE_BYTES:
        raise ValueError("Ảnh phải nhỏ hơn hoặc bằng 10 MB.")
    with Image.open(io.BytesIO(data), formats=("JPEG", "PNG", "WEBP")) as image:
        if image.width * image.height > MAX_IMAGE_PIXELS:
            raise ValueError("Ảnh vượt quá 24 megapixel.")
        return image.convert("RGB")


class OpenGraph(HTMLParser):
    def __init__(self):
        super().__init__()
        self.values = {}
        self.payloads = []
        self.reading_json = False

    def handle_starttag(self, tag, attributes):
        attributes = dict(attributes)
        if tag == "script":
            self.reading_json = attributes.get("type") == "application/json"
        if tag != "meta":
            return
        name, value = attributes.get("property"), attributes.get("content")
        if name in {"og:url", "og:description"} and value:
            self.values.setdefault(name, value)

    def handle_data(self, data):
        if self.reading_json:
            try:
                self.payloads.append(json.loads(data))
            except (ValueError, RecursionError):
                pass

    def handle_endtag(self, tag):
        if tag == "script":
            self.reading_json = False


class FirstPhotoUnavailable(ValueError):
    """Facebook did not expose the first attached photo."""


def first_attached_photo(attachments):
    if isinstance(attachments, list):
        for item in attachments:
            if photo := first_attached_photo(item):
                return photo
        return None
    if not isinstance(attachments, dict):
        return None

    media = attachments.get("media")
    target = attachments.get("target")
    media = media if isinstance(media, dict) else {}
    target = target if isinstance(target, dict) else {}
    kind = media.get("__typename") or target.get("__typename") or attachments.get("__typename")
    if kind in {"Video", "Reel", "Link", "ExternalUrl", "User", "Page"}:
        return None
    for key in ("all_subattachments", "subattachments", "nodes", "edges", "node", "styles", "attachment"):
        if photo := first_attached_photo(attachments.get(key)):
            return photo
    if kind == "Photo":
        for source in (media, target, attachments):
            for key in ("large_image", "photo_image", "image", "viewer_image"):
                image = source.get(key)
                if isinstance(image, dict) and isinstance(image.get("uri"), str):
                    return image["uri"]
        raise FirstPhotoUnavailable("Ảnh đầu tiên không có URL tải.")
    if media:
        raise FirstPhotoUnavailable("Không xác định được loại tệp đính kèm đầu tiên.")
    return None


def post_first_photo(payloads, url, post_id):
    wrappers = {"require", "__bbox", "result", "payload", "response", "data", "node", "nodes",
                "story", "post", "permalink", "permalink_story", "group_post", "story_by_fbid", "group"}
    pending = list(payloads)
    while pending:
        node = pending.pop()
        if isinstance(node, list):
            pending.extend(reversed(node))
        elif isinstance(node, dict):
            story = node
            for key in ("comet_sections", "content", "story"):
                story = story.get(key)
                if not isinstance(story, dict):
                    story = node
                    break
            permalinks = [source.get("permalink_url") or source.get("url") for source in (node, story)]
            post_ids = {str(source.get("post_id")) for source in (node, story)} - {"None"}
            if (any(isinstance(link, str) and link.rstrip("/") == url.rstrip("/") for link in permalinks)
                    or not any(permalinks) and post_ids == {post_id}):
                attachments = story.get("attachments")
                if photo := first_attached_photo(attachments):
                    return photo
            pending.extend(value for key, value in node.items() if key in wrappers)
    raise FirstPhotoUnavailable("Facebook không cung cấp thứ tự ảnh đính kèm của bài này.")


def facebook_first_photo(url):
    match = POST_URL.fullmatch(url)
    if not match:
        raise ValueError("URL bài viết không hợp lệ.")
    opener = build_opener(NoRedirect)
    with opener.open(url, timeout=12) as response:
        page = response.read(5_000_000).decode("utf-8", errors="replace")
    metadata = OpenGraph()
    metadata.feed(page)
    canonical = metadata.values.get("og:url", "")
    if canonical.rstrip("/") != url.rstrip("/"):
        raise ValueError("Facebook không trả về đúng bài đã chọn.")
    image_url = post_first_photo(metadata.payloads, url, match[1])
    target = urlsplit(image_url)
    if (target.scheme != "https" or target.username is not None
            or target.port not in (None, 443)
            or not (target.hostname or "").endswith(".fbcdn.net")):
        raise ValueError("URL ảnh đính kèm Facebook không hợp lệ.")
    if any(segment in {"t39.30808-1", "t1.6435-1"} for segment in target.path.split("/")):
        raise ValueError("URL ảnh đính kèm trỏ đến ảnh đại diện.")
    with opener.open(image_url, timeout=12) as response:
        data = response.read(MAX_IMAGE_BYTES + 1)
    image = read_image(data)
    normalized = io.BytesIO()
    image.save(normalized, format="JPEG", quality=95)
    return normalized.getvalue(), metadata.values.get("og:description", "")


def server_setting(name):
    try:
        value = st.secrets.get(name)
    except StreamlitSecretNotFoundError:
        value = None
    return (value if isinstance(value, str) else os.environ.get(name, "")).strip()


def qwen_settings():
    model = server_setting("YC1_TOKEN_PLAN_MODEL") or TOKEN_PLAN_QWEN_MAX
    return model, server_setting("DASHSCOPE_TOKEN_PLAN_KEY")


def public_ocr_error(error):
    # Provider diagnostics can include request details. Expose only a known HTTP status.
    status = re.match(r"^OCR API returned HTTP ([1-5][0-9]{2})\b", str(error))
    return f"Dịch vụ OCR báo lỗi HTTP {status[1]}." if status else "Không kết nối được với dịch vụ OCR."


def encode_image(image):
    if max(image.size) > OCR_MAX_IMAGE_EDGE:
        image = image.copy()
        image.thumbnail((OCR_MAX_IMAGE_EDGE, OCR_MAX_IMAGE_EDGE), Image.Resampling.LANCZOS)
    buffer = io.BytesIO()
    image.save(buffer, "JPEG", quality=92)
    return base64.b64encode(buffer.getvalue()).decode("ascii")


def detect(image, model, key):
    boxes = token_plan_vision(model, encode_image(image), "image/jpeg", *image.size, api_key=key)
    return pixel_boxes(boxes, image.size)


def pixel_boxes(boxes, size):
    width, height = size
    regions = []
    for text, (y1, x1, y2, x2) in boxes:
        box = [max(0, math.floor(y1)), max(0, math.floor(x1)),
               min(height, math.ceil(y2)), min(width, math.ceil(x2))]
        if isinstance(text, str) and box[0] < box[2] and box[1] < box[3]:
            regions.append((text, box))
    return regions


def region_records(boxes):
    return [{"text": text, "bounding_box": box} for text, box in boxes]


def box_reading_order(region):
    ymin, xmin, _, xmax = region["bounding_box"]
    return -(xmin + xmax), ymin


@lru_cache(maxsize=4096)
def comparison_character(char):
    canonical = TRADITIONAL_TO_SIMPLIFIED.convert(normalize("NFKC", char))
    return canonical if len(canonical) == 1 else char


def comparison_text(text):
    return "".join(map(comparison_character, han(text)))


def marked_title_spans(text, clean):
    cleaned = han(clean(text))
    for match in MARKED_TITLE.finditer(text):
        title = han(match[1])
        if len(title) < 2:
            continue
        start = len(han(clean(text[:match.start(1)])))
        end = start + len(title)
        if cleaned[start:end] == title:
            yield comparison_text(title), [start, end]


def match_reordered_titles(boxes, raw_caption, aligned, matches):
    # Title and byline can appear in opposite orders on the image and in the caption.
    caption_titles = defaultdict(list)
    for title, span in marked_title_spans(raw_caption, clean_caption):
        caption_titles[title].append(span)

    ocr_titles = defaultdict(list)
    for text, box in boxes:
        for title, span in marked_title_spans(text, han):
            ocr_titles[title].append((box, len(han(text)), span))

    by_box = {tuple(match["bounding_box"]): match for match in matches}
    used_caption = {i for match in matches for span in match["spans"]
                    for i in range(*span["caption_span"])}
    for title, occurrences in ocr_titles.items():
        if len(occurrences) != 1 or len(caption_titles.get(title, ())) != 1:
            continue
        caption_span = caption_titles[title][0]
        box, ocr_characters, ocr_span = occurrences[0]
        match = by_box.get(tuple(box))
        span_chars = range(*caption_span)
        if used_caption.intersection(span_chars) or (
            match and any(ocr_span[0] < end and start < ocr_span[1]
                          for start, end in (span["ocr_span"] for span in match["spans"]))
        ):
            continue
        if match is None:
            match = {"bounding_box": box, "spans": [], "ocr_characters": ocr_characters}
            matches.append(match)
            by_box[tuple(box)] = match
        match["spans"].append({"caption_span": caption_span, "ocr_span": ocr_span})
        match["spans"].sort(key=lambda span: span["ocr_span"][0])
        used_caption.update(span_chars)
        if ocr_span == [0, ocr_characters]:
            aligned[tuple(caption_span)] = {"bounding_box": box}


def align_caption(boxes, caption, size, colophon=(), *, offset=0, raw_caption=None):
    caption_text = han(caption)
    main_boxes = pixel_boxes([
        (text, box)
        for index, (text, box) in enumerate(boxes)
        if index not in colophon and han(text)
    ], size)
    _, aligned, _, matches = analyze_regions(
        [(comparison_text(text), box) for text, box in main_boxes], comparison_text(caption_text), *size,
    )
    # One shared character in a longer unrelated box is weak evidence.
    matches = [match for match in matches if match["ocr_characters"] == 1 or matched_character_count([match]) > 1]
    if raw_caption and "《" in raw_caption:
        match_reordered_titles(main_boxes, raw_caption, aligned, matches)
    regions = [
        {"text": caption_text[start:end], "bounding_box": item["bounding_box"],
         "text_source": "caption", "caption_span": [start + offset, end + offset]}
        for (start, end), item in sorted(aligned.items())
    ]
    if offset:
        for match in matches:
            for span in match["spans"]:
                span["caption_span"] = [position + offset for position in span["caption_span"]]
    return regions, matches


def matched_character_count(matches):
    return len({position for match in matches for span in match["spans"]
                for position in range(*span["caption_span"])})


def ocr_preview_regions(result, boxes):
    regions = list(result["ground_truth"])
    occupied = {tuple(region["bounding_box"]) for region in regions}
    matches_by_box = {tuple(match["bounding_box"]): match["spans"]
                      for match in result["caption_matches"]}
    caption = han(result["caption_clean"])
    for text, box in pixel_boxes(boxes, result["image_size"]):
        text = han(text)
        if not text or tuple(box) in occupied:
            continue
        spans = matches_by_box.get(tuple(box), [])
        chars = list(text)
        for span in spans:
            start, end = span["ocr_span"]
            caption_start, caption_end = span["caption_span"]
            chars[start:end] = caption[caption_start:caption_end]
        source = "caption_and_qwen" if spans else "qwen_fallback"
        regions.append({"text": "".join(chars), "bounding_box": box, "text_source": source})
        occupied.add(tuple(box))
    return sorted(regions, key=box_reading_order)


def caption_characters_used(regions, caption, size):
    positions = {position for region in regions if "caption_span" in region
                 for position in range(*region["caption_span"])}
    edited_boxes = {tuple(region["bounding_box"]) for region in regions if region["text_source"] == "human_review"}
    if edited_boxes:
        boxes = [(comparison_text(region["text"]), region["bounding_box"]) for region in regions
                 if region["text_source"] != "ocr_colophon"]
        _, _, _, matches = analyze_regions(boxes, comparison_text(caption), *size)
        positions.update(position for match in matches if tuple(match["bounding_box"]) in edited_boxes
                         for span in match["spans"] for position in range(*span["caption_span"]))
    return len(positions)


def make_record(url, name, caption, relevance, boxes, size, demo, excerpt="", *, box_model=None,
                colophon=()):
    match = POST_URL.fullmatch(url)
    result = stage({
        "post_id": match[1] if match else None,
        "url": url or None,
        "image": name,
        "caption": caption,
        "caption_relevance": relevance,
    }, None)
    caption_to_align = result["label"]
    raw_caption = caption
    offset = 0
    if caption_to_align and excerpt:
        result["caption_excerpt"] = excerpt
        caption_to_align = clean_caption(excerpt)
        raw_caption = excerpt
        offset = han(result["caption_clean"]).index(han(caption_to_align))

    caption_regions, matches = [], []
    if boxes and caption_to_align:
        caption_regions, matches = align_caption(
            boxes, caption_to_align, size, colophon, offset=offset, raw_caption=raw_caption,
        )
    colophon_regions = [
        {"text": text, "bounding_box": box, "text_source": "ocr_colophon"}
        for text, box in pixel_boxes(
            [(han(raw), box) for index, (raw, box) in enumerate(boxes or []) if index in colophon],
            size,
        )
        if text
    ]
    ground_truth = sorted(caption_regions + colophon_regions, key=box_reading_order)
    caption_count = caption_characters_used(ground_truth, result["caption_clean"], size)
    matched = matched_character_count(matches)
    caption_total = len(han(result["caption_clean"]))
    refine_total = sum(len(han(text)) for text, _ in pixel_boxes(boxes or [], size))
    has_score = boxes is not None and caption_total > 0 and relevance is not None
    percentage = round(100 * caption_count / caption_total, 4) if has_score else None
    sources = {region["text_source"] for region in ground_truth}
    if sources == {"caption", "ocr_colophon"}:
        label_source = "caption_and_ocr_colophon"
    else:
        label_source = next(iter(sources), None)

    result.update(
        image_size=list(size),
        box_model="demo_fixture" if demo else box_model,
        detected_boxes=region_records(boxes or []),
        label="\n".join(region["text"] for region in ground_truth) or None,
        label_source=label_source,
        ground_truth=ground_truth,
        caption_matches=matches,
        caption_characters_matched=matched,
        caption_characters_used=caption_count,
        caption_characters_total=caption_total,
        refine_characters_total=refine_total,
        percentage=percentage,
        verify=not demo and percentage is not None and percentage > REVIEW_THRESHOLD,
    )
    if result["status"] == "caption_accepted" and not caption_count:
        result["status"] = "caption_alignment_required"
    elif result["status"] == "ocr_required":
        result["status"] = "colophon_only" if colophon_regions else "caption_unavailable"
    return result


def show_image(image, boxes, matched_boxes=()):
    preview = image.copy()
    pen = ImageDraw.Draw(preview)
    thickness = max(2, round(max(image.size) / 320))
    font = ImageFont.load_default(size=max(12, 5 * thickness))
    for index, (_, (y1, x1, y2, x2)) in enumerate(boxes or []):
        color = "#16a34a" if (y1, x1, y2, x2) in matched_boxes else "#ea580c"
        pen.rectangle((x1, y1, x2 - 1, y2 - 1), outline=color, width=thickness)
        pen.text((x1 + thickness, y1 + thickness), str(index + 1),
                 font=font, fill="white", stroke_width=max(1, thickness // 2), stroke_fill=color)
    # Embed the rendered preview so it does not depend on a later /media request.
    preview.thumbnail((1600, 1600), Image.Resampling.LANCZOS)
    buffer = io.BytesIO()
    preview.save(buffer, format="JPEG", quality=90)
    encoded = base64.b64encode(buffer.getvalue()).decode("ascii")
    alt = "Ảnh bài viết có khung chữ" if boxes else "Ảnh đang duyệt"
    st.html(
        f'<figure class="yc1-preview"><img src="data:image/jpeg;base64,{encoded}" alt="{alt}"></figure>'
    )


BATCH_LIMIT = 25


def parse_batch_links(text):
    valid, rejected = [], []
    for entry in dict.fromkeys(re.split(r"[\s,\[\]\"']+", text.strip())):
        if not entry:
            continue
        candidate = entry if "://" in entry else f"https://{entry}"
        try:
            parts = urlsplit(candidate)
            host = parts.hostname
            port = parts.port
        except ValueError:
            rejected.append(entry)
            continue
        post = re.fullmatch(r"/groups/([0-9]+)/(?:posts|permalink)/([0-9]+)/?", parts.path)
        if (parts.scheme not in {"https", "http"} or port is not None or parts.username is not None
                or host not in {"www.facebook.com", "facebook.com", "m.facebook.com",
                                "mbasic.facebook.com"} or not post):
            rejected.append(entry)
            continue
        canonical = f"https://www.facebook.com/groups/{post[1]}/posts/{post[2]}"
        if canonical not in valid:
            valid.append(canonical)
    return valid, rejected


def show_batch_results(results):
    records = []
    rows = []
    for url, item in results.items():
        record = item.get("record")
        percentage = record["percentage"] if record else None
        rows.append({
            "Bài Facebook": url,
            "Tiến độ": item["status"],
            "Caption": record["caption"] if record else "",
            "Nhãn đã duyệt": (record["label"] or "") if record else "",
            "Đánh giá": REVIEW_LABELS[record.get("review_status", "pending")] if record else "—",
            "Box": len(record["detected_boxes"]) if record else 0,
            "percentage": f"{percentage:.2f}%" if percentage is not None else "Chưa tính",
            "verify": json.dumps(record["verify"]) if record else "—",
        })
        if record:
            records.append(record)
    st.subheader("Kết quả theo bài")
    st.caption(f"{len(records)}/{len(rows)} bài lấy được ảnh.")
    st.dataframe(rows, hide_index=True,
                 column_config={"Bài Facebook": st.column_config.LinkColumn()})
    if records:
        st.download_button(
            "Tải JSONL cả lượt",
            serialize_records(records),
            file_name="yc1-danh-sach.jsonl", mime="application/x-ndjson",
        )


def comparison_preview(result, boxes, size, colophon=()):
    pending = result["status"] == "caption_review_required" and boxes is not None
    if pending:
        return make_record(result["url"] or "", result["image"], result["caption"], "relevant",
                           boxes, size, True, colophon=colophon)
    return result


def matched_box_labels(result):
    return {
        tuple(region["bounding_box"]): region["text"]
        for region in result["ground_truth"] if region["text_source"] == "caption"
    }


def highlight_text(text, spans):
    matched = {
        index
        for start, end in spans
        for index in range(start, end)
    }
    parts = []
    han_index = 0
    marking = False
    for char in text:
        selected = bool(han(char)) and han_index in matched
        if selected != marking:
            parts.append("<mark>" if selected else "</mark>")
            marking = selected
        parts.append(escape(char))
        han_index += bool(han(char))
    if marking:
        parts.append("</mark>")
    return "".join(parts)


def show_comparison(result, preview, boxes):
    percentage = preview["percentage"]
    score, verify = st.columns(2)
    score.metric("Tỷ lệ chữ caption đã gắn khung", "Chưa có điểm" if percentage is None else f"{percentage:.2f}%")
    verify.metric("verify", json.dumps(result["verify"]))
    if preview is not result:
        st.caption("Tỷ lệ ước tính. Chọn Khớp ảnh để chốt kết quả.")
    used = preview["caption_characters_used"]
    total = preview["caption_characters_total"]
    if percentage is not None:
        st.caption(f"{used}/{total} chữ Hán–Nôm trong caption đã gắn vào khung OCR.")
    if preview["caption_clean"]:
        st.markdown("**Caption chuẩn hóa**")
        spans = [span["caption_span"] for match in preview["caption_matches"] for span in match["spans"]]
        spans.extend(region["caption_span"] for region in preview["ground_truth"] if "caption_span" in region)
        highlighted = highlight_text(preview["caption_clean"], spans)
        st.html(f'<div class="yc1-caption-match">{highlighted}</div>')
    if boxes:
        st.markdown("**Nhãn đề xuất theo khung**")
        regions = {tuple(region["bounding_box"]): region for region in ocr_preview_regions(preview, boxes)}
        partial = {tuple(match["bounding_box"]): [span["ocr_span"] for span in match["spans"]]
                   for match in preview["caption_matches"]}
        rows = []
        for _, box in boxes:
            region = regions.get(tuple(box))
            if region:
                source = region["text_source"]
                style = "yc1-box-match" if source == "caption" else "yc1-box-unmatched"
                note = REGION_SOURCE_LABELS[source]
                content = (highlight_text(region["text"], partial.get(tuple(box), []))
                           if source == "caption_and_qwen" else escape(region["text"]))
                text = f'<span class="{style}">{content}</span> <small>{note}</small>'
            else:
                text = '<small>Không có chữ trong khung</small>'
            rows.append(f"<li>{text}</li>")
        st.html(f'<ol>{"".join(rows)}</ol>')
        st.caption("Chữ xanh lấy từ caption Facebook. Chữ Qwen ngoài lạc khoản chỉ dùng để tham khảo.")
    if result["status"] == "caption_alignment_required":
        st.warning("Chưa tìm được đoạn khớp với caption. Kiểm tra chữ Qwen trước khi chốt.")
    elif result["status"] == "caption_unavailable":
        st.caption("Cần caption khớp ảnh để điền chữ vào các khung chính.")


REVIEW_LABELS = {"pending": "Chưa đánh giá", "correct": "Đúng", "incorrect": "Sai", "needs_edit": "Cần sửa"}
REGION_SOURCE_LABELS = {
    "caption": "Caption",
    "caption_and_qwen": "Caption (green) + Qwen OCR (red)",
    "qwen_fallback": "Qwen OCR (red)",
    "ocr_colophon": "OCR lạc khoản",
    "human_review": "Người duyệt",
}


def apply_review_edits(result, boxes, review, demo):
    if not review:
        return result
    edited = {tuple(boxes[index][1]): text for index, text in review["edits"].items()}
    regions = [region for region in result["ground_truth"] if tuple(region["bounding_box"]) not in edited]
    regions.extend({"text": text, "bounding_box": list(box), "text_source": "human_review"}
                   for box, text in edited.items() if text)
    regions.sort(key=box_reading_order)
    matches = [match for match in result["caption_matches"] if tuple(match["bounding_box"]) not in edited]
    used = caption_characters_used(regions, result["caption_clean"], result["image_size"])
    matched = matched_character_count(matches)
    denominator = result["caption_characters_total"]
    percentage = round(100 * used / denominator, 4) if result["percentage"] is not None and denominator else None
    label_source = result["label_source"]
    if edited:
        sources = {region["text_source"] for region in regions}
        label_source = next(iter(sources)) if len(sources) == 1 else "mixed_review" if sources else None
    return {**result, "review_status": review["decision"], "review_note": review["note"],
            "ground_truth": regions, "label": "\n".join(region["text"] for region in regions) or None,
            "label_source": label_source, "caption_characters_used": used,
            "caption_matches": matches, "caption_characters_matched": matched,
            "percentage": percentage,
            "verify": (not demo and percentage is not None and percentage > REVIEW_THRESHOLD
                       and review["decision"] not in ("incorrect", "needs_edit"))}


def show_regions(regions):
    st.dataframe(
        [{"Chữ trong nhãn": region["text"],
          "Nguồn chữ": REGION_SOURCE_LABELS[region["text_source"]],
          "[ymin, xmin, ymax, xmax]": region["bounding_box"]}
         for region in regions],
        hide_index=True,
    )


def edit_review(item, base, slot, next_index):
    review = item.get("human_review", {})
    boxes = item["boxes"] or []
    base_text = {tuple(region["bounding_box"]): region["text"] for region in base["ground_truth"]}
    defaults = [base_text.get(tuple(box), "") for _, box in boxes]
    with st.form(f"box_review:{slot}", border=False, enter_to_submit=False):
        decision = st.radio("Đánh giá kết quả", list(REVIEW_LABELS), format_func=REVIEW_LABELS.__getitem__,
                            index=list(REVIEW_LABELS).index(review.get("decision", "pending")), horizontal=True)
        rows = []
        if boxes:
            edits = review.get("edits", {})
            rows = st.data_editor(
                [{"Khung": index + 1, "OCR tham khảo": raw, "Chữ đã duyệt": edits.get(index, defaults[index])}
                 for index, (raw, _) in enumerate(boxes)],
                hide_index=True, disabled=["Khung", "OCR tham khảo"],
                column_config={"Chữ đã duyệt": st.column_config.TextColumn(help="Sửa chữ hoặc để trống để bỏ nhãn của khung.")},
                key=f"edit_boxes:{slot}:{item.get('editor_revision', 0)}",
            )
        note = st.text_area("Ghi chú duyệt", value=review.get("note", ""))
        save_col, next_col = st.columns(2)
        save = save_col.form_submit_button("Lưu đánh giá")
        save_next = next_col.form_submit_button("Lưu & sang bài sau", type="primary", disabled=next_index is None)
    if save or save_next:
        edited_texts = [clean_caption(row["Chữ đã duyệt"] or "") for row in rows]
        item["human_review"] = {"decision": decision, "note": note.strip(),
                                "edits": {i: text for i, text in enumerate(edited_texts) if text != defaults[i]}}
        item["editor_revision"] = item.get("editor_revision", 0) + 1
        if save_next:
            st.session_state["yc1_jump_target"] = next_index
        st.rerun()


def show_annotation_records(item, result, base, slot, next_index):
    boxes = item["boxes"]
    machine_col, human_col = st.columns(2)
    with machine_col.container(border=True):
        st.markdown("**Máy tự tạo · Xem trước**")
        st.caption("Tự căn caption vào các khung. Chữ Qwen ngoài lạc khoản chỉ hiện để tham khảo.")
        automatic = make_record(item["url"], item["name"], item["caption"], "relevant",
                                boxes, item["image"].size, item["demo"])
        preview = ocr_preview_regions(automatic, boxes or [])
        if preview:
            show_regions(preview)
        elif boxes is None:
            st.caption("Chạy OCR để tạo bản xem trước.")
        else:
            st.caption("Qwen chưa đọc được chữ Hán–Nôm trong các khung.")

    with human_col.container(border=True):
        st.markdown("**Bản người duyệt · JSONL**")
        if result["status"] == "caption_review_required":
            st.caption("Caption đang chờ duyệt. Chọn Khớp ảnh để chốt các vùng đã căn.")
        if result["ground_truth"]:
            show_regions(result["ground_truth"])
        elif boxes is None:
            st.caption("Chạy OCR để có tọa độ trước khi chốt nhãn.")
        elif result["status"] != "caption_review_required":
            st.caption("Chưa có vùng chữ đủ điều kiện đưa vào nhãn.")
        if "review_status" in result:
            st.caption(f"Đã lưu đánh giá · {REVIEW_LABELS[result['review_status']]}")
        with st.expander("Sửa nhãn và đánh giá", expanded=True):
            edit_review(item, base, slot, next_index)
        with st.expander("Xem bản ghi JSONL"):
            st.json(ordered_record(result), expanded=False)
        st.download_button("Tải bản ghi JSONL", serialize_records([result]),
                           file_name=f"yc1-{result['post_id'] or 'review'}.jsonl",
                           mime="application/x-ndjson", key=f"jsonl:{slot}")


def prepare_image(data, name, caption, url, model, key, *, demo=False):
    image = demo_image() if demo else read_image(data)
    boxes = DEMO_BOXES if demo else None
    status = "Mẫu minh họa" if demo else "Đã nạp ảnh"
    if key and not demo:
        try:
            started = perf_counter()
            boxes = detect(image, model, key)
            status = f"{model} · {len(boxes)} vùng chữ · {perf_counter() - started:.1f} giây"
        except RuntimeError as error:
            status = public_ocr_error(error)
        except (ValueError, TypeError, KeyError, IndexError, OverflowError):
            status = "OCR trả dữ liệu vùng chữ không hợp lệ."
    box_model = model if boxes is not None else None
    return {
        "data": data, "image": image, "caption": caption, "name": name, "url": url,
        "boxes": boxes, "box_model": box_model, "status": status, "demo": demo,
    }


def prepare_post(url, model, key):
    try:
        data, caption = facebook_first_photo(url)
        item = prepare_image(data, f"{POST_URL.fullmatch(url)[1]}-first.jpg", caption, url, model, key)
        item["facebook_post"] = True
        return item
    except FirstPhotoUnavailable:
        return {"url": url, "status": "Facebook chưa cung cấp thứ tự ảnh. Chọn Ảnh trên máy để nạp ảnh đầu tiên của bài."}
    except (OSError, ValueError, Image.DecompressionBombError):
        return {"url": url, "status": "Facebook chưa trả ảnh của bài này. Có thể tải ảnh từ máy."}


def source_form(key):
    source = st.radio("Nguồn ảnh", ["Link Facebook", "Ảnh trên máy", "Mẫu minh họa"], horizontal=True)
    with st.form("new_run", border=False, enter_to_submit=False):
        if source == "Link Facebook":
            pasted = st.text_area("Link bài Facebook công khai", placeholder="Dán một hoặc nhiều link bài nhóm Facebook.")
            upload = st.file_uploader("Danh sách link TXT", type=["txt"], max_upload_size=1)
            teacher = st.checkbox("Thêm 11 bài của thầy")
        elif source == "Ảnh trên máy":
            upload = st.file_uploader("Ảnh JPEG, PNG hoặc WebP", type=["jpeg", "jpg", "png", "webp"],
                                      max_upload_size=MAX_IMAGE_BYTES // (1024 * 1024))
            caption = st.text_area("Caption gốc")
            post_link = st.text_input("Link bài Facebook (tùy chọn)")
        recognize = source != "Mẫu minh họa" and st.checkbox("Chạy Qwen", value=bool(key), disabled=not key)
        if source != "Mẫu minh họa" and not key:
            st.caption("Thêm DASHSCOPE_TOKEN_PLAN_KEY trong Settings → Secrets. "
                       "Khi chạy local, đặt khóa trong .streamlit/secrets.toml dưới thư mục chạy lệnh.")
        if not st.form_submit_button("Bắt đầu", type="primary"):
            return None
    if source == "Mẫu minh họa":
        return ([("", None, "yc1-demo.png", "天")], False, True)
    if source == "Ảnh trên máy":
        if not upload:
            st.warning("Chọn ảnh trước khi bắt đầu.")
            return None
        url = ""
        if post_link.strip():
            links, invalid = parse_batch_links(post_link)
            if invalid or len(links) != 1:
                st.error("Nhập một link bài viết Facebook hợp lệ.")
                return None
            url = links[0]
        return ([(url, upload.getvalue(), upload.name, caption)], recognize, False)

    try:
        supplied = upload.getvalue().decode("utf-8-sig") if upload else ""
    except UnicodeDecodeError:
        st.error("Hãy lưu tệp TXT theo mã hóa UTF-8.")
        return None
    reference = TEACHER_LIST.read_text(encoding="utf-8-sig") if teacher else ""
    links, invalid = parse_batch_links("\n".join((pasted, supplied, reference)))
    if invalid:
        st.warning(f"Bỏ qua {len(invalid)} link không đúng định dạng bài nhóm Facebook.")
    if not links or len(links) > BATCH_LIMIT:
        st.error(f"Nhập từ 1 đến {BATCH_LIMIT} link hợp lệ.")
        return None
    return ([(url, None, "", "") for url in links], recognize, False)


def result_heading(item):
    url = item["url"]
    if url:
        st.markdown(f"### [Bài {POST_URL.fullmatch(url)[1]}]({url})")
    else:
        st.subheader(item["name"])
    st.caption(item["status"])


def review_result(item, slot, next_index=None):
    result_heading(item)
    if "image" not in item:
        return

    image, demo = item["image"], item["demo"]
    boxes = item["boxes"]
    colophon = ()
    left, right = st.columns([1.2, 1], gap="medium")
    with left:
        show_boxes = bool(boxes) and st.toggle("Hiện khung chữ", value=True, key=f"boxes:{slot}")
        preview = st.empty()
        if boxes and not demo:
            colophon = st.multiselect(
                "Khung lạc khoản", options=[index for index, (text, _) in enumerate(boxes) if han(text)],
                format_func=lambda index: f"{index + 1} · {boxes[index][0]}",
                help="Chọn số trên ảnh để dùng chữ OCR cho đúng khung lạc khoản.",
                key=f"colophon:{slot}",
            )
        if item["data"]:
            download_label = "Tải ảnh đầu của bài" if item.get("facebook_post") else "Tải ảnh gốc"
            st.download_button(download_label, item["data"], file_name=item["name"], key=f"image:{slot}")
        if boxes:
            with st.expander("OCR gốc và tọa độ từng khung"):
                st.dataframe([{"Khung": number, **region}
                              for number, region in enumerate(region_records(boxes), 1)], hide_index=True)
    with right:
        comparison_panel = st.empty()
        caption, relevance, excerpt = item.get("review", (item["caption"], None, ""))
        with st.form(f"review:{slot}", border=False, enter_to_submit=False):
            new_caption = st.text_area("Caption gốc", value=caption,
                                        disabled=bool(item.get("facebook_post") and item["caption"]))
            new_excerpt = st.text_input("Đoạn caption khớp ảnh (tùy chọn)", value=excerpt).strip()
            accept, reject, pending = st.columns(3)
            accepted = accept.form_submit_button("Khớp ảnh", type="primary")
            rejected = reject.form_submit_button("Không liên quan")
            reset = pending.form_submit_button("Chưa duyệt")
        if accepted or rejected or reset:
            clean = han(clean_caption(new_excerpt))
            if accepted and new_excerpt and (not clean or clean not in han(clean_caption(new_caption))):
                st.error("Đoạn khớp ảnh phải chứa chữ Hán–Nôm trong caption gốc.")
            else:
                caption = new_caption
                relevance = "relevant" if accepted else "irrelevant" if rejected else None
                excerpt = new_excerpt if accepted else ""
                item["review"] = (caption, relevance, excerpt)
                item["editor_revision"] = item.get("editor_revision", 0) + 1

        base = make_record(item["url"], item["name"], caption, relevance, boxes, image.size, demo,
                           excerpt, box_model=item["box_model"], colophon=colophon)
        result = apply_review_edits(base, boxes or [], item.get("human_review"), demo)
        comparison = comparison_preview(result, boxes, image.size, colophon)
        with comparison_panel.container():
            show_comparison(result, comparison, boxes)
        item["record"] = result
    with preview.container():
        show_image(image, boxes if show_boxes else None, matched_box_labels(comparison))
    show_annotation_records(item, result, base, slot, next_index)


def annotation_workspace(model, key):
    with st.container(border=True):
        st.subheader("Nhập dữ liệu", anchor=False)
        request = source_form(key)
        if key:
            st.caption(model)

    if request:
        inputs, recognize, demo = request
        st.session_state["yc1_run"] = st.session_state.get("yc1_run", 0) + 1
        items = []
        st.session_state["yc1_items"] = items
        progress = st.progress(0, text="Đang xử lý ảnh…")
        activity = st.container()
        ocr_key = key if recognize else ""
        for index, (url, data, name, caption) in enumerate(inputs, 1):
            if url and data is None:
                item = prepare_post(url, model, ocr_key)
            else:
                try:
                    item = prepare_image(data, name, caption, url, model, ocr_key, demo=demo)
                except (OSError, ValueError, Image.DecompressionBombError):
                    item = {"url": "", "name": name, "status": "Không mở được ảnh. Kiểm tra định dạng và kích thước."}
            items.append(item)
            progress.progress(index / len(inputs), text=f"Đã xử lý {index}/{len(inputs)}")
            # Render each finished result before the next network call begins.
            with activity.container(border=True):
                result_heading(item)
                if "image" in item:
                    record = make_record(item["url"], item["name"], item["caption"], None,
                                         item["boxes"], item["image"].size, demo,
                                         box_model=item["box_model"])
                    comparison = comparison_preview(record, item["boxes"], item["image"].size)
                    preview, details = st.columns(2)
                    with preview:
                        show_image(item["image"], item["boxes"], matched_box_labels(comparison))
                    with details:
                        show_comparison(record, comparison, item["boxes"])
        st.rerun()

    items = st.session_state.get("yc1_items", [])
    if not items:
        return
    st.subheader("Kết quả", anchor=False)
    reviewable = [index for index, item in enumerate(items) if "image" in item]
    next_items = dict(zip(reviewable, reviewable[1:]))
    for index, item in enumerate(items):
        with st.container(key=f"yc1_result_{index}", border=True):
            review_result(item, f"{st.session_state['yc1_run']}:{index}", next_items.get(index))
    if len(items) > 1:
        show_batch_results({item["url"]: item for item in items})
    target = st.session_state.pop("yc1_jump_target", None)
    if target is not None:
        st.html(f'''<script>requestAnimationFrame(() => {{
            document.querySelector('.st-key-yc1_result_{target}')?.scrollIntoView({{block: 'start'}});
        }});</script>''', unsafe_allow_javascript=True)


def manifest_records(data):
    records = []
    for index, line in enumerate(data.decode("utf-8-sig").splitlines(), 1):
        if not line.strip():
            continue
        try:
            record = json.loads(line)
        except ValueError:
            raise ValueError(f"Dòng {index} không phải JSON hợp lệ.") from None
        if not isinstance(record, dict):
            raise ValueError(f"Dòng {index} phải là một đối tượng JSON.")
        records.append(record)
    if not 1 <= len(records) <= BATCH_LIMIT:
        raise ValueError(f"Mỗi lượt xử lý từ 1 đến {BATCH_LIMIT} bản ghi.")
    return records


def upload_name(path):
    return path.replace("\\", "/").rsplit("/", 1)[-1].casefold() if isinstance(path, str) else ""


def verify_uploads(manifest, uploads, qwen_model, token_key, gemini_model, gemini_key, *, caption_first=False):
    records = manifest_records(manifest.getvalue())
    images = {upload_name(upload.name): upload for upload in uploads}
    if len(images) != len(uploads):
        raise ValueError("Các ảnh tải lên phải có tên khác nhau để ghép đúng bản ghi.")

    def load_uploaded_image(path):
        upload = images.get(upload_name(path))
        if upload is None:
            raise ValueError("Chưa tải ảnh tương ứng với bản ghi")
        image = read_image(upload.getvalue())
        return encode_image(image), "image/jpeg", *image.size

    results = []
    progress = st.progress(0, text="Đang xác minh nhãn…")
    process = label_from_caption if caption_first else verify_image
    for index, record in enumerate(records, 1):
        results.append(process(record, load_uploaded_image, gemini_model, qwen_model,
                               token_plan_key=token_key, gemini_key=gemini_key))
        progress.progress(index / len(records), text=f"Đã xử lý {index}/{len(records)} bản ghi")
    return results


def jsonl_workspace(qwen_model, token_key, gemini_model, gemini_key):
    st.subheader("Xác minh nhãn JSONL")
    st.caption("Tải tệp JSONL có image và caption hoặc label, cùng các ảnh tương ứng.")
    if not token_key:
        st.warning("Cần cấu hình khóa Alibaba Token Plan để Qwen chạy lượt OCR đầu.")
    elif not gemini_key:
        st.info("App dùng Qwen để đối chiếu. Cần thêm GEMINI_API_KEY để tạo nhãn OCR đồng thuận.")
    with st.form("jsonl_verification", enter_to_submit=False):
        mode = st.radio("Cách xử lý", ["Tạo nhãn ưu tiên caption", "Xác minh nhãn có sẵn"], horizontal=True)
        manifest = st.file_uploader("Tệp nhãn JSONL", type=["jsonl"], max_upload_size=1)
        images = st.file_uploader("Ảnh tương ứng", type=["jpg", "jpeg", "png", "webp"],
                                  accept_multiple_files=True, max_upload_size=MAX_IMAGE_BYTES // (1024 * 1024))
        submitted = st.form_submit_button("Xác minh và tạo ground_truth", type="primary",
                                          disabled=not token_key)
    if submitted:
        st.session_state.pop("verified_jsonl", None)
        if manifest is None or not images:
            st.error("Tải tệp JSONL và ít nhất một ảnh để bắt đầu.")
        else:
            try:
                st.session_state["verified_jsonl"] = verify_uploads(
                    manifest, images, qwen_model, token_key, gemini_model, gemini_key,
                    caption_first=mode == "Tạo nhãn ưu tiên caption",
                )
            except UnicodeDecodeError:
                st.error("Tệp JSONL phải dùng mã hóa UTF-8.")
            except ValueError as error:
                st.error(str(error))
    results = st.session_state.get("verified_jsonl", [])
    if results:
        st.dataframe([{
            "Ảnh": row.get("image"), "Tỷ lệ nhãn đầu vào khớp ảnh (%)": row["percentage"], "verify": row["verify"],
            "Nguồn nhãn": row.get("label_source"), "Trạng thái": row.get("status", row["ocr_status"]),
            "Khung ground_truth": len(row["ground_truth"]), "Trạng thái OCR": row["ocr_status"],
            "API có kết quả": ", ".join(row["ocr_evidence"]), "API lỗi": ", ".join(row["ocr_errors"]),
        } for row in results], hide_index=True)
        output = serialize_records(results)
        st.download_button("Tải JSONL đã xác minh", output, file_name="yc1-verified.jsonl",
                           mime="application/x-ndjson")
        with st.expander("Xem JSONL đã xác minh"):
            st.code(output, language="json")


def main():
    st.set_page_config(page_title="YC1 · Duyệt nhãn ảnh", layout="wide", initial_sidebar_state="collapsed")
    st.html(APP_CSS)
    title, theme = st.columns([4, 1])
    title.title("Duyệt nhãn ảnh", anchor=False)
    theme.html(THEME_SWITCH, unsafe_allow_javascript=True)
    model, key = qwen_settings()
    gemini_model = server_setting("GEMINI_MODEL").removeprefix("models/") or "gemini-2.5-flash"
    gemini_key = server_setting("GEMINI_API_KEY")
    annotation, verification = st.tabs(["Duyệt từ ảnh", "Xác minh JSONL"])
    with annotation:
        annotation_workspace(model, key)
    with verification:
        jsonl_workspace(model, key, gemini_model, gemini_key)


if __name__ == "__main__":
    main()

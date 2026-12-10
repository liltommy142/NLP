"""Load public posts or images, review OCR regions, and export YC1 annotations."""

import base64
import io
import json
import math
import os
import re
from html.parser import HTMLParser
from urllib.parse import urlsplit
from urllib.request import build_opener
from pathlib import Path
from time import perf_counter

import streamlit as st
from PIL import Image, ImageDraw
from streamlit.errors import StreamlitSecretNotFoundError

from yc1_clean_labels import clean_caption, consensus, stage
from yc1_ocr import (
    REVIEW_THRESHOLD, TOKEN_PLAN_QWEN_MAX, NoRedirect,
    analyze, gemini, han, token_plan_vision,
)

TEACHER_LIST = Path(__file__).resolve().parents[2] / "reference" / "詩情畫意筆墨結緣.txt"
POST_URL = re.compile(r"https://www\.facebook\.com/groups/[0-9]+/posts/([0-9]+)/?")
MAX_IMAGE_BYTES = 10 * 1024 * 1024
MAX_IMAGE_PIXELS = 24_000_000
OCR_MAX_IMAGE_EDGE = 1800
DEMO_BOXES = [("天", [29, 74, 116, 157])]
DEFAULT_GEMINI_MODEL = "gemini-flash-latest"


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

    def handle_starttag(self, tag, attributes):
        if tag != "meta":
            return
        meta = dict(attributes)
        name, value = meta.get("property"), meta.get("content")
        if name in {"og:url", "og:image", "og:description"} and value:
            self.values.setdefault(name, value)


def facebook_preview(url):
    if not POST_URL.fullmatch(url):
        raise ValueError("URL bài viết không hợp lệ.")
    opener = build_opener(NoRedirect)
    with opener.open(url, timeout=12) as response:
        page = response.read(2_000_000).decode("utf-8", errors="replace")
    metadata = OpenGraph()
    metadata.feed(page)
    canonical = metadata.values.get("og:url", "")
    if canonical.rstrip("/") != url.rstrip("/"):
        raise ValueError("Facebook không trả về đúng bài đã chọn.")
    image_url = metadata.values.get("og:image", "")
    target = urlsplit(image_url)
    if (target.scheme != "https" or target.username is not None
            or target.port not in (None, 443)
            or not (target.hostname or "").endswith(".fbcdn.net")):
        raise ValueError("Bài viết không có ảnh xem trước từ Facebook.")
    if any(segment in {"t39.30808-1", "t1.6435-1"} for segment in target.path.split("/")):
        raise ValueError("Ảnh xem trước là ảnh đại diện, không phải ảnh của bài.")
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


def gemini_settings():
    model = server_setting("GEMINI_MODEL") or DEFAULT_GEMINI_MODEL
    return model.removeprefix("models/"), server_setting("GEMINI_API_KEY")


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


def make_record(url, name, caption, relevance, boxes, size, demo, excerpt="", *, box_model=None):
    match = POST_URL.fullmatch(url)
    result = stage({
        "post_id": match[1] if match else None,
        "url": url or None,
        "image": name,
        "caption": caption,
        "caption_relevance": relevance,
    }, None)
    if result["label"] and excerpt:
        result["caption_excerpt"] = excerpt
        result["label"] = clean_caption(excerpt)
    width, height = size
    result.update(
        image_size=[width, height],
        box_model="demo_fixture" if demo else box_model,
        detected_boxes=region_records(boxes or []),
        percentage=None,
        verify=False,
    )
    if result["label"] and boxes is not None:
        ground_truth = align_caption(boxes, result["label"], size)
        percentage = 100 * sum(len(region["text"]) for region in ground_truth) / len(han(result["caption_clean"]))
        result.update(
            percentage=round(percentage, 4),
            verify=not demo and percentage > REVIEW_THRESHOLD,
            ground_truth=ground_truth,
        )
    return result


def align_caption(boxes, caption, size):
    _, aligned, _ = analyze(boxes, han(caption), *size)
    return [aligned[span] for span in sorted(aligned)]


def review_ocr_fallback(result, source_key, fallbacks, image, boxes, qwen_config, gemini_config):
    model, key = qwen_config
    gemini_model, gemini_key = gemini_config
    with st.expander("Tạo nhãn thay thế bằng Qwen và Gemini", expanded=True):
        if st.button("Đối chiếu hai kết quả OCR", key=f"compare_ocr:{source_key}"):
            if not all((gemini_key, gemini_model)):
                st.warning("Gemini chưa được cấu hình trên máy chủ.")
            elif boxes is None and not all((key, model)):
                st.warning("Qwen chưa được cấu hình trên máy chủ.")
            else:
                with st.spinner("Đang đối chiếu Qwen và Gemini…"):
                    try:
                        qwen_boxes = detect(image, model, key) if boxes is None else boxes
                        gemini_boxes = pixel_boxes(gemini(
                            encode_image(image), "image/jpeg", *image.size,
                            api_key=gemini_key, model=gemini_model,
                        ), image.size)
                        evidence = {
                            f"qwen:{result['box_model'] or model}": region_records(qwen_boxes),
                            f"gemini:{gemini_model}": region_records(gemini_boxes),
                        }
                        agreed = sorted(consensus(evidence), key=lambda region: (
                            -(region["bounding_box"][1] + region["bounding_box"][3]),
                            region["bounding_box"][0],
                        ))
                        fallbacks[source_key] = {
                            "primary_boxes": qwen_boxes, "box_model": result["box_model"] or model,
                            "evidence": evidence, "agreed": agreed, "accepted": False,
                        }
                        st.rerun()
                    except RuntimeError as error:
                        st.error(public_ocr_error(error))
                    except (ValueError, TypeError, KeyError, IndexError, OverflowError):
                        st.error("API OCR trả dữ liệu vùng chữ không hợp lệ.")
        saved = fallbacks.get(source_key)
        if not saved:
            return
        result["ocr_evidence"] = saved["evidence"]
        if not saved["agreed"]:
            result["status"] = "ocr_disagreement"
            st.warning("Qwen và Gemini chưa thống nhất được vùng chữ nào.")
            return
        candidate = "\n".join(region["text"] for region in saved["agreed"])
        totals = " và ".join(str(len(regions)) for regions in saved["evidence"].values())
        st.caption(f"Hai API đồng thuận {len(saved['agreed'])} vùng. Qwen và Gemini lần lượt đọc được "
                   f"{totals} vùng. Hãy đối chiếu với ảnh để kiểm tra nhãn đã đủ chữ.")
        st.text(candidate)
        if saved["accepted"]:
            if st.button("Bỏ xác nhận nhãn thay thế", key=f"undo_ocr:{source_key}"):
                saved["accepted"] = False
                st.rerun()
        elif st.button("Xác nhận nhãn thay thế", key=f"accept_ocr:{source_key}", type="primary"):
            saved["accepted"] = True
            st.rerun()
        if saved["accepted"]:
            result.update(label=candidate, label_source="ocr_consensus",
                          status="ocr_accepted", ground_truth=saved["agreed"],
                          percentage=0.0 if result["caption_clean"] else None)
            st.success("Đã ghi nhãn thay thế vào bản ghi.")
        else:
            result.update(label_candidate=candidate, status="ocr_review_required")


def show_image(image, boxes):
    preview = image.copy()
    pen = ImageDraw.Draw(preview)
    thickness = max(2, round(max(image.size) / 320))
    for _, (y1, x1, y2, x2) in boxes or []:
        pen.rectangle((x1, y1, x2 - 1, y2 - 1), outline="#16a34a", width=thickness)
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
            "".join(json.dumps(record, ensure_ascii=False) + "\n" for record in records),
            file_name="yc1-danh-sach.jsonl", mime="application/x-ndjson",
        )


def show_score(result, boxes, size):
    percentage = result["percentage"]
    score, verify = st.columns(2)
    score.metric("Chữ caption vào nhãn cuối", "Chưa chốt" if percentage is None else f"{percentage:.2f}%")
    verify.metric("verify", json.dumps(result["verify"]))
    caption = result["caption_clean"]
    if percentage is None and caption and boxes is not None and result["status"] == "caption_review_required":
        proposed = align_caption(boxes, caption, size)
        count = sum(len(region["text"]) for region in proposed)
        st.caption(f"Ước tính trước khi duyệt: {count}/{len(han(caption))} chữ ({100 * count / len(han(caption)):.2f}%). Chọn Khớp ảnh để chốt.")
    elif percentage is not None:
        count = sum(len(region["text"]) for region in result["ground_truth"]) if result["label_source"] == "caption" else 0
        st.caption(f"{count}/{len(han(caption))} chữ Hán–Nôm trong caption gốc được đưa vào ground_truth.")


def prepare_image(data, name, caption, url, model, key, *, demo=False):
    image = demo_image() if demo else read_image(data)
    boxes = DEMO_BOXES if demo else None
    status = "Mẫu minh họa" if demo else "Đã nạp ảnh"
    if key and not demo:
        try:
            started = perf_counter()
            boxes = detect(image, model, key)
            status = f"Qwen · {len(boxes)} vùng chữ · {perf_counter() - started:.1f} giây"
        except RuntimeError as error:
            status = public_ocr_error(error)
        except (ValueError, TypeError, KeyError, IndexError, OverflowError):
            status = "Qwen trả dữ liệu vùng chữ không hợp lệ."
    box_model = model if boxes is not None else None
    return {
        "data": data, "image": image, "caption": caption, "name": name, "url": url,
        "boxes": boxes, "box_model": box_model, "status": status, "demo": demo,
    }


def prepare_post(url, model, key):
    try:
        data, caption = facebook_preview(url)
        return prepare_image(data, f"{POST_URL.fullmatch(url)[1]}-preview.jpg", caption, url, model, key)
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
        recognize = source != "Mẫu minh họa" and st.checkbox("Chạy Qwen", value=bool(key), disabled=not key)
        if source != "Mẫu minh họa" and not key:
            st.caption("Cấu hình DASHSCOPE_TOKEN_PLAN_KEY trên máy chủ để chạy Qwen.")
        if not st.form_submit_button("Bắt đầu", type="primary"):
            return None
    if source == "Mẫu minh họa":
        return ([("", None, "yc1-demo.png", "天")], False, True)
    if source == "Ảnh trên máy":
        if not upload:
            st.warning("Chọn ảnh trước khi bắt đầu.")
            return None
        return ([("", upload.getvalue(), upload.name, caption)], recognize, False)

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


def review_result(item, slot, qwen_config, gemini_config):
    result_heading(item)
    if "image" not in item:
        return

    image, demo = item["image"], item["demo"]
    fallbacks = item.setdefault("fallbacks", {})
    fallback = fallbacks.get(slot, {})
    boxes = item["boxes"] if item["boxes"] is not None else fallback.get("primary_boxes")
    box_model = item["box_model"] or fallback.get("box_model")
    left, right = st.columns([1.2, 1], gap="medium")
    with left:
        show_boxes = bool(boxes) and st.toggle("Hiện khung chữ", value=True, key=f"boxes:{slot}")
        show_image(image, boxes if show_boxes else None)
        if item["data"]:
            st.download_button("Tải ảnh gốc", item["data"], file_name=item["name"], key=f"image:{slot}")
        if boxes:
            with st.expander("Chữ và tọa độ từng vùng"):
                st.dataframe(region_records(boxes), hide_index=True)
    with right:
        caption, relevance, excerpt = item.get("review", (item["caption"], None, ""))
        with st.form(f"review:{slot}", border=False, enter_to_submit=False):
            new_caption = st.text_area("Caption gốc", value=caption)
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
                if relevance != "irrelevant" and clean_caption(caption) and fallback:
                    fallback["accepted"] = False

        result = make_record(item["url"], item["name"], caption, relevance, boxes, image.size, demo,
                             excerpt, box_model=box_model)
        if not result["label"] and result["status"] != "caption_review_required" and not demo:
            review_ocr_fallback(result, slot, fallbacks, image, boxes, qwen_config, gemini_config)
        show_score(result, boxes, image.size)
        if result["ground_truth"]:
            st.markdown("**Nhãn cuối có tọa độ**")
            st.text("\n".join(region["text"] for region in result["ground_truth"]))
        item["record"] = result
        st.download_button("Tải bản ghi JSONL", json.dumps(result, ensure_ascii=False) + "\n",
                           file_name=f"yc1-{result['post_id'] or 'review'}.jsonl",
                           mime="application/x-ndjson", key=f"jsonl:{slot}")
        with st.expander("Xem bản ghi JSONL"):
            st.json(result, expanded=False)


def main():
    st.set_page_config(page_title="YC1 · Duyệt nhãn ảnh", layout="wide", initial_sidebar_state="collapsed")
    st.html(APP_CSS)
    title, theme = st.columns([4, 1])
    title.title("Duyệt nhãn ảnh", anchor=False)
    theme.html(THEME_SWITCH, unsafe_allow_javascript=True)
    model, key = qwen_settings()
    gemini_config = gemini_settings()
    with st.container(border=True):
        st.subheader("Nhập dữ liệu", anchor=False)
        request = source_form(key)
        if key:
            st.caption(f"Alibaba Token Plan · {model}")

    if request:
        inputs, recognize, demo = request
        st.session_state["yc1_run"] = st.session_state.get("yc1_run", 0) + 1
        items = []
        st.session_state["yc1_items"] = items
        progress = st.progress(0, text="Đang xử lý ảnh…")
        activity = st.container()
        ocr_key = key if recognize else ""
        for index, (url, data, name, caption) in enumerate(inputs, 1):
            if url:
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
                    preview, details = st.columns([1, 1])
                    with preview:
                        show_image(item["image"], item["boxes"])
                    with details:
                        record = make_record(item["url"], item["name"], item["caption"], None,
                                             item["boxes"], item["image"].size, demo,
                                             box_model=item["box_model"])
                        show_score(record, item["boxes"], item["image"].size)
        st.rerun()

    items = st.session_state.get("yc1_items", [])
    if not items:
        return
    st.subheader("Kết quả", anchor=False)
    for index, item in enumerate(items):
        with st.container(key=f"yc1_result_{index}", border=True):
            review_result(item, f"{st.session_state['yc1_run']}:{index}", (model, key), gemini_config)
    if len(items) > 1:
        show_batch_results({item["url"]: item for item in items})


if __name__ == "__main__":
    main()

"""Review YC1 labels alongside Qwen text regions and export one JSONL record."""

import base64
import hashlib
import io
import json
import math
import os
import re
from dataclasses import dataclass
from html.parser import HTMLParser
from urllib.parse import urlsplit
from urllib.request import build_opener
from pathlib import Path

import streamlit as st
from PIL import Image, ImageDraw, UnidentifiedImageError

from yc1_clean_labels import clean_caption, consensus, stage
from yc1_ocr import (
    REVIEW_THRESHOLD, TOKEN_PLAN_BASE_URL, TOKEN_PLAN_QWEN, NoRedirect,
    analyze, compatible_vision, gemini, han,
)

TEACHER_LIST = Path(__file__).resolve().parents[2] / "reference" / "詩情畫意筆墨結緣.txt"
POST_URL = re.compile(r"https://www\.facebook\.com/groups/[0-9]+/posts/([0-9]+)/?")
MAX_IMAGE_BYTES = 10 * 1024 * 1024
MAX_IMAGE_PIXELS = 24_000_000
DEMO_BOXES = [("天", [29, 74, 116, 157])]
DEFAULT_GEMINI_MODEL = "gemini-flash-latest"


@dataclass(frozen=True)
class QwenProvider:
    base_url: str
    model: str
    key_env: str
    fit_format: bool = False


QWEN_PROVIDERS = {
    "Alibaba Cloud · Token Plan": QwenProvider(
        TOKEN_PLAN_BASE_URL, TOKEN_PLAN_QWEN, "DASHSCOPE_TOKEN_PLAN_KEY",
    ),
    "Alibaba Cloud · DashScope quốc tế (Singapore)": QwenProvider(
        "https://dashscope-intl.aliyuncs.com/compatible-mode/v1",
        "qwen3-vl-plus", "DASHSCOPE_INTL_API_KEY",
    ),
    "Alibaba Cloud · DashScope Trung Quốc (Bắc Kinh)": QwenProvider(
        "https://dashscope.aliyuncs.com/compatible-mode/v1",
        "qwen3-vl-plus", "DASHSCOPE_API_KEY",
    ),
    "FIT HCMUS": QwenProvider(
        "https://api-fit.hcmus.edu.vn/v1", "Qwen3.6-27B-CTX-256K", "FIT_API_KEY",
        fit_format=True,
    ),
}


APP_CSS = """
<style>
    [data-testid="stApp"] {
        --yc1-ink: light-dark(#2b241e, #f3eae0);
        --yc1-muted: light-dark(#6e5e50, #beac9f);
        --yc1-line: light-dark(#d8cfc1, #514138);
        --yc1-paper: light-dark(#fffdf8, #241e1b);
        --yc1-accent: light-dark(#a13b2d, #f2a38c);
        --yc1-selected: light-dark(#f8e9df, #402a24);
    }
    .block-container { max-width: 1160px; padding: 4.55rem 2rem 3rem; }
    .st-key-yc1_intro {
        border-top: 2px solid var(--yc1-ink);
        padding-block: 1.1rem 1rem;
    }
    .st-key-yc1_intro [data-testid="stVerticalBlock"] { gap: .35rem; }
    .st-key-yc1_intro h1 {
        padding: 0 0 .55rem;
        font-family: Georgia, serif;
        font-weight: 700;
        letter-spacing: -.05em;
        font-size: clamp(2.35rem, 6vw, 4.15rem);
        line-height: 1.07;
    }
    .yc1-kicker {
        display: inline-flex;
        align-items: center;
        gap: .65rem;
        color: var(--yc1-ink);
        margin: 0;
        font-size: .78rem;
        font-weight: 700;
        letter-spacing: .11em;
    }
    .yc1-kicker span {
        background: var(--yc1-accent);
        border-radius: .2rem;
        color: light-dark(#fffdf8, #27140f);
        padding: .25rem .42rem;
    }
    .st-key-yc1_intro [data-testid="stCaptionContainer"] {
        opacity: 1;
        margin-top: 1rem;
    }
    .st-key-yc1_intro [data-testid="stCaptionContainer"] p {
        color: var(--yc1-muted);
        font-size: .95rem;
    }
    [data-testid="stTabs"] [role="tablist"] { gap: .4rem; }
    [data-testid="stTabs"] [role="tab"] {
        min-height: 2.6rem;
        padding-inline: 1rem;
        font-weight: 650;
        border-radius: .45rem .45rem 0 0;
    }
    [data-testid="stTabs"] [role="tab"][aria-selected="true"] { background: var(--yc1-selected); }
    [data-testid="stTabs"] [role="tabpanel"] { padding-top: .95rem; }
    :is(.st-key-yc1_sources, .st-key-yc1_settings, .st-key-yc1_image, .st-key-yc1_review) {
        background: var(--yc1-paper);
        border-radius: .8rem;
        padding: clamp(1rem, 2.3vw, 1.6rem);
    }
    :is(.st-key-yc1_sources, .st-key-yc1_settings, .st-key-yc1_image, .st-key-yc1_review) h3 {
        padding: 0;
        font-size: 1.25rem;
        letter-spacing: -.025em;
    }
    .st-key-yc1_settings { background: light-dark(#f3eee5, #27211d); }
    .st-key-yc1_sources [data-testid="stRadio"] [role="radiogroup"] {
        display: grid;
        width: 100%;
        grid-template-columns: repeat(2, minmax(0, 1fr));
        align-items: stretch;
        gap: .45rem;
    }
    .st-key-yc1_sources [data-testid="stRadio"] [role="radiogroup"] label {
        min-height: 2.65rem;
        background: var(--yc1-paper);
        border: 1px solid var(--yc1-line);
        border-radius: .5rem;
        margin: 0;
        padding: .4rem .65rem;
    }
    .st-key-yc1_sources [data-testid="stRadio"] [role="radiogroup"] label:has(input:checked) {
        background: var(--yc1-selected);
        border-color: var(--yc1-accent);
    }
    .st-key-yc1_sources [data-testid="stFileUploaderDropzone"] {
        border: 1px dashed var(--yc1-line);
    }
    .yc1-preview {
        background: light-dark(#ede7db, #1b1816);
        border: 1px solid var(--yc1-line);
        border-radius: .65rem;
        margin: 0;
        overflow: hidden;
    }
    .yc1-preview img { display: block; width: 100%; max-height: 79vh; object-fit: contain; }
    .st-key-yc1_review code { white-space: pre-wrap; overflow-wrap: anywhere; }
    button[kind="primary"], button[kind="primaryFormSubmit"] { color: light-dark(#fff, #27140f); }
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
    @media (max-width: 760px) {
        .block-container { padding: 4.25rem 1rem 2rem; }
        :is(.st-key-yc1_sources_layout, .st-key-yc1_review_layout) [data-testid="stHorizontalBlock"] {
            flex-wrap: wrap;
        }
        :is(.st-key-yc1_sources_layout, .st-key-yc1_review_layout) [data-testid="stColumn"] {
            flex: 1 1 100%;
            min-width: 0;
        }
    }
    @media (max-width: 600px) {
        .st-key-yc1_intro [data-testid="stHorizontalBlock"] { flex-wrap: wrap; gap: .7rem; }
        .st-key-yc1_intro [data-testid="stColumn"] { flex: 1 1 100%; min-width: 0; }
        .st-key-yc1_theme_control { text-align: left; }
    }
    @media (max-width: 355px) {
        .st-key-yc1_sources [data-testid="stRadio"] [role="radiogroup"] {
            grid-template-columns: 1fr;
        }
    }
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


def qwen_inputs():
    providers = dict(QWEN_PROVIDERS)
    custom_base = os.environ.get("QWEN_CUSTOM_BASE_URL", "").strip().rstrip("/")
    try:
        custom = urlsplit(custom_base)
        if (custom.scheme == "https" and custom.hostname and custom.username is None
                and custom.port in (None, 443) and not custom.query and not custom.fragment):
            providers["Qwen · Endpoint do quản trị viên cấu hình"] = QwenProvider(
                custom_base, os.environ.get("QWEN_CUSTOM_MODEL", "").strip(), "QWEN_CUSTOM_API_KEY",
            )
    except ValueError:
        pass

    provider_name = st.selectbox("Nhà cung cấp Qwen", providers, key="qwen_provider")
    provider = providers[provider_name]
    key = st.text_input(
        "API key Qwen của bạn", type="password", key=f"qwen_key:{provider_name}",
        help="Dùng khóa do nhà cung cấp đã chọn cấp. Để trống nếu chỉ lấy ảnh và caption.",
    ).strip()
    with st.expander("Đổi model Qwen"):
        model = st.text_input(
            "Model ID", placeholder=provider.model, key=f"qwen_model:{provider_name}",
            help="Dùng tên model hỗ trợ ảnh mà khóa của bạn có quyền gọi.",
        ).strip() or provider.model
    return provider, model, key or os.environ.get(provider.key_env, "").strip()


def gemini_inputs():
    with st.expander("Gemini cho nhãn thay thế"):
        key = st.text_input(
            "API key Gemini", type="password",
            help="Dùng khi caption rỗng hoặc đã được đánh dấu không liên quan.",
        ).strip()
        model = st.text_input(
            "Model ID Gemini",
            value=os.environ.get("GEMINI_MODEL", "").strip() or DEFAULT_GEMINI_MODEL,
        ).strip()
    return model.removeprefix("models/"), key or os.environ.get("GEMINI_API_KEY", "").strip()


def encode_image(image):
    buffer = io.BytesIO()
    image.save(buffer, "JPEG", quality=95)
    return base64.b64encode(buffer.getvalue()).decode("ascii")


def detect(image, provider, model, key):
    boxes = compatible_vision(
        provider.base_url, model, encode_image(image), "image/jpeg", *image.size,
        api_key=key, fit_format=provider.fit_format,
    )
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
        label = han(result["label"])
        matched, aligned, _ = analyze(boxes, label, width, height)
        percentage = 100 * matched / len(label)
        result.update(
            percentage=round(percentage, 4),
            verify=not demo and percentage > REVIEW_THRESHOLD,
            ground_truth=[aligned[span] for span in sorted(aligned)],
        )
    return result


def review_ocr_fallback(result, source_key, fallbacks, image, boxes, qwen_config, gemini_config):
    provider, model, key = qwen_config
    gemini_model, gemini_key = gemini_config
    with st.expander("Tạo nhãn thay thế bằng Qwen và Gemini", expanded=True):
        if st.button("Đối chiếu hai kết quả OCR", key=f"compare_ocr:{source_key}"):
            if not all((gemini_key, gemini_model)):
                st.warning("Nhập API key và Model ID Gemini trong tab Nguồn dữ liệu.")
            elif boxes is None and not all((key, model)):
                st.warning("Chọn nhà cung cấp và nhập API key Qwen trong tab Nguồn dữ liệu.")
            else:
                with st.spinner("Đang đối chiếu Qwen và Gemini…"):
                    try:
                        qwen_boxes = detect(image, provider, model, key) if boxes is None else boxes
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
                        st.error(str(error))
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
                          status="ocr_accepted", ground_truth=saved["agreed"])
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


def load_batch(links, provider, model, key):
    progress = st.progress(0, text="Đang lấy bài viết…")
    results = {}
    for index, url in enumerate(links, 1):
        progress.progress((index - 1) / len(links), text=f"Đang xử lý bài {index}/{len(links)}")
        try:
            data, caption = facebook_preview(url)
            image = read_image(data)
        except (OSError, ValueError, Image.DecompressionBombError):
            results[url] = {"status": "Không lấy được ảnh công khai"}
            continue

        boxes = None
        status = "Đã lấy ảnh và caption"
        if key:
            try:
                boxes = detect(image, provider, model, key)
                status = f"Qwen phát hiện {len(boxes)} vùng"
            except RuntimeError as error:
                status = f"Đã lấy ảnh · {error}"
            except (ValueError, TypeError, KeyError, IndexError, OverflowError):
                status = "Đã lấy ảnh · Qwen trả dữ liệu box không hợp lệ."
        name = f"{POST_URL.fullmatch(url)[1]}-preview.jpg"
        record = make_record(url, name, caption, None, boxes, image.size, False,
                             box_model=model if boxes is not None else None)
        results[url] = {"data": data, "record": record, "status": status}
    progress.empty()
    return results


def batch_inputs(provider, model, key):
    with st.form("review_many", enter_to_submit=False, border=False):
        pasted = st.text_area(
            "Link bài viết Facebook", placeholder="Dán một hoặc nhiều link, mỗi link một dòng."
        )
        link_file = st.file_uploader("Hoặc tải danh sách .txt", type=["txt"], max_upload_size=1)
        teacher_links = st.checkbox("Thêm 11 bài của thầy")
        submitted = st.form_submit_button("Bắt đầu xử lý danh sách", type="primary")
    if submitted:
        try:
            file_text = link_file.getvalue().decode("utf-8-sig") if link_file else ""
        except UnicodeDecodeError:
            st.error("Hãy lưu tệp TXT theo mã hóa UTF-8.")
            return st.session_state.get("batch_results", {})
        reference = TEACHER_LIST.read_text(encoding="utf-8-sig") if teacher_links else ""
        links, rejected = parse_batch_links("\n".join((pasted, file_text, reference)))
        if rejected:
            st.warning(f"Bỏ qua {len(rejected)} mục không phải permalink bài nhóm Facebook hợp lệ.")
        if not links:
            st.error("Hãy nhập ít nhất một link bài viết dạng /groups/…/posts/… hoặc /permalink/…")
        elif len(links) > BATCH_LIMIT:
            st.error(f"Mỗi lượt hỗ trợ tối đa {BATCH_LIMIT} bài để giữ thời gian chờ phù hợp.")
        elif key and not model:
            st.error("Nhập Model ID hỗ trợ ảnh trước khi gọi Qwen.")
        else:
            st.session_state["batch_results"] = load_batch(links, provider, model, key)
            st.session_state["batch_reviews"] = {}
            st.session_state["batch_ocr_fallbacks"] = {}
    return st.session_state.get("batch_results", {})


def show_batch_results(results):
    records = []
    rows = []
    for url, item in results.items():
        record = item.get("record")
        rows.append({
            "Bài Facebook": url,
            "Tiến độ": item["status"],
            "Caption": record["caption"] if record else "",
            "Nhãn đã duyệt": (record["label"] or "") if record else "",
            "Box": len(record["detected_boxes"]) if record else 0,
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


def main():
    st.set_page_config(page_title="YC1 · Duyệt nhãn ảnh", layout="wide", initial_sidebar_state="collapsed")
    st.html(APP_CSS)
    with st.container(key="yc1_intro"):
        heading, theme = st.columns([3, 1], gap="small")
        with heading:
            st.html('<p class="yc1-kicker"><span>YC1</span> OCR HÁN–NÔM</p>')
            st.title("Duyệt nhãn ảnh", anchor=False)
            st.caption("Đối chiếu chữ trên ảnh với caption và xuất nhãn JSONL.")
        with theme.container(key="yc1_theme_control"):
            st.html(THEME_SWITCH, unsafe_allow_javascript=True)
    input_tab, review_tab = st.tabs(["Nguồn dữ liệu", "Duyệt kết quả"])
    empty_review = review_tab.empty()
    with empty_review.container(border=True):
        st.subheader("Chưa có ảnh để duyệt", anchor=False)
        st.caption("Mở ảnh trong Nguồn dữ liệu hoặc chọn Mẫu minh họa để thử duyệt.")

    with input_tab.container(key="yc1_sources_layout"):
        source_col, settings_col = st.columns([1.65, 1], gap="medium")
    source_panel = source_col.container(key="yc1_sources", border=True)
    with source_panel:
        st.subheader("Chọn ảnh", anchor=False)
        mode = st.radio(
            "Nguồn ảnh", ["Danh sách của thầy", "Nhập nhiều link", "Ảnh khác", "Mẫu minh họa"],
            horizontal=True, label_visibility="collapsed",
        )
    demo = mode == "Mẫu minh họa"
    teacher_mode = mode == "Danh sách của thầy"
    batch_mode = mode == "Nhập nhiều link"
    url = ""
    default_caption = "天" if demo else ""
    with source_panel:
        if teacher_mode:
            links = TEACHER_LIST.read_text(encoding="utf-8-sig").split()
            url = st.selectbox("Bài Facebook", links, format_func=lambda link: f"Bài {link.split('/')[-1]}")
        elif mode == "Ảnh khác":
            url = st.text_input("URL bài Facebook (tùy chọn)").strip()
            if url and not POST_URL.fullmatch(url):
                st.error("Nhập URL bài viết dạng https://www.facebook.com/groups/<id>/posts/<id>.")
                return
    with settings_col.container(key="yc1_settings", border=True):
        st.subheader("Cấu hình nhận dạng", anchor=False)
        if demo:
            st.caption("Mẫu minh họa có sẵn ảnh và khung chữ. Mở tab Duyệt kết quả để thử gán nhãn.")
        else:
            qwen_config = qwen_inputs()
            provider, model, key = qwen_config
            gemini_config = gemini_inputs()

    run_qwen = False
    box_model = None
    if batch_mode:
        with source_panel:
            results = batch_inputs(provider, model, key)
        if not results:
            return
        empty_review.empty()
        summary = review_tab.container(border=True)
        available = [link for link, item in results.items() if "record" in item]
        if not available:
            with summary:
                show_batch_results(results)
            return
        with review_tab, st.container(border=True):
            url = st.selectbox("Chọn bài để duyệt", available, format_func=lambda link: f"Bài {link.split('/')[-1]}")
        batch_item = results[url]
        data, captured = batch_item["data"], batch_item["record"]
        image = read_image(data)
        name, default_caption = captured["image"], captured["caption"]
        image_id = hashlib.sha256(data).hexdigest()
        box_model = captured["box_model"]
        batch_boxes = (
            [(region["text"], region["bounding_box"]) for region in captured["detected_boxes"]]
            if box_model else None
        )
    elif demo:
        image, name, image_id = demo_image(), "yc1-demo.png", "demo"
    else:
        with source_panel:
            if url:
                st.link_button("Mở bài trên Facebook", url)
            uploaded = st.file_uploader(
                "Ảnh của bài viết", type=["jpg", "jpeg", "png", "webp"], key=f"image:{url}",
                max_upload_size=MAX_IMAGE_BYTES // (1024 * 1024),
            )
            with st.form("start_review", enter_to_submit=False, border=False):
                start, preview_only = st.columns(2)
                with start:
                    run_qwen = st.form_submit_button(
                        "Bắt đầu", type="primary", width="stretch", disabled=not (url or uploaded),
                    )
                with preview_only:
                    fetch_only = st.form_submit_button(
                        "Chỉ lấy ảnh và caption", width="stretch", disabled=not url or uploaded is not None,
                    )
            if run_qwen and not key:
                st.warning("Nhập khóa Qwen để phát hiện box hoặc chọn Chỉ lấy ảnh và caption.")
                return
            if run_qwen and not model:
                st.warning("Nhập Model ID hỗ trợ ảnh trước khi gọi Qwen.")
                return

            preview = st.session_state.get("facebook_preview")
            if uploaded is None and url and (fetch_only or (run_qwen and (not preview or preview[0] != url))):
                with st.spinner("Đang lấy ảnh và caption từ Facebook…"):
                    try:
                        data, caption = facebook_preview(url)
                    except (OSError, ValueError, Image.DecompressionBombError):
                        st.warning("Facebook chưa trả ảnh xem trước cho bài này. "
                                   "Hãy tải ảnh từ máy hoặc chọn Mẫu minh họa.")
                        return
                    preview = (url, data, caption)
                    st.session_state["facebook_preview"] = preview

            if uploaded is not None:
                data, name = uploaded.getvalue(), uploaded.name
            elif preview and preview[0] == url:
                _, data, default_caption = preview
                name = f"{POST_URL.fullmatch(url)[1]}-preview.jpg"
                st.caption("Ảnh và caption xem trước từ Facebook. Hãy kiểm tra caption trước khi duyệt.")
            else:
                return
            try:
                image = read_image(data)
            except (ValueError, OSError, UnidentifiedImageError, Image.DecompressionBombError):
                st.error("Không mở được ảnh. Hãy chọn ảnh JPEG, PNG hoặc WebP tối đa 10 MB và 24 megapixel.")
                return
            image_id = hashlib.sha256(data).hexdigest()

    empty_review.empty()
    source_key = hashlib.sha256(f"{url}\n{image_id}".encode()).hexdigest()
    fallbacks = st.session_state.setdefault("batch_ocr_fallbacks" if batch_mode else "ocr_fallbacks", {})
    with review_tab.container(key="yc1_review_layout"):
        left, right = st.columns([1.25, 1], gap="medium")
    with left.container(key="yc1_image", border=True):
        st.subheader("Ảnh và khung chữ", anchor=False)
        boxes = DEMO_BOXES if demo else None
        if batch_mode:
            boxes = batch_boxes
            st.caption(batch_item["status"])
        elif not demo:
            if run_qwen:
                st.session_state.pop("detection", None)
                fallbacks.pop(source_key, None)
                with source_panel, st.spinner("Đang phát hiện vùng chữ…"):
                    try:
                        st.session_state["detection"] = (source_key, detect(image, provider, model, key), model)
                    except RuntimeError as error:
                        st.error(str(error))
                    except (ValueError, TypeError, KeyError, IndexError, OverflowError):
                        st.error("Qwen trả dữ liệu box không hợp lệ hoặc chưa hoàn chỉnh.")
            detection = st.session_state.get("detection")
            if detection and detection[0] == source_key:
                boxes = detection[1]
                box_model = detection[2] if len(detection) > 2 else TOKEN_PLAN_QWEN
                st.caption(f"Qwen phát hiện {len(boxes)} vùng chữ.")
        fallback = fallbacks.get(source_key)
        if boxes is None and fallback:
            boxes, box_model = fallback["primary_boxes"], fallback["box_model"]
        show_boxes = st.toggle("Hiện khung chữ", value=True) if boxes else False
        show_image(image, boxes if show_boxes else None)
        if not demo:
            st.download_button("Tải ảnh đang duyệt", data, file_name=name,
                               mime="application/octet-stream")
        if boxes:
            with st.expander("Chữ và tọa độ từng vùng"):
                st.dataframe(
                    [{"Chữ nhận dạng": text, "Box [ymin, xmin, ymax, xmax]": box}
                     for text, box in boxes],
                    hide_index=True,
                )
    with right.container(key="yc1_review", border=True):
        st.subheader("Duyệt nhãn", anchor=False)
        reviews = st.session_state.setdefault("batch_reviews", {}) if batch_mode else st.session_state
        review_slot = source_key if batch_mode else "caption_review"
        saved_review = reviews.get(review_slot)
        if saved_review and saved_review[0] != source_key:
            saved_review = None
        with st.form(f"caption_review:{source_key}", enter_to_submit=False, border=False):
            caption_input = st.text_area("Caption gốc", value=saved_review[1] if saved_review else default_caption)
            excerpt_input = st.text_area(
                "Đoạn caption khớp ảnh (tùy chọn)",
                value=saved_review[3] if saved_review else "",
                help="Chép đoạn chữ xuất hiện trên ảnh nếu caption còn có lời dẫn hoặc chú thích.",
            ).strip()
            st.write("Đối chiếu caption với ảnh")
            pending, relevant, irrelevant = st.columns(3)
            with pending:
                save_pending = st.form_submit_button("Chưa duyệt", width="stretch")
            with relevant:
                accept_caption = st.form_submit_button("Khớp ảnh", type="primary", width="stretch")
            with irrelevant:
                reject_caption = st.form_submit_button("Không liên quan", width="stretch")
        if save_pending or accept_caption or reject_caption:
            relevance = "relevant" if accept_caption else "irrelevant" if reject_caption else None
            excerpt = excerpt_input if accept_caption else ""
            cleaned_excerpt = han(clean_caption(excerpt))
            if excerpt and (not cleaned_excerpt or cleaned_excerpt not in han(clean_caption(caption_input))):
                reviews.pop(review_slot, None)
                st.error("Đoạn khớp ảnh phải chứa chữ Hán–Nôm và nằm trong caption gốc.")
            else:
                reviews[review_slot] = (source_key, caption_input, relevance, excerpt)
        saved_review = reviews.get(review_slot)
        caption, relevance, excerpt = default_caption, None, ""
        if saved_review and saved_review[0] == source_key:
            _, caption, relevance, excerpt = saved_review
        result = make_record(
            url, name, caption, relevance, boxes, image.size, demo, excerpt, box_model=box_model,
        )
        if result["label"]:
            st.success(f"Nhãn từ caption: {result['label']}")
        elif result["status"] == "caption_review_required":
            st.warning("Cần duyệt caption có chữ Hán–Nôm khớp ảnh.")
        elif not demo:
            review_ocr_fallback(result, source_key, fallbacks, image, boxes, qwen_config, gemini_config)
        else:
            st.warning("Cần nhãn thay thế. Hãy kiểm tra ảnh trước khi bổ sung nhãn.")
        if result["status"] in {"caption_accepted", "caption_review_required"} and fallback:
            fallback["accepted"] = False
        st.download_button(
            "Tải bản ghi JSONL", json.dumps(result, ensure_ascii=False) + "\n",
            file_name=f"yc1-{result['post_id'] or 'review'}.jsonl", mime="application/x-ndjson",
            width="stretch", icon=":material/download:",
        )
        if result["percentage"] is not None:
            st.caption(f"Tỷ lệ ký tự nhãn khớp OCR · {result['percentage']:.2f}%")
        with st.expander("Caption chuẩn hóa"):
            st.text(result["caption_clean"] or "∅")
        with st.expander("Xem bản ghi JSONL"):
            st.json(result, expanded=False)

    source_panel.caption("Mở tab **Duyệt kết quả** để đối chiếu ảnh và xuất JSONL.")
    if batch_mode:
        batch_item["record"] = result
        with summary:
            show_batch_results(results)


if __name__ == "__main__":
    main()

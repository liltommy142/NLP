"""Teacher's threshold and exclusions, with supplementary Han for chữ Nôm."""

import re

MIN_CHINESE_CHARS = 4
PHOTO_FORMATS = frozenset({"jpg", "jpeg", "png", "webp", "gif", "avif"})

SKIP_PATTERNS = [
    r"週[一二三四五六日末].{0,6}[課練]",
    r"毎日一字",
    r"每日一字",
    r"老師.*作品|國畫.*詩意|買鴻鈞",
    r"讀字時光",
]


def filter_chinese(text):
    return "".join(re.findall(
        r"[一-鿿㐀-䶿\U00020000-\U0002A6DF\U0002A700-\U0002B73F"
        r"\U0002B740-\U0002B81F\U0002B820-\U0002CEAF\U0002CEB0-\U0002EBEF"
        r"\U0002EBF0-\U0002EE5F\U00030000-\U000323AF]+", text or ""
    ))


def should_skip_caption(caption):
    """Tra ve ly do bo qua, hoac None neu caption dat (giong he thong chinh)."""
    if len(filter_chinese(caption)) < MIN_CHINESE_CHARS:
        return "thieu chu Han"
    for pat in SKIP_PATTERNS:
        if re.search(pat, caption):
            return "blacklist"
    return None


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

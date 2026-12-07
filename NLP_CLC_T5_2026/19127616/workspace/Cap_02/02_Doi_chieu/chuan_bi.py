import json
import re
from pathlib import Path

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
OCR = HERE.parent / "01_OCR"
RESULTS = OCR / "Ket_qua_chay_lai"
HAN_PAGES = range(5, 93)
VIET_PAGES = range(333, 385)
BLANK_HAN_PAGES = {22}


def read_lines(folder, prefix, page):
    path = RESULTS / folder / f"{prefix}{page:03}.json"
    rows = json.loads(path.read_text(encoding="utf-8"))
    return [{**row, "text": " ".join(row["text"].split())} for row in rows if row["text"].strip()]


def unit(text, page, end=None):
    return {"text": text, "start": page, "end": page if end is None else end}


def han_units():
    units = []
    for page in HAN_PAGES:
        if page in BLANK_HAN_PAGES:
            continue
        if page == HAN_PAGES.start:
            # Verified against PDF page 5, where overlapping OCR crops drop the title.
            texts = [
                "見聞小錄卷之六。",
                "封域。",
                "山西。",
                "洪德初名三江處，後始改。地狹民稠，風俗勤儉。",
                "國威之慈廉、丹鳳，多桑洲，尚蠶織。",
                "下會、天姥、綺羅、中瑞、大馮等社，善織絹紬綾羅各項，與厚絹各樣。",
                "艾棣社能作倭緞，備青紫碧黃各色，不減北國。",
                "三帶、廣威諸府，少稻田，多平野，與老洲土，每種蜀黍蕃",
            ]
            units.extend(unit(text, page) for text in texts)
            continue
        lines = read_lines("Han", "C", page)
        # Tesseract may detect two partially overlapping crops of the same column.
        kept = []
        for line in sorted(lines, key=lambda item: item["score"], reverse=True):
            x1, y1, x2, y2 = line["box"]
            if any(min(x2, a2) - max(x1, a1) > .55 * min(x2 - x1, a2 - a1)
                   and min(y2, b2) - max(y1, b1) > .65 * min(y2 - y1, b2 - b1)
                   for a1, b1, a2, b2 in (item["box"] for item in kept)):
                continue
            kept.append(line)
        kept.sort(key=lambda item: (-(item["box"][0] + item["box"][2]) // 80, item["box"][1]))
        texts = [item["text"] for item in kept if re.search(r"[\u3400-\u9fff]", item["text"])]
        if page == HAN_PAGES.stop - 1:
            joined = "。".join(texts)
            boundary = joined.find("廊墨二更")
            if boundary < 0:
                raise ValueError("Không tìm thấy mốc 廊墨二更 ở cuối Hán 92.")
            texts = joined[:boundary + len("廊墨二更")].split("。")
            texts = [text for text in texts if text]
        if not texts:
            raise ValueError(f"Hán trang {page}: chưa có chữ Hán OCR.")
        units.extend(unit(text, page) for text in texts)
    return units


def body_lines(page):
    path = OCR / "imgFromPdf" / "VIET" / f"{page-1:03}.png"
    with Image.open(path) as image:
        size = (round(image.width * 1.8), round(image.height * 1.8))
        dark = np.asarray(image.convert("RGB").resize(size, Image.Resampling.BICUBIC).convert("L")) < 125
    lines = sorted(read_lines("Viet", "V", page), key=lambda line: line["box"][1])
    cutoff = dark.shape[0] * .92
    for first, second in zip(lines, lines[1:]):
        bottom, top = first["box"][3], second["box"][1]
        if top - bottom < 35 or bottom < dark.shape[0] * .20:
            continue
        strip = dark[bottom:top].astype(np.uint8)
        if any(re.search(b"\x01{102}", row.tobytes()) for row in strip):
            cutoff = min(cutoff, top)
            break
    body = [line["text"] for line in lines if line["box"][1] < cutoff
            and not re.fullmatch(r"[\s\d.]+", line["text"])]
    if not body:
        raise ValueError(f"Việt trang {page}: chưa có thân bài OCR.")
    return body


def viet_units():
    units = []
    pending = ""
    start = VIET_PAGES.start
    for page in VIET_PAGES:
        body = body_lines(page)
        if page == VIET_PAGES.start:
            # The title and the Sơn Tây heading are independent from the first paragraph.
            title = []
            for line in body:
                title.append(line)
                if re.search(r"S[ƠO]N\s+T[ÂA]Y", line.upper()):
                    break
            if len(title) <= 5 and re.search(r"S[ƠO]N\s+T[ÂA]Y", title[-1].upper()):
                units.extend(unit(line, page) for line in title)
                body = body[len(title):]
        text = " ".join(body)
        if page == VIET_PAGES.start:
            # Tesseract misses the drop capital K at the start of the paragraph.
            text = re.sub(r"^hoảng\s+đầu", "Khoảng đầu", text, flags=re.I)
        if page == VIET_PAGES.stop - 1:
            # The supplied Hán scan ends at 廊墨二更, before the next mountain.
            end = re.search(r"đến làng Mực, hai\s+trống canh\s*\(đất phẳng, nước hơi độc\)", text, re.I)
            if end is None:
                raise ValueError("Không tìm thấy mốc làng Mực trên Việt 384.")
            text = text[:end.end()] + "."
        pieces = re.split(r'(?<=[.!?…])\s+(?=[\-–"“(]*\s*[A-ZÀ-ỸĐ])', text)
        for i, piece in enumerate(pieces):
            if not piece:
                continue
            if not pending:
                start = page
            pending = f"{pending} {piece}".strip()
            if i < len(pieces) - 1 or re.search(r'[.!?…][”"]?$', pending):
                units.append(unit(pending, start, page))
                pending = ""
        print(f"V{page:03}: {len(body)} dòng thân bài", flush=True)
    if pending:
        units.append(unit(pending, start, VIET_PAGES.stop - 1))
    return units


if __name__ == "__main__":
    result = {"han": han_units(), "viet": viet_units()}
    (HERE / "cap02_units.json").write_text(json.dumps(result, ensure_ascii=False), encoding="utf-8")
    print({side: len(units) for side, units in result.items()})

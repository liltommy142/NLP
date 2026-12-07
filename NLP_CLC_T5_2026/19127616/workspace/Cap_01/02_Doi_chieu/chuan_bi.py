import json
import re
from pathlib import Path

import numpy as np
from PIL import Image

root = Path(__file__).resolve().parent
ocr = root.parent / "01_OCR"
results = ocr / "Ket_qua_chay_lai"
viet_images = ocr / "imgFromPdf" / "VIET"


def read_json(folder, name):
    path = results / folder / f"{name}.json"
    lines = json.loads(path.read_text(encoding="utf-8"))
    if not lines:
        raise ValueError(f"{path.name}: kết quả OCR trống, cần kiểm tra ảnh nguồn.")
    for line in lines:
        line["text"] = " ".join(line["text"].split())
    return lines


def validate_inputs():
    required = [
        *(results / "Han" / f"C{page:03}.json" for page in range(1, 43)),
        *(results / "Viet" / f"V{page:03}.json" for page in range(298, 333)),
        *(viet_images / f"{page - 1:03}.png" for page in range(298, 333)),
    ]
    missing = [str(path.relative_to(ocr)) for path in required if not path.is_file()]
    if missing:
        examples = ", ".join(missing[:8])
        raise SystemExit(f"Thiếu {len(missing)} tệp bước OCR: {examples}. Chạy xong bước 1 trước.")


def vietnamese_image(page):
    with Image.open(viet_images / f"{page - 1:03}.png") as source:
        # Use the same size and resampling as chay_tesseract.py for its boxes.
        size = (round(source.width * 1.8), round(source.height * 1.8))
        return np.asarray(source.convert("RGB").resize(size, Image.Resampling.BICUBIC).convert("L"))


def vietnamese_units():
    units = []
    pending = ""
    start = 299
    for page in range(299, 333):
        img = vietnamese_image(page)
        lines = sorted(read_json("Viet", f"V{page:03}"), key=lambda line: line["box"][1])
        dark = img < 125
        cutoff = img.shape[0] * .90
        if page == 310:
            cutoff = 1731
        for a,b in zip(lines,lines[1:]):
            if b["box"][1]-a["box"][3] < 38:
                continue
            strip = dark[a["box"][3]:b["box"][1]]
            # The footnote separator is a horizontal rule, not a dense text line.
            if any(re.search(b"\x01{111}", row.astype(np.uint8).tobytes()) for row in strip):
                cutoff = b["box"][1]
                break
        body = [line["text"] for line in lines if line["box"][1] < cutoff
                and not re.fullmatch(r"[\s\d.]+",line["text"])]
        if page == 299:
            text = " ".join(body)
            split = re.search(r"Bởi vì", text, re.I)
            if not split:
                raise ValueError("Cannot find the Cap_01 demo boundary on V299")
            body = [text[split.start():]]
        text = " ".join(body)
        pieces = re.split(r"(?<=[.!?…])\s+(?=[\-–\"“(]*\s*[A-ZÀ-ỸĐ])",text)
        for i, piece in enumerate(pieces):
            if not piece:
                continue
            if not pending:
                start = page
            pending = " ".join(filter(None,[pending,piece])).strip()
            if i < len(pieces)-1 or re.search(r'[.!?…][”"]?$',pending):
                units.append({"text":pending,"start":start,"end":page})
                pending = ""
        print(f"V{page:03}: {len(body):2} body lines, last: {text[-100:]}")
    if pending:
        units.append({"text":pending,"start":start,"end":332})
    return units


def chinese_units():
    units = []
    for page in range(1, 44):
        if page == 43:
            units.append({"text":"非常之遇也。","start":43,"end":43})
            continue
        name = f"C{page:03}"
        candidates = sorted(read_json("Han", name), key=lambda col: col["score"], reverse=True)
        cols = []
        for col in candidates:
            x1,y1,x2,y2 = col["box"]
            if any(
                min(x2,a2)-max(x1,a1) > .55*min(x2-x1,a2-a1)
                and min(y2,b2)-max(y1,b1) > .65*min(y2-y1,b2-b1)
                for a1,b1,a2,b2 in (item["box"] for item in cols)
            ):
                continue
            cols.append(col)
        cols.sort(key=lambda col: (-(col["box"][0]+col["box"][2])//80,col["box"][1]))
        if page == 1:
            # Continue after the seven verified rows, which end at 企及者.
            joined = "".join(x["text"] for x in cols)
            match = re.search("企及者",joined)
            if not match:
                raise ValueError("Cannot find the Cap_01 demo boundary on C001")
            spans = [joined[match.end():]]
        else:
            spans = [x["text"].strip() for x in cols
                     if len(re.findall(r"[\u3400-\u9fff]", x["text"])) >= 4]
        if not spans:
            raise ValueError(f"No text extracted from Han page {page}")
        units.extend({"text":s,"start":page,"end":page} for s in spans if s)
    units[-2]["text"] = units[-2]["text"].rstrip("。")
    units[-2]["text"] += units[-1]["text"]
    units[-2]["end"] = 43
    return units[:-1]


if __name__ == "__main__":
    validate_inputs()
    data = {"han":chinese_units(),"viet":vietnamese_units()}
    (root / "cap01_units.json").write_text(json.dumps(data,ensure_ascii=False),encoding="utf-8")
    print({side:len(items) for side,items in data.items()})

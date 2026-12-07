import argparse
import json
from pathlib import Path

from PIL import Image
from tesserocr import PSM, RIL, PyTessBaseAPI, iterate_level


HERE = Path(__file__).resolve().parent
TESSDATA = HERE.parents[1] / ".cache" / "tessdata"


def recognize_lines(api, image):
    api.SetImage(image)
    api.Recognize()
    iterator = api.GetIterator()
    if iterator is None:
        return []

    lines = []
    for line in iterate_level(iterator, RIL.TEXTLINE):
        text = (line.GetUTF8Text(RIL.TEXTLINE) or "").strip()
        box = line.BoundingBox(RIL.TEXTLINE)
        if text and box:
            lines.append({"text": text, "score": line.Confidence(RIL.TEXTLINE) / 100, "box": box})
    return lines


def main():
    parser = argparse.ArgumentParser(description="OCR tiếng Việt hoặc dò cột Hán trên ảnh Cap_02.")
    parser.add_argument("side", choices=["han", "viet"])
    parser.add_argument("first", type=int, help="Trang PDF đầu tiên, bắt đầu từ 1")
    parser.add_argument("last", type=int, help="Trang PDF cuối, tính cả trang này")
    args = parser.parse_args()
    han = args.side == "han"
    first, last = (1, 92) if han else (333, 424)
    if not first <= args.first <= args.last <= last:
        parser.error(f"Phạm vi Cap_02: {first}–{last}.")

    folder = HERE / "imgFromPdf" / ("HAN" if han else "VIET")
    output = HERE / "Ket_qua_chay_lai" / ("Cot_Han" if han else "Viet")
    output.mkdir(parents=True, exist_ok=True)
    language = "chi_tra_vert" if han else "vie"
    mode = PSM.SINGLE_BLOCK_VERT_TEXT if han else PSM.AUTO
    with PyTessBaseAPI(path=str(TESSDATA), lang=language, psm=mode) as api:
        for page in range(args.first, args.last + 1):
            with Image.open(folder / f"{page - 1:03d}.png") as source:
                scale = 1.5 if han else 1.8
                image = source.convert("RGB").resize(
                    (round(source.width * scale), round(source.height * scale)),
                    Image.Resampling.BICUBIC,
                )
            if han:
                w, h = image.size
                left, right = (.065, .855) if page % 2 else (.145, .935)
                image = image.crop((int(w * left), int(h * .055), int(w * right), int(h * .945)))
            lines = recognize_lines(api, image)
            prefix = "C" if han else "V"
            name = f"{prefix}{page:03d}"
            if han:
                boxes = [line["box"] for line in lines if
                         line["box"][3] - line["box"][1] >= h * .10 and
                         line["box"][2] - line["box"][0] >= w * .045]
                if not boxes:
                    print(f"{name}: không dò được cột Hán", flush=True)
                boxes.sort(key=lambda box: -(box[0] + box[2]))
                image.save(output / f"{name}.png")
                data = boxes
            else:
                data = lines
            (output / f"{name}.json").write_text(
                json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8",
            )
            print(f"{name}: {len(data)} vùng", flush=True)


if __name__ == "__main__":
    main()

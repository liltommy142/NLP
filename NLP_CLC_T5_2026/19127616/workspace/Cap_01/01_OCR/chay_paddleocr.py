import argparse
import json
import os
from pathlib import Path

import numpy as np
from PIL import Image


HERE = Path(__file__).resolve().parent


def main():
    parser = argparse.ArgumentParser(description="Nhận dạng chữ Hán trong các cột đã dò bằng Tesseract.")
    parser.add_argument("first", type=int, help="Trang PDF đầu tiên, bắt đầu từ 1")
    parser.add_argument("last", type=int, help="Trang PDF cuối, tính cả trang này")
    parser.add_argument("--device", default="cpu")
    args = parser.parse_args()
    if not 1 <= args.first <= args.last <= 42:
        parser.error("Phạm vi Hán Cap_01: 1–42. Phần cuối trang 43 đã chép tay.")

    root = HERE / "Ket_qua_chay_lai"
    columns = root / "Cot_Han"
    output = root / "Han"
    pages = [f"C{page:03d}" for page in range(args.first, args.last + 1)]
    for name in pages:
        if not all((columns / f"{name}.{suffix}").is_file() for suffix in ("png", "json")):
            parser.error(f"Thiếu ảnh hoặc tọa độ của {name}. Chạy chay_tesseract.py han trước.")

    os.environ["PADDLE_PDX_CACHE_HOME"] = str(HERE.parents[1] / ".cache" / "paddle")
    os.environ.setdefault("PADDLE_PDX_MODEL_SOURCE", "BOS")
    os.environ["PADDLE_PDX_DISABLE_MODEL_SOURCE_CHECK"] = "True"
    from paddleocr import TextRecognition

    recognizer = TextRecognition(
        model_name="PP-OCRv5_server_rec", device=args.device, cpu_threads=4, enable_mkldnn=False,
    )
    output.mkdir(parents=True, exist_ok=True)
    for name in pages:
        boxes = json.loads((columns / f"{name}.json").read_text(encoding="utf-8"))
        with Image.open(columns / f"{name}.png") as image:
            crops = [np.rot90(np.asarray(image.crop(box))[:, :, ::-1]).copy() for box in boxes]
        lines = []
        for result, box in zip(recognizer.predict(crops, batch_size=4), boxes, strict=True):
            data = result.json["res"]
            lines.append({"text": data["rec_text"], "score": float(data["rec_score"]), "box": box})
        (output / f"{name}.json").write_text(
            json.dumps(lines, ensure_ascii=False, indent=2), encoding="utf-8",
        )
        print(f"{name}: {len(lines)} cột", flush=True)


if __name__ == "__main__":
    main()

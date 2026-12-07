import argparse
import csv
import os
from pathlib import Path

here = Path(__file__).resolve().parent
cap = here.parents[1]
workspace = cap.parent
os.environ["HF_HOME"] = str(workspace / ".cache" / "huggingface")
os.environ["HF_HUB_OFFLINE"] = "1"

import numpy as np
import torch
from sentence_transformers import SentenceTransformer

def read_pairs(path):
    if path.suffix.lower() == ".xlsx":
        from openpyxl import load_workbook

        book = load_workbook(path, read_only=True, data_only=True)
        try:
            sheet = book["Alignment_Dataset"]
            return [
                (row, pair_id, str(han or ""), str(viet or ""))
                for row, (pair_id, han, viet) in enumerate(
                    sheet.iter_rows(min_row=3, max_col=3, values_only=True), start=3
                )
                if pair_id
            ]
        finally:
            book.close()

    with path.open(encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file)
        if not {"Pair_ID", "Chinese", "Vietnamese"} <= set(reader.fieldnames or []):
            raise ValueError("CSV cần có ba cột Pair_ID, Chinese và Vietnamese.")
        return [
            (row, item["Pair_ID"], item["Chinese"] or "", item["Vietnamese"] or "")
            for row, item in enumerate(reader, start=2)
            if item["Pair_ID"]
        ]


def score_pairs(records):
    complete = [record for record in records if record[2].strip() and record[3].strip()]
    if not complete:
        return {}
    model = SentenceTransformer("sentence-transformers/LaBSE", device="cpu")
    vectors = model.encode(
        [text for _, _, han, viet in complete for text in (han, viet)],
        normalize_embeddings=True,
        batch_size=16,
        show_progress_bar=True,
    )
    similarities = np.einsum("ij,ij->i", vectors[::2], vectors[1::2])
    return {row[0]: float(score) for row, score in zip(complete, similarities, strict=True)}


def main():
    parser = argparse.ArgumentParser(description="Chấm cosine LaBSE và xếp thứ tự rà cặp Hán–Việt.")
    parser.add_argument("--input", type=Path, default=cap / "02_Doi_chieu" / "Cap_01_De_xuat.csv")
    args = parser.parse_args()
    if args.input.suffix.lower() not in {".csv", ".xlsx"} or not args.input.is_file():
        parser.error(f"Cần một tệp CSV hoặc XLSX hiện có: {args.input}")
    records = read_pairs(args.input)
    torch.set_num_threads(6)
    scores = score_pairs(records)
    out = here / f"{args.input.stem}_Cosine.csv"
    if out.resolve() == args.input.resolve():
        parser.error("Đường dẫn xuất trùng với đầu vào.")
    with out.open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(["Source_Row", "Pair_ID", "Cosine_Similarity", "Review", "Chinese", "Vietnamese"])
        for row, pair_id, han, viet in sorted(records, key=lambda item: scores.get(item[0], -2)):
            score = f"{scores[row]:.6f}" if row in scores else ""
            review = "Đối chiếu ảnh và ranh giới" if score else "Kiểm tra vế chưa ghép"
            writer.writerow([row, pair_id, score, review, han, viet])
    print(f"{len(scores)}/{len(records)} hàng có điểm. Kết quả: {out}")


if __name__ == "__main__":
    main()

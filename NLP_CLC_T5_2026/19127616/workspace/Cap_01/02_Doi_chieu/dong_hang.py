import csv
import json
import os
import sys
from math import sqrt
from pathlib import Path

root = Path(__file__).resolve().parent
workspace = root.parents[1]
os.environ["HF_HOME"] = str(workspace / ".cache" / "huggingface")
os.environ["HF_HUB_OFFLINE"] = "1"
sys.path.insert(0, str(workspace / ".deps" / "bertalign"))

import torch
from bertalign import aligner

torch.set_num_threads(6)
units = json.loads((root / "cap01_units.json").read_text(encoding="utf-8"))
han, viet = units["han"], units["viet"]
src = "\n".join(item["text"] for item in han)
tgt = "\n".join(item["text"] for item in viet)
aligner.detect_lang = {aligner.clean_text(src):"zh", aligner.clean_text(tgt):"vi"}.__getitem__
engine = aligner.Bertalign(src, tgt, max_align=5, top_k=5, win=12, is_split=True)
engine.align_sents()
assert len(engine.src_sents) == len(han) and len(engine.tgt_sents) == len(viet)
assert [i for a,_ in engine.result for i in a] == list(range(len(han)))
assert [i for _,b in engine.result for i in b] == list(range(len(viet)))


def pages(prefix, selected):
    if not selected:
        return prefix + "---"
    a, b = selected[0]["start"], selected[-1]["end"]
    return f"{prefix}{a:03}" + (f"-{b:03}" if a != b else "")


def cosine(left, right):
    norm = sqrt(float(left @ left) * float(right @ right))
    if norm == 0:
        return None
    return max(-1.0, min(1.0, float(left @ right) / norm))


rows = []
for a,b in engine.result:
    left = [han[i] for i in a]
    right = [viet[i] for i in b]
    pid = pages("C",left) + "_" + pages("V",right)
    score = cosine(engine.src_vecs[len(a)-1,a[-1]], engine.tgt_vecs[len(b)-1,b[-1]]) if a and b else None
    notes = "Cần soát ảnh, ranh giới câu và gắn cờ."
    if not a or not b:
        notes = "BertAlign đề xuất đoạn chưa ghép. Kiểm tra ảnh trước khi gắn MISSING."
    elif score is not None:
        notes += f" Cosine LaBSE: {score:.2f}."
    rows.append([pid,"".join(x["text"] for x in left) or None,
                 " ".join(x["text"] for x in right) or None,None,None,None,
                 None,None,None,None,notes])
columns = ["Pair_ID", "Chinese", "Vietnamese", "OMISSION", "ADDITION",
           "MISSING", "Alignment_Type", "Punct_Anchor_Match",
           "Label_Target", "OCR_Conf_Min", "Note"]
# chuan_bi.py starts after these pairs so BertAlign does not re-segment them.
with (root / "Cap_01_Dau_Da_Soat.csv").open(encoding="utf-8-sig", newline="") as file:
    reader = csv.DictReader(file)
    if reader.fieldnames != columns:
        raise ValueError("Cột dữ liệu đã soát không khớp mẫu CV16.")
    reviewed = [[item[column] for column in columns] for item in reader]
if len(reviewed) != 7 or reviewed[0][0] != "C001_V298" or not reviewed[-1][1].endswith("企及者。"):
    raise ValueError("Thiếu đoạn đầu đã soát trước mốc 企及者。")

with (root / "Cap_01_De_xuat.csv").open("w", encoding="utf-8-sig", newline="") as file:
    writer = csv.writer(file)
    writer.writerow(columns)
    writer.writerows(reviewed)
    writer.writerows(rows)
print(f"{len(reviewed)} hàng đầu đã soát + {len(rows)} hàng đề xuất.")

"""Stage caption labels or produce verified labels from a reviewed JSONL manifest."""

import argparse
import itertools
import json
import re
from collections import Counter
from pathlib import Path

from yc1_ocr import han


def clean_caption(text):
    text = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", text)
    text = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", text)
    text = re.sub(r"https?://[^\s<>]+", "", text)
    return "\n".join(part for line in text.splitlines() if (part := han(line)))


def overlap(first, second):
    ay1, ax1, ay2, ax2 = first
    by1, bx1, by2, bx2 = second
    intersection = max(0, min(ay2, by2) - max(ay1, by1)) * max(
        0, min(ax2, bx2) - max(ax1, bx1)
    )
    union = (ay2 - ay1) * (ax2 - ax1) + (by2 - by1) * (bx2 - bx1) - intersection
    return intersection / union if union > 0 else 0


def consensus(evidence):
    """Keep complete text regions only when two models agree on text and location."""
    groups = list(evidence.values())
    agreed = []
    for index, regions in enumerate(groups):
        for region in regions:
            text = clean_caption(region["text"])
            box = region["bounding_box"]
            if not text or any(item["text"] == text and
                               overlap(box, item["bounding_box"]) >= 0.5 for item in agreed):
                continue
            if any(text == clean_caption(other["text"]) and
                   overlap(box, other["bounding_box"]) >= 0.5
                   for group in groups[index + 1:] for other in group):
                agreed.append({"text": text, "bounding_box": box})
    return agreed


def stage(record, source_line):
    caption = record.get("caption", record.get("label")) or ""
    if not isinstance(caption, str):
        raise ValueError(f"Record {source_line}: caption must be a string")
    clean = clean_caption(caption)
    relevance = record.get("caption_relevance")
    evidence = {name: regions for name, regions in record.get("ocr_evidence", {}).items()
                if name.casefold().startswith(("qwen", "gemini"))}
    result = {"source_line": record.get("source_line", source_line),
              "post_id": record.get("post_id"), "caption": caption,
              "caption_clean": clean, "caption_relevance": relevance,
              "label": None, "label_source": None, "ground_truth": []}
    result.update({key: record[key] for key in ("url", "image", "images") if key in record})
    if clean and relevance == "relevant":
        result.update(label=clean, label_source="caption", status="caption_accepted")
        return result
    if caption.strip() and relevance != "irrelevant":
        result["status"] = "caption_review_required"
        return result
    regions = consensus(evidence)
    if regions:
        result.update(label="\n".join(item["text"] for item in regions),
                      label_source="ocr_consensus", ground_truth=regions,
                      status="ocr_review_required")
    else:
        result["status"] = "ocr_required" if len(evidence) < 2 else "ocr_disagreement"
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--start", type=int, default=1)
    parser.add_argument("--end", type=int)
    args = parser.parse_args()
    if args.start < 1 or (args.end is not None and args.end < args.start):
        parser.error("Expected a valid inclusive 1-based line range")
    if args.output.exists():
        parser.error("Output already exists")
    counts = Counter()
    temp = args.output.with_suffix(args.output.suffix + ".partial")
    with args.source.open(encoding="utf-8-sig") as source, temp.open("x", encoding="utf-8") as out:
        rows = itertools.islice(source, args.start - 1, args.end)
        for line_number, line in enumerate(rows, args.start):
            result = stage(json.loads(line), line_number)
            counts[result["status"]] += 1
            out.write(json.dumps(result, ensure_ascii=False) + "\n")
    if args.end is not None and sum(counts.values()) != args.end - args.start + 1:
        raise ValueError("Input ended before the requested final line")
    temp.rename(args.output)
    print(dict(counts), sum(counts.values()))


if __name__ == "__main__":
    main()

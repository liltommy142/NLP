"""Verify labels in a JSONL file with Qwen and enrich low scores with more OCR."""

import argparse
import base64
import json
import os
import tomllib
from collections import Counter
from io import BytesIO
from itertools import islice
from pathlib import Path

from PIL import Image

from yc1_clean_labels import clean_caption, consensus, overlap
from yc1_ocr import (
    GeminiResponseError,
    OCRHTTPError,
    REVIEW_THRESHOLD,
    TOKEN_PLAN_QWEN_MAX,
    analyze,
    gemini,
    han,
    token_plan_vision,
)


def read_local_secrets(path):
    try:
        with path.open("rb") as source:
            return tomllib.load(source)
    except FileNotFoundError:
        return {}
    except (ValueError, UnicodeError):
        raise ValueError(f"Invalid TOML in {path}. Check the key names and quoted values.") from None


def setting(secrets, name):
    value = os.environ.get(name, "").strip()
    if value:
        return value
    value = secrets.get(name, "")
    if not isinstance(value, str):
        raise ValueError(f"{name} in .streamlit/secrets.toml must be a quoted string")
    return value.strip()


def read_image(base, filename):
    if not isinstance(filename, str) or not filename.strip():
        raise ValueError("Missing image path")
    # The dataset stores paths like /images/example.jpg relative to the manifest.
    path = (base / filename.lstrip("/")).resolve()
    if not path.is_relative_to(base):
        raise ValueError("Image must be inside the configured image directory")
    with Image.open(path) as image:
        mime = Image.MIME.get(image.format)
        width, height = image.size
        if mime not in {"image/jpeg", "image/png", "image/webp"}:
            buffer = BytesIO()
            image.convert("RGB").save(buffer, format="PNG")
            return base64.b64encode(buffer.getvalue()).decode("ascii"), "image/png", width, height
    return base64.b64encode(path.read_bytes()).decode("ascii"), mime, width, height


def ordered_record(record):
    fields = ("image", "post_id", "url", "label", "percentage", "verify", "ground_truth")
    return {**{field: record.get(field) for field in fields},
            **{field: value for field, value in record.items() if field not in fields}}


def serialize_records(records):
    return "".join(json.dumps(ordered_record(record), ensure_ascii=False) + "\n" for record in records)


def merged_ground_truth(sources, label):
    """Prefer boxes corroborated by another model, then fill disjoint label spans."""
    candidates = [
        (name, matched, span, item)
        for name, (matched, aligned, _) in sources.items()
        for span, item in aligned.items()
    ]
    by_span = {}
    for name, _, span, item in candidates:
        by_span.setdefault(span, []).append((name, item["bounding_box"]))

    def supporters(name, span, box):
        return [other for other, other_box in by_span[span]
                if other != name and overlap(box, other_box) >= 0.5]

    def rank(candidate):
        name, matched, span, item = candidate
        return len(supporters(name, span, item["bounding_box"])), matched, span[1] - span[0]

    merged = {}
    for name, _, (start, end), item in sorted(candidates, key=rank, reverse=True):
        box = item["bounding_box"]
        if any((start < until and previous < end) or overlap(box, other["bounding_box"]) >= 0.5
               for (previous, until), other in merged.items()):
            continue
        merged[start, end] = {
            "text": label[start:end], "bounding_box": box,
            "ocr_sources": [name, *supporters(name, (start, end), box)],
        }
    return [merged[span] for span in sorted(merged)]


def verify_record(record, image_root, gemini_model, qwen_model=TOKEN_PLAN_QWEN_MAX, *,
                  token_plan_key=None, gemini_key=None):
    return verify_image(record, lambda filename: read_image(image_root, filename), gemini_model,
                        qwen_model, token_plan_key=token_plan_key, gemini_key=gemini_key)


def verify_image(record, load_image, gemini_model, qwen_model=TOKEN_PLAN_QWEN_MAX, *,
                 token_plan_key=None, gemini_key=None, qwen_ocr=None, allow_gemini=True):
    result = {**record, "percentage": None, "verify": False, "ground_truth": [],
              "ocr_score_source": None, "ocr_evidence": {}, "ocr_errors": {}}
    label = record.get("label")
    label = han(label) if isinstance(label, str) else ""
    if not label:
        result["ocr_status"] = "no_han_label"
        return result
    try:
        image = load_image(record.get("image"))
    except (OSError, ValueError, Image.DecompressionBombError):
        result["ocr_status"] = "image_unavailable"
        return result
    sources = scan_ocr(image, label, result["ocr_errors"], gemini_model, qwen_model,
                       token_plan_key=token_plan_key, gemini_key=gemini_key,
                       qwen_ocr=qwen_ocr, allow_gemini=allow_gemini)
    if not sources:
        result["ocr_status"] = "ocr_failed"
        return result

    ground_truth = merged_ground_truth(sources, label)
    boxed = sum(len(region["text"]) for region in ground_truth)
    percentage = round(100 * boxed / len(label), 4)
    contributors = {region["ocr_sources"][0] for region in ground_truth}
    score_source = ("merged" if len(contributors) > 1 else
                    next(iter(contributors), qwen_model if qwen_model in sources else "gemini"))
    verified = (percentage > REVIEW_THRESHOLD
                and record.get("review_status") not in ("incorrect", "needs_edit"))
    result.update(
        percentage=percentage,
        verify=verified,
        ground_truth=ground_truth,
        ocr_status="verified" if verified else "review_required",
        ocr_score_source=score_source,
        ocr_evidence={name: evidence[2] for name, evidence in sources.items()},
    )
    return result


def scan_ocr(image, label, errors, gemini_model, qwen_model, *,
             token_plan_key, gemini_key, qwen_ocr=None, allow_gemini=True):
    width, height = image[2:]
    sources = {}

    def collect(name, recognize):
        try:
            sources[name] = analyze(recognize(), label, width, height)
        except GeminiResponseError as error:
            errors[name] = str(error)
        except OCRHTTPError as error:
            errors[name] = f"http_{error.status}"
            if "Arrearage" in error.reasons:
                errors[name] = "billing_arrearage"
            elif error.status == 400 and "API_KEY_INVALID" in error.reasons:
                errors[name] = "http_400_api_key_invalid"
        except (RuntimeError, ValueError, TypeError, KeyError, IndexError, AttributeError, OverflowError) as error:
            # Keep the per-model error category without copying the provider payload.
            errors[name] = type(error).__name__

    if qwen_ocr is not None:
        collect(qwen_model, lambda: qwen_ocr(*image))
    elif token_plan_key == "":
        errors[qwen_model] = "missing_token_plan_key"
    else:
        collect(qwen_model, lambda: token_plan_vision(qwen_model, *image, api_key=token_plan_key))
    qwen_truth = merged_ground_truth({qwen_model: sources[qwen_model]}, label) if qwen_model in sources else []
    qwen_boxed = sum(len(region["text"]) for region in qwen_truth)
    needs_gemini = not label or qwen_model not in sources or 100 * qwen_boxed < REVIEW_THRESHOLD * len(label)
    if allow_gemini and needs_gemini:
        if gemini_key == "":
            errors["gemini"] = "missing_gemini_key"
        else:
            collect("gemini", lambda: gemini(*image, model=gemini_model, api_key=gemini_key))
    return sources


def label_from_caption(record, load_image, gemini_model, qwen_model=TOKEN_PLAN_QWEN_MAX, *,
                       token_plan_key=None, gemini_key=None, caption_only=False, qwen_ocr=None,
                       allow_gemini=True):
    """Keep usable captions as labels; use OCR consensus only for unavailable captions."""
    caption = record.get("caption", record.get("label"))
    if "caption" not in record and record.get("label_source") == "ocr_consensus":
        caption = None
    if caption is not None and not isinstance(caption, str):
        raise ValueError("Caption must be a string or null")
    clean = clean_caption(caption or "")
    caption_label = clean if record.get("caption_relevance") != "irrelevant" else ""
    result = {**record, "caption": caption, "caption_clean": clean, "label": caption_label or None,
              "label_source": "caption" if caption_label else None, "percentage": None,
              "verify": False, "ground_truth": [], "ocr_score_source": None,
              "ocr_evidence": {}, "ocr_errors": {}, "ocr_status": "not_run",
              "status": "caption_ready" if caption_label else "ocr_required"}
    if caption_only:
        return result

    if caption_label:
        reference = verify_image(result, load_image, gemini_model, qwen_model,
                                 token_plan_key=token_plan_key, gemini_key=gemini_key,
                                 qwen_ocr=qwen_ocr, allow_gemini=allow_gemini)
        if reference["ocr_status"] == "review_required":
            reference["status"] = "caption_review_required"
        return reference

    try:
        image = load_image(record.get("image"))
    except (OSError, ValueError, Image.DecompressionBombError):
        result["ocr_status"] = "image_unavailable"
        return result
    sources = scan_ocr(image, "", result["ocr_errors"], gemini_model, qwen_model,
                       token_plan_key=token_plan_key, gemini_key=gemini_key,
                       qwen_ocr=qwen_ocr, allow_gemini=allow_gemini)
    evidence = {name: evidence[2] for name, evidence in sources.items()}
    regions = sorted(consensus(evidence), key=lambda entry: (
        -(entry["bounding_box"][1] + entry["bounding_box"][3]), entry["bounding_box"][0],
    ))
    result.update(ocr_evidence=evidence, ocr_status="ocr_insufficient" if len(evidence) < 2 else "ocr_disagreement")
    if regions:
        result.update(label="\n".join(region["text"] for region in regions), label_source="ocr_consensus",
                      ground_truth=regions, status="ocr_review_required", ocr_status="ocr_consensus")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path, help="JSONL with label and image in each row")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--image-root", type=Path, help="Base directory for image paths")
    parser.add_argument("--start", type=int, default=1, help="First input line, starting at 1")
    parser.add_argument("--end", type=int, help="Last input line, inclusive")
    parser.add_argument("--qwen-model", default=TOKEN_PLAN_QWEN_MAX, help="Qwen model on Alibaba Token Plan")
    parser.add_argument("--caption-first", action="store_true", help="Create clean labels from captions first")
    parser.add_argument("--caption-only", action="store_true", help="Clean captions and queue OCR without API calls")
    args = parser.parse_args()
    if args.start < 1 or (args.end is not None and args.end < args.start):
        parser.error("Expected a valid inclusive 1-based line range")
    if args.output.exists():
        parser.error("Output already exists. Choose a new output path.")
    if not args.qwen_model.startswith("qwen"):
        parser.error("--qwen-model must be a Qwen model ID")
    if args.caption_only and not args.caption_first:
        parser.error("--caption-only requires --caption-first")

    secrets_path = Path(__file__).resolve().parents[1] / ".streamlit/secrets.toml"
    secrets = {} if args.caption_only else read_local_secrets(secrets_path)
    token_plan_key = None if args.caption_only else setting(secrets, "DASHSCOPE_TOKEN_PLAN_KEY")
    gemini_key = None if args.caption_only else setting(secrets, "GEMINI_API_KEY")
    if not args.caption_only and not (token_plan_key or gemini_key):
        parser.error("Set DASHSCOPE_TOKEN_PLAN_KEY or GEMINI_API_KEY in .streamlit/secrets.toml or the environment")
    image_root = (args.image_root or args.manifest.parent).resolve()
    gemini_model = setting(secrets, "GEMINI_MODEL") or "gemini-2.5-flash"
    counts = Counter()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    partial = args.output.with_name(args.output.name + ".partial")

    def load_image(filename):
        return read_image(image_root, filename)

    with args.manifest.open(encoding="utf-8-sig") as manifest, partial.open("x", encoding="utf-8") as output:
        rows = islice(manifest, args.start - 1, args.end)
        for line_number, line in enumerate(rows, args.start):
            try:
                record = json.loads(line)
                if not isinstance(record, dict):
                    raise ValueError("Expected a JSON object")
            except ValueError as error:
                raise ValueError(f"Line {line_number}: {error}") from None
            if args.caption_first:
                record.setdefault("source_line", line_number)
                verified = label_from_caption(record, load_image, gemini_model, args.qwen_model,
                                              token_plan_key=token_plan_key, gemini_key=gemini_key,
                                              caption_only=args.caption_only)
            else:
                verified = verify_image(record, load_image, gemini_model, args.qwen_model,
                                        token_plan_key=token_plan_key, gemini_key=gemini_key)
            output.write(serialize_records([verified]))
            counts[verified["status" if args.caption_first else "ocr_status"]] += 1
        if not counts or (args.end is not None and sum(counts.values()) != args.end - args.start + 1):
            raise ValueError("Input ended before the requested final line")
    if os.name == "nt":
        partial.rename(args.output)
    else:
        os.link(partial, args.output)
        partial.unlink()
    print(f"{args.output}: {dict(counts)}")


if __name__ == "__main__":
    try:
        main()
    except (OSError, RuntimeError, ValueError) as error:
        raise SystemExit(str(error)) from None

"""Assemble the submitted reports, inference code and comparable OPRB results."""

import argparse
import csv
import hashlib
import io
import json
import math
import os
import sqlite3
import tempfile
import zipfile
from collections import Counter
from contextlib import closing
from pathlib import Path
from statistics import fmean


ROOT = Path(__file__).resolve().parent
MAIN = {
    "docTR": "five-model-full/doctr",
    "EasyOCR": "five-model-full/easyocr",
    "RapidOCR": "five-model-full/rapidocr",
    "Qwen-OCR": "alibaba-full",
    "Flash": "alibaba-qwen3.8-flash-full",
}
PILOTS = {
    "Florence-2-base": "vlm-replacements/florence-native",
    "Qwen3-VL-2B": "vlm-replacements/qwen3",
    "SmolVLM-500M": "five-model-smoke/smolvlm",
    "PaddleOCR-VL": "vlm-replacements/paddlevl",
}
FIVE_LOCAL = ("docTR", "EasyOCR", "RapidOCR", "Florence-2-base", "Qwen3-VL-2B")
METRICS = ("cer", "wer", "precision", "recall", "f1", "latency_sec")
SOURCE_FILES = (
    "benchmark.py", "benchmark_alibaba.py", "benchmark_vlm_candidates.py",
    "package_submission.py", "refresh_density.py", "requirements.txt", "README_submission.txt",
)
REPORTS = ("output/pdf/Lab01_OPRB_Report.pdf", "output/word/Lab01_OPRB_Report.docx")
RUN_FILES = (
    "per_image_results.csv", "summary.json", "summary_by_category.csv",
    "summary_by_occlusion_type.csv", "summary_by_occlusion_density.csv",
)


def csv_content(header, rows):
    out = io.StringIO(newline="")
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(header)
    writer.writerows(rows)
    return out.getvalue().encode("utf-8")


def load_results(rescore):
    csv.field_size_limit(10_000_000)
    if rescore:
        from benchmark import score

    values, attempted, references = {}, {}, {}
    for name, folder in (MAIN | PILOTS).items():
        path = ROOT / "results" / folder / "per_image_results.csv"
        rows, seen = {}, set()
        with path.open(encoding="utf-8-sig", newline="") as handle:
            for row in csv.DictReader(handle):
                key = (row["category"], row["sample_id"])
                if key in seen:
                    raise ValueError(f"{name}: duplicate page {key}")
                seen.add(key)
                if row["status"] == "error":
                    continue
                if row["status"] != "ok" or not row["ground_truth"]:
                    raise ValueError(f"{name}: invalid successful row {key}")
                digest = hashlib.sha256(row["ground_truth"].encode("utf-8")).digest()
                if references.setdefault(key, digest) != digest:
                    raise ValueError(f"{name}: reference differs for {key}")
                metrics = tuple(float(row[field]) for field in METRICS)
                if not all(math.isfinite(metric) for metric in metrics):
                    raise ValueError(f"{name}: non-finite metric for {key}")
                if rescore:
                    fresh = score(row["ground_truth"], row["prediction"])
                    for field, stored in zip(METRICS, metrics):
                        if field in fresh and not math.isclose(fresh[field], stored, abs_tol=1e-10):
                            raise ValueError(f"{name}: {field} differs for {key}")
                rows[key] = metrics
        expected = 9000 if name in MAIN else 10
        if len(seen) != expected:
            raise ValueError(f"{name}: expected {expected} attempted pages, found {len(seen)}")
        values[name], attempted[name] = rows, seen
    return values, attempted


def comparison_tables(rescore=False):
    values, attempted = load_results(rescore)
    first = attempted["docTR"]
    if any(attempted[name] != first for name in MAIN):
        raise ValueError("The main model manifests differ.")
    common = sorted(set.intersection(*(set(values[name]) for name in MAIN)))
    sample = sorted(values["Florence-2-base"])
    if Counter(c for c, _ in common) != {"text": 5997, "nontext": 2995}:
        raise ValueError("The report's 8,992-page comparison set changed.")
    if Counter(c for c, _ in sample) != {"text": 5, "nontext": 5}:
        raise ValueError("Expected five text and five non-text pages in the pilot.")
    if not set(sample).issubset(common) or any(set(values[name]) != set(sample) for name in PILOTS):
        raise ValueError("The pilot models must share exactly the same ten scored pages.")
    regions = sorted({c for c, _ in common})
    types = sorted({p.split("__", 1)[0] for _, p in common})
    groups = [("all", "all", common)]
    groups += [("placement", c, [k for k in common if k[0] == c]) for c in regions]
    groups += [("type", t, [k for k in common if k[1].split("__", 1)[0] == t]) for t in types]
    pilot_groups = [("all", "all", sample)]
    pilot_groups += [("placement", c, [k for k in sample if k[0] == c]) for c in regions]

    def averaged(names, subsets):
        header = ("grouping", "group", "model", "pages", *METRICS)
        rows = []
        for grouping, label, pages in subsets:
            for name in names:
                means = [fmean(values[name][k][i] for k in pages) for i in range(len(METRICS))]
                rows.append((grouping, label, name, len(pages), *means))
        return csv_content(header, rows)

    return {
        "main_common_page_ids.csv": csv_content(("category", "sample_id"), common),
        "main_common_metrics.csv": averaged(MAIN, groups),
        "five_local_pilot_metrics.csv": averaged(FIVE_LOCAL, pilot_groups),
        "five_local_pilot_pages.csv": csv_content(
            ("category", "sample_id", "model", *METRICS),
            ((c, p, name, *values[name][c, p]) for c, p in sample for name in FIVE_LOCAL),
        ),
    }


def bundled_files():
    for item in (*SOURCE_FILES, *REPORTS):
        yield item, ROOT / item
    for folder in (MAIN | PILOTS).values():
        run = Path("results") / folder
        for filename in RUN_FILES:
            item = run / filename
            yield item.as_posix(), ROOT / item
        config = run / "config.json"
        if (ROOT / config).exists():
            yield config.as_posix(), ROOT / config
        else:
            checkpoint = (ROOT / run / "checkpoint.sqlite3").resolve()
            with closing(sqlite3.connect(checkpoint.as_uri() + "?mode=ro", uri=True)) as db:
                settings = json.loads(db.execute("SELECT value FROM settings WHERE id=1").fetchone()[0])
            yield config.as_posix(), (json.dumps(settings, indent=2) + "\n").encode()
        usage = run / "usage.json"
        if folder.startswith("alibaba"):
            yield usage.as_posix(), ROOT / usage


def package(path, tables):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, suffix=".partial", delete=False) as handle:
        partial = Path(handle.name)
    try:
        with zipfile.ZipFile(partial, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
            for name, source in bundled_files():
                if isinstance(source, Path):
                    archive.write(source, name)
                else:
                    archive.writestr(name, source)
            for name, data in tables.items():
                archive.writestr("tables/" + name, data)
        with zipfile.ZipFile(partial) as archive:
            broken = archive.testzip()
            if broken is not None:
                raise ValueError(f"Archive integrity check failed for {broken}")
        os.replace(partial, path)
    finally:
        partial.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--verify", action="store_true", help="Check an extracted submission offline.")
    mode.add_argument("--check-inputs", action="store_true", help="Check inputs without creating a ZIP.")
    parser.add_argument("--rescore", action="store_true", help="Recompute each page's scoring metrics using jiwer.")
    parser.add_argument("--output", type=Path, default=ROOT / "output" / "Lab01_OPRB_Submission.zip")
    args = parser.parse_args()
    tables = comparison_tables(args.rescore)
    if args.verify:
        for name, contents in tables.items():
            if (ROOT / "tables" / name).read_bytes() != contents:
                raise ValueError(f"Recomputed table differs: {name}")
    elif args.check_inputs:
        for _, source in bundled_files():
            if isinstance(source, Path) and not source.is_file():
                raise FileNotFoundError(source)
    else:
        package(args.output.resolve(), tables)
        print(f"Created {args.output.resolve()}")
    print("Verified 8,992 common pages for the main comparison and 10 for the five-local-model pilot.")


if __name__ == "__main__":
    main()

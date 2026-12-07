import argparse
import csv
import gzip
import hashlib
import json
import random
import re
import shutil
import sqlite3
import sys
import tarfile
import time
import unicodedata
from collections import Counter
from contextlib import closing
from importlib.metadata import version
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DATASET = "kpurkayastha/OPRB"
MODEL = "Qwen/Qwen2.5-VL-3B-Instruct"
SMOL_MODEL = "HuggingFaceTB/SmolVLM-500M-Instruct"
MODELS = {
    "qwen": MODEL,
    "smolvlm": SMOL_MODEL,
    "easyocr": "EasyOCR English",
    "rapidocr": "RapidOCR PP-OCRv5 mobile English",
    "doctr": "docTR DB MobileNetV3 Large + CRNN MobileNetV3 Small",
}
MODEL_PACKAGES = {
    "qwen": ("torch", "transformers", "bitsandbytes", "jiwer"),
    "smolvlm": ("torch", "transformers", "jiwer"),
    "easyocr": ("torch", "easyocr", "jiwer"),
    "rapidocr": ("rapidocr", "onnxruntime", "jiwer"),
    "doctr": ("torch", "python-doctr", "jiwer"),
}
CATEGORIES = {"text": 6000, "nontext": 3000}
PROMPT = (
    "Transcribe all text visible on this document page in natural reading order. "
    "Return only the transcription, without introductory text or explanations. "
    "Do not describe the page, and do not invent text that you cannot read."
)


def normalize(text):
    return re.sub(r"\s+", " ", unicodedata.normalize("NFKC", text)).strip().casefold()


def score(reference, prediction):
    from jiwer import cer, wer

    reference, prediction = normalize(reference), normalize(prediction)
    if not reference:
        raise ValueError("Empty reference transcription")
    expected, predicted = Counter(reference.split()), Counter(prediction.split())
    matched = sum((expected & predicted).values())
    precision = matched / predicted.total() if predicted else 0.0
    recall = matched / expected.total()
    return {
        "cer": cer(reference, prediction),
        "wer": wer(reference, prediction),
        "precision": precision,
        "recall": recall,
        "f1": 2 * precision * recall / (precision + recall) if matched else 0.0,
    }


def prepare(category, kind, suffix):
    from huggingface_hub import hf_hub_download

    folder = ROOT / "data" / category / kind
    folder.mkdir(parents=True, exist_ok=True)
    marker = folder / ".complete"
    if marker.exists():
        return folder
    archive = hf_hub_download(
        repo_id=DATASET, repo_type="dataset",
        filename=f"test/{category}/{kind}.tar.gz",
        cache_dir=ROOT / ".cache" / "huggingface",
    )
    with gzip.open(archive) as compressed, tarfile.open(fileobj=compressed, mode="r|") as files:
        for member in files:
            if member.isfile() and member.name.lower().endswith(suffix):
                target = folder / Path(member.name).name
                temporary = target.with_suffix(".partial")
                with files.extractfile(member) as source, temporary.open("wb") as destination:
                    shutil.copyfileobj(source, destination)
                temporary.replace(target)
    marker.touch()
    return folder


def collect_pairs(limit):
    for category, expected_count in CATEGORIES.items():
        images = prepare(category, "img", ".jpg")
        labels = prepare(category, "gt", ".txt")
        paths = sorted(image for image in images.glob("*.jpg")
                       if (labels / f"{image.stem}.txt").is_file())
        if len(paths) != expected_count:
            raise RuntimeError(f"{category}: expected {expected_count} pairs, found {len(paths)}")
        if limit:
            paths = sorted(random.Random(42).sample(paths, min(limit, len(paths))))
        for image in paths:
            yield category, image, labels / f"{image.stem}.txt"


def read_reference(path):
    tokens = []
    for line in path.read_text(encoding="utf-8-sig", errors="replace").splitlines():
        fields = line.split("\t")
        if len(fields) >= 10 and fields[0].strip():
            tokens.append(fields[0].strip())
    if not tokens:
        raise ValueError(f"No transcription tokens in OPRB annotation: {path}")
    return " ".join(tokens)


def occlusion_metadata(sample_id):
    """OPRB filenames may omit the density; the remaining page ID can contain '__'."""
    parts = sample_id.split("__", 2)
    density = "unknown"
    if len(parts) == 3 and re.fullmatch(r"[0-9]+(?:p[0-9]+)?pct", parts[1]):
        density = parts[1]
    return {"occlusion_type": parts[0], "occlusion_density": density}


class QwenOCR:
    def __init__(self, max_pixels, max_tokens):
        import torch
        from transformers import AutoProcessor, BitsAndBytesConfig, Qwen2_5_VLForConditionalGeneration

        if not torch.cuda.is_available():
            raise RuntimeError("PyTorch CUDA is unavailable")
        cache = ROOT / ".cache" / "huggingface"
        self.torch = torch
        self.max_tokens = max_tokens
        self.processor = AutoProcessor.from_pretrained(
            MODEL, cache_dir=cache, min_pixels=256 * 28 * 28, max_pixels=max_pixels,
        )
        self.model = Qwen2_5_VLForConditionalGeneration.from_pretrained(
            MODEL, cache_dir=cache, device_map={"": 0}, torch_dtype=torch.float16,
            attn_implementation="sdpa",
            quantization_config=BitsAndBytesConfig(
                load_in_4bit=True, bnb_4bit_quant_type="nf4",
                bnb_4bit_use_double_quant=True, bnb_4bit_compute_dtype=torch.float16,
            ),
        ).eval()
        self.prompt = self.processor.apply_chat_template(
            [{"role": "user", "content": [{"type": "image"}, {"type": "text", "text": PROMPT}]}],
            tokenize=False, add_generation_prompt=True,
        )

    def transcribe(self, path):
        return self.transcribe_batch([path])[0]

    def transcribe_batch(self, paths):
        from PIL import Image

        start = time.perf_counter()
        images = []
        for path in paths:
            with Image.open(path) as image:
                images.append(image.convert("RGB"))
        inputs = self.processor(
            text=[self.prompt] * len(images), images=images,
            padding=len(images) > 1, padding_side="left", return_tensors="pt",
        ).to("cuda")
        with self.torch.inference_mode():
            output = self.model.generate(**inputs, max_new_tokens=self.max_tokens, do_sample=False)
        sequences = output[:, inputs.input_ids.shape[-1]:].tolist()
        texts = self.processor.batch_decode(
            sequences, skip_special_tokens=True, clean_up_tokenization_spaces=False,
        )
        self.torch.cuda.synchronize()
        seconds_per_image = (time.perf_counter() - start) / len(images)
        eos_ids = self.model.generation_config.eos_token_id
        eos_ids = set(eos_ids if isinstance(eos_ids, (list, tuple)) else [eos_ids])
        return [
            (text.strip(), seconds_per_image,
             len(tokens) >= self.max_tokens and eos_ids.isdisjoint(tokens[:-1]))
            for text, tokens in zip(texts, sequences, strict=True)
        ]


class SmolVLMOCR:
    def __init__(self, max_tokens):
        import torch
        from transformers import AutoModelForImageTextToText, AutoProcessor

        cache = ROOT / ".cache" / "huggingface"
        self.torch = torch
        self.max_tokens = max_tokens
        self.processor = AutoProcessor.from_pretrained(SMOL_MODEL, cache_dir=cache)
        self.model = AutoModelForImageTextToText.from_pretrained(
            SMOL_MODEL, cache_dir=cache, torch_dtype=torch.float16,
            attn_implementation="sdpa",
        ).to("cuda").eval()
        self.prompt = self.processor.apply_chat_template(
            [{"role": "user", "content": [{"type": "image"}, {"type": "text", "text": PROMPT}]}],
            tokenize=False, add_generation_prompt=True,
        )

    def transcribe(self, path):
        from PIL import Image

        start = time.perf_counter()
        with Image.open(path) as image:
            inputs = self.processor(text=self.prompt, images=[image.convert("RGB")],
                                    return_tensors="pt").to("cuda", self.torch.float16)
        with self.torch.inference_mode():
            output = self.model.generate(**inputs, max_new_tokens=self.max_tokens, do_sample=False)
        tokens = output[0, inputs.input_ids.shape[-1]:]
        text = self.processor.decode(tokens, skip_special_tokens=True).strip()
        self.torch.cuda.synchronize()
        return text, time.perf_counter() - start, tokens.numel() >= self.max_tokens


class EasyOCR:
    def __init__(self):
        import easyocr
        import torch

        self.torch = torch
        self.reader = easyocr.Reader(
            ["en"], gpu=True, verbose=False,
            model_storage_directory=str(ROOT / ".cache" / "easyocr"),
        )

    def transcribe(self, path):
        start = time.perf_counter()
        text = " ".join(self.reader.readtext(str(path), detail=0))
        self.torch.cuda.synchronize()
        return text, time.perf_counter() - start, False


class RapidOCR:
    def __init__(self):
        from rapidocr import LangRec, ModelType, OCRVersion
        from rapidocr import RapidOCR as Engine

        cache = str(ROOT / ".cache" / "rapidocr")
        self.reader = Engine(params={
            "Det.model_dir": cache, "Det.ocr_version": OCRVersion.PPOCRV5,
            "Det.model_type": ModelType.MOBILE,
            "Cls.model_dir": cache,
            "Rec.model_dir": cache, "Rec.ocr_version": OCRVersion.PPOCRV5,
            "Rec.model_type": ModelType.MOBILE, "Rec.lang_type": LangRec.EN,
        })

    def transcribe(self, path):
        start = time.perf_counter()
        text = " ".join(self.reader(str(path)).txts or ())
        return text, time.perf_counter() - start, False


class DocTROCR:
    def __init__(self):
        import os

        os.environ.setdefault("DOCTR_CACHE_DIR", str(ROOT / ".cache" / "doctr"))
        import torch
        from doctr.io import DocumentFile
        from doctr.models import ocr_predictor

        self.torch = torch
        self.document_file = DocumentFile
        self.reader = ocr_predictor(
            det_arch="db_mobilenet_v3_large", reco_arch="crnn_mobilenet_v3_small",
            pretrained=True,
        ).to("cuda").eval()

    def transcribe(self, path):
        start = time.perf_counter()
        with self.torch.inference_mode():
            text = self.reader(self.document_file.from_images(str(path))).render()
        self.torch.cuda.synchronize()
        return text, time.perf_counter() - start, False


def model_for(key, args):
    if key == "qwen":
        return QwenOCR(args.max_pixels, args.max_tokens)
    if key == "smolvlm":
        return SmolVLMOCR(args.max_tokens)
    return {"easyocr": EasyOCR, "rapidocr": RapidOCR, "doctr": DocTROCR}[key]()


FIELDS = [
    "category", "sample_id", "occlusion_type", "occlusion_density", "status",
    "prediction", "ground_truth", "latency_sec", "possibly_truncated",
    "cer", "wer", "precision", "recall", "f1", "error",
]
METRICS = ["cer", "wer", "precision", "recall", "f1", "latency_sec"]


def open_checkpoint(db, config, legacy_csv, legacy_config, selected):
    db.execute("PRAGMA journal_mode=WAL")
    db.execute("PRAGMA synchronous=FULL")
    settings = json.dumps(config, sort_keys=True)
    with db:
        db.execute("CREATE TABLE IF NOT EXISTS settings (id INTEGER PRIMARY KEY, value TEXT NOT NULL)")
        db.execute("""
            CREATE TABLE IF NOT EXISTS pages (
                category TEXT NOT NULL, sample_id TEXT NOT NULL,
                status TEXT NOT NULL, data TEXT NOT NULL,
                PRIMARY KEY (category, sample_id)
            )
        """)
        initialized = db.execute("INSERT OR IGNORE INTO settings VALUES (1, ?)", (settings,)).rowcount
        stored = db.execute("SELECT value FROM settings WHERE id = 1").fetchone()
        if stored[0] != settings:
            raise ValueError("Run settings or image list changed. Choose another --run name.")
        if initialized and legacy_csv.exists() and legacy_config:
            old_config = legacy_csv.with_name("config.json")
            if not old_config.exists() or json.loads(old_config.read_text(encoding="utf-8")) != legacy_config:
                raise ValueError("Legacy Qwen settings differ. Choose another --run name.")
            with legacy_csv.open(encoding="utf-8", newline="") as file:
                for row in csv.DictReader(file):
                    if (row.get("category"), row.get("sample_id")) not in selected or row.get("status") != "ok":
                        continue
                    try:
                        for field in METRICS:
                            row[field] = float(row[field])
                        if not row["ground_truth"] or row["possibly_truncated"] not in {"True", "False"}:
                            continue
                        row["possibly_truncated"] = row["possibly_truncated"] == "True"
                    except (KeyError, TypeError, ValueError):
                        continue
                    save_row(db, row)


def save_row(db, row):
    db.execute("""
        INSERT INTO pages VALUES (?, ?, ?, ?)
        ON CONFLICT (category, sample_id) DO UPDATE
            SET status = excluded.status, data = excluded.data
            WHERE pages.status != 'ok' OR excluded.status = 'ok'
    """, (row["category"], row["sample_id"], row["status"], json.dumps(row, ensure_ascii=False)))


def grouped_summary(valid, groups):
    grouped = valid.groupby(groups, dropna=False)
    summary = grouped[METRICS].mean().add_prefix("mean_")
    summary.insert(0, "n", grouped.size())
    return summary


def export_results(db, run, config):
    import pandas as pd

    records = [json.loads(data) for (data,) in db.execute(
        "SELECT data FROM pages ORDER BY category, sample_id"
    )]
    # Older checkpoints stored the page ID as density for filenames with no percentage.
    for record in records:
        record.update(occlusion_metadata(record["sample_id"]))
    results = pd.DataFrame(records, columns=FIELDS)
    valid = results.loc[results.status == "ok"]
    for name, groups in {
        "category": ["category"],
        "occlusion_type": ["category", "occlusion_type"],
        "occlusion_density": ["category", "occlusion_density"],
    }.items():
        grouped_summary(valid, groups).to_csv(run / f"summary_by_{name}.csv")

    overall = {
        "model": config["model"], "device": config["device"],
        "selected": config["selected"], "successful": len(valid),
        "errors": len(results) - len(valid),
        "possibly_truncated": int(valid.possibly_truncated.eq(True).sum()),
        **(valid[METRICS].mean().add_prefix("mean_").to_dict() if len(valid) else {}),
    }
    results.to_csv(run / "per_image_results.csv", index=False)
    (run / "summary.json").write_text(json.dumps(overall, indent=2), encoding="utf-8")
    print(json.dumps(overall, indent=2))
    return len(valid) == config["selected"]


def evaluate_model(key, args, pairs, manifest):
    from tqdm import tqdm

    # Preserve existing Qwen paths and import successful rows from its original CSV.
    run = ROOT / "results" / args.run
    if key != "qwen":
        run = run / key
    run.mkdir(parents=True, exist_ok=True)
    device = "CPU"
    if key != "rapidocr":
        import torch

        if not torch.cuda.is_available():
            raise RuntimeError(f"{key} requires PyTorch CUDA")
        device = torch.cuda.get_device_name(0)
    legacy_config = {
        "model": MODEL, "dataset": DATASET, "prompt": PROMPT,
        "limit_per_category": args.limit, "seed": 42,
        "max_pixels": args.max_pixels, "max_tokens": args.max_tokens,
    }
    config = {
        "model": MODELS[key], "device": device, "dataset": DATASET,
        "selected": len(pairs), "manifest_sha256": manifest, "seed": 42,
        "limit_per_category": args.limit, "scoring": "nfkc-casefold-token-overlap-v1",
        "packages": {package: version(package) for package in MODEL_PACKAGES[key]},
    }
    if key in {"qwen", "smolvlm"}:
        config.update(prompt=PROMPT, max_tokens=args.max_tokens)
    if key == "qwen":
        config.update(precision="NF4", max_pixels=args.max_pixels)
        if args.qwen_batch_size > 1:
            config.update(batch_size=args.qwen_batch_size, timing="batch wall time divided by image count")
    selected = {(category, image.stem) for category, image, _ in pairs}

    # SQLite is authoritative. CSV and JSON are regenerated after any resumed run.
    with closing(sqlite3.connect(run / "checkpoint.sqlite3", timeout=30)) as db:
        open_checkpoint(db, config, run / "per_image_results.csv",
                        legacy_config if key == "qwen" and args.qwen_batch_size == 1 else None, selected)
        finished = set(db.execute("SELECT category, sample_id FROM pages WHERE status = 'ok'"))
        pending = [(category, image, label) for category, image, label in pairs
                   if (category, image.stem) not in finished]
        config_file = run / ("run_config.json" if key == "qwen" else "config.json")
        config_file.write_text(json.dumps(config, indent=2), encoding="utf-8")
        if pending:
            references = {(category, image.stem): read_reference(label)
                          for category, image, label in pending}
            model = model_for(key, args)
            try:
                batch_size = args.qwen_batch_size if key == "qwen" else 1
                for offset in tqdm(range(0, len(pending), batch_size), desc=key, unit="batch"):
                    batch = pending[offset:offset + batch_size]
                    try:
                        if len(batch) == 1:
                            outputs = [model.transcribe(batch[0][1])]
                        else:
                            outputs = model.transcribe_batch([image for _, image, _ in batch])
                    except Exception as error:
                        outputs = [error] * len(batch)
                    for (category, image, _), output in zip(batch, outputs, strict=True):
                        row = result_row(category, image, references[category, image.stem], output)
                        with db:
                            save_row(db, row)
            finally:
                del model
                if key != "rapidocr":
                    torch.cuda.empty_cache()
        return export_results(db, run, config)


def result_row(category, image, reference, output):
    row = {
        "category": category, "sample_id": image.stem, **occlusion_metadata(image.stem),
    }
    try:
        if isinstance(output, Exception):
            raise output
        prediction, seconds, truncated = output
        row.update(status="ok", prediction=prediction, ground_truth=reference,
                   latency_sec=seconds, possibly_truncated=truncated, **score(reference, prediction))
    except Exception as error:
        row.update(status="error", error=repr(error))
    return row


def evaluate(args):
    pairs = list(collect_pairs(args.limit))
    manifest = hashlib.sha256(json.dumps([
        (category, image.name, label.name) for category, image, label in pairs
    ]).encode()).hexdigest()
    keys = list(MODELS) if args.model == "all" else [args.model]
    complete = True
    for key in keys:
        try:
            complete = evaluate_model(key, args, pairs, manifest) and complete
        except (ImportError, RuntimeError, OSError, ValueError) as error:
            print(f"{key}: {error}", file=sys.stderr)
            complete = False
    if not complete:
        raise SystemExit("Some pages or models failed. See per-model results and retry the same command.")


def main():
    parser = argparse.ArgumentParser(description="Evaluate pretrained models on the OPRB test split.")
    parser.add_argument("--model", choices=(*MODELS, "all"), default="qwen")
    parser.add_argument("--run", default="qwen-smoke")
    parser.add_argument("--limit", type=int, default=5, help="Images per category. Use 0 for all.")
    parser.add_argument("--max-pixels", type=int, default=1280 * 28 * 28, help="Qwen pixel budget.")
    parser.add_argument("--max-tokens", type=int, default=2048, help="Maximum generated tokens for VLMs.")
    parser.add_argument("--qwen-batch-size", type=int, choices=(1, 2), default=1)
    args = parser.parse_args()
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]*", args.run):
        parser.error("--run must be a directory name containing letters, digits, hyphens or underscores")
    if args.limit < 0 or args.max_pixels < 256 * 28 * 28 or args.max_tokens < 1:
        parser.error("Invalid image count, pixel budget or token budget")
    evaluate(args)


if __name__ == "__main__":
    main()

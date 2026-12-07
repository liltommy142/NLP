import argparse
import csv
import hashlib
import html
import json
import os
import re
import sqlite3
import time
from contextlib import closing

from PIL import Image
from tqdm import tqdm

import benchmark as b

MODELS = {
    "qwen3": "Qwen/Qwen3-VL-2B-Instruct",
    "florence": "florence-community/Florence-2-base",
    "paddlevl": "PaddlePaddle/PaddleOCR-VL (0.9B, pipeline v1)",
}
MAX_TOKENS = 2048


class TransformersOCR:
    def __init__(self, key, max_tokens=MAX_TOKENS):
        import torch
        from transformers import (
            AutoProcessor, Florence2ForConditionalGeneration, Qwen3VLForConditionalGeneration,
        )

        self.torch = torch
        self.key = key
        self.max_tokens = max_tokens
        self.dtype = torch.float16 if key == "florence" else torch.bfloat16
        classes = {"florence": Florence2ForConditionalGeneration, "qwen3": Qwen3VLForConditionalGeneration}
        cache = b.ROOT / ".cache" / "huggingface"
        self.processor = AutoProcessor.from_pretrained(MODELS[key], cache_dir=cache)
        self.model = classes[key].from_pretrained(
            MODELS[key], cache_dir=cache, dtype=self.dtype, attn_implementation="sdpa",
        ).to("cuda").eval()
        self.prompt = "<OCR>" if key == "florence" else self.processor.apply_chat_template(
            [{"role": "user", "content": [{"type": "image"}, {"type": "text", "text": b.PROMPT}]}],
            tokenize=False, add_generation_prompt=True,
        )

    def transcribe(self, path):
        start = time.perf_counter()
        with Image.open(path) as source:
            image = source.convert("RGB")
        inputs = self.processor(text=[self.prompt], images=[image], return_tensors="pt").to("cuda", self.dtype)
        with self.torch.inference_mode():
            output = self.model.generate(**inputs, max_new_tokens=self.max_tokens, do_sample=False, num_beams=1)
        if self.key == "florence":
            tokens = output[0, 1:]
            raw = self.processor.decode(tokens, skip_special_tokens=False)
            prediction = self.processor.post_process_generation(
                raw, task=self.prompt, image_size=image.size,
            )[self.prompt]
        else:
            tokens = output[0, inputs.input_ids.shape[-1]:]
            prediction = self.processor.decode(tokens, skip_special_tokens=True)
        self.torch.cuda.synchronize()
        return prediction.strip(), time.perf_counter() - start, len(tokens) >= self.max_tokens


class PaddleOCR:
    def __init__(self):
        os.environ.setdefault("PADDLE_PDX_CACHE_HOME", str(b.ROOT / ".cache" / "paddlex"))
        os.environ.setdefault("PADDLE_PDX_DISABLE_MODEL_SOURCE_CHECK", "True")
        import paddle
        from paddleocr import PaddleOCRVL

        self.paddle = paddle
        self.pipeline = PaddleOCRVL(
            pipeline_version="v1", device="gpu:0", use_doc_orientation_classify=False,
            use_doc_unwarping=False, use_layout_detection=True, use_ocr_for_image_block=True,
            format_block_content=False,
        )

    def transcribe(self, path):
        start = time.perf_counter()
        blocks = []
        for page in self.pipeline.predict(str(path)):
            for block in page.json["res"]["parsing_res_list"]:
                content = str(block["block_content"])
                if "<table" in content.lower():
                    content = html.unescape(re.sub(r"<[^>]+>", " ", content))
                if content.strip():
                    blocks.append(content.strip())
        self.paddle.device.cuda.synchronize()
        return "\n".join(blocks), time.perf_counter() - start, False


def smoke_pairs():
    source = b.ROOT / "results" / "five-model-smoke" / "smolvlm" / "per_image_results.csv"
    csv.field_size_limit(10_000_000)
    with source.open(encoding="utf-8", newline="") as file:
        ids = {(r["category"], r["sample_id"]) for r in csv.DictReader(file) if r["status"] == "ok"}
    pairs = [(c, image, gt) for c, image, gt in b.collect_pairs(5) if (c, image.stem) in ids]
    if len(pairs) != 10 or len(ids) != 10:
        raise ValueError("Expected the same 10 images used for SmolVLM.")
    return pairs


def main():
    parser = argparse.ArgumentParser(description="Evaluate pretrained VLMs on the original 10 images or the full test set.")
    parser.add_argument("model", choices=MODELS)
    parser.add_argument("--full", action="store_true", help="Evaluate all 9,000 pages in a separate checkpoint.")
    parser.add_argument("--max-pages", type=int, help="Process at most this many unfinished pages this time.")
    args = parser.parse_args()
    if args.max_pages is not None and args.max_pages < 1:
        parser.error("--max-pages must be positive")
    key = args.model
    pairs = list(b.collect_pairs(0)) if args.full else smoke_pairs()
    directory = "vlm-replacements-full" if args.full else "vlm-replacements"
    run = b.ROOT / "results" / directory / ("florence-native" if key == "florence" else key)
    run.mkdir(parents=True, exist_ok=True)
    selected = [(c, image.name, gt.name) if args.full else (c, image.name) for c, image, gt in pairs]
    config = dict(model=MODELS[key], device="NVIDIA GeForce RTX 4060 Ti", selected=len(pairs),
                  manifest_sha256=hashlib.sha256(json.dumps(selected).encode()).hexdigest())
    if key != "paddlevl":
        # Florence's native decoder has 1,024 learned positions, including the start token.
        config["max_tokens"] = 1023 if args.full and key == "florence" else MAX_TOKENS
    else:
        config["token_limit_recorded"] = False
    if args.full:
        config.update(dataset=b.DATASET, scoring="nfkc-casefold-token-overlap-v1",
                      prompt={"florence": "<OCR>", "qwen3": b.PROMPT}.get(key),
                      timing="one page per request, includes image loading")
    with closing(sqlite3.connect(run / "checkpoint.sqlite3")) as db:
        b.open_checkpoint(db, config, run / "per_image_results.csv", None, set())
        finished = set(db.execute("SELECT category, sample_id FROM pages WHERE status = 'ok'"))
        pending = [(c, image, gt) for c, image, gt in pairs if (c, image.stem) not in finished]
        print(f"{key}: {len(finished)}/{len(pairs)} complete", flush=True)
        if args.max_pages:
            pending = pending[:args.max_pages]
        if pending:
            model = PaddleOCR() if key == "paddlevl" else TransformersOCR(key, config["max_tokens"])
            for category, image, gt in tqdm(pending, desc=key):
                reference = b.read_reference(gt)
                try:
                    output = model.transcribe(image)
                except Exception as error:
                    print(f"{image.stem}: {error!r}", flush=True)
                    output = error
                with db:
                    b.save_row(db, b.result_row(category, image, reference, output))
                if isinstance(output, Exception) and args.full:
                    # A device/driver failure can make every following page fail until reload.
                    raise RuntimeError(f"Stopped at {image.name}; the checkpoint is resumable.") from output
        if args.full:
            (run / "config.json").write_text(json.dumps(config, indent=2), encoding="utf-8")
        if not b.export_results(db, run, config) and not args.max_pages:
            raise SystemExit("Some replacement model predictions failed.")


if __name__ == "__main__":
    main()

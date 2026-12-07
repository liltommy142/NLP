import argparse
import base64
import hashlib
import json
import os
import sqlite3
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from contextlib import closing
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

import benchmark as b

MODELS = {
    "ocr": ("qwen-vl-ocr-2025-11-20", 0.07, 0.16),
    "flash": ("qwen3.8-flash", 0.15, 0.47),
}
URL = "https://dashscope-intl.aliyuncs.com/compatible-mode/v1/chat/completions"
MAX_TOKENS = 2048


def transcribe(image, key, model_key, token_usage):
    encoded = base64.b64encode(image.read_bytes()).decode("ascii")
    body = {
        "model": MODELS[model_key][0], "max_tokens": MAX_TOKENS,
        "messages": [{"role": "user", "content": [
            {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{encoded}"}},
            {"type": "text", "text": b.PROMPT},
        ]}],
    }
    if model_key == "flash":
        body["enable_thinking"] = False
    request = Request(URL, json.dumps(body).encode("utf-8"), headers={
        "Authorization": f"Bearer {key}", "Content-Type": "application/json",
    })
    start = time.perf_counter()
    for attempt in range(4):
        try:
            with urlopen(request, timeout=120) as response:
                result = json.load(response)
            break
        except HTTPError as error:
            retry_after = error.headers.get("Retry-After", "")
            with error:
                try:
                    detail = json.loads(error.read(8192)).get("error", {})
                    code = str(detail.get("code") or "").replace(key, "[redacted]")[:80]
                    request_id = str(detail.get("id") or "").replace(key, "[redacted]")[:100]
                except (ValueError, AttributeError, OSError):
                    code = request_id = ""
            if error.code == 429:
                token_usage["http_429_count"] = token_usage.get("http_429_count", 0) + 1
            if error.code not in {429, 500, 502, 503, 504} or attempt == 3:
                suffix = f" (code={code or '-'}, request_id={request_id or '-'})" if code or request_id else ""
                raise RuntimeError(f"Alibaba HTTP {error.code}{suffix}") from None
            delay = min(int(retry_after), 60) if retry_after.isdigit() else 2 ** (attempt + 1)
            time.sleep(delay)
        except (URLError, TimeoutError):
            # Let a later invocation retry requests with unknown server-side outcome.
            raise RuntimeError("Alibaba connection failed or timed out") from None
    choice = result["choices"][0]
    usage = result.get("usage") or {}
    for field in ("prompt_tokens", "completion_tokens"):
        token_usage[field] = int(usage.get(field, 0))
    token_usage["request_id"] = result.get("id")
    token_usage["api_model"] = result.get("model")
    token_usage["finish_reason"] = choice["finish_reason"]
    return choice["message"]["content"] or "", time.perf_counter() - start, choice["finish_reason"] == "length"


def process(pair, key, model_key):
    category, image, label = pair
    usage = {}
    try:
        reference = b.read_reference(label)
        output = transcribe(image, key, model_key, usage)
    except Exception as error:
        reference = ""
        output = error
    row = b.result_row(category, image, reference, output)
    return dict(row, **usage)


def main():
    parser = argparse.ArgumentParser(description="Evaluate Alibaba Qwen vision models on OPRB.")
    parser.add_argument("--model", choices=MODELS, default="ocr")
    parser.add_argument("--workers", type=int, default=2, metavar="1-72")
    parser.add_argument("--limit", type=int, default=0, help="Images per category. 0 means all.")
    parser.add_argument("--max-pages", type=int, help="Stop after this many pending pages.")
    args = parser.parse_args()
    if not 1 <= args.workers <= 72:
        parser.error("--workers must be between 1 and 72")
    if args.limit < 0 or (args.max_pages is not None and args.max_pages < 1):
        parser.error("Use a nonnegative --limit and a positive --max-pages.")
    key = os.environ.get("DASHSCOPE_API_KEY")
    if not key:
        parser.error("Set DASHSCOPE_API_KEY to the Singapore Pay-as-you-go key.")
    pairs = list(b.collect_pairs(args.limit))
    model, input_rate, output_rate = MODELS[args.model]
    prefix = "alibaba" if args.model == "ocr" else "alibaba-qwen3.8-flash"
    suffix = "full" if args.limit == 0 else f"{args.limit}-per-category"
    run = b.ROOT / "results" / f"{prefix}-{suffix}"
    run.mkdir(parents=True, exist_ok=True)
    manifest = hashlib.sha256(json.dumps([
        (category, image.name, label.name) for category, image, label in pairs
    ]).encode()).hexdigest()
    config = dict(model=model, device="Alibaba Cloud Singapore (API)", dataset=b.DATASET,
                  selected=len(pairs), manifest_sha256=manifest, endpoint=URL, prompt=b.PROMPT,
                  max_tokens=MAX_TOKENS, scoring="nfkc-casefold-token-overlap-v1")
    if args.model == "flash":
        config["enable_thinking"] = False
    complete = False
    with closing(sqlite3.connect(run / "checkpoint.sqlite3", timeout=30)) as db:
        with db:
            if db.execute("SELECT 1 FROM sqlite_master WHERE name = 'settings'").fetchone():
                stored = db.execute("SELECT value FROM settings WHERE id = 1").fetchone()
                if stored:
                    previous = json.loads(stored[0])
                    if "workers" in previous:
                        previous.pop("workers")
                        if previous == config:
                            db.execute("UPDATE settings SET value = ? WHERE id = 1",
                                       (json.dumps(config, sort_keys=True),))
        b.open_checkpoint(db, config, run / "per_image_results.csv", None, set())
        (run / "config.json").write_text(
            json.dumps(dict(config, workers=args.workers), indent=2), encoding="utf-8",
        )
        finished = set(db.execute("SELECT category, sample_id FROM pages WHERE status = 'ok'"))
        pending = [pair for pair in pairs if (pair[0], pair[1].stem) not in finished]
        if args.max_pages is not None:
            pending = pending[:args.max_pages]
        attempted = 0
        failed = 0
        rate_limited = 0
        start = time.perf_counter()
        print(f"Alibaba: {len(finished)}/{len(pairs)} already complete; {args.workers} workers", flush=True)
        with ThreadPoolExecutor(max_workers=args.workers) as executor:
            for offset in range(0, len(pending), args.workers):
                futures = [executor.submit(process, pair, key, args.model)
                           for pair in pending[offset:offset + args.workers]]
                rows = []
                for future in as_completed(futures):
                    row = future.result()
                    with db:
                        b.save_row(db, row)
                    rows.append(row)
                attempted += len(rows)
                rate_limited += sum(row.get("http_429_count", 0) for row in rows)
                errors = [row["error"] for row in rows if row["status"] == "error"]
                failed += len(errors)
                if errors:
                    print("Errors:", *errors, flush=True)
                    if len(errors) == len(rows) or any("Alibaba HTTP 401" in error for error in errors):
                        print("Stopping after a failed batch. Retry the same command to resume.", flush=True)
                        break
                done = len(finished) + min(offset + args.workers, len(pending))
                if done % 20 == 0 or done == len(pairs):
                    print(f"Processed {done}/{len(pairs)}", flush=True)
        print(json.dumps(dict(workers=args.workers, attempted=attempted,
                              successful=attempted - failed, errors=failed,
                              http_429_count=rate_limited,
                              wall_seconds=time.perf_counter() - start)), flush=True)
        complete = b.export_results(db, run, config)
        totals = db.execute("""
            SELECT coalesce(sum(json_extract(data, '$.prompt_tokens')), 0),
                   coalesce(sum(json_extract(data, '$.completion_tokens')), 0)
            FROM pages
        """).fetchone()
        usage = dict(prompt_tokens=totals[0], completion_tokens=totals[1],
                     estimated_usd=(totals[0] * input_rate + totals[1] * output_rate) / 1_000_000)
        (run / "usage.json").write_text(json.dumps(usage, indent=2), encoding="utf-8")
        print(json.dumps(usage, indent=2))
    if not complete and (args.max_pages is None or failed):
        raise SystemExit("Some pages are unfinished. Run the same command to resume.")


if __name__ == "__main__":
    main()

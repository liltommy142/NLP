"""Download each post's first photo and verify its caption, with resumable results."""

import argparse
from collections import Counter
from contextlib import closing
from functools import partial
from itertools import islice, zip_longest
import json
from pathlib import Path
import re
import sqlite3
import sys
from urllib.error import HTTPError
from urllib.request import ProxyHandler, build_opener

from PIL import Image

from post_url import get_numeric_post_id, is_numeric_id
from streamlit_app import (
    MAX_IMAGE_BYTES,
    FirstPhotoUnavailable,
    facebook_first_photo,
    read_image as decode_photo,
)
from yc1_ocr import NoRedirect, QWEN_BOX_RESPONSE_SCHEMA, TOKEN_PLAN_QWEN_MAX, compatible_vision
from yc1_verify_jsonl import (
    label_from_caption,
    read_image,
    read_local_secrets,
    serialize_records,
    setting,
)

PHOTO_SUFFIXES = (".jpg", ".jpeg", ".png", ".webp")
OLLAMA_URL = "http://127.0.0.1:11434"


def check_ollama_model(model):
    try:
        with build_opener(ProxyHandler({}), NoRedirect).open(f"{OLLAMA_URL}/api/tags", timeout=5) as response:
            payload = json.load(response)
    except (OSError, ValueError) as error:
        raise ValueError(f"Ollama is unavailable at {OLLAMA_URL}. Start Ollama before running OCR.") from error
    if not isinstance(payload, dict) or not isinstance(payload.get("models"), list):
        raise ValueError("Ollama returned an invalid model list")
    if not any(isinstance(item, dict) and item.get("name") == model for item in payload["models"]):
        raise ValueError(f"Local model {model} is missing. Run: ollama pull {model}")


def local_photos(directory, source_line):
    if directory is None:
        return []
    candidates = [directory / f"{source_line}{suffix}" for suffix in PHOTO_SUFFIXES]
    return [path for path in candidates if path.is_file()]


def fetch_photo(url, source_line, local_images, destination):
    local = local_photos(local_images, source_line)
    if local:
        if len(local) > 1:
            raise ValueError("Multiple local files match this source line")
        with local[0].open("rb") as source:
            image = decode_photo(source.read(MAX_IMAGE_BYTES + 1))
        temporary = destination.with_suffix(".partial")
        image.save(temporary, "JPEG", quality=95)
        temporary.replace(destination)
        return
    if not destination.is_file():
        data, _ = facebook_first_photo(url)
        temporary = destination.with_suffix(".partial")
        temporary.write_bytes(data)
        temporary.replace(destination)


def process_post(source, source_line, group_id, output, local_images, ocr_settings):
    record = {
        "source_line": source_line,
        "post_id": source.get("post_id"),
        "label": source.get("caption", source.get("label")),
        "verify": False,
        "ground_truth": [],
    }
    numeric_id = get_numeric_post_id(record["post_id"])
    if numeric_id is None:
        return {**record, "ocr_status": "invalid_post_id"}
    record["url"] = f"https://www.facebook.com/groups/{group_id}/posts/{numeric_id}/"
    filename = f"{source_line}_{numeric_id}.jpg"
    try:
        fetch_photo(
            record["url"], source_line, local_images, output / "images" / filename
        )
    except FirstPhotoUnavailable:
        return {
            **record,
            "ocr_status": "image_unavailable",
            "image_error": "attachment_order_unavailable",
        }
    except HTTPError as error:
        if error.code == 429:
            raise ValueError(
                f"Facebook returned HTTP 429 at source line {source_line}. Progress was saved."
            ) from None
        return {
            **record,
            "ocr_status": "image_unavailable",
            "image_error": f"http_{error.code}",
        }
    except (OSError, ValueError, Image.DecompressionBombError) as error:
        return {
            **record,
            "ocr_status": "image_unavailable",
            "image_error": type(error).__name__,
        }
    record["image"] = f"/images/{filename}"
    return label_from_caption(
        record, lambda path: read_image(output, path), **ocr_settings
    )


def export_results(database, output):
    counts = Counter()
    results_temp = output / "results.jsonl.partial"
    retry_temp = output / "retry.jsonl.partial"
    with (
        results_temp.open("w", encoding="utf-8") as results,
        retry_temp.open("w", encoding="utf-8") as retry,
    ):
        for payload, retryable in database.execute(
            "SELECT payload, retryable FROM results ORDER BY source_line"
        ):
            counts[json.loads(payload)["ocr_status"]] += 1
            results.write(payload)
            if retryable:
                retry.write(payload)
    results_temp.replace(output / "results.jsonl")
    retry_temp.replace(output / "retry.jsonl")
    return counts


def manifest_rows(manifest, start, end, selected=None):
    last = start - 1
    with manifest.open(encoding="utf-8-sig") as source:
        for last, line in enumerate(islice(source, start - 1, end), start):
            if selected is None or last in selected:
                yield last, line
    if last != end:
        raise ValueError("Input ended before the requested final line")


def batch_rows(manifest, args, database, local_lines):
    if not args.interleave:
        yield from manifest_rows(manifest, args.start, args.end, local_lines)
        return

    new = {line for line in local_lines if args.start <= line <= args.end}
    retry = set()
    for line, retryable, payload in database.execute("SELECT source_line, retryable, payload FROM results"):
        if line not in new:
            continue
        new.remove(line)
        if retryable:
            previous = json.loads(payload)
            if previous.get("percentage") is None and not previous.get("ground_truth"):
                retry.add(line)
    print(f"Interleaving {len(retry)} retries and {len(new)} new photos.", flush=True)
    with (
        closing(manifest_rows(manifest, args.start, args.end, retry)) as old_rows,
        closing(manifest_rows(manifest, args.start, args.end, new)) as new_rows,
    ):
        for old, fresh in zip_longest(old_rows, new_rows):
            if old is not None:
                yield old
            if fresh is not None:
                yield fresh


def run(args, settings):
    output = args.output_dir.resolve()
    output.mkdir(parents=True, exist_ok=True)
    (output / "images").mkdir(exist_ok=True)
    manifest = args.manifest.resolve()
    info = manifest.stat()
    identity = json.dumps(
        [
            str(manifest),
            info.st_size,
            info.st_mtime_ns,
            args.group_id,
            args.start,
            args.end,
        ]
    )
    local_lines = (
        {
            int(path.stem)
            for path in args.local_images.iterdir()
            if path.is_file()
            and path.suffix in PHOTO_SUFFIXES
            and is_numeric_id(path.stem)
        }
        if args.local_images_only
        else None
    )
    with closing(sqlite3.connect(output / "progress.sqlite3")) as database:
        with database:
            database.execute(
                "CREATE TABLE IF NOT EXISTS input (id INTEGER PRIMARY KEY, identity TEXT NOT NULL)"
            )
            database.execute("INSERT OR IGNORE INTO input VALUES (1, ?)", (identity,))
            saved = database.execute(
                "SELECT identity FROM input WHERE id = 1"
            ).fetchone()[0]
            if saved != identity:
                raise ValueError(
                    "Output directory already contains a run for a different input or range"
                )
            database.execute(
                "CREATE TABLE IF NOT EXISTS results "
                "(source_line INTEGER PRIMARY KEY, payload TEXT NOT NULL, retryable INTEGER NOT NULL)"
            )
        consecutive_missing_order = 0
        try:
            with closing(batch_rows(manifest, args, database, local_lines)) as rows:
                for source_line, line in rows:
                    with database:
                        database.execute("BEGIN IMMEDIATE")
                        prior = database.execute(
                            "SELECT retryable, payload FROM results WHERE source_line = ?",
                            (source_line,),
                        ).fetchone()
                        if prior is not None:
                            if not prior[0] or not (args.retry or args.retry_unscored or args.interleave):
                                continue
                            if args.retry_unscored or args.interleave:
                                previous = json.loads(prior[1])
                                if previous.get("percentage") is not None or previous.get("ground_truth"):
                                    continue
                        row = json.loads(line)
                        if not isinstance(row, dict):
                            raise ValueError(
                                f"Line {source_line}: expected a JSON object"
                            )
                        result = process_post(
                            row,
                            source_line,
                            args.group_id,
                            output,
                            args.local_images,
                            settings,
                        )
                        errors = result.get("ocr_errors", {})
                        failed = result["ocr_status"] in (
                            "image_unavailable",
                            "ocr_failed",
                            "ocr_insufficient",
                        )
                        retryable = bool(errors) or failed
                        saved_result = result
                        if prior is not None and failed:
                            previous = json.loads(prior[1])
                            if previous.get("percentage") is not None or previous.get("ground_truth"):
                                previous["last_retry"] = {
                                    "ocr_status": result["ocr_status"],
                                    "ocr_errors": errors,
                                    "image_error": result.get("image_error"),
                                }
                                saved_result = previous
                        database.execute(
                            "INSERT OR REPLACE INTO results VALUES (?, ?, ?)",
                            (source_line, serialize_records([saved_result]), retryable),
                        )
                    queue = (" [retry]" if prior is not None else " [new]") if args.interleave else ""
                    print(f"{source_line}: {result['ocr_status']}{queue}", flush=True)
                    if failed:
                        blocked = [
                            f"{name}: {error}" for name, error in errors.items()
                            if error in ("billing_arrearage", "http_429", "http_401", "http_400_api_key_invalid")
                        ]
                        if blocked:
                            raise ValueError(f"OCR stopped at source line {source_line}. {', '.join(blocked)}. Progress saved.")
                    if result.get("image_error") == "attachment_order_unavailable":
                        consecutive_missing_order += 1
                        if consecutive_missing_order == 5:
                            raise ValueError(
                                "Facebook did not expose attachment order for five consecutive posts. "
                                "Fetch photos with yc1_fetch_first.py, then resume with --retry --local-images-only."
                            )
                    else:
                        consecutive_missing_order = 0
        finally:
            with database:
                database.execute("BEGIN IMMEDIATE")
                summary = export_results(database, output)
            print(f"{output / 'results.jsonl'}: {dict(summary)}", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--group-id", required=True)
    parser.add_argument(
        "--start",
        type=int,
        required=True,
        help="First input line, inclusive and 1-based",
    )
    parser.add_argument(
        "--end", type=int, required=True, help="Last input line, inclusive"
    )
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument(
        "--local-images",
        type=Path,
        help="Optional verified first photos named by source line",
    )
    parser.add_argument(
        "--local-images-only",
        action="store_true",
        help="Skip source lines without a local first photo",
    )
    retry_options = parser.add_mutually_exclusive_group()
    retry_options.add_argument(
        "--retry",
        action="store_true",
        help="Reprocess previously recorded image and API errors",
    )
    retry_options.add_argument(
        "--retry-unscored", action="store_true",
        help="Retry failed rows that have neither a score nor saved text regions",
    )
    retry_options.add_argument(
        "--interleave", action="store_true",
        help="Alternate one unscored retry with one new photo",
    )
    qwen_providers = ("token-plan", "model-studio", "local")
    parser.add_argument(
        "--qwen-provider",
        choices=qwen_providers,
        help="Override YC1_QWEN_PROVIDER from the configuration",
    )
    args = parser.parse_args()
    if args.start < 1 or args.end < args.start or not is_numeric_id(args.group_id):
        parser.error("Supply a valid inclusive line range and numeric group ID")
    if args.local_images is not None and not args.local_images.is_dir():
        parser.error("--local-images must be an existing directory")
    if args.local_images_only and args.local_images is None:
        parser.error("--local-images-only requires --local-images")
    if args.interleave and not args.local_images_only:
        parser.error("--interleave requires --local-images-only")

    secrets = read_local_secrets(
        Path(__file__).resolve().parents[1] / ".streamlit/secrets.toml"
    )
    qwen_provider = args.qwen_provider or setting(secrets, "YC1_QWEN_PROVIDER") or "token-plan"
    if qwen_provider not in qwen_providers:
        parser.error("YC1_QWEN_PROVIDER must be token-plan, model-studio, or local")
    config = {
        "qwen_model": setting(secrets, "YC1_TOKEN_PLAN_MODEL") or TOKEN_PLAN_QWEN_MAX,
        "gemini_model": setting(secrets, "GEMINI_MODEL") or "gemini-2.5-flash",
        "token_plan_key": setting(secrets, "DASHSCOPE_TOKEN_PLAN_KEY"),
        "gemini_key": setting(secrets, "GEMINI_API_KEY"),
    }
    if qwen_provider == "local":
        model = setting(secrets, "YC1_LOCAL_QWEN_MODEL") or "qwen3.5:9b"
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._:-]*", model) or "-cloud" in model.casefold():
            parser.error("YC1_LOCAL_QWEN_MODEL must be a local Ollama model tag")
        if ":" not in model:
            model += ":latest"
        check_ollama_model(model)
        config.update(
            qwen_model=model,
            allow_gemini=False,
            qwen_ocr=partial(compatible_vision, f"{OLLAMA_URL}/v1", model,
                             api_key="ollama", qwen_coordinates=True, reasoning_effort="none",
                             response_schema=QWEN_BOX_RESPONSE_SCHEMA),
        )
    elif qwen_provider == "model-studio":
        key = setting(secrets, "DASHSCOPE_API_KEY")
        workspace = setting(secrets, "DASHSCOPE_WORKSPACE_ID")
        if not key or not re.fullmatch(r"[A-Za-z0-9-]+", workspace):
            parser.error(
                "Set DASHSCOPE_API_KEY and DASHSCOPE_WORKSPACE_ID for Model Studio Singapore"
            )
        model = setting(secrets, "YC1_MODEL_STUDIO_MODEL") or "qwen4-max"
        base_url = (
            f"https://{workspace}.ap-southeast-1.maas.aliyuncs.com/compatible-mode/v1"
        )
        config.update(
            qwen_model=model,
            qwen_ocr=partial(
                compatible_vision,
                base_url,
                model,
                api_key=key,
                qwen_coordinates=True,
            ),
        )
    elif not (config["token_plan_key"] or config["gemini_key"]):
        parser.error(
            "Set DASHSCOPE_TOKEN_PLAN_KEY or GEMINI_API_KEY in yc1/.streamlit/secrets.toml or the environment"
        )
    run(args, config)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        sys.exit("Stopped. Run the same command to resume from the saved checkpoint.")
    except (OSError, ValueError, sqlite3.Error) as error:
        sys.exit(str(error))

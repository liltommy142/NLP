"""Run YC1 on one image record. API calls send the image, without its label."""

import argparse
import base64
import json
import math
import os
import re
import unicodedata
from difflib import SequenceMatcher
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, Request, build_opener, urlopen


REVIEW_THRESHOLD = 90
TOKEN_PLAN_QWEN = "qwen3.8-flash"
TOKEN_PLAN_QWEN_MAX = "qwen3.8-max"
TOKEN_PLAN_BASE_URL = "https://token-plan.ap-southeast-1.maas.aliyuncs.com/compatible-mode/v1"


def han(text):
    return "".join(
        char for char in text
        if unicodedata.name(char, "").startswith(
            ("CJK UNIFIED IDEOGRAPH-", "CJK COMPATIBILITY IDEOGRAPH-")
        ) or char == "〇"
    )


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class OCRHTTPError(RuntimeError):
    def __init__(self, status, message, reasons):
        super().__init__(message)
        self.status = status
        self.reasons = tuple(reasons)


def request_json(url, headers, payload, *, open_response=urlopen):
    request = Request(url, data=json.dumps(payload).encode(), headers={
        "Content-Type": "application/json", **headers,
    })
    try:
        with open_response(request, timeout=120) as response:
            return json.load(response)
    except HTTPError as error:
        hint = {
            400: "check the request and API key",
            401: "check the API key",
            403: "check project permissions and API key restrictions",
            404: "check the model ID and its availability for this project",
            429: "check quota and rate limits",
        }.get(error.code, "check the provider status and retry if appropriate")
        reasons = []
        request_id = None
        try:
            body = json.loads(error.read(65536))
            if isinstance(body, dict) and isinstance(body.get("error"), dict):
                api_error = body["error"]
                details = api_error.get("details", [])
                codes = [api_error.get("status")]
                if isinstance(details, list):
                    codes.extend(
                        item.get("reason") for item in details
                        if isinstance(item, dict) and item.get("@type") ==
                        "type.googleapis.com/google.rpc.ErrorInfo"
                    )
                reasons = [
                    code for code in codes
                    if isinstance(code, str) and 1 <= len(code) <= 80
                    and all(char in "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_" for char in code)
                    and code not in headers.values()
                ]
                if api_error.get("code") == "Arrearage":
                    reasons.append("Arrearage")
            elif isinstance(body, dict):
                # DashScope returns a top-level code, such as AccessDenied.
                code = body.get("code")
                if isinstance(code, str) and re.fullmatch(r"[A-Za-z0-9_.]{1,80}", code):
                    reasons = [code]
                value = body.get("request_id")
                if isinstance(value, str) and re.fullmatch(r"[A-Fa-f0-9-]{8,64}", value):
                    request_id = value
        except (ValueError, OSError):
            pass
        suffix = f" [{', '.join(reasons)}]" if reasons else ""
        if request_id:
            suffix += f" (request_id={request_id})"
        if "AccessDenied.Unpurchased" in reasons:
            hint = "check Model Studio activation and account eligibility"
        raise OCRHTTPError(error.code, f"OCR API returned HTTP {error.code}{suffix}: {hint}", reasons) from None
    except URLError as error:
        raise RuntimeError(f"Could not connect to the OCR API: {error.reason}") from None
    except TimeoutError:
        raise RuntimeError("OCR API request timed out") from None


def required_env(name):
    value = os.environ.get(name, "").strip()
    if not value:
        raise RuntimeError(f"Set {name} in the current PowerShell session")
    return value


def qwen(image64, mime):
    workspace = required_env("DASHSCOPE_WORKSPACE_ID")
    region = os.environ.get("DASHSCOPE_REGION", "ap-southeast-1")
    response = request_json(
        f"https://{workspace}.{region}.maas.aliyuncs.com/api/v1/services/aigc/"
        "multimodal-generation/generation",
        {"Authorization": "Bearer " + required_env("DASHSCOPE_API_KEY")},
        {
            "model": "qwen-vl-ocr-2025-11-20",
            "input": {"messages": [{"role": "user", "content": [
                {"image": f"data:{mime};base64,{image64}", "enable_rotate": False},
            ]}]},
            "parameters": {"ocr_options": {"task": "advanced_recognition"}},
        },
    )
    content = response["output"]["choices"][0]["message"]["content"]
    result = next(item["ocr_result"] for item in content if "ocr_result" in item)
    boxes = []
    for item in result["words_info"]:
        x, y, width, height, angle = item["rotate_rect"]
        angle = math.radians(angle)
        dx = (abs(width * math.cos(angle)) + abs(height * math.sin(angle))) / 2
        dy = (abs(width * math.sin(angle)) + abs(height * math.cos(angle))) / 2
        boxes.append((item["text"], [y - dy, x - dx, y + dy, x + dx]))
    return boxes


VISION_PROMPT = (
    "Transcribe the Chinese calligraphy column by column. Use □ for illegible "
    "characters. Return only a JSON array of objects with text and box_2d. "
    "Each box must tightly enclose its column and use "
    "[ymin,xmin,ymax,xmax] normalized to 0–1000."
)
FIT_VISION_PROMPT = (
    "Transcribe the Chinese calligraphy column by column, right to left and "
    "top to bottom. Use □ for illegible characters. Return a JSON object "
    'with a "lines" array. Each line contains "text" and "bounding_box". '
    "Enclose one complete column per box, excluding decorations. Use "
    "[ymin,xmin,ymax,xmax] normalized to the original image dimensions (0–1000)."
)
QWEN_BOX_PROMPT = (
    "Read the Chinese calligraphy in vertical columns, right to left and top to bottom. "
    "Return only a JSON array of objects with text and bbox_2d. Use □ for illegible characters. "
    "Draw one tight box per column of ink, excluding margins, seals and neighboring columns. "
    "Use [xmin, ymin, xmax, ymax] normalized to 0–1000, with x measured from the left "
    "as a fraction of image width, and y from the top as a fraction of image height."
)
QWEN_BOX_RESPONSE_SCHEMA = {
    "type": "object",
    "properties": {
        "lines": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "text": {"type": "string"},
                    "bbox_2d": {
                        "type": "array", "minItems": 4, "maxItems": 4,
                        "items": {"type": "integer", "minimum": 0, "maximum": 1000},
                    },
                },
                "required": ["text", "bbox_2d"],
                "additionalProperties": False,
            },
        },
    },
    "required": ["lines"],
    "additionalProperties": False,
}
GEMINI_BOX_SCHEMA = {
    "type": "ARRAY",
    "items": {
        "type": "OBJECT",
        "properties": {
            "text": {"type": "STRING"},
            "bounding_box": {"type": "ARRAY", "items": {"type": "INTEGER"},
                             "minItems": 4, "maxItems": 4},
        },
        "required": ["text", "bounding_box"],
    },
}


class GeminiResponseError(ValueError):
    """A diagnostic code safe to record without storing the raw response."""


def vision_boxes(raw, width, height, *, qwen_coordinates=False):
    if not isinstance(raw, str):
        raise ValueError("Expected JSON text from the vision model")
    raw = raw.strip()
    if raw.startswith("```"):
        raw = raw.split("\n", 1)[1].rsplit("```", 1)[0]
    items = json.loads(raw)
    if isinstance(items, dict):
        items = items.get("lines", items.get("results"))
    if not isinstance(items, list):
        raise ValueError("Expected a list of text regions")
    boxes = []
    for item in items:
        if "bbox_2d" in item or (qwen_coordinates and "box_2d" in item):
            x1, y1, x2, y2 = item.get("bbox_2d", item.get("box_2d"))
        else:
            y1, x1, y2, x2 = item.get("bounding_box", item.get("box_2d"))
        boxes.append((item["text"], [y1 * height / 1000, x1 * width / 1000,
                                    y2 * height / 1000, x2 * width / 1000]))
    return boxes


def compatible_vision(base_url, model, image64, mime, width, height, *,
                      api_key, fit_format=False, enable_thinking=None, qwen_coordinates=False,
                      reasoning_effort=None, response_schema=None):
    prompt = FIT_VISION_PROMPT if fit_format else VISION_PROMPT
    if qwen_coordinates:
        prompt = QWEN_BOX_PROMPT
        if response_schema is not None:
            prompt = prompt.replace("a JSON array of objects with text and bbox_2d",
                                    'a JSON object with a "lines" array of objects with text and bbox_2d')
    payload = {"model": model, "messages": [{"role": "user", "content": [
        {"type": "text", "text": prompt},
        {"type": "image_url", "image_url": {"url": f"data:{mime};base64,{image64}"}},
    ]}]}
    if fit_format:
        payload.update(response_format={"type": "json_object"}, temperature=0.1)
    if enable_thinking is not None:
        payload["enable_thinking"] = enable_thinking
    if reasoning_effort is not None:
        payload["reasoning_effort"] = reasoning_effort
    if response_schema is not None:
        payload.update(response_format={"type": "json_schema", "json_schema": {
            "name": "ocr_lines", "schema": response_schema,
        }}, temperature=0)
    response = request_json(
        f"{base_url.rstrip('/')}/chat/completions",
        {"Authorization": "Bearer " + api_key},
        payload,
        open_response=build_opener(NoRedirect).open,
    )
    raw = response["choices"][0]["message"]["content"]
    return vision_boxes(raw, width, height, qwen_coordinates=qwen_coordinates)


def token_plan_vision(model, image64, mime, width, height, *, api_key=None):
    if not model.startswith("qwen"):
        raise ValueError("YC1 Token Plan OCR requires a Qwen model")
    key = api_key or required_env("DASHSCOPE_TOKEN_PLAN_KEY")
    request = (TOKEN_PLAN_BASE_URL, model, image64, mime, width, height)
    if model in {TOKEN_PLAN_QWEN, TOKEN_PLAN_QWEN_MAX}:
        try:
            return compatible_vision(*request, api_key=key, enable_thinking=False, qwen_coordinates=True)
        except RuntimeError as error:
            # Some API versions reject the optional thinking parameter.
            if not re.match(r"^OCR API returned HTTP 400\b", str(error)):
                raise
    return compatible_vision(*request, api_key=key, qwen_coordinates=True)


def gemini(image64, mime, width, height, *, model=None, api_key=None):
    model = (model or required_env("GEMINI_MODEL")).removeprefix("models/")
    if not model or not all(char.isascii() and (char.isalnum() or char in "-_.") for char in model):
        raise RuntimeError("GEMINI_MODEL must be a model ID, for example gemini-3.6-flash")
    generation = {"responseMimeType": "application/json", "responseSchema": GEMINI_BOX_SCHEMA}
    if model.startswith("gemini-2.5-flash"):
        generation["thinkingConfig"] = {"thinkingBudget": 0}
    prompt = (
        "Transcribe the Chinese calligraphy in reading order, one tight box per full column or line. "
        "Use □ for illegible characters. Return only JSON matching the supplied schema. "
        "Use bounding_box = [ymin, xmin, ymax, xmax], normalized to 0–1000. "
        "Return [] if no text is present."
    )
    try:
        response = request_json(
            f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
            {"x-goog-api-key": api_key or required_env("GEMINI_API_KEY")},
            {"contents": [{"parts": [
                {"inlineData": {"mimeType": mime, "data": image64}},
                {"text": prompt},
            ]}], "generationConfig": generation},
            open_response=build_opener(NoRedirect).open,
        )
    except json.JSONDecodeError:
        raise GeminiResponseError("non_json_http_response") from None

    candidates = response.get("candidates", [])
    if not candidates:
        raise GeminiResponseError("no_candidate")
    candidate = candidates[0]
    finish_reason = candidate.get("finishReason")
    if finish_reason == "MAX_TOKENS":
        raise GeminiResponseError("truncated_output")
    if finish_reason not in (None, "STOP"):
        raise GeminiResponseError("incomplete_output")
    parts = candidate.get("content", {}).get("parts", [])
    raw = "".join(part.get("text", "") for part in parts if not part.get("thought"))
    if not raw.strip():
        raise GeminiResponseError("missing_ocr_text")
    try:
        return vision_boxes(raw, width, height)
    except json.JSONDecodeError:
        raise GeminiResponseError("invalid_ocr_json") from None
    except (KeyError, IndexError, TypeError, ValueError):
        raise GeminiResponseError("invalid_ocr_boxes") from None


def local_boxes(path, width, height):
    data = json.loads(path.read_text(encoding="utf-8"))
    if data["image_size"] != [width, height]:
        raise ValueError("Saved Qwen result has different image dimensions")
    raw = data["retry"]["positions"]["raw_response"].strip()
    if raw.startswith("```"):
        raw = raw.split("\n", 1)[1].rsplit("```", 1)[0]
    return [
        (item["text"], [y1, x1, y2, x2])
        for item in json.loads(raw)
        for x1, y1, x2, y2 in [item["box_2d"]]
    ]


def analyze(boxes, label, width, height):
    matched, aligned, columns, _ = analyze_regions(boxes, label, width, height)
    return matched, aligned, columns


def analyze_regions(boxes, label, width, height):
    # Reading order for the vertical calligraphy in sample 99999.
    columns = []
    for text, (y1, x1, y2, x2) in boxes:
        box = [
            max(0, math.floor(y1)), max(0, math.floor(x1)),
            min(height, math.ceil(y2)), min(width, math.ceil(x2)),
        ]
        if box[0] < box[2] and box[1] < box[3] and han(text):
            columns.append({"text": han(text), "bounding_box": box})
    columns.sort(key=lambda item: (
        -(item["bounding_box"][1] + item["bounding_box"][3]),
        item["bounding_box"][0],
    ))
    recognized = "".join(item["text"] for item in columns)
    blocks = SequenceMatcher(None, label, recognized, autojunk=False).get_matching_blocks()
    matched = sum(block.size for block in blocks)

    # A column-level OCR box is only suitable as ground truth for the
    # complete column. A substring match cannot locate individual characters.
    aligned = {}
    partial_matches = []
    offset = 0
    for item in columns:
        end = offset + len(item["text"])
        spans = []
        for block in blocks:
            start, stop = max(offset, block.b), min(end, block.b + block.size)
            if start >= stop:
                continue
            caption_start = block.a + start - block.b
            caption_end = caption_start + stop - start
            spans.append({"caption_span": [caption_start, caption_end], "ocr_span": [start - offset, stop - offset]})
            if (start, stop) == (offset, end):
                aligned[caption_start, caption_end] = item
        if spans:
            partial_matches.append({"bounding_box": item["bounding_box"], "spans": spans,
                                    "ocr_characters": len(item["text"])})
        offset = end
    return matched, aligned, columns, partial_matches


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sample", type=Path, help="Single-record JSONL file")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--local-qwen", type=Path, help="Reuse saved Qwen2.5-VL trial")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--offline", action="store_true", help="Use saved OCR only")
    mode.add_argument("--qwen-only", action="store_true", help="Try Qwen API without Gemini")
    mode.add_argument("--qwen-token-plan", action="store_true", help="Run Qwen only via Token Plan")
    mode.add_argument("--token-plan", action="store_true",
                      help="Run Qwen Token Plan and add Gemini if the score is below 90%%")
    mode.add_argument("--gemini-with-qwen", type=Path, metavar="QWEN_JSONL",
                      help="Compare Gemini OCR with saved Qwen evidence")
    args = parser.parse_args()
    if args.offline and not args.local_qwen:
        parser.error("--offline requires --local-qwen")
    if (args.qwen_only or args.qwen_token_plan or args.token_plan
            or args.gemini_with_qwen) and args.local_qwen:
        parser.error("The selected Qwen API mode cannot use --local-qwen")
    if args.output.exists():
        parser.error(f"Output already exists: {args.output}. Choose a new output path.")

    from PIL import Image

    record = json.loads(args.sample.read_text(encoding="utf-8-sig"))
    image_path = args.sample.parent / record["image"].lstrip("/")
    with Image.open(image_path) as image:
        width, height = image.size
        mime = Image.MIME[image.format]
    label = han(record["label"])
    if not label:
        raise ValueError("Label contains no Han characters")
    image64 = "" if args.offline else base64.b64encode(image_path.read_bytes()).decode("ascii")
    sources = {}
    if args.gemini_with_qwen:
        saved = json.loads(args.gemini_with_qwen.read_text(encoding="utf-8-sig"))
        if any(saved.get(field) != record.get(field) for field in ("post_id", "image", "label")):
            parser.error("Saved Qwen result belongs to a different sample")
        evidence = saved.get("ocr_evidence", {})
        primary = next((name for name in evidence if name.startswith("qwen")), None)
        if primary is None:
            parser.error("Saved result has no Qwen OCR evidence")
        boxes = [(item["text"], item["bounding_box"]) for item in evidence[primary]]
    elif args.qwen_token_plan or args.token_plan:
        primary = TOKEN_PLAN_QWEN
        boxes = token_plan_vision(primary, image64, mime, width, height)
    elif args.local_qwen:
        primary = "qwen_local"
        boxes = local_boxes(args.local_qwen, width, height)
    else:
        primary = "qwen_api"
        boxes = qwen(image64, mime)
    sources[primary] = analyze(boxes, label, width, height)

    score = 100 * sum(end - start for start, end in sources[primary][1]) / len(label)
    if args.gemini_with_qwen or (score < REVIEW_THRESHOLD and
                               not (args.offline or args.qwen_only or args.qwen_token_plan)):
        model = os.environ.get("GEMINI_MODEL", "").strip() or "gemini-2.5-flash"
        sources["gemini"] = analyze(gemini(image64, mime, width, height, model=model), label, width, height)

    # Augment the stronger transcription with complete non-overlapping
    # label spans from the other source. Keep the OCR evidence for review.
    ranked = sorted(sources, key=lambda name: sources[name][0], reverse=True)
    merged = {}
    for name in ranked:
        for (start, end), item in sources[name][1].items():
            if all(end <= a or b <= start for a, b in merged):
                merged[start, end] = item
    boxed = sum(end - start for start, end in merged)
    percentage = round(100 * boxed / len(label), 4)
    complete_boxes = boxed == len(label)
    status = "review_required"
    if args.offline:
        status = "offline_trial"
    elif complete_boxes:
        status = "ready_for_spot_check"
    record.update(
        percentage=percentage,
        verify=(percentage > REVIEW_THRESHOLD and bool(merged)
                and record.get("review_status") not in ("incorrect", "needs_edit")),
        ground_truth=[merged[span] for span in sorted(merged)],
        ocr_status=status,
        ocr_evidence={name: sources[name][2] for name in ranked},
    )
    with args.output.open("x", encoding="utf-8") as output:
        output.write(json.dumps(record, ensure_ascii=False) + "\n")
    print(f"{args.output}: {percentage:.2f}% ({status})")


if __name__ == "__main__":
    try:
        main()
    except RuntimeError as error:
        raise SystemExit(str(error)) from None

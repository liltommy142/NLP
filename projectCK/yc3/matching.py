import base64
import mimetypes
import os
import re
import unicodedata

from pathlib import Path
from difflib import SequenceMatcher
from urllib.parse import urlsplit

from dotenv import load_dotenv
from openai import OpenAI


BASE_DIR = Path(__file__).resolve().parent
ENV_FILE = BASE_DIR / ".env"
OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"

MATCH_THRESHOLD = 0.65

HAN_PATTERN = re.compile(
    r"[\u3400-\u4DBF"
    r"\u4E00-\u9FFF"
    r"\uF900-\uFAFF"
    r"\U00020000-\U0002FA1F"
    r"\U00030000-\U000323AF]"
)

OCR_PROMPT = (
    "Transcribe the Chinese characters exactly as written. Return only the text."
)


class OCRError(RuntimeError):
    """Lỗi trong quá trình thực hiện OCR."""


def extract_han(text: str) -> str:
    """Trích xuất các ký tự chữ Hán."""

    if not text:
        return ""

    normalized = unicodedata.normalize("NFKC", text)

    return "".join(HAN_PATTERN.findall(normalized))


def contains_han(text: str) -> bool:
    """Kiểm tra văn bản có chứa chữ Hán."""

    return bool(extract_han(text))


def calculate_similarity(
    caption: str,
    ocr_text: str,
) -> float:
    """Tính độ tương đồng giữa caption và OCR."""

    caption_han = extract_han(caption)
    ocr_han = extract_han(ocr_text)

    if not caption_han or not ocr_han:
        return 0.0

    return SequenceMatcher(
        None,
        caption_han,
        ocr_han,
        autojunk=False,
    ).ratio()


def is_matching(
    similarity: float,
    threshold: float = MATCH_THRESHOLD,
) -> bool:
    """Kiểm tra độ tương đồng vượt ngưỡng."""

    return similarity > threshold


def average_similarity(scores: list[float]) -> float:
    """Tính độ tương đồng trung bình."""

    if not scores:
        return 0.0

    return sum(scores) / len(scores)


def create_ocr_client() -> OpenAI:
    """Khởi tạo API client OCR từ file .env."""

    load_dotenv(
        dotenv_path=ENV_FILE,
        override=True,
    )

    base_url = os.getenv("QWEN_BASE_URL", "").strip()
    openrouter_key = os.getenv("OPENROUTER_API_KEY", "").strip()
    model = os.getenv("QWEN_MODEL", "").strip()

    if not base_url and openrouter_key:
        base_url = OPENROUTER_BASE_URL
    if not base_url:
        raise OCRError("Thiếu QWEN_BASE_URL")

    endpoint = urlsplit(base_url)
    if endpoint.hostname == "openrouter.ai":
        if endpoint.scheme != "https":
            raise OCRError("OpenRouter yêu cầu Base URL HTTPS")
        if not openrouter_key:
            raise OCRError("Thiếu OPENROUTER_API_KEY")
        api_key = openrouter_key
    else:
        api_key = os.getenv("QWEN_API_KEY", "").strip()
        if not api_key:
            raise OCRError("Thiếu QWEN_API_KEY")


    if not model:
        raise OCRError("Thiếu QWEN_MODEL")

    try:
        timeout = float(os.getenv("QWEN_TIMEOUT", "60"))

        if timeout <= 0:
            raise ValueError

    except ValueError as exc:
        raise OCRError("QWEN_TIMEOUT không hợp lệ") from exc

    return OpenAI(
        api_key=api_key,
        base_url=base_url,
        timeout=timeout,
        max_retries=0,
    )


def encode_image(image_path: str | Path) -> str:
    """Chuyển ảnh thành Base64 data URL."""

    path = Path(image_path)

    if not path.is_file():
        raise FileNotFoundError(path)

    mime_type = mimetypes.guess_type(path)[0]

    supported_types = {
        "image/jpeg",
        "image/png",
        "image/webp",
    }

    if mime_type not in supported_types:
        raise ValueError(f"Định dạng ảnh không hỗ trợ: {mime_type}")

    image_bytes = path.read_bytes()

    if not image_bytes:
        raise ValueError("File ảnh rỗng")

    encoded = base64.b64encode(image_bytes).decode("utf-8")

    return f"data:{mime_type};base64,{encoded}"


def ocr_image(
    client: OpenAI,
    image_path: str | Path,
    model: str | None = None,
) -> str:
    """Nhận diện chữ Hán bằng Qwen Vision API."""

    model = model or os.getenv("QWEN_MODEL")

    if not model:
        raise OCRError("Chưa cấu hình QWEN_MODEL")

    image_url = encode_image(image_path)
    if urlsplit(str(client.base_url)).hostname == "openrouter.ai":
        reasoning_options = {"reasoning": {"enabled": False}}
    else:
        reasoning_options = {"enable_thinking": False}

    parts = []
    finish_reason = None

    try:
        stream = client.chat.completions.create(
            model=model,
            messages=[
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "image_url",
                            "image_url": {
                                "url": image_url,
                            },
                        },
                        {
                            "type": "text",
                            "text": OCR_PROMPT,
                        },
                    ],
                }
            ],
            extra_body=reasoning_options,
            max_tokens=1024,
            temperature=0,
            stream=True,
        )

        with stream:
            for chunk in stream:
                if not chunk.choices:
                    continue

                choice = chunk.choices[0]
                content = choice.delta.content

                if content:
                    parts.append(content)

                if choice.finish_reason is not None:
                    finish_reason = choice.finish_reason

    except Exception as exc:
        raise OCRError(f"Qwen OCR thất bại: {type(exc).__name__}") from exc

    if finish_reason != "stop":
        raise OCRError(f"OCR chưa hoàn thành: finish_reason={finish_reason}")

    return "".join(parts).strip()


def match_image_caption(
    client: OpenAI,
    image_path: str | Path,
    caption: str,
    model: str | None = None,
) -> dict:
    """OCR một ảnh và tính độ tương đồng."""

    ocr_text = ocr_image(
        client=client,
        image_path=image_path,
        model=model,
    )

    similarity = calculate_similarity(
        caption=caption,
        ocr_text=ocr_text,
    )

    return {
        "caption": caption,
        "caption_han": extract_han(caption),
        "ocr_text": ocr_text,
        "ocr_han": extract_han(ocr_text),
        "similarity": similarity,
        "matched": is_matching(similarity),
    }


def match_post_images(
    client: OpenAI,
    caption: str,
    image_paths: list[str | Path],
    model: str | None = None,
) -> dict:
    """Đánh giá caption với nhiều ảnh mẫu cục bộ."""

    caption_han = extract_han(caption)

    result = {
        "caption": caption,
        "caption_han": caption_han,
        "contains_han": bool(caption_han),
        "image_count": len(image_paths),
        "success_count": 0,
        "error_count": 0,
        "image_results": [],
        "similarity": None,
        "matched": None,
        "status": "pending",
    }

    if not caption_han:
        result["status"] = "skipped"
        return result

    if not image_paths:
        result["status"] = "no_image"
        return result

    scores = []

    for image_path in image_paths:
        try:
            image_result = match_image_caption(
                client=client,
                image_path=image_path,
                caption=caption,
                model=model,
            )

        except (OCRError, OSError, ValueError) as exc:
            result["error_count"] += 1

            result["image_results"].append(
                {
                    "image_path": str(image_path),
                    "status": "error",
                    "ocr_text": None,
                    "similarity": None,
                    "matched": None,
                    "error": str(exc),
                }
            )

            continue

        similarity = image_result["similarity"]

        scores.append(similarity)

        result["success_count"] += 1

        result["image_results"].append(
            {
                "image_path": str(image_path),
                "status": "completed",
                "ocr_text": image_result["ocr_text"],
                "ocr_han": image_result["ocr_han"],
                "similarity": similarity,
                "matched": image_result["matched"],
            }
        )

    if not scores:
        result["status"] = "error"
        return result

    best_similarity = max(scores)

    result["similarity"] = best_similarity

    if result["error_count"]:
        result["status"] = "partial"

        # Điểm cao nhất có thể tăng nếu ảnh lỗi
        # được OCR thành công ở lần xử lý sau.
        result["matched"] = True if is_matching(best_similarity) else None

    else:
        result["status"] = "completed"
        result["matched"] = is_matching(best_similarity)

    return result

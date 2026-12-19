import base64
import tempfile
import unittest

from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from PIL import Image

from matching import (
    OCRError,
    extract_han,
    contains_han,
    calculate_similarity,
    is_matching,
    average_similarity,
    encode_image,
    ocr_image,
    match_image_caption,
)


class TestMatching(unittest.TestCase):
    def test_extract_han(self):
        self.assertEqual(
            extract_han("Hello 春眠不覺曉！123"),
            "春眠不覺曉",
        )

    def test_extract_han_empty(self):
        self.assertEqual(
            extract_han(""),
            "",
        )

    def test_extract_han_without_chinese(self):
        self.assertEqual(
            extract_han("Hello world 123"),
            "",
        )

    def test_contains_han(self):
        self.assertTrue(contains_han("春眠不覺曉"))

    def test_contains_han_false(self):
        self.assertFalse(contains_han("Hello world"))

    def test_exact_matching(self):
        self.assertEqual(
            calculate_similarity(
                "春眠不覺曉",
                "春眠不覺曉",
            ),
            1.0,
        )

    def test_partial_matching(self):
        self.assertAlmostEqual(
            calculate_similarity(
                "春眠不覺曉",
                "春眠不覺晓",
            ),
            0.8,
        )

    def test_matching_with_punctuation(self):
        self.assertEqual(
            calculate_similarity(
                "春眠，不覺曉！",
                "春眠不覺曉",
            ),
            1.0,
        )

    def test_no_matching(self):
        self.assertEqual(
            calculate_similarity(
                "春眠不覺曉",
                "天地玄黃宇",
            ),
            0.0,
        )

    def test_empty_caption(self):
        self.assertEqual(
            calculate_similarity(
                "",
                "春眠不覺曉",
            ),
            0.0,
        )

    def test_empty_ocr(self):
        self.assertEqual(
            calculate_similarity(
                "春眠不覺曉",
                "",
            ),
            0.0,
        )

    def test_matching_above_threshold(self):
        self.assertTrue(is_matching(0.66))

    def test_matching_equal_threshold(self):
        self.assertFalse(is_matching(0.65))

    def test_matching_below_threshold(self):
        self.assertFalse(is_matching(0.64))

    def test_average_similarity(self):
        self.assertAlmostEqual(
            average_similarity([0.8, 0.9, 1.0]),
            0.9,
        )

    def test_average_empty(self):
        self.assertEqual(
            average_similarity([]),
            0.0,
        )


class TestOCR(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)

        self.image_path = Path(self.temp_dir.name) / "sample.jpg"

        Image.new(
            "RGB",
            (32, 32),
            "white",
        ).save(self.image_path)

        self.client = MagicMock()

    def mock_stream(
        self,
        texts,
        finish_reason="stop",
    ):
        chunks = []

        for text in texts:
            chunks.append(
                SimpleNamespace(
                    choices=[
                        SimpleNamespace(
                            delta=SimpleNamespace(content=text),
                            finish_reason=None,
                        )
                    ]
                )
            )

        if finish_reason is not None:
            chunks.append(
                SimpleNamespace(
                    choices=[
                        SimpleNamespace(
                            delta=SimpleNamespace(content=None),
                            finish_reason=finish_reason,
                        )
                    ]
                )
            )

        stream = MagicMock()
        stream.__iter__.return_value = iter(chunks)

        self.client.chat.completions.create.return_value = stream

    def test_encode_image(self):
        result = encode_image(self.image_path)

        prefix, encoded = result.split(",", 1)

        self.assertEqual(
            prefix,
            "data:image/jpeg;base64",
        )

        self.assertEqual(
            base64.b64decode(encoded),
            self.image_path.read_bytes(),
        )

    def test_encode_missing_image(self):
        with self.assertRaises(FileNotFoundError):
            encode_image(Path(self.temp_dir.name) / "missing.jpg")

    def test_encode_invalid_format(self):
        path = Path(self.temp_dir.name) / "sample.txt"
        path.write_text("invalid image")

        with self.assertRaises(ValueError):
            encode_image(path)

    def test_ocr_success(self):
        self.mock_stream(["春眠", "不覺曉"])

        result = ocr_image(
            self.client,
            self.image_path,
            model="test-model",
        )

        self.assertEqual(
            result,
            "春眠不覺曉",
        )

        kwargs = self.client.chat.completions.create.call_args.kwargs

        self.assertTrue(kwargs["stream"])
        self.assertEqual(kwargs["max_tokens"], 1024)
        self.assertFalse(kwargs["extra_body"]["enable_thinking"])

    def test_ocr_empty(self):
        self.mock_stream([])

        result = ocr_image(
            self.client,
            self.image_path,
            model="test-model",
        )

        self.assertEqual(result, "")

    def test_ocr_api_error(self):
        self.client.chat.completions.create.side_effect = TimeoutError("Mock timeout")

        with self.assertRaises(OCRError):
            ocr_image(
                self.client,
                self.image_path,
                model="test-model",
            )

    def test_ocr_truncated(self):
        self.mock_stream(
            ["春眠"],
            finish_reason="length",
        )

        with self.assertRaises(OCRError):
            ocr_image(
                self.client,
                self.image_path,
                model="test-model",
            )

    def test_ocr_incomplete_stream(self):
        self.mock_stream(
            ["春眠"],
            finish_reason=None,
        )

        with self.assertRaises(OCRError):
            ocr_image(
                self.client,
                self.image_path,
                model="test-model",
            )

    @patch(
        "matching.ocr_image",
        return_value="春眠不覺晓",
    )
    def test_match_image_caption(self, mock_ocr):
        result = match_image_caption(
            self.client,
            self.image_path,
            "春眠不覺曉",
            model="test-model",
        )

        self.assertAlmostEqual(
            result["similarity"],
            0.8,
        )

        self.assertTrue(result["matched"])
        mock_ocr.assert_called_once()

    @patch(
        "matching.ocr_image",
        side_effect=OCRError("Mock OCR failure"),
    )
    def test_matching_propagates_ocr_error(
        self,
        mock_ocr,
    ):
        with self.assertRaises(OCRError):
            match_image_caption(
                self.client,
                self.image_path,
                "春眠不覺曉",
                model="test-model",
            )


if __name__ == "__main__":
    unittest.main()

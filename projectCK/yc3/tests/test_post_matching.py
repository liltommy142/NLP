import unittest

from unittest.mock import MagicMock, patch

from matching import (
    OCRError,
    match_post_images,
)


class TestPostMatching(unittest.TestCase):
    def setUp(self):
        self.client = MagicMock()
        self.caption = "春眠不覺曉"

    def make_result(self, similarity):
        return {
            "ocr_text": self.caption,
            "ocr_han": self.caption,
            "similarity": similarity,
            "matched": similarity > 0.65,
        }

    @patch("matching.match_image_caption")
    def test_caption_without_han(self, mock_match):
        result = match_post_images(
            self.client,
            "Hello world",
            ["sample.jpg"],
        )

        self.assertEqual(result["status"], "skipped")
        self.assertFalse(result["contains_han"])
        self.assertIsNone(result["similarity"])
        self.assertIsNone(result["matched"])

        mock_match.assert_not_called()

    @patch("matching.match_image_caption")
    def test_no_image(self, mock_match):
        result = match_post_images(
            self.client,
            self.caption,
            [],
        )

        self.assertEqual(result["status"], "no_image")
        self.assertTrue(result["contains_han"])
        self.assertIsNone(result["similarity"])
        self.assertIsNone(result["matched"])

        mock_match.assert_not_called()

    @patch("matching.match_image_caption")
    def test_single_image(self, mock_match):
        mock_match.return_value = self.make_result(1.0)

        result = match_post_images(
            self.client,
            self.caption,
            ["sample.jpg"],
        )

        self.assertEqual(result["status"], "completed")
        self.assertEqual(result["similarity"], 1.0)
        self.assertEqual(result["success_count"], 1)
        self.assertEqual(result["error_count"], 0)
        self.assertTrue(result["matched"])

        mock_match.assert_called_once()

    @patch("matching.match_image_caption")
    def test_multiple_images(self, mock_match):
        mock_match.side_effect = [
            self.make_result(0.4),
            self.make_result(0.9),
            self.make_result(0.6),
        ]

        result = match_post_images(
            self.client,
            self.caption,
            ["a.jpg", "b.jpg", "c.jpg"],
        )

        self.assertEqual(result["status"], "completed")
        self.assertEqual(result["image_count"], 3)
        self.assertEqual(result["success_count"], 3)
        self.assertEqual(result["error_count"], 0)
        self.assertEqual(result["similarity"], 0.9)
        self.assertTrue(result["matched"])
        self.assertEqual(mock_match.call_count, 3)

    @patch("matching.match_image_caption")
    def test_all_images_below_threshold(self, mock_match):
        mock_match.side_effect = [
            self.make_result(0.4),
            self.make_result(0.6),
        ]

        result = match_post_images(
            self.client,
            self.caption,
            ["a.jpg", "b.jpg"],
        )

        self.assertEqual(result["status"], "completed")
        self.assertEqual(result["similarity"], 0.6)
        self.assertFalse(result["matched"])

    @patch("matching.match_image_caption")
    def test_equal_threshold(self, mock_match):
        mock_match.return_value = self.make_result(0.65)

        result = match_post_images(
            self.client,
            self.caption,
            ["sample.jpg"],
        )

        self.assertEqual(result["similarity"], 0.65)
        self.assertFalse(result["matched"])

    @patch("matching.match_image_caption")
    def test_partial_above_threshold(self, mock_match):
        mock_match.side_effect = [
            self.make_result(0.9),
            OCRError("Mock OCR failure"),
        ]

        result = match_post_images(
            self.client,
            self.caption,
            ["a.jpg", "b.jpg"],
        )

        self.assertEqual(result["status"], "partial")
        self.assertEqual(result["similarity"], 0.9)
        self.assertEqual(result["success_count"], 1)
        self.assertEqual(result["error_count"], 1)
        self.assertTrue(result["matched"])

    @patch("matching.match_image_caption")
    def test_partial_below_threshold(self, mock_match):
        mock_match.side_effect = [
            self.make_result(0.4),
            OCRError("Mock OCR failure"),
        ]

        result = match_post_images(
            self.client,
            self.caption,
            ["a.jpg", "b.jpg"],
        )

        self.assertEqual(result["status"], "partial")
        self.assertEqual(result["similarity"], 0.4)
        self.assertIsNone(result["matched"])

    @patch("matching.match_image_caption")
    def test_all_images_failed(self, mock_match):
        mock_match.side_effect = OCRError("Mock OCR failure")

        result = match_post_images(
            self.client,
            self.caption,
            ["a.jpg", "b.jpg"],
        )

        self.assertEqual(result["status"], "error")
        self.assertEqual(result["success_count"], 0)
        self.assertEqual(result["error_count"], 2)
        self.assertIsNone(result["similarity"])
        self.assertIsNone(result["matched"])

    @patch("matching.match_image_caption")
    def test_zero_similarity(self, mock_match):
        mock_match.return_value = {
            "ocr_text": "",
            "ocr_han": "",
            "similarity": 0.0,
            "matched": False,
        }

        result = match_post_images(
            self.client,
            self.caption,
            ["sample.jpg"],
        )

        self.assertEqual(result["status"], "completed")
        self.assertEqual(result["similarity"], 0.0)
        self.assertFalse(result["matched"])
        self.assertEqual(result["error_count"], 0)

    @patch("matching.match_image_caption")
    def test_missing_image(self, mock_match):
        mock_match.side_effect = FileNotFoundError("missing.jpg")

        result = match_post_images(
            self.client,
            self.caption,
            ["missing.jpg"],
        )

        self.assertEqual(result["status"], "error")
        self.assertEqual(result["error_count"], 1)
        self.assertIsNone(result["similarity"])

        image = result["image_results"][0]

        self.assertEqual(image["status"], "error")
        self.assertEqual(image["image_path"], "missing.jpg")
        self.assertIsNone(image["similarity"])

    @patch("matching.match_image_caption")
    def test_invalid_image_format(self, mock_match):
        mock_match.side_effect = ValueError("Unsupported image format")

        result = match_post_images(
            self.client,
            self.caption,
            ["sample.txt"],
        )

        self.assertEqual(result["status"], "error")
        self.assertEqual(result["error_count"], 1)
        self.assertIsNone(result["matched"])


if __name__ == "__main__":
    unittest.main()

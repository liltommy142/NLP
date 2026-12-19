import unittest

from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import MagicMock, patch

from PIL import Image

from crawler import build_post_record
from matching import OCRError

from main import (
    evaluate_post,
    evaluate_user_posts,
    summarize_user,
)


USER_ID = "1001"
USER_LINK = "https://example.com/user/1001/"
CAPTION = "春眠不覺曉"


class TestEvaluation(unittest.TestCase):
    def setUp(self):
        self.temp_dir = TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)

        self.root = Path(self.temp_dir.name)
        self.client = MagicMock()

        for filename in ("sample.jpg", "sample_02.jpg"):
            Image.new(
                "RGB",
                (100, 100),
                "white",
            ).save(self.root / filename)

    def make_post(
        self,
        post_id="2001",
        caption=CAPTION,
        images=None,
        user_id=USER_ID,
    ):
        if images is None:
            images = ["sample.jpg"]

        return build_post_record(
            user_id=user_id,
            user_link=f"https://example.com/user/{user_id}/",
            post_id=post_id,
            post_link=f"https://example.com/posts/{post_id}/",
            caption=caption,
            images=images,
        )

    def evaluate(self, post):
        return evaluate_post(
            client=self.client,
            post=post,
            base_dir=self.root,
        )

    def evaluate_user(self, posts):
        return evaluate_user_posts(
            client=self.client,
            user_id=USER_ID,
            user_link=USER_LINK,
            posts=posts,
            base_dir=self.root,
        )

    def summarize(self, posts):
        return summarize_user(
            user_id=USER_ID,
            user_link=USER_LINK,
            posts=posts,
        )

    @patch("matching.ocr_image", return_value=CAPTION)
    def test_completed_post(self, mock_ocr):
        result = self.evaluate(self.make_post())

        self.assertEqual(result["status"], "completed")
        self.assertEqual(result["similarity"], 1.0)
        self.assertTrue(result["matched"])
        self.assertEqual(result["ocr_success_count"], 1)

        mock_ocr.assert_called_once()

    @patch("matching.ocr_image", return_value="天地玄黃")
    def test_below_threshold(self, mock_ocr):
        result = self.evaluate(self.make_post())

        self.assertEqual(result["status"], "completed")
        self.assertEqual(result["similarity"], 0.0)
        self.assertFalse(result["matched"])

        mock_ocr.assert_called_once()

    @patch("matching.ocr_image")
    def test_skip_non_han_caption(self, mock_ocr):
        result = self.evaluate(self.make_post(caption="Hello world"))

        self.assertEqual(result["status"], "skipped")

        mock_ocr.assert_not_called()

    @patch("matching.ocr_image")
    def test_no_image(self, mock_ocr):
        result = self.evaluate(self.make_post(images=[]))

        self.assertEqual(result["status"], "no_image")

        mock_ocr.assert_not_called()

    @patch("matching.ocr_image")
    def test_missing_image(self, mock_ocr):
        result = self.evaluate(self.make_post(images=["missing.jpg"]))

        self.assertEqual(result["status"], "error")
        self.assertEqual(result["invalid_image_count"], 1)
        self.assertIsNone(result["similarity"])

        mock_ocr.assert_not_called()

    @patch("matching.ocr_image", return_value=CAPTION)
    def test_partial_preparation_above_threshold(
        self,
        mock_ocr,
    ):
        result = self.evaluate(
            self.make_post(
                images=["sample.jpg", "missing.jpg"],
            )
        )

        self.assertEqual(result["status"], "partial")
        self.assertEqual(result["similarity"], 1.0)
        self.assertTrue(result["matched"])
        self.assertEqual(result["invalid_image_count"], 1)
        self.assertEqual(result["ocr_success_count"], 1)

        mock_ocr.assert_called_once()

    @patch("matching.ocr_image", return_value="天地玄黃")
    def test_partial_preparation_below_threshold(
        self,
        mock_ocr,
    ):
        result = self.evaluate(
            self.make_post(
                images=["sample.jpg", "missing.jpg"],
            )
        )

        self.assertEqual(result["status"], "partial")
        self.assertEqual(result["similarity"], 0.0)
        self.assertIsNone(result["matched"])

        mock_ocr.assert_called_once()

    @patch(
        "matching.ocr_image",
        side_effect=[
            CAPTION,
            OCRError("Mock OCR failure"),
        ],
    )
    def test_partial_ocr(self, mock_ocr):
        result = self.evaluate(
            self.make_post(
                images=["sample.jpg", "sample_02.jpg"],
            )
        )

        self.assertEqual(result["status"], "partial")
        self.assertEqual(result["ocr_success_count"], 1)
        self.assertEqual(result["ocr_error_count"], 1)
        self.assertEqual(result["similarity"], 1.0)

        self.assertEqual(mock_ocr.call_count, 2)

    @patch(
        "matching.ocr_image",
        side_effect=OCRError("Mock OCR failure"),
    )
    def test_all_ocr_failed(self, mock_ocr):
        result = self.evaluate(self.make_post())

        self.assertEqual(result["status"], "error")
        self.assertEqual(result["ocr_error_count"], 1)
        self.assertIsNone(result["similarity"])
        self.assertIsNone(result["matched"])

        mock_ocr.assert_called_once()

    @patch(
        "matching.ocr_image",
        side_effect=OCRError("Mock OCR failure"),
    )
    def test_preparation_and_ocr_failed(self, mock_ocr):
        result = self.evaluate(
            self.make_post(
                images=["sample.jpg", "missing.jpg"],
            )
        )

        self.assertEqual(result["status"], "error")
        self.assertEqual(result["invalid_image_count"], 1)
        self.assertEqual(result["ocr_error_count"], 1)

        mock_ocr.assert_called_once()

    @patch("matching.ocr_image", return_value=CAPTION)
    def test_deduplicate_before_ocr(self, mock_ocr):
        post = self.make_post()

        results = self.evaluate_user(
            [
                post,
                deepcopy(post),
            ]
        )

        self.assertEqual(len(results), 1)

        mock_ocr.assert_called_once()

    @patch("matching.ocr_image", return_value=CAPTION)
    def test_merge_images_before_ocr(self, mock_ocr):
        posts = [
            self.make_post(
                images=["sample.jpg"],
            ),
            self.make_post(
                images=["sample.jpg", "sample_02.jpg"],
            ),
        ]

        results = self.evaluate_user(posts)

        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["valid_image_count"], 2)
        self.assertEqual(results[0]["ocr_success_count"], 2)

        self.assertEqual(mock_ocr.call_count, 2)

    @patch("matching.ocr_image", return_value=CAPTION)
    def test_max_ten_posts(self, mock_ocr):
        posts = [self.make_post(post_id=str(2000 + index)) for index in range(15)]

        results = self.evaluate_user(posts)
        summary = self.summarize(results)

        self.assertEqual(len(results), 15)
        self.assertEqual(mock_ocr.call_count, 10)

        self.assertEqual(
            [post["status"] for post in results[:10]],
            ["completed"] * 10,
        )

        self.assertEqual(
            [post["status"] for post in results[10:]],
            ["not_selected"] * 5,
        )

        self.assertEqual(summary["post_number"], 15)
        self.assertEqual(summary["selected_count"], 10)
        self.assertEqual(summary["evaluated_count"], 10)
        self.assertEqual(summary["percent"], 1.0)

    @patch("matching.ocr_image", return_value=CAPTION)
    def test_non_han_does_not_consume_limit(
        self,
        mock_ocr,
    ):
        posts = [
            self.make_post(
                post_id=str(2000 + index),
                caption="Hello world",
            )
            for index in range(5)
        ]

        posts.extend(
            [
                self.make_post(
                    post_id=str(3000 + index),
                )
                for index in range(12)
            ]
        )

        results = self.evaluate_user(posts)
        summary = self.summarize(results)

        self.assertEqual(len(results), 17)
        self.assertEqual(mock_ocr.call_count, 10)

        self.assertEqual(summary["post_number"], 12)
        self.assertEqual(summary["selected_count"], 10)

    @patch("matching.ocr_image")
    def test_wrong_user_before_ocr(self, mock_ocr):
        posts = [
            self.make_post(),
            self.make_post(
                post_id="2002",
                user_id="9999",
            ),
        ]

        with self.assertRaises(ValueError):
            self.evaluate_user(posts)

        mock_ocr.assert_not_called()

    @patch("matching.ocr_image")
    def test_conflicting_caption_before_ocr(
        self,
        mock_ocr,
    ):
        posts = [
            self.make_post(),
            self.make_post(caption="花落知多少"),
        ]

        with self.assertRaises(ValueError):
            self.evaluate_user(posts)

        mock_ocr.assert_not_called()

    @patch("matching.ocr_image", return_value=CAPTION)
    def test_incomplete_user_summary(self, mock_ocr):
        posts = [
            self.make_post(),
            self.make_post(
                post_id="2002",
                images=["missing.jpg"],
            ),
        ]

        results = self.evaluate_user(posts)
        summary = self.summarize(results)

        self.assertEqual(summary["post_number"], 2)
        self.assertEqual(summary["evaluated_count"], 1)
        self.assertEqual(summary["incomplete_count"], 1)
        self.assertEqual(summary["status"], "incomplete")
        self.assertIsNone(summary["percent"])

        mock_ocr.assert_called_once()

    @patch("matching.ocr_image", return_value=CAPTION)
    def test_partial_user_summary(self, mock_ocr):
        posts = [
            self.make_post(
                images=["sample.jpg", "missing.jpg"],
            ),
        ]

        results = self.evaluate_user(posts)
        summary = self.summarize(results)

        self.assertEqual(summary["status"], "incomplete")
        self.assertEqual(summary["evaluated_count"], 0)
        self.assertEqual(summary["incomplete_count"], 1)
        self.assertIsNone(summary["percent"])

    @patch("matching.ocr_image", return_value=CAPTION)
    def test_does_not_modify_input(self, mock_ocr):
        posts = [self.make_post()]
        original = deepcopy(posts)

        self.evaluate_user(posts)

        self.assertEqual(posts, original)

    @patch("matching.ocr_image")
    def test_empty_posts(self, mock_ocr):
        results = self.evaluate_user([])
        summary = self.summarize(results)

        self.assertEqual(results, [])
        self.assertEqual(summary["post_number"], 0)
        self.assertEqual(summary["status"], "no_han_posts")

        mock_ocr.assert_not_called()


if __name__ == "__main__":
    unittest.main()

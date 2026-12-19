import json
import unittest

from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import MagicMock, patch

from PIL import Image

from crawler import build_post_record

from main import (
    run_pipeline,
    summarize_user,
    export_jsonl,
)


CAPTION = "春眠不覺曉"


class TestPipeline(unittest.TestCase):
    def setUp(self):
        self.temp_dir = TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)

        self.root = Path(self.temp_dir.name)
        self.output = self.root / "result.jsonl"
        self.client = MagicMock()

        Image.new(
            "RGB",
            (100, 100),
            "white",
        ).save(self.root / "sample.jpg")

    def make_user(
        self,
        user_id="1001",
        caption=CAPTION,
        images=None,
        post_id=None,
    ):
        if images is None:
            images = ["sample.jpg"]

        if post_id is None:
            post_id = str(int(user_id) + 1000)

        user_link = f"https://example.com/user/{user_id}/"

        post = build_post_record(
            user_id=user_id,
            user_link=user_link,
            post_id=post_id,
            post_link=(f"https://example.com/posts/{post_id}/"),
            caption=caption,
            images=images,
        )

        return {
            "user_id": user_id,
            "user_link": user_link,
            "posts": [post],
        }

    def run_users(self, users):
        return run_pipeline(
            client=self.client,
            users=users,
            base_dir=self.root,
            output_path=self.output,
        )

    def read_output(self):
        return [
            json.loads(line)
            for line in self.output.read_text(encoding="utf-8").splitlines()
        ]

    @patch("matching.ocr_image", return_value=CAPTION)
    def test_single_user(self, mock_ocr):
        result = self.run_users(
            [
                self.make_user(),
            ]
        )

        self.assertEqual(result["total_users"], 1)
        self.assertEqual(result["matched_users"], 1)
        self.assertEqual(result["exported_users"], 1)

        self.assertEqual(
            self.read_output(),
            [
                {
                    "user_link": ("https://example.com/user/1001/"),
                    "post_number": 1,
                    "percent": 1.0,
                }
            ],
        )

        mock_ocr.assert_called_once()

    @patch("matching.ocr_image", return_value=CAPTION)
    def test_multiple_users(self, mock_ocr):
        users = [
            self.make_user("1001"),
            self.make_user("1002"),
            self.make_user("1003"),
        ]

        result = self.run_users(users)

        self.assertEqual(result["total_users"], 3)
        self.assertEqual(result["matched_users"], 3)
        self.assertEqual(result["exported_users"], 3)
        self.assertEqual(len(self.read_output()), 3)
        self.assertEqual(mock_ocr.call_count, 3)

    @patch("matching.ocr_image", return_value=CAPTION)
    def test_mixed_users(self, mock_ocr):
        users = [
            self.make_user("1001"),
            self.make_user(
                "1002",
                caption="天地玄黃",
            ),
            self.make_user(
                "1003",
                images=["missing.jpg"],
            ),
            self.make_user(
                "1004",
                caption="Hello world",
            ),
        ]

        result = self.run_users(users)

        self.assertEqual(result["total_users"], 4)
        self.assertEqual(result["completed_users"], 2)
        self.assertEqual(result["matched_users"], 1)
        self.assertEqual(result["unmatched_users"], 1)
        self.assertEqual(result["incomplete_users"], 1)
        self.assertEqual(result["no_han_users"], 1)
        self.assertEqual(result["exported_users"], 1)
        self.assertEqual(mock_ocr.call_count, 2)

    @patch("matching.ocr_image", return_value=CAPTION)
    def test_duplicate_users(self, mock_ocr):
        user = self.make_user()

        result = self.run_users(
            [
                user,
                deepcopy(user),
            ]
        )

        self.assertEqual(result["total_users"], 1)
        self.assertEqual(result["exported_users"], 1)

        mock_ocr.assert_called_once()

    @patch("matching.ocr_image", return_value=CAPTION)
    def test_merge_user_posts(self, mock_ocr):
        users = [
            self.make_user(post_id="2001"),
            self.make_user(post_id="2002"),
        ]

        result = self.run_users(users)

        self.assertEqual(result["total_users"], 1)
        self.assertEqual(result["exported_users"], 1)

        self.assertEqual(
            self.read_output()[0]["post_number"],
            2,
        )

        self.assertEqual(mock_ocr.call_count, 2)

    @patch("matching.ocr_image")
    def test_conflicting_user_links(self, mock_ocr):
        first = self.make_user()
        second = deepcopy(first)

        second["user_link"] = "https://example.com/user/9999/"

        with self.assertRaises(ValueError):
            self.run_users([first, second])

        mock_ocr.assert_not_called()

    @patch("matching.ocr_image")
    def test_wrong_post_owner(self, mock_ocr):
        user = self.make_user()

        user["posts"][0]["user_id"] = "9999"

        with self.assertRaises(ValueError):
            self.run_users([user])

        mock_ocr.assert_not_called()

    @patch("matching.ocr_image")
    def test_conflicting_posts(self, mock_ocr):
        users = [
            self.make_user(),
            self.make_user(
                caption="花落知多少",
            ),
        ]

        with self.assertRaises(ValueError):
            self.run_users(users)

        mock_ocr.assert_not_called()

    @patch("matching.ocr_image")
    def test_empty_users(self, mock_ocr):
        result = self.run_users([])

        self.assertEqual(result["total_users"], 0)
        self.assertEqual(result["exported_users"], 0)
        self.assertEqual(self.read_output(), [])

        mock_ocr.assert_not_called()

    @patch("matching.ocr_image")
    def test_invalid_input(self, mock_ocr):
        for users in (None, {}, "invalid", 123):
            with self.subTest(users=users):
                with self.assertRaises(ValueError):
                    self.run_users(users)

        mock_ocr.assert_not_called()

    @patch("matching.ocr_image")
    def test_invalid_user_record(self, mock_ocr):
        with self.assertRaises(ValueError):
            self.run_users(["invalid"])

        mock_ocr.assert_not_called()

    @patch("matching.ocr_image")
    def test_invalid_posts(self, mock_ocr):
        user = self.make_user()
        user["posts"] = None

        with self.assertRaises(ValueError):
            self.run_users([user])

        mock_ocr.assert_not_called()

    @patch("matching.ocr_image", return_value=CAPTION)
    def test_does_not_modify_input(self, mock_ocr):
        users = [self.make_user()]
        original = deepcopy(users)

        self.run_users(users)

        self.assertEqual(users, original)

    @patch("matching.ocr_image")
    def test_preserve_output_on_validation_error(
        self,
        mock_ocr,
    ):
        self.output.write_text(
            "previous result\n",
            encoding="utf-8",
        )

        valid = self.make_user("1001")
        invalid = self.make_user("1002")
        invalid["posts"] = None

        with self.assertRaises(ValueError):
            self.run_users([valid, invalid])

        self.assertEqual(
            self.output.read_text(encoding="utf-8"),
            "previous result\n",
        )

        mock_ocr.assert_not_called()

    def test_decimal_threshold(self):
        user = self.make_user()

        scores = [0.6, 0.7, 0.65]

        posts = [
            {
                **user["posts"][0],
                "post_id": str(2000 + index),
                "similarity": score,
                "status": "completed",
            }
            for index, score in enumerate(scores)
        ]

        summary = summarize_user(
            user_id=user["user_id"],
            user_link=user["user_link"],
            posts=posts,
        )

        self.assertEqual(summary["percent"], 0.65)
        self.assertFalse(summary["matched"])

    def test_decimal_above_threshold(self):
        user = self.make_user()

        scores = [0.6, 0.7, 0.650001]

        posts = [
            {
                **user["posts"][0],
                "post_id": str(2000 + index),
                "similarity": score,
                "status": "completed",
            }
            for index, score in enumerate(scores)
        ]

        summary = summarize_user(
            user_id=user["user_id"],
            user_link=user["user_link"],
            posts=posts,
        )

        self.assertGreater(summary["percent"], 0.65)
        self.assertTrue(summary["matched"])

    def test_export_conflict_across_threshold(self):
        first = {
            "user_id": "1001",
            "user_link": ("https://example.com/user/1001/"),
            "post_number": 5,
            "percent": 0.8,
            "status": "completed",
        }

        second = {
            **first,
            "percent": 0.4,
        }

        with self.assertRaises(ValueError):
            export_jsonl(
                summaries=[first, second],
                output_path=self.output,
            )

    def test_export_conflicting_status(self):
        first = {
            "user_id": "1001",
            "user_link": ("https://example.com/user/1001/"),
            "post_number": 5,
            "percent": 0.8,
            "status": "completed",
        }

        second = {
            **first,
            "percent": None,
            "status": "incomplete",
        }

        with self.assertRaises(ValueError):
            export_jsonl(
                summaries=[first, second],
                output_path=self.output,
            )


if __name__ == "__main__":
    unittest.main()

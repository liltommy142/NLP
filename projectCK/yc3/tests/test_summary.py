import unittest

from main import summarize_user


class TestUserSummary(unittest.TestCase):
    def setUp(self):
        self.user_id = "123456"
        self.user_link = "https://example.com/user/123456/"

    def make_post(
        self,
        post_id,
        similarity=None,
        caption="春眠不覺曉",
        status="completed",
    ):
        return {
            "user_id": self.user_id,
            "post_id": str(post_id),
            "caption": caption,
            "similarity": similarity,
            "status": status,
        }

    def summarize(self, posts):
        return summarize_user(
            user_id=self.user_id,
            user_link=self.user_link,
            posts=posts,
        )

    def test_average_matching_pass(self):
        posts = [
            self.make_post(1, 0.95),
            self.make_post(2, 0.8),
            self.make_post(3, 0.45),
            self.make_post(4, 0.9),
            self.make_post(5, 0.7),
        ]

        result = self.summarize(posts)

        self.assertEqual(result["post_number"], 5)
        self.assertEqual(result["evaluated_count"], 5)
        self.assertEqual(result["matched_count"], 4)
        self.assertAlmostEqual(result["percent"], 0.76)
        self.assertTrue(result["matched"])
        self.assertEqual(result["status"], "completed")

    def test_average_matching_fail(self):
        posts = [
            self.make_post(1, 0.9),
            self.make_post(2, 0.3),
        ]

        result = self.summarize(posts)

        self.assertAlmostEqual(result["percent"], 0.6)
        self.assertFalse(result["matched"])

    def test_equal_threshold(self):
        result = self.summarize(
            [
                self.make_post(1, 0.65),
            ]
        )

        self.assertEqual(result["percent"], 0.65)
        self.assertFalse(result["matched"])

    def test_duplicate_posts(self):
        posts = [
            self.make_post(1, 0.8),
            self.make_post(1, 0.8),
            self.make_post(2, 1.0),
        ]

        result = self.summarize(posts)

        self.assertEqual(result["post_number"], 2)
        self.assertEqual(result["evaluated_count"], 2)
        self.assertAlmostEqual(result["percent"], 0.9)

    def test_caption_without_han(self):
        posts = [
            self.make_post(1, 0.8),
            self.make_post(
                2,
                caption="Hello world",
                status="skipped",
            ),
        ]

        result = self.summarize(posts)

        self.assertEqual(result["post_number"], 1)
        self.assertEqual(result["percent"], 0.8)

    def test_empty_posts(self):
        result = self.summarize([])

        self.assertEqual(result["post_number"], 0)
        self.assertEqual(result["status"], "no_han_posts")
        self.assertIsNone(result["percent"])
        self.assertIsNone(result["matched"])

    def test_top_ten_can_include_later_posts(self):
        posts = [self.make_post(index, 0.5) for index in range(1, 11)]
        posts.extend([self.make_post(11, 1.0), self.make_post(12, 0.9)])

        result = self.summarize(posts)

        self.assertEqual(result["post_number"], 12)
        self.assertEqual(result["selected_count"], 10)
        self.assertEqual(result["evaluated_count"], 12)
        self.assertAlmostEqual(result["percent"], 0.59)

    def test_incomplete_ocr(self):
        posts = [
            self.make_post(1, 0.9),
            self.make_post(2, status="error"),
        ]

        result = self.summarize(posts)

        self.assertEqual(result["post_number"], 2)
        self.assertEqual(result["evaluated_count"], 1)
        self.assertEqual(result["incomplete_count"], 1)
        self.assertEqual(result["status"], "incomplete")
        self.assertIsNone(result["percent"])
        self.assertIsNone(result["matched"])

    def test_partial_ocr(self):
        posts = [
            self.make_post(1, 0.9),
            self.make_post(2, 1.0, status="partial"),
        ]

        result = self.summarize(posts)

        self.assertEqual(result["status"], "incomplete")
        self.assertIsNone(result["percent"])

    def test_post_without_image_still_counts(self):
        no_image = self.make_post(1, status="no_image")
        result = self.summarize([no_image, self.make_post(2, 0.8)])
        self.assertEqual(result["post_number"], 2)
        self.assertEqual(result["selected_count"], 1)
        self.assertEqual(result["percent"], 0.8)
        self.assertEqual(self.summarize([no_image])["status"], "no_scorable_posts")

    def test_prefer_completed_duplicate(self):
        posts = [
            self.make_post(1, status="error"),
            self.make_post(1, 0.9),
        ]

        result = self.summarize(posts)

        self.assertEqual(result["post_number"], 1)
        self.assertEqual(result["evaluated_count"], 1)
        self.assertEqual(result["percent"], 0.9)
        self.assertEqual(result["status"], "completed")

    def test_wrong_user(self):
        post = self.make_post(1, 0.9)
        post["user_id"] = "999999"

        with self.assertRaises(ValueError):
            self.summarize([post])

    def test_missing_post_id(self):
        post = self.make_post(1, 0.9)
        del post["post_id"]

        with self.assertRaises(ValueError):
            self.summarize([post])

    def test_invalid_similarity(self):
        invalid_scores = [
            -0.1,
            1.1,
            None,
            True,
            "0.8",
            float("nan"),
            float("inf"),
        ]

        for score in invalid_scores:
            with self.subTest(score=score):
                with self.assertRaises(ValueError):
                    self.summarize(
                        [
                            self.make_post(1, score),
                        ]
                    )

    def test_zero_similarity(self):
        result = self.summarize(
            [
                self.make_post(1, 0.0),
            ]
        )

        self.assertEqual(result["percent"], 0.0)
        self.assertFalse(result["matched"])
        self.assertEqual(result["status"], "completed")

    def test_conflicting_duplicate_scores(self):
        posts = [
            self.make_post(1, 0.8),
            self.make_post(1, 0.9),
        ]

        with self.assertRaises(ValueError):
            self.summarize(posts)


if __name__ == "__main__":
    unittest.main()

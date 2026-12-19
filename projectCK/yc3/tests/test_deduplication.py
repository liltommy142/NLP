import unittest

from copy import deepcopy

from crawler import (
    build_post_record,
    deduplicate_posts,
)


class TestDeduplication(unittest.TestCase):
    def make_post(
        self,
        post_id="2001",
        user_id="1001",
        caption="春眠不覺曉",
        images=None,
    ):
        if images is None:
            images = ["data/sample_01.jpg"]

        return build_post_record(
            user_id=user_id,
            user_link=(f"https://example.com/user/{user_id}/"),
            post_id=post_id,
            post_link=(f"https://example.com/posts/{post_id}/"),
            caption=caption,
            images=images,
        )

    def test_empty_posts(self):
        self.assertEqual(
            deduplicate_posts([]),
            [],
        )

    def test_single_post(self):
        post = self.make_post()

        self.assertEqual(
            deduplicate_posts([post]),
            [post],
        )

    def test_duplicate_posts(self):
        post = self.make_post()

        results = deduplicate_posts(
            [
                post,
                deepcopy(post),
            ]
        )

        self.assertEqual(len(results), 1)

    def test_distinct_posts_same_caption(self):
        posts = [
            self.make_post("2001"),
            self.make_post("2002"),
        ]

        results = deduplicate_posts(posts)

        self.assertEqual(len(results), 2)

    def test_merge_images(self):
        posts = [
            self.make_post(
                images=["data/sample_01.jpg"],
            ),
            self.make_post(
                images=[
                    "data/sample_01.jpg",
                    "data/sample_02.jpg",
                ],
            ),
        ]

        results = deduplicate_posts(posts)

        self.assertEqual(len(results), 1)

        self.assertEqual(
            results[0]["images"],
            [
                "data/sample_01.jpg",
                "data/sample_02.jpg",
            ],
        )

    def test_recover_missing_images(self):
        posts = [
            self.make_post(images=[]),
            self.make_post(
                images=["data/sample_01.jpg"],
            ),
        ]

        results = deduplicate_posts(posts)

        self.assertEqual(len(results), 1)

        self.assertEqual(
            results[0]["status"],
            "pending",
        )

    def test_conflicting_caption(self):
        posts = [
            self.make_post(
                caption="春眠不覺曉",
            ),
            self.make_post(
                caption="花落知多少",
            ),
        ]

        with self.assertRaises(ValueError):
            deduplicate_posts(posts)

    def test_conflicting_user(self):
        posts = [
            self.make_post(user_id="1001"),
            self.make_post(user_id="1002"),
        ]

        with self.assertRaises(ValueError):
            deduplicate_posts(posts)

    def test_missing_post_id(self):
        post = self.make_post()

        del post["post_id"]

        with self.assertRaises(ValueError):
            deduplicate_posts([post])

    def test_preserve_order(self):
        posts = [
            self.make_post("2003"),
            self.make_post("2001"),
            self.make_post("2003"),
            self.make_post("2002"),
        ]

        results = deduplicate_posts(posts)

        self.assertEqual(
            [post["post_id"] for post in results],
            ["2003", "2001", "2002"],
        )

    def test_does_not_modify_input(self):
        posts = [
            self.make_post(
                images=["data/sample_01.jpg"],
            ),
            self.make_post(
                images=["data/sample_02.jpg"],
            ),
        ]

        original = deepcopy(posts)

        deduplicate_posts(posts)

        self.assertEqual(posts, original)

    def test_reject_completed_post(self):
        post = self.make_post()

        post["status"] = "completed"
        post["similarity"] = 0.9
        post["matched"] = True

        with self.assertRaises(ValueError):
            deduplicate_posts([post])


if __name__ == "__main__":
    unittest.main()

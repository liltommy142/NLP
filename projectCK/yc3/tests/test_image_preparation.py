import unittest

from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory

from PIL import Image

from crawler import (
    build_post_record,
    prepare_post_images,
)


class TestImagePreparation(unittest.TestCase):
    def setUp(self):
        self.temp_dir = TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)

        self.root = Path(self.temp_dir.name)

        self.image_path = self.root / "sample.jpg"

        Image.new(
            "RGB",
            (100, 100),
            "white",
        ).save(self.image_path)

    def make_post(
        self,
        images=None,
        caption="春眠不覺曉",
    ):
        if images is None:
            images = ["sample.jpg"]

        return build_post_record(
            user_id="1001",
            user_link="https://example.com/user/1001/",
            post_id="2001",
            post_link="https://example.com/posts/2001/",
            caption=caption,
            images=images,
        )

    def prepare(self, post):
        return prepare_post_images(
            post=post,
            base_dir=self.root,
        )

    def test_valid_image(self):
        result = self.prepare(self.make_post())

        self.assertEqual(result["status"], "pending")
        self.assertEqual(result["valid_image_count"], 1)
        self.assertEqual(result["invalid_image_count"], 0)

    def test_absolute_path(self):
        result = self.prepare(
            self.make_post(
                images=[str(self.image_path)],
            )
        )

        self.assertEqual(
            result["images"],
            [str(self.image_path.resolve())],
        )

    def test_duplicate_images(self):
        result = self.prepare(
            self.make_post(
                images=[
                    "sample.jpg",
                    str(self.image_path),
                ],
            )
        )

        self.assertEqual(result["valid_image_count"], 1)
        self.assertEqual(result["invalid_image_count"], 0)

    def test_missing_image(self):
        result = self.prepare(self.make_post(images=["missing.jpg"]))

        self.assertEqual(result["status"], "error")
        self.assertEqual(result["valid_image_count"], 0)
        self.assertEqual(result["invalid_image_count"], 1)

    def test_partial_images(self):
        result = self.prepare(
            self.make_post(
                images=["sample.jpg", "missing.jpg"],
            )
        )

        self.assertEqual(result["status"], "partial")
        self.assertEqual(result["valid_image_count"], 1)
        self.assertEqual(result["invalid_image_count"], 1)
        self.assertIsNone(result["similarity"])

    def test_empty_image(self):
        path = self.root / "empty.jpg"
        path.touch()

        result = self.prepare(self.make_post(images=["empty.jpg"]))

        self.assertEqual(result["status"], "error")
        self.assertEqual(result["invalid_image_count"], 1)

    def test_corrupted_image(self):
        path = self.root / "corrupted.jpg"
        path.write_bytes(b"invalid image content")

        result = self.prepare(self.make_post(images=["corrupted.jpg"]))

        self.assertEqual(result["status"], "error")
        self.assertEqual(result["invalid_image_count"], 1)

    def test_unsupported_format(self):
        path = self.root / "sample.gif"

        Image.new(
            "RGB",
            (100, 100),
        ).save(path)

        result = self.prepare(self.make_post(images=["sample.gif"]))

        self.assertEqual(result["status"], "error")

    def test_mismatched_extension(self):
        path = self.root / "fake.jpg"

        Image.new(
            "RGB",
            (100, 100),
        ).save(path, format="PNG")

        result = self.prepare(self.make_post(images=["fake.jpg"]))

        self.assertEqual(result["status"], "error")

    def test_supported_formats(self):
        for extension in ("png", "webp", "jpeg"):
            with self.subTest(extension=extension):
                filename = f"sample.{extension}"

                Image.new(
                    "RGB",
                    (100, 100),
                ).save(self.root / filename)

                result = self.prepare(self.make_post(images=[filename]))

                self.assertEqual(
                    result["status"],
                    "pending",
                )

    def test_external_path(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "external.jpg"

            Image.new(
                "RGB",
                (100, 100),
            ).save(path)

            result = self.prepare(self.make_post(images=[str(path)]))

            self.assertEqual(result["status"], "error")
            self.assertEqual(
                result["invalid_image_count"],
                1,
            )

    def test_remote_image(self):
        result = self.prepare(
            self.make_post(
                images=["https://example.com/image.jpg"],
            )
        )

        self.assertEqual(result["status"], "error")
        self.assertEqual(result["invalid_image_count"], 1)

    def test_no_images(self):
        result = self.prepare(self.make_post(images=[]))

        self.assertEqual(result["status"], "no_image")
        self.assertEqual(result["valid_image_count"], 0)
        self.assertEqual(result["invalid_image_count"], 0)

    def test_caption_without_han(self):
        result = self.prepare(self.make_post(caption="Hello world"))

        self.assertEqual(result["status"], "skipped")

    def test_preserve_identifiers(self):
        post = self.make_post()
        result = self.prepare(post)

        for field in (
            "user_id",
            "user_link",
            "post_id",
            "post_link",
            "caption",
            "contains_han",
        ):
            self.assertEqual(
                result[field],
                post[field],
            )

    def test_does_not_modify_input(self):
        post = self.make_post(
            images=["sample.jpg", "missing.jpg"],
        )

        original = deepcopy(post)

        self.prepare(post)

        self.assertEqual(post, original)


if __name__ == "__main__":
    unittest.main()

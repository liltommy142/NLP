import unittest

from pathlib import Path

from playwright.async_api import async_playwright

from crawler import extract_sample_posts


FIXTURE = Path(__file__).resolve().parent / "fixtures" / "post.html"

USER_ID = "1001"
USER_LINK = "https://example.com/user/1001/"


class TestPostExtraction(unittest.IsolatedAsyncioTestCase):
    async def test_extract_sample_posts(self):
        async with async_playwright() as playwright:
            browser = await playwright.chromium.launch()

            try:
                page = await browser.new_page()

                await page.set_content(FIXTURE.read_text(encoding="utf-8"))

                records = await extract_sample_posts(
                    page=page,
                    user_id=USER_ID,
                    user_link=USER_LINK,
                )

            finally:
                await browser.close()

        self.assertEqual(len(records), 5)

        self.assertEqual(
            [record["post_id"] for record in records],
            ["2001", "2002", "2003", "2004", "2005"],
        )

        self.assertEqual(
            [record["caption"] for record in records],
            [
                "春眠不覺曉",
                "花落知多少",
                "Hello world",
                "",
                "明月幾時有",
            ],
        )

        self.assertEqual(
            [record["status"] for record in records],
            [
                "pending",
                "pending",
                "skipped",
                "skipped",
                "no_image",
            ],
        )

        self.assertEqual(
            [len(record["images"]) for record in records],
            [1, 2, 0, 1, 0],
        )

        han_posts = [record for record in records if record["contains_han"]]

        self.assertEqual(len(han_posts), 3)

        for record in records:
            self.assertEqual(
                record["user_id"],
                USER_ID,
            )

            self.assertEqual(
                record["user_link"],
                USER_LINK,
            )

            self.assertEqual(
                record["post_link"],
                f"https://example.com/posts/{record['post_id']}/",
            )

            self.assertIsNone(record["similarity"])
            self.assertIsNone(record["matched"])


if __name__ == "__main__":
    unittest.main()

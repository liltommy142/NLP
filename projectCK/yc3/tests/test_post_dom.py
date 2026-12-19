import unittest
from pathlib import Path

from playwright.async_api import async_playwright

from crawler import (
    inspect_post_containers,
    is_post_candidate,
)


FIXTURE = Path(__file__).resolve().parent / "fixtures" / "post.html"


class TestPostDOM(unittest.IsolatedAsyncioTestCase):
    async def test_post_structure(self):
        async with async_playwright() as playwright:
            browser = await playwright.chromium.launch()

            try:
                page = await browser.new_page()

                await page.set_content(FIXTURE.read_text(encoding="utf-8"))

                results = await inspect_post_containers(page)

                expected = [
                    (0, 0, 0),
                    (1, 1, 0),
                    (1, 2, 0),
                    (1, 0, 0),
                    (0, 1, 0),
                    (0, 0, 0),
                    (1, 0, 0),
                ]

                actual = [
                    (
                        item["captions"],
                        item["images"],
                        item["nested"],
                    )
                    for item in results
                ]

                self.assertEqual(len(results), 7)
                self.assertEqual(actual, expected)

            finally:
                await browser.close()

    def test_post_candidate(self):
        cases = [
            (0, 0, 0, False),
            (1, 1, 0, True),
            (1, 2, 0, True),
            (1, 0, 0, False),
            (0, 1, 0, False),
            (2, 2, 0, False),
            (1, 1, 1, False),
        ]

        for captions, images, nested, expected in cases:
            with self.subTest(
                captions=captions,
                images=images,
                nested=nested,
            ):
                item = {
                    "captions": captions,
                    "images": images,
                    "nested": nested,
                }

                self.assertEqual(
                    is_post_candidate(item),
                    expected,
                )

    async def test_fixture_post_links(self):
        async with async_playwright() as playwright:
            browser = await playwright.chromium.launch()

            try:
                page = await browser.new_page()

                await page.set_content(FIXTURE.read_text(encoding="utf-8"))

                links = page.locator('[data-virtualized] a[href*="/posts/"]')

                self.assertEqual(await links.count(), 5)

                actual = [
                    await links.nth(index).get_attribute("href")
                    for index in range(await links.count())
                ]

                expected = [
                    f"https://example.com/posts/{post_id}/"
                    for post_id in range(2001, 2006)
                ]

                self.assertEqual(actual, expected)

            finally:
                await browser.close()

    async def test_fixture_image_sources(self):
        async with async_playwright() as playwright:
            browser = await playwright.chromium.launch()

            try:
                page = await browser.new_page()

                await page.set_content(FIXTURE.read_text(encoding="utf-8"))

                images = page.locator('img[data-imgperflogname="feedImage"]')

                self.assertEqual(await images.count(), 4)

                actual = [
                    await images.nth(index).get_attribute("src")
                    for index in range(await images.count())
                ]

                expected = [f"images/sample_{index:02d}.jpg" for index in range(1, 5)]

                self.assertEqual(actual, expected)

            finally:
                await browser.close()


if __name__ == "__main__":
    unittest.main()

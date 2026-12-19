import unittest

from crawler import normalize_post_link


GROUP_URL = "https://www.facebook.com/groups/123456/"

EXPECTED = "https://www.facebook.com/groups/123456/posts/987654/"


class TestPostLinks(unittest.TestCase):
    def test_absolute_url(self):
        self.assertEqual(
            normalize_post_link(EXPECTED, GROUP_URL),
            EXPECTED,
        )

    def test_relative_url(self):
        self.assertEqual(
            normalize_post_link(
                "/groups/123456/posts/987654/",
                GROUP_URL,
            ),
            EXPECTED,
        )

    def test_tracking_parameters(self):
        self.assertEqual(
            normalize_post_link(
                EXPECTED + "?ref=share&tracking=sample",
                GROUP_URL,
            ),
            EXPECTED,
        )

    def test_missing_trailing_slash(self):
        self.assertEqual(
            normalize_post_link(
                EXPECTED.rstrip("/"),
                GROUP_URL,
            ),
            EXPECTED,
        )

    def test_permalink(self):
        self.assertEqual(
            normalize_post_link(
                "/groups/123456/permalink/987654/",
                GROUP_URL,
            ),
            EXPECTED,
        )

    def test_wrong_group(self):
        self.assertIsNone(
            normalize_post_link(
                "/groups/999999/posts/987654/",
                GROUP_URL,
            )
        )

    def test_external_domain(self):
        self.assertIsNone(
            normalize_post_link(
                "https://example.com/groups/123456/posts/987654/",
                GROUP_URL,
            )
        )

    def test_share_link(self):
        self.assertIsNone(
            normalize_post_link(
                "/share/p/sample/",
                GROUP_URL,
            )
        )

    def test_invalid_post_id(self):
        self.assertIsNone(
            normalize_post_link(
                "/groups/123456/posts/invalid/",
                GROUP_URL,
            )
        )

    def test_empty_url(self):
        self.assertIsNone(normalize_post_link("", GROUP_URL))

    def test_duplicate_post_links(self):
        links = [
            EXPECTED,
            EXPECTED.rstrip("/"),
            EXPECTED + "?ref=share",
            "/groups/123456/posts/987654/",
            "/groups/123456/permalink/987654/",
        ]

        normalized = {normalize_post_link(link, GROUP_URL) for link in links}

        self.assertEqual(normalized, {EXPECTED})

    def test_distinct_post_links(self):
        links = [
            "/groups/123456/posts/987654/",
            "/groups/123456/posts/987655/",
        ]

        normalized = {normalize_post_link(link, GROUP_URL) for link in links}

        self.assertEqual(len(normalized), 2)


if __name__ == "__main__":
    unittest.main()

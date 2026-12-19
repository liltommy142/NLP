import unittest

from crawler import normalize_member_link


GROUP_URL = "https://www.facebook.com/groups/1792625541124212/"

EXPECTED = GROUP_URL + "user/123456789/"


class TestMemberLinks(unittest.TestCase):
    def test_relative_url(self):
        href = "/groups/1792625541124212/user/123456789/"

        self.assertEqual(
            normalize_member_link(href, GROUP_URL),
            EXPECTED,
        )

    def test_absolute_url(self):
        self.assertEqual(
            normalize_member_link(EXPECTED, GROUP_URL),
            EXPECTED,
        )

    def test_query_parameters(self):
        href = EXPECTED + "?ref=group"

        self.assertEqual(
            normalize_member_link(href, GROUP_URL),
            EXPECTED,
        )

    def test_missing_trailing_slash(self):
        href = EXPECTED.rstrip("/")

        self.assertEqual(
            normalize_member_link(href, GROUP_URL),
            EXPECTED,
        )

    def test_wrong_group(self):
        href = "/groups/999999/user/123456789/"

        self.assertIsNone(normalize_member_link(href, GROUP_URL))

    def test_personal_profile(self):
        self.assertIsNone(
            normalize_member_link(
                "/profile.php?id=123456789",
                GROUP_URL,
            )
        )

    def test_external_domain(self):
        self.assertIsNone(
            normalize_member_link(
                "https://example.com/user/123456789/",
                GROUP_URL,
            )
        )

    def test_empty_url(self):
        self.assertIsNone(normalize_member_link("", GROUP_URL))

    def test_duplicate_links(self):
        links = [
            EXPECTED,
            EXPECTED + "?ref=group",
            EXPECTED.rstrip("/"),
        ]

        unique = {normalize_member_link(link, GROUP_URL) for link in links}

        self.assertEqual(unique, {EXPECTED})


if __name__ == "__main__":
    unittest.main()

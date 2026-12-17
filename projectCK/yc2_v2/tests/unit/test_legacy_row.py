import base64
import unittest

from yc2_v2.legacy_row import normalize_legacy
from yc2_v2.models import Post


GROUP = "123"
URL = "https://www.facebook.com/groups/123/posts/456/"
ROW = {"url": URL, "caption": "書法同好", "author": "Author", "date": "2024/02/29"}


class LegacyRowTests(unittest.TestCase):
    def assert_invalid(self, row, reason):
        with self.assertRaises(ValueError) as caught:
            normalize_legacy(row, GROUP)
        self.assertEqual(caught.exception.args, (reason,))

    def test_canonical_post_ignores_photo_claims_and_tracking_parameters(self):
        row = ROW | {
            "group_id": 123, "post_id": 456, "id": "456", "date": "2024-02-29",
            "url": "https://m.facebook.com/groups/123/permalink/456?post_id=999#tracking",
            "post_url": URL, "author": "  Author  ", "caption": " 書法同好\n",
            "photo_width": 900, "photo_format": "jpg", "verified": True, "has_image": True,
        }
        post, reason = normalize_legacy(row, GROUP)
        self.assertEqual(post, Post("456", URL, " 書法同好\n", "2024/02/29", "Author"))
        self.assertEqual(reason, "")
        self.assertEqual(list(post.as_dict()), ["post_id", "url", "caption", "date", "author"])
        self.assertIsNone(post.photo_width)
        self.assertIsNone(post.photo_format)

    def test_legacy_names_and_graphql_ids(self):
        for field in ("post_url", "permalink", "permalink_url", "wwwURL"):
            for raw in (b"Post:456", b"S:owner:VK:456", b"S:?:VK:456", b"S:>:VK:456"):
                with self.subTest(field=field, raw=raw):
                    encoded = base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")
                    row = {
                        field: "https://mbasic.facebook.com/groups/123/permalink/456",
                        "post_id": encoded, "id": base64.b64encode(raw).decode("ascii"),
                        "label": "𠊛𡗶𡥵𡦂", "author": "Author", "date": "2024/02/29",
                    }
                    post, reason = normalize_legacy(row, GROUP)
                    self.assertEqual(post, Post("456", URL, row["label"], "2024/02/29", "Author"))
                    self.assertEqual(reason, "")

    def test_path_can_supply_id_but_query_cannot(self):
        post, _ = normalize_legacy(ROW, GROUP)
        self.assertEqual(post.post_id, "456")
        for url in (
            None, [], "", "https://facebook.com/groups/123/?multi_permalinks=456",
            "https://facebook.com/permalink.php?story_fbid=456&id=123",
            "https://other.invalid/?url=" + URL,
            "https://www.facebook.com@other.invalid/groups/123/posts/456/",
            "https://[invalid/groups/123/posts/456/", URL.replace("https:", "http:"),
            URL.replace("456", "4\n56"), URL.replace("456", "４５６"),
        ):
            with self.subTest(url=url):
                self.assert_invalid(ROW | {"url": url, "post_id": "456"}, "invalid_url")

    def test_all_declared_identifiers_and_urls_must_agree(self):
        valid = ROW | {"post_id": 456, "id": "456", "group_id": GROUP}
        for field in ("post_id", "id"):
            for value in ("457", False, 0, [], "", "bad!", base64.b64encode(b"Post:457").decode()):
                with self.subTest(field=field, value=value):
                    self.assert_invalid(valid | {field: value}, "invalid_post_id")
        for field in ("group_id", "groupID", "groupId"):
            self.assert_invalid(valid | {field: "999"}, "invalid_group_id")
        self.assert_invalid(valid | {"post_url": URL.replace("456", "789")}, "invalid_url")
        self.assert_invalid(valid | {"permalink": URL.replace("123", "789")}, "invalid_url")
        self.assert_invalid(valid | {"permalink_url": "https://other.invalid/"}, "invalid_url")
        self.assert_invalid(valid | {"label": "其他内容"}, "invalid_caption")

    def test_outside_group_requires_an_otherwise_consistent_row(self):
        foreign = ROW | {"url": URL.replace("123", "999"), "group_id": "999"}
        self.assert_invalid(foreign, "outside_group")
        self.assert_invalid(foreign | {"group_id": GROUP}, "invalid_group_id")
        self.assert_invalid(foreign | {"id": "789"}, "invalid_post_id")
        self.assert_invalid(foreign | {"date": "2025-02-29"}, "invalid_date")

    def test_rejected_caption_is_distinct_from_missing_metadata(self):
        for caption, expected in (("書法", "thieu chu Han"), ("每日一字", "blacklist")):
            post, reason = normalize_legacy(ROW | {"caption": caption}, GROUP)
            self.assertEqual(post.caption, caption)
            self.assertEqual(reason, expected)
        for field in ("author", "caption", "date", "url"):
            partial = ROW.copy()
            del partial[field]
            self.assert_invalid(partial, "invalid_" + field)
            for value in (None, "  ", 456, False, {}):
                self.assert_invalid(ROW | {field: value}, "invalid_" + field)

    def test_dates_must_be_real_calendar_dates_in_an_archive_format(self):
        for value in ("2025/02/29", "2024-13-02", "2024-02/29", "20240229", "2024/2/9", "0000/01/01"):
            self.assert_invalid(ROW | {"date": value}, "invalid_date")

    def test_non_objects_and_bad_unicode_only_return_short_codes(self):
        for value in (None, 123, False, [], "private contents"):
            self.assert_invalid(value, "invalid_row")
        for field in ("caption", "author", "url", "id"):
            self.assert_invalid(ROW | {field: "private \ud800 text"}, "invalid_unicode")


if __name__ == "__main__":
    unittest.main()

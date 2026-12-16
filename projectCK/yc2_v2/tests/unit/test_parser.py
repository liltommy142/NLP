import base64
import unittest

from yc2_v2.parser import facebook_post_id, parse_candidate, parse_feed_payloads


GROUP = "322453387859386"


def story(pid="123", *, group=GROUP, caption="書法同好", width=600, kind="Photo"):
    return {
        "__typename": "Story",
        "id": str(pid),
        "group_id": group,
        "actors": [{"name": "Author"}],
        "creation_time": 1767225600,
        "comet_sections": {"content": {"story": {
            "message": {"text": caption},
            "attachments": [{"media": {
                "__typename": kind,
                "image": {"uri": "https://scontent.fbcdn.net/photo.jpg", "width": width},
            }}],
        }}},
    }


def payload(nodes, *, cursor="next"):
    return {"data": {"node": {
        "id": GROUP,
        "group_feed": {
            "edges": [{"node": node} for node in nodes],
            "page_info": {"has_next_page": bool(cursor), "end_cursor": cursor},
        },
    }}}


class ParserTests(unittest.TestCase):
    def test_numeric_and_graphql_ids_are_canonical(self):
        encoded = base64.b64encode(b"S:owner:VK:123").decode()
        self.assertEqual(facebook_post_id(123), "123")
        self.assertEqual(facebook_post_id(encoded), "123")
        self.assertIsNone(facebook_post_id("not-base64!"))

    def test_candidate_accepts_only_qualified_own_photo(self):
        post, error = parse_candidate(story(), GROUP, scoped=True)
        self.assertEqual(post.post_id, "123")
        self.assertIsNone(error)
        for node in (story(width=400), story(group="999"), story(kind="Video"), story(caption="每日一字")):
            accepted, rejection = parse_candidate(node, GROUP, scoped=True)
            self.assertIsNone(accepted)
            self.assertIsNotNone(rejection)

    def test_page_requires_verified_boundary_and_group(self):
        page = parse_feed_payloads([payload([story("1"), story("2")])], GROUP, scoped=True)
        self.assertTrue(page.complete)
        self.assertEqual({post.post_id for post in page.posts}, {"1", "2"})
        self.assertEqual(page.next_cursor, "next")
        damaged = payload([story("3")])
        del damaged["data"]["node"]["group_feed"]["page_info"]
        self.assertFalse(parse_feed_payloads([damaged], GROUP, scoped=True).complete)

    def test_end_page_uses_empty_cursor(self):
        page = parse_feed_payloads([payload([], cursor="")], GROUP, scoped=True)
        self.assertTrue(page.complete)
        self.assertTrue(page.ended)
        self.assertEqual(page.next_cursor, "")


if __name__ == "__main__":
    unittest.main()

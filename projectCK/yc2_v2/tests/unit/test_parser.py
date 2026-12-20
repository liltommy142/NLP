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
        self.assertEqual((post.photo_width, post.photo_format), (600, "jpg"))
        self.assertIsNone(error)
        for caption in ("", "Hello", "每日一字"):
            accepted, rejection = parse_candidate(story(width=200, caption=caption), GROUP, scoped=True)
            self.assertEqual((accepted.caption, accepted.photo_width), (caption, 200))
            self.assertIsNone(rejection)
        for node in (story(width=0), story(group="999"), story(kind="Video")):
            accepted, rejection = parse_candidate(node, GROUP, scoped=True)
            self.assertIsNone(accepted)
            self.assertIsNotNone(rejection)

    def test_picture_must_have_a_valid_file_path_and_width(self):
        for uri, width in (
            ("https://scontent.fbcdn.net/photo.mp4?preview=file.jpg", 600),
            ("https://scontent.fbcdn.net/file.jpg.mp4", 600),
            ("https://scontent.fbcdn.net.invalid/file.jpg", 600),
            ("https://scontent.fbcdn.net/file.jpg", "Infinity"),
            ("https://scontent.fbcdn.net/file.jpg", 400.5),
        ):
            with self.subTest(uri=uri, width=width):
                node = story(width=width)
                attachment = node["comet_sections"]["content"]["story"]["attachments"][0]
                attachment["media"]["image"]["uri"] = uri
                post, rejection = parse_candidate(node, GROUP, scoped=True)
                self.assertIsNone(post)
                self.assertEqual(rejection.reason, "no_photo")

    def test_previews_avatars_and_nested_stories_do_not_count(self):
        image = {"uri": "https://scontent.fbcdn.net/a.jpg", "width": 800}
        photo = {"__typename": "Photo", "image": image}
        for attachment in (
            {"media": {"__typename": "Video"}, "image": image},
            {"media": {"is_video": True}, "photo_image": image},
            {"target": {"__typename": "User"}, "media": photo},
            {"target": {"__typename": "Page"}, "image": image},
            {"target": {"__typename": "Story"}, "media": photo},
            {"media": {"__typename": "Photo", "thumbnail": image}},
            {"comments": {"edges": [{"node": {"media": photo}}]}},
            {"image": image},
        ):
            with self.subTest(attachment=attachment):
                node = story()
                node["comet_sections"]["content"]["story"]["attachments"] = [attachment]
                post, rejection = parse_candidate(node, GROUP, scoped=True)
                self.assertIsNone(post)
                self.assertEqual(rejection.reason, "no_photo")

    def test_album_uses_the_largest_valid_photo_and_keeps_only_local_evidence(self):
        node = story()
        images = [
            {"media": {"__typename": "Video", "image": {"uri": "https://scontent.fbcdn.net/v.jpg", "width": 900}}},
            {"media": {"image": {"uri": "https://scontent.fbcdn.net/p.png", "width": "401"}}},
            {"target": {"__typename": "Photo", "viewer_image": {
                "uri": "https://scontent.fbcdn.net/p.JPEG?token=example", "width": 800,
            }}},
        ]
        node["comet_sections"]["content"]["story"]["attachments"] = [
            {"styles": {"attachment": {"all_subattachments": {"nodes": images}}}},
        ]
        post, error = parse_candidate(node, GROUP, scoped=True)
        self.assertIsNone(error)
        self.assertEqual((post.photo_width, post.photo_format), (800, "jpeg"))
        self.assertEqual(list(post.as_dict()), ["post_id", "url", "caption", "date", "author"])
        self.assertNotIn("fbcdn", repr(post))
        images.pop()
        post, _ = parse_candidate(node, GROUP, scoped=True)
        self.assertEqual((post.photo_width, post.photo_format), (401, "png"))
        self.assertIs(type(post.photo_width), int)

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

    def test_comments_cannot_supply_a_feed_boundary_or_posts(self):
        comments = {
            "path": ["node", "group_feed", "edges", 0, "node", "feedback", "comments"],
            "data": {"edges": [{"node": story("2")}], "page_info": {"has_next_page": False}},
        }
        feed = payload([story("1"), story("3") | {"__typename": "Comment"}])
        page = parse_feed_payloads([feed, comments], GROUP, scoped=True)
        self.assertEqual([p.post_id for p in page.posts], ["1"])
        self.assertEqual(page.next_cursor, "next")
        del feed["data"]["node"]["group_feed"]["page_info"]
        page = parse_feed_payloads([feed, comments], GROUP, scoped=True)
        self.assertFalse(page.complete)
        self.assertFalse(page.ended)
        self.assertIsNone(page.next_cursor)

    def test_both_group_wrappers_must_match_the_request(self):
        for key in ("node", "group"):
            with self.subTest(key=key):
                node = story()
                del node["group_id"]
                parent = payload([node])["data"]["node"]
                feed = {"data": {key: parent}}
                page = parse_feed_payloads([feed], GROUP, scoped=False)
                self.assertTrue(page.complete)
                self.assertEqual(len(page.posts), 1)
                parent["id"] = "999"
                page = parse_feed_payloads([feed], GROUP, scoped=True)
                self.assertFalse(page.complete)
                self.assertFalse(page.posts)
                self.assertIsNone(page.next_cursor)

    def test_streamed_edges_and_post_id_without_id(self):
        node = story("2")
        node["post_id"] = node.pop("id")
        del node["group_id"]
        path = ["node", "group_feed"]
        fragments = [
            {"path": path + ["edges", 0], "items": [{"node": story("1")}]},
            {"path": path + ["edges", 1, "node"], "data": node},
            {"path": path + ["edges", 2], "data": {"node": story("3")}},
            {"path": path + ["page_info"], "data": {"has_next_page": True, "end_cursor": "next"}},
        ]
        docs = [{"hasNext": True, "incremental": fragments},
                {"hasNext": False, "data": {"node": {"id": GROUP}}}]
        page = parse_feed_payloads(docs, GROUP, scoped=False)
        self.assertTrue(page.complete)
        self.assertEqual([p.post_id for p in page.posts], ["1", "2", "3"])
        self.assertEqual(page.next_cursor, "next")
        self.assertFalse(parse_feed_payloads(docs, "999", scoped=True).complete)

    def test_unfinished_or_invalid_fragments_do_not_advance_the_cursor(self):
        path = ["node", "group_feed"]
        for extra in (
            {"hasNext": True},
            {"hasNext": "false"},
            {"incremental": [None]},
            {"incremental": [{"path": path, "errors": [{"code": 1675004}]}]},
            {"completed": [{"id": "0", "errors": [{"message": "Incomplete fragment"}]}]},
            {"incremental": [{"path": path + ["edges", 0]}]},
            {"incremental": [{"path": path + ["page_info"], "data": {"has_next_page": False}}]},
        ):
            with self.subTest(extra=extra):
                page = parse_feed_payloads([payload([story()]) | extra], GROUP, scoped=True)
                self.assertFalse(page.complete)
                self.assertIsNone(page.next_cursor)
        missing = payload([])
        del missing["data"]["node"]["group_feed"]["edges"]
        self.assertFalse(parse_feed_payloads([missing], GROUP, scoped=True).complete)

    def test_cursor_and_edges_belong_to_one_verified_connection(self):
        edges = {"path": ["group_feed", "edges", 0], "data": {"node": story()}}
        boundary = {"path": ["group_feed", "page_info"], "data": {"has_next_page": False}}
        self.assertFalse(parse_feed_payloads([edges, boundary], GROUP, scoped=False).complete)
        self.assertTrue(parse_feed_payloads([edges, boundary], GROUP, scoped=True).ended)
        boundary["path"] = ["feed", "page_info"]
        self.assertFalse(parse_feed_payloads([edges, boundary], GROUP, scoped=True).complete)

    def test_standalone_boundary_requires_a_scoped_request_and_one_feed(self):
        edge = {"path": ["node", "group_feed", "edges", 0], "data": {"node": story()}}
        parent = {"data": {"node": {"id": GROUP}}}
        extra_feed = {"path": ["feed", "edges", 0], "data": {"node": story("2")}}
        info = {"page_info": {"has_next_page": True, "end_cursor": "next"}}
        for boundary in (info, {"data": info}):
            with self.subTest(boundary=boundary):
                for docs in ([edge, boundary], [boundary, edge]):
                    page = parse_feed_payloads(docs, GROUP, scoped=True)
                    self.assertEqual(page.next_cursor, "next")
                    self.assertEqual([post.post_id for post in page.posts], ["123"])
                self.assertFalse(parse_feed_payloads([boundary], GROUP, scoped=True).complete)
                self.assertFalse(parse_feed_payloads([edge, parent, boundary], GROUP, scoped=False).complete)
                self.assertFalse(parse_feed_payloads([edge, extra_feed, boundary], GROUP, scoped=True).complete)
                nested = boundary | {"path": ["comments"]}
                self.assertFalse(parse_feed_payloads([edge, nested], GROUP, scoped=True).complete)
                conflict = {"page_info": {"has_next_page": False}}
                self.assertFalse(parse_feed_payloads([edge, boundary, conflict], GROUP, scoped=True).complete)


if __name__ == "__main__":
    unittest.main()

import json
import unittest

from yc2_v2.landing import document_scripts, parse_landing
from yc2_v2.models import ParsedPage
from yc2_v2.policy import RateLimited

from .test_parser import GROUP, payload, story


def relay(*documents):
    return json.dumps({"require": [["RelayPrefetchedStreamCache", "next", [], [
        "query", {"__bbox": {"result": list(documents)}},
    ]]]})


class LandingTests(unittest.TestCase):
    def test_initial_document_only_reads_json_scripts(self):
        doc = relay(payload([story("1")]))
        html = ('<script>ignore()</script><div>ignored</div>'
                + '<script type="application/json" data-sjs>' + doc + '</script>'
                + '<script type="text/javascript">ignored()</script>')
        self.assertEqual(document_scripts(html), [doc])
        self.assertEqual(parse_landing(document_scripts(html), GROUP).posts[0].post_id, "1")

    def test_partial_preloads_deduplicate_ids_and_never_infer_pagination(self):
        first = payload([story("1"), story("2")])
        del first["data"]["node"]["group_feed"]["page_info"]
        last = payload([story("1"), story("3")], cursor="")
        scripts = iter([relay(first), json.dumps({"preload": {"response": {"payload": last}}})])
        page = parse_landing(scripts, GROUP)
        self.assertEqual([p.post_id for p in page.posts], ["1", "2", "3"])
        self.assertEqual([(p.author, p.photo_width) for p in page.posts], [("Author", 600)] * 3)
        self.assertEqual(page, ParsedPage(page.posts, (), None, False, True))

    def test_parent_and_story_group_evidence_must_agree(self):
        unscoped = story("1")
        del unscoped["group_id"]
        parent = payload([unscoped, story("2"), story("3", group="999")])["data"]["node"]
        for key in ("node", "group"):
            for group, expected in ((int(GROUP), ["1", "2"]), ("999", []), (None, ["2"])):
                with self.subTest(key=key, group=group):
                    data = {key: parent | {"id": group}}
                    page = parse_landing([relay({"data": data})], GROUP)
                    self.assertEqual([p.post_id for p in page.posts], expected)
                    self.assertFalse(page.rejections)
        del parent["id"]
        page = parse_landing([relay({"data": parent})], GROUP)
        self.assertEqual([p.post_id for p in page.posts], ["2"])

    def test_no_comments_recommendations_shared_posts_or_unrelated_feeds(self):
        nested = payload([story("2")])
        root = nested["data"]["node"]
        direct = story("1") | {"feedback": {"comments": root}, "attached_story": story("3")}
        feed = payload([direct, story("4") | {"__typename": "Comment"}, {"suggested": story("5")}])
        feed["data"]["node"]["group_feed"]["edges"].append({"__typename": "SuggestedEdge", "node": story("7")})
        scripts = [relay(
            feed, {"recommendations": nested}, {"data": {"suggestions": root}},
            {"data": {"__typename": "Comment", "node": root}},
            {"data": {"feed": root["group_feed"]}}, {"data": {"node": root | {"__typename": "User"}}},
            nested | {"path": ["group", "comments"]}, {"data": {"node": story("6")}},
        )]
        page = parse_landing(scripts, GROUP)
        self.assertEqual([p.post_id for p in page.posts], ["1"])
        self.assertFalse(page.rejections)

    def test_filter_failures_do_not_create_rejections(self):
        feed = payload([
            story("1", caption="每日一字"), story("2", caption="書"), story("3", width=400),
            story("4", kind="Video"), story("5") | {"actors": []}, story("6") | {"creation_time": None},
            story("7") | {"post_id": "8"}, None,
        ])
        result = parse_landing([relay(feed)], GROUP)
        self.assertEqual([post.post_id for post in result.posts], ["1", "2", "3"])
        self.assertFalse(result.rejections)

    def test_conflicting_authors_are_inconclusive_for_the_whole_page(self):
        first = payload([story("1")])
        second = payload([story("1") | {"actors": [{"name": "Other"}]}, story("2")])
        page = parse_landing([relay(first, second), relay(first)], GROUP)
        self.assertEqual([p.post_id for p in page.posts], ["2"])
        self.assertFalse(page.rejections)

    def test_bad_scripts_and_errored_payloads_do_not_hide_valid_siblings(self):
        broken = payload([story("1")]) | {"errors": [{"message": "partial"}]}
        scripts = ["{", "null", "[" * 2000, relay(broken, {"data": None}, payload([story("2")]))]
        self.assertEqual([p.post_id for p in parse_landing(scripts, GROUP).posts], ["2"])

    def test_late_limit_even_in_unusable_wrappers_overrides_earlier_posts(self):
        errors = {"errors": [{"code": 1675004}]}
        for limit in (errors, {"data": errors}, {"incremental": [errors]}, {"completed": [errors]},
                      {"errors": [{}], "response": {"errors": [{"code": "1675004"}]}}):
            with self.subTest(limit=limit):
                with self.assertRaisesRegex(RateLimited, "^Facebook rate limit 1675004$"):
                    parse_landing([relay(payload([story()])), "broken", relay(limit)], GROUP)

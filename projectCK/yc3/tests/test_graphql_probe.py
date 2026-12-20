import json
import unittest
from unittest.mock import patch

from graphql_probe import decode_payloads, iter_stories, probe_responses


def make_story(post_id="123", group_id="456", user_id="789"):
    return {
        "__typename": "Story",
        "post_id": post_id,
        "group_id": group_id,
        "actors": [{"id": user_id}],
        "creation_time": 1760000000,
        "message": {"text": "小雪"},
    }


class DecodePayloadTests(unittest.TestCase):
    def test_formatted_document(self):
        document = {"data": {"post": make_story()}}
        self.assertEqual(decode_payloads(json.dumps(document, indent=2)), ([document], 0))

    def test_prefixed_document(self):
        self.assertEqual(decode_payloads('\ufefffor (;;);{"data":null}'), ([{"data": None}], 0))

    def test_jsonl_keeps_unicode_in_caption(self):
        first = {"text": "小\u2028雪"}
        text = json.dumps(first, ensure_ascii=False) + '\r\n\n{"data":null}\n'
        self.assertEqual(decode_payloads(text), ([first, {"data": None}], 0))

    def test_malformed_and_scalar_lines(self):
        self.assertEqual(decode_payloads('{"data":null}\n{bad}\n42'), ([{"data": None}], 2))

    def test_empty_response(self):
        self.assertEqual(decode_payloads(" \n"), ([], 0))


class StoryTests(unittest.TestCase):
    def test_array_and_connection(self):
        first = make_story()
        second = make_story(post_id="124")
        del second["__typename"]
        document = [{"data": {"edges": [{"node": first}, {"node": second}]}}]
        self.assertEqual(list(iter_stories(document)), [first, second])

    def test_skips_nested_story_inside_candidate(self):
        outer = make_story()
        outer["attachments"] = [{"target": make_story(post_id="124")}]
        self.assertEqual(list(iter_stories(outer)), [outer])


class ProbeTests(unittest.TestCase):
    def test_acceptance_by_status(self):
        report = probe_responses([json.dumps([make_story()])], "456", "789")
        self.assertEqual(report["accepted"], 1)
        self.assertEqual(report["statuses"], {"no_image": 1})

    def test_deduplicates_across_responses(self):
        body = json.dumps(make_story())
        report = probe_responses([body, body], "456", "789")
        self.assertEqual(report["candidates"], 2)
        self.assertEqual(report["accepted"], 1)
        self.assertEqual(report["duplicates"], 1)

    def test_requires_explicit_group_and_matching_author(self):
        missing_group = make_story()
        del missing_group["group_id"]
        nodes = [missing_group, make_story(group_id="999"), make_story(user_id="999")]
        report = probe_responses([json.dumps(nodes)], "456", "789")
        self.assertEqual(report["accepted"], 0)
        self.assertEqual(report["rejected"], 3)
        self.assertEqual(report["rejections"], {"identity": 2, "author_identity": 1})

    def test_counts_incremental_documents_without_merging(self):
        fragment = {"path": ["feed", 0], "data": make_story()}
        body = json.dumps([fragment, {"data": make_story(), "incremental": [fragment]}])
        report = probe_responses([body], "456", "789")
        self.assertEqual(report["incremental_payloads"], 2)
        self.assertEqual(report["candidates"], 1)
        self.assertEqual(report["accepted"], 1)

    def test_parser_failure_does_not_stop_next_candidate(self):
        body = json.dumps([make_story(), make_story(post_id="124")])
        record = {"post_id": "124", "status": "pending"}
        with patch("graphql_probe.parse_candidate", side_effect=[RuntimeError("private"), (record, None)]):
            report = probe_responses([body], "456", "789")
        self.assertEqual(report["parser_errors"], 1)
        self.assertEqual(report["parser_error_types"], {"RuntimeError": 1})
        self.assertEqual(report["accepted"], 1)
        self.assertNotIn("private", json.dumps(report))


if __name__ == "__main__":
    unittest.main()

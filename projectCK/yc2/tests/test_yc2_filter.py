"""Synthetic attachment shapes and full feed admission tests, without network access."""

import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "code"))
from core import crawler
from merge_runs import audit
from test_yc2_resume import Response, post
from core.yc2_filter import caption_issue, post_issue
from core.yc2_progress import PHOTO_RUNS, Progress


PHOTO = {"__typename": "Photo", "id": "1234"}
IMAGE = {"uri": "https://scontent.example.fbcdn.net/p.jpg?size=1", "width": 800}


class PhotoTests(unittest.IsolatedAsyncioTestCase):
    def test_caption_rules(self):
        self.assertIsNone(caption_issue("書法練習"))
        self.assertIsNone(caption_issue("A 𠀀法練習！"))
        self.assertEqual(caption_issue("  "), "empty_caption")
        for caption in ("ABC 😊", "謝謝", "a一二三!!!"):
            self.assertEqual(caption_issue(caption), "too_few_han")
        for caption in ("每日一字", "毎日一字", "週三書法課", "老師書法作品", "國畫詩意", "讀字時光", "買鴻鈞書法"):
            self.assertEqual(caption_issue(caption), "blacklist")

    def test_single_photo_and_album(self):
        album = {"all_subattachments": {"nodes": [{"media": {"__typename": "Video"}}, {"media": PHOTO}]}}
        for attachment in ({"media": PHOTO}, {"styles": {"attachment": album}},
                           {"media": {"image": IMAGE}}, {"target": PHOTO}):
            self.assertIsNone(post_issue({"attachments": [attachment]}, "書法練習"))

    def test_unrelated_images_are_not_post_photos(self):
        for item in (None, {}, {"actor": PHOTO}, {"comments": [{"media": PHOTO}]},
                     {"attached_story": {"attachments": [{"media": PHOTO}]}},
                     {"media": {"__typename": "Video", "image": IMAGE}},
                     {"target": {"__typename": "ExternalUrl"}, "media": PHOTO},
                     {"media": {"image": dict(IMAGE, width=100)}},
                     {"media": {"image": dict(IMAGE, width=None)}},
                     {"media": {"image": dict(IMAGE, uri="https://fbcdn.net.example.org/x.jpg")}}):
            with self.subTest(item=item):
                self.assertEqual(post_issue({"attachments": [item]}, "書法練習"), "no_photo_evidence")

    def test_audit_never_assumes_legacy_photos_or_modifies_sources(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            photos = root / ".runs" / "final_valid" / "clean.jsonl"
            photos.parent.mkdir(parents=True)
            old = root / ".runs" / "legacy_raw" / "merged_posts.jsonl"
            group = "https://www.facebook.com/groups/322453387859386/"
            old.parent.mkdir()
            history = Progress(old, group)
            for pid, caption in enumerate(("書法練習", "花好月圓", "每日一字", "謝謝"), 1):
                history.append(str(pid), f"{group}posts/{pid}/", caption, author="A", date="2025/01/02")
            snapshot = old.read_bytes()
            self.assertEqual(audit(root)["pending_photo_check"], 2)
            Progress(photos, group).append("1", group + "posts/1/", "書法練習", author="A", date="2025/01/02")
            self.assertEqual(audit(root), dict(legacy_posts=4, seen_with_photo=1, too_few_han=1, blacklist=1,
                                               incomplete_metadata=0, pending_photo_check=1))
            self.assertEqual(old.read_bytes(), snapshot)

    async def test_feed_only_commits_eligible_captions_and_photos(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "posts.jsonl"
            progress = Progress(output, crawler.GROUP_URL)
            edges = [post(i) for i in range(1, 5)]
            stories = [edge["node"]["comet_sections"]["content"]["story"] for edge in edges]
            stories[0].pop("attachments")
            stories[1]["message"]["text"] = "謝謝"
            stories[2]["message"]["text"] = "每日一字"
            response = Response("start", "next")
            response.body = json.dumps({"edges": edges, "page_info": {"end_cursor": "next"}})
            with patch.object(crawler, "TARGET_POSTS", 0):
                await crawler.handle_response(response, crawler.State("start", progress), None)
            self.assertEqual(progress.ids, {"1000000004"})
            self.assertEqual(progress.load_cursor(), "next")
            self.assertEqual(list(json.loads(output.read_text(encoding="utf-8"))),
                             ["post_id", "url", "caption", "date", "author"])
            for reason in ("too_few_han", "blacklist", "no_photo_evidence"):
                self.assertEqual(progress.counts[reason], 1)

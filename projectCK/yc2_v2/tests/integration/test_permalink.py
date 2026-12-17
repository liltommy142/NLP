"""Permalink checks with mock navigation and a real temporary cooldown store."""

import json
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock

from yc2_v2.config import load_config
from yc2_v2.models import Post
from yc2_v2.permalink import verify_url
from yc2_v2.policy import AccessPolicy, AuthenticationRequired, RateLimited
from yc2_v2.storage import Store

from .test_feed import GROUP, ROOT, response, story


class PermalinkTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.config = load_config(ROOT / "config.example.toml")
        tmp = self.enterContext(tempfile.TemporaryDirectory())
        self.store = self.enterContext(Store(Path(tmp) / "tmp.sqlite3", GROUP))
        self.policy = AccessPolicy(self.store, 5, 15)
        self.post = Post("42", self.config.group_url + "posts/42/", "書法同好", "2026/01/01", "Test")

    async def check(self, inline=None, *events, status=200, url=None, login=False, post=None):
        page = MagicMock()
        page.url = url or self.post.url
        page.wait_for_timeout = AsyncMock()
        loc = page.locator.return_value
        loc.first.is_visible = AsyncMock(return_value=login)
        loc.all_text_contents = AsyncMock(return_value=["bad json", json.dumps(inline)])

        async def navigate(target, **kwargs):
            self.assertEqual(target, self.post.url)
            for event in events:
                page.on.call_args.args[1](event)
            return MagicMock(status=status, headers={})

        page.goto = AsyncMock(side_effect=navigate)
        try:
            return await verify_url(page, self.config, self.policy, post or self.post)
        finally:
            if page.on.called:
                page.remove_listener.assert_called_once_with("response", page.on.call_args.args[1])
            else:
                page.goto.assert_not_called()

    async def test_inline_evidence_without_author_keeps_archive_and_only_adds_photo(self):
        item = story(42)
        item.pop("actors")
        item.pop("creation_time")
        original = replace(self.post, caption="  書法同好\n")
        result = await self.check({"require": [[item]]}, post=original)
        self.assertEqual(result, replace(original, photo_width=800, photo_format="jpg"))
        self.assertEqual(self.store.count, 0)

    async def test_graphql_matches_only_intended_story_with_explicit_group(self):
        item = story(42)
        item.pop("group_id")
        self.assertIsNone(await self.check(item))
        item["permalink_url"] = self.post.url
        data = {"data": {"node": item}}
        event = response("", "for (;;);" + json.dumps(data))
        result = await self.check(story(77), event)
        self.assertEqual(result.photo_width, 800)
        self.assertIsNone(await self.check(None, response("", json.dumps(data) + "\n{")))
        self.assertIsNone(await self.check(item, url=self.config.group_url + "posts/1/"))
        self.assertIsNone(await self.check(item, status=404))
        self.assertIsNone(await self.check(item, post=replace(self.post, url="https://example.com/")))

    async def test_identity_caption_author_date_and_attachment_must_agree(self):
        item = story(42)
        shared = story(77) | {"shared_story": item}
        conflicting = story(77)
        conflicting["comet_sections"]["content"]["story"].update(item)
        for node in (story(77), shared, conflicting, item | {"group_id": "1"},
                     item | {"actors": [{"name": "Other"}]}, item | {"creation_time": 1},
                     {"comments": [item]}, {"recommended_posts": [item]},
                     {"path": ["feedback", "comments"], "data": item},
                     {"__typename": "Comment", "story": item}):
            self.assertIsNone(await self.check(node))
        self.assertIsNone(await self.check(item, post=replace(self.post, caption="錯誤文字")))
        media = item["comet_sections"]["content"]["story"]["attachments"][0]["media"]
        media["__typename"] = "Video"
        self.assertIsNone(await self.check(item))
        media["__typename"] = "Photo"
        media["image"]["width"] = 400
        self.assertIsNone(await self.check(item))

    async def test_access_and_limits_override_earlier_evidence(self):
        for settings in ({"url": "https://www.facebook.com/checkpoint/"},
                         {"login": True}, {"status": 403}):
            with self.assertRaises(AuthenticationRequired):
                await self.check(story(42), **settings)
        with self.assertRaises(RateLimited):
            await self.check(story(42), response("", {"errors": [{"code": 1675004}]}))
        self.assertGreater(self.store.status()["cooldown_until"], 0)
        with self.assertRaises(RateLimited):
            await self.check(story(42), status=429)
        with self.assertRaises(RateLimited):
            await self.check({"require": [{"__bbox": {"result": {"errors": [{"code": 1675004}]}}}, story(42)]})

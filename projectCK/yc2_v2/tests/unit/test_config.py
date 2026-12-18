import tempfile
import unittest
from pathlib import Path

from yc2_v2.config import load_config


ROOT = Path(__file__).resolve().parents[2]
GROUP_URL = "https://www.facebook.com/groups/322453387859386/"
CHRONOLOGICAL = "?sorting_setting=CHRONOLOGICAL"


class ConfigTests(unittest.TestCase):
    def load_with_url(self, url):
        text = (ROOT / "config.example.toml").read_text().replace(GROUP_URL, url)
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "config.toml"
            path.write_text(text)
            return load_config(path)

    def test_example_is_valid(self):
        config = load_config(ROOT / "config.example.toml")
        self.assertEqual(config.group_id, "322453387859386")
        self.assertEqual(config.paths.database, ROOT / ".runs" / "crawler.sqlite3")

    def test_feed_sorting_depends_on_stream(self):
        for base in (GROUP_URL, GROUP_URL.replace("www.", "")):
            for suffix in ("", "/", CHRONOLOGICAL, "/" + CHRONOLOGICAL):
                url = base.rstrip("/") + suffix
                with self.subTest(url=url):
                    config = self.load_with_url(url)
                    self.assertEqual(config.group_url, base)
                    self.assertEqual(config.feed_url("feed"), base)
                    self.assertEqual(config.feed_url("feed_chronological"), base + CHRONOLOGICAL)

    def test_unknown_feed_stream_is_rejected(self):
        config = load_config(ROOT / "config.example.toml")
        with self.assertRaisesRegex(ValueError, "Unknown feed stream"):
            config.feed_url("search")

    def test_invalid_group_url_is_rejected(self):
        for url in (
            GROUP_URL + "?",
            GROUP_URL + "?sorting_setting=chronological",
            GROUP_URL + "?q=1",
            GROUP_URL + CHRONOLOGICAL + "&q=1",
            GROUP_URL + CHRONOLOGICAL + "&sorting_setting=CHRONOLOGICAL",
            GROUP_URL + "#",
            GROUP_URL + CHRONOLOGICAL + "#posts",
            GROUP_URL + "search/" + CHRONOLOGICAL,
            GROUP_URL.replace("https:", "http:") + CHRONOLOGICAL,
            GROUP_URL.replace("facebook.com", "facebook.com.example.org") + CHRONOLOGICAL,
        ):
            with self.subTest(url=url), self.assertRaisesRegex(ValueError, "group.url"):
                self.load_with_url(url)

    def test_group_mismatch_is_rejected(self):
        for suffix in ("", CHRONOLOGICAL):
            with self.subTest(suffix=suffix), self.assertRaisesRegex(ValueError, "does not match"):
                self.load_with_url("https://www.facebook.com/groups/1/" + suffix)


if __name__ == "__main__":
    unittest.main()

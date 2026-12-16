import tempfile
import unittest
from pathlib import Path

from yc2_v2.config import load_config


ROOT = Path(__file__).resolve().parents[2]


class ConfigTests(unittest.TestCase):
    def test_example_is_valid(self):
        config = load_config(ROOT / "config.example.toml")
        self.assertEqual(config.group_id, "322453387859386")
        self.assertEqual(config.paths.database, ROOT / ".runs" / "crawler.sqlite3")

    def test_group_mismatch_is_rejected(self):
        text = (ROOT / "config.example.toml").read_text().replace(
            'id = "322453387859386"', 'id = "1"'
        )
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "config.toml"
            path.write_text(text)
            with self.assertRaisesRegex(ValueError, "does not match"):
                load_config(path)


if __name__ == "__main__":
    unittest.main()

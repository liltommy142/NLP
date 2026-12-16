import ast
import unittest
import zipfile
from pathlib import Path

from yc2_v2 import rules


ROOT = Path(__file__).resolve().parents[2]


class RuleTests(unittest.TestCase):
    def test_teacher_rules_are_preserved(self):
        with zipfile.ZipFile(ROOT.parent / "reference" / "code.zip") as archive:
            original = ast.parse(archive.read("code/crawler.py"))
        current = ast.parse(Path(rules.__file__).read_text(encoding="utf-8"))

        def selected(tree):
            return [ast.dump(node) for node in tree.body if (
                isinstance(node, ast.FunctionDef)
                and node.name in {"filter_chinese", "should_skip_caption", "find_has_next", "extract_cursor"}
                or isinstance(node, ast.Assign)
                and getattr(node.targets[0], "id", "") in {"SKIP_PATTERNS", "MIN_CHINESE_CHARS"}
            )]

        self.assertEqual(len(selected(original)), 6)
        self.assertEqual(selected(current), selected(original))

    def test_caption_rules(self):
        self.assertIsNone(rules.should_skip_caption("書法同好"))
        self.assertEqual(rules.should_skip_caption("書法"), "thieu chu Han")
        self.assertEqual(rules.should_skip_caption("每日一字書法"), "blacklist")


if __name__ == "__main__":
    unittest.main()

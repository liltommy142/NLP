import ast
import re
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
                and node.name in {"should_skip_caption", "find_has_next", "extract_cursor"}
                or isinstance(node, ast.Assign)
                and getattr(node.targets[0], "id", "") in {"SKIP_PATTERNS", "MIN_CHINESE_CHARS"}
            )]

        self.assertEqual(len(selected(original)), 5)
        self.assertEqual(selected(current), selected(original))
        original_filter = next(node for node in original.body
                               if isinstance(node, ast.FunctionDef) and node.name == "filter_chinese")
        pattern = next(node.args[0].value for node in ast.walk(original_filter)
                       if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                       and node.func.attr == "findall")
        bmp = "".join(map(chr, range(0x10000)))
        self.assertEqual(rules.filter_chinese(bmp), "".join(re.findall(pattern, bmp)))

    def test_caption_rules(self):
        self.assertIsNone(rules.should_skip_caption("𠊛𡗶𡥵𡦂"))
        self.assertEqual(rules.should_skip_caption("𠊛𡗶𡥵❤️"), "thieu chu Han")
        self.assertEqual(rules.should_skip_caption("每日一字𠊛𡗶𡥵𡦂"), "blacklist")
        self.assertIsNone(rules.should_skip_caption("書法同好"))
        self.assertEqual(rules.should_skip_caption("書法"), "thieu chu Han")
        self.assertEqual(rules.should_skip_caption("每日一字書法"), "blacklist")


if __name__ == "__main__":
    unittest.main()

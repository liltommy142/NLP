import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from yc2_v2.cli import parser


class CliTests(unittest.TestCase):
    def test_default_config_is_resolved_from_working_directory(self):
        with tempfile.TemporaryDirectory() as temporary, patch.object(Path, "cwd", return_value=Path(temporary)):
            args = parser().parse_args(["plan"])
        self.assertEqual(args.config, Path(temporary) / "config.toml")


if __name__ == "__main__":
    unittest.main()

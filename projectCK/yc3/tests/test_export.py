import json
import tempfile
import unittest

from pathlib import Path

from main import export_jsonl


class TestJSONLExport(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)

        self.output_path = Path(self.temp_dir.name) / "result.jsonl"

    def make_summary(
        self,
        user_id="1001",
        post_number=5,
        percent=0.8,
        status="completed",
    ):
        return {
            "user_id": str(user_id),
            "user_link": (f"https://example.com/user/{user_id}/"),
            "post_number": post_number,
            "percent": percent,
            "status": status,
        }

    def read_records(self):
        return [
            json.loads(line)
            for line in self.output_path.read_text(encoding="utf-8").splitlines()
        ]

    def test_export_valid_user(self):
        count = export_jsonl(
            [self.make_summary()],
            self.output_path,
        )

        self.assertEqual(count, 1)

        records = self.read_records()

        self.assertEqual(len(records), 1)
        self.assertEqual(records[0]["post_number"], 5)
        self.assertEqual(records[0]["percent"], 0.8)

    def test_export_multiple_users(self):
        summaries = [
            self.make_summary("1001", percent=0.8),
            self.make_summary("1002", percent=0.9),
        ]

        count = export_jsonl(
            summaries,
            self.output_path,
        )

        self.assertEqual(count, 2)
        self.assertEqual(len(self.read_records()), 2)

    def test_below_threshold(self):
        count = export_jsonl(
            [self.make_summary(percent=0.4)],
            self.output_path,
        )

        self.assertEqual(count, 0)
        self.assertEqual(self.read_records(), [])

    def test_equal_threshold(self):
        count = export_jsonl(
            [self.make_summary(percent=0.65)],
            self.output_path,
        )

        self.assertEqual(count, 0)

    def test_just_above_threshold(self):
        count = export_jsonl(
            [self.make_summary(percent=0.6500001)],
            self.output_path,
        )

        self.assertEqual(count, 1)

        self.assertEqual(
            self.read_records()[0]["percent"],
            0.6500001,
        )

    def test_incomplete_user(self):
        count = export_jsonl(
            [
                self.make_summary(
                    percent=None,
                    status="incomplete",
                )
            ],
            self.output_path,
        )

        self.assertEqual(count, 0)

    def test_no_han_posts(self):
        count = export_jsonl(
            [
                self.make_summary(
                    post_number=0,
                    percent=None,
                    status="no_han_posts",
                )
            ],
            self.output_path,
        )

        self.assertEqual(count, 0)

    def test_duplicate_users(self):
        summary = self.make_summary()

        count = export_jsonl(
            [summary, summary.copy()],
            self.output_path,
        )

        self.assertEqual(count, 1)
        self.assertEqual(len(self.read_records()), 1)

    def test_conflicting_duplicate_users(self):
        summaries = [
            self.make_summary(percent=0.8),
            self.make_summary(percent=0.9),
        ]

        with self.assertRaises(ValueError):
            export_jsonl(
                summaries,
                self.output_path,
            )

    def test_empty_summaries(self):
        count = export_jsonl(
            [],
            self.output_path,
        )

        self.assertEqual(count, 0)
        self.assertTrue(self.output_path.is_file())
        self.assertEqual(self.read_records(), [])

    def test_exact_output_fields(self):
        summary = self.make_summary()

        summary["matched"] = True
        summary["evaluated_count"] = 5
        summary["matched_count"] = 4

        export_jsonl(
            [summary],
            self.output_path,
        )

        record = self.read_records()[0]

        self.assertEqual(
            set(record),
            {
                "user_link",
                "post_number",
                "percent",
            },
        )

    def test_invalid_percent(self):
        invalid_values = [
            -0.1,
            1.1,
            None,
            True,
            "0.8",
            float("nan"),
            float("inf"),
        ]

        for value in invalid_values:
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    export_jsonl(
                        [
                            self.make_summary(
                                percent=value,
                            )
                        ],
                        self.output_path,
                    )

    def test_invalid_post_number(self):
        invalid_values = [
            0,
            -1,
            None,
            True,
            5.5,
            "5",
        ]

        for value in invalid_values:
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    export_jsonl(
                        [
                            self.make_summary(
                                post_number=value,
                            )
                        ],
                        self.output_path,
                    )

    def test_overwrite_existing_file(self):
        export_jsonl(
            [self.make_summary("1001")],
            self.output_path,
        )

        export_jsonl(
            [self.make_summary("1002")],
            self.output_path,
        )

        records = self.read_records()

        self.assertEqual(len(records), 1)

        self.assertEqual(
            records[0]["user_link"],
            "https://example.com/user/1002/",
        )

    def test_create_output_directory(self):
        output_path = Path(self.temp_dir.name) / "nested" / "output" / "result.jsonl"

        count = export_jsonl(
            [self.make_summary()],
            output_path,
        )

        self.assertEqual(count, 1)
        self.assertTrue(output_path.is_file())

    def test_preserve_existing_file_on_error(self):
        export_jsonl(
            [self.make_summary()],
            self.output_path,
        )

        original = self.output_path.read_bytes()

        with self.assertRaises(ValueError):
            export_jsonl(
                [self.make_summary(percent=2.0)],
                self.output_path,
            )

        self.assertEqual(
            self.output_path.read_bytes(),
            original,
        )

    def test_temporary_file_cleanup(self):
        export_jsonl(
            [self.make_summary()],
            self.output_path,
        )

        temp_path = self.output_path.with_name(self.output_path.name + ".tmp")

        self.assertFalse(temp_path.exists())


if __name__ == "__main__":
    unittest.main()

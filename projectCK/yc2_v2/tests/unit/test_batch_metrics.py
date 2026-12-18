import unittest
from unittest.mock import mock_open, patch

from yc2_v2.metrics import BatchMetrics, Discovery, process_rss_mib


class BatchMetricsTests(unittest.TestCase):
    def test_session_rates_weight_wall_time_and_count_each_insertion_once(self):
        metrics = BatchMetrics()
        first = metrics.record({"new_posts": 2, "recovered": 1, "photo_backfilled": 7},
                               elapsed=10, total=90, goal=100)
        self.assertEqual(first["batch_inserted"], 3)
        self.assertEqual(first["eta_seconds"], 34)
        second = metrics.record({"new_posts": 1, "recovered": 2, "feed_inserted": 2,
                                 "feed_total": 3, "feed_duplicates": 1, "feed_wait_ms": 75000},
                                elapsed=90, total=93, goal=100)
        self.assertEqual(second["batch_seconds"], 90)
        self.assertEqual(second["session_seconds"], 100)
        self.assertEqual(second["session_new_posts"], 3)
        self.assertEqual(second["session_inserted"], 6)
        self.assertEqual(second["new_posts_per_hour"], 108)
        self.assertEqual(second["inserted_per_hour"], 216)
        self.assertEqual(second["eta_seconds"], 117)

    def test_feed_shares_use_observed_feed_ids_including_rejections(self):
        # The feed inserted one new ID and one recovery. Search and URL added one each.
        stats = dict(new_posts=2, known_ids=9, recovered=2, photo_backfilled=1,
                     feed_total=7, feed_duplicates=4, feed_rejected=1, feed_inserted=2)
        result = BatchMetrics().record(stats, elapsed=60, total=12, goal=20)
        self.assertEqual(result["feed_duplicate_percent"], 57.14)
        self.assertEqual(result["feed_rejected_percent"], 14.29)
        self.assertEqual(result["feed_inserted_percent"], 28.57)
        self.assertEqual(result["batch_inserted"], 4)
        self.assertTrue(stats.keys().isdisjoint(result))

    def test_backfills_alone_have_no_eta_and_no_feed_percentages(self):
        metrics = BatchMetrics()
        result = metrics.record({"photo_backfilled": 10}, elapsed=5, total=5, goal=10)
        self.assertEqual(result["batch_inserted"], 0)
        self.assertEqual(result["inserted_per_hour"], 0)
        self.assertIsNone(result["eta_seconds"])
        for key in ("feed_duplicate_percent", "feed_rejected_percent", "feed_inserted_percent"):
            self.assertIsNone(result[key])
        recovered = metrics.record({"recovered": 2}, elapsed=15, total=7, goal=10)
        self.assertEqual(recovered["new_posts_per_hour"], 0)
        self.assertEqual(recovered["eta_seconds"], 30)

    def test_zero_elapsed_and_goal_reached(self):
        result = BatchMetrics().record({"new_posts": 1}, elapsed=0, total=9, goal=10)
        self.assertIsNone(result["new_posts_per_hour"])
        self.assertIsNone(result["inserted_per_hour"])
        self.assertIsNone(result["eta_seconds"])
        self.assertEqual(BatchMetrics().record({}, elapsed=0, total=11, goal=10)["eta_seconds"], 0)

    def test_discovery_report_retains_known_id_denominator(self):
        sample = Discovery(new_posts=1, known_ids=3, recovered=1, photo_backfilled=2, seconds=60)
        self.assertEqual(sample.report(), {
            "new_posts": 1, "known_ids": 3, "recovered": 1, "photo_backfilled": 2,
            "seconds": 60, "new_posts_per_hour": 60.0, "known_percent": 75.0,
        })


class ProcessMemoryTests(unittest.TestCase):
    @patch("sys.platform", "linux")
    def test_reports_current_rss_in_mib(self):
        status = "VmHWM:\t2048 kB\nVmRSS:\t1536 kB\n"
        with patch("builtins.open", mock_open(read_data=status)):
            self.assertEqual(process_rss_mib(), 1.5)

    @patch("sys.platform", "win32")
    def test_windows_working_set_or_unavailable(self):
        with patch("yc2_v2.metrics._windows_rss_bytes", side_effect=[3 * 1024**2, None, OSError()]):
            self.assertEqual(process_rss_mib(), 3.0)
            self.assertIsNone(process_rss_mib())
            self.assertIsNone(BatchMetrics().record({}, elapsed=1, total=0, goal=1)["process_rss_mib"])

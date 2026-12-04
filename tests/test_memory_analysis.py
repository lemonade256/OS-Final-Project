import csv
import unittest
from math import sqrt
from pathlib import Path
from tempfile import TemporaryDirectory

from src.memory_analysis import run_memory_analysis


HEADER = "timestamp,machine_id,cpu_util_percent,mem_util_percent\n"
SAMPLE = (
    "0,2,,20\n"
    "300,2,15,60\n"
    "0,1,20,80\n"
    "300,1,15,100\n"
    "0,3,50,\n"
    "0,4,90,0\n"
)


class MemoryAnalysisTests(unittest.TestCase):
    def setUp(self):
        project_root = Path(__file__).resolve().parents[1]
        directory = TemporaryDirectory(dir=project_root)
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.csv_path = self.root / "server_usage_clean.csv"
        self.csv_path.write_text(HEADER + SAMPLE, encoding="utf-8")

    def test_memory_statistics_and_outputs_use_only_valid_memory_values(self):
        statistics, machines, skipped, paths = run_memory_analysis(self.csv_path, self.root)
        result = statistics.iloc[0]
        self.assertEqual(skipped, 1)
        self.assertEqual(result["metric"], "mem_util_percent")
        self.assertEqual(result["count"], 5)
        self.assertAlmostEqual(result["mean"], 52)
        self.assertEqual(result["median"], 60)
        self.assertAlmostEqual(result["std"], sqrt(1720))
        self.assertEqual(result["min"], 0)
        self.assertEqual(result["max"], 100)
        percentiles = ["p25", "p50", "p75", "p90", "p95", "p99"]
        expected = [20, 60, 80, 92, 96, 99.2]
        for column, value in zip(percentiles, expected, strict=True):
            self.assertAlmostEqual(result[column], value)
        self.assertEqual(machines["rank"].tolist(), [1, 2, 3])
        self.assertEqual(machines["machine_id"].tolist(), [1, 2, 4])
        self.assertEqual(machines["mean_mem_util_percent"].tolist(), [90, 40, 0])
        self.assertEqual(machines["observation_count"].tolist(), [2, 2, 1])
        self.assertEqual(
            [path.name for path in paths],
            [
                "memory_utilization_stats.csv",
                "machine_mean_memory_utilization.csv",
                "memory_utilization_histogram.png",
                "machine_mean_memory_utilization.png",
            ],
        )
        with paths[0].open(encoding="utf-8", newline="") as file:
            self.assertEqual(next(csv.DictReader(file))["count"], "5")
        with paths[1].open(encoding="utf-8", newline="") as file:
            rows = {row["machine_id"]: row for row in csv.DictReader(file)}
        self.assertEqual(list(rows), ["1", "2", "4"])
        self.assertEqual(list(rows["1"])[4:10], percentiles)
        self.assertAlmostEqual(float(rows["1"]["p99"]), 99.8)
        self.assertAlmostEqual(float(rows["1"]["sample_std_pp"]), sqrt(200))
        self.assertAlmostEqual(float(rows["1"]["cv_percent"]), 100 * sqrt(200) / 90)
        self.assertEqual(float(rows["1"]["iqr_pp"]), 10)
        self.assertEqual(int(rows["1"]["five_minute_pair_count"]), 1)
        self.assertEqual(float(rows["1"]["mean_abs_5m_change_pp"]), 20)
        self.assertEqual(rows["4"]["sample_std_pp"], "")
        self.assertEqual(rows["4"]["cv_percent"], "")
        self.assertEqual(int(rows["4"]["five_minute_pair_count"]), 0)
        for path in paths[2:]:
            self.assertTrue(path.read_bytes().startswith(b"\x89PNG\r\n\x1a\n"))

    def test_rejects_memory_usage_outside_percent_range(self):
        self.csv_path.write_text(HEADER + "0,1,40,101\n", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "0% 到 100%"):
            run_memory_analysis(self.csv_path, self.root)

    def test_rejects_data_without_valid_memory_observations(self):
        self.csv_path.write_text(HEADER + "0,1,40,\n", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "沒有有效的 Memory 使用率"):
            run_memory_analysis(self.csv_path, self.root)

import csv
import unittest
from math import sqrt
from pathlib import Path
from tempfile import TemporaryDirectory

from src.cpu_analysis import run_cpu_analysis, load_cpu_data


HEADER = "timestamp,machine_id,cpu_util_percent,mem_util_percent\n"
SAMPLE = (
    "0,2,0,45\n"
    "60,2,100,45\n"
    "0,3,20,50\n"
    "60,3,80,50\n"
    "0,4,,40\n"
    "0,1,100,45\n"
)


class CpuAnalysisTests(unittest.TestCase):
    def setUp(self):
        project_root = Path(__file__).resolve().parents[1]
        directory = TemporaryDirectory(dir=project_root)
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.csv_path = self.root / "server_usage_clean.csv"
        self.csv_path.write_text(HEADER + SAMPLE, encoding="utf-8")

    def test_reads_expected_columns_and_preserves_zero(self):
        data = load_cpu_data(self.csv_path)
        self.assertEqual(list(data.columns), ["machine_id", "cpu_util_percent"])
        self.assertEqual(data["cpu_util_percent"].isna().sum(), 1)
        self.assertEqual(data["cpu_util_percent"].min(), 0)

    def test_calculates_statistics_and_writes_four_outputs(self):
        statistics, machines, skipped, paths = run_cpu_analysis(self.csv_path, self.root)
        result = statistics.iloc[0]
        self.assertEqual(skipped, 1)
        self.assertEqual(result["count"], 5)
        self.assertAlmostEqual(result["mean"], 60)
        self.assertEqual(result["median"], 80)
        self.assertAlmostEqual(result["std"], sqrt(2200))
        self.assertEqual(result["min"], 0)
        self.assertEqual(result["max"], 100)
        self.assertEqual(machines["rank"].tolist(), [1, 2, 3])
        self.assertEqual(machines["machine_id"].tolist(), [1, 2, 3])
        self.assertEqual(machines["mean_cpu_util_percent"].tolist(), [100, 50, 50])
        self.assertEqual(machines["observation_count"].tolist(), [1, 2, 2])

        stats_path, machines_path, histogram_path, comparison_path = paths
        with stats_path.open(encoding="utf-8", newline="") as file:
            saved_stats = list(csv.DictReader(file))
        with machines_path.open(encoding="utf-8", newline="") as file:
            saved_machines = list(csv.DictReader(file))
        self.assertEqual(saved_stats[0]["count"], "5")
        self.assertEqual(len(saved_machines), 3)
        percentile_columns = ["p25", "p50", "p75", "p90", "p95", "p99"]
        self.assertEqual(list(saved_stats[0])[-6:], percentile_columns)
        self.assertEqual(list(saved_machines[0])[4:10], percentile_columns)
        self.assertEqual(
            [float(saved_stats[0][name]) for name in percentile_columns],
            [20, 80, 100, 100, 100, 100],
        )
        expected_machine_percentiles = {
            "1": [100, 100, 100, 100, 100, 100],
            "2": [25, 50, 75, 90, 95, 99],
            "3": [35, 50, 65, 74, 77, 79.4],
        }
        for row in saved_machines:
            expected = expected_machine_percentiles[row["machine_id"]]
            for name, value in zip(percentile_columns, expected, strict=True):
                with self.subTest(machine_id=row["machine_id"], percentile=name):
                    self.assertAlmostEqual(float(row[name]), value)
        for path in (histogram_path, comparison_path):
            image = path.read_bytes()
            self.assertEqual(image[:8], b"\x89PNG\r\n\x1a\n")
            self.assertGreater(len(image), 8)

    def test_machine_variation_and_five_minute_changes(self):
        self.csv_path.write_text(
            HEADER
            + "2700,1,60,40\n"
            + "900,1,,40\n"
            + "1500,1,100,40\n"
            + "0,1,10,40\n"
            + "300,1,35,40\n"
            + "1500,1,80,40\n"
            + "600,1,20,40\n"
            + "1200,1,30,40\n"
            + "2400,1,45,40\n"
            + "0,2,0,40\n"
            + "300,2,0,40\n"
            + "0,3,100,40\n",
            encoding="utf-8",
        )
        _, _, _, paths = run_cpu_analysis(self.csv_path, self.root)
        with paths[1].open(encoding="utf-8", newline="") as file:
            rows = {row["machine_id"]: row for row in csv.DictReader(file)}

        expected = {
            "min_util_percent": 10,
            "max_util_percent": 100,
            "range_pp": 90,
            "iqr_pp": 37.5,
            "mad_pp": 20,
            "p95_p05_span_pp": 79.5,
            "p99_p01_span_pp": 87.9,
            "observation_count": 8,
            "missing_observation_count": 1,
            "first_valid_timestamp_s": 0,
            "last_valid_timestamp_s": 2700,
            "repeated_timestamp_observation_count": 2,
            "other_interval_pair_count": 2,
            "five_minute_pair_count": 3,
            "mean_abs_5m_change_pp": 55 / 3,
            "median_abs_5m_change_pp": 15,
            "p95_abs_5m_change_pp": 24,
            "max_abs_5m_change_pp": 25,
            "max_5m_increase_pp": 25,
            "max_5m_decrease_pp": 15,
        }
        values = [10, 20, 30, 35, 45, 60, 80, 100]
        mean = sum(values) / len(values)
        variance = sum((value - mean) ** 2 for value in values) / (len(values) - 1)
        expected["sample_variance_pp_squared"] = variance
        expected["sample_std_pp"] = sqrt(variance)
        expected["cv_percent"] = 100 * sqrt(variance) / mean
        for column, value in expected.items():
            with self.subTest(column=column):
                self.assertAlmostEqual(float(rows["1"][column]), value)
        self.assertEqual(rows["1"]["std_rank"], "1")
        self.assertEqual(rows["2"]["sample_std_pp"], "0.0")
        self.assertEqual(rows["2"]["cv_percent"], "")
        self.assertEqual(rows["2"]["cv_rank"], "")
        self.assertEqual(rows["2"]["mean_abs_5m_change_pp"], "0.0")
        self.assertEqual(rows["3"]["sample_std_pp"], "")
        self.assertEqual(rows["3"]["five_minute_pair_count"], "0")
        self.assertEqual(rows["3"]["mean_abs_5m_change_pp"], "")
        self.assertEqual(rows["3"]["mean_abs_5m_change_rank"], "")

    def test_rejects_out_of_range_cpu_or_missing_machine_id(self):
        for row, message in (
            ("0,1,101,40\n", "0% 到 100%"),
            ("0,,50,40\n", "空白的 machine_id"),
        ):
            with self.subTest(row=row):
                self.csv_path.write_text(HEADER + row, encoding="utf-8")
                with self.assertRaisesRegex(ValueError, message):
                    load_cpu_data(self.csv_path)

    def test_rejects_data_with_no_valid_cpu_measurements(self):
        self.csv_path.write_text(HEADER + "0,1,,40\n", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "沒有有效的 CPU 使用率"):
            run_cpu_analysis(self.csv_path, self.root)

import csv
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from src.correlation_analysis import run_correlation_analysis


HEADER = "timestamp,machine_id,cpu_util_percent,mem_util_percent\n"


class CorrelationAnalysisTests(unittest.TestCase):
    def setUp(self):
        project_root = Path(__file__).resolve().parents[1]
        directory = TemporaryDirectory(dir=project_root)
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.csv_path = self.root / "server_usage_clean.csv"

    def test_correlation_uses_complete_pairs_and_writes_outputs(self):
        # 三個完整配對的 r 為 0.5，另外兩列各缺一欄。
        sample = "0,1,0,0\n60,1,10,20\n120,1,20,10\n0,2,,90\n60,2,80,\n"
        self.csv_path.write_text(HEADER + sample, encoding="utf-8")
        coefficient, paired, excluded, (table_path, figure_path) = run_correlation_analysis(
            self.csv_path, self.root
        )
        self.assertAlmostEqual(coefficient, 0.5)
        self.assertEqual((paired, excluded), (3, 2))
        with table_path.open(encoding="utf-8", newline="") as file:
            row = next(csv.DictReader(file))
        self.assertAlmostEqual(float(row["pearson_r"]), 0.5)
        self.assertEqual(row["paired_observations"], "3")
        self.assertEqual(row["excluded_unpaired_observations"], "2")
        self.assertTrue(figure_path.read_bytes().startswith(b"\x89PNG\r\n\x1a\n"))

    def test_rejects_insufficient_pairs(self):
        self.csv_path.write_text(HEADER + "0,1,30,40\n60,1,30,\n", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "至少需要兩筆"):
            run_correlation_analysis(self.csv_path, self.root)

    def test_rejects_constant_column(self):
        self.csv_path.write_text(HEADER + "0,1,30,40\n60,1,30,50\n", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "必須有變化"):
            run_correlation_analysis(self.csv_path, self.root)

    def test_rejects_percent_out_of_range(self):
        self.csv_path.write_text(HEADER + "0,1,30,101\n60,1,40,50\n", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "0% 到 100%"):
            run_correlation_analysis(self.csv_path, self.root)

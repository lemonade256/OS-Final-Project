import unittest
from math import sqrt
from pathlib import Path
from tempfile import TemporaryDirectory

from src.data_cleaning import clean_server_usage, summarize_utilization, write_outputs
from src.data_loader import load_server_usage


SAMPLE = (
    "0,101,20,60,1,2,3,4\n"
    "0,101,20.0,60.0,1,2,3,4\n"
    "60,101, ,40,1,2,3,4\n"
    "60,102,30,101,1,2,3,4\n"
    "60,2.5,40,50,1,2,3,4\n"
    "120,101,inf,bad,1,2,3,4\n"
    "0,101,21,60,1,2,3,4\n"
    "-60,101,0,100,1,2,3,4\n"
)


class DataCleaningTests(unittest.TestCase):
    def setUp(self):
        # 在專案目錄內測試輸出，和正式執行使用同一個檔案系統。
        project_root = Path(__file__).resolve().parents[1]
        temporary_directory = TemporaryDirectory(dir=project_root)
        self.addCleanup(temporary_directory.cleanup)
        self.project_root = Path(temporary_directory.name)
        self.csv_path = self.project_root / "server_usage.csv"
        self.csv_path.write_text(SAMPLE, encoding="utf-8")

    def test_rejects_wrong_column_count(self):
        self.csv_path.write_text("0,101,20,60,1,2,3,4,5\n", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "第 1 筆有 9 欄"):
            load_server_usage(self.csv_path)

    def test_reports_missing_invalid_and_duplicate_records(self):
        raw_data = load_server_usage(self.csv_path)
        cleaned, summary = clean_server_usage(raw_data)

        self.assertEqual(summary["rows_before"], 8)
        self.assertEqual(summary["rows_after"], 5)
        self.assertEqual(summary["rows_removed_total"], 3)
        self.assertEqual(summary["rows_removed_bad_key"], 1)
        self.assertEqual(summary["rows_removed_no_valid_utilization"], 1)
        self.assertEqual(summary["duplicate_rows_removed"], 1)
        self.assertEqual(summary["rows_with_repeated_keys_after"], 2)
        self.assertEqual(summary["cpu_util_percent_missing_before"], 1)
        self.assertEqual(summary["cpu_util_percent_invalid_before"], 1)
        self.assertEqual(summary["mem_util_percent_invalid_before"], 2)
        self.assertEqual(summary["machine_id_invalid_before"], 1)
        self.assertEqual(summary["rows_with_both_utilization_after"], 3)
        self.assertEqual(list(cleaned.dtypes.astype(str)), ["Int64", "Int64", "Float64", "Float64"])
        self.assertEqual(cleaned["timestamp"].min(), -60)

    def test_statistics_preserve_valid_values_from_partial_rows(self):
        cleaned, _ = clean_server_usage(load_server_usage(self.csv_path))
        stats = summarize_utilization(cleaned).set_index("metric")
        cpu = stats.loc["cpu_util_percent"]
        memory = stats.loc["mem_util_percent"]

        self.assertEqual(cpu["count"], 4)
        self.assertAlmostEqual(cpu["mean"], 17.75)
        self.assertAlmostEqual(cpu["median"], 20.5)
        self.assertAlmostEqual(cpu["std"], sqrt(160.25))
        self.assertEqual(cpu["min"], 0)
        self.assertEqual(memory["count"], 4)
        self.assertAlmostEqual(memory["mean"], 65)
        self.assertEqual(memory["max"], 100)

    def test_creates_repeatable_outputs_without_modifying_original(self):
        original = self.csv_path.read_bytes()
        cleaned, summary = clean_server_usage(load_server_usage(self.csv_path))
        args = (self.csv_path, self.project_root, cleaned, summary, summarize_utilization(cleaned))

        paths = write_outputs(*args)
        first_outputs = {path: path.read_bytes() for path in paths}
        write_outputs(*args)

        self.assertEqual(self.csv_path.read_bytes(), original)
        self.assertEqual(len(first_outputs), 3)
        for path, first_output in first_outputs.items():
            self.assertEqual(path.read_bytes(), first_output)

import unittest
from io import StringIO

from src.check_data import COLUMNS, check_rows


VALID_ROW = "41700,237,23.38,30.08,42.2,15.82,13.86,12.64\n"


class CheckRowsTests(unittest.TestCase):
    def test_counts_first_record_in_headerless_csv(self):
        report = check_rows(StringIO(VALID_ROW * 2))
        self.assertEqual(report["row_count"], 2)
        self.assertEqual(report["column_counts"], {8: 2})
        self.assertIsNone(report["first_issue"])

    def test_reports_wrong_column_count_and_continues_reading(self):
        report = check_rows(StringIO(VALID_ROW + "41700,237,23.38,30.08\n" + VALID_ROW))
        self.assertEqual(report["column_counts"], {8: 2, 4: 1})
        self.assertEqual(report["first_issue"], (2, ["有 4 欄，預期 8 欄"]))
        self.assertEqual(report["invalid_rows"], 1)

    def test_reports_unexpected_header(self):
        header = ",".join(name for name, _ in COLUMNS) + "\n"
        report = check_rows(StringIO(header + VALID_ROW))
        row_number, issues = report["first_issue"]
        self.assertEqual(row_number, 1)
        self.assertIn("timestamp 沒有有效的 int 值", issues)

    def test_reports_multiple_missing_fields_in_one_record(self):
        row = "41700,237,,30.08,,15.82,13.86,12.64\n"
        report = check_rows(StringIO(row + VALID_ROW))
        self.assertEqual(report["invalid_rows"], 1)
        self.assertEqual(
            report["first_issue"],
            (1, ["cpu_util_percent 為空白", "disk_util_percent 為空白"]),
        )

    def test_reports_non_finite_value(self):
        row = VALID_ROW.replace("30.08", "NaN")
        report = check_rows(StringIO(row))
        self.assertEqual(report["first_issue"], (1, ["mem_util_percent 必須是有限數值"]))

    def test_rejects_empty_csv(self):
        with self.assertRaisesRegex(ValueError, "CSV 沒有資料"):
            check_rows(StringIO(""))

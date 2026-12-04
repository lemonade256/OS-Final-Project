import csv
from pathlib import Path

import pandas as pd

from .check_data import COLUMNS


ANALYSIS_COLUMNS = [name for name, _ in COLUMNS[:4]]
KEY_COLUMNS = ANALYSIS_COLUMNS[:2]
UTILIZATION_COLUMNS = ANALYSIS_COLUMNS[2:]


def load_server_usage(csv_path: Path) -> pd.DataFrame:
    """讀取無標題列的原始 CSV，保留分析所需的四欄。"""
    rows = []
    with csv_path.open(encoding="utf-8-sig", newline="") as csv_file:
        reader = csv.reader(csv_file, strict=True)
        for row_number, row in enumerate(reader, start=1):
            # 選欄前先確認整列的欄數，以免遺漏欄數異常。
            if len(row) != len(COLUMNS):
                raise ValueError(f"第 {row_number} 筆有 {len(row)} 欄，預期 {len(COLUMNS)} 欄。")
            values = [cell.strip() for cell in row[:len(ANALYSIS_COLUMNS)]]
            if row_number == 1 and [value.casefold() for value in values] == ANALYSIS_COLUMNS:
                raise ValueError("第一列是標題列，請確認是否使用原始 server_usage.csv。")
            rows.append(values)

    if not rows:
        raise ValueError("原始 CSV 沒有資料。")

    # 先以文字保存空白與原始數字，交由清理程式辨別缺失值和無效值。
    return pd.DataFrame(rows, columns=ANALYSIS_COLUMNS, dtype="string")

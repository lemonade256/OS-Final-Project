import argparse
import csv
import re
from pathlib import Path
from tempfile import TemporaryDirectory

import pandas as pd

from .data_loader import ANALYSIS_COLUMNS, KEY_COLUMNS, UTILIZATION_COLUMNS, load_server_usage


def parse_integer(text: str) -> int | None:
    # 用整數直接解析時間與 ID，避免把小數截斷或把 ID 轉為浮點數。
    if not re.fullmatch(r"[+-]?[0-9]+", text):
        return None
    try:
        value = int(text)
    except ValueError:
        return None
    if -(2**63) <= value < 2**63:
        return value
    return None


def clean_server_usage(raw_data: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, int]]:
    """驗證各欄後保留可用的測量，並記錄缺失值、無效值與筆數。"""
    numeric_data = pd.DataFrame(index=raw_data.index)
    summary = {"rows_before": len(raw_data)}

    # 分別計算空白與無效值，保留真實的 0%，也不自行補值。
    for name in ANALYSIS_COLUMNS:
        text = raw_data[name]
        missing = text.eq("")
        if name in KEY_COLUMNS:
            values = pd.Series(
                pd.array([parse_integer(value) for value in text], dtype="Int64"),
                index=text.index,
            )
        else:
            values = pd.to_numeric(text, errors="coerce").astype("Float64")
            values = values.where(values.between(0, 100))
        numeric_data[name] = values
        summary[f"{name}_missing_before"] = int(missing.sum())
        summary[f"{name}_invalid_before"] = int((values.isna() & ~missing).sum())

    # 四欄中至少要有可辨識的測量鍵，以及一個有效的使用率。
    valid_key = numeric_data[KEY_COLUMNS].notna().all(axis=1)
    has_utilization = numeric_data[UTILIZATION_COLUMNS].notna().any(axis=1)
    summary["rows_removed_bad_key"] = int((~valid_key).sum())
    summary["rows_removed_no_valid_utilization"] = int((valid_key & ~has_utilization).sum())
    usable_data = numeric_data.loc[valid_key & has_utilization]

    # 相同四欄只留一筆。同機同時但使用率不同的紀錄保留並回報。
    cleaned = usable_data.drop_duplicates(ignore_index=True)
    summary["duplicate_rows_removed"] = len(usable_data) - len(cleaned)
    summary["rows_after"] = len(cleaned)
    summary["rows_removed_total"] = len(raw_data) - len(cleaned)
    summary["rows_with_repeated_keys_after"] = int(
        cleaned.duplicated(subset=KEY_COLUMNS, keep=False).sum()
    )
    for name in UTILIZATION_COLUMNS:
        summary[f"{name}_missing_after"] = int(cleaned[name].isna().sum())
    summary["rows_with_both_utilization_after"] = int(
        cleaned[UTILIZATION_COLUMNS].notna().all(axis=1).sum()
    )
    return cleaned, summary


def summarize_utilization(
    cleaned: pd.DataFrame, columns: list[str] | None = None
) -> pd.DataFrame:
    if columns is None:
        columns = UTILIZATION_COLUMNS
    # Pandas 各欄統計會略過缺失值，std 採樣本標準差（ddof=1）。
    statistics = cleaned[columns].agg(["count", "mean", "median", "std", "min", "max"]).T
    statistics["count"] = statistics["count"].astype(int)
    return statistics.rename_axis("metric").reset_index()


def write_outputs(input_path, project_root, cleaned, summary, statistics):
    counts = pd.DataFrame(summary.items(), columns=["metric", "value"])
    tables = {
        project_root / "data/processed/server_usage_clean.csv": cleaned,
        project_root / "outputs/tables/cleaning_summary.csv": counts,
        project_root / "outputs/tables/basic_utilization_stats.csv": statistics,
    }
    if any(path.resolve() == input_path.resolve() for path in tables):
        raise ValueError("原始 CSV 的位置與輸出檔案重疊。")

    # 先寫完所有暫存檔再更新輸出，避免寫入中斷時留下半份 CSV。
    with TemporaryDirectory(dir=project_root) as directory:
        staging_path = Path(directory)
        for path, table in tables.items():
            path.parent.mkdir(parents=True, exist_ok=True)
            table.to_csv(staging_path / path.name, index=False)
        for path in tables:
            (staging_path / path.name).replace(path)
    return tables.keys()


def main():
    parser = argparse.ArgumentParser(description="讀取並清理 Alibaba 2017 的 server_usage.csv。")
    parser.add_argument("csv_path", type=Path, help="無標題列的原始 CSV 路徑")
    args = parser.parse_args()
    project_root = Path(__file__).resolve().parents[1]

    try:
        raw_data = load_server_usage(args.csv_path)
        cleaned, summary = clean_server_usage(raw_data)
        statistics = summarize_utilization(cleaned)
        paths = write_outputs(args.csv_path, project_root, cleaned, summary, statistics)
    except (OSError, csv.Error, ValueError) as error:
        parser.exit(1, f"清理失敗：{error}\n")

    print(f"清理前 {summary['rows_before']:,} 筆，清理後 {summary['rows_after']:,} 筆。")
    print(f"移除 {summary['rows_removed_total']:,} 筆，其中四欄重複 {summary['duplicate_rows_removed']:,} 筆。")
    print("基本統計（使用率以 % 記錄）")
    print(statistics.round(4).to_string(index=False))
    for path in paths:
        print(path.relative_to(project_root))


if __name__ == "__main__":
    main()

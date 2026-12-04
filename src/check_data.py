import argparse
import csv
from collections import Counter
from math import isfinite
from pathlib import Path


# 欄位順序與型態來自 Alibaba Cluster Trace 2017 的官方 schema.csv。
# 欄位名稱沿用 PROJECT_PLAN.md，供後續程式讀取無標題列的 CSV。
COLUMNS = (
    ("timestamp", int),
    ("machine_id", int),
    ("cpu_util_percent", float),
    ("mem_util_percent", float),
    ("disk_util_percent", float),
    ("load_1", float),
    ("load_5", float),
    ("load_15", float),
)


def find_row_issues(row):
    """檢查一筆資料的欄數與必填數值。"""
    if len(row) != len(COLUMNS):
        return [f"有 {len(row)} 欄，預期 {len(COLUMNS)} 欄"]

    issues = []
    for cell, (name, convert) in zip(row, COLUMNS):
        if not cell.strip():
            issues.append(f"{name} 為空白")
            continue
        try:
            value = convert(cell)
        except ValueError:
            issues.append(f"{name} 沒有有效的 {convert.__name__} 值")
            continue
        if convert is float and not isfinite(value):
            issues.append(f"{name} 必須是有限數值")
    return issues


def check_rows(csv_file):
    """逐列統計欄數及異常筆數，並保留第一筆異常的內容說明。"""
    reader = csv.reader(csv_file, strict=True)
    row_count = 0
    column_counts = Counter()
    invalid_rows = 0
    first_issue = None

    # 第一列也納入檢查。逐列統計可在發現異常後繼續確認全檔的欄數。
    for row_count, row in enumerate(reader, start=1):
        column_counts[len(row)] += 1
        issues = find_row_issues(row)
        if issues:
            invalid_rows += 1
            if first_issue is None:
                first_issue = (row_count, issues)

    if row_count == 0:
        raise ValueError("CSV 沒有資料。")
    return {
        "row_count": row_count,
        "column_counts": column_counts,
        "invalid_rows": invalid_rows,
        "first_issue": first_issue,
    }


def main():
    parser = argparse.ArgumentParser(description="檢查 Alibaba 2017 的 server_usage.csv。")
    parser.add_argument("csv_path", type=Path, help="server_usage.csv 的路徑")
    args = parser.parse_args()
    csv_path = args.csv_path

    # 以唯讀模式開啟資料。逐列檢查時，記憶體只需保留目前的一列。
    try:
        size_bytes = csv_path.stat().st_size
        with csv_path.open(encoding="utf-8-sig", newline="") as csv_file:
            report = check_rows(csv_file)
    except FileNotFoundError:
        parser.exit(1, f"檔案不存在：{csv_path}\n")
    except (OSError, csv.Error, ValueError) as error:
        parser.exit(1, f"檢查失敗：{error}\n")

    print(f"資料檔案：{csv_path.resolve()}")
    print(f"檔案大小：{size_bytes:,} bytes（{size_bytes / 1024**2:.2f} MiB）")
    print(f"資料筆數：{report['row_count']:,}")
    first_issue = report["first_issue"]
    if first_issue and first_issue[0] == 1:
        print("標題列：第一列不符資料格式，須查看原始內容確認。")
    else:
        print("標題列：無，第一列即為資料。")

    print(f"欄位數（預期 {len(COLUMNS)} 欄）：")
    for width, count in sorted(report["column_counts"].items()):
        print(f"  {width} 欄：{count:,} 筆")
    print("預期欄位順序：" + ", ".join(name for name, _ in COLUMNS))

    if first_issue:
        row_number, issues = first_issue
        print(f"Schema 檢查：{report['invalid_rows']:,} 筆不符欄數或必填型態。")
        print(f"第一筆異常在第 {row_number:,} 筆：" + "、".join(issues) + "。")
        return 1

    print("Schema 檢查：每筆的欄數與必填型態皆符合。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

from pathlib import Path

from .utilization_analysis import run_utilization_analysis, run_utilization_cli


MEMORY_COLUMN = "mem_util_percent"
MEMORY_PERCENTILES = (25, 50, 75, 90, 95, 99)


def run_memory_analysis(csv_path: Path, project_root: Path):
    return run_utilization_analysis(
        csv_path,
        project_root,
        MEMORY_COLUMN,
        "Memory",
        percentiles=MEMORY_PERCENTILES,
        include_machine_variation=True,
    )


def main() -> None:
    # 從清理後的資料分析記憶體使用率，並輸出統計表與圖片。
    run_utilization_cli(
        MEMORY_COLUMN, "Memory", percentiles=MEMORY_PERCENTILES, include_machine_variation=True
    )


if __name__ == "__main__":
    main()

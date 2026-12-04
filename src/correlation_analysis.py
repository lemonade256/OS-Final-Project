import argparse
from pathlib import Path
from tempfile import TemporaryDirectory

import matplotlib
import pandas as pd
from matplotlib import pyplot as plt

from .data_loader import UTILIZATION_COLUMNS


matplotlib.use("Agg")
CPU_COLUMN, MEMORY_COLUMN = UTILIZATION_COLUMNS


def load_paired_utilization(csv_path: Path) -> tuple[pd.DataFrame, int]:
    """讀取同一筆觀測的兩種使用率，並計算缺少任一欄的筆數。"""
    data = pd.read_csv(
        csv_path,
        usecols=UTILIZATION_COLUMNS,
        dtype="Float64",
        keep_default_na=False,
        na_values=[""],
    )
    for column in UTILIZATION_COLUMNS:
        if not data[column].dropna().between(0, 100).all():
            raise ValueError(f"{column} 必須在 0% 到 100% 之間。")

    # 整列保留或略過，使 CPU 與記憶體來自同一次觀測。
    paired = data.dropna(subset=UTILIZATION_COLUMNS)
    return paired, len(data) - len(paired)


def calculate_pearson(paired: pd.DataFrame) -> float:
    # Pearson 需要至少兩筆配對，而且兩欄都要有變化。
    if len(paired) < 2:
        raise ValueError("至少需要兩筆完整配對才能計算 Pearson 相關係數。")
    if (paired[UTILIZATION_COLUMNS].nunique() < 2).any():
        raise ValueError("CPU 和記憶體使用率都必須有變化，才能定義 Pearson 相關係數。")
    return float(paired[CPU_COLUMN].corr(paired[MEMORY_COLUMN], method="pearson"))


def save_scatter(paired: pd.DataFrame, coefficient: float, output_path: Path) -> None:
    # 點用低透明度顯示，可看出大量觀測重疊的區域。
    figure, axes = plt.subplots(figsize=(8, 6), layout="constrained")
    axes.scatter(paired[CPU_COLUMN], paired[MEMORY_COLUMN], s=4, alpha=0.10, color="#23748c")
    axes.set(
        title=f"CPU and memory utilization\nPearson r = {coefficient:.3f}  |  n = {len(paired):,}",
        xlabel="CPU utilization (%)",
        ylabel="Memory utilization (%)",
        xlim=(0, 100),
        ylim=(0, 100),
        xticks=range(0, 101, 10),
        yticks=range(0, 101, 10),
    )
    axes.set_axisbelow(True)
    axes.grid(alpha=0.25)
    try:
        figure.savefig(output_path, dpi=180)
    finally:
        plt.close(figure)


def run_correlation_analysis(csv_path: Path, project_root: Path):
    paired, excluded = load_paired_utilization(csv_path)
    coefficient = calculate_pearson(paired)
    table_path = project_root / "outputs/tables/cpu_memory_correlation.csv"
    figure_path = project_root / "outputs/figures/cpu_memory_scatter.png"
    paths = (table_path, figure_path)
    if any(path.resolve() == csv_path.resolve() for path in paths):
        raise ValueError("輸入的 CSV 路徑與分析輸出重疊。")

    summary = pd.DataFrame([{
        "pearson_r": coefficient,
        "paired_observations": len(paired),
        "excluded_unpaired_observations": excluded,
    }])

    # 先寫好兩份檔案，再移到正式輸出位置。
    with TemporaryDirectory(dir=project_root) as directory:
        staging = Path(directory)
        summary.to_csv(staging / table_path.name, index=False)
        save_scatter(paired, coefficient, staging / figure_path.name)
        for path in paths:
            path.parent.mkdir(parents=True, exist_ok=True)
            (staging / path.name).replace(path)

    return coefficient, len(paired), excluded, paths


def main() -> None:
    parser = argparse.ArgumentParser(description="分析 CPU 與記憶體使用率的 Pearson 相關性。")
    parser.add_argument("csv_path", type=Path, help="Phase 2 產出的清理後 CSV 路徑")
    args = parser.parse_args()
    project_root = Path(__file__).resolve().parents[1]
    try:
        coefficient, paired_count, excluded, paths = run_correlation_analysis(
            args.csv_path, project_root
        )
    except (OSError, TypeError, ValueError) as error:
        parser.exit(1, f"相關性分析失敗：{error}\n")

    print(f"Pearson r = {coefficient:.6f}，配對 {paired_count:,} 筆，略過 {excluded:,} 筆。")
    for path in paths:
        print(path.relative_to(project_root))


if __name__ == "__main__":
    main()

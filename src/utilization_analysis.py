import argparse
from pathlib import Path
from tempfile import TemporaryDirectory

import matplotlib
import pandas as pd
from matplotlib import pyplot as plt

from .data_cleaning import summarize_utilization
from .machine_variation import MACHINE_VARIATION_PERCENTILES, add_machine_variation


# Agg 可直接輸出 PNG，執行分析時不需要開啟繪圖視窗。
matplotlib.use("Agg")

def load_utilization_data(
    csv_path: Path, column: str, resource: str, *, include_timestamp: bool = False
) -> pd.DataFrame:
    """從清理後的 CSV 讀取機器 ID 與指定的使用率欄位。"""
    fields = {"machine_id": "Int64", column: "Float64"}
    if include_timestamp:
        fields["timestamp"] = "Int64"
    data = pd.read_csv(
        csv_path,
        usecols=list(fields),
        dtype=fields,
        keep_default_na=False,
        na_values=[""],
    )
    if data["machine_id"].isna().any():
        raise ValueError("清理後的資料含有空白的 machine_id，請重新檢查 Phase 2 輸出。")
    if include_timestamp and data["timestamp"].isna().any():
        raise ValueError("清理後的資料含有空白的 timestamp，請重新檢查 Phase 2 輸出。")
    if not data[column].dropna().between(0, 100).all():
        raise ValueError(f"{resource} 使用率必須在 0% 到 100% 之間。")
    return data


def summarize_machines(
    data: pd.DataFrame, column: str, quantiles: dict[str, float] | None = None
) -> pd.DataFrame:
    # 每台機器的平均值只使用該機器的有效觀測值；平均值相同時依機器 ID 排序。
    mean_column = f"mean_{column}"
    grouped = data.groupby("machine_id")[column]
    machines = grouped.agg(["mean", "count"]).rename(
        columns={"mean": mean_column, "count": "observation_count"}
    )
    if quantiles:
        probabilities = list(quantiles.values())
        machine_quantiles = grouped.quantile(probabilities, interpolation="linear")
        machine_quantiles = machine_quantiles.unstack().loc[:, probabilities]
        machine_quantiles.columns = list(quantiles)
        machines = machines.join(machine_quantiles)
    machines = machines.reset_index()
    machines = machines.sort_values(
        [mean_column, "machine_id"], ascending=[False, True], ignore_index=True
    )
    machines.insert(0, "rank", range(1, len(machines) + 1))
    return machines


def save_histogram(data: pd.DataFrame, column: str, resource: str, output_path: Path) -> None:
    # 固定每組 5 個百分點，讓同一區間的觀測筆數可直接比較。
    figure, axes = plt.subplots(figsize=(9, 4.6), layout="constrained")
    axes.hist(data[column], bins=range(0, 101, 5), color="#23748c", edgecolor="white")
    axes.set(
        title=f"{resource} utilization distribution",
        xlabel=f"{resource} utilization (%)",
        ylabel="Number of observations",
        xlim=(0, 100),
        xticks=range(0, 101, 10),
    )
    axes.set_axisbelow(True)
    axes.grid(axis="y", alpha=0.25)
    try:
        figure.savefig(output_path, dpi=180)
    finally:
        plt.close(figure)


def save_machine_comparison(
    machines: pd.DataFrame, column: str, resource: str, output_path: Path
) -> None:
    # 每個點代表一台機器，排名與 machine_id 的對照儲存在統計表。
    figure, axes = plt.subplots(figsize=(9, 4.6), layout="constrained")
    axes.scatter(machines["rank"], machines[f"mean_{column}"], color="#23748c", s=12)
    rank_margin = max(1, round(len(machines) * 0.02))
    axes.set(
        title=f"Mean {resource} utilization by machine",
        xlabel="Machine rank (highest mean first)",
        ylabel=f"Mean {resource} utilization (%)",
        xlim=(1 - rank_margin, len(machines) + rank_margin),
    )
    axes.set_ylim(bottom=0)
    axes.set_axisbelow(True)
    axes.grid(axis="y", alpha=0.25)
    try:
        figure.savefig(output_path, dpi=180)
    finally:
        plt.close(figure)


def run_utilization_analysis(
    csv_path: Path,
    project_root: Path,
    column: str,
    resource: str,
    *,
    percentiles: tuple[int, ...] = (),
    include_machine_variation: bool = False,
):
    cleaned = load_utilization_data(
        csv_path, column, resource, include_timestamp=include_machine_variation
    )
    observations = cleaned.dropna(subset=[column])
    if observations.empty:
        raise ValueError(f"清理後的資料沒有有效的 {resource} 使用率。")

    statistics = summarize_utilization(observations, columns=[column])
    quantiles = {f"p{level}": level / 100 for level in percentiles}
    if quantiles:
        overall_quantiles = observations[column].quantile(
            list(quantiles.values()), interpolation="linear"
        )
        for label, probability in quantiles.items():
            statistics[label] = overall_quantiles.loc[probability]
    machine_quantiles = quantiles.copy()
    if include_machine_variation:
        for level in MACHINE_VARIATION_PERCENTILES:
            machine_quantiles.setdefault(f"p{level:02}", level / 100)
    machines = summarize_machines(observations, column, machine_quantiles)
    if include_machine_variation:
        machines = add_machine_variation(cleaned, observations, machines, column)
    skipped = len(cleaned) - len(observations)
    prefix = resource.lower()
    table_dir = project_root / "outputs/tables"
    figure_dir = project_root / "outputs/figures"
    stats_path = table_dir / f"{prefix}_utilization_stats.csv"
    machines_path = table_dir / f"machine_mean_{prefix}_utilization.csv"
    histogram_path = figure_dir / f"{prefix}_utilization_histogram.png"
    comparison_path = figure_dir / f"machine_mean_{prefix}_utilization.png"
    paths = (stats_path, machines_path, histogram_path, comparison_path)

    if any(path.resolve() == csv_path.resolve() for path in paths):
        raise ValueError("輸入的 CSV 路徑與分析輸出重疊。")

    # 先產生完整的圖表與統計表，再發布到正式輸出路徑。
    with TemporaryDirectory(dir=project_root) as directory:
        staging = Path(directory)
        statistics.to_csv(staging / stats_path.name, index=False)
        machines.to_csv(staging / machines_path.name, index=False)
        save_histogram(observations, column, resource, staging / histogram_path.name)
        save_machine_comparison(machines, column, resource, staging / comparison_path.name)
        for path in paths:
            path.parent.mkdir(parents=True, exist_ok=True)
            (staging / path.name).replace(path)

    return statistics, machines, skipped, paths


def run_utilization_cli(
    column: str,
    resource: str,
    *,
    percentiles: tuple[int, ...] = (),
    include_machine_variation: bool = False,
) -> None:
    parser = argparse.ArgumentParser(description=f"分析清理後的 {resource} 使用率。")
    parser.add_argument("csv_path", type=Path, help="Phase 2 產出的清理後 CSV 路徑")
    args = parser.parse_args()
    project_root = Path(__file__).resolve().parents[1]

    try:
        statistics, machines, skipped, paths = run_utilization_analysis(
            args.csv_path,
            project_root,
            column,
            resource,
            percentiles=percentiles,
            include_machine_variation=include_machine_variation,
        )
    except (OSError, TypeError, ValueError) as error:
        parser.exit(1, f"{resource} 分析失敗：{error}\n")

    print(f"有效 {resource} 觀測 {statistics.at[0, 'count']:,} 筆，略過 {resource} 空值 {skipped:,} 筆。")
    print(f"納入 {len(machines):,} 台有有效 {resource} 觀測的機器。")
    print(statistics.round(4).to_string(index=False))
    for path in paths:
        print(path.relative_to(project_root))

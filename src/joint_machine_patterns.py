import argparse
from pathlib import Path
from tempfile import TemporaryDirectory

import pandas as pd
from matplotlib import pyplot as plt

from .utilization_patterns import INK, style_axes


CPU_MEDIAN = "cpu_median_percent"
MEMORY_MEDIAN = "memory_median_percent"
GROUPS = {
    (False, False): ("low_cpu_low_memory", "Low CPU / Low memory", "#25747c"),
    (True, False): ("high_cpu_low_memory", "High CPU / Low memory", "#9e5414"),
    (False, True): ("low_cpu_high_memory", "Low CPU / High memory", "#6b4ea1"),
    (True, True): ("high_cpu_high_memory", "High CPU / High memory", "#21558c"),
}


def read_machine_patterns(csv_path: Path, median_column: str, count_column: str) -> pd.DataFrame:
    machines = pd.read_csv(
        csv_path,
        usecols=["machine_id", "p50", "observation_count"],
        dtype={"machine_id": "Int64", "p50": "float64", "observation_count": "Int64"},
    )
    if machines["machine_id"].isna().any() or machines["machine_id"].duplicated().any():
        raise ValueError(f"{csv_path.name} 必須為每台機器提供唯一且有效的 ID。")
    if not machines["p50"].between(0, 100).all():
        raise ValueError(f"{csv_path.name} 的使用率中位數必須在 0% 到 100% 之間。")
    if not machines["observation_count"].fillna(0).gt(0).all():
        raise ValueError(f"{csv_path.name} 的每台機器至少需要一筆有效觀測。")
    return machines.rename(columns={"p50": median_column, "observation_count": count_column})


def save_joint_scatter(
    machines: pd.DataFrame, cpu_cutoff: float, memory_cutoff: float, path: Path
) -> None:
    figure, axes = plt.subplots(figsize=(9.6, 6.4), layout="constrained")
    try:
        style_axes(axes)
        axes.axvline(cpu_cutoff, color="#576778", linestyle="--", linewidth=1)
        axes.axhline(memory_cutoff, color="#576778", linestyle="--", linewidth=1)
        for key, label, color in GROUPS.values():
            group = machines.loc[machines["group"].eq(key)]
            axes.scatter(
                group[CPU_MEDIAN], group[MEMORY_MEDIAN],
                color=color, s=18, alpha=0.7, linewidths=0,
                label=f"{label} ({len(group):,})",
            )
        axes.set(
            xlabel="CPU utilization median per machine (%)",
            ylabel="Memory utilization median per machine (%)",
            xlim=(0, min(100, max(10, float(machines[CPU_MEDIAN].max()) + 5))),
            ylim=(0, 100),
        )
        axes.set_title(
            f"One point per machine | CPU split: {cpu_cutoff:.2f}% | "
            f"Memory split: {memory_cutoff:.2f}%",
            color=INK, fontsize=10, pad=12,
        )
        figure.suptitle("CPU and memory usage by machine", color=INK, fontsize=19, weight="bold")
        axes.legend(loc="upper left", ncols=2, frameon=True, framealpha=0.95, fontsize=9)
        figure.savefig(path, dpi=185, facecolor="white")
    finally:
        plt.close(figure)


def run_joint_analysis(cpu_path: Path, memory_path: Path, project_root: Path):
    cpu = read_machine_patterns(cpu_path, CPU_MEDIAN, "cpu_observations")
    memory = read_machine_patterns(memory_path, MEMORY_MEDIAN, "memory_observations")
    machines = cpu.merge(memory, on="machine_id", validate="one_to_one").sort_values("machine_id")
    if machines.empty:
        raise ValueError("CPU 與記憶體分類表沒有可配對的機器。")

    cpu_cutoff = float(machines[CPU_MEDIAN].median())
    memory_cutoff = float(machines[MEMORY_MEDIAN].median())
    machines["cpu_high"] = machines[CPU_MEDIAN].ge(cpu_cutoff)
    machines["memory_high"] = machines[MEMORY_MEDIAN].ge(memory_cutoff)
    machines["group"] = [
        GROUPS[flags][0]
        for flags in zip(machines["cpu_high"], machines["memory_high"], strict=True)
    ]

    group_order = [key for key, _, _ in GROUPS.values()]
    counts = machines["group"].value_counts().reindex(group_order, fill_value=0)
    summary = counts.rename_axis("group").reset_index(name="machines").assign(
        share_percent=lambda table: 100 * table["machines"] / len(machines),
        cpu_cutoff_percent=cpu_cutoff,
        memory_cutoff_percent=memory_cutoff,
        paired_machines=len(machines),
        cpu_only_machines=len(cpu) - len(machines),
        memory_only_machines=len(memory) - len(machines),
    )

    paths = tuple(project_root / "outputs" / path for path in (
        "tables/cpu_memory_machine_patterns.csv",
        "tables/cpu_memory_machine_groups.csv",
        "figures/cpu_memory_machine_quadrants.png",
    ))
    inputs = {cpu_path.resolve(), memory_path.resolve()}
    if any(path.resolve() in inputs for path in paths):
        raise ValueError("輸入的分類表路徑與分析輸出重疊。")

    with TemporaryDirectory(dir=project_root) as directory:
        staging = Path(directory)
        machines.to_csv(staging / paths[0].name, index=False)
        summary.to_csv(staging / paths[1].name, index=False)
        save_joint_scatter(machines, cpu_cutoff, memory_cutoff, staging / paths[2].name)
        for path in paths:
            path.parent.mkdir(parents=True, exist_ok=True)
            (staging / path.name).replace(path)

    return summary, paths


def main() -> None:
    parser = argparse.ArgumentParser(description="依機器 ID 合併 CPU 與記憶體使用率的中位數，進行四象限比較。")
    parser.add_argument("cpu_csv", type=Path, help="src.cpu_patterns 產出的分類 CSV")
    parser.add_argument("memory_csv", type=Path, help="src.memory_patterns 產出的分類 CSV")
    args = parser.parse_args()
    project_root = Path(__file__).resolve().parents[1]
    try:
        summary, paths = run_joint_analysis(args.cpu_csv, args.memory_csv, project_root)
    except (OSError, TypeError, ValueError) as error:
        parser.exit(1, f"雙資源逐台比較失敗：{error}\n")
    print(summary.round(4).to_string(index=False))
    for path in paths:
        print(path.relative_to(project_root))


if __name__ == "__main__":
    main()

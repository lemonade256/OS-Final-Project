import argparse
from pathlib import Path
from tempfile import TemporaryDirectory

import pandas as pd
from matplotlib import font_manager, rc_context
from matplotlib import pyplot as plt
from matplotlib.lines import Line2D

from .machine_variation import SAMPLE_INTERVAL_SECONDS
from .utilization_analysis import load_utilization_data, summarize_machines


WINDOW_SECONDS = 12 * 3600
AXES = ["iqr_pp", "p50"]
BUSY = "長期繁忙"
IDLE = "多數閒置"
VARIABLE = "高度波動"
COLORS = {BUSY: "#a25016", IDLE: "#117a75", VARIABLE: "#6653a0"}
INK = "#202938"
MUTED = "#4b5563"


def classify_machines(machines: pd.DataFrame) -> tuple[pd.DataFrame, float, float]:
    result = machines.copy()
    result["iqr_pp"] = result["p75"] - result["p25"]
    median_cutoff = float(result["p50"].median())
    iqr_cutoff = float(result["iqr_pp"].quantile(0.75, interpolation="linear"))
    result["category"] = IDLE
    result.loc[result["p50"].ge(median_cutoff), "category"] = BUSY
    result.loc[result["iqr_pp"].ge(iqr_cutoff), "category"] = VARIABLE
    return result, median_cutoff, iqr_cutoff


def complete_window(observations: pd.DataFrame, start: int) -> tuple[pd.DataFrame, pd.Index]:
    ticks = range(start, start + WINDOW_SECONDS, SAMPLE_INTERVAL_SECONDS)
    window = observations.loc[observations["timestamp"].isin(ticks)].copy()
    coverage = window.groupby("machine_id")["timestamp"].agg(["size", "nunique"])
    eligible = coverage.index[coverage["size"].eq(len(ticks)) & coverage["nunique"].eq(len(ticks))]
    return window, eligible


def select_representatives(machines: pd.DataFrame, eligible: pd.Index) -> pd.DataFrame:
    result = machines.copy()
    result["complete_12h"] = result["machine_id"].isin(eligible)
    result["representative_order"] = pd.Series(pd.NA, index=result.index, dtype="Int64")
    for category in COLORS:
        group = result.loc[result["category"].eq(category)].sort_values(["p50", "machine_id"])
        middle = len(group) // 2
        bands = (("較低中位數", group.iloc[:middle]), ("較高中位數", group.iloc[middle:]))
        for order, (label, band) in enumerate(bands, start=1):
            eligible_members = band.loc[band["complete_12h"]]
            if eligible_members.empty:
                raise ValueError(f"{category}組的{label}區缺少完整 12 小時觀測的機器。")
            points = band[AXES]
            center = points.median()
            spread = points.quantile(0.75) - points.quantile(0.25)
            scale = spread.where(spread.gt(0), 1.0)
            distance = (((points - center) / scale) ** 2).sum(axis="columns").pow(0.5)
            result.loc[band.index, "within_category_median_band"] = label
            result.loc[band.index, "distance_to_band_center"] = distance
            candidates = eligible_members.assign(distance=distance)
            nearest = candidates.sort_values(["distance", "machine_id"]).index[0]
            result.at[nearest, "representative_order"] = order
    return result


def style_axes(axes) -> None:
    axes.spines[["top", "right"]].set_visible(False)
    for side in ("left", "bottom"):
        axes.spines[side].set_color("#a7b0bd")
    axes.grid(color="#dbe1e8", linewidth=0.7, alpha=0.75)
    axes.set_axisbelow(True)
    axes.tick_params(colors=MUTED, labelsize=10, length=3)


def save_scatter(
    machines: pd.DataFrame, y_cutoff: float, x_cutoff: float, label: str, path: Path
) -> None:
    figure, axes = plt.subplots(figsize=(11.5, 7.3))
    figure.subplots_adjust(left=0.105, right=0.965, bottom=0.165, top=0.79)
    figure.text(0.105, 0.94, f"各台機器的 {label} 集中趨勢與波動", fontsize=23, color=INK, weight="bold")
    figure.text(0.105, 0.885, f"每個點代表一台機器，共 {len(machines):,} 台。", fontsize=12, color=MUTED)

    x_min = -0.3  # 留出標記空間，使接近 0 的機器不會被左側座標軸截斷。
    x_max = max(float(machines["iqr_pp"].max()) * 1.07, x_cutoff + 1)
    y_max = max(float(machines["p50"].max()) * 1.1, y_cutoff + 1)
    style_axes(axes)
    axes.axvspan(x_cutoff, x_max, color=COLORS[VARIABLE], alpha=0.055, lw=0)
    axes.fill_between([x_min, x_cutoff], y_cutoff, y_max, color=COLORS[BUSY], alpha=0.045, lw=0)
    axes.fill_between([x_min, x_cutoff], 0, y_cutoff, color=COLORS[IDLE], alpha=0.045, lw=0)
    axes.axvline(x_cutoff, color="#676176", linestyle="--", linewidth=1.2)
    axes.hlines(y_cutoff, x_min, x_cutoff, color="#676176", linestyle="--", linewidth=1.2)

    for category, color in COLORS.items():
        group = machines.loc[machines["category"].eq(category)]
        axes.scatter(group["iqr_pp"], group["p50"], color=color, alpha=0.67, s=20,
                     linewidths=0, label=f"{category}  {len(group):,} 台", zorder=3)
    selected = machines.loc[machines["representative_order"].notna()]
    axes.scatter(selected["iqr_pp"], selected["p50"], facecolors="none", edgecolors=INK,
                 s=90, linewidths=1.3, label="代表機器", zorder=4)
    handles, labels = axes.get_legend_handles_labels()
    figure.legend(handles, labels, loc="upper left", bbox_to_anchor=(0.097, 0.866),
                  frameon=False, ncols=4, labelcolor=INK, fontsize=11)
    axes.set(xlim=(x_min, x_max), ylim=(0, y_max), xlabel=f"單機 {label} 使用率四分位距（百分點）",
             ylabel=f"單機 {label} 使用率中位數（%）")
    axes.xaxis.label.set_size(12)
    axes.yaxis.label.set_size(12)
    figure.text(0.105, 0.067, f"虛線分界為全體機器 IQR 的第 75 百分位（{x_cutoff:.2f} 百分點）"
                f"及全體機器 {label} 中位數的中位數（{y_cutoff:.2f}%）。", fontsize=10, color=MUTED)
    try:
        figure.savefig(path, dpi=205, facecolor="white")
    finally:
        plt.close(figure)


def save_timelines(
    machines: pd.DataFrame, window: pd.DataFrame, start: int, column: str, label: str, path: Path
) -> None:
    selected = machines.loc[machines["representative_order"].notna()]
    figure, panels = plt.subplots(3, 2, figsize=(13, 9.5), sharex=True, sharey=True)
    figure.subplots_adjust(left=0.087, right=0.966, bottom=0.13, top=0.81, wspace=0.12, hspace=0.49)
    figure.text(0.087, 0.94, f"六台代表機器的 12 小時 {label} 使用率", fontsize=23, color=INK, weight="bold")
    figure.text(0.087, 0.898, "每列為同一分類，左為較低中位數代表，右為較高中位數代表。每台每 5 分鐘取樣，共 144 筆。",
                fontsize=12, color=MUTED)
    figure.legend(handles=[
        Line2D([], [], color=MUTED, lw=1.6, label=f"{label} 使用率"),
        Line2D([], [], color=MUTED, lw=1.1, ls="--", label="使用率中位數"),
        Line2D([], [], color=MUTED, lw=8, alpha=0.18, label="P25 至 P75"),
    ], loc="upper left", bbox_to_anchor=(0.08, 0.888), frameon=False, ncols=3,
        labelcolor=INK, fontsize=10)

    for row, (category, color) in zip(panels, COLORS.items(), strict=True):
        representatives = selected.loc[selected["category"].eq(category)].sort_values("representative_order")
        for axes, machine in zip(row, representatives.itertuples(index=False), strict=True):
            series = window.loc[window["machine_id"].eq(machine.machine_id)].sort_values("timestamp")
            hours = (series["timestamp"] - start) / 3600
            quartiles = series[column].quantile([0.25, 0.5, 0.75], interpolation="linear")
            style_axes(axes)
            axes.axhspan(quartiles.loc[0.25], quartiles.loc[0.75], color=color, alpha=0.12, lw=0)
            axes.axhline(quartiles.loc[0.5], color=color, alpha=0.80, linestyle="--", linewidth=1.0)
            axes.plot(hours, series[column], color=color, linewidth=1.45)
            axes.set_title(f"{category}  ·  機器 {machine.machine_id}", loc="left",
                           color=INK, fontsize=12, weight="bold")
            axes.set_title(f"中位數 {quartiles.loc[0.5]:.2f}%", loc="right", color=MUTED, fontsize=10)
            axes.set(xlim=(0, 12), ylim=(0, 100), xticks=range(0, 13, 2), yticks=range(0, 101, 25))

    end = start + WINDOW_SECONDS
    last_tick = end - SAMPLE_INTERVAL_SECONDS
    figure.supylabel(f"{label} 使用率（%）", x=0.026, y=0.46, fontsize=12, color=INK)
    figure.supxlabel("自共同起點起算的時間（小時）", y=0.078, fontsize=12, color=INK)
    figure.text(0.087, 0.033, f"觀測窗從相對時間 {start:,} 秒起算，至 {end:,} 秒前。"
                f"最後取樣在 {last_tick:,} 秒，即第 11 小時 55 分。", color=MUTED, fontsize=10)
    try:
        figure.savefig(path, dpi=205, facecolor="white")
    finally:
        plt.close(figure)


def run_utilization_patterns(csv_path: Path, project_root: Path, column: str, prefix: str, label: str):
    cleaned = load_utilization_data(csv_path, column, label, include_timestamp=True)
    observations = cleaned.dropna(subset=[column])
    if observations.empty:
        raise ValueError(f"清理後的資料沒有有效的 {label} 使用率。")

    machines = summarize_machines(observations, column, {"p25": 0.25, "p50": 0.5, "p75": 0.75})
    machines, median_cutoff, iqr_cutoff = classify_machines(machines)
    start = int(cleaned["timestamp"].min())
    window, eligible = complete_window(observations, start)
    machines = select_representatives(machines, eligible)
    paths = tuple(project_root / "outputs" / path for path in (
        f"tables/{prefix}_machine_patterns.csv",
        f"figures/{prefix}_median_iqr_scatter.png",
        f"figures/{prefix}_representative_12h.png",
    ))
    if any(path.resolve() == csv_path.resolve() for path in paths):
        raise ValueError("輸入的 CSV 路徑與分析輸出重疊。")

    available_fonts = font_manager.get_font_names()
    preferred = ("Microsoft JhengHei", "Noto Sans TC", "Noto Sans CJK TC", "PingFang TC")
    font = next((name for name in preferred if name in available_fonts), None)
    if font is None:
        raise ValueError("找不到繪圖所需的繁體中文字型，例如 Noto Sans TC。")

    with TemporaryDirectory(dir=project_root) as directory, rc_context({"font.family": font}):
        staging = Path(directory)
        machines.to_csv(staging / paths[0].name, index=False, encoding="utf-8-sig")
        save_scatter(machines, median_cutoff, iqr_cutoff, label, staging / paths[1].name)
        save_timelines(machines, window, start, column, label, staging / paths[2].name)
        for path in paths:
            path.parent.mkdir(parents=True, exist_ok=True)
            (staging / path.name).replace(path)

    return machines, median_cutoff, iqr_cutoff, paths


def run_patterns_cli(column: str, prefix: str, label: str) -> None:
    parser = argparse.ArgumentParser(description=f"分析單機 {label} 集中趨勢、波動及 12 小時變化。")
    parser.add_argument("csv_path", type=Path, help="Phase 2 的清理後 CSV 路徑")
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    try:
        machines, median_cutoff, iqr_cutoff, paths = run_utilization_patterns(
            args.csv_path, root, column, prefix, label
        )
    except (OSError, TypeError, ValueError) as error:
        parser.exit(1, f"{label} 分類分析失敗：{error}\n")
    print(f"{label} 中位數分界 {median_cutoff:.4f}%，IQR 分界 {iqr_cutoff:.4f} 百分點。")
    for category in COLORS:
        group = machines.loc[machines["category"].eq(category)]
        selected = group.loc[group["representative_order"].notna()].sort_values("representative_order")
        ids = "、".join(selected["machine_id"].astype(str))
        print(f"{category} {len(group):,} 台，代表機器 {ids}。")
    for path in paths:
        print(path.relative_to(root))

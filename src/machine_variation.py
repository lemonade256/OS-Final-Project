import pandas as pd


SAMPLE_INTERVAL_SECONDS = 300
MACHINE_VARIATION_PERCENTILES = (1, 5, 10, 25, 50, 75, 95, 99)


def summarize_five_minute_changes(observations: pd.DataFrame, column: str) -> pd.DataFrame:
    """比較同一機器唯一且有效的時間點，相隔 300 秒才成對。"""
    repeated = observations.duplicated(["machine_id", "timestamp"], keep=False)
    repeated_counts = repeated.groupby(observations["machine_id"]).sum()
    coverage = repeated_counts.to_frame("repeated_timestamp_observation_count")

    ordered = observations.loc[~repeated].sort_values(["machine_id", "timestamp"])
    grouped = ordered.groupby("machine_id")
    elapsed = grouped["timestamp"].diff()
    adjacent = elapsed.eq(SAMPLE_INTERVAL_SECONDS).fillna(False)
    other_intervals = elapsed.notna() & ~adjacent
    coverage["other_interval_pair_count"] = (
        other_intervals.groupby(ordered["machine_id"])
        .sum()
        .reindex(coverage.index, fill_value=0)
    )

    changes = grouped[column].diff().loc[adjacent]
    machine_ids = ordered.loc[adjacent, "machine_id"]
    absolute = changes.abs().groupby(machine_ids)
    summary = absolute.agg(
        five_minute_pair_count="size",
        mean_abs_5m_change_pp="mean",
        median_abs_5m_change_pp="median",
        max_abs_5m_change_pp="max",
    )
    summary["p95_abs_5m_change_pp"] = absolute.quantile(0.95, interpolation="linear")
    summary["max_5m_increase_pp"] = changes.clip(lower=0).groupby(machine_ids).max()
    summary["max_5m_decrease_pp"] = (-changes).clip(lower=0).groupby(machine_ids).max()
    coverage = coverage.join(summary)
    coverage["five_minute_pair_count"] = (
        coverage["five_minute_pair_count"].fillna(0).astype("Int64")
    )
    return coverage


def add_machine_variation(
    cleaned: pd.DataFrame, observations: pd.DataFrame, machines: pd.DataFrame, column: str
) -> pd.DataFrame:
    machine_stats = machines.set_index("machine_id")
    grouped = observations.groupby("machine_id")
    variation = grouped[column].agg(
        min_util_percent="min",
        max_util_percent="max",
        sample_std_pp="std",
        sample_variance_pp_squared="var",
    )
    means = machine_stats[f"mean_{column}"]
    variation["cv_percent"] = 100 * variation["sample_std_pp"] / means.where(means.gt(0))
    variation["iqr_pp"] = machine_stats["p75"] - machine_stats["p25"]
    variation["range_pp"] = variation["max_util_percent"] - variation["min_util_percent"]
    medians = observations["machine_id"].map(machine_stats["p50"])
    abs_from_median = (observations[column] - medians).abs()
    variation["mad_pp"] = abs_from_median.groupby(observations["machine_id"]).median()
    variation["p95_p05_span_pp"] = machine_stats["p95"] - machine_stats["p05"]
    variation["p99_p01_span_pp"] = machine_stats["p99"] - machine_stats["p01"]
    variation["missing_observation_count"] = (
        cleaned.groupby("machine_id").size().reindex(machine_stats.index)
        - machine_stats["observation_count"]
    )
    variation["first_valid_timestamp_s"] = grouped["timestamp"].min()
    variation["last_valid_timestamp_s"] = grouped["timestamp"].max()
    variation = variation.join(summarize_five_minute_changes(observations, column))
    for metric, rank in (
        ("sample_std_pp", "std_rank"),
        ("cv_percent", "cv_rank"),
        ("iqr_pp", "iqr_rank"),
        ("mean_abs_5m_change_pp", "mean_abs_5m_change_rank"),
    ):
        variation[rank] = variation[metric].rank(method="min", ascending=False).astype("Int64")
    return machines.join(variation, on="machine_id")

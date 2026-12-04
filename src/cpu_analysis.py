from pathlib import Path

from .utilization_analysis import (
    load_utilization_data,
    run_utilization_analysis,
    run_utilization_cli,
)


CPU_COLUMN = "cpu_util_percent"
CPU_PERCENTILES = (25, 50, 75, 90, 95, 99)


def load_cpu_data(csv_path: Path):
    return load_utilization_data(csv_path, CPU_COLUMN, "CPU")


def run_cpu_analysis(csv_path: Path, project_root: Path):
    return run_utilization_analysis(
        csv_path,
        project_root,
        CPU_COLUMN,
        "CPU",
        percentiles=CPU_PERCENTILES,
        include_machine_variation=True,
    )


def main() -> None:
    run_utilization_cli(
        CPU_COLUMN, "CPU", percentiles=CPU_PERCENTILES, include_machine_variation=True
    )


if __name__ == "__main__":
    main()

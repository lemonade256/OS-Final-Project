from pathlib import Path

from .cpu_analysis import CPU_COLUMN
from .utilization_patterns import run_patterns_cli, run_utilization_patterns


def run_cpu_patterns(csv_path: Path, project_root: Path):
    return run_utilization_patterns(csv_path, project_root, CPU_COLUMN, "cpu", "CPU")


def main() -> None:
    run_patterns_cli(CPU_COLUMN, "cpu", "CPU")


if __name__ == "__main__":
    main()

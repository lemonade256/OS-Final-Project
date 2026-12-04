from pathlib import Path

from .memory_analysis import MEMORY_COLUMN
from .utilization_patterns import run_patterns_cli, run_utilization_patterns


def run_memory_patterns(csv_path: Path, project_root: Path):
    return run_utilization_patterns(csv_path, project_root, MEMORY_COLUMN, "memory", "記憶體")


def main() -> None:
    run_patterns_cli(MEMORY_COLUMN, "memory", "記憶體")


if __name__ == "__main__":
    main()

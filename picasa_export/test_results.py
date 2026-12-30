"""CSV file that stores test run results."""

from __future__ import annotations

import csv
from datetime import datetime
from pathlib import Path

from .config import TEST_RESULTS_CSV_PATH

FIELDNAMES = [
    "run_at",
    "test_name",
    "status",
    "duration_seconds",
    "message",
]


def save_test_result(
    test_name: str,
    status: str,
    duration_seconds: float = 0.0,
    message: str = "",
    path: str | Path = TEST_RESULTS_CSV_PATH,
) -> Path:
    """Append one result row to the test result CSV file."""
    path = Path(path)
    if path.parent != Path(""):
        path.parent.mkdir(parents=True, exist_ok=True)
    is_new = not path.exists() or path.stat().st_size == 0
    with path.open("a", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDNAMES)
        if is_new:
            writer.writeheader()
        writer.writerow(
            {
                "run_at": datetime.now().isoformat(timespec="seconds"),
                "test_name": test_name,
                "status": status,
                "duration_seconds": float(duration_seconds),
                "message": message,
            }
        )
    return path

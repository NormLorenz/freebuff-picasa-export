"""CSV file that stores test run results."""

from __future__ import annotations

import csv
from datetime import datetime
from pathlib import Path

from .config import TEST_RESULTS_DIR

FIELDNAMES = [
    "run_at",
    "test_name",
    "status",
    "duration_seconds",
    "folder",
    "message",
]


def save_test_result(
    test_name: str,
    status: str,
    duration_seconds: float = 0.0,
    message: str = "",
    folders=(),
    reports_dir: str | Path = TEST_RESULTS_DIR,
    timestamp: datetime | None = None,
) -> Path:
    """Write one result row per folder to a new timestamped CSV file."""
    reports_dir = Path(reports_dir)
    reports_dir.mkdir(parents=True, exist_ok=True)
    now = timestamp or datetime.now()
    stamp = now.strftime("%Y%m%d_%H%M%S")
    path = reports_dir / f"test_results_{stamp}.csv"
    counter = 1
    while path.exists():
        path = reports_dir / f"test_results_{stamp}_{counter}.csv"
        counter += 1

    names = [name for name in folders if name] or [""]
    with path.open("x", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDNAMES)
        writer.writeheader()
        for index, name in enumerate(names):
            writer.writerow(
                {
                    "run_at": now.isoformat(timespec="seconds"),
                    "test_name": test_name,
                    "status": status,
                    "duration_seconds": float(duration_seconds),
                    "folder": name,
                    # The error text describes the whole run, so write it once.
                    "message": message if index == 0 else "",
                }
            )
    return path

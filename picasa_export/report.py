"""CSV report for all operations."""

from __future__ import annotations

import csv
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

FIELDNAMES = [
    "timestamp",
    "step",
    "folder",
    "file",
    "action",
    "status",
    "detail",
]


@dataclass
class ReportRow:
    timestamp: str
    step: str
    folder: str
    file: str
    action: str
    status: str
    detail: str


class Report:
    """Collect report rows and write them to a timestamped CSV file."""

    def __init__(self) -> None:
        self.rows: list[ReportRow] = []

    def add(
        self,
        step: int | str,
        action: str,
        status: str = "ok",
        folder: str = "",
        file: str = "",
        detail: str = "",
    ) -> ReportRow:
        row = ReportRow(
            timestamp=datetime.now().isoformat(timespec="seconds"),
            step=str(step),
            folder=folder,
            file=file,
            action=action,
            status=status,
            detail=detail,
        )
        self.rows.append(row)
        return row

    def count(self, status: str | None = None) -> int:
        if status is None:
            return len(self.rows)
        return sum(1 for row in self.rows if row.status == status)

    def has_failures(self) -> bool:
        return any(row.status == "failed" for row in self.rows)

    def write(self, reports_dir: str | Path, timestamp: datetime | None = None) -> Path:
        reports_dir = Path(reports_dir)
        reports_dir.mkdir(parents=True, exist_ok=True)
        stamp = (timestamp or datetime.now()).strftime("%Y%m%d_%H%M%S")
        path = reports_dir / f"report_{stamp}.csv"
        counter = 1
        while path.exists():
            path = reports_dir / f"report_{stamp}_{counter}.csv"
            counter += 1
        with path.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=FIELDNAMES)
            writer.writeheader()
            for row in self.rows:
                writer.writerow(row.__dict__)
        return path

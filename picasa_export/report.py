"""Export report: per-folder results, exported photographs and errors."""

from __future__ import annotations

import csv
import json
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

STATUS_LABELS = {"ok": "exported", "empty": "no files", "error": "error"}
MAX_INLINE_FILES = 200


def human_size(size: int) -> str:
    value = float(size)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if value < 1024 or unit == "TB":
            return f"{value:.0f} {unit}" if unit == "B" else f"{value:.1f} {unit}"
        value /= 1024
    return f"{value:.1f} TB"


def human_duration(seconds: float) -> str:
    if seconds < 60:
        return f"{seconds:.1f}s"
    minutes, rest = divmod(seconds, 60)
    return f"{int(minutes)}m {rest:04.1f}s"


@dataclass(frozen=True)
class FileRecord:
    path: Path
    relative: Path
    size: int
    modified: float

    @property
    def modified_text(self) -> str:
        return datetime.fromtimestamp(self.modified).strftime("%Y-%m-%d %H:%M:%S")

    @property
    def relative_text(self) -> str:
        return self.relative.as_posix()


@dataclass
class FolderResult:
    index: int
    folder: str
    row_y: int | None
    status: str
    files: list[FileRecord]
    duration: float
    label: str = ""
    error: str | None = None

    @property
    def total_bytes(self) -> int:
        return sum(record.size for record in self.files)

    @property
    def display_name(self) -> str:
        return self.folder or self.label or f"folder {self.index}"


@dataclass
class RunReport:
    export_root: Path
    started: datetime = field(default_factory=datetime.now)
    finished: datetime | None = None
    folders: list[FolderResult] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)

    def finish(self) -> None:
        self.finished = datetime.now()

    # ------------------------------------------------------------------ totals
    @property
    def all_files(self) -> list[FileRecord]:
        return [record for folder in self.folders for record in folder.files]

    @property
    def file_count(self) -> int:
        return len(self.all_files)

    @property
    def byte_count(self) -> int:
        return sum(folder.total_bytes for folder in self.folders)

    @property
    def error_count(self) -> int:
        return sum(1 for folder in self.folders if folder.status == "error")

    @property
    def empty_count(self) -> int:
        return sum(1 for folder in self.folders if folder.status == "empty")

    @property
    def ok_count(self) -> int:
        return sum(1 for folder in self.folders if folder.status == "ok")

    @property
    def duration_seconds(self) -> float:
        start = self.started
        end = self.finished or datetime.now()
        return max(0.0, (end - start).total_seconds())

    def as_dict(self) -> dict:
        return {
            "export_root": str(self.export_root),
            "started": self.started.isoformat(timespec="seconds"),
            "finished": self.finished.isoformat(timespec="seconds") if self.finished else None,
            "duration_seconds": round(self.duration_seconds, 2),
            "totals": {
                "folders": len(self.folders),
                "exported_folders": self.ok_count,
                "empty_folders": self.empty_count,
                "errors": self.error_count,
                "files": self.file_count,
                "bytes": self.byte_count,
            },
            "folders": [
                {
                    "index": folder.index,
                    "folder": folder.folder,
                    "label": folder.label,
                    "row_y": folder.row_y,
                    "status": folder.status,
                    "status_label": STATUS_LABELS.get(folder.status, folder.status),
                    "file_count": len(folder.files),
                    "bytes": folder.total_bytes,
                    "duration_seconds": round(folder.duration, 2),
                    "error": folder.error,
                    "files": [
                        {
                            "path": str(record.path),
                            "relative_path": record.relative_text,
                            "size": record.size,
                            "modified": record.modified_text,
                        }
                        for record in folder.files
                    ],
                }
                for folder in self.folders
            ],
            "notes": self.notes,
        }

    # ------------------------------------------------------------------ markdown
    def markdown(self) -> str:
        lines: list[str] = ["# Picasa export report", ""]
        lines.append(f"- Started: {self.started.strftime('%Y-%m-%d %H:%M:%S')}")
        if self.finished:
            lines.append(f"- Finished: {self.finished.strftime('%Y-%m-%d %H:%M:%S')}")
        lines.append(f"- Duration: {human_duration(self.duration_seconds)}")
        lines.append(f"- Export root: `{self.export_root}`")
        lines.append(f"- Folders processed: {len(self.folders)}")
        lines.append(f"- Folders exported: {self.ok_count}")
        lines.append(f"- Folders with no exported files: {self.empty_count}")
        lines.append(f"- Errors: {self.error_count}")
        lines.append(f"- Photographs exported: {self.file_count} ({human_size(self.byte_count)})")
        lines.append("")

        lines.append("## Folders")
        lines.append("")
        lines.append("| # | Folder | Photos | Size | Duration | Status |")
        lines.append("|---|--------|-------:|-----:|---------:|--------|")
        for folder in self.folders:
            lines.append(
                f"| {folder.index} | {folder.display_name} | {len(folder.files)} | "
                f"{human_size(folder.total_bytes)} | {human_duration(folder.duration)} | "
                f"{STATUS_LABELS.get(folder.status, folder.status)} |"
            )
        lines.append("")

        if self.error_count or self.empty_count:
            lines.append("## Errors and warnings")
            lines.append("")
            for folder in self.folders:
                if folder.error:
                    lines.append(f"- Folder {folder.index} ({folder.display_name}): {folder.error}")
            lines.append("")

        if self.notes:
            lines.append("## Run notes")
            lines.append("")
            for note in self.notes:
                lines.append(f"- {note}")
            lines.append("")

        if self.file_count:
            lines.append("## Exported photographs")
            lines.append("")
            if self.file_count <= MAX_INLINE_FILES:
                lines.append("| Folder | File | Size | Modified |")
                lines.append("|--------|------|-----:|----------|")
                for folder in self.folders:
                    for record in folder.files:
                        lines.append(
                            f"| {folder.display_name} | {record.path.name} | "
                            f"{human_size(record.size)} | {record.modified_text} |"
                        )
            else:
                lines.append(
                    f"{self.file_count} files were exported; the full list is in the "
                    "accompanying CSV/JSON report."
                )
            lines.append("")
        return "\n".join(lines)

    # ------------------------------------------------------------------ csv
    def csv_rows(self) -> list[dict[str, object]]:
        rows: list[dict[str, object]] = []
        for folder in self.folders:
            if not folder.files:
                rows.append(
                    {
                        "folder_index": folder.index,
                        "folder": folder.display_name,
                        "row_y": folder.row_y,
                        "status": STATUS_LABELS.get(folder.status, folder.status),
                        "file": "",
                        "relative_path": "",
                        "size_bytes": 0,
                        "modified": "",
                        "error": folder.error or "",
                    }
                )
                continue
            for record in folder.files:
                rows.append(
                    {
                        "folder_index": folder.index,
                        "folder": folder.display_name,
                        "row_y": folder.row_y,
                        "status": STATUS_LABELS.get(folder.status, folder.status),
                        "file": record.path.name,
                        "relative_path": record.relative_text,
                        "size_bytes": record.size,
                        "modified": record.modified_text,
                        "error": folder.error or "",
                    }
                )
        return rows

    # ------------------------------------------------------------------ files
    def write(self, directory: Path, stem: str | None = None) -> dict[str, Path]:
        directory = Path(directory)
        directory.mkdir(parents=True, exist_ok=True)
        stamp = (self.started or datetime.now()).strftime("%Y%m%d_%H%M%S")
        stem = stem or f"export_report_{stamp}"

        markdown_path = directory / f"{stem}.md"
        csv_path = directory / f"{stem}.csv"
        json_path = directory / f"{stem}.json"

        markdown_path.write_text(self.markdown(), encoding="utf-8")

        rows = self.csv_rows()
        fieldnames = [
            "folder_index",
            "folder",
            "row_y",
            "status",
            "file",
            "relative_path",
            "size_bytes",
            "modified",
            "error",
        ]
        with csv_path.open("w", encoding="utf-8-sig", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(rows)

        json_path.write_text(json.dumps(self.as_dict(), indent=2), encoding="utf-8")
        return {"markdown": markdown_path, "csv": csv_path, "json": json_path}

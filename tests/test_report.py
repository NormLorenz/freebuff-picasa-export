from __future__ import annotations

import csv
import json
from pathlib import Path

from picasa_export.report import FileRecord, FolderResult, RunReport, human_duration, human_size


def make_report(tmp_path: Path) -> RunReport:
    record = FileRecord(
        path=tmp_path / "Export" / "2017_12_02" / "001-IMG.jpg",
        relative=Path("2017_12_02/001-IMG.jpg"),
        size=2048,
        modified=1_700_000_000.0,
    )
    report = RunReport(export_root=tmp_path / "Export")
    report.folders.append(
        FolderResult(
            index=1,
            folder="2017_12_02",
            row_y=299,
            status="ok",
            files=[record],
            duration=1.5,
        )
    )
    report.folders.append(
        FolderResult(
            index=2,
            folder="",
            row_y=317,
            status="empty",
            files=[],
            duration=0.2,
            label="row 317",
            error="Picasa exported no files for this folder",
        )
    )
    report.folders.append(
        FolderResult(
            index=3,
            folder="",
            row_y=335,
            status="error",
            files=[],
            duration=20.0,
            label="row 335",
            error="ExportDialogTimeout: dialog did not appear",
        )
    )
    report.notes.append("folder tree ended after 3 folder(s)")
    report.finish()
    return report


def test_totals(tmp_path: Path) -> None:
    report = make_report(tmp_path)
    assert report.file_count == 1
    assert report.byte_count == 2048
    assert report.ok_count == 1
    assert report.empty_count == 1
    assert report.error_count == 1


def test_markdown_lists_folders_and_errors_only(tmp_path: Path) -> None:
    text = make_report(tmp_path).markdown()
    assert "# Picasa export report" in text
    assert "| 1 | 2017_12_02 | 1 |" in text
    assert "## Errors and warnings" in text
    assert "ExportDialogTimeout" in text
    assert "001-IMG.jpg" not in text
    assert "## Exported photographs" not in text
    assert "folder tree ended" in text


def test_csv_has_one_row_per_folder(tmp_path: Path) -> None:
    report = make_report(tmp_path)
    rows = report.csv_rows()
    assert len(rows) == 3
    assert rows[0]["folder"] == "2017_12_02"
    assert rows[0]["file_count"] == 1
    assert rows[0]["size_bytes"] == 2048
    assert rows[1]["status"] == "no files"
    assert rows[1]["file_count"] == 0
    assert rows[2]["status"] == "error"
    assert "relative_path" not in rows[0]


def test_write_creates_markdown_csv_and_json(tmp_path: Path) -> None:
    report = make_report(tmp_path)
    paths = report.write(tmp_path / "reports")
    assert all(path.exists() for path in paths.values())

    with paths["csv"].open(encoding="utf-8-sig", newline="") as handle:
        assert len(list(csv.DictReader(handle))) == 3

    data = json.loads(paths["json"].read_text(encoding="utf-8"))
    assert data["totals"]["files"] == 1
    assert data["totals"]["errors"] == 1
    assert data["folders"][0]["file_count"] == 1
    assert data["folders"][0]["bytes"] == 2048
    assert "files" not in data["folders"][0]


def test_size_and_duration_formatting() -> None:
    assert human_size(0) == "0 B"
    assert human_size(2048) == "2.0 KB"
    assert human_duration(3.25) == "3.2s"
    assert human_duration(75) == "1m 15.0s"

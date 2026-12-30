import csv
from datetime import datetime
from pathlib import Path

from picasa_export.test_results import FIELDNAMES, save_test_result


def test_save_test_result_writes_one_row_per_folder(tmp_path: Path):
    stamp = datetime(2026, 12, 30, 9, 5, 59)

    first = save_test_result(
        "test_name",
        "failed",
        duration_seconds=1.5,
        message="boom",
        folders=["folder1 (4)", "subfolder1 (1)", "folder2 (1)"],
        reports_dir=tmp_path,
        timestamp=stamp,
    )

    assert first.name == "test_results_20261230_090559.csv"

    with first.open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        assert reader.fieldnames == FIELDNAMES
        rows = list(reader)

    assert [row["folder"] for row in rows] == [
        "folder1 (4)",
        "subfolder1 (1)",
        "folder2 (1)",
    ]
    for row in rows:
        assert row["test_name"] == "test_name"
        assert row["status"] == "failed"
        assert row["duration_seconds"] == "1.5"
        assert row["run_at"] == "2026-12-30T09:05:59"
    assert rows[0]["message"] == "boom"
    assert rows[1]["message"] == ""
    assert rows[2]["message"] == ""


def test_save_test_result_writes_one_row_without_folders(tmp_path: Path):
    path = save_test_result(
        "test_name",
        "skipped",
        message="Picasa 3 is already open",
        reports_dir=tmp_path,
        timestamp=datetime(2026, 12, 30, 9, 6, 0),
    )

    with path.open(newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))

    assert len(rows) == 1
    assert rows[0]["status"] == "skipped"
    assert rows[0]["folder"] == ""
    assert rows[0]["message"] == "Picasa 3 is already open"


def test_save_test_result_uses_suffix_on_same_second(tmp_path: Path):
    stamp = datetime(2026, 12, 30, 9, 7, 0)

    first = save_test_result("t", "passed", reports_dir=tmp_path, timestamp=stamp)
    second = save_test_result("t", "passed", reports_dir=tmp_path, timestamp=stamp)

    assert first.name == "test_results_20261230_090700.csv"
    assert second.name == "test_results_20261230_090700_1.csv"

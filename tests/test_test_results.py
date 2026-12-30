import csv
from pathlib import Path

from picasa_export.test_results import FIELDNAMES, save_test_result


def test_save_test_result_appends_rows(tmp_path: Path):
    csv_path = tmp_path / "test_results.csv"

    save_test_result(
        "test_name", "failed", duration_seconds=1.5, message="boom", path=csv_path
    )
    save_test_result("test_name", "passed", path=csv_path)

    with csv_path.open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        assert reader.fieldnames == FIELDNAMES
        rows = list(reader)

    assert len(rows) == 2
    assert rows[0]["test_name"] == "test_name"
    assert rows[0]["status"] == "failed"
    assert rows[0]["duration_seconds"] == "1.5"
    assert rows[0]["message"] == "boom"
    assert rows[0]["run_at"]
    assert rows[1]["status"] == "passed"
    assert rows[1]["message"] == ""

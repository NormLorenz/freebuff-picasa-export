import csv
from datetime import datetime
from pathlib import Path

from picasa_export.cli import main
from picasa_export.report import FIELDNAMES, Report


def test_report_writes_timestamped_csv(tmp_path: Path):
    report = Report()
    report.add(1, "delete_empty_folder", "ok", folder="a", file="b", detail="empty")
    report.add(5, "save", "failed", detail="not found")

    path = report.write(tmp_path / "reports", datetime(2026, 1, 2, 3, 4, 5))
    assert path.name == "report_20260102_030405.csv"
    assert report.count() == 2
    assert report.count("failed") == 1
    assert report.has_failures()

    # A second report in the same second gets a unique name.
    second = report.write(tmp_path / "reports", datetime(2026, 1, 2, 3, 4, 5))
    assert second.name == "report_20260102_030405_1.csv"

    with path.open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        assert reader.fieldnames == FIELDNAMES
        rows = list(reader)
    assert rows[0]["step"] == "1"
    assert rows[0]["folder"] == "a"
    assert rows[1]["status"] == "failed"


def test_cli_runs_with_skip_gui(export_root: Path, tmp_path: Path, capsys):
    reports_dir = tmp_path / "reports"
    code = main(
        [
            "--root",
            str(export_root),
            "--reports-dir",
            str(reports_dir),
            "--db",
            str(tmp_path / "captions.db"),
            "--skip-gui",
            "--folders",
            "5",
        ]
    )
    output = capsys.readouterr().out
    assert code == 0
    assert "Report:" in output
    report_files = list(reports_dir.glob("report_*.csv"))
    assert len(report_files) == 1


def test_cli_returns_error_for_missing_root(tmp_path: Path, capsys):
    code = main(["--root", str(tmp_path / "missing"), "--skip-gui"])
    assert code == 1
    assert "does not exist" in capsys.readouterr().err

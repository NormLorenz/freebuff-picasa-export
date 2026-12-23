import csv
import re
from datetime import datetime
from pathlib import Path

from PIL import Image

from conftest import FakePicasaDriver

from picasa_export.calibration import Point
from picasa_export.config import TOP_FIVE_FOLDERS
from picasa_export.filesystem import list_photos
from picasa_export.pipeline import PipelineConfig, run_pipeline
from picasa_export.report import FIELDNAMES


def test_full_pipeline_on_export_root_with_top_five_folders(
    export_root: Path, tmp_path: Path
):
    reports_dir = tmp_path / "reports"
    db_path = tmp_path / "data" / "captions.db"
    driver = FakePicasaDriver(save_states=[True, False, True, False, False])
    config = PipelineConfig(
        root=export_root,
        reports_dir=reports_dir,
        db_path=db_path,
        folder_count=5,
        run_gui=True,
    )

    result = run_pipeline(
        config, driver=driver, timestamp=datetime(2026, 12, 23, 10, 30, 0)
    )

    # Step 2-7: GUI loop calls for the five folders.
    assert result.gui_error is None
    assert driver.calls.count("select_all_pictures") == 5
    assert driver.calls.count("next_folder") == 4
    assert driver.save_results == [True, False, True, False, False]
    assert driver.calls[-1] == "close"

    # Step 1: empty folders are gone, folders with photos remain.
    assert not (export_root / TOP_FIVE_FOLDERS[3]).exists()
    assert not (export_root / TOP_FIVE_FOLDERS[2] / "nested_empty").exists()
    assert not (export_root / TOP_FIVE_FOLDERS[4] / "empty_child").exists()
    assert (export_root / TOP_FIVE_FOLDERS[0]).is_dir()

    # Step 8: all Picasa metadata is deleted.
    remaining = [
        path
        for path in export_root.rglob("*")
        if path.name.lower() in {".picasa.ini", ".picasaoriginals"}
    ]
    assert remaining == []

    # Step 9: captions are drawn at the bottom of a.jpg and e.jpg only.
    heights = {}
    for photo in list_photos(export_root):
        with Image.open(photo) as image:
            heights[photo.name] = image.height
    assert heights["a.jpg"] > 240
    assert heights["e.jpg"] > 240
    assert heights["b.jpg"] == 240
    assert heights["c.jpg"] == 240
    assert heights["d.jpg"] == 240

    # Step 10: timestamped CSV in the reports folder.
    assert result.report_path.parent == reports_dir
    assert re.fullmatch(r"report_20261223_103000\.csv", result.report_path.name)
    with result.report_path.open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        assert reader.fieldnames == FIELDNAMES
        rows = list(reader)

    actions = [row["action"] for row in rows]
    assert actions.count("delete_empty_folder") == 3
    assert actions.count("save") == 5
    assert actions.count("next_folder") == 4
    assert actions.count("delete_picasa_ini") >= 3
    assert actions.count("add_caption") == 2
    assert any(row["action"] == "close_picasa" for row in rows)
    assert not any(row["status"] == "failed" for row in rows)


def test_second_run_keeps_captions_and_detects_changes(export_root: Path, tmp_path: Path):
    reports_dir = tmp_path / "reports"
    db_path = tmp_path / "captions.db"
    config = PipelineConfig(
        root=export_root,
        reports_dir=reports_dir,
        db_path=db_path,
        folder_count=5,
        run_gui=True,
    )

    first = run_pipeline(config, driver=FakePicasaDriver(), timestamp=datetime(2026, 12, 23, 10, 0, 0))
    assert any(r.action == "add_caption" and r.status == "ok" for r in first.report.rows)
    photo_a = export_root / TOP_FIVE_FOLDERS[0] / "a.jpg"
    with Image.open(photo_a) as image:
        height_after_first = image.height

    # No new caption file: the desired caption stays in the database and the
    # rendered caption stays on the photo.
    second = run_pipeline(config, driver=FakePicasaDriver(), timestamp=datetime(2026, 12, 23, 10, 5, 0))
    assert sum(1 for r in second.report.rows if r.action == "add_caption") == 0
    assert sum(1 for r in second.report.rows if r.action == "update_caption") == 0
    assert sum(1 for r in second.report.rows if r.action == "delete_caption") == 0
    assert sum(1 for r in second.report.rows if r.action == "keep_caption") == 2
    with Image.open(photo_a) as image:
        assert image.height == height_after_first

    # A new Picasa export changes one caption and removes another.
    (export_root / TOP_FIVE_FOLDERS[0] / ".picasa.ini").write_text(
        "[a.jpg]\ncaption=A new caption for the lake\n", encoding="utf-8"
    )
    (export_root / TOP_FIVE_FOLDERS[4] / ".picasa.ini").write_text(
        "[e.jpg]\ncaption=\n", encoding="utf-8"
    )
    third = run_pipeline(config, driver=FakePicasaDriver(), timestamp=datetime(2026, 12, 23, 10, 10, 0))
    assert sum(1 for r in third.report.rows if r.action == "update_caption") == 1
    assert sum(1 for r in third.report.rows if r.action == "delete_caption") == 1
    with Image.open(export_root / TOP_FIVE_FOLDERS[4] / "e.jpg") as image:
        assert image.height == 240
    assert not (export_root / TOP_FIVE_FOLDERS[0] / ".picasa.ini").exists()
    assert not (export_root / TOP_FIVE_FOLDERS[4] / ".picasa.ini").exists()


def test_skip_gui_and_skip_empty_cleanup(export_root: Path, tmp_path: Path):
    config = PipelineConfig(
        root=export_root,
        reports_dir=tmp_path / "reports",
        db_path=tmp_path / "captions.db",
        folder_count=5,
        run_gui=False,
        clean_empty=False,
    )
    result = run_pipeline(config, timestamp=datetime(2026, 12, 23, 11, 0, 0))

    assert result.gui_error is None
    assert (export_root / TOP_FIVE_FOLDERS[3]).exists()  # step 1 skipped
    assert result.report_path.exists()
    assert any(
        row.step == "1" and row.action == "cleanup_empty_folders" and row.status == "skipped"
        for row in result.report.rows
    )
    assert any(
        row.step == "2" and row.action == "open_picasa" and row.status == "skipped"
        for row in result.report.rows
    )


def test_missing_root_raises(tmp_path: Path):
    import pytest

    config = PipelineConfig(root=tmp_path / "nope", reports_dir=tmp_path / "reports")
    with pytest.raises(NotADirectoryError):
        run_pipeline(config, driver=FakePicasaDriver())

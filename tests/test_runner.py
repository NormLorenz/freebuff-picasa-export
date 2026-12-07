from __future__ import annotations

import os
import time
from pathlib import Path

from picasa_export.report import FileRecord
from picasa_export.runner import DestinationWatcher, ExportRunner, folder_name_from

from .helpers import FakeActions, FakeCursor


def build(tmp_path: Path, actions: FakeActions, cursor: FakeCursor, limit: int = 2) -> ExportRunner:
    export_root = tmp_path / "export"
    export_root.mkdir(exist_ok=True)
    watcher = DestinationWatcher(export_root, poll_seconds=0.005, stable_seconds=0.01)
    return ExportRunner(actions, cursor, watcher, limit=limit, export_timeout=2.0)


def test_exports_each_folder_and_records_files(tmp_path: Path) -> None:
    actions = FakeActions(tmp_path / "export")
    report = build(tmp_path, actions, FakeCursor()).run()

    assert [folder.status for folder in report.folders] == ["ok", "ok"]
    assert [folder.folder for folder in report.folders] == ["alpha", "beta"]
    assert report.file_count == 4
    assert report.byte_count == 4 * len(b"photo" * 100)
    assert report.error_count == 0


def test_each_folder_runs_the_readme_steps_in_order(tmp_path: Path) -> None:
    actions = FakeActions(tmp_path / "export")
    build(tmp_path, actions, FakeCursor(), limit=1).run()

    names = actions.names()
    assert names[:3] == ["select_all", "open_dialog", "confirm_export"]
    assert names.index("clear_selection") > names.index("confirm_export")
    assert names.index("clear_tray") > names.index("clear_selection")
    assert names[-1] == "focus"


def test_a_failing_folder_is_recorded_and_the_run_continues(tmp_path: Path) -> None:
    actions = FakeActions(tmp_path / "export", fails=(0,))
    report = build(tmp_path, actions, FakeCursor()).run()

    assert report.folders[0].status == "error"
    assert "export dialog never appeared" in (report.folders[0].error or "")
    assert report.folders[1].status == "ok"
    assert report.error_count == 1
    # cleanup still happens for the failed folder
    assert actions.names().count("clear_selection") == 2


def test_folder_without_new_files_is_marked_empty(tmp_path: Path) -> None:
    actions = FakeActions(tmp_path / "export", empties=(0,))
    report = build(tmp_path, actions, FakeCursor()).run()

    assert report.folders[0].status == "empty"
    assert report.folders[0].folder == ""
    assert report.folders[0].display_name == "row 100"
    assert "no files" in report.markdown()


def test_stops_when_the_folder_tree_ends(tmp_path: Path) -> None:
    actions = FakeActions(tmp_path / "export")
    report = build(tmp_path, actions, FakeCursor(rows=(100,)), limit=3).run()

    assert len(report.folders) == 1
    assert report.notes == ["folder tree ended after 1 folder(s)"]


def test_folder_name_comes_from_the_exported_paths(tmp_path: Path) -> None:
    record = FileRecord(
        path=tmp_path / "Export" / "2026_11_12" / "001.jpg",
        relative=Path("2026_11_12/001.jpg"),
        size=10,
        modified=0.0,
    )
    assert folder_name_from([record]) == "2026_11_12"
    assert folder_name_from([]) == ""


def test_watcher_ignores_picasa_ini_sidecars(tmp_path: Path) -> None:
    root = tmp_path / "export"
    (root / "album").mkdir(parents=True)
    (root / "album" / "001.jpg").write_bytes(b"photo")
    (root / "album" / ".picasa.ini").write_text("[Picasa]", encoding="utf-8")

    watcher = DestinationWatcher(root, poll_seconds=0.005, stable_seconds=0.01)
    assert [record.relative.as_posix() for record in watcher.changes_since({})] == ["album/001.jpg"]


def test_watcher_detects_new_and_modified_files(tmp_path: Path) -> None:
    root = tmp_path / "export"
    folder = root / "album"
    folder.mkdir(parents=True)
    photo = folder / "001.jpg"
    photo.write_bytes(b"one")

    watcher = DestinationWatcher(root, poll_seconds=0.005, stable_seconds=0.01)
    before = watcher.snapshot()
    assert len(before) == 1

    photo.write_bytes(b"one-and-a-half")
    os.utime(photo, (time.time() + 5, time.time() + 5))
    changes = watcher.changes_since(before)
    assert [record.relative for record in changes] == [Path("album/001.jpg")]
    assert changes[0].size == len(b"one-and-a-half")

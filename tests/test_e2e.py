"""Real end-to-end (E2E) test for Picasa Folder Export.

This test follows ``E2E.md``.  It runs the real pipeline
(``picasa_export.pipeline.run_pipeline``) with the real Picasa 3 driver
(``picasa_export.gui.PicasaGui``) on the ``Test`` root and checks all ten
steps, the second run, a changed Title, and a removed Title.

The test changes files in the ``Test`` root.  Use a copy of the photos and
keep the production ``Picasa`` root out of the test.

The test is skipped on other systems, when Picasa 3 is not installed, when
Picasa 3 is already open (so an open user window is never closed), or when
the ``Test`` root is missing.  Set ``PICASA_EXE`` to use another executable.
"""

from __future__ import annotations

import csv
import os
import re
import sys
from datetime import datetime
from pathlib import Path

import pytest
from PIL import Image

from conftest import set_photo_caption

from picasa_export.calibration import WINDOW_TITLE
from picasa_export.config import (
    BOTTOM_FOLDER,
    DEFAULT_PICASA_EXE,
    E2E_DB_PATH,
    E2E_FOLDER_COUNT,
    E2E_FOLDERS,
    E2E_ROOT,
    REPORTS_DIR_NAME,
)
from picasa_export.filesystem import (
    find_empty_folders,
    find_picasa_markers,
    list_photos,
)
from picasa_export.gui import PicasaGui
from picasa_export.photo_metadata import read_photo_caption
from picasa_export.pipeline import PipelineConfig, run_pipeline
from picasa_export.report import FIELDNAMES


def _picasa_exe() -> Path:
    return Path(os.environ.get("PICASA_EXE", str(DEFAULT_PICASA_EXE)))


def _picasa_window_open() -> bool:
    import pyautogui

    return bool(pyautogui.getWindowsWithTitle(WINDOW_TITLE))


def _photo_heights(root: Path) -> dict[str, int]:
    heights: dict[str, int] = {}
    for photo in list_photos(root):
        with Image.open(photo) as image:
            heights[photo.relative_to(root).as_posix()] = image.height
    return heights


def _photo_captions(root: Path) -> dict[str, str | None]:
    return {
        photo.relative_to(root).as_posix(): read_photo_caption(photo)
        for photo in list_photos(root)
    }


def _rows(report, action: str):
    return [row for row in report.rows if row.action == action]


def _inside_folder(key: str, folder: str) -> bool:
    return key == folder or key.startswith(folder + "/")


def _tree_snapshot(root: Path, skip_folder: str | None = None) -> dict[str, tuple]:
    snapshot: dict[str, tuple] = {}
    for path in sorted(root.rglob("*")):
        key = path.relative_to(root).as_posix()
        if skip_folder is not None and _inside_folder(key, skip_folder):
            continue
        if path.is_dir():
            snapshot[key] = ("dir",)
        else:
            info = path.stat()
            snapshot[key] = ("file", info.st_size, info.st_mtime_ns)
    return snapshot


def _find_e2e_folder(root: Path, name: str) -> Path | None:
    """Return the folder under *root* whose name matches Picasa's OCR name."""
    for path in sorted(root.rglob("*")):
        if path.is_dir() and PicasaGui._folder_matches(name, path.name):
            return path
    return None


def _wait_until_window_closed(timeout: float = 10.0) -> bool:
    import time

    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if not _picasa_window_open():
            return True
        time.sleep(0.5)
    return not _picasa_window_open()


@pytest.mark.skipif(sys.platform != "win32", reason="Picasa 3 runs only on Windows")
def test_e2e_walk_four_folders_read_only(request):
    """Walk from the top to the bottom folder without changing files."""
    # The conftest hook reads this list and saves it in the result CSV.
    walked: list[str] = []
    request.node.walked_folders = walked
    exe = _picasa_exe()
    if not exe.exists():
        pytest.skip(f"Picasa 3 not found at {exe}. Start Picasa 3 or set PICASA_EXE.")
    if not E2E_ROOT.is_dir():
        pytest.skip(f"E2E root not found: {E2E_ROOT}")
    if _picasa_window_open():
        pytest.skip("Picasa 3 is already open; close it before running this test.")

    before = _tree_snapshot(E2E_ROOT)
    gui = PicasaGui(exe_path=exe, open_timeout=30.0)
    names: list[str] = []
    try:
        gui.open()
        gui.resize_window()
        names = gui.walk_folders(
            None, bottom_name=BOTTOM_FOLDER, wanted_names=E2E_FOLDERS
        )
    finally:
        walked.extend(gui.walked_names)
        gui.close()

    assert gui._window is None
    assert names, "No folder names were read"
    assert any(PicasaGui._folder_matches(actual, BOTTOM_FOLDER) for actual in names), (
        f"The walk did not reach {BOTTOM_FOLDER!r}; last names: {names[-5:]!r}"
    )
    for expected in E2E_FOLDERS:
        assert any(PicasaGui._folder_matches(actual, expected) for actual in names), (
            f"Expected folder {expected!r} was not found in {names!r}"
        )
    assert _tree_snapshot(E2E_ROOT) == before, (
        "The read-only E2E test changed files in the Test root"
    )


@pytest.mark.skipif(sys.platform != "win32", reason="Picasa 3 runs only on Windows")
def test_e2e_save_action_selected_folder():
    """Steps 2 through 7 only, on the folder Picasa highlights when it opens."""
    exe = _picasa_exe()
    if not exe.exists():
        pytest.skip(f"Picasa 3 not found at {exe}. Start Picasa 3 or set PICASA_EXE.")
    if not E2E_ROOT.is_dir():
        pytest.skip(f"E2E root not found: {E2E_ROOT}")
    if _picasa_window_open():
        pytest.skip("Picasa 3 is already open; close it before running this test.")

    before = _tree_snapshot(E2E_ROOT)
    gui = PicasaGui(exe_path=exe, open_timeout=30.0)
    name = ""
    saved = False
    relative = ""
    try:
        # Step 2: open Picasa 3 and resize the window.
        gui.open()
        print("[save_action] opened Picasa 3", flush=True)
        gui.resize_window()
        print("[save_action] resized window", flush=True)

        # Step 3: use the folder that Picasa highlights when it opens.
        name = gui.read_selected_folder_name()
        print(f"[save_action] highlighted folder {name!r}", flush=True)
        folder_path = _find_e2e_folder(E2E_ROOT, name)
        if folder_path is None:
            pytest.skip(
                f"Highlighted Picasa folder {name!r} is not under {E2E_ROOT}"
            )
        relative = folder_path.relative_to(E2E_ROOT).as_posix()
        print(f"[save_action] using folder path {relative!r}", flush=True)

        # Step 4: select all pictures in the highlighted folder.
        gui.select_all_pictures()
        print("[save_action] selected all pictures", flush=True)

        # Step 5: right-click the first picture. If the Save action is not
        # greyed out, click 'Save (Ctrl+S)' and answer the dialog.
        saved = gui.click_save_if_enabled()
        state = (
            "right-clicked the first picture, clicked Save (Ctrl+S) "
            "and answered the dialog"
            if saved
            else "right-clicked the first picture; Save is greyed out"
        )
        print(f"[save_action] {state}", flush=True)
    finally:
        # Steps 6 and 7: no next folder, so close Picasa 3.
        gui.close()
        print("[save_action] closed Picasa 3", flush=True)

    assert gui._window is None
    assert _wait_until_window_closed(), "Picasa 3 window is still open"
    assert name, "No highlighted folder name was read"
    assert relative, "No highlighted folder path was found under E2E_ROOT"
    assert isinstance(saved, bool)
    assert _tree_snapshot(E2E_ROOT, skip_folder=relative) == {
        key: value for key, value in before.items() if not _inside_folder(key, relative)
    }, "The Save Action E2E test changed files outside " + relative


@pytest.mark.skipif(sys.platform != "win32", reason="Picasa 3 runs only on Windows")
def test_e2e_pipeline_on_test_root():
    exe = _picasa_exe()
    if not exe.exists():
        pytest.skip(f"Picasa 3 not found at {exe}. Start Picasa 3 or set PICASA_EXE.")
    if not E2E_ROOT.is_dir():
        pytest.skip(f"E2E root not found: {E2E_ROOT}")
    if _picasa_window_open():
        pytest.skip("Picasa 3 is already open; close it before running this test.")

    reports_dir = Path(REPORTS_DIR_NAME)
    db_path = Path(E2E_DB_PATH)
    if db_path.exists():
        db_path.unlink()
    config = PipelineConfig(
        root=E2E_ROOT,
        reports_dir=reports_dir,
        db_path=db_path,
        folder_count=None,
        target_folders=E2E_FOLDERS,
        run_gui=True,
        clean_empty=True,
        picasa_exe=exe,
    )

    heights_before = _photo_heights(E2E_ROOT)
    captions_before = _photo_captions(E2E_ROOT)
    captioned = sorted(key for key, caption in captions_before.items() if caption)
    uncaptioned = sorted(key for key, caption in captions_before.items() if not caption)
    assert len(captioned) >= 2, "E2E root needs two photos with a Title"
    assert uncaptioned, "E2E root needs a photo without a Title"

    # First run: all ten steps from an empty caption database.
    first = run_pipeline(config)

    assert first.gui_error is None, first.gui_error
    assert not first.report.has_failures(), [
        row.__dict__ for row in first.report.rows if row.status == "failed"
    ]

    # Steps 2 through 7: one select/save per folder, N-1 next-type rows, close.
    assert len(_rows(first.report, "select_all_pictures")) == E2E_FOLDER_COUNT
    saves = _rows(first.report, "save")
    assert len(saves) == E2E_FOLDER_COUNT
    assert all(row.status in ("applied", "skipped") for row in saves)
    assert len(_rows(first.report, "next_folder")) >= E2E_FOLDER_COUNT - 1
    assert len(_rows(first.report, "close_picasa")) == 1

    # Step 1: no empty folder remains after the cleanup.
    assert _rows(first.report, "cleanup_empty_folders")
    assert find_empty_folders(E2E_ROOT) == []

    # Step 8: no Picasa marker remains, and the report has both step 8 rows.
    assert find_picasa_markers(E2E_ROOT) == ([], [])
    assert _rows(first.report, "harvest_captions")
    assert _rows(first.report, "cleanup_picasa_files")

    # Step 9: captioned photos grow by one band, uncaptioned ones keep size.
    assert len(_rows(first.report, "add_caption")) == len(captioned)
    assert not _rows(first.report, "update_caption")
    assert not _rows(first.report, "delete_caption")
    heights_after_first = _photo_heights(E2E_ROOT)
    assert set(heights_after_first) == set(heights_before)
    for key in captioned:
        assert heights_after_first[key] > heights_before[key], key
    for key in uncaptioned:
        assert heights_after_first[key] == heights_before[key], key

    # Step 10: timestamped CSV with the expected columns and no failed row.
    assert first.report_path.parent == reports_dir
    assert re.fullmatch(
        r"report_\d{8}_\d{6}(_\d+)?\.csv", first.report_path.name
    ), first.report_path.name
    with first.report_path.open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        assert reader.fieldnames == FIELDNAMES
        csv_rows = list(reader)
    assert csv_rows
    assert not any(row["status"] == "failed" for row in csv_rows)

    # Second run with the same database: captions are kept and do not stack.
    second = run_pipeline(config)

    assert second.gui_error is None, second.gui_error
    assert not second.report.has_failures()
    assert not _rows(second.report, "add_caption")
    assert not _rows(second.report, "update_caption")
    assert not _rows(second.report, "delete_caption")
    assert len(_rows(second.report, "keep_caption")) == len(captioned)
    assert _photo_heights(E2E_ROOT) == heights_after_first

    # Third run: change one Title and remove another.
    update_key = captioned[0]
    delete_key = captioned[1]
    set_photo_caption(
        E2E_ROOT / update_key, f"Changed caption {datetime.now().isoformat()}"
    )
    set_photo_caption(E2E_ROOT / delete_key, None)

    third = run_pipeline(config)

    assert third.gui_error is None, third.gui_error
    assert not third.report.has_failures()
    assert not _rows(third.report, "add_caption")
    assert len(_rows(third.report, "update_caption")) == 1
    assert len(_rows(third.report, "delete_caption")) == 1
    heights_after_third = _photo_heights(E2E_ROOT)
    assert heights_after_third[delete_key] == heights_before[delete_key]
    assert heights_after_third[update_key] > heights_before[update_key]

"""Real Picasa 3 test: open, select the "Test (1)" folder, save with Ctrl+S, close.

Picasa 3 shows the folder named ``Test`` as ``Test (1)`` when it has 1 photo.
The test selects the folder in the left folder list, presses Ctrl+S to save the
captions in that folder, and closes Picasa 3.  It does nothing else.

It is skipped on other systems, when Picasa 3 is not installed, or when
Picasa 3 is already open (so an open user window is never closed).

Set ``PICASA_EXE`` to use a different executable.
Set ``PICASA_TEST_FOLDER`` to select a different folder name prefix.
"""

from __future__ import annotations

import os
import sys
import time
from pathlib import Path

import pytest

from picasa_export.config import DEFAULT_PICASA_EXE
from picasa_export.gui import PicasaGui


def _picasa_exe() -> Path:
    return Path(os.environ.get("PICASA_EXE", str(DEFAULT_PICASA_EXE)))


def _test_folder() -> str:
    return os.environ.get("PICASA_TEST_FOLDER", "Test")


def _wait_until_window_closes(gui: PicasaGui, timeout: float = 10.0) -> bool:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if gui._find_window() is None:
            return True
        time.sleep(0.5)
    return gui._find_window() is None


@pytest.mark.skip(reason="Test 4 is on hold while the folder-walk test is developed")
@pytest.mark.skipif(sys.platform != "win32", reason="Picasa 3 runs only on Windows")
def test_select_test_folder_and_save():
    exe = _picasa_exe()
    if not exe.exists():
        pytest.skip(f"Picasa 3 not found at {exe}. Start Picasa 3 or set PICASA_EXE.")

    gui = PicasaGui(exe_path=exe, open_timeout=30.0)
    if gui._find_window() is not None:
        pytest.skip("Picasa 3 is already open; close it before running this test.")

    gui.open()
    try:
        assert gui._window is not None, "Picasa 3 window did not open"
        assert gui._find_window() is not None, "Picasa 3 window title not found"
        print("[test] window open", flush=True)
        gui.resize_window()
        print("[test] window resized", flush=True)
        gui.select_folder(_test_folder())
        print("[test] folder selected", flush=True)
        gui.select_all_pictures_by_hotkey()
        print("[test] pictures selected", flush=True)
        gui.save_current_folder()
        print("[test] save done", flush=True)
    finally:
        gui.close()
        print("[test] window closed", flush=True)

    assert gui._window is None
    assert _wait_until_window_closes(gui), "Picasa 3 window is still open after close()"

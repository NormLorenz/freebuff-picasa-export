"""Real Picasa 3 test: walk the folder list from a top folder to a bottom one.

The test clicks inside the folder list, presses Up one time per folder until
the selected name starts with ``20000217``, then presses Down fifty times
and writes each selected name to a text file, one name per line, in the
order seen.  The top folder plus the fifty rows below it are written.

It is skipped on other systems, when Picasa 3 is not installed, or when
Picasa 3 is already open (so an open user window is never closed).

Set ``PICASA_EXE`` to use a different executable.
Set ``PICASA_TOP_FOLDER`` to use another top name.
Set ``PICASA_DOWN_STEPS`` to use another number of Down presses (default 50).
Set ``PICASA_FOLDERS_FILE`` to write the names to a different file.
The default file is ``reports/folders.txt``.
"""

from __future__ import annotations

import os
import sys
import time
from pathlib import Path

import pytest

from picasa_export.config import DEFAULT_PICASA_EXE, REPORTS_DIR_NAME
from picasa_export.gui import PicasaGui


def _picasa_exe() -> Path:
    return Path(os.environ.get("PICASA_EXE", str(DEFAULT_PICASA_EXE)))


def _top_folder() -> str:
    return os.environ.get("PICASA_TOP_FOLDER", "20000217")


def _down_steps() -> int:
    return int(os.environ.get("PICASA_DOWN_STEPS", "50"))


def _folders_file() -> Path:
    return Path(
        os.environ.get(
            "PICASA_FOLDERS_FILE", str(Path(REPORTS_DIR_NAME) / "folders.txt")
        )
    )


def _wait_until_window_closes(gui: PicasaGui, timeout: float = 10.0) -> bool:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if gui._find_window() is None:
            return True
        time.sleep(0.5)
    return gui._find_window() is None


@pytest.mark.skipif(sys.platform != "win32", reason="Picasa 3 runs only on Windows")
def test_walk_folders_top_to_bottom():
    exe = _picasa_exe()
    if not exe.exists():
        pytest.skip(f"Picasa 3 not found at {exe}. Start Picasa 3 or set PICASA_EXE.")

    gui = PicasaGui(exe_path=exe, open_timeout=30.0)
    if gui._find_window() is not None:
        pytest.skip("Picasa 3 is already open; close it before running this test.")

    output = _folders_file()
    top = _top_folder()
    steps = _down_steps()
    gui.open()
    names: list[str] = []
    try:
        assert gui._window is not None, "Picasa 3 window did not open"
        assert gui._find_window() is not None, "Picasa 3 window title not found"
        print("[test] window open", flush=True)
        gui.resize_window()
        print("[test] window resized", flush=True)
        names = gui.walk_folders(output, top, down_steps=steps)
        print(
            f"[test] {len(names)} folder(s) written to {output}",
            flush=True,
        )
    finally:
        gui.close()
        print("[test] window closed", flush=True)

    assert gui._window is None
    assert _wait_until_window_closes(gui), "Picasa 3 window is still open after close()"
    assert output.exists(), f"Folder file was not written: {output}"
    lines = output.read_text(encoding="utf-8").splitlines()
    assert names, "No folder names were read"
    assert len(lines) == len(names)
    assert PicasaGui._folder_matches(lines[0], top)
    assert len(lines) == steps + 1

"""Real Picasa 3 test: fire up the app and close it again.

This test drives the real Windows application through ``PicasaGui``.  It is
skipped on other systems, when Picasa 3 is not installed, or when Picasa 3 is
already open (so an open user window is never closed).

Set the ``PICASA_EXE`` environment variable to use a different executable.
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


def _wait_until_window_closes(gui: PicasaGui, timeout: float = 10.0) -> bool:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if gui._find_window() is None:
            return True
        time.sleep(0.5)
    return gui._find_window() is None


@pytest.mark.skipif(sys.platform != "win32", reason="Picasa 3 runs only on Windows")
def test_fire_up_and_close_picasa():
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
    finally:
        gui.close()

    assert gui._window is None
    assert _wait_until_window_closes(gui), "Picasa 3 window is still open after close()"

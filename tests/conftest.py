"""Shared fixtures for the Picasa Folder Export tests.

The tests use the ``Export`` root and the top five Picasa folder names from
``config.TOP_FIVE_FOLDERS``.  They build the tree in a temporary folder named
``Export`` so the real Google Drive folder is never changed.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from PIL import Image

from picasa_export.calibration import PicasaLayout
from picasa_export.config import TOP_FIVE_FOLDERS
from picasa_export.gui import PicasaDriver


def make_photo(path: Path, size=(320, 240), color=(90, 140, 200)) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", size, color).save(path, format="JPEG", quality=90)
    return path


def write_ini(folder: Path, text: str) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / ".picasa.ini"
    path.write_text(text, encoding="utf-8")
    return path


class FakePicasaDriver(PicasaDriver):
    """Record calls instead of controlling the real Picasa window."""

    def __init__(self, save_states=None):
        self.layout = PicasaLayout()
        self.save_states = list(save_states or [])
        self.calls: list[str] = []
        self.save_results: list[bool] = []
        self._window_open = False

    def open(self):
        self.calls.append("open")
        self._window_open = True

    def resize_window(self):
        self.calls.append("resize_window")

    def goto_top_folder(self):
        self.calls.append("goto_top_folder")

    def select_all_pictures(self):
        self.calls.append("select_all_pictures")

    def click_save_if_enabled(self):
        self.calls.append("click_save_if_enabled")
        index = len(self.save_results)
        enabled = self.save_states[index] if index < len(self.save_states) else False
        self.save_results.append(enabled)
        return enabled

    def next_folder(self):
        self.calls.append("next_folder")

    def close(self):
        self.calls.append("close")
        self._window_open = False


@pytest.fixture
def export_root(tmp_path: Path) -> Path:
    """Temporary Export tree with the top five Picasa folders."""
    root = tmp_path / "Export"
    root.mkdir()
    f1, f2, f3, f4, f5 = (root / name for name in TOP_FIVE_FOLDERS)

    # Folder 1: two photos, one caption, Picasa originals folder.
    make_photo(f1 / "a.jpg")
    make_photo(f1 / "b.jpg", color=(200, 100, 100))
    write_ini(
        f1,
        "[Picasa]\nP2category=Exported Pictures\n\n"
        "[a.jpg]\ncaption=Sunset at the lake\n"
        "rotate=0\n\n"
        "[b.jpg]\nrotate=0\n",
    )
    (f1 / ".picasaoriginals").mkdir()
    make_photo(f1 / ".picasaoriginals" / "a_original.jpg")

    # Folder 2: photo with an .picasa.ini that has no caption entries.
    make_photo(f2 / "c.jpg")
    write_ini(f2, "[Picasa]\nP2category=Exported Pictures\n\n[c.jpg]\nrotate=0\n")

    # Folder 3: photo plus a nested empty folder with only Picasa markers.
    make_photo(f3 / "d.jpg")
    empty_nested = f3 / "nested_empty"
    write_ini(empty_nested, "[Picasa]\n")
    (empty_nested / ".picasaoriginals").mkdir()
    make_photo(empty_nested / ".picasaoriginals" / "old.jpg")

    # Folder 4: only Picasa markers, so step 1 deletes the whole folder.
    write_ini(f4, "[Picasa]\nP2category=Exported Pictures\n")
    (f4 / ".picasaoriginals").mkdir()
    make_photo(f4 / ".picasaoriginals" / "old.jpg")

    # Folder 5: one photo with a caption and an empty subfolder.
    make_photo(f5 / "e.jpg", color=(120, 180, 120))
    write_ini(f5, "[e.jpg]\ncaption=Family dinner at home\n")
    (f5 / "empty_child").mkdir()

    return root

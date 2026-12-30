"""Shared fixtures for the Picasa Folder Export tests.

The tests use the ``Export`` root and folder names based on the top Picasa
folder name from ``config.TOP_FOLDER``.  They build the tree in a temporary
folder named ``Export`` so the real Google Drive folder is never changed.
"""

from __future__ import annotations

import html
import struct
from pathlib import Path

import pytest
from PIL import Image

from picasa_export.calibration import PicasaLayout
from picasa_export.config import TOP_FOLDER
from picasa_export.gui import PicasaDriver
from picasa_export.test_results import save_test_result

TEST_FOLDERS = (TOP_FOLDER,) + tuple(
    f"{TOP_FOLDER}_{index}" for index in range(2, 6)
)

READ_ONLY_E2E_TEST = "test_e2e_walk_four_folders_read_only"


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    """Save the result of the read-only E2E test to a CSV file."""
    outcome = yield
    report = outcome.get_result()
    if item.name != READ_ONLY_E2E_TEST:
        return
    if report.when == "call" or (
        report.when == "setup" and report.outcome != "passed"
    ):
        message = "" if report.passed else (report.longreprtext or "")
        folders = getattr(item, "walked_folders", ()) or ()
        save_test_result(
            item.name,
            report.outcome,
            duration_seconds=report.duration,
            message=message,
            folders=folders,
        )


def xmp_with_title(title: str) -> bytes:
    escaped = html.escape(title, quote=False)
    return (
        '<?xpacket begin="\ufeff" id="W5M0MpCehiHzreSzNTczkc9d"?>'
        '<x:xmpmeta xmlns:x="adobe:ns:meta/">'
        '<rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#">'
        '<rdf:Description rdf:about="" '
        'xmlns:dc="http://purl.org/dc/elements/1.1/">'
        f'<dc:description><rdf:Alt><rdf:li xml:lang="x-default">{escaped}'
        '</rdf:li></rdf:Alt></dc:description>'
        '</rdf:Description></rdf:RDF></x:xmpmeta>'
        '<?xpacket end="w"?>'
    ).encode("utf-8")


def make_photo(
    path: Path,
    size=(320, 240),
    color=(90, 140, 200),
    caption: str | None = None,
) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    kwargs = {"quality": 90}
    if caption is not None:
        kwargs["xmp"] = xmp_with_title(caption)
    Image.new("RGB", size, color).save(path, format="JPEG", **kwargs)
    return path


def set_photo_caption(path: Path, caption: str | None) -> Path:
    """Rewrite the photo with a new Title, keeping the pixels."""
    with Image.open(path) as opened:
        opened.load()
        exif = opened.info.get("exif")
        image = opened.copy()
    kwargs = {"quality": 90}
    if exif:
        kwargs["exif"] = exif
    if caption is not None:
        kwargs["xmp"] = xmp_with_title(caption)
    image.save(path, format="JPEG", **kwargs)
    return path


def add_iptc_caption(path: Path, caption: str) -> Path:
    """Insert an IPTC Caption/Abstract (2:120) segment into a JPEG."""
    value = caption.encode("utf-8")
    iptc = b"\x1c\x02\x78" + struct.pack(">H", len(value)) + value
    if len(iptc) % 2:
        iptc += b"\x00"
    block = (
        b"8BIM"
        + struct.pack(">H", 0x0404)
        + b"\x00\x00"
        + struct.pack(">I", len(iptc))
        + iptc
    )
    payload = b"Photoshop 3.0\x00" + block
    segment = b"\xff\xed" + struct.pack(">H", len(payload) + 2) + payload
    data = path.read_bytes()
    path.write_bytes(data[:2] + segment + data[2:])
    return path


def write_ini(folder: Path, text: str) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / ".picasa.ini"
    path.write_text(text, encoding="utf-8")
    return path


class FakePicasaDriver(PicasaDriver):
    """Record calls instead of controlling the real Picasa window."""

    def __init__(self, save_states=None, folder_names=None):
        self.layout = PicasaLayout()
        self.save_states = list(save_states or [])
        self.folder_names = (
            list(folder_names) if folder_names is not None else None
        )
        self._folder_index = 0
        self.calls: list[str] = []
        self.save_results: list[bool] = []
        self._window_open = False

    def open(self):
        self.calls.append("open")
        self._window_open = True

    def resize_window(self):
        self.calls.append("resize_window")

    def goto_top_folder(self, top_name=None):
        self.calls.append("goto_top_folder")
        self._folder_index = 0

    def current_folder_name(self):
        if self.folder_names is None:
            return None
        if self._folder_index < len(self.folder_names):
            return self.folder_names[self._folder_index]
        return None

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
        self._folder_index += 1

    def close(self):
        self.calls.append("close")
        self._window_open = False


@pytest.fixture
def export_root(tmp_path: Path) -> Path:
    """Temporary Export tree with test folders based on the top folder name."""
    root = tmp_path / "Export"
    root.mkdir()
    f1, f2, f3, f4, f5 = (root / name for name in TEST_FOLDERS)

    # Folder 1: two photos, one caption, Picasa originals folder.
    make_photo(f1 / "a.jpg", caption="Sunset at the lake")
    make_photo(f1 / "b.jpg", color=(200, 100, 100))
    write_ini(
        f1,
        "[Picasa]\nP2category=Exported Pictures\n\n"
        "[a.jpg]\nrotate=0\n\n"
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
    make_photo(f5 / "e.jpg", color=(120, 180, 120), caption="Family dinner at home")
    write_ini(f5, "[e.jpg]\nrotate=0\n")
    (f5 / "empty_child").mkdir()

    return root

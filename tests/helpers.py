"""Shared fakes so the orchestration can be tested without a desktop."""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw

from picasa_export.config import Rect

HIGHLIGHT = (59, 116, 180)


def tree_image(row_y: int | None, size: tuple[int, int] = (400, 300)) -> Image.Image:
    """A fake window screenshot with the tree selection band at ``row_y``."""
    image = Image.new("RGB", size, (243, 243, 243))
    if row_y is not None:
        draw = ImageDraw.Draw(image)
        draw.rectangle([10, row_y - 8, size[0] - 10, row_y + 8], fill=HIGHLIGHT)
    return image


class FakeCursor:
    """Stands in for ``TreeWalker``."""

    def __init__(self, rows: tuple[int, ...] = (100, 120, 140)) -> None:
        self.rows = list(rows)
        self.position = 0
        self.started = False

    @property
    def current_row_y(self) -> int:
        return self.rows[self.position]

    @property
    def label(self) -> str:
        return f"row {self.current_row_y}"

    def start(self) -> None:
        self.started = True

    def advance(self) -> bool:
        if self.position + 1 >= len(self.rows):
            return False
        self.position += 1
        return True


class FakeActions:
    """Stands in for ``PicasaApp``; writing files simulates Picasa's export."""

    def __init__(
        self,
        root: Path,
        folder_names: tuple[str, ...] = ("alpha", "beta", "gamma"),
        fails: tuple[int, ...] = (),
        empties: tuple[int, ...] = (),
        files_per_folder: int = 2,
    ) -> None:
        self.root = Path(root)
        self.folder_names = list(folder_names)
        self.fails = set(fails)
        self.empties = set(empties)
        self.files_per_folder = files_per_folder
        self.calls: list[tuple] = []
        self.exported = 0

    def select_all_pictures(self) -> None:
        self.calls.append(("select_all",))

    def open_export_dialog(self) -> None:
        self.calls.append(("open_dialog",))

    def confirm_export(self) -> None:
        self.calls.append(("confirm_export",))
        index = self.exported
        self.exported += 1
        if index in self.fails:
            raise RuntimeError("export dialog never appeared")
        if index in self.empties:
            return
        folder = self.root / self.folder_names[index]
        folder.mkdir(parents=True, exist_ok=True)
        for number in range(self.files_per_folder):
            (folder / f"{number:03d}-photo.jpg").write_bytes(b"photo" * 100)

    def clear_selection(self) -> None:
        self.calls.append(("clear_selection",))

    def clear_tray(self) -> None:
        self.calls.append(("clear_tray",))

    def focus(self) -> None:
        self.calls.append(("focus",))

    def wait_until_idle(self) -> bool:
        self.calls.append(("wait_until_idle",))
        return True

    def names(self) -> list[str]:
        return [call[0] for call in self.calls]


TREE_REGION = Rect(8, 88, 235, 290)


class FakeTreeApp:
    """Minimal ``PicasaApp`` surface used by ``TreeWalker``."""

    def __init__(self, rows: tuple[int, ...], folder_rows: set[int], start: int = 0) -> None:
        self.rows = list(rows)
        self.folder_rows = set(folder_rows)
        self.selected = start
        self.clicks: list[int] = []
        self.focused = False
        self.tree_region = TREE_REGION
        self.calibration = _Calibration(self.rows[0], self.tree_region)
        self.driver = _Driver()

    def focus(self) -> None:
        self.focused = True

    def click_tree_row(self, row_y: int) -> None:
        self.clicks.append(row_y)
        assert row_y in self.rows, "clicked a row that does not exist"
        self.selected = self.rows.index(row_y)

    def press_down(self) -> None:
        if self.selected + 1 < len(self.rows):
            self.selected += 1

    def screenshot(self) -> Image.Image:
        return tree_image(self.rows[self.selected])

    def tree_snapshot(self) -> tuple[Image.Image, bytes]:
        image = self.screenshot()
        region = self.tree_region
        return image, image.crop((region.left, region.top, region.right, region.bottom)).tobytes()

    def selected_row_is_folder(self) -> bool:
        return self.rows[self.selected] in self.folder_rows

    def row_is_folder(self, row_y: int, image: Image.Image | None = None) -> bool:
        return row_y in self.folder_rows

    def find_folder_rows(self) -> list[int]:
        return [row for row in self.rows if row in self.folder_rows]


class _Calibration:
    def __init__(self, first_folder_row_y: int, tree_region: Rect) -> None:
        self.tree_first_folder_row_y = first_folder_row_y
        self.tree_region = tree_region
        self.tree_row_click_x = 110


class _Driver:
    def sleep(self, _seconds: float) -> None:
        return None

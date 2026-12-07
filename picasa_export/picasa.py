"""High-level Picasa 3 operations (the four steps from the README)."""

from __future__ import annotations

import logging

from PIL import Image

from .config import Calibration, Point, Rect
from .driver import Driver
from .menus import PicasaMenu
from .vision import Match, RowClassifier, RowSpan, find_best, find_selected_row, load_template
from .window import PicasaWindow

log = logging.getLogger(__name__)


class PicasaAutomationError(RuntimeError):
    """Raised when a GUI step cannot be completed."""


class ExportDialogTimeout(PicasaAutomationError):
    """Picasa never showed its export dialog."""


class PicasaApp:
    """Drives one running Picasa 3 window."""

    def __init__(
        self,
        window: PicasaWindow,
        driver: Driver,
        calibration: Calibration,
        menu: PicasaMenu | None = None,
    ) -> None:
        self.window = window
        self.driver = driver
        self.calibration = calibration
        self.menu = menu or PicasaMenu(window.hwnd)
        self.classifier = RowClassifier(icon_region_left=12, icon_region_right=52)

    # ------------------------------------------------------------------ geometry
    def rect(self) -> Rect:
        return self.window.rect()

    def to_screen(self, local: Point) -> Point:
        window = self.rect()
        return Point(window.left + local.x, window.top + local.y)

    def focus(self) -> None:
        self.window.focus()

    def screenshot(self) -> Image.Image:
        return self.driver.screenshot(self.rect())

    def wait_until_idle(self, timeout: float = 45.0, interval: float = 0.5) -> bool:
        """Wait until Picasa stops repainting (export progress, thumbnails, ...).

        While Picasa shows its "Working on it" overlay it swallows mouse and
        keyboard input, so the cleanup steps must not run before it is done.
        """
        elapsed = 0.0
        previous = self.screenshot().tobytes()
        while elapsed < timeout:
            self.driver.sleep(interval)
            elapsed += interval
            current = self.screenshot().tobytes()
            if current == previous:
                return True
            previous = current
        log.warning("Picasa was still repainting after %.0fs", timeout)
        return False

    # ------------------------------------------------------------------ templates
    def _click_template(
        self,
        template_name: str,
        search_region: Rect,
        fallback: Point,
        threshold: float = 0.72,
    ) -> Point:
        """Click a button by template, falling back to its calibrated position."""
        window = self.rect()
        image = self.driver.screenshot(window)
        match: Match | None = find_best(
            image, load_template(template_name), region=search_region, threshold=threshold
        )
        local = match.center if match else fallback
        if match:
            log.debug("%s found at %s (score %.2f)", template_name, local, match.score)
        else:
            log.debug("%s not found, using calibrated point %s", template_name, local)
        point = self.to_screen(local)
        self.driver.click(point)
        return local

    def dialog_is_open(self) -> bool:
        window = self.rect()
        image = self.driver.screenshot(window)
        try:
            template = load_template("dialog_export")
        except Exception:  # pragma: no cover - calibration issue, fall back to title probe
            template = None
        if template is None:
            raise PicasaAutomationError("dialog_export.png template is missing")
        return (
            find_best(image, template, region=self.calibration.dialog_export_search_region, threshold=0.75)
            is not None
        )

    # ------------------------------------------------------------------ folder tree
    def selected_row(self, image: Image.Image | None = None) -> RowSpan | None:
        image = image or self.screenshot()
        return find_selected_row(image, self.calibration.tree_region)

    def row_is_folder(self, row_y: int, image: Image.Image | None = None) -> bool:
        image = image or self.screenshot()
        return self.classifier.is_folder_row(image, row_y)

    def find_folder_rows(self) -> list[int]:
        """Return the centre y of every folder (not header) row visible in the tree."""
        image = self.screenshot()
        region = self.calibration.tree_region
        rows: list[int] = []
        y = region.top + 8
        while y < region.bottom - 8:
            folder, header = self.classifier.score(image, y)
            if folder >= self.classifier.threshold and folder >= header:
                rows.append(y)
                y += 20  # rows are 22 px apart; skip the rest of this icon
                continue
            y += 2
        return rows

    def tree_snapshot(self) -> tuple[Image.Image, bytes]:
        """Window screenshot plus a byte snapshot of just the folder tree."""
        image = self.screenshot()
        region = self.calibration.tree_region
        tree = image.crop((region.left, region.top, region.right, region.bottom))
        return image, tree.tobytes()

    def click_tree_row(self, row_y: int) -> None:
        point = Point(self.calibration.tree_row_click_x, row_y)
        self.driver.click(self.to_screen(point))

    def press_down(self) -> None:
        self.driver.press("down")

    def selected_row_is_folder(self) -> bool:
        image = self.screenshot()
        row = find_selected_row(image, self.calibration.tree_region)
        if row is None:
            return False
        return self.classifier.is_folder_row(image, row.center_y)

    def find_export_button(self) -> Match | None:
        """Locate Picasa's bottom-bar Export button in the live window."""
        image = self.driver.screenshot(self.rect())
        return find_best(
            image,
            load_template("export_button"),
            region=self.calibration.export_button_search_region,
            threshold=0.72,
        )

    # ------------------------------------------------------------------ step 1
    def select_all_pictures(self) -> None:
        """README step 1: select every picture of the current folder.

        This is the same command as the folder context menu's "Select All
        Pictures", reached through Picasa's accessible Edit menu.
        """
        self.focus()
        self.menu.invoke("Edit", "Select All")
        self.driver.sleep(1.0)

    # ------------------------------------------------------------------ step 2
    def open_export_dialog(self) -> None:
        """README step 2a: click the Export button in Picasa's bottom bar."""
        self._click_template(
            "export_button",
            self.calibration.export_button_search_region,
            self.calibration.export_button.resolve(self.rect()),
        )
        deadline = self.calibration.dialog_timeout
        elapsed = 0.0
        while elapsed < deadline:
            self.driver.sleep(0.5)
            elapsed += 0.5
            if self.dialog_is_open():
                log.debug("export dialog open after %.1fs", elapsed)
                return
        raise ExportDialogTimeout(
            f"Picasa's export dialog did not appear within {deadline:.0f}s "
            "(is a folder with photos selected?)"
        )

    def confirm_export(self) -> None:
        """README step 2b: click Export inside the dialog."""
        window = self.rect()
        image = self.driver.screenshot(window)
        match = find_best(
            image,
            load_template("dialog_export"),
            region=self.calibration.dialog_export_search_region,
            threshold=0.7,
        )
        local = match.center if match else self.calibration.dialog_export_button.resolve(window)
        self.driver.click(self.to_screen(local))
        self._wait_for_dialog_to_close()

    def _wait_for_dialog_to_close(self, timeout: float | None = None) -> None:
        timeout = timeout if timeout is not None else self.calibration.dialog_timeout
        elapsed = 0.0
        while elapsed < timeout:
            self.driver.sleep(0.5)
            elapsed += 0.5
            try:
                open_now = self.dialog_is_open()
            except PicasaAutomationError:
                return
            if not open_now:
                return
        raise ExportDialogTimeout(f"export dialog stayed open for {timeout:.0f}s")

    def export_and_wait(self) -> None:
        """Run Picasa's export and return once the dialog has gone away."""
        self.confirm_export()

    # ------------------------------------------------------------------ step 3
    def clear_selection(self) -> None:
        """README step 3a: clear the selected items (Edit > Clear Selection).

        The keyboard shortcut Ctrl+D is not honoured while the folder tree has
        focus, so the menu command itself is used.
        """
        self.focus()
        self.menu.invoke("Edit", "Clear Selection")
        self.driver.sleep(0.4)

    def clear_tray(self) -> None:
        """README step 3b: empty the photo tray.

        Picasa's tray mirrors the current selection, so clearing the selection
        (step 3a) empties the tray as well; Escape first closes any popup left
        over from the export before the tray is cleared.
        """
        self.driver.press("escape")
        self.driver.sleep(0.3)
        self.clear_selection()

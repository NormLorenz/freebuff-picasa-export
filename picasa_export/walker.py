"""Walk Picasa's folder tree one folder at a time."""

from __future__ import annotations

import logging

from .config import Point
from .picasa import PicasaApp
from .vision import find_selected_row

log = logging.getLogger(__name__)


class WalkerError(RuntimeError):
    """Raised when the folder tree cannot be navigated."""


class TreeWalker:
    """Moves the tree selection down folder by folder.

    Picasa's tree mixes photo folders with group headers (``2017``,
    ``Folders (341)``) whose rows are ~18-28 px apart, so the walker never
    assumes a fixed row height: it locates the highlighted row, presses Down and
    verifies that the highlight moved.  Header rows are skipped by checking the
    row icon (folder icon vs. expand button).
    """

    def __init__(
        self,
        app: PicasaApp,
        settle_seconds: float = 1.4,
        max_header_skips: int = 8,
    ) -> None:
        self.app = app
        self.settle_seconds = settle_seconds
        self.max_header_skips = max_header_skips
        self.current_row_y: int | None = None
        self.index = 0

    # ------------------------------------------------------------------ start
    def start(self, start_row_y: int | None = None) -> None:
        target = start_row_y if start_row_y is not None else self.app.calibration.tree_first_folder_row_y
        rows = self.app.find_folder_rows()
        if not rows:
            raise WalkerError(
                "no photo folders are visible in Picasa's folder tree; "
                "expand the 'Folders' group and scroll the tree to its first folder"
            )
        candidates = [row for row in rows if row >= target - 10]
        row = candidates[0] if candidates else rows[0]
        self.app.focus()
        self.app.click_tree_row(row)
        self.app.driver.sleep(self.settle_seconds)
        if not self.app.selected_row_is_folder():
            raise WalkerError(
                f"the row at y={row} does not look like a photo folder; "
                "select the first folder you want to export and pass --start-row-y"
            )
        self.current_row_y = row
        self.index = 0
        log.info("starting at folder row y=%s", row)

    # ------------------------------------------------------------------ advance
    def advance(self) -> bool:
        """Select the next folder.  Returns False when the tree has no more folders."""
        if self.current_row_y is None:
            raise WalkerError("advance() called before start()")

        previous = self.current_row_y
        self.app.click_tree_row(previous)  # move keyboard focus into the tree
        self.app.driver.sleep(0.3)
        _, before_tree = self.app.tree_snapshot()

        for _attempt in range(self.max_header_skips + 1):
            self.app.press_down()
            self.app.driver.sleep(self.settle_seconds)
            image, tree = self.app.tree_snapshot()
            row = find_selected_row(image, self.app.calibration.tree_region)
            if row is None:
                log.debug("selection highlight lost after Down at y=%s", previous)
                return False

            if row.center_y == previous and tree == before_tree:
                # Neither the highlight nor the tree content moved: no more rows.
                log.info("selection did not move; assuming the end of the folder tree")
                return False

            if self.app.row_is_folder(row.center_y, image):
                self.current_row_y = row.center_y
                self.index += 1
                log.debug("moved to folder row y=%s", row.center_y)
                return True

            # A group header (a year, "Folders (341)", ...): step over it.
            log.debug("skipping header row at y=%s", row.center_y)
            previous = row.center_y
            before_tree = tree

        log.warning("could not find another folder row below y=%s", self.current_row_y)
        return False

    @property
    def label(self) -> str:
        return f"row {self.current_row_y}" if self.current_row_y is not None else "unknown row"

    def click_point(self) -> Point:
        return Point(self.app.calibration.tree_row_click_x, self.current_row_y or 0)

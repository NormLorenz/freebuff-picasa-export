"""Screen inspection helpers: template matching and tree-row detection.

Only NumPy and Pillow are used, so no OpenCV dependency is required.
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image

from .config import TEMPLATES_DIR, Point, Rect


class TemplateMissing(RuntimeError):
    """Raised when a calibration template file is absent."""


@dataclass(frozen=True)
class Match:
    rect: Rect
    score: float

    @property
    def center(self) -> Point:
        return self.rect.center


@dataclass(frozen=True)
class RowSpan:
    """A horizontal band in the folder tree, e.g. the highlighted row."""

    top: int
    bottom: int

    @property
    def height(self) -> int:
        return self.bottom - self.top + 1

    @property
    def center_y(self) -> int:
        return (self.top + self.bottom) // 2


def _gray(image: Image.Image) -> np.ndarray:
    return np.asarray(image.convert("L"), dtype=np.float32)


def _clip_region(region: Rect, size: tuple[int, int]) -> Rect:
    width, height = size
    left = max(0, min(region.left, width))
    top = max(0, min(region.top, height))
    right = max(left + 1, min(region.right, width))
    bottom = max(top + 1, min(region.bottom, height))
    return Rect(left, top, right, bottom)


def find_all(
    image: Image.Image,
    template: Image.Image,
    region: Rect | None = None,
    threshold: float = 0.8,
) -> list[Match]:
    """Return every position where ``template`` appears with a correlation >= threshold."""
    hay_full = _gray(image)
    tpl = _gray(template)
    if tpl.size == 0 or hay_full.size == 0:
        return []

    hay = hay_full
    offset = Point(0, 0)
    if region is not None:
        region = _clip_region(region, (image.width, image.height))
        hay = hay_full[region.top : region.bottom, region.left : region.right]
        offset = Point(region.left, region.top)

    th, tw = tpl.shape
    if hay.shape[0] < th or hay.shape[1] < tw:
        return []

    centred = tpl - tpl.mean()
    tpl_norm = float(np.sqrt((centred**2).sum()))
    if tpl_norm == 0:
        return []

    windows = np.lib.stride_tricks.sliding_window_view(hay, (th, tw))
    patch_mean = windows.mean(axis=(2, 3), keepdims=True)
    deviation = windows - patch_mean
    numerator = (deviation * centred).sum(axis=(2, 3))
    denominator = np.sqrt((deviation**2).sum(axis=(2, 3))) * tpl_norm
    with np.errstate(divide="ignore", invalid="ignore"):
        scores = np.where(denominator > 0, numerator / denominator, 0.0)

    # Non-maximum suppression: keep the best hit per template-sized cell.
    matches: list[Match] = []
    work = scores.copy()
    while work.size:
        index = int(np.argmax(work))
        if work.flat[index] < threshold:
            break
        row, col = divmod(index, work.shape[1])
        matches.append(
            Match(
                rect=Rect(
                    offset.x + col,
                    offset.y + row,
                    offset.x + col + tw,
                    offset.y + row + th,
                ),
                score=float(work[row, col]),
            )
        )
        work[max(0, row - th + 1) : row + th, max(0, col - tw + 1) : col + tw] = -1.0
    return matches


def find_best(
    image: Image.Image,
    template: Image.Image,
    region: Rect | None = None,
    threshold: float = 0.8,
) -> Match | None:
    matches = find_all(image, template, region=region, threshold=threshold)
    if not matches:
        return None
    return max(matches, key=lambda match: match.score)


def find_selected_row(
    image: Image.Image,
    region: Rect,
    min_height: int = 12,
    min_ratio: float = 0.3,
) -> RowSpan | None:
    """Find the blue selection band in the folder tree.

    The highlighted row is the only band of the tree painted in Picasa's
    selection blue.  The label text sits on top of it, so the ratio threshold
    allows for white glyph pixels; every other row has no blue at all.
    """
    region = _clip_region(region, (image.width, image.height))
    rgb = np.asarray(image.convert("RGB"), dtype=np.int16)
    left = region.left + int(region.width * 0.55)
    right = region.right - 12
    if right - left < 10:
        return None
    strip = rgb[region.top : region.bottom, left:right]
    red, green, blue = strip[..., 0], strip[..., 1], strip[..., 2]
    blue_mask = (blue > red + 25) & (blue > 110) & (red < 160) & (green < 175)
    ratio = blue_mask.mean(axis=1)

    best: RowSpan | None = None
    run_start: int | None = None
    for index, value in enumerate(ratio):
        hit = value >= min_ratio
        if hit and run_start is None:
            run_start = index
        elif not hit and run_start is not None:
            span = RowSpan(region.top + run_start, region.top + index - 1)
            if span.height >= min_height and (best is None or span.height > best.height):
                best = span
            run_start = None
    if run_start is not None:
        span = RowSpan(region.top + run_start, region.top + len(ratio) - 1)
        if span.height >= min_height and (best is None or span.height > best.height):
            best = span
    return best


@lru_cache(maxsize=None)
def load_template(name: str, directory: str | None = None) -> Image.Image:
    """Load a template image by name (``export_button`` -> ``export_button.png``)."""
    folder = Path(directory) if directory else TEMPLATES_DIR
    path = folder / f"{name}.png"
    if not path.exists():
        raise TemplateMissing(
            f"template {path} is missing; re-run `python tools/calibrate.py` "
            "while Picasa is open"
        )
    return Image.open(path).convert("RGB")


class RowClassifier:
    """Decides whether a tree row is a photo folder or a group header.

    Group headers (``2017``, ``Folders (341)``) show a round expand button where
    folders show a folder icon, so a template match in the icon column is
    enough.  Both the normal and the highlighted (selected) variants are tried.
    """

    def __init__(
        self,
        icon_region_left: int,
        icon_region_right: int,
        folder_templates: tuple[str, ...] = ("folder_icon", "folder_icon_selected"),
        header_templates: tuple[str, ...] = ("header_expanded", "header_collapsed"),
        threshold: float = 0.74,
    ) -> None:
        self.icon_left = icon_region_left
        self.icon_right = icon_region_right
        self.folder_templates = folder_templates
        self.header_templates = header_templates
        self.threshold = threshold

    def _row_region(self, row_y: int) -> Rect:
        return Rect(self.icon_left, row_y - 11, self.icon_right, row_y + 11)

    def score(self, image: Image.Image, row_y: int) -> tuple[float, float]:
        """Return (best folder score, best header score) for the row."""
        region = self._row_region(row_y)
        folder = 0.0
        for name in self.folder_templates:
            try:
                template = load_template(name)
            except TemplateMissing:
                continue
            match = find_best(image, template, region=region, threshold=0.0)
            if match:
                folder = max(folder, match.score)
        header = 0.0
        for name in self.header_templates:
            try:
                template = load_template(name)
            except TemplateMissing:
                continue
            match = find_best(image, template, region=region, threshold=0.0)
            if match:
                header = max(header, match.score)
        return folder, header

    def is_folder_row(self, image: Image.Image, row_y: int) -> bool:
        folder, header = self.score(image, row_y)
        return folder >= self.threshold and folder >= header

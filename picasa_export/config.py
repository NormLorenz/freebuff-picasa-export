"""Calibration data and geometry helpers for the Picasa window.

Picasa 3 is a single owner-drawn window, so every control has to be addressed by
a window-relative coordinate.  ``assets/calibration.json`` stores those
coordinates and the pixel templates captured from a reference window.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

PACKAGE_ROOT = Path(__file__).resolve().parent
PROJECT_ROOT = PACKAGE_ROOT.parent
ASSETS_DIR = PROJECT_ROOT / "assets"
TEMPLATES_DIR = ASSETS_DIR / "templates"
DEFAULT_CALIBRATION_PATH = ASSETS_DIR / "calibration.json"

ANCHORS = ("top_left", "bottom_right")


class ConfigError(RuntimeError):
    """Raised when calibration data is missing or malformed."""


@dataclass(frozen=True)
class Point:
    x: int
    y: int


@dataclass(frozen=True)
class Rect:
    left: int
    top: int
    right: int
    bottom: int

    @classmethod
    def from_values(cls, values: list[int] | tuple[int, ...]) -> "Rect":
        if len(values) != 4:
            raise ConfigError(f"rectangle needs 4 values, got {values!r}")
        return cls(*(int(v) for v in values))

    @property
    def width(self) -> int:
        return self.right - self.left

    @property
    def height(self) -> int:
        return self.bottom - self.top

    @property
    def center(self) -> Point:
        return Point(self.left + self.width // 2, self.top + self.height // 2)

    def to_list(self) -> list[int]:
        return [self.left, self.top, self.right, self.bottom]

    def contains(self, point: Point) -> bool:
        return self.left <= point.x < self.right and self.top <= point.y < self.bottom


@dataclass(frozen=True)
class Anchor:
    """A point stored relative to one corner of the window."""

    x: int
    y: int
    anchor: str = "top_left"

    @classmethod
    def from_dict(cls, data: dict) -> "Anchor":
        try:
            anchor = Anchor(int(data["x"]), int(data["y"]), str(data.get("anchor", "top_left")))
        except (KeyError, TypeError, ValueError) as exc:
            raise ConfigError(f"invalid anchor {data!r}") from exc
        if anchor.anchor not in ANCHORS:
            raise ConfigError(f"unknown anchor type {anchor.anchor!r}, expected one of {ANCHORS}")
        return anchor

    def resolve(self, window: Rect) -> Point:
        if self.anchor == "bottom_right":
            return Point(window.right + self.x, window.bottom + self.y)
        return Point(window.left + self.x, window.top + self.y)


@dataclass(frozen=True)
class Calibration:
    reference_window_size: tuple[int, int]
    window_title_contains: str
    tree_region: Rect
    tree_row_click_x: int
    tree_first_folder_row_y: int
    export_button: Anchor
    export_button_search_region: Rect
    dialog_export_button: Anchor
    dialog_export_search_region: Rect
    export_root: Path
    settle_seconds: float = 1.4
    dialog_timeout: float = 20.0
    export_timeout: float = 600.0

    @classmethod
    def load(cls, path: Path | None = None) -> "Calibration":
        path = Path(path or DEFAULT_CALIBRATION_PATH)
        if not path.exists():
            raise ConfigError(
                f"calibration file not found: {path}\nRun `python tools/calibrate.py` to create it."
            )
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise ConfigError(f"calibration file {path} is not valid JSON: {exc}") from exc

        required = [
            "reference_window_size",
            "tree_region",
            "tree_row_click_x",
            "tree_first_folder_row_y",
            "export_button",
            "export_button_search_region",
            "dialog_export_button",
            "dialog_export_search_region",
            "export_root",
        ]
        missing = [key for key in required if key not in data]
        if missing:
            raise ConfigError(f"calibration file {path} is missing keys: {', '.join(missing)}")

        size = data["reference_window_size"]
        if len(size) != 2:
            raise ConfigError("reference_window_size must be [width, height]")

        return cls(
            reference_window_size=(int(size[0]), int(size[1])),
            window_title_contains=str(data.get("window_title_contains", "picasa")),
            tree_region=Rect.from_values(data["tree_region"]),
            tree_row_click_x=int(data["tree_row_click_x"]),
            tree_first_folder_row_y=int(data["tree_first_folder_row_y"]),
            export_button=Anchor.from_dict(data["export_button"]),
            export_button_search_region=Rect.from_values(data["export_button_search_region"]),
            dialog_export_button=Anchor.from_dict(data["dialog_export_button"]),
            dialog_export_search_region=Rect.from_values(data["dialog_export_search_region"]),
            export_root=Path(str(data["export_root"])).expanduser(),
            settle_seconds=float(data.get("settle_seconds", 1.4)),
            dialog_timeout=float(data.get("dialog_timeout", 20.0)),
            export_timeout=float(data.get("export_timeout", 600.0)),
        )

    def override(
        self,
        *,
        export_root: Path | None = None,
        settle_seconds: float | None = None,
        export_timeout: float | None = None,
        first_folder_row_y: int | None = None,
    ) -> "Calibration":
        from dataclasses import replace

        changes: dict = {}
        if export_root is not None:
            changes["export_root"] = Path(export_root).expanduser()
        if settle_seconds is not None:
            changes["settle_seconds"] = float(settle_seconds)
        if export_timeout is not None:
            changes["export_timeout"] = float(export_timeout)
        if first_folder_row_y is not None:
            changes["tree_first_folder_row_y"] = int(first_folder_row_y)
        return replace(self, **changes) if changes else self

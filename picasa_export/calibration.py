"""Calibrated positions of Picasa 3 controls.

The values come from ``Screenshot 2026-12-29 081441.png`` (1102 x 710 pixels).
They are in pixel space of that window.  At run time each point is scaled to
the real window size, so a different DPI does not move the clicks.

A layout file (JSON) can override any field.  Example::

    {
      "first_folder": {"x": 85, "y": 163},
      "select_all_menu_offset": {"x": 46, "y": 18},
      "save_min_colorful_pixels": 60
    }
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, fields
from pathlib import Path
from typing import Any

REFERENCE_WIDTH = 1102
REFERENCE_HEIGHT = 710
WINDOW_TITLE = "Picasa 3"


@dataclass(frozen=True)
class Point:
    x: int
    y: int


@dataclass
class PicasaLayout:
    window_title: str = WINDOW_TITLE
    window_width: int = REFERENCE_WIDTH
    window_height: int = REFERENCE_HEIGHT

    # "Folders (346)" header and the first folder row in the left tree.
    folders_header: Point = Point(50, 141)
    first_folder: Point = Point(85, 163)
    # The folder list panel ends at this x (right) and y (bottom).
    # In the wider folder area the list text ends at x=276, the scrollbar
    # starts at x=277, and the blue status bar starts at y=606.
    folder_list_right: int = 277
    folder_list_bottom: int = 606
    # Point inside the folder list.  The mouse wheel scrolls the list here.
    folder_list_center: Point = Point(140, 360)

    # Right-click the header area of the highlighted folder at the top of the
    # photo pane.  Clicking in another folder section moves the selection down
    # to that folder.  The folder context menu then opens at the click point.
    photo_right_click: Point = Point(600, 120)
    # The 'Select All Pictures' item is the second row of the folder menu.
    select_all_menu_offset: Point = Point(60, 43)

    # First picture thumbnail in the photo grid.  Step 5 right-clicks it.
    first_picture: Point = Point(398, 284)
    # Size of the picture context menu to search from the click point.
    menu_width: int = 420
    menu_height: int = 360

    # "Save (Ctrl+S)" floppy icon in the folder toolbar.  It shows when the
    # Save action is enabled.  In the reference screenshot the icon is
    # disabled (grey-blue): 59 colourful pixels.  The live Picasa window has
    # a left frame inset, so the icon sits at x=470: enabled 138 colourful
    # pixels, disabled about 60.
    save_icon_center: Point = Point(470, 154)
    save_icon_half_width: int = 12
    save_icon_half_height: int = 12
    # The icon has colour when enabled.  It is grey when disabled.
    save_color_difference: int = 25
    save_min_colorful_pixels: int = 90


def _parse_point(value: Any, default: Point) -> Point:
    if isinstance(value, Point):
        return value
    if isinstance(value, dict):
        return Point(int(value["x"]), int(value["y"]))
    if isinstance(value, (list, tuple)) and len(value) == 2:
        return Point(int(value[0]), int(value[1]))
    raise ValueError(f"Invalid point value: {value!r}")


def load_layout(path: str | Path | None = None) -> PicasaLayout:
    """Return the default layout, with optional JSON overrides from *path*."""
    layout = PicasaLayout()
    if path is None:
        return layout

    data = json.loads(Path(path).read_text(encoding="utf-8"))
    valid = {field.name for field in fields(PicasaLayout)}
    for key, value in data.items():
        if key not in valid:
            raise ValueError(f"Unknown layout field: {key}")
        current = getattr(layout, key)
        if isinstance(current, Point):
            value = _parse_point(value, current)
        setattr(layout, key, value)
    return layout


def layout_to_dict(layout: PicasaLayout) -> dict[str, Any]:
    return asdict(layout)


def scale_point(
    point: Point,
    window_left: int,
    window_top: int,
    window_width: int,
    window_height: int,
    layout: PicasaLayout,
) -> tuple[int, int]:
    """Scale a reference point to the actual window rectangle."""
    scale_x = window_width / layout.window_width
    scale_y = window_height / layout.window_height
    x = window_left + round(point.x * scale_x)
    y = window_top + round(point.y * scale_y)
    return x, y

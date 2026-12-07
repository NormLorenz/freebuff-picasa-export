"""Capture a live Picasa screenshot and measure its folder-tree geometry.

Saves ``calibration/live_now.png`` (the source for the tree icon templates) and
prints the measurements needed to refresh ``assets/calibration.json`` when
Picasa's layout or Windows display scaling changes:

    python tools/capture_window.py
    python tools/crop_templates.py
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pyautogui
from PIL import Image
from pywinauto import Desktop

CAL = Path(__file__).resolve().parent.parent / "calibration"


def picasa_window():
    for window in Desktop(backend="uia").windows():
        try:
            if "picasa" in window.window_text().lower():
                return window
        except Exception:
            continue
    raise SystemExit("Picasa window not found; start Picasa first")


def group_rows(mask: np.ndarray, top: int, left: int, minimum: int = 3) -> list[tuple[int, int, int, int]]:
    rows = np.where(mask[top:640, left : left + 40].sum(axis=1) >= minimum)[0] + top
    groups: list[list[int]] = []
    for y in rows:
        if groups and y - groups[-1][-1] <= 3:
            groups[-1].append(y)
        else:
            groups.append([y])
    result = []
    for group in groups:
        band = slice(group[0], group[-1] + 1)
        xs = np.where(mask[band, left : left + 40].any(axis=0))[0] + left
        result.append((group[0], group[-1], (group[0] + group[-1]) // 2, int(xs.mean())))
    return result


def main() -> None:
    window = picasa_window()
    window.set_focus()
    box = window.rectangle()
    image = pyautogui.screenshot(
        region=(box.left, box.top, box.width(), box.height())
    ).convert("RGB")
    CAL.mkdir(exist_ok=True)
    image.save(CAL / "live_now.png")
    print(f"window {box.width()}x{box.height()} at ({box.left}, {box.top})")
    print(f"saved {CAL / 'live_now.png'}")

    pixels = np.asarray(image, dtype=np.int16)
    blue = (
        (pixels[..., 2] > pixels[..., 0] + 25)
        & (pixels[..., 2] > 110)
        & (pixels[..., 0] < 160)
        & (pixels[..., 1] < 175)
    )
    selected = [y for y, ratio in enumerate(blue[:, 60:220].mean(axis=1)) if ratio > 0.6]
    if selected:
        print(f"selected row band: y {min(selected)}..{max(selected)}")

    gold = (
        (pixels[..., 0] > 150)
        & (pixels[..., 1] > 100)
        & (pixels[..., 2] < 140)
        & ((pixels[..., 0] - pixels[..., 2]) > 50)
    )
    folders = group_rows(gold, 80, 20)
    print("folder icon rows (top, bottom, centre, mean x):")
    for row in folders:
        print("  ", row)
    if len(folders) >= 2:
        pitches = [b[2] - a[2] for a, b in zip(folders, folders[1:]) if 0 < b[2] - a[2] < 40]
        if pitches:
            print(f"row pitch: {sorted(pitches)[len(pitches) // 2]} px")
    print(
        "Update assets/calibration.json (tree_first_folder_row_y) and re-run "
        "python tools/crop_templates.py if these values changed."
    )


if __name__ == "__main__":
    main()

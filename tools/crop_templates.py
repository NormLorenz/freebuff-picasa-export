"""Crop the pixel templates the automation uses, from saved calibration screenshots.

Usage:  python tools/crop_templates.py

The boxes below are window-relative and were measured on a 1152x737 Picasa 3
window (see assets/calibration.json).  Run this after taking fresh screenshots
into calibration/ if Picasa's layout changes:

- ``live_now.png`` / ``window.png``: a normal Picasa window (``tools/capture_window.py``)
- ``export_dialog.png``: a screenshot taken while the *Export to Folder* dialog
  is open (needed only to refresh the dialog's Export button template)

Templates whose screenshot is missing are left untouched.
"""

from __future__ import annotations

from pathlib import Path

from PIL import Image

BASE = Path(__file__).resolve().parent.parent
CAL = BASE / "calibration"
TEMPLATES = BASE / "assets" / "templates"
TEMPLATES.mkdir(parents=True, exist_ok=True)

# name: (screenshot, left, top, right, bottom)
# Measured on a 1152x737 window: tree rows are 22 px apart, folder icons sit at
# x 26..50 with their centre on the row centre, group headers show a round
# green/red expand button at x 12..34.
CROPS = {
    "export_button": ("window.png", 672, 670, 728, 708),
    "dialog_export": ("export_dialog.png", 646, 556, 730, 582),
    "folder_icon": ("live_now.png", 26, 335, 50, 353),
    "folder_icon_selected": ("live_now.png", 26, 311, 50, 329),
    "header_expanded": ("live_now.png", 12, 267, 34, 285),
}

previews = []
for name, (source, left, top, right, bottom) in CROPS.items():
    path = CAL / source
    if not path.exists():
        print(f"skipping {name}: {path.name} is missing (keep the existing template)")
        continue
    image = Image.open(path).convert("RGB").crop((left, top, right, bottom))
    out = TEMPLATES / f"{name}.png"
    image.save(out)
    print(f"wrote {out.relative_to(BASE)} {image.size}")
    previews.append(image.resize((image.width * 5, image.height * 5), Image.NEAREST))

pad = 12
width = max(p.width for p in previews) + pad * 2
height = sum(p.height + pad for p in previews) + pad
sheet = Image.new("RGB", (width, height), "white")
y = pad
for preview in previews:
    sheet.paste(preview, (pad, y))
    y += preview.height + pad
sheet.save(CAL / "template_sheet.png")
print(f"wrote calibration/template_sheet.png {sheet.size}")

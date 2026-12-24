"""Photo caption rendering for step 9.

The caption is drawn as white text on a dark band at the bottom of the photo.
The database stores the band height, so a later update or delete first cuts
off the old band and then draws the new caption (or leaves the photo clean).
"""

from __future__ import annotations

import os
import tempfile
from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from .config import PHOTO_EXTENSIONS
from .database import CaptionDatabase
from .filesystem import list_photos, relative_key

FORMAT_BY_EXTENSION = {
    ".jpg": "JPEG",
    ".jpeg": "JPEG",
    ".png": "PNG",
    ".bmp": "BMP",
    ".gif": "GIF",
    ".tif": "TIFF",
    ".tiff": "TIFF",
    ".webp": "WEBP",
}

MAX_CAPTION_FRACTION = 0.35


@dataclass
class CaptionResult:
    key: str
    action: str  # add, update, delete, keep, missing, failed
    status: str  # ok, skipped, failed
    detail: str = ""


def _load_font(size: int):
    for name in ("arial.ttf", "DejaVuSans.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    try:
        return ImageFont.load_default(size=size)
    except TypeError:
        return ImageFont.load_default()


def _wrap_text(text: str, font, max_width: int) -> list[str]:
    words = text.split()
    if not words:
        return []
    lines: list[str] = []
    current = words[0]
    for word in words[1:]:
        candidate = f"{current} {word}"
        if font.getlength(candidate) <= max_width:
            current = candidate
        else:
            lines.append(current)
            current = word
    lines.append(current)
    return lines


def _draw_caption_band(image: Image.Image, caption: str) -> tuple[Image.Image, int]:
    """Return a new image with the caption band added at the bottom."""
    width, height = image.size
    font_size = max(12, width // 45)
    font = _load_font(font_size)
    padding = max(6, font_size // 2)
    max_text_width = max(1, width - 2 * padding)
    lines = _wrap_text(caption, font, max_text_width)
    line_height = font_size + max(2, font_size // 4)
    max_band_height = max(line_height + 2 * padding, int(height * MAX_CAPTION_FRACTION))
    while len(lines) * line_height + 2 * padding > max_band_height and font_size > 9:
        font_size -= 1
        font = _load_font(font_size)
        padding = max(4, font_size // 2)
        line_height = font_size + max(2, font_size // 4)
        lines = _wrap_text(caption, font, max(1, width - 2 * padding))
    band_height = len(lines) * line_height + 2 * padding

    output = Image.new(image.mode, (width, height + band_height), (0, 0, 0))
    output.paste(image, (0, 0))
    draw = ImageDraw.Draw(output)
    top = height
    draw.rectangle((0, top, width, height + band_height), fill=(0, 0, 0))
    y = top + padding
    for line in lines:
        text_width = font.getlength(line)
        x = max(padding, (width - text_width) // 2)
        draw.text((x, y), line, fill=(255, 255, 255), font=font)
        y += line_height
    return output, band_height


def _jpeg_photoshop_segment(data: bytes) -> bytes | None:
    """Return the APP13 Photoshop segment (IPTC) from JPEG bytes."""
    index = 2
    while index + 4 <= len(data) and data[index] == 0xFF:
        marker = data[index + 1]
        if marker in (0xDA, 0xD9):
            break
        length = int.from_bytes(data[index + 2:index + 4], "big")
        segment = data[index:index + 2 + length]
        if marker == 0xED and segment[4:18] == b"Photoshop 3.0\x00":
            return segment
        index += 2 + length
    return None


def _save_image(image: Image.Image, path: Path, original_info: dict) -> None:
    fmt = FORMAT_BY_EXTENSION.get(path.suffix.lower(), "JPEG")
    suffix = path.suffix
    fd, temp_name = tempfile.mkstemp(dir=str(path.parent), suffix=suffix)
    os.close(fd)
    temp_path = Path(temp_name)
    original_bytes = path.read_bytes() if fmt == "JPEG" else b""
    try:
        save_kwargs = {}
        xmp = original_info.get("xmp")
        if xmp and fmt in ("JPEG", "WEBP"):
            save_kwargs["xmp"] = xmp
        if fmt == "JPEG":
            save_kwargs.update(quality=95, subsampling=0)
            if original_info.get("exif"):
                save_kwargs["exif"] = original_info["exif"]
        elif fmt == "PNG" and original_info.get("exif"):
            save_kwargs["exif"] = original_info["exif"]
        image.save(temp_path, format=fmt, **save_kwargs)
        if fmt == "JPEG":
            segment = _jpeg_photoshop_segment(original_bytes)
            if segment:
                saved = temp_path.read_bytes()
                temp_path.write_bytes(saved[:2] + segment + saved[2:])
        os.replace(temp_path, path)
    finally:
        if temp_path.exists():
            temp_path.unlink()


def render_photo_caption(
    path: Path,
    new_caption: str | None,
    old_band_height: int = 0,
) -> int:
    """Apply *new_caption* to *path*.  Return the new band height (0 = none)."""
    with Image.open(path) as opened:
        opened.load()
        original_info = dict(opened.info)
        image = opened
        if old_band_height > 0 and image.height > old_band_height:
            image = image.crop((0, 0, image.width, image.height - old_band_height))
        if image.mode not in ("RGB", "RGBA"):
            image = image.convert("RGBA" if "A" in image.getbands() else "RGB")
        if new_caption:
            image, band_height = _draw_caption_band(image, new_caption)
        else:
            band_height = 0
        _save_image(image, path, original_info)
    return band_height


def sync_captions(
    root: str | Path, database: CaptionDatabase, report=None
) -> list[CaptionResult]:
    """Add, update, delete, or keep the rendered caption on each photo."""
    root = Path(root)
    results: list[CaptionResult] = []
    records = {record.path: record for record in database.all_records()}
    photo_keys: dict[str, Path] = {}
    for photo in list_photos(root):
        if photo.suffix.lower() not in PHOTO_EXTENSIONS:
            continue
        photo_keys[relative_key(root, photo)] = photo

    all_keys = sorted(set(records) | set(photo_keys))
    for key in all_keys:
        record = records.get(key)
        photo = photo_keys.get(key)
        folder = key.rsplit("/", 1)[0] if "/" in key else ""
        filename = key.rsplit("/", 1)[-1]

        if photo is None:
            result = CaptionResult(key, "missing", "skipped", "photo file not found")
            results.append(result)
            if report is not None:
                report.add(9, "caption_missing", "skipped", folder, filename, result.detail)
            continue

        desired = record.desired_caption if record else None
        rendered = record.rendered_caption if record else None
        band_height = record.band_height if record else 0

        if desired == rendered:
            if record is not None and (desired is not None or rendered is not None):
                result = CaptionResult(key, "keep", "ok", "caption unchanged")
                results.append(result)
                if report is not None:
                    report.add(9, "keep_caption", "ok", folder, filename, result.detail)
            continue

        if rendered is None and desired is not None:
            action = "add"
        elif rendered is not None and desired is not None:
            action = "update"
        else:
            action = "delete"

        try:
            new_band_height = render_photo_caption(
                photo,
                desired,
                old_band_height=band_height if rendered is not None else 0,
            )
            database.update_rendered(key, desired, new_band_height)
            result = CaptionResult(
                key,
                action,
                "ok",
                f"caption={desired!r}" if desired is not None else "caption removed",
            )
        except Exception as exc:  # report the failure and continue
            result = CaptionResult(key, "failed", "failed", f"{action}: {exc}")
        results.append(result)
        if report is not None:
            report.add(
                9,
                f"{action}_caption" if result.status == "ok" else "caption_error",
                result.status,
                folder,
                filename,
                result.detail,
            )
    return results

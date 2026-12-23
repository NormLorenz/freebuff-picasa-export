"""Read captions from Picasa ``.picasa.ini`` files.

Picasa stores a caption for each photo as a ``caption=...`` line in the
``[photo-name.jpg]`` section of ``.picasa.ini`` in the photo folder.
"""

from __future__ import annotations

from pathlib import Path

from .config import PICASA_INI_NAME, PHOTO_EXTENSIONS
from .filesystem import relative_key


def parse_ini_captions(text: str) -> dict[str, str | None]:
    """Return ``{filename: caption}`` for each photo section with a caption.

    An empty ``caption=`` line returns ``None``.  This means the caption was
    removed in Picasa.  Section names are kept as written in the file.
    """
    captions: dict[str, str | None] = {}
    current_section: str | None = None
    current_has_caption = False

    def finish_section() -> None:
        nonlocal current_section, current_has_caption
        if current_section is not None and current_has_caption:
            captions[current_section] = captions.get(current_section)
        current_section = None
        current_has_caption = False

    for raw_line in text.splitlines():
        line = raw_line.strip().lstrip("\ufeff")
        if not line:
            continue
        if line.startswith("[") and line.endswith("]"):
            finish_section()
            current_section = line[1:-1].strip()
            continue
        if current_section is None or "=" not in line:
            continue
        key, value = line.split("=", 1)
        if key.strip().lower() != "caption":
            continue
        caption = value.strip()
        captions[current_section] = caption if caption else None
        current_has_caption = True

    finish_section()
    return captions


def read_ini_captions(path: str | Path) -> dict[str, str | None]:
    data = Path(path).read_bytes()
    for encoding in ("utf-8-sig", "utf-16", "mbcs", "latin-1"):
        try:
            text = data.decode(encoding)
            break
        except (UnicodeDecodeError, LookupError):
            continue
    else:
        text = data.decode("utf-8", errors="replace")
    return parse_ini_captions(text)


def _photo_files_in_folder(folder: Path) -> list[Path]:
    return sorted(
        item
        for item in folder.iterdir()
        if item.is_file() and item.suffix.lower() in PHOTO_EXTENSIONS
    )


def harvest_ini_captions(root: str | Path, database) -> dict[str, int]:
    """Store captions from all .picasa.ini files in *database*.

    Run this before step 8 deletes the .picasa.ini files.  For each folder that
    has a .picasa.ini file, every photo in that folder without a caption entry
    gets a cleared caption (``None``), which signals a caption deletion.
    """
    root = Path(root)
    stats = {"files": 0, "updated": 0, "cleared": 0}
    for ini in sorted(root.rglob(PICASA_INI_NAME)):
        if not ini.is_file():
            continue
        folder = ini.parent
        captions = read_ini_captions(ini)
        by_lower = {name.lower(): value for name, value in captions.items()}
        stats["files"] += 1
        for photo in _photo_files_in_folder(folder):
            key = relative_key(root, photo)
            caption = by_lower.get(photo.name.lower())
            database.set_desired(key, folder=key.rsplit("/", 1)[0] if "/" in key else "", filename=photo.name, caption=caption)
            if caption is None:
                stats["cleared"] += 1
            else:
                stats["updated"] += 1
    return stats

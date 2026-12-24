"""Read the Title (caption) stored in each photo file.

Picasa saves a photo caption into the photo file as XMP ``dc:description``
and as IPTC ``Caption/Abstract`` (record 2, dataset 120).  Windows Explorer
shows this value as the photo ``Title``.
"""

from __future__ import annotations

import xml.etree.ElementTree as ET
from pathlib import Path

from PIL import Image, IptcImagePlugin

from .filesystem import list_photos, relative_key

DC_NS = "http://purl.org/dc/elements/1.1/"
RDF_NS = "http://www.w3.org/1999/02/22-rdf-syntax-ns#"
XML_LANG = "{http://www.w3.org/XML/1998/namespace}lang"


def parse_xmp_caption(xmp: bytes | str) -> str | None:
    """Return the XMP ``dc:description`` text, or None."""
    if isinstance(xmp, str):
        xmp = xmp.encode("utf-8")
    try:
        root = ET.fromstring(xmp)
    except ET.ParseError:
        return None
    for description in root.iter(f"{{{DC_NS}}}description"):
        items = list(description.iter(f"{{{RDF_NS}}}li"))
        if items:
            chosen = None
            for item in items:
                if item.get(XML_LANG) == "x-default":
                    chosen = item
                    break
            if chosen is None:
                chosen = items[0]
            text = (chosen.text or "").strip()
        else:
            text = (description.text or "").strip()
        if text:
            return text
    return None


def _decode_iptc(value) -> str | None:
    if isinstance(value, list):
        value = value[0] if value else b""
    if not isinstance(value, bytes):
        return None
    for encoding in ("utf-8", "latin-1"):
        try:
            text = value.decode(encoding).strip()
        except UnicodeDecodeError:
            continue
        if text:
            return text
    return None


def read_photo_caption(path: str | Path) -> str | None:
    """Return the Title stored in the photo file, or None."""
    path = Path(path)
    try:
        with Image.open(path) as image:
            xmp = image.info.get("xmp")
            if xmp:
                caption = parse_xmp_caption(xmp)
                if caption:
                    return caption
            try:
                iptc = IptcImagePlugin.getiptcinfo(image)
            except Exception:
                iptc = None
            if iptc:
                caption = _decode_iptc(iptc.get((2, 120)))
                if caption:
                    return caption
    except Exception:
        return None
    return None


def harvest_photo_captions(root: str | Path, database) -> dict[str, int]:
    """Store the Title from each photo file in *database*.

    Run this before step 8 deletes the .picasa.ini files.  A photo without a
    Title gets a cleared caption (``None``), which signals a caption deletion.
    """
    root = Path(root)
    stats = {"photos": 0, "updated": 0, "cleared": 0}
    for photo in list_photos(root):
        key = relative_key(root, photo)
        folder = key.rsplit("/", 1)[0] if "/" in key else ""
        caption = read_photo_caption(photo)
        database.set_desired(
            key, caption, folder=folder, filename=photo.name
        )
        stats["photos"] += 1
        if caption is None:
            stats["cleared"] += 1
        else:
            stats["updated"] += 1
    return stats

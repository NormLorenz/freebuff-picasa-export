from pathlib import Path

from conftest import add_iptc_caption, make_photo, write_ini

from picasa_export.config import TOP_FOLDER
from picasa_export.database import CaptionDatabase
from picasa_export.photo_metadata import (
    harvest_photo_captions,
    parse_xmp_caption,
    read_photo_caption,
)


def test_parse_xmp_caption_reads_x_default_with_special_characters():
    xmp = (
        '<rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#" '
        'xmlns:dc="http://purl.org/dc/elements/1.1/">'
        '<rdf:Description><dc:description><rdf:Alt>'
        '<rdf:li xml:lang="x-default">100% fun = great day</rdf:li>'
        '</rdf:Alt></dc:description></rdf:Description></rdf:RDF>'
    )
    assert parse_xmp_caption(xmp) == "100% fun = great day"
    assert parse_xmp_caption(b"not xml") is None


def test_read_photo_caption_from_xmp(tmp_path: Path):
    photo = make_photo(tmp_path / "a.jpg", caption="Caf\u00e9 at the lake")
    assert read_photo_caption(photo) == "Caf\u00e9 at the lake"


def test_read_photo_caption_is_none_without_metadata(tmp_path: Path):
    photo = make_photo(tmp_path / "plain.jpg")
    assert read_photo_caption(photo) is None


def test_read_photo_caption_uses_iptc_when_xmp_is_missing(tmp_path: Path):
    photo = make_photo(tmp_path / "iptc.jpg")
    add_iptc_caption(photo, "IPTC title")
    assert read_photo_caption(photo) == "IPTC title"


def test_harvest_stores_titles_and_clears_missing_ones(tmp_path: Path):
    root = tmp_path / "Export"
    folder = root / TOP_FOLDER
    make_photo(folder / "a.jpg", caption="Hello")
    make_photo(folder / "b.jpg")

    with CaptionDatabase(tmp_path / "captions.db") as db:
        db.set_desired(f"{TOP_FOLDER}/b.jpg", "Old caption")
        stats = harvest_photo_captions(root, db)

        assert stats == {"photos": 2, "updated": 1, "cleared": 1}
        assert db.get(f"{TOP_FOLDER}/a.jpg").desired_caption == "Hello"
        assert db.get(f"{TOP_FOLDER}/a.jpg").folder == TOP_FOLDER
        assert db.get(f"{TOP_FOLDER}/b.jpg").desired_caption is None


def test_harvest_ignores_caption_lines_in_picasa_ini(tmp_path: Path):
    root = tmp_path / "Export"
    folder = root / "Other Folder"
    make_photo(folder / "Photo.JPG")
    write_ini(folder, "[photo.jpg]\ncaption=From ini\n")

    with CaptionDatabase(tmp_path / "captions.db") as db:
        harvest_photo_captions(root, db)
        assert db.get("Other Folder/Photo.JPG").desired_caption is None

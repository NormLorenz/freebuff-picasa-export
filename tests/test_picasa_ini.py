from pathlib import Path

from conftest import make_photo, write_ini

from picasa_export.database import CaptionDatabase
from picasa_export.picasa_ini import (
    harvest_ini_captions,
    parse_ini_captions,
    read_ini_captions,
)


def test_parse_ini_captions_reads_sections_and_keeps_special_characters():
    text = (
        "[Picasa]\r\n"
        "P2category=Exported Pictures\r\n\r\n"
        "[a.jpg]\r\n"
        "caption=100% fun = great day\r\n"
        "rotate=0\r\n\r\n"
        "[b.jpg]\r\n"
        "caption=  Second caption  \r\n\r\n"
        "[c.jpg]\r\n"
        "caption=\r\n"
        "[d.jpg]\r\n"
        "rotate=1\r\n"
    )
    captions = parse_ini_captions(text)
    assert captions == {
        "a.jpg": "100% fun = great day",
        "b.jpg": "Second caption",
        "c.jpg": None,
    }


def test_parse_ini_captions_key_is_case_insensitive():
    assert parse_ini_captions("[x.jpg]\nCAPTION=Hello\n") == {"x.jpg": "Hello"}


def test_read_ini_captions_supports_utf8_bom_and_utf16(tmp_path: Path):
    utf8 = tmp_path / "a.ini"
    utf8.write_bytes("\ufeff[p.jpg]\ncaption=Caf\u00e9\n".encode("utf-8"))
    assert read_ini_captions(utf8) == {"p.jpg": "Caf\u00e9"}

    utf16 = tmp_path / "b.ini"
    utf16.write_bytes("[p.jpg]\ncaption=Lake\n".encode("utf-16"))
    assert read_ini_captions(utf16) == {"p.jpg": "Lake"}


def test_harvest_stores_captions_and_clears_missing_ones(tmp_path: Path):
    root = tmp_path / "Export"
    folder = root / "2026_11_12"
    make_photo(folder / "a.jpg")
    make_photo(folder / "b.jpg")
    write_ini(folder, "[a.jpg]\ncaption=Hello\n\n[b.jpg]\nrotate=0\n")

    with CaptionDatabase(tmp_path / "captions.db") as db:
        db.set_desired("2026_11_12/b.jpg", "Old caption")
        stats = harvest_ini_captions(root, db)

        assert stats == {"files": 1, "updated": 1, "cleared": 1}
        assert db.get("2026_11_12/a.jpg").desired_caption == "Hello"
        assert db.get("2026_11_12/a.jpg").folder == "2026_11_12"
        assert db.get("2026_11_12/b.jpg").desired_caption is None


def test_harvest_matches_file_name_case_insensitively(tmp_path: Path):
    root = tmp_path / "Export"
    folder = root / "Mactintosh Classic"
    make_photo(folder / "Photo.JPG")
    write_ini(folder, "[photo.jpg]\ncaption=Classic\n")

    with CaptionDatabase(tmp_path / "captions.db") as db:
        harvest_ini_captions(root, db)
        assert db.get("Mactintosh Classic/Photo.JPG").desired_caption == "Classic"

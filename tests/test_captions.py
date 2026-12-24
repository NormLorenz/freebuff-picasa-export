from pathlib import Path

from PIL import Image

from conftest import add_iptc_caption, make_photo

from picasa_export.captions import sync_captions
from picasa_export.database import CaptionDatabase
from picasa_export.photo_metadata import (
    harvest_photo_captions,
    read_photo_caption,
)
from picasa_export.report import Report


def test_caption_add_update_keep_and_delete(tmp_path: Path):
    root = tmp_path / "Export"
    photo = make_photo(root / "folder" / "photo.jpg", size=(400, 300))
    key = "folder/photo.jpg"
    db_path = tmp_path / "captions.db"
    report = Report()

    with CaptionDatabase(db_path) as db:
        db.set_desired(key, "First caption")
        results = sync_captions(root, db, report)
        assert [(r.action, r.status) for r in results] == [("add", "ok")]

        with Image.open(photo) as image:
            added_height = image.height
        band_height = db.get(key).band_height
        assert added_height == 300 + band_height > 300
        assert db.get(key).rendered_caption == "First caption"

        # Same caption again: do nothing.
        results = sync_captions(root, db, report)
        assert [(r.action, r.status) for r in results] == [("keep", "ok")]
        assert db.get(key).band_height == band_height
        with Image.open(photo) as image:
            assert image.height == added_height

        # Changed caption: replace the old band, do not stack bands.
        db.set_desired(key, "Updated caption text")
        results = sync_captions(root, db, report)
        assert [(r.action, r.status) for r in results] == [("update", "ok")]
        new_band_height = db.get(key).band_height
        assert new_band_height > 0
        with Image.open(photo) as image:
            assert image.height == 300 + new_band_height
        assert db.get(key).rendered_caption == "Updated caption text"

        # Removed caption: crop the band back to the original size.
        db.set_desired(key, None)
        results = sync_captions(root, db, report)
        assert [(r.action, r.status) for r in results] == [("delete", "ok")]
        with Image.open(photo) as image:
            assert image.size == (400, 300)
        assert db.get(key).rendered_caption is None
        assert db.get(key).band_height == 0

    actions = [row.action for row in report.rows]
    assert actions.count("add_caption") == 1
    assert actions.count("keep_caption") == 1
    assert actions.count("update_caption") == 1
    assert actions.count("delete_caption") == 1


def test_photo_without_caption_or_record_is_untouched(tmp_path: Path):
    root = tmp_path / "Export"
    photo = make_photo(root / "folder" / "plain.jpg")
    original_bytes = photo.read_bytes()

    with CaptionDatabase(tmp_path / "captions.db") as db:
        assert sync_captions(root, db) == []

    assert photo.read_bytes() == original_bytes


def test_photo_without_embedded_title_means_no_caption(tmp_path: Path):
    root = tmp_path / "Export"
    photo = make_photo(root / "folder" / "photo.jpg")

    with CaptionDatabase(tmp_path / "captions.db") as db:
        harvest_photo_captions(root, db)
        assert db.get("folder/photo.jpg").desired_caption is None
        assert sync_captions(root, db) == []

    with Image.open(photo) as image:
        assert image.size == (320, 240)


def test_embedded_title_survives_caption_render(tmp_path: Path):
    root = tmp_path / "Export"
    photo = make_photo(root / "folder" / "xmp.jpg", caption="Lake day")
    iptc_photo = make_photo(root / "folder" / "iptc.jpg")
    add_iptc_caption(iptc_photo, "IPTC title")

    with CaptionDatabase(tmp_path / "captions.db") as db:
        harvest_photo_captions(root, db)
        results = sync_captions(root, db)
        assert {r.action for r in results} == {"add"}
        assert read_photo_caption(photo) == "Lake day"
        assert read_photo_caption(iptc_photo) == "IPTC title"

        stats = harvest_photo_captions(root, db)
        assert stats == {"photos": 2, "updated": 2, "cleared": 0}
        assert db.get("folder/xmp.jpg").desired_caption == "Lake day"
        assert db.get("folder/iptc.jpg").desired_caption == "IPTC title"


def test_missing_photo_is_reported_and_kept_in_database(tmp_path: Path):
    root = tmp_path / "Export"
    root.mkdir()
    report = Report()
    with CaptionDatabase(tmp_path / "captions.db") as db:
        db.set_desired("folder/gone.jpg", "Caption")
        results = sync_captions(root, db, report)

        assert [(r.action, r.status) for r in results] == [("missing", "skipped")]
        assert db.get("folder/gone.jpg") is not None
    assert any(row.action == "caption_missing" for row in report.rows)


def test_multiline_caption_and_multiple_formats(tmp_path: Path):
    root = tmp_path / "Export"
    jpg = make_photo(root / "f" / "one.jpg", size=(400, 300))
    png = root / "f" / "two.png"
    Image.new("RGB", (300, 200), (30, 60, 90)).save(png)

    with CaptionDatabase(tmp_path / "captions.db") as db:
        db.set_desired("f/one.jpg", "A longer caption " * 12)
        db.set_desired("f/two.png", "PNG caption")
        results = sync_captions(root, db)
        assert {r.action for r in results} == {"add"}

        with Image.open(jpg) as image:
            assert image.format == "JPEG"
            assert image.height > 300
        with Image.open(png) as image:
            assert image.format == "PNG"
            assert image.height > 200

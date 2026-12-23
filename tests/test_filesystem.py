from pathlib import Path

from conftest import make_photo, write_ini

from picasa_export.config import TOP_FIVE_FOLDERS
from picasa_export.filesystem import (
    delete_empty_folders,
    delete_picasa_files,
    find_empty_folders,
    find_picasa_markers,
    list_photos,
)


def test_empty_folders_include_only_picasa_markers(export_root: Path):
    empty = find_empty_folders(export_root)
    names = {path.relative_to(export_root).as_posix() for path in empty}

    assert TOP_FIVE_FOLDERS[3] in names  # only .picasa.ini and .picasaoriginals
    assert f"{TOP_FIVE_FOLDERS[2]}/nested_empty" in names
    assert f"{TOP_FIVE_FOLDERS[4]}/empty_child" in names
    assert "" not in names  # root is never returned
    assert TOP_FIVE_FOLDERS[0] not in names
    assert TOP_FIVE_FOLDERS[1] not in names


def test_delete_empty_folders_keeps_folders_with_photos(export_root: Path):
    deleted = delete_empty_folders(export_root)
    deleted_names = {path.relative_to(export_root).as_posix() for path in deleted}

    assert export_root.exists()
    assert TOP_FIVE_FOLDERS[3] in deleted_names
    assert f"{TOP_FIVE_FOLDERS[2]}/nested_empty" in deleted_names
    assert not (export_root / TOP_FIVE_FOLDERS[3]).exists()
    for folder_name in (TOP_FIVE_FOLDERS[0], TOP_FIVE_FOLDERS[1], TOP_FIVE_FOLDERS[2], TOP_FIVE_FOLDERS[4]):
        assert (export_root / folder_name).is_dir()


def test_empty_subfolders_are_deleted_when_parent_has_content(tmp_path: Path):
    root = tmp_path / "Export"
    make_photo(root / "keep" / "photo.jpg")
    (root / "keep" / "a" / "b").mkdir(parents=True)
    (root / "also_empty").mkdir()

    deleted = delete_empty_folders(root)

    assert not (root / "keep" / "a").exists()
    assert not (root / "also_empty").exists()
    assert (root / "keep" / "photo.jpg").exists()
    assert len(deleted) == 3


def test_delete_picasa_files_removes_all_markers_and_keeps_photos(export_root: Path):
    ini_files, originals = find_picasa_markers(export_root)
    assert ini_files
    assert originals

    removed_ini, removed_originals = delete_picasa_files(export_root)

    assert len(removed_ini) == len(ini_files)
    assert len(removed_originals) == len(originals)
    assert find_picasa_markers(export_root) == ([], [])
    photos = list_photos(export_root)
    assert {photo.name for photo in photos} == {"a.jpg", "b.jpg", "c.jpg", "d.jpg", "e.jpg"}


def test_list_photos_skips_picasaoriginals(tmp_path: Path):
    root = tmp_path / "Export"
    make_photo(root / "folder" / "one.jpg")
    make_photo(root / "folder" / ".picasaoriginals" / "original.jpg")
    (root / "folder" / "notes.txt").write_text("not a photo", encoding="utf-8")

    assert [photo.name for photo in list_photos(root)] == ["one.jpg"]


def test_missing_root_raises(tmp_path: Path):
    import pytest

    with pytest.raises(NotADirectoryError):
        find_empty_folders(tmp_path / "missing")

"""File system operations for steps 1 and 8."""

from __future__ import annotations

import os
import shutil
from pathlib import Path

from .config import (
    PHOTO_EXTENSIONS,
    PICASA_INI_NAME,
    PICASA_ORIGINALS_NAME,
)


def _is_ignorable_entry(path: Path) -> bool:
    """True for .picasa.ini files and .picasaoriginals folders."""
    name = path.name.lower()
    if path.is_dir():
        return name == PICASA_ORIGINALS_NAME
    return name == PICASA_INI_NAME


def find_empty_folders(root: str | Path) -> list[Path]:
    """Return folders to delete, children before parents.

    A folder is empty when it has no files except ``.picasa.ini`` and no
    folders except ``.picasaoriginals``.  The root folder is never returned.
    """
    root = Path(root)
    result: list[Path] = []

    def scan(directory: Path) -> bool:
        ignorable_only = True
        try:
            entries = list(directory.iterdir())
        except OSError:
            return False
        for entry in entries:
            if _is_ignorable_entry(entry):
                continue
            if entry.is_dir():
                if not scan(entry):
                    ignorable_only = False
            else:
                ignorable_only = False
        if ignorable_only:
            result.append(directory)
        return ignorable_only

    if not root.is_dir():
        raise NotADirectoryError(f"Root folder does not exist: {root}")
    scan(root)
    # scan() appends parents after children, so the order is already safe.
    return [path for path in result if path != root]


def delete_empty_folders(root: str | Path) -> list[Path]:
    """Delete empty folders under *root*.  Return the deleted paths."""
    deleted: list[Path] = []
    for folder in find_empty_folders(root):
        if folder.exists():
            shutil.rmtree(folder)
            deleted.append(folder)
    return deleted


def find_picasa_markers(root: str | Path) -> tuple[list[Path], list[Path]]:
    """Return (ini files, originals folders) found under *root*."""
    root = Path(root)
    ini_files: list[Path] = []
    originals: list[Path] = []
    for dirpath, dirnames, filenames in os.walk(root):
        current = Path(dirpath)
        for name in filenames:
            if name.lower() == PICASA_INI_NAME:
                ini_files.append(current / name)
        for name in dirnames:
            if name.lower() == PICASA_ORIGINALS_NAME:
                originals.append(current / name)
    return ini_files, originals


def delete_picasa_files(root: str | Path) -> tuple[list[Path], list[Path]]:
    """Delete all .picasa.ini files and .picasaoriginals folders (step 8)."""
    ini_files, originals = find_picasa_markers(root)
    removed_ini: list[Path] = []
    removed_originals: list[Path] = []
    for folder in originals:
        if folder.exists():
            shutil.rmtree(folder)
            removed_originals.append(folder)
    for ini in ini_files:
        if ini.exists():
            ini.unlink()
            removed_ini.append(ini)
    return removed_ini, removed_originals


def list_photos(root: str | Path) -> list[Path]:
    """List photo files under *root*, skipping .picasaoriginals folders."""
    root = Path(root)
    photos: list[Path] = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [
            name
            for name in dirnames
            if name.lower() != PICASA_ORIGINALS_NAME
        ]
        current = Path(dirpath)
        for name in filenames:
            if Path(name).suffix.lower() in PHOTO_EXTENSIONS:
                photos.append(current / name)
    return sorted(photos)


def relative_key(root: str | Path, path: str | Path) -> str:
    """Return a stable, forward-slash path key relative to *root*."""
    return Path(path).resolve().relative_to(Path(root).resolve()).as_posix()

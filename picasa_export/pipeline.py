"""Run the ten steps from the README in order."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from .calibration import load_layout
from .captions import sync_captions
from .config import (
    DEFAULT_DB_PATH,
    DEFAULT_PICASA_EXE,
    FOLDER_COUNT,
    PICASA_ROOT,
    REPORTS_DIR_NAME,
)
from .database import CaptionDatabase
from .filesystem import (
    delete_empty_folders,
    delete_picasa_files,
    relative_key,
)
from .gui import PicasaDriver, PicasaGui
from .photo_metadata import harvest_photo_captions
from .report import Report


@dataclass
class PipelineConfig:
    root: Path = PICASA_ROOT
    reports_dir: Path = Path(REPORTS_DIR_NAME)
    db_path: Path = DEFAULT_DB_PATH
    folder_count: int = FOLDER_COUNT
    run_gui: bool = True
    clean_empty: bool = True
    layout_path: Path | None = None
    picasa_exe: Path | None = None


@dataclass
class PipelineResult:
    report: Report
    report_path: Path
    gui_error: str | None
    captions: list


def _folder_of(root: Path, path: Path) -> str:
    key = relative_key(root, path)
    return key.rsplit("/", 1)[0] if "/" in key else ""


def _run_gui_steps(
    config: PipelineConfig,
    report: Report,
    driver: PicasaDriver,
) -> str | None:
    """Run steps 2-7.  Return an error message, or None on success."""
    error: str | None = None
    opened = False
    try:
        driver.open()
        opened = True
        report.add(2, "open_picasa", "ok")

        driver.resize_window()
        report.add(
            2,
            "resize_window",
            "ok",
            detail=f"{driver.layout.window_width}x{driver.layout.window_height}"
            if hasattr(driver, "layout")
            else "",
        )

        driver.goto_top_folder()
        report.add(3, "select_top_folder", "ok")

        for index in range(config.folder_count):
            position = index + 1

            driver.select_all_pictures()
            report.add(4, "select_all_pictures", "ok", detail=f"folder {position}")

            saved = driver.click_save_if_enabled()
            if saved:
                report.add(
                    5,
                    "save",
                    "applied",
                    detail=f"folder {position}: clicked Save (Ctrl+S)",
                )
            else:
                report.add(
                    5,
                    "save",
                    "skipped",
                    detail=f"folder {position}: Save is greyed out",
                )

            if index < config.folder_count - 1:
                driver.next_folder()
                report.add(6, "next_folder", "ok", detail=f"to folder {position + 1}")
    except Exception as exc:
        error = f"{type(exc).__name__}: {exc}"
        report.add(6, "gui_automation", "failed", detail=error)
    finally:
        if opened:
            try:
                driver.close()
                report.add(7, "close_picasa", "ok")
            except Exception as exc:
                close_error = f"{type(exc).__name__}: {exc}"
                report.add(7, "close_picasa", "failed", detail=close_error)
                error = error or close_error
    return error


def run_pipeline(
    config: PipelineConfig | None = None,
    driver: PicasaDriver | None = None,
    timestamp: datetime | None = None,
) -> PipelineResult:
    config = config or PipelineConfig()
    root = Path(config.root)
    if not root.is_dir():
        raise NotADirectoryError(f"Root folder does not exist: {root}")

    report = Report()
    gui_error: str | None = None

    # Step 1: delete empty folders.
    if config.clean_empty:
        deleted = delete_empty_folders(root)
        for folder in deleted:
            report.add(
                1,
                "delete_empty_folder",
                "ok",
                folder=_folder_of(root, folder),
                file=folder.name,
                detail="folder was empty",
            )
        report.add(
            1,
            "cleanup_empty_folders",
            "ok",
            detail=f"{len(deleted)} empty folder(s) deleted",
        )
    else:
        report.add(1, "cleanup_empty_folders", "skipped", detail="disabled")

    # Steps 2-7: drive Picasa.
    if config.run_gui:
        if driver is None:
            layout = load_layout(config.layout_path)
            driver = PicasaGui(
                layout=layout,
                exe_path=config.picasa_exe or DEFAULT_PICASA_EXE,
            )
        gui_error = _run_gui_steps(config, report, driver)
    else:
        report.add(2, "open_picasa", "skipped", detail="GUI steps disabled")
        report.add(7, "close_picasa", "skipped", detail="GUI steps disabled")

    # Steps 8 and 9 share the caption database.
    with CaptionDatabase(config.db_path) as database:
        # Step 8a: read the Title (caption) from each photo file.
        stats = harvest_photo_captions(root, database)
        report.add(
            8,
            "harvest_captions",
            "ok",
            detail=(
                f"{stats['photos']} photo(s), {stats['updated']} caption(s), "
                f"{stats['cleared']} without caption"
            ),
        )

        # Step 8b: delete .picasa.ini files and .picasaoriginals folders.
        removed_ini, removed_originals = delete_picasa_files(root)
        for ini in removed_ini:
            report.add(
                8,
                "delete_picasa_ini",
                "ok",
                folder=_folder_of(root, ini),
                file=ini.name,
            )
        for originals in removed_originals:
            report.add(
                8,
                "delete_picasaoriginals",
                "ok",
                folder=_folder_of(root, originals),
                file=originals.name,
            )
        report.add(
            8,
            "cleanup_picasa_files",
            "ok",
            detail=(
                f"{len(removed_ini)} .picasa.ini file(s), "
                f"{len(removed_originals)} .picasaoriginals folder(s) deleted"
            ),
        )

        # Step 9: add, update, delete, or keep captions on photos.
        caption_results = sync_captions(root, database, report)

    # Step 10: write the CSV report.
    report_path = report.write(config.reports_dir, timestamp)
    return PipelineResult(
        report=report,
        report_path=report_path,
        gui_error=gui_error,
        captions=caption_results,
    )

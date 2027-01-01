"""Command line entry point: ``python -m picasa_export``."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .config import (
    DEFAULT_DB_PATH,
    DEFAULT_PICASA_EXE,
    FOLDER_COUNT,
    PICASA_ROOT,
    REPORTS_DIR_NAME,
)
from .pipeline import PipelineConfig, run_pipeline


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="picasa_export",
        description=(
            "Export Picasa 3 photo folders, clean Picasa metadata, "
            "sync photo captions, and write a CSV report."
        ),
    )
    parser.add_argument(
        "--root",
        type=Path,
        default=PICASA_ROOT,
        help=f"Root photo folder (default: {PICASA_ROOT})",
    )
    parser.add_argument(
        "--reports-dir",
        type=Path,
        default=Path(REPORTS_DIR_NAME),
        help=f"Folder for CSV reports (default: {REPORTS_DIR_NAME})",
    )
    parser.add_argument(
        "--db",
        type=Path,
        default=DEFAULT_DB_PATH,
        help=f"Caption database file (default: {DEFAULT_DB_PATH})",
    )
    parser.add_argument(
        "--folders",
        type=int,
        default=FOLDER_COUNT,
        help=f"Number of Picasa folders to process (default: {FOLDER_COUNT})",
    )
    parser.add_argument(
        "--layout",
        type=Path,
        default=None,
        help="Optional JSON file with Picasa window calibration overrides",
    )
    parser.add_argument(
        "--picasa-exe",
        type=Path,
        default=None,
        help=(
            "Picasa 3 executable (default: PICASA_EXE, then "
            f"{DEFAULT_PICASA_EXE})"
        ),
    )
    parser.add_argument(
        "--skip-gui",
        action="store_true",
        help="Skip steps 2-7 (Picasa window automation)",
    )
    parser.add_argument(
        "--skip-empty-cleanup",
        action="store_true",
        help="Skip step 1 (delete empty folders)",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    config = PipelineConfig(
        root=args.root,
        reports_dir=args.reports_dir,
        db_path=args.db,
        folder_count=max(0, args.folders),
        run_gui=not args.skip_gui,
        clean_empty=not args.skip_empty_cleanup,
        layout_path=args.layout,
        picasa_exe=args.picasa_exe,
    )
    try:
        result = run_pipeline(config)
    except Exception as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    print(f"Report: {result.report_path}")
    print(f"Rows: {result.report.count()}")
    failed = result.report.count("failed")
    if result.gui_error:
        print(f"GUI step error: {result.gui_error}", file=sys.stderr)
    if failed:
        print(f"Failed operations: {failed}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())

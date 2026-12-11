"""Command line entry point: ``python -m picasa_export``."""

from __future__ import annotations

import argparse
import logging
import re
import sys
from pathlib import Path

from .config import PROJECT_ROOT, Calibration, ConfigError
from .driver import ScreenDriver
from .launcher import START_TIMEOUT, ensure_window
from .picasa import PicasaApp, PicasaAutomationError
from .report import human_duration, human_size
from .runner import DestinationWatcher, ExportRunner
from .verify import Check, calibration_checks, dialog_check, format_checks
from .walker import TreeWalker, WalkerError
from .window import PicasaNotFound, WindowCloseError, WindowResizeError

DEFAULT_REPORTS_DIR = PROJECT_ROOT / "reports"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="picasa_export",
        description=(
            "Export every photo of the next N Picasa 3 folders through Picasa's own "
            "GUI (Select All Pictures -> Export -> Clear Selection -> next folder)."
        ),
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=2,
        help="number of folders to process, counted from --start-row-y (default: 2)",
    )
    parser.add_argument(
        "--all",
        action="store_true",
        help="walk the whole folder tree instead of stopping after --limit folders",
    )
    parser.add_argument(
        "--start-row-y",
        type=int,
        default=None,
        help="window-relative y of the first folder row in Picasa's tree (default: calibration)",
    )
    parser.add_argument(
        "--export-root",
        type=Path,
        default=None,
        help="folder Picasa exports into (default: from calibration, usually <Drive>/My Drive/Pictures/Export)",
    )
    parser.add_argument(
        "--reports-dir",
        type=Path,
        default=DEFAULT_REPORTS_DIR,
        help=f"where the report is written (default: {DEFAULT_REPORTS_DIR})",
    )
    parser.add_argument(
        "--settle",
        type=float,
        default=None,
        help="seconds to wait after each click/keypress (default: from calibration)",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=None,
        help="seconds to wait for one folder export to finish (default: from calibration)",
    )
    parser.add_argument(
        "--calibration",
        type=Path,
        default=None,
        help="path to calibration.json (default: assets/calibration.json)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="open Picasa and report the live geometry, but do not export anything",
    )
    parser.add_argument(
        "--verify",
        action="store_true",
        help=(
            "check that Picasa's buttons and folder rows sit on the coordinates in "
            "calibration.json (opens the export dialog, then cancels it)"
        ),
    )
    parser.add_argument(
        "--no-launch",
        action="store_true",
        help=(
            "attach to an already-running Picasa instead of starting it, and "
            "leave it open when the run ends"
        ),
    )
    parser.add_argument(
        "--picasa-exe",
        type=Path,
        default=None,
        help="path to Picasa3.exe (default: registry/standard install locations or PICASA_EXE)",
    ),
    parser.add_argument(
        "--launch-timeout",
        type=float,
        default=START_TIMEOUT,
        help=f"seconds to wait for Picasa's window after starting it (default: {START_TIMEOUT:.0f})",
    )
    parser.add_argument(
        "--window-size",
        type=_parse_size,
        default=None,
        metavar="WxH",
        help="resize Picasa to this window size (default: calibration reference size)",
    )
    parser.add_argument(
        "-v",
        "--verbose",
        action="count",
        default=0,
        help="increase logging verbosity (-v for debug)",
    )
    return parser


def _parse_size(text: str) -> tuple[int, int]:
    match = re.fullmatch(r"\s*(\d+)\s*[xX×]\s*(\d+)\s*", text)
    if not match:
        raise argparse.ArgumentTypeError("expected WIDTHxHEIGHT, for example 1152x737")
    width, height = int(match.group(1)), int(match.group(2))
    if width < 200 or height < 200:
        raise argparse.ArgumentTypeError("window size must be at least 200x200")
    return width, height


def _configure_logging(verbosity: int) -> None:
    level = logging.WARNING if verbosity == 0 else logging.INFO if verbosity == 1 else logging.DEBUG
    logging.basicConfig(
        level=level,
        format="%(asctime)s %(levelname)-7s %(message)s",
        datefmt="%H:%M:%S",
    )


def _dry_run(app: PicasaApp, limit: int) -> int:
    window = app.rect()
    print(f"Attached to '{app.window.title}' at {window.to_list()} ({window.width}x{window.height})")
    reference = app.calibration.reference_window_size
    if (window.width, window.height) != reference:
        print(
            f"WARNING: calibration was captured on {reference[0]}x{reference[1]}; "
            "coordinates may be off. Re-run tools/calibrate.py for this window size."
        )
    app.focus()
    rows = app.find_folder_rows()
    print(f"Folder rows visible in the tree: {len(rows)} (first at y={rows[0] if rows else '?'})")
    button = app.find_export_button()
    if button:
        print(f"Export button found at {button.center} (match {button.score:.2f})")
    else:
        print(
            "Export button template did not match; the calibrated position "
            f"{calibration_point(app)} is used as a fallback"
        )
    print(f"Export root: {app.calibration.export_root}")
    print(f"Planned folders: {limit} starting at y={app.calibration.tree_first_folder_row_y}")
    print("Dry run: Picasa was only focused and read; nothing was clicked or exported.")
    return 0


def calibration_point(app: PicasaApp):
    return app.calibration.export_button.resolve(app.rect())


def _verify(app: PicasaApp) -> int:
    """Report whether the live UI matches every calibrated coordinate."""
    checks = calibration_checks(app)

    # The dialog's Export button only exists while the dialog is open. Bring it
    # up without exporting, then cancel it.
    try:
        rows = app.find_folder_rows()
        if not rows:
            checks.append(
                Check("export dialog", "fail", "no folder rows visible; cannot open the dialog")
            )
        else:
            app.click_tree_row(rows[0])
            app.driver.sleep(app.calibration.settle_seconds)
            app.focus()
            app.select_all_pictures()
            app.open_export_dialog()
            checks.append(dialog_check(app))
            app.driver.press("escape")
            app.driver.sleep(0.5)
            app.clear_selection()
    except Exception as exc:
        checks.append(
            Check(
                "export dialog",
                "warn",
                f"could not open the export dialog to check its button: "
                f"{type(exc).__name__}: {exc}",
            )
        )

    print(format_checks(checks))
    failures = [check for check in checks if check.failed]
    if failures:
        print(
            "\nThe live window does not match calibration.json; re-run "
            "`python tools/capture_window.py` and `python tools/crop_templates.py`, "
            "then update assets/calibration.json.",
            file=sys.stderr,
        )
        return 1
    print("\nPicasa matches calibration.json.")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.limit < 1:
        parser.error("--limit must be at least 1")
    _configure_logging(args.verbose)

    try:
        calibration = Calibration.load(args.calibration).override(
            export_root=args.export_root,
            settle_seconds=args.settle,
            export_timeout=args.timeout,
            first_folder_row_y=args.start_row_y,
        )
    except ConfigError as exc:
        print(f"Configuration error: {exc}", file=sys.stderr)
        return 2

    try:
        window = ensure_window(
            launch=not args.no_launch,
            executable=args.picasa_exe,
            timeout=args.launch_timeout,
            title_contains=calibration.window_title_contains,
        )
    except PicasaNotFound as exc:
        print(f"Picasa not found: {exc}", file=sys.stderr)
        return 2

    size = args.window_size or calibration.reference_window_size
    try:
        rect = window.resize(*size)
    except WindowResizeError as exc:
        print(f"Could not size Picasa: {exc}", file=sys.stderr)
        return 2
    print(
        f"Picasa window '{window.title}' at ({rect.left}, {rect.top}) "
        f"sized {rect.width}x{rect.height}"
    )

    app = PicasaApp(window, ScreenDriver(), calibration)
    walker = TreeWalker(app, settle_seconds=calibration.settle_seconds)

    if args.verify:
        return _verify(app)

    if args.dry_run:
        try:
            if not app.find_folder_rows():
                return _report_no_rows()
            return _dry_run(app, args.limit)
        except PicasaAutomationError as exc:
            print(f"Dry run failed: {exc}", file=sys.stderr)
            return 2

    if not calibration.export_root.exists():
        print(
            f"Warning: export root {calibration.export_root} does not exist yet; "
            "Picasa will try to create it.",
            file=sys.stderr,
        )

    limit = 10_000 if args.all else args.limit
    watcher = DestinationWatcher(calibration.export_root)
    runner = ExportRunner(
        app=app,
        walker=walker,
        watcher=watcher,
        limit=limit,
        export_timeout=calibration.export_timeout,
    )

    print(f"Exporting up to {limit} folder(s) from Picasa into {calibration.export_root}")
    try:
        report = runner.run()
    except (PicasaAutomationError, WalkerError) as exc:
        print(f"Export stopped: {exc}", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        print("Interrupted by user.", file=sys.stderr)
        return 130
    finally:
        # Picasa was opened for this run, so close it once the last folder is
        # done.  --no-launch attaches to a Picasa the user owns, which stays open.
        if not args.no_launch:
            _close_picasa(window)

    paths = report.write(args.reports_dir)
    print("")
    print(
        f"Done: {report.file_count} photo(s) ({human_size(report.byte_count)}) from "
        f"{len(report.folders)} folder(s) in {human_duration(report.duration_seconds)}"
    )
    if report.error_count:
        print(f"Errors: {report.error_count} (see the report)")
    print(f"Report: {paths['markdown']}")
    print(f"CSV:    {paths['csv']}")
    print(f"JSON:   {paths['json']}")
    return 1 if report.error_count else 0


def _close_picasa(window) -> None:
    """Close Picasa after the exports (a normal WM_CLOSE, never a kill)."""
    print("Closing Picasa ...")
    try:
        window.close()
    except WindowCloseError as exc:
        print(f"Warning: Picasa was left open: {exc}", file=sys.stderr)
    except Exception as exc:  # pragma: no cover - depends on live UI
        print(
            f"Warning: Picasa was left open: {type(exc).__name__}: {exc}",
            file=sys.stderr,
        )


def _report_no_rows() -> int:
    print("No photo folders are visible in Picasa's folder tree.", file=sys.stderr)
    print("Expand the 'Folders' group and try again.", file=sys.stderr)
    return 2


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())

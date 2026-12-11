"""Check the live Picasa window against the coordinates in calibration.json."""

from __future__ import annotations

from dataclasses import dataclass

from .vision import find_best, load_template

ROW_TOLERANCE = 11  # half of the 22 px tree row the calibration was measured on
DIALOG_THRESHOLD = 0.7

LABELS = {"ok": "OK", "warn": "WARN", "fail": "FAIL", "skip": "SKIP"}


@dataclass(frozen=True)
class Check:
    label: str
    status: str  # ok | warn | fail | skip
    detail: str

    @property
    def failed(self) -> bool:
        return self.status == "fail"


def _status(ok: bool, warn_when_false: bool = False) -> str:
    if ok:
        return "ok"
    return "warn" if warn_when_false else "fail"


def calibration_checks(app) -> list[Check]:
    """Compare every window-relative coordinate with what is on screen."""
    window = app.rect()
    calibration = app.calibration
    reference_width, reference_height = calibration.reference_window_size

    checks = [
        Check(
            "window size",
            _status((window.width, window.height) == (reference_width, reference_height)),
            f"live {window.width}x{window.height}, calibrated {reference_width}x{reference_height}",
        )
    ]

    region = calibration.tree_region
    fits = (
        region.left >= 0
        and region.top >= 0
        and region.right <= window.width
        and region.bottom <= window.height
    )
    checks.append(
        Check(
            "tree region",
            _status(fits),
            f"x {region.left}..{region.right}, y {region.top}..{region.bottom} "
            f"inside the {window.width}x{window.height} window",
        )
    )

    click_x = calibration.tree_row_click_x
    checks.append(
        Check(
            "tree row click",
            _status(region.left <= click_x < region.right),
            f"x={click_x} inside x {region.left}..{region.right}",
        )
    )

    rows = app.find_folder_rows()
    if rows:
        target = calibration.tree_first_folder_row_y
        nearest = min(rows, key=lambda row: abs(row - target))
        delta = nearest - target
        checks.append(
            Check(
                "first folder row",
                _status(abs(delta) <= ROW_TOLERANCE),
                f"calibrated y={target}, live folder row y={nearest} ({delta:+d} px)",
            )
        )
        pitches = [b - a for a, b in zip(rows, rows[1:]) if 0 < b - a <= 60]
        pitch = sorted(pitches)[len(pitches) // 2] if pitches else None
        checks.append(
            Check(
                "folder rows",
                _status(bool(pitches)),
                f"{len(rows)} folder rows visible, row pitch {pitch} px"
                if pitches
                else f"{len(rows)} folder row(s) visible, row pitch could not be measured",
            )
        )
    else:
        checks.append(
            Check("folder rows", "fail", "no folder rows detected; expand the 'Folders' group")
        )

    match = app.find_export_button()
    calibrated = calibration.export_button.resolve(window)
    if match is None:
        checks.append(
            Check(
                "Export button",
                "fail",
                "export_button template did not match; the calibrated point "
                f"({calibrated.x}, {calibrated.y}) could not be confirmed",
            )
        )
    else:
        inside = match.rect.contains(calibrated)
        checks.append(
            Check(
                "Export button",
                _status(inside, warn_when_false=True),
                f"template at ({match.center.x}, {match.center.y}) score {match.score:.2f}; "
                f"calibrated point ({calibrated.x}, {calibrated.y}) is "
                f"{'inside' if inside else 'outside'} it",
            )
        )
    return checks


def dialog_check(app) -> Check:
    """Check the Export button of the (already open) ``Export to Folder`` dialog."""
    window = app.rect()
    image = app.driver.screenshot(window)
    match = find_best(
        image,
        load_template("dialog_export"),
        region=app.calibration.dialog_export_search_region,
        threshold=DIALOG_THRESHOLD,
    )
    calibrated = app.calibration.dialog_export_button.resolve(window)
    if match is None:
        return Check(
            "Export dialog button",
            "fail",
            "dialog_export template did not match; the calibrated point "
            f"({calibrated.x}, {calibrated.y}) could not be confirmed",
        )
    inside = match.rect.contains(calibrated)
    return Check(
        "Export dialog button",
        _status(inside, warn_when_false=True),
        f"template at ({match.center.x}, {match.center.y}) score {match.score:.2f}; "
        f"calibrated point ({calibrated.x}, {calibrated.y}) is "
        f"{'inside' if inside else 'outside'} it",
    )


def format_checks(checks: list[Check]) -> str:
    lines = ["Calibration check:"]
    for check in checks:
        lines.append(f"  {LABELS.get(check.status, check.status):4} {check.label}: {check.detail}")
    failed = sum(1 for check in checks if check.status == "fail")
    warned = sum(1 for check in checks if check.status == "warn")
    lines.append(f"  {len(checks)} check(s): {failed} failed, {warned} warning(s)")
    return "\n".join(lines)

from __future__ import annotations

from PIL import Image

from picasa_export.config import Anchor, Rect
from picasa_export.verify import Check, calibration_checks, dialog_check, format_checks
from picasa_export.vision import Match, load_template


class _Calibration:
    reference_window_size = (1152, 737)
    tree_region = Rect(8, 88, 235, 632)
    tree_row_click_x = 110
    tree_first_folder_row_y = 300
    export_button = Anchor(-454, -48, "bottom_right")
    dialog_export_button = Anchor(670, 561, "top_left")
    dialog_export_search_region = Rect(560, 515, 800, 600)


class _Driver:
    def __init__(self, image: Image.Image | None = None) -> None:
        self.image = image or Image.new("RGB", (1152, 737), "white")

    def screenshot(self, region: Rect) -> Image.Image:
        return self.image


class _App:
    def __init__(
        self,
        rows: tuple[int, ...] = (300, 322, 344),
        button: Match | None = None,
        size: tuple[int, int] = (1152, 737),
        image: Image.Image | None = None,
    ) -> None:
        self.calibration = _Calibration()
        self.rows = list(rows)
        self.button = button
        self.size = size
        self.driver = _Driver(image)

    def rect(self) -> Rect:
        return Rect(0, 0, *self.size)

    def find_folder_rows(self) -> list[int]:
        return self.rows

    def find_export_button(self) -> Match | None:
        return self.button


def _statuses(checks: list[Check]) -> dict[str, str]:
    return {check.label: check.status for check in checks}


def test_calibration_checks_pass_for_the_reference_layout() -> None:
    # The calibrated Export point resolves to (698, 689) on a 1152x737 window.
    app = _App(button=Match(Rect(672, 670, 728, 708), 0.99))
    statuses = _statuses(calibration_checks(app))
    assert statuses["window size"] == "ok"
    assert statuses["tree region"] == "ok"
    assert statuses["tree row click"] == "ok"
    assert statuses["first folder row"] == "ok"
    assert statuses["folder rows"] == "ok"
    assert statuses["Export button"] == "ok"


def test_wrong_window_size_fails() -> None:
    app = _App(button=Match(Rect(672, 670, 728, 708), 0.99), size=(1024, 768))
    checks = calibration_checks(app)
    assert _statuses(checks)["window size"] == "fail"


def test_first_folder_row_tolerance_is_half_a_row() -> None:
    app = _App(rows=(311, 333), button=Match(Rect(672, 670, 728, 708), 0.99))
    assert _statuses(calibration_checks(app))["first folder row"] == "ok"

    app = _App(rows=(330, 352), button=Match(Rect(672, 670, 728, 708), 0.99))
    assert _statuses(calibration_checks(app))["first folder row"] == "fail"


def test_missing_folder_rows_and_button_fail() -> None:
    statuses = _statuses(calibration_checks(_App(rows=(), button=None)))
    assert statuses["folder rows"] == "fail"
    assert statuses["Export button"] == "fail"


def test_button_found_away_from_the_calibrated_point_warns() -> None:
    app = _App(button=Match(Rect(400, 400, 460, 440), 0.9))
    assert _statuses(calibration_checks(app))["Export button"] == "warn"


def test_dialog_check_matches_the_calibrated_point() -> None:
    image = Image.new("RGB", (1152, 737), "white")
    template = load_template("dialog_export")
    image.paste(template, (646, 556))
    check = dialog_check(_App(image=image))
    assert check.status == "ok"


def test_dialog_check_fails_when_the_dialog_is_not_visible() -> None:
    assert dialog_check(_App()).status == "fail"


def test_format_checks_summarises_failures_and_warnings() -> None:
    text = format_checks(
        [
            Check("window size", "ok", "1152x737"),
            Check("Export button", "warn", "outside"),
            Check("folder rows", "fail", "none"),
        ]
    )
    assert "OK   window size" in text
    assert "WARN Export button" in text
    assert "FAIL folder rows" in text
    assert "1 failed, 1 warning(s)" in text

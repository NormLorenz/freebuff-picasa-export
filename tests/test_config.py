from __future__ import annotations

import json
from pathlib import Path

import pytest

from picasa_export.config import (
    Anchor,
    Calibration,
    ConfigError,
    DEFAULT_CALIBRATION_PATH,
    Point,
    Rect,
)


def test_shipped_calibration_loads() -> None:
    calibration = Calibration.load()
    assert isinstance(calibration.tree_region, Rect)
    assert calibration.export_root.name == "Export"
    assert calibration.settle_seconds > 0
    assert calibration.reference_window_size == (1152, 737)


def test_anchor_resolution_in_window_space() -> None:
    window = Rect(100, 50, 500, 300)
    assert Anchor(10, 20).resolve(window) == Point(110, 70)
    bottom_right = Anchor(-454, -48, "bottom_right")
    assert bottom_right.resolve(window) == Point(46, 252)


def test_unknown_anchor_type_is_rejected() -> None:
    with pytest.raises(ConfigError):
        Anchor.from_dict({"x": 1, "y": 2, "anchor": "middle"})


def test_missing_calibration_file_reports_helpful_error(tmp_path: Path) -> None:
    with pytest.raises(ConfigError, match="not found"):
        Calibration.load(tmp_path / "nope.json")


def test_malformed_calibration_reports_missing_keys(tmp_path: Path) -> None:
    path = tmp_path / "calibration.json"
    path.write_text(json.dumps({"reference_window_size": [10, 10]}), encoding="utf-8")
    with pytest.raises(ConfigError, match="missing keys"):
        Calibration.load(path)


def test_override_changes_only_requested_values() -> None:
    calibration = Calibration.load(DEFAULT_CALIBRATION_PATH)
    updated = calibration.override(
        export_root=Path("D:/photos"), settle_seconds=0.25, first_folder_row_y=310
    )
    assert updated.export_root == Path("D:/photos")
    assert updated.settle_seconds == 0.25
    assert updated.tree_first_folder_row_y == 310
    assert updated.tree_region == calibration.tree_region


def test_rect_geometry() -> None:
    rect = Rect(10, 20, 60, 80)
    assert rect.width == 50
    assert rect.height == 60
    assert rect.center == Point(35, 50)
    assert rect.contains(Point(10, 20))
    assert not rect.contains(Point(60, 80))

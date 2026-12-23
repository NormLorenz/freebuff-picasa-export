import json
from pathlib import Path

import pytest

from conftest import FakePicasaDriver

from picasa_export.calibration import (
    Point,
    load_layout,
    scale_point,
)
from picasa_export.config import (
    EXPORT_ROOT,
    PICASA_ROOT,
    TOP_FIVE_FOLDERS,
)
from picasa_export.gui import save_enabled_from_pixels
from picasa_export.pipeline import PipelineConfig, _run_gui_steps
from picasa_export.report import Report


def test_readme_paths_and_top_five_folders():
    assert str(PICASA_ROOT) == r"G:\My Drive\Pictures\Picasa"
    assert str(EXPORT_ROOT) == r"G:\My Drive\Pictures\Export"
    assert len(TOP_FIVE_FOLDERS) == 5
    assert TOP_FIVE_FOLDERS[0] == "2026_11_12"
    assert TOP_FIVE_FOLDERS[4] == "2026_07_06"


def test_scale_point_uses_window_size():
    layout = load_layout()
    assert scale_point(Point(100, 200), 0, 0, 1131, 724, layout) == (100, 200)
    assert scale_point(Point(100, 200), 10, 20, 2262, 1448, layout) == (210, 420)


def test_load_layout_overrides_fields(tmp_path: Path):
    path = tmp_path / "layout.json"
    path.write_text(
        json.dumps(
            {
                "first_folder": {"x": 80, "y": 300},
                "select_all_menu_offset": [30, 12],
                "save_min_colorful_pixels": 90,
            }
        ),
        encoding="utf-8",
    )
    layout = load_layout(path)
    assert layout.first_folder == Point(80, 300)
    assert layout.select_all_menu_offset == Point(30, 12)
    assert layout.save_min_colorful_pixels == 90
    assert layout.window_width == 1131

    bad = tmp_path / "bad.json"
    bad.write_text(json.dumps({"unknown_field": 1}), encoding="utf-8")
    with pytest.raises(ValueError):
        load_layout(bad)


def test_save_enabled_detection_from_pixels():
    layout = load_layout()
    blue_icon = [(197, 206, 222)] * 100 + [(0, 120, 220)] * 80 + [(240, 240, 240)] * 100
    grey_icon = [(235, 235, 235)] * 200 + [(180, 180, 180)] * 80
    assert save_enabled_from_pixels(blue_icon, layout) is True
    assert save_enabled_from_pixels(grey_icon, layout) is False


def test_gui_loop_runs_341_folders_by_default():
    driver = FakePicasaDriver(save_states=[False, True])
    report = Report()
    config = PipelineConfig(folder_count=341, run_gui=True)

    error = _run_gui_steps(config, report, driver)

    assert error is None
    assert driver.calls.count("select_all_pictures") == 341
    assert driver.calls.count("click_save_if_enabled") == 341
    assert driver.calls.count("next_folder") == 340  # no move after the last
    assert driver.calls.count("open") == 1
    assert driver.calls.count("resize_window") == 1
    assert driver.calls.count("goto_top_folder") == 1
    assert driver.calls.count("close") == 1
    assert sum(driver.save_results) == 1  # only enabled saves are clicked
    assert report.count("applied") == 1
    assert report.count("skipped") == 340


def test_gui_loop_closes_picasa_on_error():
    class BrokenDriver(FakePicasaDriver):
        def select_all_pictures(self):
            self.calls.append("select_all_pictures")
            raise RuntimeError("menu not found")

    driver = BrokenDriver()
    report = Report()
    error = _run_gui_steps(PipelineConfig(folder_count=5, run_gui=True), report, driver)

    assert "menu not found" in error
    assert driver.calls[-1] == "close"
    assert report.has_failures()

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
    PICASA_ROOT,
    TOP_FOLDER,
)
from picasa_export.gui import PicasaGui, save_enabled_from_pixels
from picasa_export.pipeline import PipelineConfig, _run_gui_steps
from picasa_export.report import Report


def test_readme_paths_and_top_folder():
    assert str(PICASA_ROOT) == r"G:\My Drive\Pictures\Picasa"
    assert TOP_FOLDER == "20000217"


def test_scale_point_uses_window_size():
    layout = load_layout()
    assert scale_point(Point(100, 200), 0, 0, 1102, 710, layout) == (100, 200)
    assert scale_point(Point(100, 200), 10, 20, 2204, 1420, layout) == (210, 420)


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
    assert layout.window_width == 1102

    bad = tmp_path / "bad.json"
    bad.write_text(json.dumps({"unknown_field": 1}), encoding="utf-8")
    with pytest.raises(ValueError):
        load_layout(bad)


def _row_image(selected_rows: range, size=(60, 120)):
    from PIL import Image

    image = Image.new("RGB", size, (243, 243, 243))
    pixels = image.load()
    for y in selected_rows:
        for x in range(size[0]):
            pixels[x, y] = (73, 88, 98)
    return image


def test_highlighted_row_center_finds_slate_blue_row():
    assert PicasaGui._highlighted_row_center(_row_image(range(40, 62))) == 50
    assert PicasaGui._highlighted_row_center(_row_image(range(0, 0))) is None


def test_highlighted_row_center_ignores_thin_blue_bar_and_left_margin():
    from PIL import Image

    # Like a live Picasa folder list with the wider folder area: dark left
    # margin, a 22 px selected row that starts at x=12, and a 6 px blue bar
    # at the bottom.  The image does not include the scrollbar.
    image = Image.new("RGB", (277, 120), (243, 243, 243))
    pixels = image.load()
    for y in range(120):
        for x in range(12):
            pixels[x, y] = (25, 25, 25)
    for y in list(range(40, 62)) + list(range(114, 120)):
        for x in range(12, 277):
            pixels[x, y] = (37, 100, 139)
    assert PicasaGui._highlighted_row_center(image) == 50
    assert PicasaGui._highlighted_row_center(_row_image(range(0, 0))) is None


def test_highlighted_row_center_ignores_other_dark_bands():
    image = _row_image(range(40, 62))
    pixels = image.load()
    for y in range(100, 116):
        for x in range(image.width):
            pixels[x, y] = (20, 20, 20)
    assert PicasaGui._highlighted_row_center(image) == 50


def test_highlighted_row_center_finds_row_cut_by_pane_edge():
    # A selected row at the bottom of the pane can be cut off by the status
    # bar, so the blue band is shorter than a full 22 px row.
    assert PicasaGui._highlighted_row_center(_row_image(range(108, 120))) == 113
    assert PicasaGui._highlighted_row_center(_row_image(range(0, 10))) == 4


def test_underscore_variants_finds_baseline_bars():
    from PIL import Image

    strip = Image.new("RGB", (100, 25), (243, 243, 243))
    pixels = strip.load()
    # Two glyph-like stems and two underscores near the baseline.
    for x in (5, 45, 80):
        for y in range(5, 15):
            pixels[x, y] = (80, 80, 80)
    for y in (16, 17):
        for x in range(30, 37):
            pixels[x, y] = (80, 80, 80)
        for x in range(55, 62):
            pixels[x, y] = (80, 80, 80)
    variants = PicasaGui._underscore_variants(strip)
    assert variants is not None
    erased, hyphen = variants
    assert erased.getpixel((32, 16)) == (243, 243, 243)
    assert hyphen.getpixel((32, 16)) == (243, 243, 243)
    assert hyphen.getpixel((32, 9)) == (80, 80, 80)


def test_underscore_variants_ignores_mid_height_hyphen():
    from PIL import Image

    strip = Image.new("RGB", (100, 25), (243, 243, 243))
    pixels = strip.load()
    for x in (5, 15, 45, 55, 80):
        for y in range(5, 15):
            pixels[x, y] = (80, 80, 80)
    for y in (9, 10):
        for x in range(30, 37):
            pixels[x, y] = (80, 80, 80)
    assert PicasaGui._underscore_variants(strip) is None


def test_restore_underscores_uses_gaps():
    assert PicasaGui._restore_underscores(
        "2012 04 16 (11)", "2012-04-16 (11)"
    ) == "2012_04_16 (11)"
    assert PicasaGui._restore_underscores(
        "2012-04-16 (11)", "2012-04-16 (11)"
    ) == "2012-04-16 (11)"
    assert PicasaGui._has_name_part("(11)") is False
    assert PicasaGui._has_name_part("2012_04_16 (11)") is True


def test_folder_sort_key_ignores_photo_count():
    assert PicasaGui._folder_sort_key("Test (1)") == "test"
    assert PicasaGui._folder_sort_key("The Big Snow season of 2008 (21)") == (
        "the big snow season of 2008"
    )
    assert PicasaGui._folder_sort_key("...Babies (12)") == "...babies"
    assert PicasaGui._folder_sort_key("(31)") == ""


def test_folder_base_ignores_any_photo_count():
    assert PicasaGui._folder_base("20000217 (18)") == "20000217"
    assert PicasaGui._folder_base("Wilhelmshaven Germany (2)") == (
        "wilhelmshaven germany"
    )
    # A misread count is removed too.
    assert PicasaGui._folder_base("20000217 (1B)") == "20000217"
    assert PicasaGui._folder_base("Plain name") == "plain name"


def test_folder_matches_uses_name_prefix():
    assert PicasaGui._folder_matches("20000217 (18)", "20000217") is True
    assert PicasaGui._folder_matches(
        "Wilhelmshaven Germany (2)", "Wilhelmshaven Germany"
    ) is True
    assert PicasaGui._folder_matches("200002171 (4)", "20000217") is True
    assert PicasaGui._folder_matches("Wilhelmshaven (2)", "Wilhelmshaven Germany") is False


def test_folder_matches_accepts_common_ocr_digit_errors():
    assert PicasaGui._folder_matches("folderl (4)", "folder1") is True
    assert PicasaGui._folder_matches("subfoIder1 (1)", "subfolder1") is True
    assert PicasaGui._folder_matches("subfo1der1 (1)", "subfolder1") is True
    assert PicasaGui._folder_matches("folder2 (1)", "folder1") is False


def test_folder_move_uses_alphabetical_order():
    # Rows around a selected row at y=100.
    lines = [
        (12, "Spring 2011 (22)"),
        (34, "Sue and Erin (9)"),
        (56, "Tasty Dishes (4)"),
        (122, "The Hagen Family (2)"),
        (144, "The Herkamp Family (11)"),
        (166, "The Hicken Family (84)"),
    ]
    # A target between the neighbours is the selected row itself.
    assert PicasaGui._folder_move(lines, 100, "test", 22.0) == 0
    # A target equal to the nearest row below moves down to that row.
    assert PicasaGui._folder_move(lines, 100, "the hagen family", 22.0) == 1
    # A target further below moves down to the last row that sorts before it.
    assert PicasaGui._folder_move(lines, 100, "zz", 22.0) == 3
    # A target above all visible rows moves to the top visible row.
    assert PicasaGui._folder_move(lines, 100, "a", 22.0) == -3
    # No rows on one side: the selected row is at the visible edge.
    assert PicasaGui._folder_move(lines[:3], 80, "the hagen family", 22.0) is None
    assert PicasaGui._folder_move(lines[3:], 20, "tasty dishes", 22.0) is None


def test_folder_move_uses_selected_row_name():
    # A parent row above folder1 sorts after it, so the neighbours alone would
    # point Up.  The selected row name must win: folder1 is the target.
    lines = [
        (56, "Test (4)"),
        (122, "folder2 (1)"),
        (144, "subfolder1 (1)"),
    ]
    assert PicasaGui._folder_move(
        lines, 100, "folder1", 22.0, selected_key="folder1"
    ) == 0
    # Without the selected row name the parent row above points Up.
    assert PicasaGui._folder_move(lines, 100, "folder1", 22.0) == -1
    # From folder2 the target folder1 is one row Up.
    assert PicasaGui._folder_move(
        lines[:2], 120, "folder1", 22.0, selected_key="folder2"
    ) == -1
    # A different selected row keeps the alphabetical neighbour move.
    assert PicasaGui._folder_move(
        lines, 100, "zz", 22.0, selected_key="folder1"
    ) == 2


def test_folder_move_steps_toward_target_when_selected_is_between_neighbours():
    # fireplace is one row above folder1.  The rows below sort after folder1,
    # so the target lies between the neighbours.  The selected row is not the
    # target, so the code moves Down toward folder1.
    lines = [
        (56, "Family (2)"),
        (122, "Garden (3)"),
    ]
    assert PicasaGui._folder_move(
        lines, 100, "folder1", 22.0, selected_key="fireplace"
    ) == 1
    # From a row below folder1 the code moves Up.
    assert PicasaGui._folder_move(
        lines, 100, "folder1", 22.0, selected_key="garden"
    ) == -1
    # A misread digit 1 (letter l) still matches the target.
    assert PicasaGui._folder_move(
        lines, 100, "folder1", 22.0, selected_key="folderl"
    ) == 0


def test_save_enabled_detection_from_pixels():
    layout = load_layout()
    blue_icon = [(197, 206, 222)] * 100 + [(0, 120, 220)] * 80 + [(240, 240, 240)] * 100
    grey_icon = [(235, 235, 235)] * 200 + [(180, 180, 180)] * 80
    assert save_enabled_from_pixels(blue_icon, layout) is True
    assert save_enabled_from_pixels(grey_icon, layout) is False


def test_gui_loop_runs_346_folders_by_default():
    driver = FakePicasaDriver(save_states=[False, True])
    report = Report()
    config = PipelineConfig(folder_count=346, run_gui=True)

    error = _run_gui_steps(config, report, driver)

    assert error is None
    assert driver.calls.count("select_all_pictures") == 346
    assert driver.calls.count("click_save_if_enabled") == 346
    assert driver.calls.count("next_folder") == 345  # no move after the last
    assert driver.calls.count("open") == 1
    assert driver.calls.count("resize_window") == 1
    assert driver.calls.count("goto_top_folder") == 1
    assert driver.calls.count("close") == 1
    assert sum(driver.save_results) == 1  # only enabled saves are clicked
    assert report.count("applied") == 1
    assert report.count("skipped") == 345


def test_gui_loop_processes_only_target_folders():
    folders = [
        "20000217 (18)",
        "folder1 (4)",
        "subfolder1 (1)",
        "folder2 (1)",
        "subfolder2 (2)",
        "ZZ Wilhelmshaven Germany (2)",
    ]
    driver = FakePicasaDriver(save_states=[True], folder_names=folders)
    report = Report()
    config = PipelineConfig(
        folder_count=len(folders),
        run_gui=True,
        target_folders=(
            "folder1",
            "subfolder1",
            "folder2",
            "subfolder2",
        ),
    )

    error = _run_gui_steps(config, report, driver)

    assert error is None
    assert driver.calls.count("goto_top_folder") == 1
    assert driver.calls.count("select_all_pictures") == 4
    assert driver.calls.count("click_save_if_enabled") == 4
    assert driver.calls.count("next_folder") == 4


def test_gui_loop_stops_at_bottom_folder():
    folders = [
        "20000217 (18)",
        "folder1 (4)",
        "ZZ Wilhelmshaven Germany (2)",
        "After Bottom (1)",
    ]
    driver = FakePicasaDriver(folder_names=folders)
    report = Report()
    config = PipelineConfig(folder_count=10, run_gui=True)

    error = _run_gui_steps(config, report, driver)

    assert error is None
    assert driver.calls.count("select_all_pictures") == 3
    assert driver.calls.count("next_folder") == 2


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

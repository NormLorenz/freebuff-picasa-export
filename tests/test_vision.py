from __future__ import annotations

from PIL import Image, ImageDraw

from picasa_export.config import Rect
from picasa_export.vision import RowClassifier, find_best, find_selected_row, load_template

from .helpers import tree_image


def test_find_best_locates_a_known_patch() -> None:
    haystack = Image.new("RGB", (300, 200), "white")
    template = Image.new("RGB", (40, 20), "white")
    draw = ImageDraw.Draw(template)
    draw.rectangle([2, 2, 37, 17], fill=(10, 10, 10))
    draw.rectangle([10, 5, 20, 12], fill=(200, 30, 30))
    haystack.paste(template, (120, 60))

    match = find_best(haystack, template, region=Rect(80, 20, 280, 160), threshold=0.9)
    assert match is not None
    assert (match.rect.left, match.rect.top) == (120, 60)
    assert match.score > 0.95


def test_find_best_returns_none_when_template_is_absent() -> None:
    haystack = Image.new("RGB", (200, 100), "white")
    template = Image.new("RGB", (20, 10), "black")
    draw = ImageDraw.Draw(template)
    draw.rectangle([0, 0, 9, 4], fill="white")
    assert find_best(haystack, template, region=Rect(0, 0, 200, 100), threshold=0.9) is None


def test_find_selected_row_finds_the_blue_band() -> None:
    image = tree_image(120)
    span = find_selected_row(image, Rect(8, 88, 235, 260))
    assert span is not None
    assert span.center_y == 120
    assert span.height >= 15


def test_find_selected_row_returns_none_without_highlight() -> None:
    assert find_selected_row(tree_image(None), Rect(8, 88, 235, 260)) is None


def test_row_classifier_separates_folders_from_group_headers() -> None:
    background = (243, 243, 243)
    row_y = 280
    folder = Image.new("RGB", (300, 300), background)
    folder.paste(load_template("folder_icon"), (20, row_y - 9))
    assert RowClassifier(6, 44).is_folder_row(folder, row_y) is True

    header = Image.new("RGB", (300, 300), background)
    header.paste(load_template("header_expanded"), (18, row_y - 9))
    assert RowClassifier(6, 44).is_folder_row(header, row_y) is False

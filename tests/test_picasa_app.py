from __future__ import annotations

from PIL import Image

from picasa_export.config import Point, Rect
from picasa_export.picasa import PicasaApp


class _Window:
    def __init__(self, hwnd: int = 4242) -> None:
        self.hwnd = hwnd
        self.focused = 0

    def rect(self) -> Rect:
        return Rect(100, 100, 500, 400)

    def focus(self) -> None:
        self.focused += 1

    def is_foreground(self) -> bool:
        return True


class _Menu:
    def __init__(self) -> None:
        self.invoked: list[tuple[str, str]] = []
        self.enabled = True

    def invoke(self, top: str, item: str) -> None:
        self.invoked.append((top, item))

    def is_enabled(self, top: str, item: str) -> bool:
        return self.enabled

    def is_available(self) -> bool:
        return True


class _Driver:
    def __init__(self, frames: list[Image.Image] | None = None) -> None:
        self.frames = frames or []
        self.index = 0
        self.calls: list[tuple] = []

    def screenshot(self, region: Rect) -> Image.Image:
        self.calls.append(("screenshot", region.to_list()))
        if not self.frames:
            return Image.new("RGB", (10, 10), "white")
        frame = self.frames[min(self.index, len(self.frames) - 1)]
        self.index += 1
        return frame

    def sleep(self, seconds: float) -> None:
        self.calls.append(("sleep", seconds))

    def click(self, point: Point) -> None:
        self.calls.append(("click", (point.x, point.y)))

    def right_click(self, point: Point) -> None:
        self.calls.append(("right_click", (point.x, point.y)))

    def move(self, point: Point) -> None:
        self.calls.append(("move", (point.x, point.y)))

    def press(self, key: str) -> None:
        self.calls.append(("press", key))

    def hotkey(self, *keys: str) -> None:
        self.calls.append(("hotkey", keys))

    def write(self, text: str) -> None:
        self.calls.append(("write", text))


class _Calibration:
    tree_region = Rect(8, 88, 235, 632)
    tree_row_click_x = 110


def _app(driver: _Driver | None = None) -> tuple[PicasaApp, _Driver, _Menu, _Window]:
    driver = driver or _Driver()
    menu = _Menu()
    window = _Window()
    return PicasaApp(window, driver, _Calibration(), menu=menu), driver, menu, window


def test_select_all_pictures_uses_the_edit_menu() -> None:
    app, driver, menu, window = _app()
    app.select_all_pictures()
    assert menu.invoked == [("Edit", "Select All")]
    assert window.focused == 1
    assert any(call[0] == "sleep" for call in driver.calls)


def test_clear_selection_uses_the_edit_menu() -> None:
    app, _driver, menu, _window = _app()
    app.clear_selection()
    assert menu.invoked == [("Edit", "Clear Selection")]


def test_clear_tray_closes_popups_and_clears_the_selection() -> None:
    app, driver, menu, _window = _app()
    app.clear_tray()
    assert ("press", "escape") in driver.calls
    assert ("Edit", "Clear Selection") in menu.invoked


def test_wait_until_idle_stops_when_frames_repeat() -> None:
    frame = Image.new("RGB", (10, 10), "white")
    app = PicasaApp(_Window(), _Driver([frame, frame, frame]), _Calibration(), menu=_Menu())
    assert app.wait_until_idle(timeout=1.0, interval=0) is True


def test_wait_until_idle_gives_up_while_picasa_keeps_repainting() -> None:
    class Animated(_Driver):
        def screenshot(self, region: Rect) -> Image.Image:
            self.index += 1
            return Image.new("RGB", (10, 10), (self.index % 250, 10, 10))

    app = PicasaApp(_Window(), Animated(), _Calibration(), menu=_Menu())
    assert app.wait_until_idle(timeout=0.05, interval=0.01) is False

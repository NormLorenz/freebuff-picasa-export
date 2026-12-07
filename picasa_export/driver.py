"""Input/screenshot backends.

``ScreenDriver`` is the real Windows implementation (pyautogui).  Tests inject a
fake driver implementing the same protocol, so all of the orchestration logic can
be exercised without touching the desktop.
"""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from PIL import Image

from .config import Point, Rect


@runtime_checkable
class Driver(Protocol):
    def click(self, point: Point) -> None: ...

    def right_click(self, point: Point) -> None: ...

    def move(self, point: Point) -> None: ...

    def press(self, key: str) -> None: ...

    def hotkey(self, *keys: str) -> None: ...

    def write(self, text: str) -> None: ...

    def screenshot(self, region: Rect) -> Image.Image: ...

    def sleep(self, seconds: float) -> None: ...


class ScreenDriver:
    """pyautogui-backed driver.  The mouse failsafe (corner of the screen) stays on."""

    def __init__(self, pause: float = 0.05) -> None:
        import pyautogui

        self._gui = pyautogui
        pyautogui.FAILSAFE = True
        pyautogui.PAUSE = pause

    def click(self, point: Point) -> None:
        self._gui.click(point.x, point.y)

    def right_click(self, point: Point) -> None:
        self._gui.rightClick(point.x, point.y)

    def move(self, point: Point) -> None:
        self._gui.moveTo(point.x, point.y)

    def press(self, key: str) -> None:
        self._gui.press(key)

    def hotkey(self, *keys: str) -> None:
        self._gui.hotkey(*keys)

    def write(self, text: str) -> None:
        self._gui.write(text, interval=0.02)

    def screenshot(self, region: Rect) -> Image.Image:
        return self._gui.screenshot(
            region=(region.left, region.top, region.width, region.height)
        ).convert("RGB")

    def sleep(self, seconds: float) -> None:
        import time

        time.sleep(seconds)


class RecordingDriver:
    """Wraps a driver and keeps a log of every action (useful for debugging runs)."""

    def __init__(self, inner: Driver) -> None:
        self.inner = inner
        self.actions: list[str] = []

    def click(self, point: Point) -> None:
        self.actions.append(f"click {point.x},{point.y}")
        self.inner.click(point)

    def right_click(self, point: Point) -> None:
        self.actions.append(f"right_click {point.x},{point.y}")
        self.inner.right_click(point)

    def move(self, point: Point) -> None:
        self.actions.append(f"move {point.x},{point.y}")
        self.inner.move(point)

    def press(self, key: str) -> None:
        self.actions.append(f"press {key}")
        self.inner.press(key)

    def hotkey(self, *keys: str) -> None:
        self.actions.append(f"hotkey {'+'.join(keys)}")
        self.inner.hotkey(*keys)

    def write(self, text: str) -> None:
        self.actions.append(f"write {text!r}")
        self.inner.write(text)

    def screenshot(self, region: Rect) -> Image.Image:
        return self.inner.screenshot(region)

    def sleep(self, seconds: float) -> None:
        self.actions.append(f"sleep {seconds}")
        self.inner.sleep(seconds)

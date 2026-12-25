"""Picasa 3 GUI automation for steps 2 through 7.

The real driver uses pyautogui.  The rest of the application only uses the
small method set shown by ``PicasaDriver``, so tests can use a fake driver.
"""

from __future__ import annotations

import ctypes
import os
import re
import subprocess
import tempfile
import time
from pathlib import Path

from .calibration import PicasaLayout, Point, load_layout, scale_point
from .config import DEFAULT_PICASA_EXE


class PicasaDriver:
    """Interface used by the export loop."""

    def open(self) -> None:  # pragma: no cover - interface
        raise NotImplementedError

    def resize_window(self) -> None:  # pragma: no cover - interface
        raise NotImplementedError

    def goto_top_folder(self) -> None:  # pragma: no cover - interface
        raise NotImplementedError

    def select_all_pictures(self) -> None:  # pragma: no cover - interface
        raise NotImplementedError

    def click_save_if_enabled(self) -> bool:  # pragma: no cover - interface
        raise NotImplementedError

    def next_folder(self) -> None:  # pragma: no cover - interface
        raise NotImplementedError

    def close(self) -> None:  # pragma: no cover - interface
        raise NotImplementedError


def save_enabled_from_pixels(
    pixels: list[tuple[int, int, int]], layout: PicasaLayout
) -> bool:
    """Return True when the Save icon pixels show an enabled (coloured) icon."""
    colorful = sum(
        1
        for red, green, blue in pixels
        if max(red, green, blue) - min(red, green, blue)
        >= layout.save_color_difference
    )
    return colorful >= layout.save_min_colorful_pixels


class PicasaGui(PicasaDriver):
    """Drive the real Picasa 3 window."""

    def __init__(
        self,
        layout: PicasaLayout | None = None,
        exe_path: str | Path | None = None,
        settle_seconds: float = 0.4,
        open_timeout: float = 30.0,
    ) -> None:
        self.layout = layout or load_layout()
        self.exe_path = Path(
            exe_path or os.environ.get("PICASA_EXE", str(DEFAULT_PICASA_EXE))
        )
        self.settle_seconds = settle_seconds
        self.open_timeout = open_timeout
        self._window = None

    # -- helpers ---------------------------------------------------------
    @staticmethod
    def _enable_dpi_awareness() -> None:
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(2)
        except Exception:
            try:
                ctypes.windll.user32.SetProcessDPIAware()
            except Exception:
                pass

    def _pyautogui(self):
        self._enable_dpi_awareness()
        import pyautogui

        pyautogui.PAUSE = 0.05
        return pyautogui

    def _find_window(self):
        pyautogui = self._pyautogui()
        title = self.layout.window_title
        windows = pyautogui.getWindowsWithTitle(title)
        for window in windows:
            if window.title.strip() == title:
                return window
        return windows[0] if windows else None

    def _require_window(self):
        if self._window is None:
            self._window = self._find_window()
        if self._window is None:
            raise RuntimeError(
                f"Picasa window '{self.layout.window_title}' is not open"
            )
        return self._window

    def _point(self, point: Point) -> tuple[int, int]:
        window = self._require_window()
        return scale_point(
            point,
            window.left,
            window.top,
            window.width,
            window.height,
            self.layout,
        )

    def _offset(self, point: Point) -> tuple[int, int]:
        window = self._require_window()
        scale_x = window.width / self.layout.window_width
        scale_y = window.height / self.layout.window_height
        return round(point.x * scale_x), round(point.y * scale_y)

    def _wait(self) -> None:
        time.sleep(self.settle_seconds)

    # -- PicasaDriver methods -------------------------------------------
    def open(self) -> None:
        window = self._find_window()
        if window is None:
            if not self.exe_path.exists():
                raise FileNotFoundError(
                    f"Picasa executable not found: {self.exe_path}. "
                    "Start Picasa 3 or set PICASA_EXE."
                )
            subprocess.Popen([str(self.exe_path)])
            deadline = time.monotonic() + self.open_timeout
            while time.monotonic() < deadline:
                time.sleep(0.5)
                window = self._find_window()
                if window is not None:
                    break
        if window is None:
            raise RuntimeError("Picasa 3 did not open within the timeout")
        self._window = window
        window.activate()
        self._wait()

    def resize_window(self) -> None:
        window = self._require_window()
        pyautogui = self._pyautogui()
        window.activate()
        self._wait()
        window.moveTo(0, 0)
        window.resizeTo(self.layout.window_width, self.layout.window_height)
        self._wait()
        # Window borders can add a few pixels.  The reference screenshot is
        # the full window rectangle, so a small tolerance is acceptable.
        if (
            abs(window.width - self.layout.window_width) > 8
            or abs(window.height - self.layout.window_height) > 8
        ):
            pyautogui.press("esc")
            raise RuntimeError(
                "Picasa window size is "
                f"{window.width}x{window.height}, expected "
                f"{self.layout.window_width}x{self.layout.window_height}"
            )

    def goto_top_folder(self) -> None:
        pyautogui = self._pyautogui()
        pyautogui.click(*self._point(self.layout.first_folder))
        self._wait()
        pyautogui.press("home")
        self._wait()

    def select_all_pictures(self) -> None:
        pyautogui = self._pyautogui()
        x, y = self._point(self.layout.photo_right_click)
        pyautogui.rightClick(x, y)
        self._wait()
        dx, dy = self._offset(self.layout.select_all_menu_offset)
        pyautogui.click(x + dx, y + dy)
        self._wait()

    def click_save_if_enabled(self) -> bool:
        window = self._require_window()
        pyautogui = self._pyautogui()
        cx, cy = self._point(self.layout.save_icon_center)
        half_w = round(
            self.layout.save_icon_half_width * window.width / self.layout.window_width
        )
        half_h = round(
            self.layout.save_icon_half_height
            * window.height
            / self.layout.window_height
        )
        box = (cx - half_w, cy - half_h, 2 * half_w, 2 * half_h)
        image = pyautogui.screenshot(region=box).convert("RGB")
        if not save_enabled_from_pixels(list(image.getdata()), self.layout):
            return False
        pyautogui.click(cx, cy)
        self._wait()
        return True

    def next_folder(self) -> None:
        pyautogui = self._pyautogui()
        pyautogui.press("down")
        self._wait()

    @staticmethod
    def _ocr_lines(image) -> list[tuple[int, int, str]]:
        """Return (x, y, text) lines from *image* with Windows OCR."""
        from PIL import Image

        scale = 3
        upscaled = image.resize(
            (image.width * scale, image.height * scale), Image.LANCZOS
        )
        script = Path(__file__).with_name("ocr.ps1")
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "list.png"
            upscaled.save(path)
            result = subprocess.run(
                [
                    "powershell.exe",
                    "-NoProfile",
                    "-ExecutionPolicy",
                    "Bypass",
                    "-File",
                    str(script),
                    str(path),
                ],
                capture_output=True,
                text=True,
            )
        lines: list[tuple[int, int, str]] = []
        for row in result.stdout.splitlines():
            parts = row.split("\t", 2)
            if len(parts) == 3 and parts[0].lstrip("-").isdigit():
                lines.append(
                    (int(parts[0]) // scale, int(parts[1]) // scale, parts[2])
                )
        return lines

    def select_folder(self, name: str) -> None:
        """Scroll the folder list and click the folder whose name has *name*."""
        window = self._require_window()
        pyautogui = self._pyautogui()
        scale_x = window.width / self.layout.window_width
        scale_y = window.height / self.layout.window_height
        left = 0
        top = round((self.layout.folders_header.y - 10) * scale_y)
        right = round(self.layout.folder_list_right * scale_x)
        bottom = round(self.layout.folder_list_bottom * scale_y)
        page_up = self._point(self.layout.folder_page_up)
        page_down = self._point(self.layout.folder_page_down)

        # Start at the top of the folder list.
        for _ in range(25):
            pyautogui.click(*page_up)
            time.sleep(0.2)

        pattern = re.compile(re.escape(name), re.IGNORECASE)
        previous_texts: list[str] | None = None
        for _ in range(40):
            image = pyautogui.screenshot(
                region=(
                    window.left + left,
                    window.top + top,
                    right - left,
                    bottom - top,
                )
            ).convert("RGB")
            lines = self._ocr_lines(image)
            for x, y, text in lines:
                if pattern.search(text) and "folders" not in text.lower():
                    pyautogui.click(
                        window.left + left + x + 10,
                        window.top + top + y + round(7 * scale_y),
                    )
                    self._wait()
                    return
            texts = [text for _, _, text in lines]
            if previous_texts == texts:
                break
            previous_texts = texts
            pyautogui.click(*page_down)
            time.sleep(0.2)
        raise LookupError(f"Folder not found in Picasa folder list: {name}")

    def save_current_folder(self) -> None:
        """Press Ctrl+S to save the captions in the current folder."""
        self._require_window()
        pyautogui = self._pyautogui()
        pyautogui.hotkey("ctrl", "s")
        self._wait()

    def close(self) -> None:
        if self._window is None:
            return
        window = self._window
        try:
            window.close()
            self._wait()
            if window.isActive:
                pyautogui = self._pyautogui()
                pyautogui.hotkey("alt", "f4")
                self._wait()
        finally:
            self._window = None

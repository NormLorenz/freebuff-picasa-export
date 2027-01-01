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
from .config import BOTTOM_FOLDER, DEFAULT_PICASA_EXE, TOP_FOLDER


class PicasaDriver:
    """Interface used by the export loop."""

    def open(self) -> None:  # pragma: no cover - interface
        raise NotImplementedError

    def resize_window(self) -> None:  # pragma: no cover - interface
        raise NotImplementedError

    def goto_top_folder(self, top_name: str | None = None) -> str | None:  # pragma: no cover - interface
        raise NotImplementedError

    def current_folder_name(self) -> str | None:  # pragma: no cover - interface
        return None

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
        # Names read during the last walk_folders call, in the order seen.
        self.walked_names: list[str] = []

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

    def goto_top_folder(self, top_name: str | None = None) -> str:
        """Click the folder list, scroll to the top, and check *top_name*.

        The top folder is ``TOP_FOLDER`` unless *top_name* is given.  The
        code presses Home to scroll to the top row, reads the selected row,
        and presses Up until the row matches *top_name*.  It returns the
        selected name.
        """
        pyautogui = self._pyautogui()
        wanted = top_name or TOP_FOLDER
        x, y = self._point(self.layout.folder_list_center)
        pyautogui.click(x, y)
        self._wait()
        pyautogui.press("home")
        self._wait()
        previous = None
        for step in range(1, 1001):
            region = self._folder_list_region()
            image = pyautogui.screenshot(region=region).convert("RGB")
            center = self._highlighted_row_center(image)
            if center is None:
                raise LookupError("No selected row in Picasa folder list")
            name = self._read_selected_text(image, center)
            print(
                f"[goto_top_folder] {step}: row y={center} {name!r}",
                flush=True,
            )
            if self._folder_matches(name, wanted):
                return name
            view = image.tobytes()
            if previous is not None and view == previous:
                raise LookupError(
                    f"Top folder not found: {wanted!r} "
                    f"(selected row reads {name!r})"
                )
            previous = view
            self._press_arrow("up", 1)
        raise LookupError(f"Top folder not found after 1000 steps: {wanted!r}")

    def current_folder_name(self) -> str:
        """Return the selected folder name with OCR."""
        return self.read_selected_folder_name()

    def focus_photo_area(self) -> None:
        """Activate Picasa and click the empty photo area to focus its pane.

        Picasa sends keyboard shortcuts such as Ctrl+A and Ctrl+S to the photo
        pane.  After a click on the folder list, the folder tree has focus, so
        the shortcuts do nothing until the photo pane gets focus back.
        """
        window = self._require_window()
        pyautogui = self._pyautogui()
        window.activate()
        self._wait()
        pyautogui.click(*self._point(self.layout.photo_right_click))
        self._wait()

    def select_all_pictures(self) -> None:
        pyautogui = self._pyautogui()
        x, y = self._point(self.layout.photo_right_click)
        pyautogui.rightClick(x, y)
        self._wait()
        dx, dy = self._offset(self.layout.select_all_menu_offset)
        pyautogui.click(x + dx, y + dy)
        self._wait()

    def select_all_pictures_by_hotkey(self) -> None:
        """Focus the photo pane, then press Ctrl+A to select all pictures."""
        self.focus_photo_area()
        pyautogui = self._pyautogui()
        pyautogui.hotkey("ctrl", "a", interval=0.1)
        self._wait()

    def _save_icon_enabled(self) -> bool:
        """Return True when the Save icon in the toolbar is not greyed out."""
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
        return save_enabled_from_pixels(list(image.getdata()), self.layout)

    def _menu_save_item(self, x: int, y: int) -> tuple[int, int] | None:
        """Return the screen point of the 'Save (Ctrl+S)' menu item.

        The context menu opens near the right-click point (*x*, *y*).  The
        code reads the menu area with OCR and looks for the text 'Save'.
        """
        window = self._require_window()
        pyautogui = self._pyautogui()
        scale_x = window.width / self.layout.window_width
        scale_y = window.height / self.layout.window_height
        left = max(window.left, x - 20)
        top = max(window.top, y - 20)
        right = min(
            window.left + window.width, x + round(self.layout.menu_width * scale_x)
        )
        bottom = min(
            window.top + window.height, y + round(self.layout.menu_height * scale_y)
        )
        if right <= left or bottom <= top:
            return None
        image = pyautogui.screenshot(
            region=(left, top, right - left, bottom - top)
        ).convert("RGB")
        for line_x, line_y, text in self._ocr_lines(image):
            if "save" in text.lower():
                return left + line_x, top + line_y
        return None

    def click_save_if_enabled(self) -> bool:
        """Step 5: right-click the first picture and click 'Save (Ctrl+S)'.

        The Save icon in the folder toolbar shows when the Save action is
        enabled.  When the icon is greyed out, the code closes the picture
        context menu and returns False.  Otherwise it clicks the 'Save
        (Ctrl+S)' item in the context menu and answers the 'Save changes to
        disk?' dialog.
        """
        pyautogui = self._pyautogui()
        enabled = self._save_icon_enabled()
        x, y = self._point(self.layout.first_picture)
        pyautogui.rightClick(x, y)
        self._wait()
        if not enabled:
            pyautogui.press("esc")
            self._wait()
            return False
        item = self._menu_save_item(x, y)
        if item is None:
            pyautogui.press("esc")
            self._wait()
            raise LookupError("Save item not found in the picture context menu")
        pyautogui.click(*item)
        self._wait()
        self._confirm_save_dialog()
        return True

    def next_folder(self) -> None:
        pyautogui = self._pyautogui()
        pyautogui.press("down")
        self._wait()

    def read_selected_folder_name(self) -> str:
        """Read the selected folder list row without changing any files."""
        region = self._folder_list_region()
        image = self._pyautogui().screenshot(region=region).convert("RGB")
        center = self._highlighted_row_center(image)
        if center is None:
            raise LookupError("No selected row in Picasa folder list")
        name = self._read_selected_text(image, center)
        print(
            f"[read_selected_folder_name] row y={center} {name!r}",
            flush=True,
        )
        return name

    @staticmethod
    def _ocr_lines(image, scale: int = 3) -> list[tuple[int, int, str]]:
        """Return (x, y, text) lines from *image* with Windows OCR."""
        from PIL import Image

        upscaled = image.resize(
            (image.width * scale, image.height * scale), Image.LANCZOS
        )
        script = Path(__file__).with_name("ocr.ps1")
        try:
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
                    timeout=20,
                )
        except subprocess.TimeoutExpired:
            return []
        lines: list[tuple[int, int, str]] = []
        for row in result.stdout.splitlines():
            parts = row.split("\t", 2)
            if len(parts) == 3 and parts[0].lstrip("-").isdigit():
                lines.append(
                    (int(parts[0]) // scale, int(parts[1]) // scale, parts[2])
                )
        return lines

    def _folder_list_region(self) -> tuple[int, int, int, int]:
        window = self._require_window()
        scale_x = window.width / self.layout.window_width
        scale_y = window.height / self.layout.window_height
        left = 0
        top = round((self.layout.folders_header.y - 10) * scale_y)
        right = round(self.layout.folder_list_right * scale_x)
        bottom = round(self.layout.folder_list_bottom * scale_y)
        return window.left + left, window.top + top, right - left, bottom - top

    @staticmethod
    def _highlighted_row_center(image) -> int | None:
        """Return the y center of the dark blue selected row in a list image.

        A selected row is about 22 pixels tall and has a blue bar from about
        x=12 to the right edge of the wider folder area.  The sample area
        starts at x=16 because the pane has a dark left border, and it reaches
        near the right edge of the image.  The image does not include the
        scrollbar.  A thin blue bar at the bottom of the folder pane is
        ignored because it is shorter than 14 pixels.
        """
        width, height = image.size
        pixels = image.load()
        x0 = min(16, max(0, width - 1))
        x1 = min(width, max(x0 + 1, width - 4))
        threshold = max(1, (x1 - x0) // 2)
        runs: list[list[int]] = []
        for y in range(height):
            hits = 0
            for x in range(x0, x1):
                red, green, blue = pixels[x, y]
                # Picasa uses slate blue: (73, 88, 98) or (37, 100, 139).
                if red < 120 and blue - red >= 15 and blue >= 85:
                    hits += 1
            if hits >= threshold:
                if runs and runs[-1][1] == y - 1:
                    runs[-1][1] = y
                else:
                    runs.append([y, y])
        tall = [run for run in runs if run[1] - run[0] >= 13]
        if tall:
            start, end = max(tall, key=lambda run: run[1] - run[0])
            return (start + end) // 2
        # A selected row at the top or bottom edge of the pane can be cut
        # off by the pane border.  Accept a shorter blue run that touches
        # an edge of the image.
        clipped = [
            run
            for run in runs
            if (run[0] == 0 or run[1] == height - 1)
            and run[1] - run[0] >= 3
        ]
        if not clipped:
            return None
        start, end = max(clipped, key=lambda run: run[1] - run[0])
        return (start + end) // 2

    def _capture_folder_list(
        self, attempts: int = 4, delay: float = 0.15
    ) -> tuple[tuple[int, int, int, int], object, int | None]:
        """Capture the folder list and find the selected row.

        Picasa can be busy when it redraws the list after a key press, so the
        capture is tried a few times before it gives up.
        """
        pyautogui = self._pyautogui()
        region = self._folder_list_region()
        image = None
        center = None
        for attempt in range(max(1, attempts)):
            image = pyautogui.screenshot(region=region).convert("RGB")
            center = self._highlighted_row_center(image)
            if center is not None:
                break
            if attempt + 1 < attempts:
                time.sleep(delay)
        return region, image, center

    def _read_folder_lines(
        self, image
    ) -> list[tuple[int, int, str]]:
        """Return folder rows (x, y, text) from a folder list image."""
        lines = []
        for line_x, line_y, text in self._ocr_lines(image):
            # Skip the folder icons on the left and the "Folders" header.
            if line_x < 32 or "folders" in text.lower():
                continue
            if not self._folder_sort_key(text):
                continue
            lines.append((line_x, line_y, text))
        return lines

    @staticmethod
    def _ocr_image_variants(strip) -> list:
        """Return copies of *strip* that Windows OCR can read in different ways."""
        from PIL import ImageOps

        gray = strip.convert("L")
        inverted = ImageOps.invert(gray)
        black_white = gray.point(lambda value: 255 if value > 150 else 0)
        inverted_black_white = inverted.point(
            lambda value: 255 if value > 150 else 0
        )
        return [strip, inverted, black_white, inverted_black_white]

    @staticmethod
    def _underscore_variants(strip):
        """Return (erased, hyphen) copies of *strip* if it has '_' bars.

        Windows OCR drops a word that contains an underscore.  It reads a
        hyphen at mid height.  The erased copy shows the word without the
        bars.  The hyphen copy moves each bar up to mid text height.  The
        caller compares the two OCR texts to put the '_' back.  Returns
        ``None`` when the strip has no underscore bar.
        """
        from collections import Counter

        rgb = strip.convert("RGB")
        width, height = rgb.size
        if width < 8 or height < 8:
            return None
        pixels = rgb.load()
        background = Counter(rgb.getdata()).most_common(1)[0][0]

        def distance(color) -> int:
            return sum(abs(a - b) for a, b in zip(color, background))

        mask = [
            [distance(pixels[x, y]) > 100 for x in range(width)]
            for y in range(height)
        ]
        seen = [[False] * width for _ in range(height)]
        comps: list[tuple[int, int, int, int, int]] = []
        for y in range(height):
            for x in range(width):
                if not mask[y][x] or seen[y][x]:
                    continue
                stack = [(x, y)]
                seen[y][x] = True
                points = []
                while stack:
                    cx, cy = stack.pop()
                    points.append((cx, cy))
                    for nx, ny in (
                        (cx + 1, cy),
                        (cx - 1, cy),
                        (cx, cy + 1),
                        (cx, cy - 1),
                    ):
                        if (
                            0 <= nx < width
                            and 0 <= ny < height
                            and mask[ny][nx]
                            and not seen[ny][nx]
                        ):
                            seen[ny][nx] = True
                            stack.append((nx, ny))
                xs = [point[0] for point in points]
                ys = [point[1] for point in points]
                comps.append((min(xs), min(ys), max(xs), max(ys), len(points)))
        if not comps:
            return None
        # Keep only components in the vertical band of the row.  A strip that
        # is a little taller than one row also shows pieces of the row above or
        # below.  The scrollbar at the right edge is tall and is skipped too.
        band_top = height * 0.15
        band_bottom = height * 0.85
        in_band = [
            comp
            for comp in comps
            if band_top
            <= (comp[1] + comp[3]) / 2
            <= band_bottom
            and comp[3] - comp[1] + 1 <= height * 0.7
            and comp[4] > 3
        ]
        heights = [comp[3] - comp[1] + 1 for comp in in_band]
        text_height = max(heights) if heights else 1
        bar_max_height = max(2, round(text_height * 0.35))
        bars = [
            comp
            for comp in in_band
            if comp[2] - comp[0] + 1 >= 4
            and comp[3] - comp[1] + 1 <= bar_max_height
            and comp[2] - comp[0] + 1 >= 2.5 * (comp[3] - comp[1] + 1)
        ]
        glyphs = [
            comp
            for comp in in_band
            if comp not in bars and comp[3] - comp[1] + 1 > bar_max_height
        ]
        if not glyphs:
            return None
        top = min(comp[1] for comp in glyphs)
        bottom = max(comp[3] for comp in glyphs)
        span = max(1, bottom - top)
        # Underscores sit near the baseline.  A real hyphen sits at mid height
        # and is left alone.
        underscores = [
            comp
            for comp in bars
            if ((comp[1] + comp[3]) / 2 - top) / span >= 0.7
        ]
        if not underscores:
            return None
        mid = (top + bottom) // 2
        foreground = max(rgb.getdata(), key=distance)
        erased = rgb.copy()
        hyphen = rgb.copy()
        for variant in (erased, hyphen):
            variant_pixels = variant.load()
            for x0, y0, x1, y1, _ in underscores:
                for y in range(y0, y1 + 1):
                    for x in range(x0, x1 + 1):
                        variant_pixels[x, y] = background
        hyphen_pixels = hyphen.load()
        for x0, y0, x1, y1, _ in underscores:
            for y in (mid, mid + 1):
                for x in range(x0, x1 + 1):
                    hyphen_pixels[x, y] = foreground
        return erased, hyphen

    @staticmethod
    def _restore_underscores(erased_text: str, hyphen_text: str) -> str:
        """Put '_' back where the OCR of the erased copy shows a gap."""
        if len(erased_text) == len(hyphen_text):
            restored = []
            for erased_ch, hyphen_ch in zip(erased_text, hyphen_text):
                if hyphen_ch == "-" and erased_ch == " ":
                    restored.append("_")
                else:
                    restored.append(hyphen_ch)
            return "".join(restored)
        return hyphen_text.replace("-", "_")

    @staticmethod
    def _has_name_part(text: str) -> bool:
        """True when *text* has a folder name, not only the ' (n)' count."""
        base = re.sub(r"\s*\([^)]*\)\s*$", "", text).strip()
        return bool(re.search(r"\w", base))

    def _join_ocr_text(self, candidate, scale: int) -> str:
        lines = self._ocr_lines(candidate, scale=scale)
        return " ".join(line[2].strip() for line in lines if line[2].strip())

    def _read_selected_text(self, image, center: int) -> str:
        """OCR the selected row of the folder list.

        Picasa draws the selected row as white text on dark blue.  Raw OCR
        often reads it, an inverted copy works when raw OCR fails, and a
        black-and-white copy helps with short digit-only names.  When all
        strips fail, the code falls back to the full folder list OCR and
        takes the row nearest to the highlight.

        Windows OCR drops a word that has an underscore, so rows with '_'
        are tried first with the underscore bars erased and moved to mid
        height, and the two reads are joined to put the '_' back.
        """
        candidates = []
        underscore_candidates = []
        for half, scale in ((12, 3), (15, 4)):
            top = max(0, center - half)
            bottom = min(image.height, center + half + 1)
            strip = image.crop((34, top, image.width, bottom))
            for candidate in self._ocr_image_variants(strip):
                candidates.append((candidate, scale))
        # Small text with underscores reads best at the larger scale, so try
        # that pair first.
        for half, scale in ((12, 4), (15, 4), (12, 3), (15, 3)):
            top = max(0, center - half)
            bottom = min(image.height, center + half + 1)
            strip = image.crop((34, top, image.width, bottom))
            fixed = self._underscore_variants(strip)
            if fixed is None:
                continue
            erased, hyphen = fixed
            erased_variants = self._ocr_image_variants(erased)
            hyphen_variants = self._ocr_image_variants(hyphen)
            for erased_img, hyphen_img in zip(erased_variants, hyphen_variants):
                underscore_candidates.append((erased_img, hyphen_img, scale))
        for erased_img, hyphen_img, scale in underscore_candidates:
            hyphen_text = self._join_ocr_text(hyphen_img, scale)
            if not self._has_name_part(hyphen_text):
                continue
            erased_text = self._join_ocr_text(erased_img, scale)
            text = self._restore_underscores(erased_text, hyphen_text)
            if self._has_name_part(text):
                return text
        for candidate, scale in candidates:
            text = self._join_ocr_text(candidate, scale)
            if re.search(r"\w", text):
                return text
        rows = self._read_folder_lines(image)
        near = [row for row in rows if abs(row[1] - center) <= 14]
        if near:
            nearest = min(near, key=lambda row: abs(row[1] - center))
            return nearest[2]
        return ""
    def _wheel(self, up_notches: int, pause: float = 0.35) -> None:
        """Turn the mouse wheel over the folder list.

        Positive values scroll toward the top of the list; negative values
        scroll toward the bottom (pyautogui uses the same sign rule).
        """
        pyautogui = self._pyautogui()
        delta = 120 if up_notches > 0 else -120
        for _ in range(abs(up_notches)):
            pyautogui.scroll(delta)
        time.sleep(pause)

    @staticmethod
    def _folder_sort_key(text: str) -> str:
        """Return the name Picasa sorts by: name without its ' (n)' count."""
        key = " ".join(text.lower().split())
        return re.sub(r"\s*\(\d+\)\s*$", "", key).strip()

    @staticmethod
    def _folder_base(text: str) -> str:
        """Return the folder name without a trailing ' (...)' photo count."""
        key = " ".join(text.lower().split())
        return re.sub(r"\s*\([^)]*\)\s*$", "", key).strip()

    @staticmethod
    def _folder_match_key(text: str) -> str:
        """Return the folder name for matching, with common OCR errors fixed."""
        key = PicasaGui._folder_base(text)
        # Windows OCR often reads the digit 1 as l, I or |.
        return re.sub(r"[li|!]", "1", key)

    @classmethod
    def _folder_matches(cls, text: str, wanted: str) -> bool:
        """Return True when *text* starts with *wanted*, minus ' (n)' counts."""
        return cls._folder_match_key(text).startswith(cls._folder_match_key(wanted))

    @staticmethod
    def _row_pitch(lines: list[tuple[int, str]]) -> float:
        """Return the median vertical distance between folder rows."""
        gaps = sorted(
            later[0] - earlier[0]
            for earlier, later in zip(lines, lines[1:])
            if later[0] - earlier[0] > 5
        )
        return float(gaps[len(gaps) // 2]) if gaps else 22.0

    @staticmethod
    def _ocr_key(text: str) -> str:
        """Return a sort key with common OCR digit-1 errors fixed."""
        return re.sub(r"[li|!]", "1", PicasaGui._folder_sort_key(text))

    @classmethod
    def _folder_move(
        cls,
        lines: list[tuple[int, str]],
        center: int,
        target_key: str,
        pitch: float,
        selected_key: str | None = None,
    ) -> int | None:
        """Return the row moves toward the folder *target_key*.

        *lines* holds (y, text) for the visible unselected rows.  When
        *selected_key* is given and equals *target_key*, the selected row is
        the target and the result is 0.  This check comes first because the
        row above can be a parent folder, and the parent name can sort after
        the child.  When the target sorts between the rows above and below,
        the selected row is only the target when its name matches; otherwise
        the selected name shows the direction to move, because nested rows
        are not in flat name order.  The result is negative for Up, positive
        for Down, 0 when the selected row is the target, and None when the
        selected row is at the visible edge and the list must scroll to show
        more rows.
        """
        target_key = cls._ocr_key(target_key)
        if selected_key:
            selected_key = cls._ocr_key(selected_key)
            if selected_key == target_key:
                return 0
        gap = pitch * 0.4
        above = sorted(
            (line for line in lines if line[0] < center - gap), reverse=True
        )
        below = sorted(line for line in lines if line[0] > center + gap)
        prev_key = cls._ocr_key(above[0][1]) if above else None
        next_key = cls._ocr_key(below[0][1]) if below else None
        if prev_key is not None and target_key <= prev_key:
            steps = 1
            for index, (_, text) in enumerate(above, start=1):
                if cls._ocr_key(text) >= target_key:
                    steps = index
                else:
                    break
            return -steps
        if next_key is not None and target_key >= next_key:
            steps = 1
            for index, (_, text) in enumerate(below, start=1):
                if cls._ocr_key(text) <= target_key:
                    steps = index
                else:
                    break
            return steps
        if prev_key is not None and next_key is not None:
            if selected_key:
                return 1 if target_key > selected_key else -1
            return 0
        return None

    def _press_arrow(self, key: str, count: int) -> None:
        pyautogui = self._pyautogui()
        for _ in range(count):
            pyautogui.press(key)
            time.sleep(0.04)
        self._wait()

    def _click_row(self, region: tuple[int, int, int, int], center: int) -> None:
        pyautogui = self._pyautogui()
        _, _, width, _ = region
        x = region[0] + width // 2
        y = region[1] + center
        pyautogui.click(x, y)
        self._wait()

    def _folder_view(
        self,
    ) -> tuple[tuple[int, int, int, int], object, int | None, list[tuple[int, int, str]]]:
        """Capture the folder list and return region, image, highlight, rows."""
        region = self._folder_list_region()
        image = self._pyautogui().screenshot(region=region).convert("RGB")
        center = self._highlighted_row_center(image)
        rows = self._read_folder_lines(image)
        return region, image, center, rows

    def select_folder(self, name: str, timeout: float = 120.0) -> None:
        """Click the folder list, then use Up/Down keys to reach folder *name*.

        Picasa lists folders alphabetically.  The click selects one row.  On
        each pass the code reads the visible rows around the highlighted row
        with OCR, then presses Up or Down to move toward the target.
        """
        pyautogui = self._pyautogui()
        pattern = re.compile(re.escape(name), re.IGNORECASE)
        target_key = self._ocr_key(name)
        deadline = time.monotonic() + timeout

        x, y = self._point(self.layout.folder_list_center)
        pyautogui.click(x, y)
        self._wait()

        previous_center: int | None = None
        stuck = 0
        seen: dict[tuple, int] = {}
        for pass_no in range(1, 401):
            if time.monotonic() > deadline:
                raise LookupError(
                    f"Folder search timed out after {timeout:.0f}s: {name}"
                )
            region, image, center, rows = self._folder_view()
            if center is None:
                raise LookupError(f"No selected row in Picasa folder list: {name}")
            lines = [(line_y, text) for _, line_y, text in rows]
            pitch = self._row_pitch(sorted(lines))
            selected = self._read_selected_text(image, center)
            if self._folder_matches(selected, name):
                print(
                    f"[select_folder] pass {pass_no}: found row at "
                    f"y={center}: {selected!r}",
                    flush=True,
                )
                self._click_row(region, center)
                return
            selected_key = (
                self._ocr_key(selected)
                if self._has_name_part(selected)
                else ""
            )
            move = self._folder_move(
                lines, center, target_key, pitch, selected_key or None
            )
            signature = (center, tuple(text for _, _, text in rows))
            seen[signature] = seen.get(signature, 0) + 1
            print(
                f"[select_folder] pass {pass_no}: row y={center}, "
                f"visible={len(rows)}, move={move}",
                flush=True,
            )
            if seen[signature] >= 3:
                raise LookupError(
                    f"Folder search is looping: {name} "
                    f"(selected row reads {selected!r})"
                )
            if move == 0:
                print(
                    f"[select_folder] found row at y={center}: {selected!r}",
                    flush=True,
                )
                self._click_row(region, center)
                return
            if move is None:
                # The selected row is at the visible edge.  Scroll one notch
                # to show more rows.  All rows above the highlight means the
                # selected row is at the top edge, so scroll up.
                scrolling_up = bool(lines) and all(
                    line_y > center for line_y, _ in lines
                )
                self._wheel(1 if scrolling_up else -1)
                _, _, center_after, rows_after = self._folder_view()
                if center_after == center and rows_after == rows:
                    if selected and pattern.search(selected):
                        self._click_row(region, center)
                        return
                    raise LookupError(
                        f"Folder not found in Picasa folder list: {name} "
                        f"(list edge, selected row reads {selected!r})"
                    )
                continue
            if center == previous_center:
                stuck += 1
                if stuck >= 3:
                    raise LookupError(f"Folder list did not move: {name}")
                self._click_row(region, center)
            else:
                stuck = 0
            previous_center = center
            self._press_arrow(
                "down" if move > 0 else "up", min(abs(move), 25)
            )
        raise LookupError(f"Folder not found in Picasa folder list: {name}")

    def walk_folders(
        self,
        output_path: str | Path | None = None,
        top_name: str = TOP_FOLDER,
        bottom_name: str | None = None,
        max_folders: int = 1000,
        down_steps: int | None = None,
        wanted_names=None,
    ) -> list[str]:
        """Scroll to *top_name*, then walk down the folder list.

        The code scrolls to the top folder with ``goto_top_folder`` first.
        Then it presses Down one time per folder and reads each highlighted
        name with OCR.  It writes one name per line to *output_path* when an
        output path is given.  It stops in one of these ways:

        - at a row that starts with *bottom_name* when it is given (the walk
          continues to the bottom even when all *wanted_names* are found),
        - when every name in *wanted_names* has been seen and *bottom_name* is None,
        - after *down_steps* Down presses when it is given,
        - after *max_folders* rows.

        It returns the names in the order seen.  A trailing ' (n)' photo
        count is ignored in all names.
        """
        pyautogui = self._pyautogui()
        output = Path(output_path) if output_path is not None else None
        if output is not None:
            output.parent.mkdir(parents=True, exist_ok=True)
            output.write_text("", encoding="utf-8")

        self.goto_top_folder(top_name)

        wanted = list(wanted_names) if wanted_names is not None else None
        found_wanted: list[str] = []
        names: list[str] = []
        self.walked_names = names
        previous = None
        down_presses = 0
        for _ in range(max_folders):
            region, image, center = self._capture_folder_list()
            if center is None:
                fail_path = None
                if output is not None:
                    fail_path = output.with_suffix(".fail.png")
                    try:
                        image.save(fail_path)
                    except Exception:
                        fail_path = None
                previous_name = names[-1] if names else None
                raise LookupError(
                    "No selected row in Picasa folder list after "
                    f"{previous_name!r} (region {region}). "
                    f"Folder list image: {fail_path}"
                )
            name = self._read_selected_text(image, center)
            names.append(name)
            print(
                f"[walk_folders] {len(names)}: row y={center} {name!r}",
                flush=True,
            )
            if output is not None:
                output.write_text("\n".join(names) + "\n", encoding="utf-8")
            if wanted is not None:
                for target in wanted:
                    if target not in found_wanted and self._folder_matches(
                        name, target
                    ):
                        found_wanted.append(target)
                if len(found_wanted) == len(wanted) and bottom_name is None:
                    return names
            if bottom_name is not None and self._folder_matches(name, bottom_name):
                if wanted is not None:
                    missing = [t for t in wanted if t not in found_wanted]
                    if missing:
                        raise LookupError(
                            "Folder(s) not found before bottom folder "
                            f"{bottom_name!r}: {missing!r}"
                        )
                return names
            if down_steps is not None and down_presses >= down_steps:
                if wanted is not None:
                    missing = [t for t in wanted if t not in found_wanted]
                    if missing:
                        raise LookupError(
                            f"Folder(s) not found after {down_steps} steps: "
                            f"{missing!r}"
                        )
                return names
            view = image.tobytes()
            if previous is not None and view == previous:
                missing = [
                    t for t in (wanted or ([bottom_name] if bottom_name else []))
                    if t not in found_wanted
                ]
                raise LookupError(self._walk_error(
                    "Folder walk", missing, name, center, image, output
                ))
            previous = view
            self._press_arrow("down", 1)
            down_presses += 1
        if wanted is not None:
            missing = [t for t in wanted if t not in found_wanted]
            if missing:
                raise LookupError(
                    f"Folder(s) not found after {max_folders} rows: {missing!r}"
                )
            return names
        if bottom_name is not None:
            raise LookupError(
                f"Bottom folder not found after {max_folders} folders: {bottom_name!r}"
            )
        return names

    def _walk_error(
        self,
        end: str,
        wanted,
        name: str,
        center: int,
        image,
        output: Path | None,
    ) -> str:
        """Build the error text for a folder walk that stopped early."""
        fail_path = None
        if output is not None:
            fail_path = output.with_suffix(".fail.png")
            try:
                image.save(fail_path)
            except Exception:
                fail_path = None
        rows = self._read_folder_lines(image)
        visible = [(row[1], row[2]) for row in rows]
        return (
            f"{end} stopped before {wanted!r}. The selected row stopped "
            f"at {name!r} (row y={center}). Visible rows: {visible}. "
            f"Folder list image: {fail_path}"
        )

    def _confirm_save_dialog(self, timeout: float = 1.5) -> bool:
        """Click Save on Picasa's 'Save changes to disk?' dialog if it opens."""
        pyautogui = self._pyautogui()
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            for window in pyautogui.getWindowsWithTitle("Save"):
                if window.title.strip() != "Save":
                    continue
                try:
                    window.activate()
                except Exception:
                    pass
                self._wait()
                pyautogui.press("enter")
                self._wait()
                return True
            time.sleep(0.1)
        return False

    def save_current_folder(self) -> None:
        """Press Ctrl+S and confirm the Save dialog if it opens."""
        window = self._require_window()
        pyautogui = self._pyautogui()
        window.activate()
        self._wait()
        pyautogui.hotkey("ctrl", "s", interval=0.1)
        self._wait()
        self._confirm_save_dialog()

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

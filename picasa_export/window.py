"""Locate Picasa's window on screen."""

from __future__ import annotations

import ctypes
import time
from dataclasses import dataclass
from pathlib import Path

from .config import Rect

PICASA_PROCESS = "picasa3.exe"


class PicasaNotFound(RuntimeError):
    """Raised when no Picasa window can be attached to."""


class WindowResizeError(RuntimeError):
    """Raised when Picasa's window cannot be resized to the requested size."""


class WindowCloseError(RuntimeError):
    """Raised when Picasa does not exit after being asked to close."""


@dataclass
class PicasaWindow:
    """Thin wrapper around the top-level Picasa window."""

    handle: object

    @property
    def hwnd(self) -> int:
        return int(getattr(self.handle, "handle", 0) or 0)

    @property
    def title(self) -> str:
        try:
            return str(self.handle.window_text())
        except Exception:  # pragma: no cover - depends on live UI
            return "Picasa"

    def rect(self) -> Rect:
        box = self.handle.rectangle()
        return Rect(int(box.left), int(box.top), int(box.right), int(box.bottom))

    def _apply_size(self, width: int, height: int, left: int, top: int) -> None:
        """Ask Windows to make the window frame ``width`` x ``height`` pixels."""
        user32 = ctypes.windll.user32
        SWP_NOZORDER = 0x0004
        SWP_NOACTIVATE = 0x0010
        user32.SetWindowPos(
            self.hwnd, 0, int(left), int(top), int(width), int(height), SWP_NOZORDER | SWP_NOACTIVATE
        )

    def resize(self, width: int, height: int, timeout: float = 15.0) -> Rect:
        """Resize the window frame to exactly ``width`` x ``height`` screen pixels.

        ``assets/calibration.json`` was measured on a 1152x737 window, so the
        window has to match that size for its coordinates to be valid.  Windows
        may scale a resize between this process and the DPI-unaware Picasa
        process, so the request is corrected until the measured frame matches.
        """
        width, height = int(width), int(height)
        if width < 200 or height < 200:
            raise WindowResizeError(f"refusing to resize Picasa to {width}x{height}")

        try:
            if self.handle.is_maximized():
                self.handle.restore()
                time.sleep(0.2)
        except Exception:  # pragma: no cover - depends on live UI
            pass

        rect = self.rect()
        if (rect.width, rect.height) == (width, height):
            return rect

        requested = (width, height)
        deadline = time.monotonic() + timeout
        while True:
            self._apply_size(requested[0], requested[1], rect.left, rect.top)
            time.sleep(0.25)
            rect = self.rect()
            if abs(rect.width - width) <= 1 and abs(rect.height - height) <= 1:
                return rect
            if time.monotonic() >= deadline or rect.width <= 0 or rect.height <= 0:
                raise WindowResizeError(
                    f"could not resize Picasa to {width}x{height}; "
                    f"the window is {rect.width}x{rect.height}"
                )
            # A DPI-scaled window reports a different size than it was given.
            requested = (
                max(200, round(requested[0] * width / rect.width)),
                max(200, round(requested[1] * height / rect.height)),
            )

    def close(self, timeout: float = 15.0) -> None:
        """Ask Picasa to exit and wait for its process to end.

        The main window is sent a normal ``WM_CLOSE``, the same message the X
        button sends, so Picasa shuts down exactly as it would by hand.  The
        process is never killed: a run that ends while Picasa is still writing
        to the export folder would corrupt the copy.
        """
        pid = _process_id(self.handle)
        try:
            self.handle.close()
        except Exception as exc:
            raise WindowCloseError(
                f"could not ask Picasa to close: {type(exc).__name__}: {exc}"
            ) from exc

        deadline = time.monotonic() + timeout
        while _process_alive(pid) and time.monotonic() < deadline:
            time.sleep(0.25)
        if _process_alive(pid):
            raise WindowCloseError(f"Picasa did not exit within {timeout:.0f}s")

    def focus(self) -> None:
        """Bring Picasa to the foreground and verify Windows agreed.

        Picasa opens the export destination in Explorer after every export, so a
        plain ``set_focus`` can be ignored while another window owns the
        foreground; the result is checked instead of assumed.
        """
        hwnd = self.hwnd
        user32 = ctypes.windll.user32
        for _ in range(6):
            try:
                if self.handle.is_minimized():
                    self.handle.restore()
            except Exception:
                pass
            try:
                user32.BringWindowToTop(hwnd)
                user32.SetForegroundWindow(hwnd)
            except Exception:  # pragma: no cover - depends on live UI
                pass
            if user32.GetForegroundWindow() == hwnd:
                return
            try:
                self.handle.set_focus()
            except Exception:  # pragma: no cover - depends on live UI
                pass
            time.sleep(0.25)
        raise PicasaNotFound("could not bring the Picasa window to the foreground")

    def is_foreground(self) -> bool:
        return ctypes.windll.user32.GetForegroundWindow() == self.hwnd


def _desktop_windows() -> list:
    try:
        from pywinauto import Desktop
    except ImportError as exc:  # pragma: no cover - dependency hint
        raise PicasaNotFound(
            "pywinauto is required for window discovery; run `pip install -r requirements.txt`"
        ) from exc
    return list(Desktop(backend="uia").windows())


def _process_alive(pid: int) -> bool:
    """Whether a process is still running (``True`` when it cannot be checked)."""
    if not pid:
        return True
    kernel32 = ctypes.windll.kernel32
    SYNCHRONIZE = 0x00100000
    WAIT_OBJECT_0 = 0
    handle = kernel32.OpenProcess(SYNCHRONIZE, False, int(pid))
    if not handle:
        return False
    try:
        return kernel32.WaitForSingleObject(handle, 0) != WAIT_OBJECT_0
    finally:
        kernel32.CloseHandle(handle)


def _process_image_name(pid: int) -> str:
    """Lower-case executable name of a process (``""`` when it cannot be read)."""
    if not pid:
        return ""
    kernel32 = ctypes.windll.kernel32
    PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
    handle = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, int(pid))
    if not handle:
        return ""
    try:
        buffer = ctypes.create_unicode_buffer(1024)
        size = ctypes.c_uint32(len(buffer))
        if not kernel32.QueryFullProcessImageNameW(handle, 0, buffer, ctypes.byref(size)):
            return ""
        return Path(buffer.value).name.lower()
    finally:
        kernel32.CloseHandle(handle)


def _process_id(window) -> int:
    info = getattr(window, "element_info", None)
    try:
        return int(getattr(info, "process_id", 0) or 0)
    except (TypeError, ValueError):  # pragma: no cover - depends on live UI
        return 0


def _title(window) -> str:
    try:
        return str(window.window_text() or "")
    except Exception:  # pragma: no cover - transient windows
        return ""


def attach(
    title_contains: str = "picasa",
    process_name: str = PICASA_PROCESS,
) -> PicasaWindow:
    """Find the running Picasa 3 window.

    Windows are matched by owning process (``Picasa3.exe``), not by title: any
    window whose title merely mentions Picasa -- a terminal showing this
    project's prompt, an Explorer folder called ``Picasa`` -- would otherwise be
    resized and clicked by mistake.  The largest window of the process is the
    main one (dialogs are smaller).  A window whose title *starts with*
    ``title_contains`` is the fallback for builds with a different process name.
    """
    windows = _desktop_windows()
    wanted = process_name.lower()

    candidates = [
        window
        for window in windows
        if _title(window) and _process_image_name(_process_id(window)) == wanted
    ]
    if candidates:
        def area(window) -> int:
            try:
                box = window.rectangle()
                return max(0, box.right - box.left) * max(0, box.bottom - box.top)
            except Exception:  # pragma: no cover - transient windows
                return 0

        return PicasaWindow(max(candidates, key=area))

    needle = title_contains.lower()
    for window in windows:
        if _title(window).lower().startswith(needle):
            return PicasaWindow(window)

    raise PicasaNotFound(
        "Picasa window not found (no running "
        f"{process_name} process). Start Picasa 3 and run the export again, "
        "or use the tool without --no-launch so it starts Picasa for you."
    )

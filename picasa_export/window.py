"""Locate Picasa's window on screen."""

from __future__ import annotations

import ctypes
import time
from dataclasses import dataclass

from .config import Rect


class PicasaNotFound(RuntimeError):
    """Raised when no Picasa window can be attached to."""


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


def attach(title_contains: str = "picasa") -> PicasaWindow:
    """Find the running Picasa window (the README assumes Picasa is already open)."""
    try:
        from pywinauto import Desktop
    except ImportError as exc:  # pragma: no cover - dependency hint
        raise PicasaNotFound(
            "pywinauto is required for window discovery; run `pip install -r requirements.txt`"
        ) from exc

    needle = title_contains.lower()
    for window in Desktop(backend="uia").windows():
        try:
            if needle in window.window_text().lower():
                return PicasaWindow(window)
        except Exception:  # pragma: no cover - transient windows
            continue
    raise PicasaNotFound(
        "Picasa window not found. Start Picasa 3 and leave it open, then run the export again."
    )

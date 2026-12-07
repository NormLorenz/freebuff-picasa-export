"""Invoke Picasa's own menu commands through the Win32 menu API.

Picasa's photo area, folder tree and dialogs are owner-drawn and invisible to
Windows accessibility, but its *menu bar* is a real HMENU.  Using the menu
commands (``Edit > Select All``, ``Edit > Clear Selection``) is therefore much
more reliable than clicking custom-drawn controls, and needs no pixel
coordinates at all.
"""

from __future__ import annotations

import logging
import warnings

log = logging.getLogger(__name__)


class MenuError(RuntimeError):
    """Raised when a Picasa menu command cannot be found or invoked."""


def _normalise(text: str) -> str:
    """``C&lear Selection\\tCtrl+D`` -> ``Clear Selection``."""
    return text.replace("&", "").split("\t")[0].strip()


class PicasaMenu:
    """Thin wrapper over Picasa's menu bar."""

    def __init__(self, hwnd: int) -> None:
        self.hwnd = int(hwnd)
        self._window = None

    # ------------------------------------------------------------------ plumbing
    def _control(self):
        if self._window is None:
            from pywinauto import Application

            with warnings.catch_warnings():
                # pywinauto warns about driving a 32-bit app from 64-bit Python;
                # menu commands work fine, so the notice is only noise.
                warnings.simplefilter("ignore")
                application = Application(backend="win32").connect(handle=self.hwnd)
                self._window = application.top_window()
        return self._window

    def _find(self, top: str, item: str):
        menu = self._control().menu()
        for group in menu.items():
            if _normalise(group.text()) != top:
                continue
            for entry in group.sub_menu().items():
                if _normalise(entry.text()) == item:
                    return entry
        raise MenuError(f"Picasa menu item '{top} > {item}' was not found")

    # ------------------------------------------------------------------ public
    def is_available(self) -> bool:
        try:
            self._control().menu()
            return True
        except Exception:  # pragma: no cover - depends on live UI
            return False

    def is_enabled(self, top: str, item: str) -> bool:
        return bool(self._find(top, item).is_enabled())

    def invoke(self, top: str, item: str) -> None:
        entry = self._find(top, item)
        log.debug("invoking menu command %s > %s", top, item)
        entry.select()

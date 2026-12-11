from __future__ import annotations

import pytest

from picasa_export import window as window_module
from picasa_export.config import Rect
from picasa_export.window import PicasaNotFound, PicasaWindow, WindowCloseError, attach


class _Info:
    def __init__(self, pid: int) -> None:
        self.process_id = pid


class _Window:
    def __init__(self, title: str, pid: int, box: Rect) -> None:
        self.title = title
        self.element_info = _Info(pid)
        self.box = box
        self.close_requests = 0

    def window_text(self) -> str:
        return self.title

    def rectangle(self) -> Rect:
        return self.box

    def close(self) -> None:
        self.close_requests += 1


def _setup(monkeypatch, windows: list[_Window], processes: dict[int, str]) -> None:
    monkeypatch.setattr(window_module, "_desktop_windows", lambda: windows)
    monkeypatch.setattr(
        window_module, "_process_image_name", lambda pid: processes.get(pid, "")
    )


def test_attach_ignores_windows_that_only_mention_picasa(monkeypatch) -> None:
    terminal = _Window(
        "Freebuff: launch Picasa and resize it", 10, Rect(0, 0, 1200, 800)
    )
    picasa = _Window("2026_11_12", 20, Rect(100, 100, 700, 500))
    _setup(monkeypatch, [terminal, picasa], {10: "bash.exe", 20: "picasa3.exe"})
    assert attach().title == "2026_11_12"


def test_attach_prefers_the_largest_window_of_the_process(monkeypatch) -> None:
    dialog = _Window("Export to Folder", 20, Rect(200, 200, 500, 340))
    main = _Window("Picasa 3", 20, Rect(0, 0, 1152, 737))
    _setup(monkeypatch, [dialog, main], {20: "picasa3.exe"})
    assert attach().title == "Picasa 3"


def test_attach_falls_back_to_a_title_starting_with_picasa(monkeypatch) -> None:
    other = _Window("Picasa 3 Beta", 30, Rect(0, 0, 900, 600))
    terminal = _Window("notes about picasa", 10, Rect(0, 0, 900, 600))
    _setup(monkeypatch, [terminal, other], {10: "bash.exe", 30: "picasa-beta.exe"})
    assert attach().title == "Picasa 3 Beta"


def test_attach_reports_when_picasa_is_not_running(monkeypatch) -> None:
    terminal = _Window("notes about picasa", 10, Rect(0, 0, 900, 600))
    _setup(monkeypatch, [terminal], {10: "bash.exe"})
    with pytest.raises(PicasaNotFound, match="picasa3.exe"):
        attach()


def test_close_asks_picasa_to_exit_and_waits_for_the_process(monkeypatch) -> None:
    handle = _Window("Picasa 3", 20, Rect(0, 0, 1152, 737))
    monkeypatch.setattr(window_module, "_process_alive", lambda pid: False)
    PicasaWindow(handle).close()
    assert handle.close_requests == 1


def test_close_reports_when_picasa_keeps_running(monkeypatch) -> None:
    handle = _Window("Picasa 3", 20, Rect(0, 0, 1152, 737))
    monkeypatch.setattr(window_module, "_process_alive", lambda pid: True)
    ticks = iter([0.0, 100.0])
    monkeypatch.setattr(window_module.time, "monotonic", lambda: next(ticks))
    monkeypatch.setattr(window_module.time, "sleep", lambda _seconds: None)
    with pytest.raises(WindowCloseError, match="did not exit"):
        PicasaWindow(handle).close(timeout=5)
    assert handle.close_requests == 1

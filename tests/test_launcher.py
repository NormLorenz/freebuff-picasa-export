from __future__ import annotations

from pathlib import Path

import pytest

from picasa_export import launcher
from picasa_export.config import Rect
from picasa_export.window import PicasaNotFound, PicasaWindow, WindowResizeError


class _Handle:
    """Stand-in for pywinauto's window handle whose frame follows ``_apply_size``."""

    def __init__(self, box: Rect, scale: float = 1.0) -> None:
        self.box = box
        self.scale = scale
        self.maximized = False
        self.requests: list[tuple[int, int]] = []

    def rectangle(self) -> Rect:
        return self.box

    def is_maximized(self) -> bool:
        return self.maximized

    def restore(self) -> None:
        self.maximized = False


def _window(handle: _Handle, monkeypatch) -> PicasaWindow:
    window = PicasaWindow(handle)

    def apply_size(width: int, height: int, left: int, top: int) -> None:
        handle.requests.append((width, height))
        handle.box = Rect(
            left, top, left + round(width * handle.scale), top + round(height * handle.scale)
        )

    window._apply_size = apply_size  # type: ignore[method-assign]
    monkeypatch.setattr("picasa_export.window.time.sleep", lambda _seconds: None)
    return window


def test_resize_matches_the_reference_size(monkeypatch) -> None:
    handle = _Handle(Rect(100, 50, 900, 650))
    window = _window(handle, monkeypatch)
    rect = window.resize(1152, 737)
    assert (rect.width, rect.height) == (1152, 737)
    assert handle.requests == [(1152, 737)]


def test_resize_skips_a_window_that_already_has_the_right_size(monkeypatch) -> None:
    handle = _Handle(Rect(0, 0, 1152, 737))
    window = _window(handle, monkeypatch)
    window.resize(1152, 737)
    assert handle.requests == []


def test_resize_compensates_for_dpi_virtualisation(monkeypatch) -> None:
    # Windows turns a 1152 px request into 1440 physical pixels; the correction
    # has to shrink the request until the measured frame is 1152 px wide.
    handle = _Handle(Rect(0, 0, 800, 600), scale=1.25)
    window = _window(handle, monkeypatch)
    rect = window.resize(1152, 737)
    # DPI rounding can leave a 1 px difference, which resize() accepts.
    assert abs(rect.width - 1152) <= 1
    assert abs(rect.height - 737) <= 1
    assert len(handle.requests) >= 2


def test_resize_gives_up_and_reports_the_live_size(monkeypatch) -> None:
    handle = _Handle(Rect(0, 0, 800, 600), scale=2.0)
    window = _window(handle, monkeypatch)
    monkeypatch.setattr("picasa_export.window.time.monotonic", lambda: 0.0)
    with pytest.raises(WindowResizeError, match="could not resize"):
        window.resize(1152, 737, timeout=0)


def test_resize_refuses_absurd_sizes(monkeypatch) -> None:
    window = _window(_Handle(Rect(0, 0, 800, 600)), monkeypatch)
    with pytest.raises(WindowResizeError, match="refusing"):
        window.resize(10, 10)


def test_find_executable_uses_an_explicit_path(tmp_path: Path) -> None:
    executable = tmp_path / "Picasa3.exe"
    executable.write_bytes(b"MZ")
    assert launcher.find_executable(executable) == executable


def test_find_executable_rejects_a_missing_explicit_path(tmp_path: Path) -> None:
    with pytest.raises(PicasaNotFound, match="not found"):
        launcher.find_executable(tmp_path / "nope.exe")


def test_find_executable_searches_the_candidates(monkeypatch, tmp_path: Path) -> None:
    executable = tmp_path / "Picasa3.exe"
    executable.write_bytes(b"MZ")
    monkeypatch.setattr(
        launcher, "candidate_executables", lambda: [tmp_path / "missing.exe", executable]
    )
    assert launcher.find_executable() == executable


def test_find_executable_lists_what_it_searched(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setattr(launcher, "candidate_executables", lambda: [tmp_path / "missing.exe"])
    with pytest.raises(PicasaNotFound, match="missing.exe"):
        launcher.find_executable()


def test_ensure_window_reuses_a_running_picasa(monkeypatch) -> None:
    window = object()
    monkeypatch.setattr(launcher, "attach", lambda title_contains="picasa": window)

    def unexpected(*_args, **_kwargs):
        raise AssertionError("a running Picasa must not be launched again")

    monkeypatch.setattr(launcher, "start", unexpected)
    assert launcher.ensure_window(launch=True) is window


def test_ensure_window_launches_picasa_when_none_is_running(monkeypatch, tmp_path: Path) -> None:
    executable = tmp_path / "Picasa3.exe"
    executable.write_bytes(b"MZ")
    state = {"attached": False, "started": None}

    def attach(title_contains="picasa"):
        if not state["attached"]:
            raise PicasaNotFound("no window yet")
        return "window"

    def start(path, **_kwargs):
        state["attached"] = True
        state["started"] = Path(path)
        return "window"

    monkeypatch.setattr(launcher, "attach", attach)
    monkeypatch.setattr(launcher, "start", start)
    assert launcher.ensure_window(launch=True, executable=executable) == "window"
    assert state["started"] == executable


def test_ensure_window_without_launch_only_attaches(monkeypatch) -> None:
    def attach(title_contains="picasa"):
        raise PicasaNotFound("no window")

    monkeypatch.setattr(launcher, "attach", attach)
    with pytest.raises(PicasaNotFound):
        launcher.ensure_window(launch=False)


def test_start_waits_until_the_window_appears(monkeypatch, tmp_path: Path) -> None:
    executable = tmp_path / "Picasa3.exe"
    executable.write_bytes(b"MZ")
    attempts = {"count": 0}

    def attach(title_contains="picasa"):
        attempts["count"] += 1
        if attempts["count"] < 3:
            raise PicasaNotFound("not yet")
        return "window"

    monkeypatch.setattr(launcher, "attach", attach)
    monkeypatch.setattr(launcher.subprocess, "Popen", lambda *_args, **_kwargs: None)
    monkeypatch.setattr(launcher.time, "sleep", lambda _seconds: None)
    assert launcher.start(executable, timeout=5) == "window"
    assert attempts["count"] == 3


def test_start_times_out_when_no_window_appears(monkeypatch, tmp_path: Path) -> None:
    executable = tmp_path / "Picasa3.exe"
    executable.write_bytes(b"MZ")

    def attach(title_contains="picasa"):
        raise PicasaNotFound("not yet")

    monkeypatch.setattr(launcher, "attach", attach)
    monkeypatch.setattr(launcher.subprocess, "Popen", lambda *_args, **_kwargs: None)
    monkeypatch.setattr(launcher.time, "sleep", lambda _seconds: None)
    with pytest.raises(PicasaNotFound, match="no window appeared"):
        launcher.start(executable, timeout=0)

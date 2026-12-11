"""Start Picasa 3 when it is not already open.

The export automation used to assume Picasa was launched by hand.  It now starts
Picasa itself (``Picasa3.exe``) and waits for its main window, so a run needs no
manual preparation.
"""

from __future__ import annotations

import logging
import os
import subprocess
import time
from pathlib import Path

from .window import PicasaNotFound, PicasaWindow, attach

log = logging.getLogger(__name__)

EXECUTABLE_NAME = "Picasa3.exe"
START_TIMEOUT = 60.0


def _registry_install_dirs() -> list[Path]:
    """Install directories recorded by Picasa's own installer."""
    try:
        import winreg
    except ImportError:  # pragma: no cover - Windows only
        return []

    keys = (
        (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Google\Picasa\Picasa3", "InstallDir"),
        (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Google\Picasa\Picasa3", "InstallDir"),
        (winreg.HKEY_CURRENT_USER, r"Software\Google\Picasa\Picasa3", "InstallDir"),
    )
    directories: list[Path] = []
    for root, key_path, value_name in keys:
        try:
            with winreg.OpenKey(root, key_path) as key:
                install_dir, _ = winreg.QueryValueEx(key, value_name)
        except OSError:
            continue
        if install_dir:
            directories.append(Path(str(install_dir)))
    return directories


def candidate_executables() -> list[Path]:
    """Every place a Picasa 3 install is looked for, in priority order."""
    candidates: list[Path] = []
    override = os.environ.get("PICASA_EXE")
    if override:
        candidates.append(Path(override).expanduser())
    for directory in _registry_install_dirs():
        candidates.append(directory / EXECUTABLE_NAME)
    for variable in ("PROGRAMFILES(X86)", "PROGRAMFILES", "PROGRAMW6432"):
        base = os.environ.get(variable)
        if base:
            candidates.append(Path(base) / "Google" / "Picasa3" / EXECUTABLE_NAME)
    candidates.append(Path("C:/Program Files (x86)/Google/Picasa3") / EXECUTABLE_NAME)
    return candidates


def find_executable(explicit: Path | str | None = None) -> Path:
    """Locate ``Picasa3.exe`` (``--picasa-exe``, ``PICASA_EXE``, registry, defaults)."""
    if explicit is not None:
        path = Path(explicit).expanduser()
        if path.is_file():
            return path
        raise PicasaNotFound(f"Picasa executable not found: {path}")

    candidates = candidate_executables()
    for candidate in candidates:
        if candidate.is_file():
            return candidate

    searched = "\n  ".join(str(path) for path in candidates)
    raise PicasaNotFound(
        "Picasa 3 was not found in a standard install location. Searched:\n  "
        f"{searched}\nPass --picasa-exe <path to {EXECUTABLE_NAME}> or set PICASA_EXE."
    )


def start(
    executable: Path,
    timeout: float = START_TIMEOUT,
    poll: float = 1.0,
    title_contains: str = "picasa",
) -> PicasaWindow:
    """Launch Picasa and wait until its main window can be attached to."""
    executable = Path(executable)
    if not executable.is_file():
        raise PicasaNotFound(f"Picasa executable not found: {executable}")

    log.info("launching Picasa: %s", executable)
    subprocess.Popen([str(executable)], cwd=str(executable.parent))

    deadline = time.monotonic() + timeout
    while True:
        try:
            window = attach(title_contains)
            log.info("Picasa window is ready after launch")
            return window
        except PicasaNotFound:
            if time.monotonic() >= deadline:
                raise PicasaNotFound(
                    f"Picasa was started from {executable} but no window appeared "
                    f"within {timeout:.0f}s"
                )
            time.sleep(poll)


def ensure_window(
    *,
    launch: bool = True,
    executable: Path | str | None = None,
    timeout: float = START_TIMEOUT,
    title_contains: str = "picasa",
) -> PicasaWindow:
    """Attach to Picasa, starting it first when it is not running."""
    try:
        window = attach(title_contains)
        log.info("attached to the running Picasa window")
        return window
    except PicasaNotFound:
        if not launch:
            raise

    return start(
        find_executable(executable),
        timeout=timeout,
        title_contains=title_contains,
    )

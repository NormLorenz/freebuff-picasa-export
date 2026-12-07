"""Export loop: one folder at a time, with per-folder results and errors."""

from __future__ import annotations

import logging
import time
from pathlib import Path
from typing import Protocol

from .report import FileRecord, FolderResult, RunReport

log = logging.getLogger(__name__)


class PicasaActions(Protocol):
    """The GUI operations the runner needs (implemented by ``PicasaApp``)."""

    def select_all_pictures(self) -> None: ...

    def open_export_dialog(self) -> None: ...

    def confirm_export(self) -> None: ...

    def clear_selection(self) -> None: ...

    def clear_tray(self) -> None: ...

    def focus(self) -> None: ...

    def wait_until_idle(self) -> bool: ...


class FolderCursor(Protocol):
    @property
    def current_row_y(self) -> int | None: ...

    @property
    def label(self) -> str: ...

    def start(self) -> None: ...

    def advance(self) -> bool: ...


MEDIA_SUFFIXES = {
    ".jpg",
    ".jpeg",
    ".png",
    ".gif",
    ".bmp",
    ".tif",
    ".tiff",
    ".heic",
    ".webp",
    ".avi",
    ".mp4",
    ".m4v",
    ".mov",
    ".mpg",
    ".mpeg",
    ".wmv",
    ".3gp",
}


class DestinationWatcher:
    """Finds the photos and videos Picasa writes into the export folder.

    Picasa drops a ``.picasa.ini`` sidecar next to the exported photos; only
    media files are reported as exported photographs.
    """

    def __init__(self, root: Path, poll_seconds: float = 1.0, stable_seconds: float = 3.0) -> None:
        self.root = Path(root)
        self.poll_seconds = poll_seconds
        self.stable_seconds = stable_seconds

    def snapshot(self) -> dict[Path, tuple[int, float]]:
        state: dict[Path, tuple[int, float]] = {}
        if not self.root.exists():
            return state
        for path in self.root.rglob("*"):
            try:
                if not path.is_file() or path.suffix.lower() not in MEDIA_SUFFIXES:
                    continue
                stat = path.stat()
                state[path] = (stat.st_size, stat.st_mtime)
            except OSError:
                continue
        return state

    def changes_since(self, previous: dict[Path, tuple[int, float]]) -> list[FileRecord]:
        current = self.snapshot()
        records = []
        for path, (size, modified) in current.items():
            if previous.get(path) != (size, modified):
                records.append(
                    FileRecord(
                        path=path,
                        relative=path.relative_to(self.root),
                        size=size,
                        modified=modified,
                    )
                )
        return sorted(records, key=lambda record: str(record.relative))

    def wait_for_exports(
        self,
        previous: dict[Path, tuple[int, float]],
        timeout: float,
    ) -> list[FileRecord]:
        """Wait until the export folder stops growing, then return the changes."""
        deadline = time.monotonic() + timeout
        last_state: tuple[int, int] | None = None
        stable_since: float | None = None
        records: list[FileRecord] = []

        while time.monotonic() < deadline:
            records = self.changes_since(previous)
            if records:
                state = (len(records), sum(record.size for record in records))
                if state != last_state:
                    last_state = state
                    stable_since = time.monotonic()
                elif stable_since is not None and time.monotonic() - stable_since >= self.stable_seconds:
                    break
            time.sleep(self.poll_seconds)

        # Re-read once more so files Picasa renamed or removed while finishing
        # (temporary names, in-progress copies) are not reported.
        return self.changes_since(previous)


def folder_name_from(records: list[FileRecord]) -> str:
    """Name the exported folder from the files Picasa wrote (``<root>/<folder>/...``)."""
    if not records:
        return ""
    tops = {record.relative.parts[0] for record in records if len(record.relative.parts) > 1}
    if len(tops) == 1:
        return tops.pop()
    parent = records[0].relative.parent
    return "" if str(parent) == "." else parent.name


class ExportRunner:
    """README main loop: select all -> export -> clear -> next folder."""

    def __init__(
        self,
        app: PicasaActions,
        walker: FolderCursor,
        watcher: DestinationWatcher,
        limit: int,
        export_timeout: float = 600.0,
    ) -> None:
        self.app = app
        self.walker = walker
        self.watcher = watcher
        self.limit = limit
        self.export_timeout = export_timeout

    def run(self) -> RunReport:
        report = RunReport(export_root=self.watcher.root)
        self.walker.start()

        for index in range(1, self.limit + 1):
            result = self._process_folder(index)
            report.folders.append(result)
            log.info(
                "folder %d/%d [%s] %s: %d file(s) in %.1fs",
                index,
                self.limit,
                result.folder or result.label,
                result.status,
                len(result.files),
                result.duration,
            )

            if index >= self.limit:
                break
            if not self.walker.advance():
                report.notes.append(f"folder tree ended after {index} folder(s)")
                log.warning("folder tree ended after %d folder(s)", index)
                break

        report.finish()
        return report

    # ------------------------------------------------------------------ helpers
    def _process_folder(self, index: int) -> FolderResult:
        row_y = self.walker.current_row_y
        label = self.walker.label
        started = time.monotonic()
        before = self.watcher.snapshot()

        if row_y is None:
            return FolderResult(
                index=index,
                folder="",
                row_y=None,
                status="error",
                files=[],
                duration=0.0,
                error="no folder is selected in the tree",
                label=label,
            )

        try:
            self.app.select_all_pictures()
            self.app.open_export_dialog()
            self.app.confirm_export()
            files = self.watcher.wait_for_exports(before, self.export_timeout)
            status = "ok" if files else "empty"
            error = None if files else "Picasa exported no files for this folder"
        except Exception as exc:  # fail soft: one bad folder must not stop the run
            log.exception("folder %d (%s) failed", index, label)
            files = []
            status = "error"
            error = f"{type(exc).__name__}: {exc}"
        finally:
            self._cleanup()

        return FolderResult(
            index=index,
            folder=folder_name_from(files),
            row_y=row_y,
            status=status,
            files=files,
            duration=time.monotonic() - started,
            error=error,
            label=label,
        )

    def _cleanup(self) -> None:
        """Steps 3 of the README plus making Picasa the active window again."""
        try:
            # Picasa ignores input while it is still finishing the export.
            self.app.wait_until_idle()
            self.app.clear_selection()
            self.app.clear_tray()
        except Exception:  # pragma: no cover - best effort cleanup
            log.warning("could not clear the selection/tray", exc_info=True)
        try:
            self.app.focus()
        except Exception:  # pragma: no cover - best effort cleanup
            log.warning("could not refocus Picasa", exc_info=True)

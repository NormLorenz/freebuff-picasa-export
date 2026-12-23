"""SQLite database that tracks photo captions between runs."""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path


@dataclass
class CaptionRecord:
    path: str
    folder: str
    filename: str
    desired_caption: str | None
    rendered_caption: str | None
    band_height: int
    updated_at: str


class CaptionDatabase:
    """Store the wanted caption and the caption drawn on each photo."""

    def __init__(self, path: str | Path):
        self.path = Path(path)
        if self.path.parent != Path(""):
            self.path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(str(self.path))
        self._conn.row_factory = sqlite3.Row
        self._conn.execute(
            """
            CREATE TABLE IF NOT EXISTS photos (
                path TEXT PRIMARY KEY,
                folder TEXT NOT NULL DEFAULT '',
                filename TEXT NOT NULL DEFAULT '',
                desired_caption TEXT,
                rendered_caption TEXT,
                band_height INTEGER NOT NULL DEFAULT 0,
                updated_at TEXT NOT NULL
            )
            """
        )
        self._conn.commit()

    def close(self) -> None:
        self._conn.close()

    def __enter__(self) -> "CaptionDatabase":
        return self

    def __exit__(self, *exc_info) -> None:
        self.close()

    @staticmethod
    def _now() -> str:
        return datetime.now().isoformat(timespec="seconds")

    def _row_to_record(self, row: sqlite3.Row) -> CaptionRecord:
        return CaptionRecord(
            path=row["path"],
            folder=row["folder"],
            filename=row["filename"],
            desired_caption=row["desired_caption"],
            rendered_caption=row["rendered_caption"],
            band_height=row["band_height"],
            updated_at=row["updated_at"],
        )

    def get(self, key: str) -> CaptionRecord | None:
        row = self._conn.execute(
            "SELECT * FROM photos WHERE path = ?", (key,)
        ).fetchone()
        return self._row_to_record(row) if row else None

    def all_records(self) -> list[CaptionRecord]:
        rows = self._conn.execute("SELECT * FROM photos ORDER BY path").fetchall()
        return [self._row_to_record(row) for row in rows]

    def set_desired(
        self,
        key: str,
        caption: str | None,
        folder: str | None = None,
        filename: str | None = None,
    ) -> None:
        record = self.get(key)
        if record is None:
            folder = folder if folder is not None else (key.rsplit("/", 1)[0] if "/" in key else "")
            filename = filename if filename is not None else key.rsplit("/", 1)[-1]
            self._conn.execute(
                """
                INSERT INTO photos (path, folder, filename, desired_caption,
                                    rendered_caption, band_height, updated_at)
                VALUES (?, ?, ?, ?, NULL, 0, ?)
                """,
                (key, folder, filename, caption, self._now()),
            )
        else:
            self._conn.execute(
                "UPDATE photos SET desired_caption = ?, updated_at = ? WHERE path = ?",
                (caption, self._now(), key),
            )
        self._conn.commit()

    def update_rendered(
        self, key: str, rendered_caption: str | None, band_height: int
    ) -> None:
        self._conn.execute(
            """
            UPDATE photos
            SET rendered_caption = ?, band_height = ?, updated_at = ?
            WHERE path = ?
            """,
            (rendered_caption, int(band_height), self._now(), key),
        )
        self._conn.commit()

    def delete_record(self, key: str) -> None:
        self._conn.execute("DELETE FROM photos WHERE path = ?", (key,))
        self._conn.commit()

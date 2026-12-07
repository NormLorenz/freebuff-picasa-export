from __future__ import annotations

import pytest

from picasa_export.walker import TreeWalker, WalkerError

from .helpers import FakeTreeApp


def test_start_selects_the_first_folder_row_at_or_below_the_hint() -> None:
    app = FakeTreeApp(rows=(140, 160, 180, 200), folder_rows={140, 160, 180, 200})
    walker = TreeWalker(app, settle_seconds=0)
    walker.start(start_row_y=160)
    assert walker.current_row_y == 160
    assert app.focused is True


def test_advance_skips_group_header_rows() -> None:
    # 140 and 180 are folders, 160 is a "2025" style group header.
    app = FakeTreeApp(rows=(140, 160, 180), folder_rows={140, 180})
    walker = TreeWalker(app, settle_seconds=0)
    walker.start(start_row_y=140)
    assert walker.advance() is True
    assert walker.current_row_y == 180


def test_advance_stops_at_the_end_of_the_tree() -> None:
    app = FakeTreeApp(rows=(140, 160), folder_rows={140, 160})
    walker = TreeWalker(app, settle_seconds=0)
    walker.start(start_row_y=140)
    assert walker.advance() is True
    assert walker.advance() is False


def test_advance_requires_start() -> None:
    app = FakeTreeApp(rows=(140,), folder_rows={140})
    with pytest.raises(WalkerError):
        TreeWalker(app, settle_seconds=0).advance()


def test_start_fails_clearly_when_no_folders_are_visible() -> None:
    app = FakeTreeApp(rows=(140,), folder_rows=set())
    with pytest.raises(WalkerError, match="no photo folders"):
        TreeWalker(app, settle_seconds=0).start()

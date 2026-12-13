"""The daily copies of the state database: their names, pruning and timing."""

import logging
import os
import sqlite3
from contextlib import closing
from datetime import date, datetime, time, timedelta
from pathlib import Path

import pytest

from archiwista.auth import LOCAL_OWNER
from archiwista.state import StateStore
from archiwista.state.backup import (
    StateBackups,
    copy_day,
    copy_name,
    newest_copy,
    next_daily,
    prune_copies,
)


@pytest.fixture
def state_file(tmp_path: Path) -> Path:
    """Return a state database with one account."""
    path = tmp_path / "data" / "state.sqlite"
    StateStore(path).add_user("anna", name="Anna", actor=LOCAL_OWNER)
    return path


def test_backup_copy_day_reads_only_the_servers_own_names() -> None:
    """``state-YYYY-MM-DD.sqlite`` with a real date; anything else is not ours."""
    assert copy_name(date(2026, 12, 13)) == "state-2026-12-13.sqlite"
    assert copy_day(Path("state-2026-12-13.sqlite")) == date(2026, 12, 13)
    assert copy_day(Path("archiwista-state-2026-12-12.sqlite")) is None
    assert copy_day(Path("state-2026-13-45.sqlite")) is None
    assert copy_day(Path("state-2026-12-13.sqlite.partial")) is None
    assert copy_day(Path(".state-2026-12-13.sqlite.1a2b.partial")) is None


def test_backup_prune_copies_keeps_thirty_days_and_every_other_file(
    tmp_path: Path,
) -> None:
    """Copies dated more than 30 days before go; foreign files always stay."""
    # Arrange
    today = date(2026, 12, 13)
    names = [copy_name(today - timedelta(days=days)) for days in (31, 30, 1, 0)] + [
        "archiwista-state-2026-12-12.sqlite",
        "state-2026-13-45.sqlite",
        "notes.txt",
    ]
    for name in names:
        (tmp_path / name).write_bytes(b"")

    # Act
    deleted = prune_copies(tmp_path, today)

    # Assert
    assert deleted == [tmp_path / "state-2026-11-12.sqlite"]
    assert sorted(path.name for path in tmp_path.iterdir()) == sorted(names[1:])


def test_backup_next_daily_is_the_next_half_past_four_local_time() -> None:
    """Before 04:30 the same day's, from 04:30 on the next day's."""
    day = date(2027, 1, 15)

    def local(moment: time, on: date = day) -> datetime:
        return datetime.combine(on, moment).astimezone()

    assert next_daily(local(time(4, 29))) == local(time(4, 30))
    assert next_daily(local(time(4, 30))) == local(time(4, 30), day + timedelta(1))
    assert next_daily(local(time(23, 0))) == local(time(4, 30), day + timedelta(1))


def test_backup_newest_copy_is_the_one_written_last(tmp_path: Path) -> None:
    """The newest is the latest modification time among the server's copies."""
    # Arrange
    older = tmp_path / "state-2026-12-12.sqlite"
    newer = tmp_path / "state-2026-12-01.sqlite"
    for path, age in ((older, 7200), (newer, 60)):
        path.write_bytes(b"x")
        moment = datetime.now().timestamp() - age
        os.utime(path, (moment, moment))
    (tmp_path / "archiwista-state-2026-12-13.sqlite").write_bytes(b"y")

    # Act
    newest = newest_copy(tmp_path)

    # Assert
    assert newest is not None
    assert newest.path == newer
    assert newest_copy(tmp_path / "missing") is None


def test_backup_state_backups_tick_copies_at_start_only_when_stale(
    tmp_path: Path, state_file: Path
) -> None:
    """At the start: a copy without one newer than 24 hours, none with one."""
    # Arrange
    folder = tmp_path / "backup"
    now = datetime.now().astimezone()

    # Act
    first = StateBackups(state_file, folder).tick(now)
    second = StateBackups(state_file, folder).tick(now + timedelta(hours=23))
    third = StateBackups(state_file, folder).tick(now + timedelta(hours=25))

    # Assert
    assert first == folder / copy_name(now.date())
    assert second is None
    assert third == folder / copy_name((now + timedelta(hours=25)).date())
    with closing(sqlite3.connect(first)) as copy:
        assert copy.execute("SELECT id FROM users").fetchall() == [("anna",)]


def test_backup_state_backups_tick_copies_once_after_half_past_four(
    tmp_path: Path, state_file: Path
) -> None:
    """A running server copies at the first tick after 04:30, then waits a day."""
    # Arrange
    folder = tmp_path / "backup"
    start = datetime.combine(date(2027, 1, 15), time(12, 0)).astimezone()
    backups = StateBackups(state_file, folder)
    backups.tick(start)
    early = datetime.combine(date(2027, 1, 16), time(4, 29)).astimezone()
    due = datetime.combine(date(2027, 1, 16), time(4, 31)).astimezone()

    # Act
    later = due + timedelta(hours=1)
    ticks = [backups.tick(moment) for moment in (early, due, later)]

    # Assert
    assert ticks == [None, folder / "state-2027-01-16.sqlite", None]


def test_backup_state_backups_tick_logs_a_failed_copy_and_goes_on(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """Without a database to copy: an error record, no copy, no retry until 04:30."""
    # Arrange
    folder = tmp_path / "backup"
    backups = StateBackups(tmp_path / "absent.sqlite", folder)
    now = datetime.now().astimezone()

    # Act
    with caplog.at_level(logging.ERROR, logger="archiwista.state.backup"):
        first = backups.tick(now)
        again = backups.tick(now + timedelta(minutes=1))

    # Assert
    assert (first, again) == (None, None)
    (record,) = caplog.records
    assert record.levelno == logging.ERROR
    assert "state_missing" in record.getMessage()
    assert list(folder.iterdir()) == []

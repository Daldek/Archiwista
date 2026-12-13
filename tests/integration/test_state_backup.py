"""The server's daily copy of the state database and ``archiwista state backup``."""

import os
import sqlite3
import stat
import time
from contextlib import closing
from datetime import date, timedelta
from pathlib import Path

import pytest

from archiwista.auth import LOCAL_OWNER
from archiwista.cli import main
from archiwista.config import AppPaths
from archiwista.state import StateStore
from archiwista.state.backup import copy_name
from tests.fixtures.cli_errors import refusal
from tests.fixtures.local_server import local_paths, serving

DAY_S = 24 * 3600


def with_account(paths: AppPaths) -> None:
    """Give the state database one account, the content a copy must keep."""
    StateStore(paths.state_file).add_user("anna", name="Anna", actor=LOCAL_OWNER)


def assert_copy(path: Path) -> None:
    """Check that a copy is the owner's alone, passes its check, holds the account."""
    if os.name == "posix":
        assert stat.S_IMODE(path.stat().st_mode) == 0o600
    with closing(sqlite3.connect(path)) as copy:
        assert copy.execute("PRAGMA quick_check").fetchall() == [("ok",)]
        assert copy.execute("PRAGMA journal_mode").fetchone() == ("delete",)
        assert copy.execute("SELECT id FROM users").fetchall() == [("anna",)]


def aged(path: Path, days: int) -> Path:
    """Write ``path`` as if ``days`` old; return it."""
    path.write_bytes(b"")
    moment = time.time() - days * DAY_S
    os.utime(path, (moment, moment))
    return path


def test_state_backup_server_copies_the_state_at_its_start(tmp_path: Path) -> None:
    """No copy newer than 24 hours: one at the start, then 30 days of its own kept."""
    # Arrange
    paths = local_paths(tmp_path)
    with_account(paths)
    today = date.today()
    paths.backup_dir.mkdir(parents=True)
    expired = aged(paths.backup_dir / copy_name(today - timedelta(31)), 31)
    kept = aged(paths.backup_dir / copy_name(today - timedelta(30)), 30)
    archived = aged(paths.backup_dir / "archiwista-state-2026-12-12.sqlite", 40)
    written = paths.backup_dir / copy_name(today)

    # Act
    with serving(paths):
        deadline = time.monotonic() + 30
        while expired.exists() and time.monotonic() < deadline:
            time.sleep(0.1)

    # Assert
    assert_copy(written)
    assert not expired.exists()
    assert kept.exists()
    assert archived.exists()
    assert not list(paths.backup_dir.glob(".*"))


def test_state_backup_command_writes_a_copy_at_once(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """``state backup``: today's copy in the folder of copies, or ``--output``."""
    # Arrange
    paths = local_paths(tmp_path)
    with_account(paths)
    chosen = tmp_path / "before-upgrade.sqlite"

    # Act
    daily = main(["state", "backup"], paths=paths)
    daily_output = capsys.readouterr()
    output = main(["state", "backup", "--output", str(chosen)], paths=paths)
    chosen_output = capsys.readouterr()

    # Assert
    written = paths.backup_dir / copy_name(date.today())
    assert (daily, output) == (0, 0)
    assert_copy(written)
    assert_copy(chosen)
    assert daily_output.out == ""
    assert daily_output.err == (
        f"Zapisano kopię bazy stanu: {written} (tryb 0600). Zawiera skróty haseł:"
        " trzymaj ją w tajemnicy.\n"
    )
    assert str(chosen) in chosen_output.err


def test_state_backup_command_refuses_without_a_state_database(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Nothing to copy is ``not_found``; no database and no copy appear."""
    # Arrange
    paths = local_paths(tmp_path)

    # Act
    status = main(["state", "backup"], paths=paths)
    out, err = capsys.readouterr()

    # Assert
    document = refusal(out, err, status)
    assert (document["code"], document["details"]["reason"]) == (
        "not_found",
        "state_missing",
    )
    assert not paths.state_file.exists()
    assert not list(paths.backup_dir.glob("*"))

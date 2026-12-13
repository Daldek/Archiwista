"""Daily copies of the state database (A-ADR-067).

The state database cannot be rebuilt (A-ADR-029), so the server copies it into
``AppPaths.backup_dir`` (``<data_dir>/backup/archiwista`` of the deployment,
Nogat DEV-18.7) as ``state-YYYY-MM-DD.sqlite``, named by the local date: at its
start when the newest copy is more than 24 hours old, and every day at 04:30
local time (``StateBackups``, which the scan scheduler's tick runs beside its
pruning). ``write_copy`` uses SQLite's online backup API into a temporary file
of mode ``0600`` beside the target (the copy holds the password hashes),
checks the copy with ``PRAGMA quick_check``, flushes it and renames it into
place, a single file in the rollback journal mode. After each copy the server
deletes its own copies dated more than 30 days before (``prune_copies``): only
names of the pattern ``state-????-??-??.sqlite`` with a real date, so any other
file of the folder (``archiwista-state-2026-12-12.sqlite``, an old instance's
archived state, for one) stays. A copy that fails is an error record of the
server's log (``nogat-log/1``) and the server goes on; ``archiwista doctor``
warns when the newest copy grows old (``newest_copy``), and ``archiwista state
backup`` writes one at once.
"""

import logging
import os
import re
import secrets
import sqlite3
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from pathlib import Path

from archiwista.errors import StateError
from archiwista.messages import message
from archiwista.paths import private_directory
from archiwista.state.schema import connect

logger = logging.getLogger(__name__)

# Local time of the daily copy.
DAILY_AT = time(4, 30)
# At its start the server copies when the newest copy is older than this.
STALE_AFTER = timedelta(hours=24)
# Days the server keeps its copies, by the date in their names.
KEEP_DAYS = 30
# A copy holds the password hashes: its owner alone reads it.
COPY_MODE = 0o600
_COPY_NAME = re.compile(r"state-(\d{4}-\d{2}-\d{2})\.sqlite")
_TEMPORARY_SUFFIX = ".partial"


@dataclass(frozen=True, slots=True)
class StateCopy:
    """One copy of the state database the server wrote.

    Parameters
    ----------
    path : Path
        The file, ``state-YYYY-MM-DD.sqlite``.
    written_at : datetime
        When it was written (its modification time, aware).
    size : int
        Its bytes.
    """

    path: Path
    written_at: datetime
    size: int


def copy_name(day: date) -> str:
    """Return the name of the copy of ``day``: ``state-YYYY-MM-DD.sqlite``."""
    return f"state-{day.isoformat()}.sqlite"


def copy_day(path: Path) -> date | None:
    """Return the date in the name of one of the server's copies, else ``None``."""
    match = _COPY_NAME.fullmatch(path.name)
    if match is None:
        return None
    try:
        return date.fromisoformat(match[1])
    except ValueError:  # state-2026-13-45.sqlite is somebody else's
        return None


def own_copies(directory: Path) -> list[Path]:
    """Return the server's copies in ``directory``, the oldest date first.

    A missing or unreadable directory holds none.
    """
    try:
        entries = list(directory.iterdir())
    except OSError:
        return []
    dated = [
        (day, path)
        for path in entries
        if (day := copy_day(path)) is not None and path.is_file()
    ]
    return [path for _day, path in sorted(dated)]


def newest_copy(directory: Path) -> StateCopy | None:
    """Return the server's copy written last (by its modification time), if any."""
    found: StateCopy | None = None
    for path in own_copies(directory):
        try:
            info = path.stat()
        except OSError:  # deleted meanwhile
            continue
        written = datetime.fromtimestamp(info.st_mtime).astimezone()
        if found is None or written > found.written_at:
            found = StateCopy(path, written, info.st_size)
    return found


def prune_copies(
    directory: Path, today: date, *, keep_days: int = KEEP_DAYS
) -> list[Path]:
    """Delete the server's copies dated more than ``keep_days`` before ``today``.

    Only the names of ``copy_name``; a copy that cannot be deleted stays for
    the next time.

    Returns
    -------
    list of Path
        The copies deleted.
    """
    oldest = today - timedelta(days=keep_days)
    deleted = []
    for path in own_copies(directory):
        day = copy_day(path)
        if day is None or day >= oldest:
            continue
        try:
            path.unlink()
        except OSError:
            continue
        deleted.append(path)
    return deleted


def write_copy(state_file: Path, target: Path) -> int:
    """Copy the state database into ``target``, checked; return its bytes.

    SQLite's online backup API copies a consistent state while the server
    writes. The copy is made under a temporary name of mode ``0600`` in the
    target's directory, which must exist, checked with ``PRAGMA quick_check``,
    switched to the rollback journal (one file), flushed and renamed over
    ``target``.

    Parameters
    ----------
    state_file : Path
        The state database; never created here.
    target : Path
        The copy; replaced when it exists.

    Raises
    ------
    StateError
        ``not_found`` without a state database (``state_missing``),
        ``data_error`` when the copy fails its check (``copy_check_failed``,
        the check's first line in ``details.check``), ``io_error`` when the
        copy cannot be written (``copy_failed``), and ``store_unavailable``
        when SQLite cannot read the database (``state_database``).
    """
    if not state_file.is_file():
        raise StateError(
            message("state.copy_source_missing", path=state_file),
            code="not_found",
            reason="state_missing",
        )
    temporary = target.with_name(
        f".{target.name}.{secrets.token_hex(4)}{_TEMPORARY_SUFFIX}"
    )
    try:
        os.close(os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL, COPY_MODE))
        problems = _backup(state_file, temporary)
        if problems != ["ok"]:
            raise StateError(
                message(
                    "state.copy_damaged",
                    path=target,
                    problem=problems[0] if problems else "",
                ),
                code="data_error",
                reason="copy_check_failed",
                details={"check": problems[0] if problems else ""},
            )
        os.chmod(temporary, COPY_MODE)
        _sync(temporary)
        os.replace(temporary, target)
        if os.name == "posix":
            _sync(target.parent)
        return target.stat().st_size
    except OSError as error:
        raise StateError(
            message(
                "state.copy_failed", path=target, detail=error.strerror or str(error)
            ),
            code="io_error",
            reason="copy_failed",
        ) from error
    except sqlite3.Error as error:
        raise StateError(
            message("state.copy_failed", path=target, detail=str(error))
        ) from error
    finally:
        temporary.unlink(missing_ok=True)


def next_daily(after: datetime) -> datetime:
    """Return the first 04:30 local time after ``after`` (aware).

    The local time of the computer, through its own rules of summer time.
    """
    day = after.astimezone().date()
    moment = datetime.combine(day, DAILY_AT).astimezone()
    if moment <= after:
        moment = datetime.combine(day + timedelta(days=1), DAILY_AT).astimezone()
    return moment


class StateBackups:
    """The server's daily copy of the state database, run by a scheduler's tick.

    Parameters
    ----------
    state_file : Path
        The state database (``AppPaths.state_file``).
    directory : Path
        Where the copies go (``AppPaths.backup_dir``), created ``0700``.
    keep_days : int, optional
        Days the copies are kept, by the date in their names.
    """

    def __init__(
        self, state_file: Path, directory: Path, *, keep_days: int = KEEP_DAYS
    ) -> None:
        self._state_file = state_file
        self._directory = directory
        self._keep_days = keep_days
        self._next: datetime | None = None

    def tick(self, now: datetime) -> Path | None:
        """Write the copy that is due at ``now``, then prune; never raise.

        The first tick, at the server's start, copies when the newest copy is
        more than ``STALE_AFTER`` old or missing; every tick after the next
        04:30 local time copies once. A failed copy is logged as an error and
        waits for the next 04:30.

        Parameters
        ----------
        now : datetime
            The time of the tick (aware).

        Returns
        -------
        Path or None
            The copy written, if one was.
        """
        if self._next is None:
            self._next = next_daily(now)
            newest = newest_copy(self._directory)
            if newest is not None and now - newest.written_at <= STALE_AFTER:
                return None
        elif now < self._next:
            return None
        else:
            self._next = next_daily(now)
        day = now.astimezone().date()
        target = self._directory / copy_name(day)
        try:
            private_directory(self._directory)
            write_copy(self._state_file, target)
        except StateError as error:
            # The log is English: the reason and SQLite's or the system's text.
            cause = error.__cause__ or error.details.get("check") or ""
            reason = error.details.get("reason")
            logger.error(
                "Copying the state database %s to %s failed (%s): %s",
                self._state_file,
                target,
                reason,
                cause,
            )
            return None
        except OSError as error:
            logger.error(
                "Copying the state database %s to %s failed: %s",
                self._state_file,
                target,
                error,
            )
            return None
        prune_copies(self._directory, day, keep_days=self._keep_days)
        return target


def _backup(source: Path, copy: Path) -> list[str]:
    """Copy ``source`` into the empty file ``copy``; return its quick check."""
    reader = connect(source)
    try:
        writer = sqlite3.connect(copy)
        try:
            reader.backup(writer)
            writer.execute("PRAGMA journal_mode = DELETE")
            return [str(row[0]) for row in writer.execute("PRAGMA quick_check")]
        finally:
            writer.close()
    finally:
        reader.close()


def _sync(path: Path) -> None:
    """Flush a file or a directory to the disk."""
    descriptor = os.open(path, os.O_RDONLY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)

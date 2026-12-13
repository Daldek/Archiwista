"""Archiwista's local state under ``state_dir`` and its caches under ``cache_dir``.

Archiwista 0.8 kept the index, the job logs, the processes' scratch
directories and, unless ``nogat.toml`` named a ``cache_dir``, the caches in
its data folder ``<data_dir>/archiwista``. From 0.9.0 the local state lies in
``<state_dir>/archiwista`` (``AppPaths.local_state``) and the caches in
``<cache_dir>/archiwista`` (``AppPaths.caches``); ``move`` carries them there
(A-ADR-067). The command line calls it for every command but ``archiwista
doctor``, before anything opens the index, so no command creates an empty
index in the new place while the old one still lies in the data folder. The
index keeps its version and is not rebuilt: its one-time session tokens, the
job history, the areas and the kept plans stay.

The move, under the lock ``<state_dir>/archiwista/move.lock`` (``flock``), so
two commands starting together move once:

1. does nothing when the data folder holds none of them, or when the homes
   are the data folder itself (the paths a test builds);
2. refuses (``conflict``, reason ``local_state_in_use``) while a process
   holds an owner lock of the old ``jobs/`` or another connection holds the
   old index or the preview cache's accounting database (neither switches to
   ``journal_mode=DELETE``), and (``io_error``, reason ``no_space``) when a
   target on another file system has less free space than the files to copy
   there and 10 % more; nothing has moved then;
3. renames the index on one file system. Across file systems (``EXDEV``) it
   copies it with SQLite's online backup API into ``index.sqlite.partial``,
   checks the copy (``PRAGMA quick_check``), flushes it, renames it and
   deletes the old file. A ``.partial`` found at the start is deleted and the
   copy made again; an old index beside a moved one (a crash between the
   rename and the deletion) is deleted, both sizes in the record;
4. moves the job logs and cancel requests, drops the owner locks of ended
   processes and deletes ``work/``, which holds only the scratch of ended
   processes;
5. moves ``previews/`` without its ``.incoming/`` scratch (across file systems
   its accounting database copied last, as the index is) and ``cache/``;
6. writes one ``nogat-log/1`` app record into the server's logs with the
   paths, the sizes and the seconds, and prints nothing.

``pending`` names what still waits in the data folder (a note of ``archiwista
doctor``), and ``share_problems`` the folders on an SMB mount where SQLite
cannot write (the doctor's error, ``archiwista serve``'s refusal).
"""

import errno
import logging
import os
import shutil
import sqlite3
import sys
import time
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from archiwista.config import MOUNTINFO_PATH, AppPaths, Mount, mount_of
from archiwista.errors import LocalStateError
from archiwista.jobs.supervisor import owner_locks
from archiwista.logs import server_log
from archiwista.messages import message, with_detail
from archiwista.paths import private_directory
from archiwista.previews.cache import CACHE_FILE, INCOMING_DIR

if sys.platform == "win32":  # pragma: no cover - Windows
    import msvcrt
else:
    import fcntl

MOVE_LOCK = "move.lock"
# The event of the move's record: the module, as a logger's records are named.
RECORD_EVENT = "archiwista.local_state"
PARTIAL_SUFFIX = ".partial"
# A copy needs the room of its files and this share of it more (step 4).
SPACE_MARGIN_PERCENT = 10
# Seconds the old databases are waited for before they count as in use.
BUSY_TIMEOUT_S = 1.0
# File systems of an SMB share. Without SMB3 POSIX extensions (the mount
# option ``posix``) Linux's CIFS client cannot upgrade a shared byte-range lock
# to an exclusive one, which SQLite needs (Nogat plan 2026-12-12, S0).
SQLITE_SHARE_FILESYSTEMS = frozenset({"cifs", "smb3"})
_DATABASE_SIDECARS = ("-wal", "-shm", "-journal")

type _Kind = Literal["index", "jobs", "work", "previews", "cache"]


@dataclass(frozen=True, slots=True)
class _Part:
    """An entry of the former layout and where it goes."""

    kind: _Kind
    source: Path
    target: Path


@dataclass(frozen=True, slots=True)
class ShareProblem:
    """A folder of Archiwista's SQLite files on an SMB mount without ``posix``.

    Parameters
    ----------
    key : {"data_dir", "state_dir", "cache_dir"}
        The key of ``nogat.toml`` that places the folder: the state
        database's, the local state's or the caches'.
    path : Path
        The folder.
    mount : Mount
        The mount that holds it.
    """

    key: str
    path: Path
    mount: Mount

    def text(self) -> str:
        """Return what is wrong, a catalog message."""
        return message(
            "local_state.on_share",
            path=self.path,
            mount=self.mount.point,
            filesystem=self.mount.filesystem,
        )

    def hint(self) -> str:
        """Return how to fix it, a catalog message."""
        return message("local_state.hint_on_share", key=self.key)

    def error(self) -> LocalStateError:
        """Return the refusal of ``archiwista serve`` (``sqlite_on_share``)."""
        details = {
            "path": str(self.path),
            "key": self.key,
            "mount": str(self.mount.point),
            "filesystem": self.mount.filesystem,
        }
        return LocalStateError(
            self.text(), reason="sqlite_on_share", details=details, hint=self.hint()
        )


def former_paths(paths: AppPaths) -> AppPaths:
    """Return where Archiwista 0.8 kept the files: every home in the data folder."""
    return AppPaths(config_file=paths.config_file, data_dir=paths.data_dir)


def pending(paths: AppPaths) -> tuple[Path, ...]:
    """Return the entries of the data folder that ``move`` would carry away.

    Parameters
    ----------
    paths : AppPaths
        Where the files belong.

    Returns
    -------
    tuple of Path
        ``index.sqlite``, ``jobs/`` and ``work/`` when the local state lies
        apart from the data folder, ``previews/`` and ``cache/`` when the
        caches do, each only when it exists there.
    """
    return tuple(part.source for part in _parts(paths))


def move(paths: AppPaths) -> None:
    """Move the local state and the caches out of the data folder, if still there.

    Parameters
    ----------
    paths : AppPaths
        Where the files belong; ``former_paths`` gives where they lay.

    Raises
    ------
    LocalStateError
        ``conflict`` (``local_state_in_use``) while a process still uses the
        files, ``io_error`` for too little room (``no_space``), a copy that
        fails its check (``copy_check_failed``) or a file system's refusal
        (``move_failed``).
    """
    if not _parts(paths):
        return
    try:
        private_directory(paths.local_state)
        with _exclusive(paths.local_state / MOVE_LOCK):
            # Another command may have moved them while this one waited.
            parts = _parts(paths)
            if parts:
                _move(paths, parts)
    except (OSError, sqlite3.Error) as error:
        raise _failed(paths, error) from error


def share_problems(
    paths: AppPaths, *, mountinfo: Path = MOUNTINFO_PATH
) -> tuple[ShareProblem, ...]:
    """Return the folders of SQLite files on an SMB mount where SQLite cannot write.

    The folder of the state database, the local state and the caches, each
    once; a ``cifs`` or ``smb3`` mount without the option ``posix`` holds it,
    judged by the longest mount point above it, as Nogat's
    ``scripts/doctor.py`` judges a mount (DEV-18.7 part 4).

    Parameters
    ----------
    paths : AppPaths
        Archiwista's directories.
    mountinfo : Path, optional
        Linux mount table, replaceable in tests.
    """
    folders: dict[Path, str] = {}
    for key, folder in (
        ("data_dir", paths.state_file.parent),
        ("state_dir", paths.local_state),
        ("cache_dir", paths.caches),
    ):
        folders.setdefault(folder, key)
    problems = []
    for folder, key in folders.items():
        mount = mount_of(folder, mountinfo=mountinfo)
        if (
            mount is not None
            and mount.filesystem in SQLITE_SHARE_FILESYSTEMS
            and "posix" not in mount.options
        ):
            problems.append(ShareProblem(key, folder, mount))
    return tuple(problems)


def _parts(paths: AppPaths) -> list[_Part]:
    """Return the entries of the former layout that exist, with their targets."""
    old = former_paths(paths)
    parts: list[_Part] = []
    if paths.local_state != old.local_state:
        parts += [
            _Part("index", old.index_file, paths.index_file),
            _Part("jobs", old.jobs_dir, paths.jobs_dir),
            _Part("work", old.work_dir, paths.work_dir),
        ]
    if paths.caches != old.caches:
        parts += [
            _Part("previews", old.previews_dir, paths.previews_dir),
            _Part("cache", old.cache_dir, paths.cache_dir),
        ]
    return [part for part in parts if part.source.exists()]


def _move(paths: AppPaths, parts: list[_Part]) -> None:
    """Check, then move every part and write the record (steps 3 to 8)."""
    started = time.monotonic()
    old = former_paths(paths)
    locks = owner_locks(old.jobs_dir)
    for lock, held in locks.items():
        if held:
            raise _in_use(
                message(
                    "local_state.in_use_process",
                    path=paths.data_dir,
                    pid=lock.stem.removeprefix("owner-"),
                    target=paths.local_state,
                ),
                lock,
            )
    kinds = {part.kind: part for part in parts}
    if "index" in kinds:
        _single_file(old.index_file, paths.local_state)
    accounting = old.previews_dir / CACHE_FILE
    if "previews" in kinds and accounting.exists():
        _single_file(accounting, paths.caches)
    if "previews" in kinds or "cache" in kinds:
        private_directory(paths.caches)
    _require_room([part for part in parts if _copied(part)])
    done: list[str] = []
    for part in parts:
        if part.kind == "index":
            done.append(_move_index(part))
        elif part.kind == "work":
            done.append(f"{part.source} ({_size(part.source)} bytes) deleted")
            shutil.rmtree(part.source)
        elif part.kind == "jobs":
            for lock in locks:  # the owner locks of ended processes
                lock.unlink(missing_ok=True)
            done.append(_transfer(part))
        elif part.kind == "previews":
            shutil.rmtree(part.source / INCOMING_DIR, ignore_errors=True)
            done.append(_transfer(part, database=CACHE_FILE))
        else:
            done.append(_transfer(part))
    _record(paths, done, time.monotonic() - started)


def _copied(part: _Part) -> bool:
    """Whether a part may need its bytes copied: not deleted, not moved before."""
    if part.kind == "work":
        return False
    if part.kind == "index":
        return not part.target.exists()
    if part.kind == "previews":
        return not (part.target / CACHE_FILE).exists()
    return True


def _single_file(database: Path, target: Path) -> None:
    """Switch ``database`` to ``journal_mode=DELETE``; refuse when others hold it.

    Leaving WAL needs the only connection to the file, and leaves the file
    whole, without ``-wal`` and ``-shm``.
    """
    connection = sqlite3.connect(database, timeout=BUSY_TIMEOUT_S)
    try:
        mode = connection.execute("PRAGMA journal_mode = DELETE").fetchone()[0]
    except sqlite3.OperationalError as error:
        busy = (sqlite3.SQLITE_BUSY, sqlite3.SQLITE_LOCKED)
        if error.sqlite_errorcode & 0xFF not in busy:
            raise
        mode = None
    finally:
        connection.close()
    if mode != "delete":
        text = message("local_state.in_use_database", path=database, target=target)
        raise _in_use(text, database)


def _in_use(text: str, path: Path) -> LocalStateError:
    """Return the refusal of a move while a process uses ``path``."""
    return LocalStateError(
        text,
        code="conflict",
        reason="local_state_in_use",
        details={"path": str(path)},
        hint=message("local_state.hint_in_use"),
    )


def _require_room(parts: list[_Part]) -> None:
    """Refuse when a target on another file system lacks room for its copies."""
    needed: dict[int, tuple[Path, int]] = {}
    for part in parts:
        directory = _existing(part.target.parent)
        device = _device(directory)
        if _device(part.source) == device:
            continue
        place, total = needed.get(device, (directory, 0))
        needed[device] = (place, total + _size(part.source))
    for directory, total in needed.values():
        _check_room(directory, total)


def _check_room(directory: Path, size: int) -> None:
    """Refuse (``no_space``) when ``directory`` has less room than ``size`` and 10 %."""
    free = shutil.disk_usage(directory).free
    if free * 100 >= size * (100 + SPACE_MARGIN_PERCENT):
        return
    text = message(
        "local_state.no_space",
        path=directory,
        free=_megabytes(free),
        needed=_megabytes(size),
    )
    raise LocalStateError(
        text,
        reason="no_space",
        details={"path": str(directory), "free_bytes": free, "needed_bytes": size},
        hint=message("local_state.hint_no_space"),
    )


def _move_index(part: _Part) -> str:
    """Rename the index, or copy it across file systems; say what was done."""
    source, target = part.source, part.target
    _partial(target).unlink(missing_ok=True)
    size = source.stat().st_size
    if target.exists():
        kept = target.stat().st_size
        _remove_database(source)
        return (
            f"{source} ({size} bytes) deleted beside the moved {target} ({kept} bytes)"
        )
    try:
        _rename(source, target)
    except OSError as error:
        if error.errno != errno.EXDEV:
            raise
    else:
        _sync_directory(target.parent)
        return f"{source} ({size} bytes) renamed to {target}"
    _check_room(target.parent, size)
    timings = _copy_database(source, target)
    _remove_database(source)
    return f"{source} ({size} bytes) copied to {target} ({timings})"


def _transfer(part: _Part, *, database: str | None = None) -> str:
    """Move a directory: a rename, else a copy; say what was done.

    Across file systems, or into a target that exists, every entry is copied,
    the SQLite file ``database`` last with the online backup API; a target
    that holds it already is the moved one, and the old directory goes.
    """
    source, target = part.source, part.target
    size = _size(source)
    if database is not None and (target / database).exists():
        _remove(source)
        return f"{source} ({size} bytes) deleted beside the moved {target}"
    if not target.exists():
        try:
            _rename(source, target)
        except OSError as error:
            if error.errno != errno.EXDEV:
                raise
            _check_room(_existing(target.parent), size)
        else:
            _sync_directory(target.parent)
            return f"{source} ({size} bytes) renamed to {target}"
    skipped = () if database is None else _database_files(database)
    shutil.copytree(
        source,
        target,
        symlinks=True,
        dirs_exist_ok=True,
        ignore=shutil.ignore_patterns(*skipped) if skipped else None,
    )
    timings = ""
    if database is not None and (source / database).exists():
        spent = _copy_database(source / database, target / database)
        timings = f" ({database}: {spent})"
    _remove(source)
    return f"{source} ({size} bytes) copied to {target}{timings}"


def _copy_database(source: Path, target: Path) -> str:
    """Copy an SQLite file with the online backup API, checked, flushed, renamed.

    Returns
    -------
    str
        The seconds of the copy, its check and its flush, for the record.
    """
    partial = _partial(target)
    partial.unlink(missing_ok=True)
    os.close(os.open(partial, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600))
    try:
        started = time.monotonic()
        reader = sqlite3.connect(source, timeout=BUSY_TIMEOUT_S)
        try:
            copy = sqlite3.connect(partial)
            try:
                # Flushed once below; a copy that fails is deleted anyway.
                copy.execute("PRAGMA journal_mode = OFF")
                copy.execute("PRAGMA synchronous = OFF")
                reader.backup(copy)
                copied = time.monotonic()
                problems = [str(row[0]) for row in copy.execute("PRAGMA quick_check")]
                checked = time.monotonic()
            finally:
                copy.close()
        finally:
            reader.close()
        if problems != ["ok"]:
            text = message(
                "local_state.copy_damaged",
                path=target,
                problem=problems[0] if problems else "",
            )
            raise LocalStateError(
                text, reason="copy_check_failed", details={"path": str(target)}
            )
        _sync_file(partial)
        _rename(partial, target)
        _sync_directory(target.parent)
    except BaseException:
        partial.unlink(missing_ok=True)
        raise
    return (
        f"copy {copied - started:.1f} s, quick_check {checked - copied:.1f} s,"
        f" flush {time.monotonic() - checked:.1f} s"
    )


def _record(paths: AppPaths, done: list[str], seconds: float) -> None:
    """Write the move's one app record into the server's logs."""
    text = (
        f"moved the local state from {paths.data_dir} to {paths.local_state} and"
        f" the caches to {paths.caches} in {seconds:.1f} s: " + "; ".join(done)
    )
    log = server_log(paths.logs_dir)
    try:
        log.application(logging.INFO, RECORD_EVENT, text)
    finally:
        log.close()


def _failed(paths: AppPaths, error: OSError | sqlite3.Error) -> LocalStateError:
    """Return the error of a move a file system or SQLite stopped."""
    detail = (
        error.strerror if isinstance(error, OSError) and error.strerror else str(error)
    )
    text = message("local_state.failed", path=paths.data_dir, target=paths.local_state)
    details = {"path": str(paths.data_dir), "target": str(paths.local_state)}
    if isinstance(error, OSError) and error.filename is not None:
        details["file"] = str(error.filename)
    return LocalStateError(
        with_detail(text, detail), reason="move_failed", details=details
    )


@contextmanager
def _exclusive(path: Path) -> Iterator[None]:
    """Hold an exclusive lock of ``path`` while the block runs, waiting for it."""
    with path.open("a+b") as handle:
        if sys.platform == "win32":  # pragma: no cover - Windows
            msvcrt.locking(handle.fileno(), msvcrt.LK_LOCK, 1)
        else:
            fcntl.flock(handle.fileno(), fcntl.LOCK_EX)
        yield


def _rename(source: Path, target: Path) -> None:
    """Rename ``source`` to ``target`` (``OSError`` ``EXDEV`` across file systems)."""
    os.rename(source, target)


def _remove(path: Path) -> None:
    """Delete a file, or a directory with everything in it."""
    if path.is_dir() and not path.is_symlink():
        shutil.rmtree(path)
    else:
        path.unlink(missing_ok=True)


def _remove_database(path: Path) -> None:
    """Delete an SQLite file with its journal files."""
    for name in (path.name, *(path.name + suffix for suffix in _DATABASE_SIDECARS)):
        (path.parent / name).unlink(missing_ok=True)


def _database_files(name: str) -> tuple[str, ...]:
    """Return the names of an SQLite file, its journals and its partial copy."""
    journals = (name + suffix for suffix in _DATABASE_SIDECARS)
    return (name, *journals, name + PARTIAL_SUFFIX)


def _partial(target: Path) -> Path:
    return target.with_name(target.name + PARTIAL_SUFFIX)


def _size(path: Path) -> int:
    """Return the bytes of a file, or of the files below a directory."""
    if not path.is_dir() or path.is_symlink():
        return path.lstat().st_size
    total = 0
    for directory, _subdirectories, files in os.walk(path):
        for name in files:
            try:
                total += (Path(directory) / name).lstat().st_size
            except OSError:  # gone meanwhile
                continue
    return total


def _existing(path: Path) -> Path:
    """Return ``path`` or the nearest of its parents that exists."""
    while not path.exists() and path.parent != path:
        path = path.parent
    return path


def _device(path: Path) -> int:
    """Return the device of the file system that holds ``path``."""
    return path.stat().st_dev


def _megabytes(size: int) -> str:
    return f"{-(-size // 1_000_000)} MB"


def _sync_file(path: Path) -> None:
    """Flush a file's data to the disk."""
    descriptor = os.open(path, os.O_RDONLY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def _sync_directory(path: Path) -> None:
    """Flush a directory's entries to the disk where the system allows it."""
    if os.name != "posix":  # pragma: no cover - Windows
        return
    descriptor = os.open(path, os.O_RDONLY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)

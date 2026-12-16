"""Sandbox of the processes that read untrusted files.

Every process opening data files with GDAL, OGR, laspy or ``zipfile`` (the
area reader, the render processes, the COG builds and the own-data reader)
is started through this module:

- ``untrusted_env()``: a minimal environment without proxies or credentials
  that keeps GDAL and PROJ offline, with ``GDAL_PAM_ENABLED=NO`` (statistics
  never write ``<file>.aux.xml`` next to the data),
  ``GDAL_DISABLE_READDIR_ON_OPEN=EMPTY_DIR`` (GDAL sees no ``.ovr``,
  ``.msk``, ``.aux.xml`` or world file next to a file; a Shapefile still
  reads its ``.shx .dbf .prj .cpg`` and a MapInfo table its ``.dat .map
  .id``), ``GDAL_SKIP`` of the drivers that refer to other files or to the
  network (``SKIPPED_GDAL_DRIVERS``) and a bounded GDAL block cache;
- ``child_limits()``: the child in its own session (killed as a whole)
  and ``umask 077``; ``limited_argv()``: on Linux, its ``RLIMIT_AS``, set
  by the command itself before it becomes the child's program;
- ``run_untrusted()``: one such process run to its end, its group killed
  after a time limit;
- ``process_dir()``: the calling process's own scratch directory
  ``<root>/<host>_<pid>_<token>/``: ``process_work_dir()`` in the local
  state's ``work/`` and the incoming files of the preview cache in
  ``previews/.incoming/`` of the caches. Creating one removes those of this
  host's dead processes (``prune_dead_process_dirs()``); ``process_owner()``
  and ``owner_alive()`` tell a dead process's leftovers (its directories, its
  preview cache pins) from a live one's.

``GDAL_SKIP`` is only a second line of defence: the first ``WarpedVRT`` in
a process registers the VRT driver again. Files are therefore opened with
an explicit driver (``archiwista.formats``).
"""

import contextlib
import errno
import logging
import os
import re
import secrets
import shutil
import signal
import socket
import subprocess
import sys
import threading
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from archiwista.config import AppPaths
from archiwista.paths import private_directory

# Inherited by the child: what Python and its libraries need to start on
# Linux and Windows, ARCHIWISTA_* (the application's own) and COVERAGE_*
# (measuring the children in tests). Nothing about proxies, credentials,
# GDAL or the network: libcurl honours NO_PROXY even with GDAL_HTTP_PROXY.
UNTRUSTED_INHERITED = frozenset(
    {
        "APPDATA",
        "COMSPEC",
        "HOME",
        "LANG",
        "LANGUAGE",
        "LD_LIBRARY_PATH",
        "LOCALAPPDATA",
        "NUMBER_OF_PROCESSORS",
        "PATH",
        "PATHEXT",
        "PROCESSOR_ARCHITECTURE",
        "PROJ_DATA",
        "PROJ_LIB",
        "PYTHONHOME",
        "PYTHONPATH",
        "PYTHONUTF8",
        "SYSTEMDRIVE",
        "SYSTEMROOT",
        "TEMP",
        "TMP",
        "TMPDIR",
        "TZ",
        "USERPROFILE",
        "VIRTUAL_ENV",
        "WINDIR",
        "XDG_DATA_HOME",
    }
)
UNTRUSTED_INHERITED_PREFIXES = ("ARCHIWISTA_", "COVERAGE_", "LC_")
# Drivers whose files name other files or network addresses: VRT and its
# relatives, web services, and raw formats whose header points to the data.
SKIPPED_GDAL_DRIVERS: tuple[str, ...] = (
    "VRT",
    "OGR_VRT",
    "GTI",
    "WMS",
    "WMTS",
    "WCS",
    "WFS",
    "OAPIF",
    "OGCAPI",
    "STACIT",
    "STACTA",
    "PDS",
    "PDS4",
    "ISIS3",
    "ERS",
    "ENVI",
    "EHdr",
    "GML",
)
# GDAL's raster block cache in MB (by default 5% of the RAM), well below
# the address-space limit of a render process.
GDAL_CACHE_MB = 256
# GDAL and PROJ kept offline even if they try to fetch something: every
# request goes to a closed local port, gives up within a second, untried
# again. Sibling files and the PAM side files stay out of reach.
UNTRUSTED_FORCED = {
    "PROJ_NETWORK": "OFF",
    "GDAL_HTTP_PROXY": "127.0.0.1:9",
    "GDAL_HTTPS_PROXY": "127.0.0.1:9",
    "GDAL_HTTP_TIMEOUT": "1",
    "GDAL_HTTP_CONNECTTIMEOUT": "1",
    "GDAL_HTTP_MAX_RETRY": "0",
    "GDAL_HTTP_NETRC": "NO",
    "GDAL_PAM_ENABLED": "NO",
    "GDAL_DISABLE_READDIR_ON_OPEN": "EMPTY_DIR",
    "GDAL_SKIP": " ".join(SKIPPED_GDAL_DRIVERS),
    "GDAL_CACHEMAX": str(GDAL_CACHE_MB),
}
# Files are the user's alone, also what a child writes.
UNTRUSTED_UMASK = 0o077
# Run by a capped child before its command: set the address-space limit,
# then become the command (argv: limit in bytes, program, its arguments).
_LIMIT_THEN_EXEC = (
    "import os, resource, sys\n"
    "limit = int(sys.argv[1])\n"
    "resource.setrlimit(resource.RLIMIT_AS, (limit, limit))\n"
    "os.execv(sys.argv[2], sys.argv[2:])\n"
)

# <host>_<pid>: a process of a computer; the host part has no "_" (``_host``).
_OWNER = re.compile(r"(?P<host>[^_]+)_(?P<pid>[1-9][0-9]{0,9})")
# <host>_<pid>_<token>: a process's own directory.
_PROCESS_DIR = re.compile(r"(?P<owner>[^_]+_[1-9][0-9]{0,9})_[0-9a-f]+")
_HOST_UNSAFE = re.compile(r"[^A-Za-z0-9.-]")
_process_dirs: dict[tuple[Path, int], Path] = {}
_process_lock = threading.Lock()

logger = logging.getLogger(__name__)


def untrusted_env() -> dict[str, str]:
    """Return the environment of a process reading untrusted files.

    Returns
    -------
    dict[str, str]
        The allowed variables of this process (``UNTRUSTED_INHERITED``,
        ``UNTRUSTED_INHERITED_PREFIXES``) and the forced ones
        (``UNTRUSTED_FORCED``), which win.
    """
    kept = {
        name: value
        for name, value in os.environ.items()
        if name.upper() in UNTRUSTED_INHERITED
        or name.upper().startswith(UNTRUSTED_INHERITED_PREFIXES)
    }
    return {**kept, **UNTRUSTED_FORCED}


def child_limits() -> dict[str, Any]:
    """Return the ``subprocess.Popen`` arguments limiting a child.

    The child gets its own session (``kill_untrusted`` ends it with all
    its descendants) and ``umask 077``. On Windows only its own process
    group (limits there come with v1.0). The memory cap is in the command
    itself (``limited_argv``): no Python code runs between ``fork`` and
    ``exec``, which can deadlock the child of a process with threads.

    Returns
    -------
    dict[str, Any]
        Keyword arguments for ``subprocess.Popen``.
    """
    if sys.platform == "win32":  # pragma: no cover - Windows (v1.0)
        return {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP}
    return {"start_new_session": True, "umask": UNTRUSTED_UMASK}


def limited_argv(argv: Sequence[str], memory_bytes: int | None) -> list[str]:
    """Return the command of a child whose address space is capped.

    On Linux a short Python program sets ``RLIMIT_AS`` and replaces itself
    with the command (``exec``), so the cap holds before the command reads
    anything. The cap is Linux-only: macOS has no settable ``RLIMIT_AS``
    (it is ``RLIMIT_RSS`` there and ``setrlimit`` refuses every value),
    so a child there keeps the inherited limit; the macOS port comes with
    v1.0 (DEV-7.7).

    Parameters
    ----------
    argv : Sequence[str]
        The command.
    memory_bytes : int or None
        Address space of the child; ``None`` keeps the inherited limit.

    Returns
    -------
    list[str]
        The command to start, ``argv`` itself without a cap.

    Raises
    ------
    FileNotFoundError
        The program of a capped command is not found on ``PATH``, as
        ``subprocess.Popen`` raises for a command without a cap.
    """
    command = list(argv)
    if memory_bytes is None or sys.platform in {"win32", "darwin"}:
        return command
    program = shutil.which(command[0])
    if program is None:
        raise FileNotFoundError(errno.ENOENT, os.strerror(errno.ENOENT), command[0])
    return [
        sys.executable,
        "-I",
        "-S",
        "-c",
        _LIMIT_THEN_EXEC,
        str(memory_bytes),
        program,
        *command[1:],
    ]


def run_untrusted(
    argv: Sequence[str],
    *,
    timeout_s: float,
    memory_bytes: int | None = None,
    input: bytes | None = None,
    cwd: Path | None = None,
) -> subprocess.CompletedProcess[bytes]:
    """Run a process reading untrusted files with the sandbox, to its end.

    Its standard error is discarded (library messages may name paths).

    Parameters
    ----------
    argv : Sequence[str]
        The command.
    timeout_s : float
        Wall-clock seconds after which the process and its group are killed.
    memory_bytes : int or None, optional
        Address-space limit of the process (see ``child_limits``).
    input : bytes or None, optional
        Written to the standard input, then closed; without it the
        standard input is empty.
    cwd : Path or None, optional
        Working directory of the process.

    Returns
    -------
    subprocess.CompletedProcess[bytes]
        The exit code and the standard output.

    Raises
    ------
    subprocess.TimeoutExpired
        The process ran longer than ``timeout_s``; it is killed and reaped.
    """
    process = subprocess.Popen(
        limited_argv(argv, memory_bytes),
        stdin=subprocess.DEVNULL if input is None else subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        cwd=cwd,
        env=untrusted_env(),
        **child_limits(),
    )
    try:
        output, _ = process.communicate(input, timeout=timeout_s)
    except subprocess.TimeoutExpired:
        kill_untrusted(process)
        process.communicate()
        raise
    except BaseException:
        kill_untrusted(process)
        process.wait()
        raise
    return subprocess.CompletedProcess(list(argv), process.returncode, output)


def kill_untrusted(process: subprocess.Popen[Any]) -> None:
    """Kill a child started with ``child_limits`` and its whole group."""
    if process.poll() is not None:
        return
    if sys.platform == "win32":  # pragma: no cover - Windows
        process.kill()
        return
    with contextlib.suppress(ProcessLookupError):  # ended in the meantime
        os.killpg(process.pid, signal.SIGKILL)


def process_work_dir(paths: AppPaths) -> Path:
    """Return this process's scratch directory, created on the first call.

    ``work/<host>_<pid>_<token>/`` of the local state (``<state_dir>/archiwista``;
    mode ``0700``, ``process_dir``) is the process's own: consistent copies
    of SQLite files and other temporary files of one read. Creating it
    removes the directories of this host's dead processes (a crashed or
    killed reader), never those of a live process or of another host, so a
    command line and the server running side by side keep their files.

    Parameters
    ----------
    paths : AppPaths
        Local application data (``AppPaths.work_dir``, in the local state).

    Returns
    -------
    Path
        The directory; the same one on every call of this process.
    """
    return process_dir(paths.work_dir)


def process_dir(root: Path) -> Path:
    """Return this process's own directory in ``root``, created on the first call.

    ``<root>/<host>_<pid>_<token>/`` (mode ``0700``; ``root`` created ``0700``
    when missing) belongs to the calling process alone. Creating it removes
    the directories of this host's dead processes in ``root``
    (``prune_dead_process_dirs``). A child forked later gets its own.

    Parameters
    ----------
    root : Path
        Directory of such directories, one per process (``AppPaths.work_dir``,
        the preview cache's ``.incoming``).

    Returns
    -------
    Path
        The directory; the same one on every call of this process, again
        created when something removed it.
    """
    key = (root, os.getpid())
    with _process_lock:
        found = _process_dirs.get(key)
        if found is not None and found.is_dir():
            return found
        private_directory(root)
        prune_dead_process_dirs(root)
        directory = root / f"{process_owner()}_{secrets.token_hex(8)}"
        directory.mkdir(mode=0o700)
        _process_dirs[key] = directory
        return directory


def prune_dead_process_dirs(root: Path) -> None:
    """Remove the directories in ``root`` of this host's processes no longer running.

    Only entries named ``<host>_<pid>_<token>`` of this computer whose process
    has ended go: those of live processes and of other hosts, and entries of
    any other name, stay. A missing ``root`` has nothing to remove; an entry
    that cannot be removed is logged and left.

    Parameters
    ----------
    root : Path
        Directory of per-process directories (``process_dir``).
    """
    try:
        with os.scandir(root) as entries:
            found = [(entry.name, entry.path) for entry in entries]
    except FileNotFoundError:
        return
    except OSError as error:
        logger.warning("cannot list the process directories in %s: %s", root, error)
        return
    for name, path in found:
        match = _PROCESS_DIR.fullmatch(name)
        if match is None or owner_alive(match["owner"]):
            continue
        try:
            if os.path.isdir(path) and not os.path.islink(path):
                shutil.rmtree(path)
            else:
                os.unlink(path)
        except FileNotFoundError:  # another process pruned it first
            continue
        except OSError as error:
            logger.warning("cannot remove the process directory %s: %s", path, error)


def process_owner() -> str:
    """Return this process as ``<host>_<pid>``, the owner its leftovers name.

    Returns
    -------
    str
        The computer's name (characters other than letters, digits, ``.``
        and ``-`` as ``-``) and the process id.
    """
    return f"{_host()}_{os.getpid()}"


def owner_alive(owner: str) -> bool:
    """Whether the process ``<host>_<pid>`` may still run; ``True`` when unsure.

    Only a process of this computer can be checked: an owner of another
    host, or a name of another form, counts as running.

    Parameters
    ----------
    owner : str
        A process as ``process_owner`` names it.

    Returns
    -------
    bool
        ``False`` only for a process of this host that has ended.
    """
    match = _OWNER.fullmatch(owner)
    if match is None or match["host"] != _host():
        return True
    return _alive(int(match["pid"]))


def _alive(pid: int) -> bool:
    """Whether a process of this host may still run; kept when unsure."""
    if sys.platform == "win32":  # pragma: no cover - Windows (v1.0)
        return True
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except (PermissionError, OverflowError):  # another user's process; unsure
        return True
    return True


def _host() -> str:
    """Return this computer's name as written in process directory names."""
    return _HOST_UNSAFE.sub("-", socket.gethostname()) or "host"

"""
The directories Nogat's tools keep for this machine's user are out of the tests' reach.

A server or a scheduled job of the same user keeps its data, cache, state, settings and
keys there. `isolate` gives the session directories of its own, which the programs that
tests start inherit too, and refuses each access to the real ones: the call fails, and
`touched` tells a fixture, which fails the test even where the code went on.
"""

import atexit
import os
import shutil
import sys
import tempfile
from collections.abc import Mapping
from pathlib import Path

import platformdirs

APPS = ("nogat", "archiwista")
# What a user directory is read from, the tool's variable first; the last one is the
# platform's (platformdirs reads it on Linux and macOS).
_KINDS = {
    "data": ("NOGAT_DATA_DIR", "XDG_DATA_HOME"),
    "cache": ("NOGAT_CACHE_DIR", "XDG_CACHE_HOME"),
    "state": ("NOGAT_STATE_DIR", "XDG_STATE_HOME"),
    "config": ("XDG_CONFIG_HOME",),
}
_HOMES = {
    "data": ".local/share",
    "cache": ".cache",
    "state": ".local/state",
    "config": ".config",
}
_PATH_EVENTS = frozenset(
    {
        "open",
        "os.link",
        "os.listdir",
        "os.mkdir",
        "os.remove",
        "os.rename",
        "os.rmdir",
        "os.scandir",
        "os.symlink",
        "os.truncate",
    }
)

USER_HOME = str(Path.home())
"""The home directory of the user, read before `isolate` gives another."""
touched: list[str] = []
"""The accesses refused since a fixture last read them."""
_real: tuple[str, ...] = ()


def _directories() -> set[str]:
    """Return the user's directories, as found here and where they usually are."""
    found = {
        directory(app, appauthor=False)
        for app in APPS
        for directory in (
            platformdirs.user_data_dir,
            platformdirs.user_cache_dir,
            platformdirs.user_state_dir,
            platformdirs.user_config_dir,
        )
    }
    usual = {
        str(Path.home() / place / app) for place in _HOMES.values() for app in APPS
    }
    return {os.path.abspath(path) for path in (*found, *usual)}


def _inside(path: object) -> bool:
    """Tell whether ``path`` is one of the user's directories or lies in one."""
    if not isinstance(path, (str, bytes, os.PathLike)):
        return False  # an open descriptor
    text = os.path.abspath(os.fsdecode(path))
    return any(text == real or text.startswith(real + os.sep) for real in _real)


def _leads_home(tool: str, environment: Mapping[str, str]) -> str | None:
    """Name the directory a program with ``environment`` would take from the user."""
    for kind, names in _KINDS.items():
        own = f"{tool}_{kind.upper()}_DIR"
        value = next(
            (v for name in (own, *names) if (v := environment.get(name))), None
        )
        if value is None and (home := environment.get("HOME")):
            value = os.path.join(home, _HOMES[kind])
        if value is None or _inside(value) or _inside(os.path.join(value, APPS[0])):
            return kind
    return None


def _refuse(what: str) -> None:
    touched.append(what)
    raise PermissionError(f"A test reaches the user's own directories: {what}")


def isolate(tool: str) -> None:
    """
    Give the session's process its own user directories and guard the real ones.

    Called once, before the package is imported: its settings are made at import. On
    Windows the start of a program is not checked: its command is one line of text there
    and its directories are not those of ``XDG_*``.

    Parameters
    ----------
    tool : str
        Prefix of the tool's variables, e.g. ``OBSERWATOR``.
    """
    global _real
    _real = tuple(sorted(_directories()))
    # What other programs keep in the same places and tests need as it is.
    cache = Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache")
    share = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share")
    if sys.platform == "linux":
        os.environ.setdefault("PLAYWRIGHT_BROWSERS_PATH", str(cache / "ms-playwright"))
    if sys.platform != "win32":
        os.environ.setdefault("UV_CACHE_DIR", str(cache / "uv"))
        os.environ.setdefault("UV_PYTHON_INSTALL_DIR", str(share / "uv" / "python"))
    session = tempfile.mkdtemp(prefix=f"{tool.lower()}-tests-")
    atexit.register(shutil.rmtree, session, ignore_errors=True)
    for kind, names in _KINDS.items():
        own = os.path.join(session, kind)
        os.mkdir(own)
        os.environ[names[-1]] = own
        for shared in names[:-1]:
            os.environ.pop(shared, None)
        if kind != "config":
            os.environ[f"{tool}_{kind.upper()}_DIR"] = own
    os.environ["WIN_PD_OVERRIDE_LOCAL_APPDATA"] = session
    # The sandbox of untrusted files hands on HOME alone, and its worker looks for the
    # settings file there.
    os.environ["HOME"] = os.path.join(session, "home")
    os.mkdir(os.environ["HOME"])
    programs = Path(sys.executable).parent

    def guard(event: str, given: tuple[object, ...]) -> None:
        if event in _PATH_EVENTS:
            for path in given[:2] if event in ("os.rename", "os.link") else given[:1]:
                if _inside(path):
                    _refuse(f"{event} {os.fsdecode(path)}")  # type: ignore[arg-type]
        elif event == "subprocess.Popen" and sys.platform != "win32":
            executable, words, _, environment = given
            program = executable or (words[0] if isinstance(words, list) else words)
            if Path(os.fsdecode(program)).parent != programs:  # type: ignore[arg-type]
                return
            kind = _leads_home(tool, environment or os.environ)  # type: ignore[arg-type]
            if kind is not None:
                _refuse(f"the {kind} directory of {program}")

    sys.addaudithook(guard)

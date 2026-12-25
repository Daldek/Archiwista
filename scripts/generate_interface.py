"""Generate ``interface/``, the snapshot of Archiwista's public interfaces (AGI-4.5).

Nogat's conformance checker reads the committed snapshot at a candidate's commits
(AGI-4.7). This script reads every member from Archiwista itself, in this process,
with Nogat's reference module ``scripts/nogat_interface.py`` (a byte-for-byte copy,
DEV-15.6):

* ``cli.json``: the tree of ``archiwista``, the old names marked ``deprecated``;
* ``openapi.json`` and ``routes.json``: the OpenAPI document and every route of the
  app of ``archiwista serve`` (``app``: the API ``/api/v1``, the page, the guide and
  the static files), built over an empty data directory with the routes of jobs;
* ``errors.json``: the codes of the error registry with their exit and HTTP codes;
* ``calls.json``: the calls of Kartograf and Obserwator that Archiwista stores and
  makes (:func:`calls`).

``catalog.json``, ``mcp.json``, ``library.json`` and ``config.json`` are absent, each
with its reason (:data:`ABSENT`). While the members are read no ``ARCHIWISTA_*`` or
``NOGAT_*`` variable is set and ``NOGAT_CONFIG`` names an empty file, so the snapshot
is the same on every machine; the environment is restored afterwards.

Usage::

    uv run scripts/generate_interface.py            # write interface/
    uv run scripts/generate_interface.py --check    # fail when interface/ is stale
"""

import argparse
import contextlib
import filecmp
import importlib.util
import os
import shlex
import sys
import tempfile
from collections.abc import Callable, Iterator
from pathlib import Path
from types import ModuleType
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
DIRECTORY = ROOT / "interface"
COMMAND = "uv run scripts/generate_interface.py"
PRODUCERS = ("kartograf", "obserwator")
ABSENT = {
    "catalog.json": (
        "Archiwista has no command catalog of its own: its `commands` routes list "
        "the producers' commands"
    ),
    "mcp.json": "Archiwista has no MCP server",
    "library.json": (
        "Archiwista is an application: its top-level package has no `__all__` "
        "(the plugin interface is `archiwista.sources`)"
    ),
    "config.json": (
        "Archiwista has no `config show`: its settings are `config.toml` and "
        "`nogat.toml` (docs/USAGE.md)"
    ),
}
PORT = 8765


def _reference() -> ModuleType:
    """Import the copy of Nogat's ``nogat_interface.py`` beside this script."""
    spec = importlib.util.spec_from_file_location(
        "nogat_interface", Path(__file__).with_name("nogat_interface.py")
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@contextlib.contextmanager
def _isolated() -> Iterator[Path]:
    """Hide the settings of the environment; yield an empty working directory."""
    saved = dict(os.environ)
    with tempfile.TemporaryDirectory(prefix="archiwista-interface-") as empty:
        for name in [n for n in os.environ if n.startswith(("ARCHIWISTA_", "NOGAT_"))]:
            del os.environ[name]
        path = Path(empty) / "nogat.toml"
        path.write_text("", encoding="utf-8")
        os.environ["NOGAT_CONFIG"] = str(path)
        try:
            yield Path(empty)
        finally:
            os.environ.clear()
            os.environ.update(saved)


def _app(directory: Path) -> Any:
    """Build the app of ``archiwista serve`` over an empty data directory.

    A supervisor of jobs that is never started stands for the running one: with it
    the app has the routes of jobs, actions and the schedule, as ``serve`` does.
    """
    from archiwista.app import create_app
    from archiwista.config import AppPaths, ConfigStore, SettingsService
    from archiwista.index.schema import initialize
    from archiwista.jobs import JobSupervisor
    from archiwista.sources.registry import load_registry
    from archiwista.state import StateStore

    paths = AppPaths(
        config_file=directory / "config" / "config.toml", data_dir=directory / "data"
    )
    initialize(paths.index_file)
    registry = load_registry()
    settings = SettingsService(ConfigStore(paths.config_file), registry)
    return create_app(
        port=PORT,
        settings=settings,
        paths=paths,
        state=StateStore(paths.state_file),
        registry=registry,
        jobs=JobSupervisor(paths, settings),
    )


def _cli(reference: ModuleType) -> dict[str, Any]:
    """Read the tree of ``archiwista``, the old names of AGI-3.20 marked in it."""
    from archiwista.cli import build_parser
    from archiwista.command_line import choices
    from archiwista.old_names import OLD_COMMANDS, OLD_FORMS, REMOVED_IN

    program = build_parser()
    for name, form in OLD_FORMS.items():
        parser: argparse.ArgumentParser = program
        for word in name.split(" "):
            parser = choices(parser)[word]
        for old, new in form.options.items():
            if old in parser._option_string_actions:
                continue  # ``--version`` is also the program's
            boolean = parser._option_string_actions[new].nargs == 0
            action: Any = parser.add_argument(
                old, action="store_true" if boolean else "store", help=argparse.SUPPRESS
            )
            action.old_names = {old: new}
    snapshot: dict[str, Any] = reference.read_cli(
        "archiwista",
        argparse_programs={"archiwista": program},
        old_commands={"archiwista": OLD_COMMANDS},
        removed_in=REMOVED_IN,
    )
    return snapshot


def _errors() -> dict[str, Any]:
    """Return the registry's codes with their exit and HTTP codes."""
    from archiwista._errors import CODES

    return {
        "schema": "archiwista-errors/1",
        "errors": [
            {"code": c.code, "exit_code": c.exit_code, "http_status": c.http_status}
            for c in sorted(CODES, key=lambda c: c.code)
        ],
    }


def _example_lines(value: Any) -> Iterator[str]:
    """Yield every producer command line among the examples of a document.

    A requirement (``kartograf @ git+…``) names a producer too and is no command.
    """
    if isinstance(value, dict):
        for item in value.values():
            yield from _example_lines(item)
    elif isinstance(value, list):
        for item in value:
            yield from _example_lines(item)
    elif (
        isinstance(value, str)
        and value.split(" ", 1)[0] in PRODUCERS
        and shlex.split(value)[1:2] not in ([], ["@"])
    ):
        yield value


def calls(openapi: dict[str, Any]) -> dict[str, Any]:
    """Return the calls of Kartograf and Obserwator that Archiwista stores and makes.

    A project's sets and the download schedule store producers' command lines
    written by a person, so no fixed list of them exists; Archiwista's API shows
    their forms as the examples of its OpenAPI document (a set's calls, an action, a
    schedule entry), which are taken here. Beside them are the commands
    Archiwista's adapters name in their code: Kartograf's availability report with
    the options it passes, and Obserwator's download into a raw root with the options
    Archiwista sets beside a person's.
    """
    from archiwista.adapter.kartograf.actions import AVAILABILITY_COMMAND
    from archiwista.adapter.obserwator.actions import BESIDE_OPTIONS, STORE_COMMANDS

    commands = [
        {"producer": line.split(" ", 1)[0], "line": line}
        for line in _example_lines(openapi)
    ]
    # The options of ``check_availability`` (``adapter/kartograf/actions.py``).
    availability = ("product", "country", "geometry")
    commands.append(
        {
            "producer": "kartograf",
            "line": " ".join(
                ["kartograf", AVAILABILITY_COMMAND]
                + [f"--{name.replace('_', '-')}" for name in availability]
            ),
        }
    )
    for command in STORE_COMMANDS:
        options = [f"--{name.replace('_', '-')}" for name in sorted(BESIDE_OPTIONS)]
        commands.append(
            {
                "producer": "obserwator",
                "line": " ".join(["obserwator", command, *options]),
            }
        )
    return {"commands": commands, "rest": []}


def snapshot() -> tuple[dict[str, Any], dict[str, str]]:
    """Read the members of ``interface/`` and the reasons of the absent ones."""
    from archiwista.api.docs import openapi_document

    reference = _reference()
    with _isolated() as directory:
        app = _app(directory)
        openapi = reference.read_openapi(dict(openapi_document(app)))
        readers: dict[str, Callable[[], Any]] = {
            "cli.json": lambda: _cli(reference),
            "openapi.json": lambda: openapi,
            "routes.json": lambda: reference.read_routes({"app": app}, "archiwista"),
            "errors.json": _errors,
            "calls.json": lambda: reference.read_calls(
                lambda: calls(openapi), "archiwista"
            ),
        }
        members = {name: read() for name, read in readers.items()}
    return members, dict(ABSENT)


def write(directory: Path) -> None:
    """Write ``interface/`` into ``directory``."""
    members, absent = snapshot()
    _reference().write_interface(directory, members, absent=absent)


def stale(directory: Path = DIRECTORY) -> list[str]:
    """Return the files of ``directory`` that differ from a fresh snapshot."""
    with tempfile.TemporaryDirectory(prefix="archiwista-interface-") as fresh:
        write(Path(fresh))
        expected = {p.name for p in Path(fresh).iterdir()}
        found = {p.name for p in directory.iterdir()} if directory.is_dir() else set()
        return sorted(
            name
            for name in expected | found
            if name not in expected
            or name not in found
            or not filecmp.cmp(Path(fresh) / name, directory / name, shallow=False)
        )


def main() -> int:
    """Write or check ``interface/``; 1 when ``--check`` finds a stale file."""
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--check", action="store_true", help="fail when stale")
    args = parser.parse_args()
    if not args.check:
        write(DIRECTORY)
        return 0
    differing = stale()
    if differing:
        print(
            f"interface/ is stale: {', '.join(differing)}; run `{COMMAND}`",
            file=sys.stderr,
        )
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

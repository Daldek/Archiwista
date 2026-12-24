"""The program keeps the convention of the command line (Nogat AGI §3, AGI-3.21).

The checks are Nogat's reference module, ``scripts/nogat_cli.py`` (a byte-for-byte
copy, DEV-15.6), which runs the program as a user does. Archiwista is an ``app``: its
``--json`` is the model of a route, not a result envelope (AGI-4.1), so the two checks
that read the envelope have tests of their own here.
"""

import importlib.util
import json
import sys
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

from archiwista.cli import main
from tests.contract import _nogat


def _reference() -> ModuleType:
    """Import the copy of Nogat's ``nogat_cli.py``."""
    spec = importlib.util.spec_from_file_location(
        "nogat_cli", _nogat.ROOT / "scripts" / "nogat_cli.py"
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module  # its dataclasses look their module up
    spec.loader.exec_module(module)
    return module


CLI: Any = _reference()
# test_project_migration.py holds that ``project migrate --check`` writes nothing.
_NO_ENVELOPE = "--json is the model of the route (the AGI-4.1 deviation in CLAUDE.md)"
PROGRAM = CLI.Program(
    tool="archiwista",
    argv=(str(Path(sys.executable).with_name("archiwista")),),
    call=("jobs", "list", "--limit", "5"),
    single=("--limit", "5"),
    missing_file=("state", "import", "--input-file", "none.json"),
    settings=False,  # an app keeps no settings of a tool (DEV-18.6)
    waits={
        "json": _NO_ENVELOPE,
        "plan": _NO_ENVELOPE,
        "old_names": _NO_ENVELOPE,
        "box": "slot find and stations list read --bbox as EPSG:4326, with a warning, "
        "until 0.14.0",
    },
)


@pytest.mark.parametrize("check", CLI.CHECKS)
def test_the_program_keeps_the_convention(check: str) -> None:
    """Each check of the reference module finds no problem."""
    if check in PROGRAM.waits:
        pytest.skip(PROGRAM.waits[check])
    assert CLI.problems(PROGRAM, check) == []


@pytest.fixture(autouse=True)
def _own_directories(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Give the calls below settings, data and caches of their own."""
    settings = tmp_path / "nogat.toml"
    settings.touch()
    monkeypatch.setenv("NOGAT_CONFIG", str(settings))
    for kind in ("CONFIG", "DATA", "STATE", "CACHE"):
        monkeypatch.setenv(f"XDG_{kind}_HOME", str(tmp_path / kind.lower()))


def test_json_is_one_document_on_one_line(capsys: pytest.CaptureFixture[str]) -> None:
    """The model of ``GET /jobs`` alone on standard output (AGI-3.2)."""
    status = main([*PROGRAM.call, "--json"])

    out = capsys.readouterr().out
    assert status == 0
    assert out.count("\n") == 1 and out.endswith("\n")
    assert json.loads(out) == {"items": [], "next_cursor": None}


@pytest.mark.parametrize(
    ("call", "old", "new"),
    [
        (("projects",), "projects", "project list"),
        (("slot", "find", "--bbox-crs", "EPSG:2180"), "--bbox-crs", "--crs"),
        (("search",), "search", "slot find"),
    ],
)
def test_an_old_name_warns_in_the_output_the_help_and_a_failed_run(
    capsys: pytest.CaptureFixture[str], call: tuple[str, ...], old: str, new: str
) -> None:
    """The result is there and the warning beside it, on standard error (AGI-3.20)."""
    status = main([*call, "--json"])
    printed = capsys.readouterr()
    failed = main([*call, "--no-such-option"])
    refused = capsys.readouterr()
    main([*call, "--help"])
    shown = capsys.readouterr().out

    assert status == 0
    assert isinstance(json.loads(printed.out), dict)
    assert failed == 2
    for err in (printed.err, refused.err):
        first = err.splitlines()[0]
        assert "deprecated" in first and f"„{old}”" in first and f"„{new}”" in first
    assert f"  {old}: użyj {new};" in shown

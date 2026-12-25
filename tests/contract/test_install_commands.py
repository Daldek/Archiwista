"""Install commands are exact: the Git address with a release tag or a commit.

No project of the ecosystem is on PyPI under its own name (Nogat REL-5.1), so a command
or a requirement with a bare name does not install it, and one without a tag or a commit
installs a different program from day to day. These tests read every install command of
the messages, the interface snapshot, the metadata and the documents; the
CHANGELOG and the decision records keep what they said when they were written.
"""

from __future__ import annotations

import re
import tomllib
from pathlib import Path
from types import SimpleNamespace

import pytest

from archiwista.sources.registry import install_requirement

ROOT = Path(__file__).resolve().parents[2]
PROJECTS = (
    "archiwista|goniec|hydraulik|hydrograf|hydrolog|kartograf|koga|latarnik|meteorolog"
    "|nogat|obserwator|oceanolog|retman|statystyk|szkarpawa|tuga"
)
ADDRESS = "archiwista[obserwator] @ git+https://github.com/Daldek/Archiwista"
COMMIT = "0123456789abcdef0123456789abcdef01234567"
HISTORY = ("docs/decisions/", "docs/DECISIONS.md", "docs/CHANGELOG.md")
SUFFIXES = {".html", ".js", ".json", ".md", ".mjs", ".py", ".sh", ".toml", ".txt"}

# A command, its options (`--python 3.12`), then a project without ` @ <address>`.
_BARE = re.compile(
    r"(?:pip3? install|uv add|uv tool install|uvx|pipx (?:install|run)|--from|--with)"
    r"(?:\s+--?[a-z][\w-]*(?:[ =]\d[\d.]*)?)*"
    rf"[\s\"'`,\\]+(?:{PROJECTS})(?:\[[^\]]*\])?(?![\w.\[-])(?!\s*@)"
)
# The repository of a project without a tag, a commit or a placeholder for one.
_LOOSE = re.compile(
    r"git\+https://github\.com/Daldek/\w+(?:\.git)?(?![\w.])"
    r"(?!@(?:v\d+\.\d+\.\d+|[0-9a-f]{40}|v?[<{]))"
)
# Two literals of Python that make one text.
_JOINED = re.compile(r"[\"']\s*\n\s*f?[\"']")


def problems(text: str) -> list[str]:
    """Return the install commands of ``text`` that do not name one exact version."""
    text = _JOINED.sub("", text)
    return [
        text[match.start() : match.end() + 40].split("\n")[0]
        for pattern in (_BARE, _LOOSE)
        for match in pattern.finditer(text)
    ]


def _text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def _files() -> list[Path]:
    found = [path for path in ROOT.iterdir() if path.suffix in {".md", ".txt"}]
    for folder in ("src", "docs", "interface"):
        found += (ROOT / folder).rglob("*")
    return sorted(
        path
        for path in found
        if path.suffix in SUFFIXES
        and path.is_file()
        and not path.relative_to(ROOT).as_posix().startswith(HISTORY)
    )


@pytest.mark.parametrize(
    "text",
    [
        'pip install "archiwista[all]"',
        "uv add 'archiwista'",
        "uv tool install --python 3.12 archiwista",
        '["--from", "archiwista[mcp]", "archiwista"]',
        'hint = (\n    "uv add "\n    "archiwista"\n)',
        "uv tool install git+https://github.com/Daldek/Archiwista",
        'pip install "archiwista @ git+https://github.com/Daldek/Archiwista.git@develop"',
    ],
)
def test_the_check_finds_an_inexact_command(text: str) -> None:
    """A bare name, a branch and an address without a ref are all found."""
    assert problems(text) != []


def test_every_install_command_is_exact() -> None:
    """No source, document or snapshot holds an inexact command."""
    files = _files()
    found = {path.relative_to(ROOT).as_posix(): problems(_text(path)) for path in files}

    assert {"README.md", "docs/USAGE.md"} <= found.keys()
    assert {name: commands for name, commands in found.items() if commands} == {}


def test_the_metadata_names_other_projects_by_address() -> None:
    """Pip reads the published metadata, not ``[tool.uv.sources]``."""
    project = tomllib.loads(_text(ROOT / "pyproject.toml"))["project"]
    extras = project.get("optional-dependencies", {}).values()
    named = [
        requirement
        for requirement in [*project["dependencies"], *(r for e in extras for r in e)]
        if re.match(rf"(?!archiwista\b)(?:{PROJECTS})\b", requirement)
    ]

    assert [r for r in named if " @ git+" not in r or problems(r)] == []


@pytest.mark.parametrize(
    ("version", "origin", "expected"),
    [
        ("1.2.0", None, f"{ADDRESS}@v1.2.0"),
        (
            "1.3.0.dev0",
            f'{{"vcs_info": {{"commit_id": "{COMMIT}"}}}}',
            f"{ADDRESS}@{COMMIT}",
        ),
        ("1.3.0.dev0", '{"dir_info": {"editable": true}}', ".[obserwator]"),
        ("1.3.0.dev0", None, ".[obserwator]"),
    ],
)
def test_the_fix_of_a_missing_source_names_the_running_version(
    monkeypatch: pytest.MonkeyPatch, version: str, origin: str | None, expected: str
) -> None:
    """The tag of a release, the commit of a development version, or the checkout."""
    app = SimpleNamespace(version=version, read_text=lambda name: origin)
    monkeypatch.setattr("importlib.metadata.distribution", lambda name: app)
    monkeypatch.setattr("importlib.metadata.requires", lambda name: [])

    requirement = install_requirement("obserwator")

    assert requirement == expected
    assert problems(f'pip install "{requirement}"') == []


def test_the_readme_clones_the_last_release() -> None:
    """A release raises the tag here with its section of the CHANGELOG."""
    tags = re.findall(
        r"--branch v([\d.]+) .*/Daldek/Archiwista", _text(ROOT / "README.md")
    )

    changelog = _text(ROOT / "docs/CHANGELOG.md")
    released = re.search(r"^## \[(\d[\d.]*)\]", changelog, re.MULTILINE)

    assert released is not None
    assert set(tags) == {released[1]}

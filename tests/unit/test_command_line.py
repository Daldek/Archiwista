"""Reading a call by the convention of the command line (Nogat AGI §3)."""

import argparse
import shlex
from collections.abc import Iterator
from typing import Any

import pytest

from archiwista.cli import build_parser
from archiwista.command_line import (
    CommandParser,
    LineError,
    LineReader,
    choices,
    flag_of,
)

PROGRAM = build_parser()
BOX = "-10,40,0,45"
CRS = "EPSG:4326"


def commands(parser: CommandParser = PROGRAM, name: str = "") -> Iterator[str]:
    """Yield the full name of every command."""
    for word, below in choices(parser).items():
        full = f"{name} {word}".strip()
        if choices(below):
            yield from commands(below, full)
        else:
            yield full


def declared(name: str) -> CommandParser:
    """Return the declaration of a command."""
    parser = PROGRAM
    for word in name.split(" "):
        parser = choices(parser)[word]
    return parser


def read(*argv: str) -> dict[str, Any]:
    """Return what a call reads as."""
    args = LineReader(PROGRAM).read(argv)
    assert isinstance(args, argparse.Namespace), args
    return vars(args)


def refused(*argv: str) -> dict[str, Any]:
    """Return the ``details`` of a call that cannot be read."""
    with pytest.raises(LineError) as error:
        LineReader(PROGRAM).read(argv)
    assert error.value.problem.code == "validation_error"
    assert error.value.problem.hint
    return dict(error.value.problem.details)


def test_every_switch_has_its_pair() -> None:
    """What is on or off is ``--x`` and ``--no-x`` (AGI-3.11)."""
    shared = {"--check", "--force", "--yes"}  # given or not (AGI-3.4)
    alone = [
        f"{name} {flag_of(action)}"
        for name in commands()
        for action in declared(name)._actions
        if isinstance(action, argparse._StoreTrueAction)
        and action not in declared(name).general
    ]

    assert [found for found in alone if found.split(" ")[-1] not in shared] == []


def test_a_list_takes_commas_and_repeats_a_list_of_texts_only_repeats() -> None:
    """Values add up; a name with a comma stays whole (AGI-3.12)."""
    roles = read(
        "users", "add", "--id", "a", "--role", "admin,store_writer", "--role=admin"
    )
    groups = read(
        *("project", "verify", "--project", "p"),
        *("--group", "Bystra, 2020", "--group=NMT"),
    )

    assert roles["roles"] == ["admin", "store_writer", "admin"]
    assert groups["groups"] == ["Bystra, 2020", "NMT"]


def test_a_value_may_begin_with_a_minus_and_a_digit() -> None:
    """Years open at the start and a box west of Greenwich need no ``=``."""
    args = read("slot", "find", "--years", "-2023", "--bbox", BOX, "--crs", CRS)

    assert (args["years"], args["bbox"]) == ("-2023", BOX)


def test_a_box_names_its_crs() -> None:
    """The same four numbers are metres in one tool and degrees in the next."""
    found = refused("slot", "find", "--bbox", "19,49,20,50")

    assert (found["reason"], found["flag"]) == ("missing_option", "--crs")


@pytest.mark.parametrize("where", ["before", "after"])
def test_the_general_flags_stand_before_and_after_the_command(where: str) -> None:
    """The four flags and their short forms (AGI-3.10)."""
    flags = ["--json", "--lang", "en", "-q"]
    command = ["slot", "find", "--limit", "3"]

    args = read(*(flags + command if where == "before" else command + flags))

    assert (args["json"], args["lang"], args["quiet"]) == (True, "en", True)


@pytest.mark.parametrize(
    ("line", "details"),
    [
        ("nic", {"reason": "unknown_command", "command": "nic"}),
        ("slot fnd", {"reason": "unknown_command", "command": "slot fnd"}),
        (
            "slot find --lim 3",
            {"reason": "unknown_option", "option": "lim", "flag": "--lim"},
        ),
        (
            "slot find --limit 3 --limit 4",
            {"reason": "repeated_option", "option": "limit", "flag": "--limit"},
        ),
        (
            "stations list --active --no-active",
            {"reason": "repeated_option", "option": "active", "flag": "--no-active"},
        ),
        (
            "slot find --limit --json",
            {"reason": "missing_value", "option": "limit", "flag": "--limit"},
        ),
        (
            "users add --name Anna",
            {
                "reason": "missing_option",
                "option": "id",
                "flag": "--id",
                "missing": ["--id"],
            },
        ),
        (
            "project area --project raba",
            {"reason": "missing_option", "one_of": ["--area-id", "--clear"]},
        ),
        (
            "project area --project raba --no-clear",
            {"reason": "missing_option", "one_of": ["--area-id", "--clear"]},
        ),
        (
            "project area --project raba --area-id x --clear",
            {"reason": "exclusive_options", "options": ["--area-id", "--clear"]},
        ),
        (
            "users add --id a --role guest",
            {
                "reason": "not_allowed",
                "option": "role",
                "flag": "--role",
                "value": "guest",
                "allowed": ["admin", "store_writer"],
            },
        ),
        (
            "project uncall --project p --group g --call one",
            {
                "reason": "wrong_type",
                "option": "call",
                "flag": "--call",
                "value": "one",
            },
        ),
        (
            "doctor --json=yes",
            {"reason": "wrong_type", "option": "json", "flag": "--json"},
        ),
        ("slot find nmt", {"reason": "unexpected_argument", "value": "nmt"}),
        ("project raba", {"reason": "unknown_command", "command": "project raba"}),
        ("projects", {"reason": "unknown_command", "command": "projects"}),
        (
            "stations list --active true",
            {"reason": "unexpected_argument", "value": "true"},
        ),
        (
            "version show --store s --version a.asc",
            {"reason": "unexpected_argument", "value": "a.asc"},
        ),
    ],
)
def test_a_line_that_cannot_be_read_says_why(
    line: str, details: dict[str, Any]
) -> None:
    """``details`` has the shared reason, the option and its flag (AGI-3.3)."""
    assert refused(*line.split(" ")) == details


def test_every_command_and_group_ends_its_help_with_calls_that_can_be_read() -> None:
    """The examples of the help are current calls (AGI-3.7)."""
    names = list(commands())
    groups = {name.split(" ")[0] for name in names if " " in name}

    for name in [*names, *groups]:
        parser = declared(name)
        assert parser.examples, name
        for example in parser.examples:
            words = shlex.split(example.partition(" < ")[0])
            args = read(*words)
            assert str(args["command"]).startswith(name), example
        last = parser.format_help().rstrip("\n").rpartition("\n")[2]
        assert last.strip() == f"archiwista {parser.examples[-1]}"

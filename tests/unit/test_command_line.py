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
from archiwista.old_names import OLD_FORMS, REMOVED_IN, OldForm

PROGRAM = build_parser()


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


def read(*argv: str) -> tuple[dict[str, Any], list[str]]:
    """Return what a call reads as, with its warnings."""
    line = LineReader(PROGRAM)
    args = line.read(argv)
    assert isinstance(args, argparse.Namespace), args
    return vars(args), [str(warning) for warning in line.warnings]


def refused(*argv: str) -> dict[str, Any]:
    """Return the ``details`` of a call that cannot be read."""
    with pytest.raises(LineError) as error:
        LineReader(PROGRAM).read(argv)
    assert error.value.problem.code == "validation_error"
    assert error.value.problem.hint
    return dict(error.value.problem.details)


def sample(action: argparse.Action) -> str:
    """Return a value an option takes."""
    if action.choices is not None:
        return str(next(iter(action.choices)))
    return {"json_object": "{}", "int": "7", "port": "8090"}.get(
        getattr(action.type, "__name__", ""), "a-value"
    )


def _both_calls(name: str, form: OldForm) -> tuple[list[str], list[str]]:
    """Return a call in every old form a command has, and the same one written now."""
    parser = declared(name)
    options = parser._option_string_actions
    old, new = (form.name or name).split(" "), name.split(" ")
    given = set()
    for flag in form.values:
        value = sample(options[flag])
        old.append(value)
        new += [flag, value]
        given.add(options[flag].dest)
    for before, now in form.options.items():
        action = options[now]
        rest = [] if action.nargs == 0 else [sample(action)]
        old += [before, *rest]
        new += [now, *rest]
        given.add(action.dest)
    for flag in form.spaced:
        value = sample(options[flag])
        old += [flag, value, value]
        new += [flag, f"{value},{value}"]
    for flag in form.switches:
        old += [flag, "false"]
        new.append(f"--no-{flag[2:]}")
    if "--yes" in form.implied:
        new.append("--yes")
        given.add("yes")
    for group in parser._mutually_exclusive_groups:
        if group.required and not given & {a.dest for a in group._group_actions}:
            action = group._group_actions[0]
            both = [flag_of(action), sample(action)]
            old, new = old + both, new + both
    for action in parser._actions:
        if action.required and action.dest not in given:
            both = [flag_of(action), sample(action)]
            old, new = old + both, new + both
    return old, new


@pytest.mark.parametrize(("name", "form"), OLD_FORMS.items(), ids=list(OLD_FORMS))
def test_an_old_form_reads_as_the_current_one_and_says_so(
    name: str, form: OldForm
) -> None:
    """The same command with the same values, and a warning for each old name."""
    old, new = _both_calls(name, form)

    before, warnings = read(*old)
    now, silent = read(*new)

    assert before == now
    assert now["command"] == name
    assert silent == []
    told = "\n".join(warnings)
    if form.name is not None:
        assert f'"{form.name}"' in told and f'"{name}"' in told
    for before_flag, now_flag in form.options.items():
        assert f'"{before_flag}"' in told and f'"{now_flag}"' in told
    for flag in form.values:
        assert flag in told
    if "--yes" in form.implied:
        assert "--yes" in told
    assert all("(deprecated)" in line and REMOVED_IN in line for line in warnings)


@pytest.mark.parametrize(
    ("line", "command", "values"),
    [
        ("project raba", "project show", {"project": "raba"}),
        ("project --json raba", "project show", {"project": "raba", "json": True}),
        ("preview --size 256 a:b", "preview show", {"ref": "a:b", "size": 256}),
        ("version --json s v", "version show", {"store": "s", "version_id": "v"}),
        ("project-verify raba -- a,b c", "project verify", {"groups": ["a,b", "c"]}),
        ("token --json", "token create", {"json": True}),
        ("users roles anna", "users roles", {"id": "anna", "roles": []}),
        ("stations list --active=TRUE", "stations list", {"active": True}),
    ],
)
def test_an_old_name_that_is_now_a_group_is_told_from_it(
    line: str, command: str, values: dict[str, Any]
) -> None:
    """``project raba`` is the old command, ``project show`` the new one."""
    args, warnings = read(*line.split(" "))

    assert args["command"] == command
    assert {name: args[name] for name in values} == values
    assert warnings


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


def test_the_version_flag_with_a_value_is_the_old_option_alone_the_programs() -> None:
    """``--version X`` of ``project pin`` is ``--version-id X`` for its time."""
    pin = ("project", "pin", "--project", "raba", "--group", "nmt", "--version")

    args, _ = read(*pin, "nogat:a.asc")
    shown = LineReader(PROGRAM).read(pin)

    assert args["versions"] == ["nogat:a.asc"]
    assert isinstance(shown, str) and shown.startswith("archiwista ")


def test_a_list_takes_commas_and_repeats_a_list_of_texts_only_repeats() -> None:
    """Values add up; a name with a comma stays whole (AGI-3.12)."""
    roles, _ = read(
        "users", "add", "--id", "a", "--role", "admin,store_writer", "--role=admin"
    )
    groups, _ = read(
        *("project", "verify", "--project", "p"),
        *("--group", "Bystra, 2020", "--group=NMT"),
    )

    assert roles["roles"] == ["admin", "store_writer", "admin"]
    assert groups["groups"] == ["Bystra, 2020", "NMT"]


def test_a_value_may_begin_with_a_minus_and_a_digit() -> None:
    """Years open at the start and a box west of Greenwich need no ``=``."""
    args, _ = read("slot", "find", "--years", "-2023", "--bbox", "-10,40,0,45")

    assert (args["years"], args["bbox"]) == ("-2023", "-10,40,0,45")


def test_a_box_without_its_crs_is_in_degrees_for_a_time_and_says_so() -> None:
    """``--bbox`` names its CRS; the call of an earlier release still works."""
    box = ("slot", "find", "--bbox", "19,49,20,50")

    left_out, warnings = read(*box)
    named, silent = read(*box, "--crs", "EPSG:4326")

    assert left_out == named
    assert silent == []
    (warning,) = warnings
    assert "--crs EPSG:4326" in warning and REMOVED_IN in warning


@pytest.mark.parametrize("where", ["before", "after"])
def test_the_general_flags_stand_before_and_after_the_command(where: str) -> None:
    """The four flags and their short forms (AGI-3.10)."""
    flags = ["--json", "--lang", "en", "-q"]
    command = ["slot", "find", "--limit", "3"]

    args, _ = read(*(flags + command if where == "before" else command + flags))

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
        ("slot find nmt lidar", {"reason": "unexpected_argument", "value": "lidar"}),
        (
            "version show --store s --version a.asc",
            {"reason": "unexpected_argument", "value": "a.asc"},
        ),
        ("slot show --slot x --store s y z", {"reason": "repeated_option"}),
    ],
)
def test_a_line_that_cannot_be_read_says_why(
    line: str, details: dict[str, Any]
) -> None:
    """``details`` has the shared reason, the option and its flag (AGI-3.3)."""
    found = refused(*line.split(" "))

    assert {name: found[name] for name in details} == details
    assert details["reason"] == "repeated_option" or found == details


def test_every_command_and_group_ends_its_help_with_calls_that_can_be_read() -> None:
    """The examples of the help are current calls (AGI-3.7)."""
    names = list(commands())
    groups = {name.split(" ")[0] for name in names if " " in name}

    for name in [*names, *groups]:
        parser = declared(name)
        assert parser.examples, name
        for example in parser.examples:
            words = shlex.split(example.partition(" < ")[0])
            args, warnings = read(*words)
            assert str(args["command"]).startswith(name), example
            assert warnings == [], example
        last = parser.format_help().rstrip("\n").rpartition("\n")[2]
        assert last.strip() == f"archiwista {parser.examples[-1]}"

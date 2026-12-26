"""A call kept under former names of a producer reads under those the pin has.

The tables (``archiwista.adapter.former_names``) outlive the producers' own: Kartograf
0.18.0 forgets the names of 0.15, and project files keep them for years.
"""

from collections.abc import Mapping
from functools import cache
from typing import Any

import kartograf
import obserwator
import pytest

from archiwista.adapter.former_names import KARTOGRAF, OBSERWATOR, FormerNames
from archiwista.sources import CommandCall, RenamedCallAdapter
from archiwista.sources.registry import load_registry

type Options = dict[str, object]

TABLES = {"kartograf": KARTOGRAF, "obserwator": OBSERWATOR}


@cache
def catalog(producer: str) -> Mapping[str, frozenset[str]]:
    """Return the names of the options of each command of the installed producer."""
    if producer == "obserwator":
        document: Any = obserwator.command_schema()
        return {
            entry["name"]: frozenset(option["name"] for option in entry["options"])
            for entry in document["commands"]
        }
    names = [row.name for row in kartograf.list_commands().commands]
    entries = [kartograf.command_schema(name).commands[0] for name in names]
    return {
        entry.name: frozenset(option.name for option in entry.options)
        for entry in entries
    }


def current(producer: str, command: str, options: dict[str, object]) -> CommandCall:
    """Return a kept call as the producer's adapter reads it."""
    adapter = load_registry().adapter(producer)
    assert isinstance(adapter, RenamedCallAdapter)
    return adapter.current_call(CommandCall(producer, command, options))


def renamed(names: FormerNames) -> list[tuple[Options, Options]]:
    """Return a former option with a value, each with what it is now."""
    first, last = names.year_bounds
    pairs: list[tuple[Options, Options]] = [
        ({first: 2018}, {"years": "2018-"}),
        ({last: 2022}, {"years": "-2022"}),
        ({last: 2022, first: 2018}, {"years": "2018-2022"}),
        ({first: 2020, last: 2020}, {"years": "2020"}),
    ]
    for old, new in names.options.items():
        pairs.append(({old: "x"}, {new: "x"}))
    for old, modes in names.modes.items():
        for value, mode in modes.items():
            pairs.append(({old: value}, {mode: True}))
    return pairs


@pytest.mark.parametrize(
    ("producer", "kept", "now"),
    [
        (producer, kept, now)
        for producer, names in TABLES.items()
        for kept, now in renamed(names)
    ],
)
def test_each_former_option_is_one_the_pinned_producer_has(
    producer: str, kept: dict[str, object], now: dict[str, object]
) -> None:
    """In every command with the option of now; a name still in use stays itself."""
    needed = {new for old in kept for new in TABLES[producer].successors(old)}
    commands = [
        name
        for name, options in catalog(producer).items()
        if options.issuperset(needed) and options.isdisjoint(kept)
    ]
    assert needed.issuperset(now)

    assert commands
    for command in commands:
        assert current(producer, command, kept) == CommandCall(producer, command, now)


@pytest.mark.parametrize(
    ("producer", "former"),
    [(producer, old) for producer, names in TABLES.items() for old in names.commands],
)
def test_each_former_command_is_one_the_pinned_producer_has(
    producer: str, former: str
) -> None:
    """The producer's list has the name of now and no more the former one."""
    assert former not in catalog(producer)
    assert current(producer, former, {}).command in catalog(producer)


# ``--version`` of a line asks which version the program is.
@pytest.mark.parametrize("old", sorted(OBSERWATOR.options.keys() - {"version"}))
def test_a_name_obserwator_still_takes_means_what_it_says(old: str) -> None:
    """The table agrees with Obserwator's own parser while that knows the name."""
    new = OBSERWATOR.options[old]
    commands = [name for name, names in catalog("obserwator").items() if new in names]

    for command in commands:
        flag = "--" + old.replace("_", "-")
        line = f"obserwator {command} {flag} 3"
        assert list(obserwator.parse_command(line).options) == [new]


@pytest.mark.parametrize(
    ("kept", "now"),
    [
        ({"bbox_crs": "EPSG:2180", "crs": None}, {"crs": "EPSG:2180"}),
        ({"crs": "EPSG:2180", "bbox_crs": None}, {"crs": "EPSG:2180"}),
        ({"update": "upgrade", "upgrade": False}, {"upgrade": True}),
    ],
)
def test_a_name_without_a_value_does_not_hide_the_other(
    kept: dict[str, object], now: dict[str, object]
) -> None:
    """``None`` and a switch that is off are not given, in either order."""
    for options in (kept, dict(reversed(kept.items()))):
        assert current("kartograf", "elevation download", options).options == now


@pytest.mark.parametrize(
    "kept",
    [
        {"bbox_crs": "EPSG:2180", "crs": "EPSG:4326"},
        {"min_year": 2018, "years": "2020"},
        {"update": "force", "upgrade": True},
        {"update": "sometimes"},
    ],
)
def test_a_call_that_says_two_things_stays_and_is_refused(
    kept: dict[str, object],
) -> None:
    """No value wins by its place, and nothing kept is lost in silence."""
    call = current("kartograf", "elevation download", kept)

    assert call.options == kept
    with pytest.raises(kartograf.KartografError):
        kartograf.validate_command(call.command, call.options, root="store")

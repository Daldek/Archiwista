"""The former names of the producers' commands and options (A-ADR-075 erratum 2).

A project file, a schedule and a job keep a producer's call as it was written, for
years; a producer takes a former name for one release or until its next major one.
These tables stay: each holds every name its producer renamed since Archiwista keeps
calls, also after the producer forgot it. An adapter's ``current_call`` reads a kept
call with its table. A renaming of a producer is added here by the change that takes
its release; no entry is deleted.

A name the installed producer has is never former: ``version`` is ``release`` only for
a command that has ``release`` and no ``version``. Nothing here asks a producer.
"""

from collections.abc import Collection, Mapping
from dataclasses import dataclass, field


@dataclass(frozen=True, slots=True)
class FormerNames:
    """The former names of one producer.

    Parameters
    ----------
    commands : Mapping[str, str]
        A former name of a command with the one it has.
    options : Mapping[str, str]
        A former name of an option with the one it has; the value stays.
    year_bounds : tuple of str
        The former first and last year, now one range, ``years``.
    modes : Mapping[str, Mapping[str, str]], optional
        A former option whose values became options of their own: by value, the
        option that is switched on.
    """

    commands: Mapping[str, str]
    options: Mapping[str, str]
    year_bounds: tuple[str, str]
    modes: Mapping[str, Mapping[str, str]] = field(default_factory=dict)

    def command(self, name: str) -> str:
        """Return the name a command has now, for a former one; else ``name``."""
        return self.commands.get(name, name)

    def successors(self, name: str) -> tuple[str, ...]:
        """Return the options that replaced the option ``name``; none: not former."""
        if name in self.options:
            return (self.options[name],)
        if name in self.modes:
            return tuple(self.modes[name].values())
        return ("years",) if name in self.year_bounds else ()

    def current_options(
        self, options: Mapping[str, object], known: Collection[str]
    ) -> Mapping[str, object]:
        """Return the options of a call under the names its command has now.

        An option without a value (``None``) is not given. A call with a former name
        beside its successor, or a mode that never was, comes back as it is: no value
        wins by its place, and the producer refuses the call.

        Parameters
        ----------
        options : Mapping[str, object]
            The options as the call keeps them.
        known : Collection[str]
            The names of the options its command has now.
        """
        current: dict[str, object] = {}
        bounds: dict[str, object] = {}
        for name, value in options.items():
            new = () if name in known else self.successors(name)
            if not new or not set(new) <= set(known):
                if _given(value):
                    current[name] = value
                else:  # it does not take the place of a former name's value
                    current.setdefault(name, value)
                continue
            if value is None:
                continue
            if any(_given(options.get(successor)) for successor in new):
                return options
            if name in self.year_bounds:
                bounds[name] = value
            elif name in self.modes:
                switched = self.modes[name].get(str(value))
                if switched is None:
                    return options
                current[switched] = True
            else:
                current[new[0]] = value
        if bounds:
            current["years"] = _years(*(bounds.get(name) for name in self.year_bounds))
        return current


def _given(value: object) -> bool:
    """Whether an option with ``value`` says anything: a switch that is off does not."""
    return value is not None and value is not False


def _years(first: object, last: object) -> str:
    """Return a range of years as ``years`` takes it: ``2018-2022``, ``2018-``."""
    low, high = ("" if year is None else str(year).strip() for year in (first, last))
    return low if low == high else f"{low}-{high}"


KARTOGRAF = FormerNames(
    commands={
        "store entries": "store list",
        "kartograf_store_entries": "store list",
    },
    options={
        "bbox_crs": "crs",
        "min_density": "min_points_per_m2",
        "path": "data_file",
        "version": "release",
    },
    year_bounds=("min_year", "max_year"),
    modes={"update": {"upgrade": "upgrade", "force": "force"}},
)
"""Renamed in Kartograf 0.16.0, forgotten by 0.18.0."""

OBSERWATOR = FormerNames(
    commands={"store scan": "store list", "store catalog": "stations build"},
    options={
        "dns_wait_minutes": "dns_wait_min",
        "pace_minutes": "pace_min",
        "staging": "staging_dir",
        "user_locations": "user_locations_file",
        "version": "version_path",
    },
    year_bounds=("first_year", "last_year"),
)
"""Obserwator takes them until 4.0.0.

``store check`` and ``pmaxtp check`` are not here: they are ``--check`` of another
command now, a plan and not a download, and Archiwista never kept a call of theirs.
"""

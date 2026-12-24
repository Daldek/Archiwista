"""``archiwista stations``: the stations of the station catalogs.

``stations list [options]`` pages the stations as ``GET /stations`` does; its
options are generated from ``StationListFilters``, the route's query model:
one option per parameter, validated by the same model (a repeatable parameter
is a list, one of ``true`` or ``false`` the pair ``--x``, ``--no-x``).
``stations timeline [options]``
is a page of the stations of one dataset with each variable year by year, as
``GET /stations/timeline`` gives it (the options of
``StationTimelineListFilters``; a person reads a strip of year cells per
variable). ``stations show --station CODE`` is the card of ``GET /stations/{code}``,
with the options of ``StationLookup``, ``stations series --station CODE`` the chart of
``GET /stations/{code}/series`` (the options of ``StationChartQuery``; a
person reads the range, the points with a value, the gaps and the markers),
``stations compare`` the comparison of ``GET /stations/compare`` (the
options of ``StationCompareQuery``; a person reads each station's label and
facts, then its chart as ``series`` writes it) and ``stations datasets`` the
datasets of ``GET /stations/datasets``. Each calls the function behind its
route without HTTP, as the local owner (whose preferences number the years
without ``year_type`` and give ``personal`` of a copy path): ``--json``
prints the route's model, a refusal the route's problem as the
``archiwista-error/1`` document (``503`` while Obserwator is not available
becomes its exit code). A person's text ends with the lines the providers'
terms require (A-ADR-055). Nothing here uses the network or writes but the
state database, which is created when missing.
"""

import argparse
from collections.abc import Callable, Mapping
from datetime import date, datetime
from typing import TextIO, cast, get_origin

from pydantic import BaseModel, ValidationError

from archiwista import attribution, providers
from archiwista.api.models import IndexAnswer, Preferences
from archiwista.api.models_handoff import StationHandoffQuery
from archiwista.api.models_stations import (
    AnnualExtreme,
    AnnualPoint,
    ChartPoint,
    ChartVariable,
    ComparedStation,
    StationCard,
    StationChart,
    StationChartQuery,
    StationCompareQuery,
    StationComparison,
    StationDatasetItem,
    StationDatasetsQuery,
    StationItem,
    StationList,
    StationListFilters,
    StationLookup,
    StationSeriesItem,
    StationTimelineItem,
    StationTimelineListFilters,
    StationTimelinePage,
    TimelineSeries,
    YearCell,
    YearSpan,
)
from archiwista.api.stations import (
    station_card,
    station_chart,
    station_comparison,
    station_datasets,
    station_handoff,
    station_list,
    station_timeline_page,
)
from archiwista.auth import LOCAL_OWNER
from archiwista.command_line import (
    CommandParser,
    Commands,
    option_name,
    query_flag,
)
from archiwista.config import AppPaths, AppSettings, SettingsValidationError
from archiwista.default_store import load_settings
from archiwista.error_document import (
    Problem,
    describe,
    exception_problem,
    refuse,
    validation_problem,
)
from archiwista.errors import ArchiwistaError, StateError
from archiwista.index import IndexQueries, IndexUnsupportedError
from archiwista.messages import (
    label,
    language,
    message,
    plural_form,
    with_detail,
)
from archiwista.services.preferences import read_preferences
from archiwista.sources.registry import PluginRegistry
from archiwista.state import StateStore

# What an action prints: the route's model with ``--json``, else text for people.
type _Output = tuple[BaseModel, str]
type _Action = Callable[
    [argparse.Namespace, AppSettings, Preferences, PluginRegistry, IndexQueries],
    _Output,
]

# A year of the Timeline in a line of text, by its cell (SPEC 6.7).
_CELLS: dict[YearCell, str] = {
    "full": "█",
    "fraction": "▒",
    "none": "·",
    "unknown": "?",
}
# The help of an option of ``stations series`` whose meaning differs there.
_SERIES_HELP = {
    "dataset": "cli.stations_chart_dataset_help",
    "variable": "cli.stations_chart_variable_help",
}
# The help of an option of ``stations compare`` whose meaning differs there.
_COMPARE_HELP = {
    "dataset": "cli.stations_compare_dataset_help",
    "variable": "cli.stations_compare_variable_help",
    "start": "cli.stations_compare_start_help",
    "end": "cli.stations_compare_end_help",
}
# The range of ``stations handoff``, by default the variable's values (A-ADR-052).
_HANDOFF_HELP = {
    "start": "cli.stations_handoff_start_help",
    "end": "cli.stations_handoff_end_help",
}


class _InvalidOptions(Exception):
    """Options the query model refuses (``400 validation_error``)."""

    def __init__(self, problem: Problem) -> None:
        super().__init__(problem.detail)
        self.problem = problem


def add_commands(commands: Commands) -> None:
    """Add ``archiwista stations`` with its actions (see the module).

    Parameters
    ----------
    commands : Commands
        The commands of the program.
    """
    listing = commands.add(
        "stations list",
        "cli.stations_list_help",
        "stations list --provider IMGW --kind hydro --variable Q",
    )
    _options(listing, StationListFilters)
    timeline = commands.add(
        "stations timeline",
        "cli.stations_timeline_help",
        "stations timeline --dataset pl.imgw.hydro_daily --years 1991-2020",
    )
    _options(timeline, StationTimelineListFilters)
    shown = commands.add(
        "stations show",
        "cli.stations_show_help",
        "stations show --station 150180060 --provider IMGW",
    )
    _station(shown)
    _options(shown, StationLookup)
    series = commands.add(
        "stations series",
        "cli.stations_series_help",
        "stations series --station 150180060 --variable Q --resolution annual",
    )
    _station(series)
    _options(series, StationChartQuery, _SERIES_HELP)
    handoff = commands.add(
        "stations handoff",
        "cli.stations_handoff_help",
        "stations handoff --station 150180060 --variable Q --json",
    )
    _station(handoff)
    _options(handoff, StationHandoffQuery, _HANDOFF_HELP)
    compare = commands.add(
        "stations compare",
        "cli.stations_compare_help",
        "stations compare --dataset pl.imgw.hydro_daily --variable Q"
        " --station nogat/IMGW/150180060,nogat/IMGW/150190340",
    )
    _options(compare, StationCompareQuery, _COMPARE_HELP)
    datasets = commands.add(
        "stations datasets", "cli.stations_datasets_help", "stations datasets"
    )
    _options(datasets, StationDatasetsQuery)


def main(
    args: argparse.Namespace,
    paths: AppPaths,
    registry: PluginRegistry,
    out: TextIO,
    err: TextIO,
) -> int:
    """Run an action of ``archiwista stations``; return the exit status.

    Parameters
    ----------
    args : argparse.Namespace
        Parsed arguments of ``stations`` (``action`` names the action).
    paths : AppPaths
        Configuration file, local index and state database.
    registry : PluginRegistry
        Producer plugins: the source of the stations, a ``bbox`` in another CRS.
    out, err : TextIO
        The route's model (as JSON with ``--json``) or the text for a person;
        a refusal's message and its ``archiwista-error/1`` document go to
        ``err``.

    Returns
    -------
    int
        ``0`` on success; a refusal returns the exit code of its registry code.
    """
    try:
        settings = load_settings(paths, registry)
        preferences = read_preferences(StateStore(paths.state_file), LOCAL_OWNER)
        queries = IndexQueries(paths.index_file)
    except (SettingsValidationError, StateError, IndexUnsupportedError) as error:
        return refuse(
            exception_problem(
                error, with_detail(message("cli.stations_failed"), str(error))
            ),
            err,
        )
    with queries:
        try:
            model, text = _ACTIONS[args.command](
                args, settings, preferences, registry, queries
            )
        except _InvalidOptions as error:
            return refuse(error.problem, err)
        except ArchiwistaError as error:
            return refuse(describe(error), err)
    out.write((model.model_dump_json() if args.json else text) + "\n")
    return 0


def query_of[Model: BaseModel](model: type[Model], args: argparse.Namespace) -> Model:
    """Return the route's query of the given options.

    Options left out keep the model's defaults, as parameters left out of the
    URL do; values are validated by the model as the route validates them, so
    a refusal is the same ``400 validation_error`` problem.

    Raises
    ------
    _InvalidOptions
        The model refuses a value.
    """
    values = {
        name: getattr(args, name)
        for name in model.model_fields
        if getattr(args, name, None) is not None
    }
    try:
        with language("en"):  # the error document that reports a refusal is English
            return model.model_validate(values)
    except ValidationError as error:
        located = ({**item, "loc": ("query", *item["loc"])} for item in error.errors())
        raise _InvalidOptions(validation_problem(located)) from None


def _station(parser: CommandParser) -> None:
    """Add ``--station``, the code of one station."""
    parser.add_argument(
        "--station",
        dest="code",
        required=True,
        metavar=message("metavar.code"),
        help=message("cli.stations_code_help"),
    )


def _options(
    parser: CommandParser,
    model: type[BaseModel],
    helps: Mapping[str, str] | None = None,
) -> None:
    """Add an option for each parameter of a query model.

    Its flag is ``query_flag`` of the parameter (of its alias, ``from``); its
    help is ``cli.stations_<field>_help`` unless ``helps`` names another.
    """
    for name, field in model.model_fields.items():
        flag = query_flag(field.alias or name)
        help_text = message((helps or {}).get(name, f"cli.stations_{name}_help"))
        if field.annotation in (bool, bool | None):
            switch = argparse.BooleanOptionalAction
            parser.add_argument(flag, dest=name, action=switch, help=help_text)
            continue
        parser.add_argument(
            flag,
            dest=name,
            action="append" if get_origin(field.annotation) is list else "store",
            metavar=option_name(flag).upper(),
            help=help_text,
        )


def _list(
    args: argparse.Namespace,
    settings: AppSettings,
    preferences: Preferences,
    registry: PluginRegistry,
    queries: IndexQueries,
) -> _Output:
    found = station_list(
        queries, settings, preferences, registry, query_of(StationListFilters, args)
    )
    lines: list[str] = []
    for item in found.items:
        lines.append(_station_line(item))
        lines.extend(_series_line(series) for series in item.series)
    if not lines:
        lines.append(message("cli.stations_none"))
    ends = [*_page_end(found), *attribution.text(found.attribution, found.terms_notice)]
    return found, _with_stale(found, [*lines, *ends])


def _timeline(
    args: argparse.Namespace,
    settings: AppSettings,
    preferences: Preferences,
    registry: PluginRegistry,
    queries: IndexQueries,
) -> _Output:
    found = station_timeline_page(
        queries,
        settings,
        preferences,
        registry,
        query_of(StationTimelineListFilters, args),
    )
    lines: list[str] = []
    for item in found.items:
        lines.append(_station_line(item))
        for series in item.series:
            lines.extend(_timeline_lines(series))
    if lines:
        lines.append(message("cli.station_timeline_legend", **_CELLS))
    else:
        lines.append(message("cli.stations_none"))
    ends = [*_page_end(found), *attribution.text(found.attribution, found.terms_notice)]
    return found, _with_stale(found, [*lines, *ends])


def _show(
    args: argparse.Namespace,
    settings: AppSettings,
    preferences: Preferences,
    registry: PluginRegistry,
    queries: IndexQueries,
) -> _Output:
    card = station_card(
        queries,
        settings,
        preferences,
        registry,
        args.code,
        query_of(StationLookup, args),
    )
    return card, _card_text(card)


def _series(
    args: argparse.Namespace,
    settings: AppSettings,
    preferences: Preferences,
    registry: PluginRegistry,
    queries: IndexQueries,
) -> _Output:
    chart = station_chart(
        queries,
        settings,
        preferences,
        registry,
        args.code,
        query_of(StationChartQuery, args),
    )
    return chart, _chart_text(chart)


def _handoff(
    args: argparse.Namespace,
    settings: AppSettings,
    preferences: Preferences,
    registry: PluginRegistry,
    queries: IndexQueries,
) -> _Output:
    # The document itself is the text: a person saves it as
    # archiwista_handoff_NAME.json (Nogat DEV-19.21).
    found = station_handoff(
        queries,
        settings,
        preferences,
        registry,
        args.code,
        query_of(StationHandoffQuery, args),
    )
    return found, found.model_dump_json(by_alias=True, indent=2)


def _compare(
    args: argparse.Namespace,
    settings: AppSettings,
    preferences: Preferences,
    registry: PluginRegistry,
    queries: IndexQueries,
) -> _Output:
    comparison = station_comparison(
        queries, settings, preferences, registry, query_of(StationCompareQuery, args)
    )
    return comparison, _comparison_text(comparison)


def _datasets(
    args: argparse.Namespace,
    settings: AppSettings,
    preferences: Preferences,
    registry: PluginRegistry,
    queries: IndexQueries,
) -> _Output:
    found = station_datasets(
        queries, settings, preferences, registry, query_of(StationDatasetsQuery, args)
    )
    lines = [_dataset_line(item) for item in found.items]
    if not lines:
        lines.append(message("cli.station_datasets_none"))
    lines += attribution.text(found.attribution, found.terms_notice)
    return found, _with_stale(found, lines)


_ACTIONS: dict[str, _Action] = {
    "stations list": _list,
    "stations timeline": _timeline,
    "stations show": _show,
    "stations series": _series,
    "stations compare": _compare,
    "stations datasets": _datasets,
    "stations handoff": _handoff,
}
COMMANDS = frozenset(_ACTIONS)


# Text.


def _station_line(item: StationItem | StationTimelineItem | ComparedStation) -> str:
    river = (
        message(
            "cli.station_river", river=item.river, code=_value(item.hydrographic_code)
        )
        if item.river is not None
        else ""
    )
    place = ""
    if item.location.kind == "none":
        place = message("cli.station_unlocated", reason=_reason(item.location.reason))
    elif item.location.on_boundary:
        place = message("cli.station_on_boundary")
    groundwater = None if isinstance(item, ComparedStation) else item.groundwater_kind
    return message(
        "cli.station_line",
        code=item.station_code,
        name=_value(item.name),
        kind=_kind(item.kind, groundwater),
        provider=_provider(item.provider),
        store=item.store,
        river=river,
        place=place,
    )


def _kind(kind: str | None, groundwater: str | None) -> str:
    """Return a station's family and groundwater kind: ``groundwater (bore)``."""
    return _value(kind) if groundwater is None else f"{_value(kind)} ({groundwater})"


def _page_end(found: StationList | StationTimelinePage) -> list[str]:
    """Write the counts of a page of stations and the cursor of the next one."""
    counts = found.counts
    lines: list[str] = [
        message(
            "cli.stations_summary",
            count=len(found.items),
            located=counts.located,
            boundary=counts.boundary,
            unlocated=counts.unlocated,
            hidden=counts.hidden,
        )
    ]
    if found.next_cursor is not None:
        lines.append(message("cli.search_next", cursor=found.next_cursor))
    return lines


def _series_line(series: StationSeriesItem) -> str:
    labels = "; ".join(
        message("cli.station_label", key=key, label=variable.label)
        for key, variable in series.coverage.items()
    )
    return message(
        "cli.station_series",
        dataset=series.dataset,
        series=_value(series.series),
        year_type=label("series.year_type", series.year_type),
        years=_years(series.years),
        labels=labels,
    )


def _timeline_lines(series: TimelineSeries) -> list[str]:
    """Write a series' heading, then each variable's strip of years and label."""
    width = max((len(variable.key) for variable in series.variables), default=0)
    lines: list[str] = [
        message(
            "cli.station_timeline_series",
            dataset=series.dataset,
            series=_value(series.series),
            year_type=label("series.year_type", series.year_type),
            years=_years(series.years),
        )
    ]
    lines.extend(
        message(
            "cli.station_timeline_variable",
            key=variable.key.ljust(width),
            years="".join(_CELLS[year["cell"]] for year in variable.years),
            label=variable.label,
        )
        for variable in series.variables
    )
    return lines


def _card_text(card: StationCard) -> str:
    item = card.station
    location = item.location
    lines: list[str] = [
        message(
            "cli.station_title",
            code=item.station_code,
            name=_value(item.name),
            provider=_provider(item.provider),
            store=item.store,
        ),
        message(
            "cli.station_facts",
            kind=_kind(item.kind, item.groundwater_kind),
            river=_value(item.river),
            river_code=_value(item.hydrographic_code),
            active=_active(item.active),
            established=_value(item.established_year),
            gauge_zero=_value(item.gauge_zero_m),
            system=f" ({item.gauge_zero_vertical_crs})"
            if item.gauge_zero_vertical_crs
            else "",
            river_km=_value(item.river_km),
        ),
    ]
    if location.kind == "point":
        lines.append(
            message(
                "cli.station_located",
                lon=_value(location.longitude),
                lat=_value(location.latitude),
                source=_value(location.source),
                uncertainty=_value(location.uncertainty_m),
                catalog=_value(item.catalog),
            )
        )
    else:
        lines.append(
            message(
                "cli.station_no_location",
                reason=_reason(location.reason),
                catalog=_value(item.catalog),
            )
        )
    for series in item.series:
        lines.append(
            message(
                "cli.station_series_title",
                dataset=series.dataset,
                series=_value(series.series),
                year_type=label("series.year_type", series.year_type),
                years=_years(series.years),
                file=series.file,
            )
        )
        lines.extend(
            message(
                "cli.station_variable",
                key=key,
                unit=variable.unit,
                label=variable.label,
                complete=variable.complete_years,
            )
            for key, variable in series.coverage.items()
        )
    lines += attribution.text(card.attribution, card.terms_notice)
    return _with_stale(card, lines)


def _chart_text(chart: StationChart) -> str:
    """Write a chart's series, range, and each variable's points, gaps, markers."""
    lines: list[str] = [
        message(
            "cli.station_chart_title",
            code=chart.station_code,
            dataset=chart.dataset,
            series=_value(chart.series),
            year_type=label("series.year_type", chart.year_type),
            file=chart.file,
        ),
    ]
    if chart.resolution == "annual":
        lines.extend(_annual_lines(chart))
    else:
        lines.append(
            _range_line(
                chart.first, chart.last, chart.units, chart.interval, chart.time_unit
            )
        )
        for variable in chart.variables:
            lines.extend(_chart_variable_lines(variable, chart.time_unit))
    lines += attribution.text(chart.attribution, chart.terms_notice)
    return _with_stale(chart, lines)


def _annual_lines(chart: StationChart) -> list[str]:
    """Write an annual chart: its years, then each variable's years and gaps."""
    if chart.first is None or chart.last is None:
        return [message("cli.station_chart_empty")]
    lines: list[str] = [
        message(
            "cli.station_chart_annual",
            provider=_provider(chart.provider),
            first=chart.first.year + 1,
            last=chart.last.year,
            years=_years_count(chart.units),
        )
    ]
    for variable in chart.variables:
        points = cast("list[AnnualPoint]", variable.points)
        lines.append(
            message(
                "cli.station_chart_annual_variable",
                key=variable.key,
                unit=variable.unit,
                valued=sum(
                    point["max"] is not None or point["min"] is not None
                    for point in points
                ),
                years=len(points),
                gaps=len(variable.gaps),
            )
        )
        for point in points:
            found = [
                _annual_extreme(kind, extreme)
                for kind, extreme in (("max", point["max"]), ("min", point["min"]))
                if extreme is not None
            ]
            lines.append(
                f"    {point['year']}: {'; '.join(found)}"
                if found
                else message("cli.station_chart_year_none", year=point["year"])
            )
        lines.extend(
            message(
                "cli.station_chart_gap",
                start=gap.first,
                end=gap.last,
                units=_years_count(gap.units),
            )
            for gap in variable.gaps
        )
    return lines


def _annual_extreme(kind: str, extreme: AnnualExtreme) -> str:
    """Write a year's maximum or minimum with its days, halves and occurrences."""
    start, end = extreme["start"], extreme["end"]
    when: str
    if start is None or end is None:
        when = message("cli.station_chart_undated")
    else:
        when = str(start) if start == end else f"{start} – {end}"
    halves = extreme["halves"]
    parts: list[str] = [
        when,
        message("cli.station_halves_both")
        if len(halves) > 1
        else label("cli.station_period", halves[0]),
    ]
    count = extreme["occurrences"]
    if count is not None and count > 1:
        parts.append(
            message(f"cli.station_occurrences_{plural_form(count)}", count=count)
        )
    if extreme["partial"] is not None:
        parts.append(label("cli.station_partial", extreme["partial"]))
    return message(
        f"cli.station_chart_annual_{kind}",
        value=extreme["value"],
        details=", ".join(parts),
    )


def _years_count(count: int) -> str:
    """Return a count of years for a person ("5 lat")."""
    return message(f"series.years_{plural_form(count)}", count=count)


def _comparison_text(comparison: StationComparison) -> str:
    """Write the range, then each station with its label and facts and its chart."""
    lines: list[str] = [
        message(
            "cli.station_compare_title",
            variable=comparison.variable,
            dataset=comparison.dataset,
            year_type=label("series.year_type", comparison.year_type),
        ),
        _range_line(
            comparison.first,
            comparison.last,
            comparison.units,
            comparison.interval,
            comparison.time_unit,
        ),
    ]
    for item in comparison.stations:
        lines.append(_station_line(item))
        if item.coverage is None or item.chart is None:
            lines.append(
                message(
                    "cli.station_compare_missing",
                    variable=comparison.variable,
                    dataset=comparison.dataset,
                )
            )
            continue
        lines.append(
            message(
                "cli.station_variable",
                key=item.coverage.key,
                unit=item.coverage.unit,
                label=item.coverage.label,
                complete=item.coverage.complete_years,
            )
        )
        lines.extend(_chart_variable_lines(item.chart, comparison.time_unit))
    lines += attribution.text(comparison.attribution, comparison.terms_notice)
    return _with_stale(comparison, lines)


def _range_line(
    start: date | None, end: date | None, units: int, interval: int, time_unit: str
) -> str:
    """Write the range of a chart or a comparison and how it is drawn."""
    if start is None or end is None:
        return message("cli.station_chart_empty")
    return message(
        "cli.station_chart_values" if interval == 1 else "cli.station_chart_simplified",
        start=start,
        end=end,
        units=_units(units, time_unit),
        interval=_units(interval, time_unit),
    )


def _chart_variable_lines(variable: ChartVariable, time_unit: str) -> list[str]:
    """Write a variable's count of points with a value, its gaps and markers."""
    points = cast("list[ChartPoint]", variable.points)
    lines: list[str] = [
        message(
            "cli.station_chart_variable",
            key=variable.key,
            unit=variable.unit,
            valued=sum(point["mean"] is not None for point in points),
            points=len(points),
            gaps=len(variable.gaps),
            markers=len(variable.markers),
        )
    ]
    lines.extend(
        message(
            "cli.station_chart_gap",
            start=gap.first,
            end=gap.last,
            units=_units(gap.units, time_unit),
        )
        for gap in variable.gaps
    )
    for marker in variable.markers:
        if marker["kind"] == "accumulated":
            lines.append(
                message(
                    "cli.station_chart_accumulated",
                    day=marker["t"],
                    value=marker["value"],
                )
            )
        else:
            lines.append(
                message(
                    "cli.station_chart_extreme",
                    kind=label("cli.station_marker", marker["kind"]),
                    period=label("cli.station_period", marker["period"] or "annual"),
                    day=marker["t"],
                    value=marker["value"],
                )
            )
    return lines


def _units(count: int, time_unit: str) -> str:
    """Return a count of days or months for a person ("14 dni")."""
    return message(f"series.unit_{time_unit}_{plural_form(count)}", count=count)


def _dataset_line(item: StationDatasetItem) -> str:
    variables = ", ".join(
        message("cli.station_dataset_variable", key=variable.key, unit=variable.unit)
        for variable in item.variables
    )
    return message(
        "cli.station_dataset_line",
        dataset=item.dataset,
        name=_value(item.name),
        provider=_provider(item.provider),
        kind=_value(item.kind),
        store=item.store,
        series=_value(item.series),
        year_type=label("series.year_type", item.year_type),
        years=_years(item.years),
        variables=variables or message("cli.none"),
    )


def _years(years: YearSpan | None) -> str:
    if years is None:
        return message("cli.none")
    first, last = years.first, years.last
    return str(first) if first == last else f"{first}–{last}"


def _reason(reason: str | None) -> str:
    return (
        message("cli.none") if reason is None else label("cli.station_reason", reason)
    )


def _active(active: bool | None) -> str:
    if active is None:
        return message("cli.none")
    return label("cli.station_active", "true" if active else "false")


def _with_stale(answer: IndexAnswer, lines: list[str]) -> str:
    notes = [
        message("cli.stale_line", store=item.store, indexed_at=_time(item.indexed_at))
        for item in answer.stale_stores
    ]
    return "\n".join([*lines, *notes])


def _value(value: object) -> str:
    return message("cli.none") if value is None else str(value)


def _provider(provider: str) -> str:
    # A person reads the provider's name (IMGW-PIB, ČHMÚ, Syke), the API the id.
    return providers.name(provider)


def _time(value: datetime | None) -> str:
    if value is None:
        return message("cli.never")
    return value.astimezone().strftime("%Y-%m-%d %H:%M")

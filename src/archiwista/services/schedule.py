"""The download schedule for every interface (A-ADR-065).

The schedule is the tables ``[[schedule]]`` of the configuration file
(``config.ScheduleEntry``), the one place it lives: ``schedule_view`` shows each
entry with its command line, its ``when`` in words, its next and last run and
its state; ``add_entry``, ``replace_entry`` and ``remove_entry`` change the
file as ``PUT /settings`` does (atomically, applied without a restart) and log
``schedule.update`` with the entry before and after; ``run_now`` and
``check_now`` start the entry's ``download`` or ``check`` job for a person.

``entry_problems`` checks an entry against its producer's catalog without the
network, as a job would (``services.actions``): the producer's plugin offers
commands, the command is in its catalog (the producer's ``commands schema``),
works on a store and has a plan, the store resolves to a configured store
with the producer's store root, and the producer accepts the options. A
change refuses an entry with a problem; the file read when the server starts
keeps it, ``schedule_view`` and ``archiwista doctor`` name the problem and its
runs are refused until it is fixed.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Literal

from archiwista.auth import Principal, ProjectVisibility
from archiwista.auth.authorize import Authorizer
from archiwista.config import (
    AppSettings,
    ScheduleEntry,
    SettingsProblem,
    SettingsService,
    SettingsValidationError,
    parse_schedule_entry,
    schedule_links_problem,
)
from archiwista.errors import (
    ArchiwistaError,
    ConflictError,
    JobConflictError,
    NotFoundError,
    UnsupportedError,
)
from archiwista.index import IndexQueries
from archiwista.jobs.downloads import (
    DownloadScheduler,
    Refusal,
    entry_store,
    log_schedule_change,
)
from archiwista.jobs.oncalendar import (
    CalendarError,
    describe_calendar,
    parse_calendar,
)
from archiwista.jobs.supervisor import ACTIVE_STATES, JobRecord, JobSupervisor
from archiwista.messages import message
from archiwista.services.actions import start
from archiwista.services.commands import (
    actions,
    checked_call,
    command_info,
    current_call,
    renamed_call,
)
from archiwista.sources import CommandCall
from archiwista.sources.registry import PluginRegistry

# Where an entry is: paused, its run waiting or running, refused by its
# producer or the stores, waiting for its ``after``, without a further elapse,
# or waiting for its next elapse.
type EntryState = Literal[
    "paused", "queued", "running", "invalid", "waiting", "ended", "scheduled"
]
# Elapses ``preview_when`` lists.
PREVIEW_ELAPSES = 3


@dataclass(frozen=True, slots=True)
class EntryView:
    """An entry of the schedule as the interfaces show it.

    Attributes
    ----------
    entry : ScheduleEntry
        The entry as the file holds it, its call under the names its producer has
        now: an entry shown and saved again loses the earlier ones.
    line : str or None
        The producer's command line of its call in its store's root, as the
        run would be (``commands format``); ``None`` when it cannot be written.
    when_text : str
        ``when`` in words, in the language of the call.
    when_normalized : str
        ``when`` in systemd's normalized form.
    next_run : datetime or None
        The next elapse; ``None`` for a paused entry or one whose elapses are
        over.
    last_run : JobRecord or None
        The newest run, the scheduler's or a person's.
    state : EntryState
        Where the entry is.
    problems : tuple[SettingsProblem, ...]
        Why its runs would be refused now (``entry_problems``).
    refusal : Refusal or None
        Its last run the scheduler could not start, until one starts.
    waiting_since : datetime or None
        The elapse it waits at for its ``after``.
    """

    entry: ScheduleEntry
    line: str | None
    when_text: str
    when_normalized: str
    next_run: datetime | None
    last_run: JobRecord | None
    state: EntryState
    problems: tuple[SettingsProblem, ...]
    refusal: Refusal | None
    waiting_since: datetime | None


@dataclass(frozen=True, slots=True)
class WhenPreview:
    """An expression of ``when`` read: its forms and its next elapses."""

    when: str
    normalized: str
    text: str
    next_runs: tuple[datetime, ...]


def entry_problems(
    registry: PluginRegistry,
    settings: AppSettings,
    entry: ScheduleEntry,
    *,
    areas: Path,
    prefix: str = "",
) -> tuple[SettingsProblem, ...]:
    """Return why an entry's runs would be refused, without the network.

    Parameters
    ----------
    registry : PluginRegistry
        Producer plugins: their catalogs and their checks of the options.
    settings : AppSettings
        The stores.
    entry : ScheduleEntry
        The entry.
    areas : Path
        Where the areas' GeoJSON files are (``AppPaths.areas_dir``).
    prefix : str, optional
        Put before each problem's field, e.g. ``schedule[2].``.

    Returns
    -------
    tuple[SettingsProblem, ...]
        Empty when a run would start; otherwise the first problem found, its
        field ``producer``, ``command``, ``store`` or ``options`` (with the
        option: ``options.datasets``).
    """
    try:
        _checked(registry, settings, entry, areas=areas)
    except ArchiwistaError as error:
        return (_problem(error, entry, prefix),)
    return ()


def _checked(
    registry: PluginRegistry,
    settings: AppSettings,
    entry: ScheduleEntry,
    *,
    areas: Path,
) -> CommandCall:
    """Return an entry's call as its producer reads it, or refuse it as a job would."""
    adapter = actions(registry, entry.producer)
    call = current_call(adapter, _call(entry))
    info = command_info(adapter, call)
    if not info.store:
        raise UnsupportedError(
            message("command.no_store", producer=call.producer, command=call.command),
            reason="no_store",
            details={"option": "command"},
        )
    if not info.check:
        raise UnsupportedError(
            message("command.no_check", producer=call.producer, command=call.command),
            reason="no_check",
            details={"option": "command"},
        )
    store = entry_store(settings, entry)
    return checked_call(adapter, settings, info, call, store=store, areas=areas)


def _call(entry: ScheduleEntry) -> CommandCall:
    return CommandCall(entry.producer, entry.command, entry.call_options())


def _with_call(entry: ScheduleEntry, call: CommandCall) -> ScheduleEntry:
    return entry.model_copy(
        update={"command": call.command, "options": dict(call.options)}
    )


def _problem(
    error: ArchiwistaError, entry: ScheduleEntry, prefix: str
) -> SettingsProblem:
    """Return a refusal of an entry as a problem naming the field it is about."""
    option = error.details.get("option")
    reason = error.details.get("reason")
    if isinstance(error, NotFoundError) or option == "store":
        field = "store"
    elif reason in ("source_unavailable", "source_incompatible", "no_commands"):
        field = "producer"
    elif option == "command" or reason == "unknown_command":
        field = "command"
    elif isinstance(option, str):
        field = f"options.{option}"
    else:
        field = "options"
    return SettingsProblem(
        code=str(reason or error.code),
        field=f"{prefix}{field}",
        message=str(error),
        reason=reason if isinstance(reason, str) else None,
        hint=error.hint,
    )


def schedule_problems(
    registry: PluginRegistry, settings: AppSettings, *, areas: Path
) -> tuple[SettingsProblem, ...]:
    """Return the problems of every entry of the settings' schedule.

    Each problem's field names its entry, ``schedule[<place>].<field>``.
    """
    found: list[SettingsProblem] = []
    for place, entry in enumerate(settings.schedule):
        found.extend(
            entry_problems(
                registry, settings, entry, areas=areas, prefix=f"schedule[{place}]."
            )
        )
    return tuple(found)


def entry_line(
    registry: PluginRegistry, settings: AppSettings, entry: ScheduleEntry
) -> str | None:
    """Return the producer's command line of an entry's call in its store's root.

    The root is the configured store's (``entry_store``), never the
    producer's default. ``None`` when the line cannot be written (no store,
    the producer not available, the call refused).
    """
    try:
        store = settings.store(entry_store(settings, entry))
        root = None if store is None else store.roots().get(entry.producer)
        if root is None:
            return None
        call = CommandCall(
            entry.producer, entry.command, entry.call_options(), {"root": str(root)}
        )
        adapter = actions(registry, entry.producer)
        return adapter.format(current_call(adapter, call))
    except ArchiwistaError:
        return None


def schedule_view(
    registry: PluginRegistry,
    settings: AppSettings,
    jobs: JobSupervisor,
    *,
    areas: Path,
    now: datetime,
    scheduler: DownloadScheduler | None = None,
) -> tuple[EntryView, ...]:
    """Return the schedule's entries as the interfaces show them, in the file's order.

    Parameters
    ----------
    registry : PluginRegistry
        Producer plugins: the command lines and the checks of the entries.
    settings : AppSettings
        The schedule and the stores in effect.
    jobs : JobSupervisor
        The jobs: each entry's newest run.
    areas : Path
        Where the areas' GeoJSON files are.
    now : datetime
        The time of the answer: the next elapses come after it.
    scheduler : DownloadScheduler or None, optional
        The running scheduler: which entries wait for their ``after`` and
        which runs it could not start; none without it.
    """
    runs = jobs.schedule_runs()
    waiting = {} if scheduler is None else scheduler.waiting()
    refusals: Mapping[str, Refusal] = {} if scheduler is None else scheduler.refusals()
    views = []
    for entry in settings.schedule:
        event = parse_calendar(entry.when)
        found = runs.get(entry.id, ())
        last = found[0] if found else None
        problems = entry_problems(registry, settings, entry, areas=areas)
        next_run = event.next_after(now) if entry.enabled else None
        views.append(
            EntryView(
                entry=_with_call(entry, renamed_call(registry, _call(entry))),
                line=entry_line(registry, settings, entry),
                when_text=describe_calendar(event),
                when_normalized=event.normalized(),
                next_run=next_run,
                last_run=last,
                state=_state(entry, last, problems, waiting, next_run),
                problems=problems,
                refusal=refusals.get(entry.id),
                waiting_since=waiting.get(entry.id),
            )
        )
    return tuple(views)


def _state(
    entry: ScheduleEntry,
    last: JobRecord | None,
    problems: Sequence[SettingsProblem],
    waiting: Mapping[str, datetime],
    next_run: datetime | None,
) -> EntryState:
    if not entry.enabled:
        return "paused"
    if last is not None and last.state in ACTIVE_STATES:
        return "queued" if last.state == "queued" else "running"
    if problems:
        return "invalid"
    if entry.id in waiting:
        return "waiting"
    return "ended" if next_run is None else "scheduled"


def find_entry(settings: AppSettings, entry_id: str) -> ScheduleEntry:
    """Return the schedule's entry ``entry_id``.

    Raises
    ------
    NotFoundError
        The schedule has no such entry.
    """
    for entry in settings.schedule:
        if entry.id == entry_id:
            return entry
    raise NotFoundError(message("schedule.entry_unknown", entry=entry_id))


def checked_entry(
    registry: PluginRegistry,
    settings: AppSettings,
    data: Mapping[str, object],
    *,
    areas: Path,
) -> ScheduleEntry:
    """Return an entry a person gives, its call as the producer reads it.

    The command and the options have the producer's names now, whatever names the
    person gave; an entry of the file stays as written until it is replaced.

    Parameters
    ----------
    registry : PluginRegistry
        Producer plugins.
    settings : AppSettings
        The stores in effect.
    data : Mapping[str, object]
        The fields of the entry.
    areas : Path
        Where the areas' GeoJSON files are.

    Raises
    ------
    SettingsValidationError
        A field is missing or invalid, or the entry's run would be refused
        (``entry_problems``); each problem names its field.
    """
    entry = parse_schedule_entry(data)
    try:
        call = _checked(registry, settings, entry, areas=areas)
    except ArchiwistaError as error:
        raise SettingsValidationError([_problem(error, entry, "")]) from error
    return _with_call(entry, call)


def add_entry(
    service: SettingsService,
    registry: PluginRegistry,
    authorizer: Authorizer,
    actor: Principal,
    data: Mapping[str, object],
    *,
    areas: Path,
) -> ScheduleEntry:
    """Add an entry at the end of the schedule (``schedule.manage``).

    Raises
    ------
    PermissionDeniedError
        ``actor`` may not manage the schedule.
    ConflictError
        The schedule has an entry of that id (reason ``schedule_entry_exists``).
    SettingsValidationError
        As ``checked_entry``, or ``after`` names no entry; nothing changes.
    """
    authorizer.require(actor, "schedule.manage", target="schedule")
    entry = checked_entry(registry, service.get(), data, areas=areas)

    def change(current: AppSettings) -> AppSettings:
        if any(item.id == entry.id for item in current.schedule):
            raise ConflictError(
                message("schedule.entry_exists", entry=entry.id),
                reason="schedule_entry_exists",
                details={"entry": entry.id},
            )
        return _with_schedule(current, (*current.schedule, entry))

    previous, current = service.modify(change)
    log_schedule_change(authorizer.state, actor, previous, current)
    return entry


def replace_entry(
    service: SettingsService,
    registry: PluginRegistry,
    authorizer: Authorizer,
    actor: Principal,
    entry_id: str,
    data: Mapping[str, object],
    *,
    areas: Path,
) -> ScheduleEntry:
    """Replace the entry ``entry_id`` in its place (``schedule.manage``).

    The id stays: a body with another ``id`` is refused.

    Raises
    ------
    PermissionDeniedError
        ``actor`` may not manage the schedule.
    NotFoundError
        The schedule has no such entry.
    SettingsValidationError
        As ``checked_entry``, a body naming another id (field ``id``), or the
        change would leave an ``after`` naming no entry or a circle of them.
    """
    authorizer.require(actor, "schedule.manage", target=entry_id)
    given = {**data}
    given.setdefault("id", entry_id)
    if given["id"] != entry_id:
        raise SettingsValidationError(
            [
                SettingsProblem(
                    "invalid_value",
                    "id",
                    message("schedule.id_changed", entry=entry_id),
                )
            ]
        )
    find_entry(service.get(), entry_id)
    entry = checked_entry(registry, service.get(), given, areas=areas)

    def change(current: AppSettings) -> AppSettings:
        find_entry(current, entry_id)
        replaced = tuple(
            entry if item.id == entry_id else item for item in current.schedule
        )
        return _with_schedule(current, replaced)

    previous, current = service.modify(change)
    log_schedule_change(authorizer.state, actor, previous, current)
    return entry


def remove_entry(
    service: SettingsService,
    authorizer: Authorizer,
    actor: Principal,
    entry_id: str,
) -> None:
    """Remove the entry ``entry_id`` (``schedule.manage``); its runs stay jobs.

    Raises
    ------
    PermissionDeniedError
        ``actor`` may not manage the schedule.
    NotFoundError
        The schedule has no such entry.
    SettingsValidationError
        Another entry waits for it (``after``): change that one first.
    """
    authorizer.require(actor, "schedule.manage", target=entry_id)

    def change(current: AppSettings) -> AppSettings:
        find_entry(current, entry_id)
        kept = tuple(item for item in current.schedule if item.id != entry_id)
        return _with_schedule(current, kept)

    previous, current = service.modify(change)
    log_schedule_change(authorizer.state, actor, previous, current)


def _with_schedule(
    settings: AppSettings, entries: tuple[ScheduleEntry, ...]
) -> AppSettings:
    """Return the settings with another schedule, refusing entries that cannot stand."""
    problem = schedule_links_problem(entries)
    if problem is not None:
        raise SettingsValidationError(
            [SettingsProblem("invalid_value", "after", problem)]
        )
    return settings.model_copy(update={"schedule": entries})


def run_now(
    registry: PluginRegistry,
    settings: AppSettings,
    jobs: JobSupervisor,
    queries: IndexQueries,
    authorizer: Authorizer,
    actor: Principal,
    entry_id: str,
    *,
    visible: ProjectVisibility,
    areas: Path,
    now: datetime,
) -> JobRecord:
    """Start the entry's run now, for a person (``schedule.manage``, ``store.write``).

    The run is the entry's like a scheduled one (``params.schedule``, due
    now), so the scheduler does not start one beside it, but it is the
    person's job: it sends no alert.

    Raises
    ------
    PermissionDeniedError
        ``actor`` may not manage the schedule or write the stores.
    NotFoundError
        The schedule has no such entry, or its store is not configured.
    JobConflictError
        A run of the entry waits or runs (``details.job``).
    ArchiwistaError
        Whatever ``services.actions.start`` refuses (the producer, the
        options, offline mode).
    """
    authorizer.require(actor, "schedule.manage", target=entry_id)
    entry = find_entry(settings, entry_id)
    found = jobs.schedule_runs().get(entry_id, ())
    if found and found[0].state in ACTIVE_STATES:
        active = found[0]
        raise JobConflictError(
            message("schedule.run_active", entry=entry_id, job=active.id),
            job_id=active.id,
            kind=active.kind,
            state=active.state,
        )
    return start(
        registry,
        settings,
        jobs,
        queries,
        authorizer,
        kind="download",
        store=entry_store(settings, entry),
        calls=[_call(entry)],
        actor=actor,
        visible=visible,
        areas=areas,
        schedule=(entry.id, now.isoformat()),
    )


def check_now(
    registry: PluginRegistry,
    settings: AppSettings,
    jobs: JobSupervisor,
    queries: IndexQueries,
    authorizer: Authorizer,
    actor: Principal,
    entry_id: str,
    *,
    visible: ProjectVisibility,
    areas: Path,
) -> JobRecord:
    """Start a ``check`` job of the entry's call for a person (``schedule.manage``).

    It plans the run in the store without its effects; it is no run of the
    entry.

    Raises
    ------
    PermissionDeniedError
        ``actor`` may not manage the schedule.
    NotFoundError
        The schedule has no such entry, or its store is not configured.
    ArchiwistaError
        Whatever ``services.actions.start`` refuses.
    """
    authorizer.require(actor, "schedule.manage", target=entry_id)
    entry = find_entry(settings, entry_id)
    return start(
        registry,
        settings,
        jobs,
        queries,
        authorizer,
        kind="check",
        store=entry_store(settings, entry),
        calls=[_call(entry)],
        actor=actor,
        visible=visible,
        areas=areas,
    )


def preview_when(when: str, *, now: datetime) -> WhenPreview:
    """Read an expression of ``when``: its forms and its next elapses after ``now``.

    Raises
    ------
    SettingsValidationError
        The expression cannot be read (field ``when``).
    """
    try:
        event = parse_calendar(when)
    except CalendarError as error:
        raise SettingsValidationError(
            [SettingsProblem("invalid_value", "when", str(error))]
        ) from error
    elapses: list[datetime] = []
    moment = now
    while len(elapses) < PREVIEW_ELAPSES:
        found = event.next_after(moment)
        if found is None:
            break
        elapses.append(found)
        moment = found
    return WhenPreview(
        when=" ".join(when.split()),
        normalized=event.normalized(),
        text=describe_calendar(event),
        next_runs=tuple(elapses),
    )

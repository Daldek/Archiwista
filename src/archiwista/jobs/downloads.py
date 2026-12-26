"""Scheduled downloads: the runs of the schedule's entries (A-ADR-065).

Each table ``[[schedule]]`` of the configuration file is an entry
(``config.ScheduleEntry``): a producer's command with its options, run in a
configured store at each elapse of ``when`` (systemd's ``OnCalendar`` syntax
with a named zone, ``archiwista.jobs.oncalendar``). A run is a ``download`` job
of the ``scheduler`` through the producer's adapter and its plan
(``services.actions.start``), with the supervisor's claims, the network
limit and its rule for the jobs of one store; the job names its entry and the
elapse it was due at in ``params.schedule`` (A-ADR-065).

``RunPlanner`` decides, from the time it is given, which entries are due:

- An entry is due once an elapse of ``when`` came that it has not dealt with;
  however many elapses passed meanwhile, it runs once, for the newest.
- A run still waiting or running when the next elapse comes is not started
  twice: that elapse is skipped.
- An entry with ``after`` waits while a run of that entry waits or runs, or
  while that entry is itself due and not started yet; the entries are
  planned in the order of ``after`` (``schedule_order``), so one tick starts
  the first and the next ticks the others once it ended, whatever its
  outcome. This replaces the lock files of the host's timers.
- When the server starts, an entry whose newest run was asked for before the
  newest elapse of ``when`` missed it: with ``catch_up`` it runs once at
  once, as systemd's ``Persistent=true``; without it it waits for its next
  elapse. An entry that never ran has missed nothing.
- A paused entry (``enabled = false``) deals with its elapses without running;
  a new entry, a changed ``when`` and a resumed entry start from the time of
  the change, so a change never starts a run of the past.

A run that failed is tried once more, an hour later, unless the entry's next
elapse comes sooner (``second_try_at``, Nogat DAT-9.3): the provider's outage of
a night does not cost a day. The second try is a run of the same elapse
(``params.schedule.due``), so the job history says that it was made.

``DownloadScheduler`` runs the planner in a thread beside the scans'
``ScanScheduler``: it plans every ``tick_s`` (a minute), follows the changes
of the settings (``PUT``, ``POST`` and ``DELETE`` of ``/schedule``) and, every
``poll_s``, the request of ``archiwista schedule reload``: a file
``schedule.reload`` in Archiwista's data directory, which it removes once it
read the file's schedule again (``SettingsService.reload_schedule``). A run
the supervisor or the producer refuses (offline mode, a store that is gone,
a producer that is not installed) is logged and kept as the entry's refusal
until its next run starts.
"""

import logging
import threading
from collections.abc import Callable, Collection, Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from archiwista.auth import SCHEDULER, Principal
from archiwista.auth.authorize import Authorizer
from archiwista.auth.visibility import ALL_PROJECTS
from archiwista.config import (
    AppPaths,
    AppSettings,
    ScheduleEntry,
    SettingsService,
)
from archiwista.errors import ArchiwistaError, CommandRequestError, NotFoundError
from archiwista.index import IndexQueries
from archiwista.jobs.oncalendar import CalendarEvent, parse_calendar
from archiwista.jobs.supervisor import ACTIVE_STATES, JobRecord, JobSupervisor
from archiwista.messages import message
from archiwista.nogat_http import second_try
from archiwista.services.actions import start
from archiwista.sources import CommandCall
from archiwista.sources.registry import PluginRegistry
from archiwista.state import StateStore

logger = logging.getLogger(__name__)

# Seconds between two plannings.
TICK_S = 60.0
# Seconds between two looks for a request of ``archiwista schedule reload``.
POLL_S = 2.0
# The request of ``archiwista schedule reload`` in Archiwista's data directory.
RELOAD_REQUEST = "schedule.reload"


def reload_request(paths: AppPaths) -> Path:
    """Return the file that asks the running server to read the schedule again."""
    return paths.data_dir / RELOAD_REQUEST


def entry_store(settings: AppSettings, entry: ScheduleEntry) -> str:
    """Return the id of the configured store an entry's runs write.

    The entry's ``store``, else the first store of the settings with a store
    root of the entry's producer (Kartograf's store, Obserwator's raw root).

    Raises
    ------
    NotFoundError
        The entry names a store that is not configured.
    CommandRequestError
        No store has a store root of the producer (reason
        ``store_without_producer``, ``details.option`` ``store``).
    """
    if entry.store is not None:
        if settings.store(entry.store) is None:
            raise NotFoundError(message("api.store_not_configured", store=entry.store))
        return entry.store
    for store in settings.stores:
        if entry.producer in store.roots():
            return store.id
    raise CommandRequestError(
        message("schedule.no_store", producer=entry.producer),
        reason="store_without_producer",
        details={"option": "store"},
    )


def schedule_order(entries: Iterable[ScheduleEntry]) -> tuple[ScheduleEntry, ...]:
    """Return the entries so that each comes after the entry it waits for.

    The order of the file is kept otherwise. An ``after`` naming no entry
    (the settings refuse it) is ignored here.

    Parameters
    ----------
    entries : Iterable[ScheduleEntry]
        The entries, in the order of the file.
    """
    given = tuple(entries)
    known = {entry.id: entry for entry in given}
    ordered: list[ScheduleEntry] = []
    placed: set[str] = set()

    def place(entry: ScheduleEntry, seen: frozenset[str]) -> None:
        if entry.id in placed or entry.id in seen:
            return
        before = known.get(entry.after) if entry.after is not None else None
        if before is not None:
            place(before, seen | {entry.id})
        placed.add(entry.id)
        ordered.append(entry)

    for entry in given:
        place(entry, frozenset())
    return tuple(ordered)


@dataclass(frozen=True, slots=True)
class PlannedRun:
    """A run to start now: the entry and the elapse it is due at (UTC)."""

    entry: ScheduleEntry
    due: datetime


@dataclass(frozen=True, slots=True)
class Refusal:
    """Why the scheduler could not start a run: when it was due and the reason."""

    due: datetime
    detail: str


def second_try_at(
    entry: ScheduleEntry, run: JobRecord, before: JobRecord | None
) -> datetime | None:
    """Return when a failed run of an entry is tried once more.

    Parameters
    ----------
    entry : ScheduleEntry
        The entry of the schedule in effect.
    run : JobRecord
        Its newest run.
    before : JobRecord or None
        The run asked for before that one.

    Returns
    -------
    datetime or None
        An hour after the failure; ``None`` for a run that did not fail, that a
        person started or that was the second try itself, for a paused entry, and
        when the entry's next elapse comes no later.
    """
    if (
        not entry.enabled
        or run.actor_kind != "scheduler"
        or run.state != "failed"
        or run.finished_at is None
        or (before is not None and _due(before) == _due(run))
    ):
        return None
    ended = run.finished_at
    return second_try(ended, parse_calendar(entry.when).next_after(ended))


def _due(run: JobRecord) -> object:
    """Return the elapse a run of a schedule entry was due at, as the job names it."""
    return run.params["schedule"].get("due")


class RunPlanner:
    """Decide which entries are due, at the times it is given (see the module).

    The planner keeps, for each entry, the newest elapse it dealt with; it
    reads no clock and starts no job, so its decisions are tested with any
    time.
    """

    def __init__(self) -> None:
        self._entries: tuple[ScheduleEntry, ...] = ()
        self._events: dict[str, CalendarEvent] = {}
        self._handled: dict[str, datetime | None] = {}
        self._waiting: dict[str, datetime] = {}

    @property
    def entries(self) -> tuple[ScheduleEntry, ...]:
        """The entries planned, each after the one it waits for."""
        return self._entries

    def start(
        self,
        entries: Sequence[ScheduleEntry],
        last_asked: Mapping[str, datetime],
        *,
        now: datetime,
    ) -> None:
        """Take the schedule when the server starts.

        Parameters
        ----------
        entries : Sequence[ScheduleEntry]
            The schedule's entries.
        last_asked : Mapping[str, datetime]
            When the newest run of each entry was asked for (its job's
            ``created_at``); an entry without one never ran.
        now : datetime
            The time of the start.
        """
        self._entries = schedule_order(entries)
        self._events = {entry.id: parse_calendar(entry.when) for entry in entries}
        self._handled = {}
        self._waiting = {}
        for entry in self._entries:
            latest = self._events[entry.id].last_until(now)
            asked = last_asked.get(entry.id)
            missed = latest is not None and asked is not None and asked < latest
            if entry.enabled and entry.catch_up and missed:
                self._handled[entry.id] = asked
            else:
                self._handled[entry.id] = latest

    def replace(self, entries: Sequence[ScheduleEntry], *, now: datetime) -> None:
        """Take a changed schedule; a new, rescheduled or resumed entry starts now.

        An entry whose ``when`` and ``enabled`` are unchanged keeps what it
        dealt with, so a run waiting for its ``after`` still starts.
        """
        before = {entry.id: entry for entry in self._entries}
        self._entries = schedule_order(entries)
        self._events = {entry.id: parse_calendar(entry.when) for entry in entries}
        handled: dict[str, datetime | None] = {}
        for entry in self._entries:
            old = before.get(entry.id)
            if old is not None and (old.when, old.enabled) == (
                entry.when,
                entry.enabled,
            ):
                handled[entry.id] = self._handled.get(entry.id)
            else:
                handled[entry.id] = self._events[entry.id].last_until(now)
                self._waiting.pop(entry.id, None)
        self._handled = handled
        self._waiting = {
            key: value for key, value in self._waiting.items() if key in handled
        }

    def due(self, now: datetime, active: Collection[str]) -> tuple[PlannedRun, ...]:
        """Return the runs to start now, each after the one it waits for.

        Parameters
        ----------
        now : datetime
            The time of the planning.
        active : Collection[str]
            The entries with a run waiting or running.

        Returns
        -------
        tuple[PlannedRun, ...]
            The runs to start, in the order of ``after``; the planner counts
            each as dealt with.
        """
        planned: list[PlannedRun] = []
        pending: set[str] = set()
        started: set[str] = set()
        for entry in self._entries:
            latest = self._events[entry.id].last_until(now)
            handled = self._handled.get(entry.id)
            if latest is None or (handled is not None and latest <= handled):
                continue
            if not entry.enabled:
                self._handled[entry.id] = latest
                continue
            if entry.id in active:
                logger.info(
                    "Schedule entry %s still runs at its elapse %s: not started twice",
                    entry.id,
                    latest.isoformat(),
                )
                self._handled[entry.id] = latest
                continue
            after = entry.after
            if after is not None and (
                after in active or after in pending or after in started
            ):
                pending.add(entry.id)
                self._waiting.setdefault(entry.id, latest)
                continue
            self._handled[entry.id] = latest
            self._waiting.pop(entry.id, None)
            started.add(entry.id)
            planned.append(PlannedRun(entry, latest))
        return tuple(planned)

    def waiting(self) -> Mapping[str, datetime]:
        """Return the entries due but waiting for their ``after``, and since when."""
        return dict(self._waiting)

    def next_run(self, entry_id: str, now: datetime) -> datetime | None:
        """Return an entry's next elapse after ``now``; ``None`` when none comes."""
        event = self._events.get(entry_id)
        return None if event is None else event.next_after(now)


class DownloadScheduler:
    """Start the schedule's runs in a thread, beside the scans' scheduler.

    Parameters
    ----------
    jobs : JobSupervisor
        The started supervisor that runs the downloads.
    settings : SettingsService
        Settings in effect: the schedule and the stores.
    registry : PluginRegistry
        Producer plugins: each run is checked by its producer's adapter.
    paths : AppPaths
        Archiwista's directories: the index, the areas a call may name and
        the request of ``archiwista schedule reload``.
    authorizer : Authorizer
        Decides the scheduler's permission to write the stores.
    on_refused : Callable[[str], None] or None, optional
        Called with the id of an entry whose run could not start.
    state : StateStore or None, optional
        The action log, which gets a reload of the file (``schedule.update``
        of the scheduler); nothing is logged without it.
    tick_s : float, default 60.0
        Seconds between two plannings.
    poll_s : float, default 2.0
        Seconds between two looks for a request to read the schedule again.
    clock : Callable[[], datetime], optional
        The time of a planning, UTC; the current time by default.
    """

    def __init__(
        self,
        jobs: JobSupervisor,
        settings: SettingsService,
        registry: PluginRegistry,
        *,
        paths: AppPaths,
        authorizer: Authorizer,
        on_refused: Callable[[str], None] | None = None,
        state: StateStore | None = None,
        tick_s: float = TICK_S,
        poll_s: float = POLL_S,
        clock: Callable[[], datetime] | None = None,
    ) -> None:
        self._jobs = jobs
        self._settings = settings
        self._registry = registry
        self._paths = paths
        self._authorizer = authorizer
        self._on_refused = on_refused
        self._state = state
        self._tick_s = tick_s
        self._poll_s = poll_s
        self._clock = clock or (lambda: datetime.now(UTC))
        self._queries = IndexQueries(paths.index_file)
        self._planner = RunPlanner()
        self._lock = threading.Lock()
        self._refusals: dict[str, Refusal] = {}
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._unsubscribe: Callable[[], None] | None = None

    def start(self, *, run: bool = True) -> None:
        """Take the schedule, catch up what was missed, then plan in a thread.

        Parameters
        ----------
        run : bool, default True
            Start the thread; ``False`` leaves the plannings to ``tick``.
        """
        now = self._clock()
        reload_request(self._paths).unlink(missing_ok=True)
        runs = self._jobs.schedule_runs()
        asked = {entry: found[0].created_at for entry, found in runs.items()}
        with self._lock:
            self._planner.start(self._settings.get().schedule, asked, now=now)
        self._unsubscribe = self._settings.subscribe(self._settings_changed)
        if run:
            self._thread = threading.Thread(
                target=self._run, name="archiwista-downloads", daemon=True
            )
            self._thread.start()

    def stop(self) -> None:
        """Stop planning; runs already started go on."""
        self._stop.set()
        if self._unsubscribe is not None:
            self._unsubscribe()
            self._unsubscribe = None
        if self._thread is not None:
            self._thread.join(self._tick_s + 5)
            self._thread = None
        self._queries.close()

    def tick(self, now: datetime | None = None) -> tuple[JobRecord, ...]:
        """Plan once and start the runs due.

        Parameters
        ----------
        now : datetime or None, optional
            The time of the planning; the scheduler's clock when omitted.

        Returns
        -------
        tuple[JobRecord, ...]
            The jobs started.
        """
        moment = now or self._clock()
        entries = self._settings.get().schedule
        runs = self._jobs.schedule_runs()
        active = {
            entry
            for entry, found in runs.items()
            if found and found[0].state in ACTIVE_STATES
        }
        with self._lock:
            planned = [
                *self._planner.due(moment, active),
                *self._second_tries(entries, runs, active, moment),
            ]
        started = []
        for run in planned:
            job = self._start_run(run)
            if job is not None:
                started.append(job)
        return tuple(started)

    def _second_tries(
        self,
        entries: Sequence[ScheduleEntry],
        runs: Mapping[str, tuple[JobRecord, ...]],
        active: Collection[str],
        now: datetime,
    ) -> list[PlannedRun]:
        """Return the failed runs whose second try is due at ``now``.

        A try the supervisor or the producer refused is not asked for again, and
        one whose time passed while the server was down gives way to the elapse
        that came since. An entry waits while a run of its ``after`` goes on.
        """
        planned = []
        for entry in entries:
            run, before = (*runs.get(entry.id, ()), None, None)[:2]
            at = None if run is None else second_try_at(entry, run, before)
            if run is None or at is None or at > now or entry.after in active:
                continue
            due = datetime.fromisoformat(str(_due(run)))
            refused = self._refusals.get(entry.id)
            following = parse_calendar(entry.when).next_after(at)
            if (refused is not None and refused.due == due) or (
                following is not None and following <= now
            ):
                continue
            logger.info("Run of %s that failed is tried once more", entry.id)
            planned.append(PlannedRun(entry, due))
        return planned

    def waiting(self) -> Mapping[str, datetime]:
        """Return the entries due but waiting for their ``after``, and since when."""
        with self._lock:
            return self._planner.waiting()

    def refusals(self) -> Mapping[str, Refusal]:
        """Return the runs the scheduler could not start, by entry, until one starts."""
        with self._lock:
            return dict(self._refusals)

    def reload(self) -> bool:
        """Read the file's schedule again, as ``archiwista schedule reload`` asks.

        Returns
        -------
        bool
            Whether the file could be read; a file that cannot leaves the
            schedule in effect as it was (logged).
        """
        try:
            previous, current = self._settings.reload_schedule()
        except ArchiwistaError as error:
            logger.warning("The schedule was not read again: %s", error)
            return False
        if self._state is not None:
            log_schedule_change(self._state, SCHEDULER, previous, current)
        return True

    def _start_run(self, run: PlannedRun) -> JobRecord | None:
        """Start a planned run, or keep why it could not start."""
        entry = run.entry
        settings = self._settings.get()
        try:
            job = start(
                self._registry,
                settings,
                self._jobs,
                self._queries,
                self._authorizer,
                kind="download",
                store=entry_store(settings, entry),
                calls=[
                    CommandCall(entry.producer, entry.command, entry.call_options())
                ],
                actor=SCHEDULER,
                visible=ALL_PROJECTS,
                areas=self._paths.areas_dir,
                schedule=(entry.id, run.due.isoformat()),
            )
        except (ArchiwistaError, ValueError) as error:
            logger.warning("Scheduled run of %s not started: %s", entry.id, error)
            with self._lock:
                self._refusals[entry.id] = Refusal(run.due, str(error))
            if self._on_refused is not None:
                self._on_refused(entry.id)
            return None
        logger.info("Scheduled run of %s started as job %s", entry.id, job.id)
        with self._lock:
            self._refusals.pop(entry.id, None)
        return job

    def _run(self) -> None:
        due_at = 0.0
        while not self._stop.is_set():
            try:
                request = reload_request(self._paths)
                if request.exists():
                    self.reload()
                    request.unlink(missing_ok=True)
                if due_at <= 0:
                    self.tick()
                    due_at = self._tick_s
            except Exception:  # planning must go on
                logger.exception("Planning scheduled downloads failed")
                due_at = self._tick_s
            self._stop.wait(self._poll_s)
            due_at -= self._poll_s

    def _settings_changed(self, previous: AppSettings, current: AppSettings) -> None:
        """Take a changed schedule (an administrator's change or a reload)."""
        if previous.schedule == current.schedule:
            return
        with self._lock:
            self._planner.replace(current.schedule, now=self._clock())
            kept = {entry.id for entry in current.schedule}
            self._refusals = {
                key: value for key, value in self._refusals.items() if key in kept
            }


def log_schedule_change(
    state: StateStore, actor: Principal, previous: AppSettings, current: AppSettings
) -> None:
    """Log the entries a change of the schedule changed (``schedule.update``).

    One entry per changed schedule entry, its table before and after
    (``None``: added or removed); the alert's command as the entry
    ``schedule_alert``. A change that changed nothing writes nothing.
    """
    before = {entry.id: entry for entry in previous.schedule}
    after = {entry.id: entry for entry in current.schedule}
    for entry_id in dict.fromkeys([*before, *after]):
        old, new = before.get(entry_id), after.get(entry_id)
        if old == new:
            continue
        state.record(
            actor,
            "schedule.update",
            entry_id,
            before=None if old is None else old.model_dump(mode="json"),
            after=None if new is None else new.model_dump(mode="json"),
        )
    if previous.schedule_alert != current.schedule_alert:
        state.record(
            actor,
            "schedule.update",
            "schedule_alert",
            before=None
            if previous.schedule_alert is None
            else previous.schedule_alert.model_dump(mode="json"),
            after=None
            if current.schedule_alert is None
            else current.schedule_alert.model_dump(mode="json"),
        )

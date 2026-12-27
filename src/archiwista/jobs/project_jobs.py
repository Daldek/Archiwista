"""The jobs over a project's groups in a worker (A-ADR-049 decisions 11 and 12).

Each job reads its project and the groups its parameters name (every group
for ``None``) from the index, and works on the configured store the project
names for each producer of a group (``services.project_jobs.group_store``):

- ``verify`` (no network) hashes each pinned version's file inside its
  store's root (SHA-256 in chunks of ``HASH_CHUNK_BYTES``, no symbolic link
  out of the root): ``ok``; ``corrupt`` (other bytes); ``missing``, unless
  the index holds another present version of the pin's slot whose
  ``content_sha256`` is the pin's, then ``content_match`` with that version
  (``found``); ``no_store`` for a pin whose store is not configured. It
  changes nothing and succeeds, with ``ok`` false when it found a problem;
- ``check`` asks the source through ``ActionAdapter.check`` (its notices
  become the job's): a plan group by its calls, a local group by the call of
  each pin (``command_for_version`` through the index's ``version_calls``,
  each call asked once), and a pin added by hand to a plan group (``calls``
  ``[]``) by its own call as a local pin. Each pin is compared by its slot
  and SHA-256 (a plan group's other pins against the plans of all its
  calls): ``current``, ``newer``, ``missing``, ``removed``, ``unverifiable``,
  ``check_failed`` or ``not_checkable`` (a pin whose call the producer
  cannot rebuild, with its text: D5); a position of a plan group's calls
  without a pin is ``added``;
- ``repin`` runs the group's calls (a local group: the calls of its pins; a
  plan group: its calls and those of its hand pins) in the producer's update
  mode (``upgrade``), as written: a call's options, ``year`` included, are
  never dropped or changed (only an area file names the project's). Only
  when every call and every unit succeeded are the group's pins replaced
  under the file's lock, and only while the set is open (a set closed
  meanwhile ends the job ``partial``, no pin changed): a plan group's run
  pins by the files of its calls' runs, each naming those calls
  (``calls``), a local group's pins and a plan group's hand pins each by the
  file of its call's run at its slot (a pin whose slot no run returned
  stays); a file the run names no version of counts as its slot's current
  version after the rescan, without one the pin of its slot stays; a pin
  whose version and SHA-256 did not change keeps its ``pinned_at`` and
  ``pinned_by``, the others get the job's actor and time;
- ``restore`` runs, for the groups with pins missing from the store, their
  calls in the producer's default mode (the versions the store holds are
  kept): a missing pin whose SHA-256 returns is ``restored``, one whose
  ``content_sha256`` returns with other bytes ``content_match``, another
  ``not_restored`` (reason ``other_content`` or ``not_returned``), a pin
  without a call ``not_restorable`` with the producer's text (D5). It
  never writes the project file.

After a run the slots of its files are read again into the index, and after
an interruption the slots its progress named, as a ``download`` does. Each
function returns the job's summary and whether the job did all its work;
the worker makes a ``partial`` result of the rest (``worker._ended``).
"""

import hashlib
import itertools
import json
import time
from collections import Counter, deque
from collections.abc import Callable, Collection, Iterable, Mapping, Sequence
from contextlib import suppress
from dataclasses import asdict, dataclass, field, replace
from datetime import UTC, datetime
from pathlib import Path
from typing import TYPE_CHECKING, Any, cast

from archiwista.auth import ALL_PROJECTS, Principal
from archiwista.errors import (
    ArchiwistaError,
    CheckFailedError,
    ConflictError,
    NotFoundError,
    OfflineModeError,
    RunFailedError,
)
from archiwista.index import (
    IndexQueries,
    IndexWriter,
    PinGroupRef,
    ProjectPinRef,
    ProjectRecord,
    ProjectRef,
    VersionFacts,
)
from archiwista.index.projects import record_project
from archiwista.jobs.availability import store_unreachable
from archiwista.jobs.protocol import JobSpec, JsonObject
from archiwista.jobs.worker import (
    RESCAN_STOP_S,
    _call_error,
    _CallRun,
    _checked_plan,
    _geo,
    _plan_section,
    _rescan,
    _run_call,
    _run_scopes,
    _run_section,
)
from archiwista.messages import message, with_detail
from archiwista.projects import (
    change_project_file,
    format_time,
    group_state,
    project_area_options,
)
from archiwista.sandbox import process_work_dir
from archiwista.services.commands import (
    actions,
    current_call,
    not_rebuildable,
    version_calls,
    version_commands,
)
from archiwista.services.pins import find_group
from archiwista.services.project_jobs import (
    by_hand,
    chosen_groups,
    group_store,
    set_closed,
)
from archiwista.services.projects import project_directory
from archiwista.sources import (
    ActionAdapter,
    ActionFile,
    ActionPlan,
    CommandCall,
    JoinedCheckAdapter,
    PlanEntry,
    SourceAdapter,
)
from archiwista.sources.markers import directory_field
from archiwista.sources.registry import SourceRegistry, load_registry
from archiwista.state import StateStore

if TYPE_CHECKING:
    from archiwista.jobs.worker import Emitter

# Bytes of a pinned file read at a time while it is hashed.
HASH_CHUNK_BYTES = 1024 * 1024
# How often a job over thousands of files tells how many it has done.
PROGRESS_STEP_S = 0.25
# The calls one question to the source answers (some 30 requests of the sheets' index),
# and the most calls asked about one by one unless a person confirms: seconds each.
CALLS_TOGETHER = 500
MAX_QUESTIONS = 200
# The outline of the sheets asked about, in the job's own directory.
ASKED = "asked.geojson"
# The states of a verified pin, of a checked pin and of a restored missing pin.
VERIFY_STATUSES = ("ok", "corrupt", "missing", "content_match", "no_store")
CHECK_STATUSES = (
    "current",
    "newer",
    "missing",
    "removed",
    "unverifiable",
    "check_failed",
    "not_checkable",
)
RESTORE_STATUSES = ("restored", "content_match", "not_restored", "not_restorable")
# The check states of a pin the source could not be asked about.
_NOT_ASKED = ("check_failed", "not_checkable")

type _PinKey = tuple[str, str]


@dataclass(frozen=True, slots=True)
class _Job:
    """A project job's project, its chosen groups and the job's registry."""

    record: ProjectRecord
    groups: tuple[PinGroupRef, ...]
    registry: SourceRegistry

    @property
    def project(self) -> ProjectRef:
        """Return the project as the index lists it."""
        return self.record.project


@dataclass(slots=True)
class _GroupCalls:
    """The calls of a group, and what became of the calls of its own pins.

    ``calls`` are the distinct calls in their order: a plan group's origin
    first (``origin`` of them), then the calls of the pins that have their
    own (a local group's, a plan group's hand pins; ``of_pin`` the place of
    each such pin's call). A pin whose call the producer cannot rebuild is
    in ``refused`` with its text; one the producer refused otherwise in
    ``failed`` with the error.
    """

    calls: list[CommandCall] = field(default_factory=list)
    origin: int = 0
    of_pin: dict[_PinKey, int] = field(default_factory=dict)
    refused: dict[_PinKey, str] = field(default_factory=dict)
    failed: dict[_PinKey, ArchiwistaError] = field(default_factory=dict)


class _Stores:
    """The store and directories of each producer of a project job, read once.

    A directory is probed by its kind the first time it is used
    (``store_unavailable`` when it cannot be read).
    """

    def __init__(self, spec: JobSpec, job: _Job) -> None:
        self._spec = spec
        self._job = job
        self._probed: set[Path] = set()

    def of(self, producer: str) -> tuple[str, Path]:
        """Return the configured store of ``producer`` of the project and its root.

        The store root: the directory the producer's commands write
        (Obserwator's raw root, A-ADR-056).
        """
        store = group_store(self._job.project, producer)
        return store, self._reachable(store, producer, producer)

    def root(self, store: str, producer: str, path: str) -> Path:
        """Return the directory of a configured store a producer's path lies in.

        The producer's store root or its data root (A-ADR-056), probed once.
        """
        return self._reachable(store, producer, directory_field(producer, path))

    def _reachable(self, store: str, producer: str, field: str) -> Path:
        """Return a store's directory of a settings field, probed once."""
        config = self._spec.settings.store(store)
        directory = None if config is None else config.directory(field)
        if directory is None:
            raise NotFoundError(message("api.store_not_configured", store=store))
        root = directory.path
        if root not in self._probed:
            state = self._job.registry.probe(producer, root, data=directory.data)
            refused = store_unreachable(state, root, indexed=True)
            if refused is not None:
                raise refused
            self._probed.add(root)
        return root


def verify(spec: JobSpec, emit: "Emitter") -> tuple[JsonObject, bool]:
    """Hash the pinned files of a project's groups; report each pin's state."""
    started = time.perf_counter()
    job = _job(spec)
    stores = _Stores(spec, job)
    total = sum(len(group.pins) for group in job.groups)
    rows: list[JsonObject] = []
    with IndexQueries(spec.index_path) as queries:
        for group in job.groups:
            for pin in group.pins:
                status, found = "no_store", None
                if pin.store is not None:
                    root = stores.root(pin.store, pin.producer, pin.version)
                    status, found = _verified(queries, root, pin)
                rows.append(_pin_row(group, pin, status=status, found=found))
                emit.progress(len(rows), total)
    counts = _counts(VERIFY_STATUSES, rows)
    ok = counts["ok"] == len(rows)
    summary: JsonObject = {
        **_head(job),
        "ok": ok,
        "counts": counts,
        "pins": rows,
        "seconds": _seconds(started),
    }
    return summary, True


def check(spec: JobSpec, emit: "Emitter") -> tuple[JsonObject, bool]:
    """Compare the pins of a project's groups with what the source has now.

    Ends ``partial`` when some pins could not be asked about; fails
    (``CheckFailedError``) when none could.
    """
    _require_online(spec)
    started = time.perf_counter()
    job = _job(spec)
    stores = _Stores(spec, job)
    rows: list[JsonObject] = []
    added: list[JsonObject] = []
    sections: list[JsonObject] = []
    errors: list[ArchiwistaError] = []
    for group in job.groups:
        calls = _group_calls(spec, job, stores, group, group.pins)
        plans, asked = _plans(spec, job, stores, calls.calls, emit, group=group.name)
        sections += [{**section, "group": group.name} for section, _ in asked]
        errors += [error for _, error in asked if error is not None]
        found = _Entries()
        rows += [_checked_pin(group, pin, calls, plans, found) for pin in group.pins]
        if group.origin == "plan":
            pinned = {_slot(pin) for pin in group.pins}
            for entry in _entries(plans[: calls.origin]).values():
                if entry.path not in pinned:
                    added.append(
                        {
                            "group": group.name,
                            "unit": entry.unit,
                            "path": entry.path,
                            "available_label": entry.available_label,
                        }
                    )
    not_asked = [row for row in rows if row["status"] in _NOT_ASKED]
    if rows and len(not_asked) == len(rows):
        text = message("job.project_check_failed", count=len(rows))
        why = not_asked[0]["detail"] or (errors[0].message if errors else None)
        raise CheckFailedError(with_detail(text, why))
    if not rows and errors and len(errors) == len(sections):
        raise errors[0]
    ok = not not_asked and not errors
    summary: JsonObject = {
        **_head(job),
        "ok": ok,
        "counts": _counts(CHECK_STATUSES, rows),
        "pins": rows,
        "added": added,
        "calls": sections,
        "seconds": _seconds(started),
    }
    return summary, ok


def _plans(
    spec: JobSpec,
    job: _Job,
    stores: _Stores,
    calls: Sequence[CommandCall],
    emit: "Emitter",
    *,
    group: str,
) -> tuple[list[ActionPlan | None], list[tuple[JsonObject, ArchiwistaError | None]]]:
    """Ask the source about ``calls``: the plan of each, and what was asked.

    Calls one question answers (``JoinedCheckAdapter``) are asked in groups of
    ``CALLS_TOGETHER`` and share its plan. A question refused for want of data is asked
    again in halves, so that one withdrawn sheet does not hide the others; one the
    source did not answer is not. A call without an answer has no plan (``None``).
    The section of a shared question has the line of its first call and ``calls``, how
    many it answers.

    Raises
    ------
    ConflictError
        More than ``MAX_QUESTIONS`` calls are asked about one by one, and nobody has
        confirmed so many (``many_questions``).
    """
    waiting = deque(_questions(job, calls))
    single = 0
    plans: list[ActionPlan | None] = [None] * len(calls)
    asked: list[tuple[JsonObject, ArchiwistaError | None]] = []
    work = process_work_dir(spec.app_paths)
    while waiting:
        alone = sum(len(places) == 1 for places in waiting)
        _require_confirmed(spec, single + alone, group)
        places = waiting.popleft()
        single += len(places) == 1
        first = calls[places[0]]
        adapter = actions(job.registry, first.producer)
        _, root = stores.of(first.producer)
        call = first
        if len(places) > 1:
            joining = cast(JoinedCheckAdapter, adapter)
            call = joining.together([calls[place] for place in places], work / ASKED)
        plan, refused = None, None
        try:
            plan = _checked_plan(adapter, call, root, emit)
        except ArchiwistaError as error:
            if len(places) > 1 and error.code != "source_unavailable":
                half = len(places) // 2
                waiting.extendleft((places[half:], places[:half]))
                continue
            refused = error
        for place in places:
            plans[place] = plan
        line = adapter.format(replace(first, run={"root": str(root)}))
        section = _plan_section(first, line, plan=plan, error=refused)
        asked.append(({**section, "calls": len(places)}, refused))
        emit.progress(len(asked), len(asked) + len(waiting), group=group)
    return plans, asked


def _require_confirmed(spec: JobSpec, count: int, group: str) -> None:
    """Refuse to ask the source ``count`` times one by one unless a person said so.

    With the job's own ``many_questions``, or by the plan it confirms (``plan_job``).

    Raises
    ------
    ConflictError
        More than ``MAX_QUESTIONS`` (``many_questions``, ``details.count``).
    """
    if count <= MAX_QUESTIONS:
        return
    if spec.params.get("many_questions") or spec.params.get("plan_job"):
        return
    raise ConflictError(
        message("job.many_questions", count=count, group=group),
        reason="many_questions",
        details={"count": count, "limit": MAX_QUESTIONS, "group": group},
    )


def _questions(job: _Job, calls: Sequence[CommandCall]) -> list[tuple[int, ...]]:
    """Return the places of the calls each question to the source answers, in order."""
    found: list[tuple[int, ...]] = []
    alike: dict[tuple[str, str], list[int]] = {}
    for place, call in enumerate(calls):
        adapter = actions(job.registry, call.producer)
        key = (
            adapter.asked_together(call)
            if isinstance(adapter, JoinedCheckAdapter)
            else None
        )
        if key is None:
            found.append((place,))
        else:
            alike.setdefault((call.producer, key), []).append(place)
    for places in alike.values():
        found += itertools.batched(places, CALLS_TOGETHER)
    return sorted(found)


class _Entries:
    """The positions of plans by path, read once for the pins that share the plans."""

    def __init__(self) -> None:
        self._found: dict[tuple[int, ...], dict[str, PlanEntry]] = {}

    def of(self, plans: Sequence[ActionPlan | None]) -> dict[str, PlanEntry]:
        """Return ``_entries`` of the plans, which outlive this object."""
        key = tuple(id(plan) for plan in plans)
        if key not in self._found:
            self._found[key] = _entries(plans)
        return self._found[key]


def repin(spec: JobSpec, emit: "Emitter") -> tuple[JsonObject, bool]:
    """Run one group's calls in update mode; replace its pins on a whole success.

    A run some of whose calls or units failed changes no pin and ends
    ``partial`` (the downloaded versions stay in the store); one none of
    whose calls succeeded fails with the error of its first. A set closed
    while the calls ran keeps its pins: the job ends ``partial`` with that
    refusal (``set_closed``) as its ``error``.
    """
    _require_online(spec)
    started = time.perf_counter()
    job = _job(spec)
    (group,) = job.groups
    stores = _Stores(spec, job)
    calls = _group_calls(spec, job, stores, group, group.pins)
    for key, text in calls.refused.items():
        # Checked when the job started; the index may have learnt it since.
        raise not_rebuildable(key[0], key[1], text)
    for error in calls.failed.values():
        raise error
    wanted = _outdated(spec, job, stores, group, calls, emit)
    runs, sections, rescanned = _run_calls(
        spec, job, stores, group, calls.calls, emit, upgrade=True, only=wanted
    )
    errors = [run.error for run, _ in runs if run.error is not None]
    if runs and len(errors) == len(runs):
        raise errors[0]
    files = [(run.place, call, file) for run, call in runs for file in _files(run)]
    head: JsonObject = {
        "project": job.project.key,
        "group": group.name,
        "calls": sections,
        "files": [{**asdict(file), "call": place} for place, _, file in files],
        "rescanned": rescanned,
    }
    unchanged: JsonObject = {
        **head,
        "status": "unchanged",
        "written": False,
        "pins": {"kept": 0, "new": 0, "dropped": 0},
    }
    if not all(run.status() == "ok" for run, _ in runs):
        return {**unchanged, "seconds": _seconds(started)}, False
    try:
        counts = _replace_pins(spec, job, stores, group, calls, files, emit)
    except ConflictError as error:
        if error.details.get("reason") != "set_closed":
            raise
        refused = {**unchanged, "error": _call_error(error)}
        return {**refused, "seconds": _seconds(started)}, False
    status = "replaced" if counts["new"] or counts["dropped"] else "unchanged"
    summary: JsonObject = {
        **head,
        "status": status,
        "written": True,
        "pins": counts,
        "seconds": _seconds(started),
    }
    return summary, True


def restore(spec: JobSpec, emit: "Emitter") -> tuple[JsonObject, bool]:
    """Download the missing pins of a project's groups again, in default mode.

    Ends ``partial`` when some missing pins were not restored, and fails
    (``RunFailedError``) when none was restored or matched by content.
    """
    _require_online(spec)
    started = time.perf_counter()
    job = _job(spec)
    stores = _Stores(spec, job)
    rows: list[JsonObject] = []
    sections: list[JsonObject] = []
    rescanned = 0
    for group in job.groups:
        missing = [pin for pin in group.pins if pin.state == "missing"]
        if not missing:
            continue
        # A plan group's calls run only for its run pins; a hand pin's own.
        calls = _group_calls(
            spec,
            job,
            stores,
            group,
            missing,
            origin=any(not by_hand(pin) for pin in missing),
        )
        runs, ran, read = _run_calls(spec, job, stores, group, calls.calls, emit)
        sections += ran
        rescanned += read
        with IndexQueries(spec.index_path) as queries:
            rows += [_restored_pin(queries, group, pin, calls, runs) for pin in missing]
    counts = _counts(RESTORE_STATUSES, rows)
    if rows and not counts["restored"] and not counts["content_match"]:
        detail = next((row["detail"] for row in rows if row["detail"]), None)
        text = message("job.project_restore_failed", count=len(rows))
        raise RunFailedError(with_detail(text, detail))
    ok = counts["restored"] == len(rows)
    summary: JsonObject = {
        **_head(job),
        "ok": ok,
        "counts": counts,
        "pins": rows,
        "calls": sections,
        "rescanned": rescanned,
        "seconds": _seconds(started),
    }
    return summary, ok


def export(spec: JobSpec, emit: "Emitter") -> tuple[JsonObject, bool]:
    """Copy the pinned versions of a project's groups into an export (no network).

    A cancelled job leaves the export of that name as it was; its half-written
    copy goes with the next export of the project (``write_export``).
    """
    from archiwista.services.projects import write_project_export

    started = time.perf_counter()
    job = _job(spec)
    told = 0.0

    def copied(done: int, total: int) -> None:
        nonlocal told
        now = time.perf_counter()
        if done == total or now - told >= PROGRESS_STEP_S:
            told = now
            emit.progress(done, total)

    with IndexQueries(spec.index_path) as queries:
        written = write_project_export(
            spec.settings,
            queries,
            job.registry,
            StateStore(spec.app_paths.state_file),
            job.project,
            job.groups,
            name=str(spec.params["name"]),
            with_zip=bool(spec.params["zip"]),
            actor=Principal(
                id=spec.actor,
                kind=spec.actor_kind,
                roles=frozenset(),
                groups=frozenset(),
                session=spec.session,
            ),
            on_file=copied,
        )
    summary: JsonObject = {
        **_head(job),
        "name": written.export.name,
        "zip": written.export.zip,
        "copied": written.export.versions,
        "skipped": {"no_store": written.no_store, "missing": written.missing},
        "seconds": _seconds(started),
    }
    return summary, True


def _job(spec: JobSpec) -> _Job:
    """Return the project of a job as the index holds it, with its chosen groups.

    Raises
    ------
    NotFoundError
        The index no longer holds the project (a scan dropped it), or one of
        its groups.
    """
    key = str(spec.params["project"])
    with IndexQueries(spec.index_path) as queries:
        record = queries.project(key, visible=ALL_PROJECTS)
    if record is None:
        raise NotFoundError(message("project.not_found", project=key))
    names = spec.params.get("groups")
    groups = chosen_groups(record, None if names is None else [str(n) for n in names])
    return _Job(record, groups, load_registry(cache_dir=spec.cache_dir))


def _require_online(spec: JobSpec) -> None:
    if spec.settings.offline:
        raise OfflineModeError(message("job.offline_mode"))


def _head(job: _Job) -> JsonObject:
    return {"project": job.project.key, "groups": [g.name for g in job.groups]}


def _seconds(started: float) -> float:
    return round(time.perf_counter() - started, 3)


def _counts(statuses: Sequence[str], rows: Iterable[JsonObject]) -> dict[str, int]:
    """Return the number of rows of each status, every status named."""
    found = Counter(str(row["status"]) for row in rows)
    return {status: found[status] for status in statuses}


def _slot(pin: ProjectPinRef) -> str:
    """Return the standard path of a pin's slot; its version's path unindexed."""
    return pin.slot or pin.version


def _pin_row(group: PinGroupRef, pin: ProjectPinRef, **state: object) -> JsonObject:
    return {
        "group": group.name,
        "producer": pin.producer,
        "version": pin.version,
        **state,
    }


def _verified(
    queries: IndexQueries, root: Path, pin: ProjectPinRef
) -> tuple[str, str | None]:
    """Return the state of one pin in the store, and the version that matched."""
    digest = _file_sha256(root, pin.version)
    if digest == pin.sha256:
        return "ok", None
    if digest is not None:
        return "corrupt", None
    found = _content_match(queries, pin)
    return ("missing", None) if found is None else ("content_match", found)


def _file_sha256(root: Path, version: str) -> str | None:
    """Return the SHA-256 of a version's file; ``None`` without one in the root."""
    try:
        path = (root / version).resolve(strict=True)
    except (OSError, RuntimeError):
        return None
    if not path.is_relative_to(root.resolve()) or not path.is_file():
        return None
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        while chunk := stream.read(HASH_CHUNK_BYTES):
            digest.update(chunk)
    return digest.hexdigest()


def _content_match(queries: IndexQueries, pin: ProjectPinRef) -> str | None:
    """Return another present version of the pin's slot holding its content."""
    if pin.content_sha256 is None or pin.store is None:
        return None
    for fact in queries.slot_versions(pin.store, _slot(pin)):
        if fact.path != pin.version and fact.content_sha256 == pin.content_sha256:
            return fact.path
    return None


def _group_calls(
    spec: JobSpec,
    job: _Job,
    stores: _Stores,
    group: PinGroupRef,
    pins: Sequence[ProjectPinRef],
    *,
    origin: bool = True,
) -> _GroupCalls:
    """Return a group's calls: a plan group's origin, then its own pins' calls.

    A plan group's calls come first (with ``origin``) as the file writes
    them, under the names their producer has now (``current_call``), only a call
    naming its area's GeoJSON in the project's ``obszary/`` (A-ADR-035 erratum 2)
    naming it in the project directory: no other option, ``year`` included, is
    dropped or changed. A pin of a
    local group and a pin added by hand to a plan group have their own call:
    from the index's ``version_calls`` of the installed producer, else from
    the producer (``command_for_version``), whose answer is kept; a call
    already among the calls is not asked twice.
    """
    found = _GroupCalls()
    places: dict[str, int] = {}
    if group.origin == "plan":
        if origin:
            directory = project_directory(job.project, spec.settings)
            found.calls = [
                current_call(
                    job.registry.adapter(call.producer),
                    replace(
                        call, options=project_area_options(call.options, directory)
                    ),
                )
                for call in group.calls
            ]
            found.origin = len(found.calls)
            for place, call in enumerate(found.calls):
                places.setdefault(_same_call(call), place)
        own = [pin for pin in pins if by_hand(pin)]
    else:
        own = list(pins)
    if not own:
        return found
    with (
        IndexQueries(spec.index_path) as queries,
        IndexWriter(spec.index_path) as writer,
    ):
        for producer in dict.fromkeys(pin.producer for pin in own):
            adapter = version_commands(job.registry, producer)
            installed = job.registry.state(producer).package_version or ""
            store = group_store(job.project, producer)
            mine = [pin for pin in own if pin.producer == producer]
            roots: dict[Path, list[str]] = {}
            for pin in mine:
                root = stores.root(store, producer, pin.version)
                roots.setdefault(root, []).append(pin.version)
            for root, versions in roots.items():
                # Read together first; one that fails is told by its own turn below.
                for paths in itertools.batched(versions, CALLS_TOGETHER):
                    with suppress(ArchiwistaError):
                        version_calls(
                            adapter,
                            installed,
                            queries,
                            writer,
                            store=store,
                            root=root,
                            paths=paths,
                        )
            for pin in mine:
                key = (pin.producer, pin.version)
                root = stores.root(store, producer, pin.version)
                try:
                    answer = version_calls(
                        adapter,
                        installed,
                        queries,
                        writer,
                        store=store,
                        root=root,
                        paths=(pin.version,),
                    )[pin.version]
                except ArchiwistaError as error:
                    found.failed[key] = error
                    continue
                if answer.call is None:
                    found.refused[key] = answer.refusal or ""
                    continue
                same = _same_call(answer.call)
                if same not in places:
                    places[same] = len(found.calls)
                    found.calls.append(answer.call)
                found.of_pin[key] = places[same]
    return found


def _same_call(call: CommandCall) -> str:
    """Return what tells a call apart: its producer, command and options."""
    return json.dumps([call.producer, call.command, dict(call.options)], sort_keys=True)


def _own_runs[Item](
    group: PinGroupRef, pin: ProjectPinRef, calls: _GroupCalls, items: Sequence[Item]
) -> list[Item]:
    """Return the plans or runs (in the order of ``calls``) a pin is judged by.

    A plan group's pin by all its calls' (the set's union), a local pin and
    a hand pin by its own call's, none without one.
    """
    if group.origin == "plan" and not by_hand(pin):
        return list(items[: calls.origin])
    place = calls.of_pin.get((pin.producer, pin.version))
    return [] if place is None else [items[place]]


def _entries(plans: Iterable[ActionPlan | None]) -> dict[str, PlanEntry]:
    """Return the positions of the plans by path, the first of a path kept."""
    found: dict[str, PlanEntry] = {}
    for plan in plans:
        for entry in () if plan is None else plan.entries:
            found.setdefault(entry.path, entry)
    return found


def _checked_pin(
    group: PinGroupRef,
    pin: ProjectPinRef,
    calls: _GroupCalls,
    plans: Sequence[ActionPlan | None],
    entries: _Entries,
) -> JsonObject:
    """Return the state of one pin against the plans of its group's calls.

    The row names the pin by producer, version and pinned SHA-256, so a
    re-pin or a restore that confirms this check's plan knows the group's
    pins did not change since (``services.project_jobs.start``).
    """
    key = (pin.producer, pin.version)
    entry: PlanEntry | None = None
    detail: str | None = None
    if key in calls.refused:
        status, detail = "not_checkable", calls.refused[key]
    elif key in calls.failed:
        status, detail = "check_failed", calls.failed[key].message
    elif pin.state == "missing":
        status = "missing"
    else:
        own = _own_runs(group, pin, calls, plans)
        entry = entries.of(own).get(_slot(pin))
        if entry is None:
            asked = [plan for plan in own if plan is not None]
            status = "removed" if len(asked) == len(own) and own else "check_failed"
        elif entry.status == "check_failed":
            status, detail = "check_failed", entry.error
        elif entry.status == "unverifiable":
            status = "unverifiable"
        elif entry.status == "current" and pin.is_current:
            status = "current"
        else:
            status = "newer"
    return {
        **_pin_row(group, pin, status=status),
        "sha256": pin.sha256,
        "unit": pin.unit,
        "path": _slot(pin),
        "pinned_label": pin.label,
        "available_label": None if entry is None else entry.available_label,
        "detail": detail,
    }


def _outdated(
    spec: JobSpec,
    job: _Job,
    stores: _Stores,
    group: PinGroupRef,
    calls: _GroupCalls,
    emit: "Emitter",
) -> set[int]:
    """Return the places of the calls a re-pin runs: not those with nothing newer.

    The calls of the group's origin always run. Those of single pins, when one question
    answers many of them, are asked about first, and a pin that is the newest keeps
    its version without a run of its own.
    """
    every = set(range(len(calls.calls)))
    own = calls.calls[calls.origin :]
    if len(_questions(job, own)) == len(own):
        return every
    plans, _ = _plans(spec, job, stores, own, emit, group=group.name)
    answers = [*([None] * calls.origin), *plans]
    entries = _Entries()
    for pin in group.pins:
        place = calls.of_pin.get((pin.producer, pin.version))
        if place is None or place < calls.origin:
            continue
        row = _checked_pin(group, pin, calls, answers, entries)
        if row["status"] == "current":
            every.discard(place)
    return every


def _run_calls(
    spec: JobSpec,
    job: _Job,
    stores: _Stores,
    group: PinGroupRef,
    calls: Sequence[CommandCall],
    emit: "Emitter",
    *,
    upgrade: bool = False,
    only: Collection[int] | None = None,
) -> tuple[list[tuple[_CallRun, CommandCall]], list[JsonObject], int]:
    """Run a group's calls, then read the slots of their files again.

    ``only``: the places of the calls to run, ``None`` for all.

    Returns each call's run with its call, the sections of the summary and
    the number of units read again. When the job is interrupted the slots
    the runs wrote or named are read again within ``RESCAN_STOP_S``.
    """
    _require_confirmed(spec, len(calls if only is None else only), group.name)
    runs: list[tuple[_CallRun, CommandCall]] = []
    sections: list[JsonObject] = []

    def rescan(timeout_s: float | None) -> int:
        read = 0
        for producer in dict.fromkeys(call.producer for _, call in runs):
            store, root = stores.of(producer)
            adapter = actions(job.registry, producer)
            reader = job.registry.adapter(producer)
            own = [run for run, call in runs if call.producer == producer]
            read += _rescan(
                spec,
                reader,
                store,
                _scopes_of(adapter, reader, root, own),
                emit,
                timeout_s=timeout_s,
                geo=_geo(job.registry),
            )
        return read

    try:
        for place, call in enumerate(calls):
            if only is not None and place not in only:
                continue
            adapter = actions(job.registry, call.producer)
            _, root = stores.of(call.producer)
            run = _CallRun(place, None)
            runs.append((run, call))
            _run_call(
                adapter, call, root, run, calls=len(calls), emit=emit, upgrade=upgrade
            )
            line = adapter.format(replace(call, run={"root": str(root)}))
            section = _run_section(
                call, line, run.status(), error=run.error, result=run.result
            )
            sections.append({**section, "group": group.name})
    except BaseException:
        rescan(RESCAN_STOP_S)
        raise
    return runs, sections, rescan(None)


def _scopes_of(
    adapter: ActionAdapter,
    reader: SourceAdapter,
    root: Path,
    runs: Sequence[_CallRun],
) -> Callable[[], Mapping[str | None, Sequence[str] | None]]:
    return lambda: _run_scopes(adapter, reader, root, runs)


def _files(run: _CallRun) -> tuple[ActionFile, ...]:
    return () if run.result is None else run.result.files


def _restored_pin(
    queries: IndexQueries,
    group: PinGroupRef,
    pin: ProjectPinRef,
    calls: _GroupCalls,
    runs: Sequence[tuple[_CallRun, CommandCall]],
) -> JsonObject:
    """Return what became of one missing pin after its group's runs."""
    key = (pin.producer, pin.version)
    if key in calls.refused:
        return _pin_row(
            group, pin, status="not_restorable", reason=None, detail=calls.refused[key]
        )
    if key in calls.failed:
        error = calls.failed[key]
        return _pin_row(
            group,
            pin,
            status="not_restored",
            reason="not_returned",
            detail=error.message,
        )
    own = _own_runs(group, pin, calls, runs)
    returned = [
        file for run, _ in own for file in _files(run) if file.path == _slot(pin)
    ]
    facts = _facts(queries, pin.store, [pin.version, *_versions(returned)])
    again = facts.get(pin.version)
    if (again is not None and again.present and again.sha256 == pin.sha256) or any(
        file.version_path == pin.version and file.sha256 == pin.sha256
        for file in returned
    ):
        return _pin_row(group, pin, status="restored", reason=None, detail=None)
    for file in returned:
        fact = facts.get(file.version_path or "")
        if (
            pin.content_sha256 is not None
            and fact is not None
            and fact.content_sha256 == pin.content_sha256
        ):
            return _pin_row(
                group,
                pin,
                status="content_match",
                reason=None,
                detail=None,
                found=file.version_path,
            )
    errors = [run.error for run, _ in own if run.error is not None]
    return _pin_row(
        group,
        pin,
        status="not_restored",
        reason="other_content" if returned else "not_returned",
        detail=None if returned or not errors else errors[0].message,
    )


def _versions(files: Iterable[ActionFile]) -> list[str]:
    return [file.version_path for file in files if file.version_path is not None]


def _facts(
    queries: IndexQueries, store: str | None, paths: Sequence[str]
) -> dict[str, VersionFacts]:
    return {} if store is None else queries.version_facts(store, paths)


def _replace_pins(
    spec: JobSpec,
    job: _Job,
    stores: _Stores,
    group: PinGroupRef,
    calls: _GroupCalls,
    files: Sequence[tuple[int, CommandCall, ActionFile]],
    emit: "Emitter",
) -> dict[str, int]:
    """Write the group's pins of a re-pin that wholly succeeded; return the counts.

    Under the file's lock, while the set is open: a plan group's run pins
    become the files of its calls' runs, each naming the calls whose runs
    returned it (``calls``); a local group's pins and a plan group's hand
    pins each the file of its own call's run at its slot (one without
    stays; a hand pin keeps ``calls`` ``[]``). A file the run names no
    version of is its slot's current version after the rescan, as for a
    download's pins; without one the pin of its slot stays. A pin of the
    same version and SHA-256 is kept as the file holds it.

    Raises
    ------
    ConflictError
        The set was closed meanwhile (``set_closed``): no pin changes.
    NotFoundError
        The group is gone.
    """
    moment = format_time(datetime.now(UTC).replace(microsecond=0))
    # Each run's files by slot, a file without a version as its slot's current one.
    by_place: dict[int, dict[str, ActionFile | None]] = {}
    producer_of: dict[int, str] = {}
    contents: dict[tuple[str, str], str | None] = {}
    with IndexQueries(spec.index_path) as queries:
        for place, call, file in files:
            store, _ = stores.of(call.producer)
            producer_of[place] = call.producer
            found = by_place.setdefault(place, {})
            if file.path not in found:
                found[file.path] = (
                    file
                    if file.version_path is not None
                    else _current_file(queries, store, file)
                )
        for producer in dict.fromkeys(producer_of.values()):
            store, _ = stores.of(producer)
            versions = [
                file.version_path
                for place, found in by_place.items()
                if producer_of[place] == producer
                for file in found.values()
                if file is not None and file.version_path is not None
            ]
            for path, fact in queries.version_facts(store, versions).items():
                contents[(producer, path)] = fact.content_sha256
    # A plan group's calls by slot: the slot's first file and the calls that
    # returned it.
    run_slots: dict[str, tuple[ActionFile | None, list[int]]] = {}
    for place in range(calls.origin):
        for path, returned in by_place.get(place, {}).items():
            first, places = run_slots.get(path, (None, []))
            run_slots[path] = (first or returned, [*places, place])
    slots = {(pin.producer, pin.version): _slot(pin) for pin in group.pins}

    def pin_of(producer: str, file: ActionFile) -> dict[str, Any]:
        version = str(file.version_path)
        pin: dict[str, Any] = {
            "producer": producer,
            "version": version,
            "sha256": file.sha256,
        }
        content = contents.get((producer, version))
        if content is not None:
            pin["content_sha256"] = content
        pin.update(
            size_bytes=file.size_bytes,
            unit=file.unit,
            label=file.label,
            pinned_at=moment,
            pinned_by=spec.actor,
        )
        return pin

    counts = {"kept": 0, "new": 0, "dropped": 0}

    def change(data: dict[str, Any]) -> None:
        target = find_group(data, group.name)
        if target is None:
            raise NotFoundError(
                message(
                    "project.group_not_found", project=job.project.key, group=group.name
                ),
                reason="group_not_found",
                details={"group": group.name},
            )
        if group_state(target) != "open":
            raise set_closed(str(target["name"]))
        old: list[dict[str, Any]] = target["pins"]
        held = {(item["producer"], item["version"]): item for item in old}
        plan = group.origin == "plan" and group.producer is not None
        chosen: list[dict[str, Any]] = []
        if plan and group.producer is not None:
            for path, (file, places) in run_slots.items():
                if file is not None:
                    found = _kept_or_new(held, group.producer, file, pin_of)
                    chosen.append(_with_calls(found, places))
                    continue
                chosen.extend(
                    _with_calls(item, places)
                    for item in old
                    if item.get("calls") != []
                    and slots.get((item["producer"], item["version"])) == path
                )
        for item in old:
            if plan and item.get("calls") != []:
                continue
            key = (item["producer"], item["version"])
            place = calls.of_pin.get(key)
            file = (
                None
                if place is None
                else by_place.get(place, {}).get(slots.get(key, key[1]))
            )
            new = item if file is None else _kept_or_new(held, key[0], file, pin_of)
            chosen.append(_with_calls(new, []) if plan else new)
        pins: dict[tuple[str, str], dict[str, Any]] = {}
        for item in chosen:
            pins.setdefault((item["producer"], item["version"]), item)
        before = {(item["producer"], item["version"], item["sha256"]) for item in old}
        counts["kept"] = sum(
            1
            for item in pins.values()
            if (item["producer"], item["version"], item["sha256"]) in before
        )
        counts["new"] = len(pins) - counts["kept"]
        counts["dropped"] = sum(1 for key in held if key not in pins)
        target["pins"] = list(pins.values())

    directory = project_directory(job.project, spec.settings)
    change_project_file(directory, change)
    try:
        with IndexWriter(spec.index_path) as writer:
            record_project(
                writer,
                StateStore(spec.app_paths.state_file),
                directory,
                stores=spec.settings.stores,
                host_store=spec.settings.derived.store,
                geo=_geo(job.registry),
            )
    except (ArchiwistaError, OSError, ValueError) as error:
        # The file holds the new pins; the next scan reads it again.
        text = with_detail(message("job.project_not_indexed"), str(error))
        emit.notice("warning", "project_not_indexed", text)
    return counts


def _with_calls(pin: dict[str, Any], places: Iterable[int]) -> dict[str, Any]:
    """Return a plan group's pin naming the places of its calls (``[]``: by hand)."""
    return {**pin, "calls": sorted(set(places))}


def _kept_or_new(
    held: Mapping[tuple[str, str], dict[str, Any]],
    producer: str,
    file: ActionFile,
    pin_of: Callable[[str, ActionFile], dict[str, Any]],
) -> dict[str, Any]:
    """Return the file's pin as the group holds it, else a new one."""
    item = held.get((producer, str(file.version_path)))
    if item is not None and item.get("sha256") == file.sha256:
        return item
    return pin_of(producer, file)


def _current_file(
    queries: IndexQueries, store: str, file: ActionFile
) -> ActionFile | None:
    """Return a run's file without a version path as its slot's current version.

    ``None`` when the index holds no current version of the slot with a
    SHA-256.
    """
    current = queries.current_version_at(store, file.path)
    if current is None or current.sha256 is None:
        return None
    size = file.size_bytes if current.size_bytes is None else current.size_bytes
    return replace(
        file,
        sha256=current.sha256,
        size_bytes=size,
        label=current.label,
        version_path=current.path,
    )

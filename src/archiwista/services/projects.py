"""Projects as people see them: groups, pinned versions and problems.

A project is its directory holding ``archiwista-project.json``, Archiwista's
own file (A-ADR-049). ``project_detail`` answers from the index (``GET
/projects/{id}``) with the principal's ``ProjectVisibility`` (A-ADR-029): a
project they do not see is unknown to them (``None``, ``404``).
``project_lines`` gives the lines the providers' terms require with the
data that projects pin (A-ADR-055), for the list and the card.

``create_project``, ``update_project``, ``set_area`` and ``set_store`` write
the file under its lock (``archiwista.projects.change_project_file``), then
record the project in the index at once, as a scan reads it. A change of a
project needs ``project.write`` (its owner or an administrator); a new
project, in a directory where none is yet, ``project.create`` (any person or
their agent), and an account that creates one (a ``user``, or an ``agent``
of one) owns it (A-ADR-049 decision 6). Each change is logged
(``project.create``, ``project.update``, ``project.area``,
``project.store``, A-ADR-047). ``delete_project`` removes a project from
Archiwista, never its data: what Archiwista wrote in its directory, its
rows of the index and its access entry (``project.delete``, A-ADR-049
decision 16). ``export_project`` writes an export ``exports/<name>/``
(``eksport/`` in a project in 0.5.0's names) and its zip from the pins, a
change of the project too (``project.export``); ``project_exports`` lists
the exports and ``project_export_zip`` finds an export's zip for whoever
sees the project (A-ADR-049 decision 13). A new project, in the English
names of 0.5.1 (A-ADR-062), lies where a scan
finds it, below a configured project directory. None of them uses the
network or writes a store. ``project_directory`` gives a project's
directory, refused when it or its file left the project directories.
"""

import os
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path, PurePath, PurePosixPath
from typing import Any

from archiwista import attribution
from archiwista.auth import (
    LOCAL_PRINCIPAL_ID,
    Principal,
    ProjectVisibility,
    access_key,
)
from archiwista.auth.authorize import Authorizer
from archiwista.config import AppSettings, StoreConfig
from archiwista.errors import (
    CommandRequestError,
    ConflictError,
    JobConflictError,
    NotFoundError,
    PathOutsideRootError,
    ProjectFileError,
    ProjectFileWriteError,
    SourceStateError,
)
from archiwista.index import (
    AreaRecord,
    IndexQueries,
    IndexWriter,
    PinGroupRef,
    ProjectPinRef,
    ProjectRecord,
    ProjectRef,
    SegmentRef,
)
from archiwista.index.projects import MAX_PROJECT_DEPTH, record_project
from archiwista.jobs import JobSupervisor
from archiwista.messages import label, message
from archiwista.paths import resolve_indexed_path
from archiwista.product_names import product_name
from archiwista.project_layout import LAYOUT_MEMBER, layout_of
from archiwista.projects import (
    PROJECT_FILE,
    ProjectDocument,
    StoreRoot,
    area_json,
    change_project_file,
    clean_name,
    group_state,
    make_project_directories,
    new_project_id,
    read_project_file,
    remove_project_files,
    rule_text,
    store_json,
    write_area_file,
)
from archiwista.projects.exports import (
    ExportItem,
    ExportListing,
    ExportResult,
    export_zip,
    folder_name,
    list_exports,
    write_export,
)
from archiwista.services.problems import Problem, explain
from archiwista.services.project_jobs import chosen_groups
from archiwista.sources import ExportFolderAdapter, GeoAdapter
from archiwista.sources.registry import PluginRegistry
from archiwista.state import StateStore


@dataclass(frozen=True, slots=True)
class ProjectDetail:
    """A project with its groups, pinned versions and visible problems.

    Attributes
    ----------
    project : ProjectRef
        The project as listed, with its stores and area.
    groups : tuple[PinGroupRef, ...]
        Its groups in the file's order, each with its pins and their state
        in the index.
    problems : tuple[Problem, ...]
        An invalid or newer file, a store that matches no configured one, an
        area file that is not used, missing or other pinned versions.
    """

    project: ProjectRef
    groups: tuple[PinGroupRef, ...]
    problems: tuple[Problem, ...]


def project_detail(
    queries: IndexQueries,
    key: str,
    *,
    visible: ProjectVisibility,
    pins: int | None = None,
) -> ProjectDetail | None:
    """Return a project's detail from the index.

    Parameters
    ----------
    queries : IndexQueries
        Reader of the local index.
    key : str
        Project key (``ProjectRef.key``).
    visible : ProjectVisibility
        Projects the principal sees (``Authorizer.visible_projects``).
    pins : int or None, optional
        At most so many first pins of each group and so many of its problems
        (``IndexQueries.project``); ``None``: all.

    Returns
    -------
    ProjectDetail or None
        ``None`` for an unknown project or one the principal does not see.
    """
    record = queries.project(key, visible=visible, pins=pins)
    if record is None:
        return None
    return ProjectDetail(
        project=record.project,
        groups=record.groups,
        problems=project_problems(record),
    )


def project_problems(record: ProjectRecord) -> tuple[Problem, ...]:
    """Return a project's problems with their fix instructions.

    The file's own (invalid, of a newer format), then each store that
    matches no configured store, the area file when it is not used, then the
    pins whose version is missing or holds other content (the first of each
    group when the record has only some pins). The problem of an invalid file
    is rendered in the language of the request.
    """
    project = record.project
    problems: list[Problem] = []
    detail = project.problem_detail or {}
    if project.state == "invalid":
        text = rule_text(
            str(detail.get("pointer", "")),
            str(detail.get("rule", "")),
            None if detail.get("detail") is None else str(detail["detail"]),
        )
        problems.append(
            _problem("invalid_project_file", project, detail=text, path=project.path)
        )
    elif project.state == "unsupported_schema":
        problems.append(
            _problem(
                "unsupported_project_schema",
                project,
                schema=detail.get("schema"),
                path=project.path,
            )
        )
    for store in project.stores:
        if store.store is None and store.root is None:
            problems.append(_host_store_problem(project, store.producer))
        elif store.store is None:
            problems.append(
                _problem(
                    "unknown_store",
                    project,
                    producer=store.producer,
                    store_dir=store.root,
                )
            )
    area = project.area
    if area is not None and area.state in ("missing", "changed", "invalid"):
        problems.append(
            _problem(
                f"area_{area.state}",
                project,
                path=os.path.join(project.path, area.path),
            )
        )
    for group in record.groups:
        for pin in group.pins if group.counts is None else group.not_ok:
            if pin.state not in ("missing", "sha256_mismatch"):
                continue
            code = "missing_pin" if pin.state == "missing" else "pin_sha256_mismatch"
            text, instruction = explain(
                code,
                version=pin.version,
                group=group.name,
                producer=pin.producer,
                project=project.name,
            )
            problems.append(
                Problem(
                    code,
                    text,
                    instruction,
                    path=pin.version,
                    slot=pin.slot,
                    project=project.key,
                    group=group.name,
                )
            )
    return tuple(problems)


def project_lines(
    queries: IndexQueries, registry: PluginRegistry, keys: Sequence[str]
) -> attribution.Attribution:
    """Return the lines of the data the pins of these projects name, each once.

    Each pinned version the index knows gives the lines of a stored version
    (``attribution.version``: its origin by its producer's adapter, else its
    sidecar's attribution), as its export's ``ATTRIBUTION.txt`` carries them;
    they are merged in the standard's order. Projects without such data give
    none.

    Parameters
    ----------
    queries : IndexQueries
        Reader of the local index.
    registry : PluginRegistry
        The source plugins, whose adapters name their data's origin.
    keys : Sequence[str]
        Keys of projects the principal sees (``ProjectRef.key``).
    """
    origins = attribution.Origins(registry)
    return attribution.merge(
        attribution.version(
            origins.of(item.producer, item.path, item.segment), item.attribution
        )
        for item in queries.pinned_versions(keys)
    )


def _problem(code: str, project: ProjectRef, **values: object) -> Problem:
    """Return a problem of the project itself, its texts naming the project."""
    text, instruction = explain(code, project=project.name, **values)
    return Problem(code, text, instruction, project=project.key)


def _host_store_problem(project: ProjectRef, producer: str) -> Problem:
    """Return the ``unknown_store`` of a store the file names without ``root``.

    Such a store is this host's store of the producer, the default store's
    directory of it (ADR-066), and there is none: no default store, or one
    without a directory of ``producer``.
    """
    return Problem(
        "unknown_store",
        message("problem.unknown_host_store", producer=producer),
        message("fix.unknown_host_store", producer=producer),
        project=project.key,
    )


def create_project(
    registry: PluginRegistry,
    settings: AppSettings,
    queries: IndexQueries,
    index_path: Path,
    authorizer: Authorizer,
    *,
    path: str,
    name: str | None,
    description: str,
    area_id: str | None,
    actor: Principal,
) -> str:
    """Write a new project file in ``path``; return the project's key.

    A directory with an access entry needs ``project.write`` (it was a
    project before); anywhere else the project is new (``project.create``):
    an account that creates it (a ``user``, or an ``agent`` of one) becomes
    its owner, with the visibility of ``default_project_visibility``; the
    local owner and their agents, who have no account, leave it without an
    entry. Either way ``project.create`` is logged. A missing directory is
    made; the project is in the English names, with the member ``layout:
    "en"`` (A-ADR-062), and the area, when given, is written into its
    ``areas/``. The new project names no store: its first pin of a producer
    adds one.

    Parameters
    ----------
    registry : PluginRegistry
        Producer plugins: the coordinate operations that read the area into
        the index.
    settings : AppSettings
        The configured stores and project directories.
    queries : IndexQueries
        Reader of the local index: the area ``area_id``.
    index_path : Path
        The local index, which holds the new project at once.
    authorizer : Authorizer
        Decides whether ``actor`` may create a project there, and records a
        new project's owner.
    path : str
        Absolute path of the project directory, created when missing: a
        configured project directory or a directory at most
        ``MAX_PROJECT_DEPTH`` levels below one, in no hidden directory and no
        store directory, where a scan finds it.
    name : str or None
        The project's name; ``None``: the directory's name.
    description : str
        The project's description (``""``: none).
    area_id : str or None
        An area of the index (``POST /areas``), or none.
    actor : Principal
        Who asks.

    Returns
    -------
    str
        The project's key (``/projects/{project}``).

    Raises
    ------
    PathOutsideRootError
        ``path`` is not absolute, lies below no configured project directory,
        or leaves it through a symbolic link.
    PermissionDeniedError
        ``actor`` may not change the project there (``project.write``), or is
        the scheduler (``project.create``).
    CommandRequestError
        The project directory below which ``path`` lies does not exist
        (``project_dir_missing``), or a scan would not find the project
        (``project_not_discoverable``).
    NotFoundError
        The index keeps no area ``area_id``.
    ProjectFileError
        A project file is there already (``project_exists``), or the name or
        description breaks the file's rule (``invalid_project_file``).
    ProjectLockedError
        Another change holds the project's lock.
    ProjectFileWriteError
        The directory, the area file or the project file cannot be written.
    """
    base, directory = _project_place(path, settings.project_dirs)
    key = access_key(directory)
    if authorizer.state.project_access(key) is None:
        authorizer.require(actor, "project.create")
    else:
        authorizer.require(actor, "project.write", key)
    _require_discoverable(base, directory, settings)
    area = None if area_id is None else _area(queries, area_id)
    if os.path.lexists(directory / PROJECT_FILE):
        raise ProjectFileError(
            message("project.exists", path=directory), reason="project_exists"
        )
    try:
        make_project_directories(base, directory)
    except OSError as error:
        raise ProjectFileWriteError(
            message("project.file_write_failed", path=directory),
            hint=message("fix.project_file_write_failed", path=directory.parent),
        ) from error
    document = change_project_file(
        directory,
        create=ProjectDocument(
            name=clean_name(name if name is not None else directory.name),
            description=description,
            created_at=datetime.now(UTC).replace(microsecond=0),
            created_by=actor.id,
            area=None if area is None else write_area_file(directory, area, "en"),
            layout="en",
            id=new_project_id(),
        ),
    )
    project = record_changed(
        registry, settings, index_path, authorizer.state, directory
    )
    authorizer.state.add_project(
        key,
        owner=None if actor.id == LOCAL_PRINCIPAL_ID else actor.id,
        visibility=authorizer.default_project_visibility,
        name=document.name,
        actor=actor,
    )
    return project


def update_project(
    registry: PluginRegistry,
    settings: AppSettings,
    queries: IndexQueries,
    index_path: Path,
    authorizer: Authorizer,
    key: str,
    *,
    name: str | None = None,
    description: str | None = None,
    actor: Principal,
    visible: ProjectVisibility,
) -> str:
    """Change a project's name or description; return its key.

    Logged as ``project.update`` with the values before and after.

    Raises
    ------
    NotFoundError
        No project ``key`` ``actor`` sees.
    PermissionDeniedError
        ``actor`` may not change the project.
    PathOutsideRootError
        The project's directory or file now leaves the project directories.
    ProjectFileError
        The file is invalid or of a newer format, or the new value breaks
        its rule.
    ProjectLockedError, ProjectFileWriteError
        As for every change of the file.
    """
    project = changed_project(queries, authorizer, key, actor=actor, visible=visible)
    directory = project_directory(project, settings)

    def change(data: dict[str, Any]) -> None:
        if name is not None:
            data["name"] = clean_name(name)
        if description is not None:
            data["description"] = description

    document = change_project_file(directory, change)
    authorizer.state.record(
        actor,
        "project.update",
        project.access_key,
        before={"name": project.name, "description": project.description},
        after={"name": document.name, "description": document.description},
    )
    return record_changed(registry, settings, index_path, authorizer.state, directory)


def set_area(
    registry: PluginRegistry,
    settings: AppSettings,
    queries: IndexQueries,
    index_path: Path,
    authorizer: Authorizer,
    key: str,
    *,
    area_id: str | None,
    actor: Principal,
    visible: ProjectVisibility,
) -> str:
    """Set a project's area (written into its area folder) or clear it.

    An area file the project held stays on the disk (A-ADR-049 decision 4).
    A closed set keeps the area it was closed for (A-ADR-049 erratum 9): while
    the project holds one, another area or none is refused; the same area
    again is not a change. Logged as ``project.area``.

    Raises
    ------
    NotFoundError
        No project ``key`` ``actor`` sees, or no area ``area_id``.
    PermissionDeniedError
        ``actor`` may not change the project.
    ConflictError
        The project holds a closed set (``set_closed``, the first one in
        ``details.group``); nothing is written.
    PathOutsideRootError
        The project's directory, file or area folder leaves the project
        directories.
    ProjectFileError, ProjectLockedError, ProjectFileWriteError
        As for every change of the file.
    """
    project = changed_project(queries, authorizer, key, actor=actor, visible=visible)
    directory = project_directory(project, settings)
    area = None if area_id is None else _area(queries, area_id)
    written: dict[str, str | None] = {}

    def change(data: dict[str, Any]) -> None:
        held = data.get("area")
        held_path = held.get("path") if isinstance(held, dict) else None
        held_name = (
            PurePosixPath(held_path).name if isinstance(held_path, str) else None
        )
        if held_name != (None if area is None else f"{area.id}.geojson"):
            _require_no_closed_set(data)
        layout = layout_of(data.get(LAYOUT_MEMBER))
        ref = None if area is None else write_area_file(directory, area, layout)
        data["area"] = None if ref is None else area_json(ref)
        written["path"] = None if ref is None else ref.path

    change_project_file(directory, change)
    path = written.get("path")
    authorizer.state.record(
        actor,
        "project.area",
        project.access_key,
        before={"area": None if project.area is None else project.area.path},
        after={"area": path},
        details={"area_id": area_id},
    )
    return record_changed(registry, settings, index_path, authorizer.state, directory)


def _require_no_closed_set(data: dict[str, Any]) -> None:
    """Refuse a change of the area of a project file holding a closed set."""
    for group in data.get("groups", []):
        if group_state(group) == "closed":
            name = str(group["name"])
            raise ConflictError(
                message("project.area_set_closed", group=name),
                reason="set_closed",
                details={"group": name},
                hint=message("fix.area_set_closed"),
            )


def set_store(
    registry: PluginRegistry,
    settings: AppSettings,
    queries: IndexQueries,
    index_path: Path,
    authorizer: Authorizer,
    key: str,
    *,
    producer: str,
    store: str,
    actor: Principal,
    visible: ProjectVisibility,
) -> str:
    """Set the configured store of a producer's pins in a project.

    For a store that moved or is mounted at another path: the pins are
    relative to the store, so they stay (A-ADR-049 decision 7). The root is
    the producer's directory that stands for it (``StoreConfig.producer_root``,
    A-ADR-056), written as ``entry_root`` says: none for the default store
    (ADR-066). Logged as ``project.store``.

    Raises
    ------
    NotFoundError
        No project ``key`` ``actor`` sees, or ``store`` is not configured.
    CommandRequestError
        The store has no directory of ``producer`` (reason
        ``store_without_producer``).
    PermissionDeniedError
        ``actor`` may not change the project.
    PathOutsideRootError
        The project's directory or file leaves the project directories.
    ProjectFileError, ProjectLockedError, ProjectFileWriteError
        As for every change of the file.
    """
    project = changed_project(queries, authorizer, key, actor=actor, visible=visible)
    config = settings.store(store)
    if config is None:
        raise NotFoundError(message("api.store_not_configured", store=store))
    root = config.producer_root(producer)
    if root is None:
        raise CommandRequestError(
            message("command.store_without_producer", store=store, producer=producer),
            reason="store_without_producer",
            details={"option": "store"},
        )
    directory = project_directory(project, settings)
    entry = store_json(
        StoreRoot(producer, entry_root(settings, config, root, directory))
    )

    def change(data: dict[str, Any]) -> None:
        stores = data.setdefault("stores", [])
        for item in stores:
            if isinstance(item, dict) and item.get("producer") == producer:
                # The default store's entry names no root (ADR-066).
                item.pop("root", None)
                item.update(entry)
                return
        stores.append(entry)

    change_project_file(directory, change)
    before = project.store(producer)
    authorizer.state.record(
        actor,
        "project.store",
        project.access_key,
        before=None if before is None else {"producer": producer, "root": before.root},
        after=dict(entry),
        details={"store": store},
    )
    return record_changed(registry, settings, index_path, authorizer.state, directory)


@dataclass(frozen=True, slots=True)
class ProjectExportDone:
    """An export just written, and the pins it left out.

    Attributes
    ----------
    export : ExportResult
        Its directory, files, zip, the versions copied and when.
    no_store : int
        Pins whose producer's store in the project matches no configured
        store.
    missing : int
        Pins whose version is not present: not in the index, or not on the
        disk of its store.
    """

    export: ExportResult
    no_store: int
    missing: int


def export_project(
    settings: AppSettings,
    queries: IndexQueries,
    registry: PluginRegistry,
    authorizer: Authorizer,
    key: str,
    *,
    name: str,
    groups: Sequence[str] | None,
    with_zip: bool,
    actor: Principal,
    visible: ProjectVisibility,
) -> ProjectExportDone:
    """Write the export ``<name>/`` of a project from its pins.

    In the project's export folder, ``exports/`` (``eksport/`` in 0.5.0's
    names). The pinned versions of the chosen groups (every group when
    ``groups`` is ``None``), each once, copied into the folder of its
    category (the producer's ``ExportFolderAdapter``) with ``README.txt``;
    with ``with_zip`` also ``<name>.zip`` beside it (A-ADR-049 decision 13
    and its erratum 1). A pin whose store is not configured, or whose
    version is not present, is left out and counted. An export is a change
    of the project: it needs ``project.write`` and is logged as
    ``project.export`` (its name and the versions copied). The project file
    is not written.

    Raises
    ------
    NotFoundError
        No project ``key`` ``actor`` sees, or it has no group of ``groups``.
    PermissionDeniedError
        ``actor`` may not change the project.
    PathOutsideRootError
        The project's directory, its file or its export folder leaves the
        project directories.
    ProjectFileError
        The project file is invalid or of a newer format.
    ProjectFileWriteError
        A file cannot be copied or written; the export there stays as it was.
    """
    record = queries.project(key, visible=visible)
    if record is None:
        raise NotFoundError(message("project.not_found", project=key))
    authorizer.require(actor, "project.write", record.project.access_key)
    return write_project_export(
        settings,
        queries,
        registry,
        authorizer.state,
        record.project,
        chosen_groups(record, groups),
        name=name,
        with_zip=with_zip,
        actor=actor,
    )


def write_project_export(
    settings: AppSettings,
    queries: IndexQueries,
    registry: PluginRegistry,
    state: StateStore,
    project: ProjectRef,
    groups: Sequence[PinGroupRef],
    *,
    name: str,
    with_zip: bool,
    actor: Principal,
    on_file: Callable[[int, int], None] | None = None,
) -> ProjectExportDone:
    """Write and log the export of ``export_project``, its permission checked.

    ``on_file`` is told the versions copied so far and all of them: a job's
    progress.

    Raises
    ------
    PathOutsideRootError, ProjectFileError, ProjectFileWriteError
        As ``export_project``.
    """
    directory = project_directory(project, settings)
    layout = read_project_file(directory).layout
    items, no_store, missing = _export_items(settings, queries, registry, groups)
    total = len(items)
    export = write_export(
        directory,
        name,
        items,
        project=project.name,
        with_zip=with_zip,
        layout=layout,
        on_file=None if on_file is None else lambda done: on_file(done, total),
    )
    state.record(
        actor,
        "project.export",
        project.access_key,
        details={"name": name, "pins": export.versions},
    )
    return ProjectExportDone(export, no_store=no_store, missing=missing)


def delete_project(
    settings: AppSettings,
    queries: IndexQueries,
    index_path: Path,
    authorizer: Authorizer,
    jobs: JobSupervisor,
    key: str,
    *,
    actor: Principal,
    visible: ProjectVisibility,
) -> tuple[str, ...]:
    """Remove a project from Archiwista, never its data; return what stayed.

    Under the lock, only what Archiwista wrote in the directory goes: the
    project file, the area files and the exports, under both names; the own
    data (``data/`` or ``dane/``, with its snapshots) and any other file
    stay, and the directory goes only when it is then empty
    (``remove_project_files``).
    Then the project's rows of the index and its access entry go, and
    ``project.delete`` is logged (its name, path and the entries ``kept``);
    the access entry stays while another directory holds a copy of the project
    with the same ``id`` (A-ADR-071).
    No store is touched: the pinned versions stay in it (A-ADR-049 decision
    16 and its erratum).

    Returns
    -------
    tuple of str
        The names of the entries left in the project's directory.

    Raises
    ------
    NotFoundError
        No project ``key`` ``actor`` sees.
    PermissionDeniedError
        ``actor`` may not change the project.
    JobConflictError
        A job of the project waits or runs (``details.job``).
    PathOutsideRootError
        The project's directory or file leaves the project directories.
    ProjectFileError
        The file is invalid or of a newer format: Archiwista removes no file
        it cannot read.
    ProjectLockedError, ProjectFileWriteError
        As for every change of the file.
    """
    project = changed_project(queries, authorizer, key, actor=actor, visible=visible)
    running = jobs.active_project_job(project.key)
    if running is not None:
        raise JobConflictError(
            message(
                "project.delete_job_running",
                kind=label("job.kind", running.kind),
                state=label("job.state", running.state),
            ),
            job_id=running.id,
            kind=running.kind,
            state=running.state,
        )
    directory = project_directory(project, settings)
    kept = remove_project_files(directory)
    with IndexWriter(index_path) as writer:
        writer.remove_project(project.key)
        copied = any(
            item == project.access_key for _, item, _ in writer.project_places()
        )
    authorizer.state.remove_project(
        project.access_key,
        actor=actor,
        keep_access=copied,
        details={"name": project.name, "path": project.directory, "kept": list(kept)},
    )
    return kept


def project_exports(
    settings: AppSettings,
    queries: IndexQueries,
    key: str,
    *,
    visible: ProjectVisibility,
) -> tuple[ExportListing, ...]:
    """Return a project's exports, each saying whether the project changed since.

    For whoever sees the project; under both names of the export folder, its
    own first (``list_exports``).

    Raises
    ------
    NotFoundError
        No project ``key`` the principal sees.
    PathOutsideRootError
        The project's directory, its file or an export folder leaves the
        project directories.
    """
    project = _seen_project(queries, key, visible=visible)
    directory = project_directory(project, settings)
    try:
        changed = (directory / PROJECT_FILE).stat().st_mtime
    except OSError:  # gone since the scan: nothing to compare with
        changed = 0.0
    return list_exports(directory, changed, project.layout)


def project_export_zip(
    settings: AppSettings,
    queries: IndexQueries,
    key: str,
    name: str,
    *,
    visible: ProjectVisibility,
) -> Path:
    """Return the file ``<name>.zip`` of a project's export, for whoever sees it.

    Raises
    ------
    NotFoundError
        No project ``key`` the principal sees, or it has no such zip.
    PathOutsideRootError
        The project's directory, its file or an export folder leaves the
        project directories.
    """
    project = _seen_project(queries, key, visible=visible)
    found = export_zip(project_directory(project, settings), name, project.layout)
    if found is None:
        raise NotFoundError(message("export.zip_missing", name=name))
    return found


def _seen_project(
    queries: IndexQueries, key: str, *, visible: ProjectVisibility
) -> ProjectRef:
    """Return a project the principal sees, else refuse it."""
    project = queries.project_ref(key, visible=visible)
    if project is None:
        raise NotFoundError(message("project.not_found", project=key))
    return project


def _export_items(
    settings: AppSettings,
    queries: IndexQueries,
    registry: PluginRegistry,
    groups: Sequence[PinGroupRef],
) -> tuple[list[ExportItem], int, int]:
    """Return the exported versions of ``groups`` and the pins without store, missing.

    Each version once, in the order of the groups and their pins, with the
    names of the groups that pin it and what the index knows of it.
    """
    pins: dict[tuple[str, str | None, str], ProjectPinRef] = {}
    sets: dict[tuple[str, str | None, str], list[str]] = {}
    for group in groups:
        for pin in group.pins:
            identity = (pin.producer, pin.store, pin.version)
            pins.setdefault(identity, pin)
            names = sets.setdefault(identity, [])
            if group.name not in names:
                names.append(group.name)
    folders = _ExportFolders(registry)
    origins = attribution.Origins(registry)
    items: list[ExportItem] = []
    no_store = missing = 0
    for identity, pin in pins.items():
        config = None if pin.store is None else settings.store(pin.store)
        root = None if config is None else config.root_of(pin.producer, pin.version)
        if pin.store is None or pin.state == "unknown" or root is None:
            no_store += 1
            continue
        detail = (
            None
            if pin.state == "missing"
            else queries.version(pin.store, pin.version, visible=ProjectVisibility())
        )
        try:
            file = resolve_indexed_path(root, pin.version)
        except (OSError, PathOutsideRootError):
            detail = None
        if detail is None or not file.is_file():
            missing += 1
            continue
        summary = detail.segment
        product = detail.product or summary.product
        version = detail.summary
        items.append(
            ExportItem(
                file=file,
                folder=folders.folder(pin.producer, product, detail.dataset_key),
                label=version.label or pin.label,
                sha256=version.sha256 or pin.sha256,
                sets=tuple(sets[identity]),
                product=_product_text(pin.producer, product, summary),
                year=version.data_year,
                crs=version.horizontal_crs or detail.native_crs,
                vertical_crs=version.vertical_crs,
                lines=attribution.version(
                    origins.of(pin.producer, pin.version, detail.segment.segment),
                    detail.attribution,
                ),
                values=detail.values,
            )
        )
    return items, no_store, missing


class _ExportFolders:
    """The category folder of each version, by its producer's adapter."""

    def __init__(self, registry: PluginRegistry) -> None:
        self._registry = registry
        self._adapters: dict[str, ExportFolderAdapter | None] = {}

    def folder(
        self, producer: str, product: str | None, dataset_key: str | None
    ) -> str:
        """Return the folder: the adapter's, else the product's or producer's id."""
        if producer not in self._adapters:
            try:
                found = self._registry.adapter(producer)
            except SourceStateError:
                found = None
            self._adapters[producer] = (
                found if isinstance(found, ExportFolderAdapter) else None
            )
        adapter = self._adapters[producer]
        named = None if adapter is None else adapter.export_folder(product, dataset_key)
        return folder_name(named or product, producer)


def _product_text(
    producer: str, product: str | None, segment: SegmentRef
) -> str | None:
    """Return a product as ``README.txt`` names it: its Polish name and its segment."""
    name = product_name(producer, product, "pl") or segment.name
    if segment.segment is None or segment.segment == name:
        return name
    return f"{name} ({segment.segment})"


def written_root(store_root: Path, directory: Path, *, relative: bool) -> str:
    """Return a store's producer directory as a project file writes it.

    Relative to the project ``directory`` (``/``-separated) when the store
    has path aliases (SPEC 4.6 point 7) and a relative path exists (the same
    drive), else absolute: so a project on a share keeps its store on every
    computer that mounts both at their aliases. Never the producer's default
    root: ``store_root`` is a configured store's.
    """
    if relative:
        try:
            return PurePath(os.path.relpath(store_root, directory)).as_posix()
        except ValueError:
            pass
    return str(store_root)


def entry_root(
    settings: AppSettings, config: StoreConfig, store_root: Path, directory: Path
) -> str | None:
    """Return the ``root`` a project file writes for a configured store.

    ``None``, no ``root``, for the default store (ADR-066 decision 6): the
    entry then names this host's store of the producer, wherever
    ``nogat.toml`` puts it, so the project moves with the storage. A store
    added by hand is written by its producer's directory ``store_root``, as
    ``written_root`` says: a reader could not find it otherwise.

    Parameters
    ----------
    settings : AppSettings
        The settings in effect, with the default store (``derived.store``).
    config : StoreConfig
        The configured store of the entry.
    store_root : Path
        The producer's directory of ``config`` (``producer_root``).
    directory : Path
        The project directory.
    """
    default = settings.derived.store
    if default is not None and config.id == default.id:
        return None
    return written_root(store_root, directory, relative=bool(config.path_aliases))


def project_directory(project: ProjectRef, settings: AppSettings) -> Path:
    """Return a project's directory, refused when it left the project directories.

    Parameters
    ----------
    project : ProjectRef
        The project as the index holds it.
    settings : AppSettings
        The configured project directories.

    Raises
    ------
    PathOutsideRootError
        The directory or its project file resolves outside every configured
        project directory (e.g. through a symbolic link planted after the
        scan), or no longer lies below one.
    """
    directory = Path(project.path)
    _require_inside(directory, PROJECT_FILE, settings.project_dirs)
    return directory


def _area(queries: IndexQueries, area_id: str) -> AreaRecord:
    """Return an area of the index, else refuse it (``404``)."""
    area = queries.area(area_id)
    if area is None:
        raise NotFoundError(message("api.area_unknown", area=area_id))
    return area


def _geo(registry: PluginRegistry) -> GeoAdapter | None:
    """Return a producer with coordinate operations, ``None`` without one."""
    # The API's helper imports the services: imported here, where it is used.
    from archiwista.api.slots import geo_adapter

    try:
        return geo_adapter(registry)
    except SourceStateError:
        return None


def record_changed(
    registry: PluginRegistry,
    settings: AppSettings,
    index_path: Path,
    state: StateStore,
    directory: Path,
) -> str:
    """Record a changed project in the index as a scan reads it; return its key."""
    geo = _geo(registry)
    with IndexWriter(index_path) as writer:
        return record_project(
            writer,
            state,
            directory,
            stores=settings.stores,
            host_store=settings.derived.store,
            geo=geo,
        )


def changed_project(
    queries: IndexQueries,
    authorizer: Authorizer,
    key: str,
    *,
    actor: Principal,
    visible: ProjectVisibility,
) -> ProjectRef:
    """Return a project ``actor`` sees and may change, else refuse it."""
    project = queries.project_ref(key, visible=visible)
    if project is None:
        raise NotFoundError(message("project.not_found", project=key))
    authorizer.require(actor, "project.write", project.access_key)
    return project


def _require_inside(
    directory: Path, name: str | None, project_dirs: Sequence[Path]
) -> None:
    """Refuse a project directory or its file resolving outside ``project_dirs``.

    A directory or file that no longer exists is left to the change, which
    reports it in its own words.
    """
    refused: PathOutsideRootError | None = None
    for top in project_dirs:
        base = Path(os.path.abspath(top))
        if not directory.is_relative_to(base):
            continue
        relative = directory.relative_to(base).as_posix()
        try:
            resolve_indexed_path(base, relative)
            if name is not None:
                resolve_indexed_path(base, f"{relative}/{name}")
        except PathOutsideRootError as error:
            refused = error
            continue
        except FileNotFoundError:
            return
        return
    raise refused or PathOutsideRootError(
        message("ref.path_outside_root", path=directory)
    )


def _project_place(path: str, project_dirs: Sequence[Path]) -> tuple[Path, Path]:
    """Return the project directory a request names and the one it lies in.

    The directory as discovery names it: the absolute path without ``.`` and
    ``..``, its symbolic links kept, equal to or below a configured project
    directory; the part of it that exists must resolve inside that directory.

    Raises
    ------
    PathOutsideRootError
        ``path`` is not absolute, lies below no configured project directory,
        or leaves it through a symbolic link.
    CommandRequestError
        The configured project directory does not exist (reason
        ``project_dir_missing``).
    """
    if "\x00" not in path and os.path.isabs(path):
        directory = Path(os.path.abspath(path))
        for top in project_dirs:
            base = Path(os.path.abspath(top))
            if not directory.is_relative_to(base):
                continue
            if not base.is_dir():
                raise CommandRequestError(
                    message("project.dir_missing", path=base),
                    reason="project_dir_missing",
                    details={"option": "path"},
                )
            if _stays_inside(base, directory.relative_to(base)):
                return base, directory
    raise PathOutsideRootError(
        message(
            "project.outside_project_dirs",
            path=path,
            dirs=", ".join(str(top) for top in project_dirs) or "-",
        ),
        details={"option": "path"},
    )


def _stays_inside(base: Path, relative: PurePath) -> bool:
    """Whether the deepest existing part of ``base/relative`` resolves inside it.

    A dangling symbolic link counts as leaving: a write would follow it.
    """
    parts = relative.parts
    for count in range(len(parts), 0, -1):
        if os.path.lexists(base.joinpath(*parts[:count])):
            try:
                resolve_indexed_path(base, PurePath(*parts[:count]).as_posix())
            except (PathOutsideRootError, FileNotFoundError):
                return False
            return True
    return True


def _require_discoverable(base: Path, directory: Path, settings: AppSettings) -> None:
    """Refuse a project directory a scan of ``base`` would not find.

    Discovery goes at most ``MAX_PROJECT_DEPTH`` levels down and enters no
    hidden directory and no store's producer directory (``scan_projects``).

    Raises
    ------
    CommandRequestError
        Reason ``project_not_discoverable``.
    """
    parts = directory.relative_to(base).parts
    stores = {
        os.path.normpath(found.path)
        for config in settings.stores
        for found in config.directories()
    }
    places = [base.joinpath(*parts[:count]) for count in range(len(parts) + 1)]
    if (
        len(parts) > MAX_PROJECT_DEPTH
        or any(part.startswith(".") for part in parts)
        or any(os.path.normpath(place) in stores for place in places)
    ):
        raise CommandRequestError(
            message(
                "project.not_discoverable", path=directory, depth=MAX_PROJECT_DEPTH
            ),
            reason="project_not_discoverable",
            details={"option": "path"},
        )

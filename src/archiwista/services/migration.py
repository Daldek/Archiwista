"""A project's migration to 0.5.1's folder names (A-ADR-062).

``migrate_project`` is ``archiwista project-migrate PROJEKT [--check]`` and
``POST /projects/{project}/migration``: the project's owner or an
administrator (``project.write``) moves a project written by Archiwista
0.5.0 or older from ``obszary/``, ``eksport/``, ``dane/``, ``.wersje/`` and
``migawka.json`` to ``areas/``, ``exports/``, ``data/``, ``.versions/`` and
``snapshot.json``, with the manifest's ``area.path``, its calls' area options
and the marker ``layout: "en"`` (``archiwista.projects.migration``; Nogat plan
``2026-12-02-english-identifiers`` E7 to E11, E15). It is refused, with
nothing changed, while the project file cannot be read, a job of the project
waits or runs (a ``snapshot`` or an ``own_scan`` of its data folder too), a
snapshot is being made in its data folder (``.incoming/`` holds entries), or,
for a run, another writer holds its lock or an entry stands under both
names (``migration_conflict``). ``check`` (``--check``, DEV-19.10) stops at
the plan, a success also when it lists a conflict. After a run the project
is indexed again at once, an ``own_scan`` of its data folder starts, and the
action log records ``project.migrate``.
"""

from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from archiwista.auth import Principal, ProjectVisibility
from archiwista.auth.authorize import Authorizer
from archiwista.config import AppSettings
from archiwista.errors import JobConflictError
from archiwista.index import IndexQueries, ProjectRef
from archiwista.jobs import JobRecord, JobSupervisor
from archiwista.messages import label, message
from archiwista.projects import parse_document, read_project_json
from archiwista.projects.migration import (
    MigrationPlan,
    migrate_project_folders,
    plan_migration,
    require_no_snapshot_running,
)
from archiwista.services.projects import (
    changed_project,
    project_directory,
    record_changed,
)
from archiwista.sources.registry import PluginRegistry

# ``planned``: ``check``, nothing changed; ``migrated``: a run moved the
# project; ``unchanged``: the project is in the new names already.
type MigrationStatus = Literal["planned", "migrated", "unchanged"]


@dataclass(frozen=True, slots=True)
class ProjectMigrationDone:
    """A project's migration, planned or run.

    Attributes
    ----------
    project : ProjectRef
        The project as the index held it before.
    plan : MigrationPlan
        What the migration does, or did.
    status : {"planned", "migrated", "unchanged"}
        ``check``'s plan, a run that moved the project, or nothing to do.
    scan_job : JobRecord or None
        The ``own_scan`` of the project's data folder a run started.
    """

    project: ProjectRef
    plan: MigrationPlan
    status: MigrationStatus
    scan_job: JobRecord | None = None


def migrate_project(
    registry: PluginRegistry,
    settings: AppSettings,
    queries: IndexQueries,
    index_path: Path,
    authorizer: Authorizer,
    jobs: JobSupervisor,
    key: str,
    *,
    check: bool,
    actor: Principal,
    visible: ProjectVisibility,
) -> ProjectMigrationDone:
    """Plan or run a project's migration to 0.5.1's names (see the module).

    Raises
    ------
    NotFoundError
        No project ``key`` ``actor`` sees.
    PermissionDeniedError
        ``actor`` may not change the project.
    PathOutsideRootError
        The project's directory or file leaves the project directories.
    ProjectFileError
        The file is invalid or of a newer format.
    JobConflictError
        A job of the project waits or runs (``details.job``).
    ConflictError
        A snapshot is being made (``snapshot_running``); for a run, an entry
        or the default data folder under both names (``migration_conflict``,
        both paths in ``details.paths``).
    ProjectLockedError
        For a run, another writer held the project's lock.
    ProjectFileWriteError
        For a run, an entry could not be moved or the file written; what
        moved stays moved, and a run again completes it.
    """
    project = changed_project(queries, authorizer, key, actor=actor, visible=visible)
    directory = project_directory(project, settings)
    running = jobs.active_project_job(project.key, own_data=True)
    if running is not None:
        raise JobConflictError(
            message(
                "project.migration_job_running",
                kind=label("job.kind", running.kind),
                state=label("job.state", running.state),
            ),
            job_id=running.id,
            kind=running.kind,
            state=running.state,
        )
    setting = settings.own_data_dirs.get(project.access_key)
    data_dir = None if setting is None else Path(setting)
    if check:
        data = read_project_json(directory)
        parse_document(data)
        plan = plan_migration(directory, data, data_dir=data_dir)
        require_no_snapshot_running(plan)
        status: MigrationStatus = "unchanged" if plan.unchanged else "planned"
        return ProjectMigrationDone(project, plan, status)
    plan = migrate_project_folders(directory, data_dir=data_dir)
    if plan.unchanged:
        return ProjectMigrationDone(project, plan, "unchanged")
    record_changed(registry, settings, index_path, directory)
    authorizer.state.record(
        actor,
        "project.migrate",
        project.access_key,
        before={"layout": plan.layout},
        after={"layout": "en"},
        details={
            "folders": {pair.kind: pair.action for pair in plan.pairs},
            "snapshot_files": len(plan.snapshot_files),
            "area_path": plan.manifest.area_path is not None,
            "call_options": plan.manifest.call_options,
        },
    )
    scan = jobs.submit("own_scan", params={"project": project.key}, actor=actor)
    return ProjectMigrationDone(project, plan, "migrated", scan)

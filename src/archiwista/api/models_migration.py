"""API models of a project's migration to 0.5.1's folder names (A-ADR-062).

``POST /projects/{project}/migration`` (``archiwista project migrate``) plans
with ``check`` or runs the move of a project from ``obszary/``, ``eksport/``,
``dane/``, ``.wersje/`` and ``migawka.json`` to ``areas/``, ``exports/``,
``data/``, ``.versions/`` and ``snapshot.json``. The answer is the plan as it
was found: each folder under both names with what the migration does with
it, the snapshot documents renamed, the project file's changes and every
entry under both names. Paths are the server's absolute paths. The request
model refuses unknown members.
"""

from typing import Any, Self

from pydantic import BaseModel, ConfigDict, Field

from archiwista.project_layout import ENGLISH, POLISH, Layout
from archiwista.projects.migration import FolderKind, PairAction
from archiwista.services.migration import MigrationStatus, ProjectMigrationDone

_PROJECT = "/srv/data/projekty/raba"
_EXAMPLE: dict[str, Any] = {
    "project": "raba",
    "status": "planned",
    "layout": "pl",
    "data_dir": f"{_PROJECT}/{POLISH.data}",
    "data_dir_set": False,
    "folders": [
        {
            "folder": "snapshots",
            "old": f"{_PROJECT}/{POLISH.data}/{POLISH.snapshots}",
            "new": f"{_PROJECT}/{POLISH.data}/{ENGLISH.snapshots}",
            "action": "rename",
            "entries": 1,
        },
        {
            "folder": "data",
            "old": f"{_PROJECT}/{POLISH.data}",
            "new": f"{_PROJECT}/{ENGLISH.data}",
            "action": "rename",
            "entries": 1,
        },
        {
            "folder": "exports",
            "old": f"{_PROJECT}/{POLISH.exports}",
            "new": f"{_PROJECT}/{ENGLISH.exports}",
            "action": "unchanged",
            "entries": 0,
        },
        {
            "folder": "areas",
            "old": f"{_PROJECT}/{POLISH.areas}",
            "new": f"{_PROJECT}/{ENGLISH.areas}",
            "action": "rename",
            "entries": 1,
        },
    ],
    "snapshot_files": [
        (
            f"{_PROJECT}/{POLISH.data}/{POLISH.snapshots}/sieci/kanalizacja.gpkg"
            f"/2026-11-02_3fa85f64/{POLISH.snapshot_file}"
        )
    ],
    "manifest": {
        "area_path": {
            "old": f"{POLISH.areas}/5f2b9c0e7d41a3b6.geojson",
            "new": f"{ENGLISH.areas}/5f2b9c0e7d41a3b6.geojson",
        },
        "call_options": 2,
        "layout": True,
    },
    "conflicts": [],
    "scan_job": None,
}


class MigrationRequest(BaseModel):
    """A migration to plan or run (`POST /projects/{project}/migration`)."""

    model_config = ConfigDict(
        extra="forbid", json_schema_extra={"examples": [{"check": True}, {}]}
    )

    check: bool = Field(
        default=False,
        description=(
            "Only plan the migration (`--check`, DEV-19.10): nothing is written,"
            " and a plan that lists a conflict is a success too."
        ),
    )


class MigrationConflict(BaseModel):
    """An entry under both names: no entry of the project moves."""

    old: str = Field(description="Its path under 0.5.0's name.")
    new: str = Field(description="Its path under 0.5.1's name.")


class MigrationFolder(BaseModel):
    """A folder of the project under both names and what the migration does."""

    folder: FolderKind = Field(
        description=(
            "`snapshots` (in the data folder), `data` (the default data folder),"
            " `exports` or `areas`."
        )
    )
    old: str = Field(description="Its path under 0.5.0's name.")
    new: str = Field(description="Its path under 0.5.1's name.")
    action: PairAction = Field(
        description=(
            "`rename` (only the old name is there), `move_entries` (both are:"
            " the old one gives up its entries one by one and goes), `unchanged`"
            " (the new name only, or neither) or `conflict` (an entry under both"
            " names, or the default data folder under both)."
        )
    )
    entries: int = Field(
        description="Entries moved: 1 for `rename`, each one for `move_entries`."
    )


class MigrationAreaPath(BaseModel):
    """The project file's `area.path` before and after."""

    old: str
    new: str


class MigrationManifest(BaseModel):
    """What the migration changes in the project file (written last)."""

    area_path: MigrationAreaPath | None = Field(
        description="`area.path`, when the area lies below the old folder."
    )
    call_options: int = Field(
        description="The plan groups' call options naming an area file there."
    )
    layout: bool = Field(description='The member `layout: "en"` is added.')


class ProjectMigration(BaseModel):
    """A project's migration, planned or run (`POST …/migration`)."""

    model_config = ConfigDict(json_schema_extra={"examples": [_EXAMPLE]})

    project: str = Field(description="Project id: /projects/{project}.")
    status: MigrationStatus = Field(
        description=(
            "`planned` (`check`: nothing changed), `migrated` (the project is in"
            " the new names now) or `unchanged` (it was already)."
        )
    )
    layout: Layout = Field(description="The project's layout before.")
    data_dir: str | None = Field(
        description="The data folder whose snapshots move; `null` without one."
    )
    data_dir_set: bool = Field(
        description="The data folder is set in `own_data_dirs`: it keeps its name."
    )
    folders: list[MigrationFolder] = Field(
        description="The folders in the order the migration takes them."
    )
    snapshot_files: list[str] = Field(
        description="The snapshots' documents renamed to `snapshot.json`."
    )
    manifest: MigrationManifest
    conflicts: list[MigrationConflict] = Field(
        description="Entries under both names: a run is refused, nothing moved."
    )
    scan_job: str | None = Field(
        description="The `own_scan` of the data folder a run started."
    )

    @classmethod
    def of(cls, done: ProjectMigrationDone) -> Self:
        """Return the answer of a planned or run migration."""
        plan = done.plan
        area_path = plan.manifest.area_path
        return cls(
            project=done.project.key,
            status=done.status,
            layout=plan.layout,
            data_dir=None if plan.data_dir is None else str(plan.data_dir),
            data_dir_set=plan.data_set,
            folders=[
                MigrationFolder(
                    folder=pair.kind,
                    old=str(pair.old),
                    new=str(pair.new),
                    action=pair.action,
                    entries=_entries(pair.action, len(pair.moves)),
                )
                for pair in plan.pairs
            ],
            snapshot_files=[str(path) for path in plan.snapshot_files],
            manifest=MigrationManifest(
                area_path=(
                    None
                    if area_path is None
                    else MigrationAreaPath(old=area_path[0], new=area_path[1])
                ),
                call_options=plan.manifest.call_options,
                layout=plan.manifest.layout,
            ),
            conflicts=[
                MigrationConflict(old=str(item.old), new=str(item.new))
                for item in plan.conflicts
            ],
            scan_job=None if done.scan_job is None else done.scan_job.id,
        )


def _entries(action: PairAction, moves: int) -> int:
    """Return the entries a folder's action moves."""
    if action == "rename":
        return 1
    return moves if action == "move_entries" else 0

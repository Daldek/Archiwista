"""Moving a project from 0.5.0's folder names to 0.5.1's (A-ADR-062).

A project written by Archiwista 0.5.0 or older keeps its area files in
``obszary/``, its exports in ``eksport/``, its default data folder ``dane/``
and the snapshots of its own data in ``.wersje/`` with ``migawka.json``.
0.5.1 reads both names and writes a project in its own ones
(``archiwista.project_layout``); only ``archiwista project-migrate`` (``POST
/projects/{project}/migration``) moves a project to the English names (Nogat
plan ``2026-12-02-english-identifiers`` E7 to E11, E15).

``plan_migration`` reads a project and says, for each folder of the two
names (a ``MigrationPair``), whether the migration renames it (``rename``:
only the old name is there), moves its entries into the new one
(``move_entries``: both names are there, after an interrupted run or what an
older Archiwista wrote into a migrated project), leaves it (``unchanged``)
or must refuse the project (``conflict``): the default data folder under
both names, or one entry under both (an area file, an export with its ZIP, a
snapshot). Entries move recursively down to a snapshot, a directory holding
its document: two data folders, and two versions of one entry, are never
merged. The plan also lists the snapshot documents to rename and the
manifest's changes: ``area.path`` and the calls' area options below
``areas/``, and the member ``layout: "en"`` written after ``schema``. A data
folder set in ``own_data_dirs`` is a person's and keeps its name: only its
``.wersje/`` and its documents move.

``migrate_project_folders`` runs a plan under the project's lock in the order
of ``MIGRATION_STEPS``: the snapshot documents, ``.wersje/``, ``dane/``,
``eksport/`` and ``obszary/``, each move a rename that never replaces its
target within one file system (``paths.rename_exclusive``), so nothing is
copied; a folder whose entries all moved is removed. A snapshot's directory
is ``0555``: it gets its owner's write bit for the rename of its document,
or for a move to another parent, and its mode back right after. The manifest
comes last, written atomically as every change of the file, and keeps its
modification time, so each export's ``changed_since`` holds. A run stopped
anywhere leaves a project 0.5.1 reads under both names and ``layout_report``
names as mixed (the marker comes last); running it again completes it, and a
finished project is ``unchanged``.
"""

import contextlib
import os
import re
import stat
from collections.abc import Callable, Iterator, Mapping, MutableMapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

from archiwista.errors import ConflictError, ProjectFileWriteError
from archiwista.messages import message, with_detail
from archiwista.owndata.document import INCOMING_DIR
from archiwista.paths import rename_exclusive
from archiwista.project_layout import (
    ENGLISH,
    LAYOUT_EN,
    LAYOUT_MEMBER,
    POLISH,
    SNAPSHOT_FOLDERS,
    Layout,
    layout_of,
)
from archiwista.projects.document import PROJECT_FILE, parse_document
from archiwista.projects.files import (
    LOCK_WAIT_S,
    change_locked_project_file,
    project_lock,
    read_project_json,
)

__all__ = [
    "MIGRATION_STEPS",
    "EntryConflict",
    "FolderKind",
    "LayoutReport",
    "LayoutState",
    "ManifestChanges",
    "MigrationPair",
    "MigrationPlan",
    "MigrationStep",
    "PairAction",
    "english_manifest",
    "layout_report",
    "migrate_project_folders",
    "plan_migration",
    "require_migratable",
    "require_no_snapshot_running",
    "running_snapshot",
]

type FolderKind = Literal["snapshots", "data", "exports", "areas"]
type PairAction = Literal["rename", "move_entries", "unchanged", "conflict"]
type MigrationStep = Literal[
    "snapshot_files", "snapshots", "data", "exports", "areas", "manifest"
]
# ``old``: the project's folders carry 0.5.0's names, ``new``: 0.5.1's
# (migrated or new), ``mixed``: names of both where the marker says one.
type LayoutState = Literal["old", "new", "mixed"]

# The order of a run (the plan's „run order”): the manifest, with its marker,
# comes last.
MIGRATION_STEPS: tuple[MigrationStep, ...] = (
    "snapshot_files",
    "snapshots",
    "data",
    "exports",
    "areas",
    "manifest",
)
# A plan group's call naming an area file of the old folder
# (``files.copy_area_geojson``).
_OLD_AREA_FILE = re.compile(rf"{re.escape(POLISH.areas)}/([0-9a-f]{{16}}\.geojson)")
# At most this many conflicts go into an error's ``details``.
MAX_LISTED_CONFLICTS = 100


@dataclass(frozen=True, slots=True)
class EntryConflict:
    """An entry present under both names: its path under each."""

    old: Path
    new: Path


@dataclass(frozen=True, slots=True)
class MigrationPair:
    """A folder of the project under its old and new name, and what a run does.

    Attributes
    ----------
    kind : {"snapshots", "data", "exports", "areas"}
        The folder: of the snapshots (in the data folder), the default data
        folder, of the exports, of the area files.
    old, new : Path
        Its path under 0.5.0's name and under 0.5.1's.
    action : {"rename", "move_entries", "unchanged", "conflict"}
        What a run does: renames ``old``, moves its entries into ``new``,
        nothing (``new`` only, or neither), or nothing at all (``conflicts``).
    moves : tuple[tuple[Path, Path], ...]
        ``move_entries``: each entry's path now and after, in their order.
    emptied : tuple[Path, ...]
        ``move_entries``: the old directories removed once their entries
        moved, the deepest first.
    conflicts : tuple[EntryConflict, ...]
        Entries under both names: no entry of the project moves.
    """

    kind: FolderKind
    old: Path
    new: Path
    action: PairAction
    moves: tuple[tuple[Path, Path], ...] = ()
    emptied: tuple[Path, ...] = ()
    conflicts: tuple[EntryConflict, ...] = ()


@dataclass(frozen=True, slots=True)
class ManifestChanges:
    """What a run changes in the project file.

    Attributes
    ----------
    area_path : tuple[str, str] or None
        ``area.path`` before and after, when it lies below ``obszary/``.
    call_options : int
        The calls' options of the plan groups naming an area file below
        ``obszary/``.
    layout : bool
        The member ``layout: "en"`` is added.
    """

    area_path: tuple[str, str] | None = None
    call_options: int = 0
    layout: bool = False

    @property
    def changed(self) -> bool:
        """Whether the file changes at all."""
        return self.area_path is not None or self.call_options > 0 or self.layout


@dataclass(frozen=True, slots=True)
class MigrationPlan:
    """A project's migration as its folders and its file are now.

    Attributes
    ----------
    directory : Path
        The project directory.
    layout : {"en", "pl"}
        The project's layout now (its file's member ``layout``).
    data_dir : Path or None
        The data folder whose snapshots move: the one of ``own_data_dirs``,
        or the default one as it is found now (``None`` without one).
    data_set : bool
        The data folder is set in ``own_data_dirs``: it keeps its name.
    pairs : tuple[MigrationPair, ...]
        The folders in the order a run takes them.
    snapshot_files : tuple[Path, ...]
        The snapshots' documents to rename to ``snapshot.json``.
    english_documents : int
        The snapshots' documents already named ``snapshot.json``.
    document_conflicts : tuple[EntryConflict, ...]
        Snapshot directories holding both documents.
    manifest : ManifestChanges
        The changes of the project file.
    """

    directory: Path
    layout: Layout
    data_dir: Path | None
    data_set: bool
    pairs: tuple[MigrationPair, ...]
    snapshot_files: tuple[Path, ...]
    english_documents: int
    document_conflicts: tuple[EntryConflict, ...]
    manifest: ManifestChanges

    @property
    def conflicts(self) -> tuple[EntryConflict, ...]:
        """Every entry under both names: a run refuses the project."""
        return (
            *self.document_conflicts,
            *(item for pair in self.pairs for item in pair.conflicts),
        )

    @property
    def unchanged(self) -> bool:
        """Whether a run has nothing to do: the project is in the new names."""
        return (
            not self.snapshot_files
            and not self.conflicts
            and all(pair.action == "unchanged" for pair in self.pairs)
            and not self.manifest.changed
        )


@dataclass(frozen=True, slots=True)
class LayoutReport:
    """A project's layout as ``archiwista doctor`` names it (E8).

    Attributes
    ----------
    state : {"old", "new", "mixed"}
        ``old``: in 0.5.0's names, which ``project-migrate`` moves; ``new``:
        migrated or new, read only by Archiwista 0.5.1 and Hydrograf 0.8.1 or
        newer; ``mixed``: names of both (an interrupted migration, a folder
        moved by hand, or what an older Archiwista wrote into a migrated
        project).
    pairs : tuple[tuple[Path, Path], ...]
        ``mixed``: each folder or document found under the names that are
        not the project's, with its path under the old name and the new.
    """

    state: LayoutState
    pairs: tuple[tuple[Path, Path], ...] = ()


def plan_migration(
    directory: Path, data: Mapping[str, Any], *, data_dir: Path | None
) -> MigrationPlan:
    """Plan a project's migration from its folders and file as they are now.

    Reads only: nothing is written.

    Parameters
    ----------
    directory : Path
        The project directory (``access_key``).
    data : Mapping
        The project file's JSON object, read by the rules of
        ``archiwista-project/1``.
    data_dir : Path or None
        The data folder of ``own_data_dirs``; ``None``: the default one.

    Returns
    -------
    MigrationPlan
        The project's folders in the order a run takes them.
    """
    layout = layout_of(data.get(LAYOUT_MEMBER))
    pairs: list[MigrationPair] = []
    if data_dir is None:
        data_pair = _data_pair(directory / POLISH.data, directory / ENGLISH.data)
        root = _data_root(data_pair)
    else:
        data_pair, root = None, data_dir
    renamed: list[Path] = []
    english = 0
    document_conflicts: list[EntryConflict] = []
    if root is not None:
        old, new = root / POLISH.snapshots, root / ENGLISH.snapshots
        pairs.append(_folder_pair("snapshots", old, new, leaf=_is_snapshot))
        for folder in (old, new):
            found = _snapshot_documents(folder)
            renamed.extend(found[0])
            english += found[1]
            document_conflicts.extend(found[2])
    if data_pair is not None:
        pairs.append(data_pair)
    pairs.append(
        _folder_pair("exports", directory / POLISH.exports, directory / ENGLISH.exports)
    )
    pairs.append(
        _folder_pair("areas", directory / POLISH.areas, directory / ENGLISH.areas)
    )
    return MigrationPlan(
        directory=directory,
        layout=layout,
        data_dir=root,
        data_set=data_dir is not None,
        pairs=tuple(pairs),
        snapshot_files=tuple(renamed),
        english_documents=english,
        document_conflicts=tuple(document_conflicts),
        manifest=_manifest_changes(data),
    )


def layout_report(plan: MigrationPlan) -> LayoutReport:
    """Return a project's layout as its marker and its folders show it (E8, E9).

    A folder or a document under the names that are not the marker's makes
    the project ``mixed``: the old names in a project marked ``en``, the
    new ones in a project without the marker (whose migration stopped
    before the manifest, the marker's place).
    """
    found: list[tuple[Path, Path]] = []
    for pair in plan.pairs:
        stray = pair.old if plan.layout == "en" else pair.new
        if os.path.lexists(stray):
            found.append((pair.old, pair.new))
    if plan.layout == "en":
        found.extend(
            (document, document.with_name(ENGLISH.snapshot_file))
            for document in plan.snapshot_files[:1]
        )
    elif plan.english_documents and not found:
        root = plan.data_dir
        if root is not None:
            found.append((root / POLISH.snapshots, root / ENGLISH.snapshots))
    if found:
        return LayoutReport("mixed", tuple(found))
    return LayoutReport("new" if plan.layout == "en" else "old")


def require_migratable(plan: MigrationPlan) -> None:
    """Refuse a plan while a snapshot is being made, or with a conflict.

    Raises
    ------
    ConflictError
        ``snapshot_running`` (``require_no_snapshot_running``);
        ``migration_conflict``: an entry, or the default data folder, under
        both names, the first two paths in ``details.paths`` and every pair
        (at most ``MAX_LISTED_CONFLICTS``) in ``details.conflicts``.
    """
    require_no_snapshot_running(plan)
    conflicts = plan.conflicts
    if conflicts:
        first = conflicts[0]
        raise ConflictError(
            message(
                "project.migration_conflict",
                old=first.old,
                new=first.new,
                count=len(conflicts),
            ),
            reason="migration_conflict",
            details={
                "paths": [str(first.old), str(first.new)],
                "conflicts": [
                    [str(item.old), str(item.new)]
                    for item in conflicts[:MAX_LISTED_CONFLICTS]
                ],
            },
            hint=message("fix.migration_conflict"),
        )


def require_no_snapshot_running(plan: MigrationPlan) -> None:
    """Refuse a migration while a snapshot is being made in the data folder.

    Raises
    ------
    ConflictError
        ``snapshot_running``: ``.incoming/`` of the folder of the snapshots
        holds entries (``running_snapshot``), that folder in
        ``details.path``.
    """
    incoming = running_snapshot(plan)
    if incoming is not None:
        raise ConflictError(
            message("project.migration_snapshot_running", path=incoming),
            reason="snapshot_running",
            details={"path": str(incoming)},
            hint=message("fix.migration_snapshot_running", path=incoming),
        )


def running_snapshot(plan: MigrationPlan) -> Path | None:
    """Return a working directory of snapshots holding entries, ``None`` if none.

    ``.incoming/`` of either folder of the snapshots: a snapshot is being
    made, or one was interrupted and its leftover waits for a person.
    """
    root = plan.data_dir
    if root is None:
        return None
    for name in SNAPSHOT_FOLDERS:
        incoming = root / name / INCOMING_DIR
        try:
            with os.scandir(incoming) as entries:
                if any(True for _ in entries):
                    return incoming
        except (FileNotFoundError, NotADirectoryError):
            continue
        except OSError:
            return incoming
    return None


def migrate_project_folders(
    directory: Path,
    *,
    data_dir: Path | None,
    wait_s: float = LOCK_WAIT_S,
    on_step: Callable[[MigrationStep], None] | None = None,
) -> MigrationPlan:
    """Migrate a project to 0.5.1's names under its lock; return the plan run.

    The file is read again and the plan made under the lock, then refused
    when it holds a conflict or a snapshot is being made (nothing moved),
    run in the order of ``MIGRATION_STEPS``, and the manifest written last,
    keeping its modification time. A plan with nothing to do
    (``unchanged``) writes nothing.

    Parameters
    ----------
    directory : Path
        The project directory (``access_key``).
    data_dir : Path or None
        The data folder of ``own_data_dirs``; ``None``: the default one.
    wait_s : float, optional
        How long a lock held by another writer is waited for.
    on_step : Callable[[MigrationStep], None] or None, optional
        Called as each step is done; tests stop the run there.

    Raises
    ------
    ProjectFileError
        The file is invalid or of a newer format: nothing is moved.
    ProjectLockedError
        Another writer held the lock past ``wait_s``.
    ConflictError
        ``migration_conflict`` or ``snapshot_running`` (``require_migratable``).
    ProjectFileWriteError
        An entry could not be moved or the file written: what moved before
        stays moved, and a run again completes the migration.
    """
    with project_lock(directory, wait_s=wait_s):
        data = read_project_json(directory)
        parse_document(data)
        plan = plan_migration(directory, data, data_dir=data_dir)
        require_migratable(plan)
        if plan.unchanged:
            return plan
        _run(plan, on_step)
    return plan


def english_manifest(data: MutableMapping[str, Any]) -> None:
    """Change a project file's JSON object to the new names, in place.

    ``area.path`` and every plan group's call option naming an area file
    below ``obszary/`` name it below ``areas/``; ``layout: "en"`` follows
    ``schema``. Every other member stays as it was, in its place.
    """
    area = data.get("area")
    if isinstance(area, dict):
        path = area.get("path")
        if isinstance(path, str) and path.startswith(f"{POLISH.areas}/"):
            area["path"] = _english_area(path)
    for _, options, name, value in _old_area_options(data):
        options[name] = _english_area(value)
    if data.get(LAYOUT_MEMBER) != LAYOUT_EN:
        items = [item for item in data.items() if item[0] != LAYOUT_MEMBER]
        data.clear()
        for key, value in items:
            data[key] = value
            if key == "schema":
                data[LAYOUT_MEMBER] = LAYOUT_EN
        data.setdefault(LAYOUT_MEMBER, LAYOUT_EN)


def _run(plan: MigrationPlan, on_step: Callable[[MigrationStep], None] | None) -> None:
    """Run each step of a plan in turn; the lock is held."""
    by_kind = {pair.kind: pair for pair in plan.pairs}
    for step in MIGRATION_STEPS:
        try:
            if step == "snapshot_files":
                for document in plan.snapshot_files:
                    _rename_document(document)
            elif step == "manifest":
                if plan.manifest.changed:
                    _write_manifest(plan.directory)
            elif step in by_kind:
                _run_pair(by_kind[step])
        except OSError as error:
            raise _move_failed(error) from error
        if on_step is not None:
            on_step(step)


def _run_pair(pair: MigrationPair) -> None:
    """Rename a folder, or move its entries into its namesake and remove it."""
    if pair.action == "rename":
        rename_exclusive(pair.old, pair.new)
    elif pair.action == "move_entries":
        for source, target in pair.moves:
            _move(source, target)
        for emptied in pair.emptied:
            with contextlib.suppress(FileNotFoundError):
                emptied.rmdir()


def _rename_document(document: Path) -> None:
    """Rename a snapshot's ``migawka.json`` to ``snapshot.json``, bytes unchanged."""
    with _owner_writable(document.parent):
        rename_exclusive(document, document.with_name(ENGLISH.snapshot_file))


def _move(source: Path, target: Path) -> None:
    """Move one entry to another parent; never replace one.

    A directory changing its parent needs the right to write it (its ``..``
    changes): a read-only one, a snapshot's ``0555``, gets its owner's write
    bit for the move and its mode back at its new place.
    """
    found = os.lstat(source)
    if not stat.S_ISDIR(found.st_mode) or os.access(source, os.W_OK):
        rename_exclusive(source, target)
        return
    mode = stat.S_IMODE(found.st_mode)
    os.chmod(source, mode | stat.S_IWUSR)
    try:
        rename_exclusive(source, target)
    except BaseException:
        os.chmod(source, mode)
        raise
    os.chmod(target, mode)


@contextlib.contextmanager
def _owner_writable(directory: Path) -> Iterator[None]:
    """Give a read-only directory its owner's write bit while the block runs."""
    if os.access(directory, os.W_OK | os.X_OK):
        yield
        return
    mode = stat.S_IMODE(os.lstat(directory).st_mode)
    os.chmod(directory, mode | stat.S_IWUSR | stat.S_IXUSR)
    try:
        yield
    finally:
        os.chmod(directory, mode)


def _write_manifest(directory: Path) -> None:
    """Write the new names into the project file, keeping its modification time."""
    path = directory / PROJECT_FILE
    before = os.stat(path)
    change_locked_project_file(directory, english_manifest)
    os.utime(path, ns=(before.st_atime_ns, before.st_mtime_ns))


def _move_failed(error: OSError) -> ProjectFileWriteError:
    """Return the refusal of an entry that could not be moved."""
    where = error.filename or ""
    return ProjectFileWriteError(
        with_detail(
            message("project.migration_failed", path=where),
            error.strerror or str(error),
        ),
        hint=message("fix.migration_failed"),
    )


def _data_pair(old: Path, new: Path) -> MigrationPair:
    """Plan the default data folder: renamed whole, never merged (two stay apart)."""
    has_old, has_new = os.path.lexists(old), os.path.lexists(new)
    if has_old and has_new:
        return MigrationPair(
            "data", old, new, "conflict", (), (), (EntryConflict(old, new),)
        )
    return MigrationPair("data", old, new, "rename" if has_old else "unchanged")


def _data_root(pair: MigrationPair) -> Path | None:
    """Return the default data folder as it is now; ``None`` without one, or a link."""
    for path in (pair.old, pair.new):
        if os.path.lexists(path):
            return None if os.path.islink(path) else path
    return None


def _folder_pair(
    kind: FolderKind,
    old: Path,
    new: Path,
    *,
    leaf: Callable[[Path], bool] = lambda path: False,
) -> MigrationPair:
    """Plan a folder of the project under both names."""
    has_old, has_new = os.path.lexists(old), os.path.lexists(new)
    if not has_old:
        return MigrationPair(kind, old, new, "unchanged")
    if not has_new:
        return MigrationPair(kind, old, new, "rename")
    if not (_plain_directory(old) and _plain_directory(new)):
        return MigrationPair(
            kind, old, new, "conflict", conflicts=(EntryConflict(old, new),)
        )
    moves: list[tuple[Path, Path]] = []
    emptied: list[Path] = []
    conflicts: list[EntryConflict] = []
    if kind == "exports":
        _merge_exports(old, new, moves, conflicts)
        emptied.append(old)
    else:
        _merge(old, new, moves, emptied, conflicts, leaf)
    action: PairAction = "conflict" if conflicts else "move_entries"
    return MigrationPair(
        kind, old, new, action, tuple(moves), tuple(emptied), tuple(conflicts)
    )


def _merge(
    old: Path,
    new: Path,
    moves: list[tuple[Path, Path]],
    emptied: list[Path],
    conflicts: list[EntryConflict],
    leaf: Callable[[Path], bool],
) -> None:
    """Plan moving the entries of ``old`` into ``new``, down to the leaves.

    An entry ``new`` lacks moves whole; one both hold is entered when it is
    a directory on both sides and a leaf on neither (a snapshot is a leaf),
    else it is a conflict. ``old`` is removed after its entries.
    """
    for entry in _entries(old):
        source, target = Path(entry.path), new / entry.name
        if not os.path.lexists(target):
            moves.append((source, target))
        elif (
            entry.is_dir(follow_symlinks=False)
            and _plain_directory(target)
            and not leaf(source)
            and not leaf(target)
        ):
            _merge(source, target, moves, emptied, conflicts, leaf)
        else:
            conflicts.append(EntryConflict(source, target))
    emptied.append(old)


def _merge_exports(
    old: Path,
    new: Path,
    moves: list[tuple[Path, Path]],
    conflicts: list[EntryConflict],
) -> None:
    """Plan moving the exports of ``old`` into ``new``: each with its ZIP.

    An export is its directory ``<name>`` and its ``<name>.zip``; one whose
    directory or ZIP ``new`` holds already is a conflict.
    """
    groups: dict[str, list[Path]] = {}
    for entry in _entries(old):
        stem = entry.name.removesuffix(".zip")
        groups.setdefault(stem, []).append(Path(entry.path))
    for stem, members in groups.items():
        taken = [
            new / name for name in (stem, f"{stem}.zip") if os.path.lexists(new / name)
        ]
        if taken:
            conflicts.append(EntryConflict(members[0], taken[0]))
        else:
            moves.extend((member, new / member.name) for member in members)


def _entries(directory: Path) -> list[os.DirEntry[str]]:
    """Return a directory's entries by name."""
    with os.scandir(directory) as found:
        return sorted(found, key=lambda entry: entry.name)


def _plain_directory(path: Path) -> bool:
    """Whether ``path`` is a directory and no symbolic link."""
    try:
        return stat.S_ISDIR(os.lstat(path).st_mode)
    except OSError:
        return False


def _is_snapshot(path: Path) -> bool:
    """Whether ``path`` is a snapshot: a directory holding its document."""
    return _plain_directory(path) and any(
        _regular(path / name) for name in (ENGLISH.snapshot_file, POLISH.snapshot_file)
    )


def _regular(path: Path) -> bool:
    """Whether ``path`` is a regular file and no symbolic link."""
    try:
        return stat.S_ISREG(os.lstat(path).st_mode)
    except OSError:
        return False


def _snapshot_documents(
    folder: Path,
) -> tuple[list[Path], int, list[EntryConflict]]:
    """Find the snapshots' documents in a folder of snapshots.

    Returns the documents named ``migawka.json`` to rename, the number named
    ``snapshot.json`` already, and the directories holding both. Hidden
    directories (``.incoming/``) and symbolic links are not entered.
    """
    renamed: list[Path] = []
    conflicts: list[EntryConflict] = []
    english = 0
    if not _plain_directory(folder):
        return renamed, english, conflicts
    pending = [folder]
    while pending:
        directory = pending.pop()
        old = directory / POLISH.snapshot_file
        new = directory / ENGLISH.snapshot_file
        if directory != folder and (_regular(old) or _regular(new)):
            if not _regular(old):
                english += 1
            elif os.path.lexists(new):
                conflicts.append(EntryConflict(old, new))
            else:
                renamed.append(old)
            continue
        try:
            entries = _entries(directory)
        except OSError:
            continue
        pending.extend(
            Path(entry.path)
            for entry in reversed(entries)
            if not entry.name.startswith(".") and entry.is_dir(follow_symlinks=False)
        )
    return renamed, english, conflicts


def _manifest_changes(data: Mapping[str, Any]) -> ManifestChanges:
    """Return what a run changes in a project file's JSON object."""
    area = data.get("area")
    path = area.get("path") if isinstance(area, dict) else None
    moved = (
        (path, _english_area(path))
        if isinstance(path, str) and path.startswith(f"{POLISH.areas}/")
        else None
    )
    return ManifestChanges(
        area_path=moved,
        call_options=sum(1 for _ in _old_area_options(data)),
        layout=data.get(LAYOUT_MEMBER) != LAYOUT_EN,
    )


def _old_area_options(
    data: Mapping[str, Any],
) -> Iterator[tuple[Mapping[str, Any], dict[str, Any], str, str]]:
    """Yield each plan group's call option naming an area file below ``obszary/``.

    Each as ``(call, options, name, value)``.
    """
    groups = data.get("groups")
    for group in groups if isinstance(groups, list) else ():
        origin = group.get("origin") if isinstance(group, dict) else None
        if not isinstance(origin, dict) or origin.get("kind") != "plan":
            continue
        calls = origin.get("calls")
        for call in calls if isinstance(calls, list) else ():
            options = call.get("options") if isinstance(call, dict) else None
            if not isinstance(options, dict):
                continue
            for name, value in list(options.items()):
                if isinstance(value, str) and _OLD_AREA_FILE.fullmatch(value):
                    yield call, options, name, value


def _english_area(path: str) -> str:
    """Return an area file's path below ``areas/`` instead of ``obszary/``."""
    return f"{ENGLISH.areas}/{path.removeprefix(f'{POLISH.areas}/')}"

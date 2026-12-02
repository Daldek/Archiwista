"""A project's move from 0.5.0's folder names to 0.5.1's (A-ADR-062, Test 11).

A project written by 0.5.0 keeps ``obszary/``, ``eksport/``, ``dane/`` with
``.wersje/`` and ``migawka.json``. The plan lists every rename and the
manifest's changes and writes nothing; a run renames each folder on its file
system, so every file stays byte-identical with its mode and time under its
new path, and writes the manifest last with only ``area.path``, the calls'
area options and ``layout`` changed, keeping its modification time. A run
stopped after any step leaves a mixed project that still reads and completes
when run again; a finished project is ``unchanged``. A folder under both
names gives up its entries; an entry under both names, or the default data
folder under both, is a conflict with nothing moved. A data folder of
``own_data_dirs`` keeps its name; a snapshot being made, a held lock and an
unreadable file refuse the migration.
"""

import json
import os
import stat
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest

from archiwista.errors import ConflictError, ProjectFileError, ProjectLockedError
from archiwista.project_layout import ENGLISH, POLISH, FolderNames, Layout, folder_names
from archiwista.projects import (
    LOCK_NAME,
    LOCK_OWNER,
    PROJECT_FILE,
    PlanOrigin,
    area_json,
    change_project_file,
    parse_document,
    project_area_options,
    read_project_area,
    read_project_file,
    read_project_json,
    write_area_file,
)
from archiwista.projects.exports import list_exports
from archiwista.projects.migration import (
    MIGRATION_STEPS,
    EntryConflict,
    MigrationPlan,
    MigrationStep,
    layout_report,
    migrate_project_folders,
    plan_migration,
)
from tests.fixtures.own_data import write_snapshot_fixture
from tests.fixtures.project_folders import (
    AREA,
    OTHER_AREA,
    OldProject,
    write_data,
    write_export,
    write_old_project,
    write_project,
)

posix_only = pytest.mark.skipif(os.name != "posix", reason="POSIX modes")
# 0.5.0's relative names and 0.5.1's, the deeper ones first.
RENAMES = (
    (f"{POLISH.data}/{POLISH.snapshots}/", f"{ENGLISH.data}/{ENGLISH.snapshots}/"),
    (f"{POLISH.data}/", f"{ENGLISH.data}/"),
    (f"{POLISH.exports}/", f"{ENGLISH.exports}/"),
    (f"{POLISH.areas}/", f"{ENGLISH.areas}/"),
)
# A file's bytes, mode and modification time.
type Seen = tuple[bytes, int, int]


class _Stopped(Exception):
    """A run stopped by a test after one of its steps."""


def _old_project(tmp_path: Path) -> OldProject:
    """Write a project as 0.5.0 left it with every folder (``write_old_project``)."""
    return write_old_project(tmp_path / "projekty" / "raba")


def _files(root: Path) -> dict[str, Seen]:
    """Return every file below ``root`` but the project file: bytes, mode, time."""
    found: dict[str, Seen] = {}
    for path in sorted(root.rglob("*")):
        status = path.lstat()
        if stat.S_ISREG(status.st_mode) and path.name != PROJECT_FILE:
            found[path.relative_to(root).as_posix()] = (
                path.read_bytes(),
                stat.S_IMODE(status.st_mode),
                status.st_mtime_ns,
            )
    return found


def _directories(root: Path) -> dict[str, int]:
    """Return every directory below ``root`` with its mode."""
    return {
        path.relative_to(root).as_posix(): stat.S_IMODE(path.lstat().st_mode)
        for path in sorted(root.rglob("*"))
        if path.is_dir() and not path.is_symlink()
    }


def _renamed(path: str) -> str:
    """Return a relative path (a folder's too) under 0.5.1's names."""
    for old, new in RENAMES:
        if f"{path}/".startswith(old):
            path = (new + f"{path}/".removeprefix(old)).removesuffix("/")
            break
    if path.startswith(f"{ENGLISH.data}/{ENGLISH.snapshots}/"):
        head, _, name = path.rpartition("/")
        if name == POLISH.snapshot_file:
            path = f"{head}/{ENGLISH.snapshot_file}"
    return path


def _english(manifest: dict[str, Any]) -> dict[str, Any]:
    """Return a 0.5.0 project file as the migration writes it."""
    english = json.loads(
        json.dumps(manifest).replace(f'"{POLISH.areas}/', f'"{ENGLISH.areas}/')
    )
    return {"schema": english.pop("schema"), "layout": "en", **english}


def _stop_after(step: MigrationStep) -> Callable[[MigrationStep], None]:
    """Return an ``on_step`` hook that stops a run after ``step``."""

    def stop(done: MigrationStep) -> None:
        if done == step:
            raise _Stopped(step)

    return stop


def _hold_lock(directory: Path) -> None:
    lock = directory / LOCK_NAME
    lock.mkdir()
    (lock / LOCK_OWNER).write_text("inny-komputer_4242 2026-12-02T12:00:00Z\n")


def _listing(directory: Path, layout: Layout) -> list[tuple[Any, ...]]:
    """Return the exports as ``GET …/exports`` lists them, without their path."""
    mtime = (directory / PROJECT_FILE).stat().st_mtime
    return [
        (item.name, item.files, item.zip, item.written_at, item.changed_since)
        for item in list_exports(directory, mtime, layout)
    ]


def _plan(directory: Path, data_dir: Path | None = None) -> MigrationPlan:
    return plan_migration(directory, read_project_json(directory), data_dir=data_dir)


@posix_only
def test_migration_plan_lists_every_rename_and_the_manifest_and_writes_nothing(
    tmp_path: Path,
) -> None:
    """``--check``'s plan: four renames, three documents, the manifest's changes."""
    project = _old_project(tmp_path)
    directory = project.directory
    files, folders = _files(tmp_path), _directories(tmp_path)
    raw = (directory / PROJECT_FILE).read_bytes()

    # Act
    plan = _plan(directory)

    # Assert
    data = directory / POLISH.data
    assert [(p.kind, p.old, p.new, p.action) for p in plan.pairs] == [
        ("snapshots", data / POLISH.snapshots, data / ENGLISH.snapshots, "rename"),
        ("data", data, directory / ENGLISH.data, "rename"),
        ("exports", directory / POLISH.exports, directory / ENGLISH.exports, "rename"),
        ("areas", directory / POLISH.areas, directory / ENGLISH.areas, "rename"),
    ]
    assert sorted(plan.snapshot_files) == sorted(
        snapshot / POLISH.snapshot_file for snapshot in project.snapshots
    )
    area = f"{AREA.id}.geojson"
    assert plan.manifest.area_path == (
        f"{POLISH.areas}/{area}",
        f"{ENGLISH.areas}/{area}",
    )
    assert (plan.manifest.call_options, plan.manifest.layout) == (2, True)
    assert (plan.layout, plan.data_dir, plan.data_set) == ("pl", data, False)
    assert plan.conflicts == () and not plan.unchanged
    assert layout_report(plan).state == "old"
    assert (_files(tmp_path), _directories(tmp_path)) == (files, folders)
    assert (directory / PROJECT_FILE).read_bytes() == raw


@posix_only
def test_migration_run_moves_every_file_byte_identical_and_writes_the_manifest_last(
    tmp_path: Path,
) -> None:
    """Every file keeps bytes, mode and time; the manifest changes only its paths."""
    project = _old_project(tmp_path)
    directory = project.directory
    before = _files(directory)
    modes = _directories(directory)
    stamp = (directory / PROJECT_FILE).stat()
    exports = _listing(directory, "pl")
    document = read_project_file(directory)
    steps: list[MigrationStep] = []

    # Act
    plan = migrate_project_folders(directory, data_dir=None, on_step=steps.append)

    # Assert: the files, under their new names only.
    assert steps == list(MIGRATION_STEPS)
    assert _files(directory) == {_renamed(path): seen for path, seen in before.items()}
    assert _directories(directory) == {
        _renamed(path): mode for path, mode in modes.items()
    }
    for snapshot in project.snapshots:
        moved = directory / _renamed(snapshot.relative_to(directory).as_posix())
        assert stat.S_IMODE(moved.stat().st_mode) == 0o555
    assert not any(
        (directory / name).exists()
        for name in (POLISH.areas, POLISH.exports, POLISH.data)
    )
    # The manifest: only area.path, the calls' options and layout; time kept.
    written = read_project_json(directory)
    assert written == _english(project.manifest)
    assert list(written) == ["schema", "layout", *list(project.manifest)[1:]]
    assert written["schema"] == "archiwista-project/1"
    after = (directory / PROJECT_FILE).stat()
    assert after.st_mtime_ns == stamp.st_mtime_ns
    migrated = read_project_file(directory)
    assert migrated.layout == "en"
    assert (migrated.groups[1], migrated.stores, migrated.name) == (
        document.groups[1],
        document.stores,
        document.name,
    )
    assert [group.pins for group in migrated.groups] == [
        group.pins for group in document.groups
    ]
    # What reads the project: the area, the calls' files, the exports.
    assert migrated.area is not None
    assert read_project_area(directory, migrated.area) == AREA.geometry
    origin = migrated.groups[0].origin
    assert isinstance(origin, PlanOrigin)
    assert project_area_options(origin.calls[0].options, directory)["area"] == str(
        directory / ENGLISH.areas / f"{AREA.id}.geojson"
    )
    assert _listing(directory, "en") == exports
    assert [item[-1] for item in exports] == [True, False]
    assert layout_report(_plan(directory)).state == "new"
    assert plan.manifest.changed


@posix_only
def test_migration_second_run_is_unchanged_and_writes_nothing(tmp_path: Path) -> None:
    """A migrated project has nothing to do: the same files, the same manifest."""
    directory = _old_project(tmp_path).directory
    migrate_project_folders(directory, data_dir=None)
    files, folders = _files(directory), _directories(directory)
    stamp = (directory / PROJECT_FILE).stat()

    # Act
    plan = migrate_project_folders(directory, data_dir=None)

    # Assert
    assert plan.unchanged
    assert {pair.action for pair in plan.pairs} == {"unchanged"}
    assert (plan.snapshot_files, plan.manifest.changed) == ((), False)
    assert (_files(directory), _directories(directory)) == (files, folders)
    again = (directory / PROJECT_FILE).stat()
    assert (again.st_ino, again.st_mtime_ns) == (stamp.st_ino, stamp.st_mtime_ns)


@posix_only
@pytest.mark.parametrize("step", MIGRATION_STEPS)
def test_migration_stopped_after_a_step_reads_as_mixed_and_completes_when_run_again(
    tmp_path: Path, step: MigrationStep
) -> None:
    """Until the manifest the project is mixed and reads; a second run completes it."""
    project = _old_project(tmp_path)
    directory = project.directory
    before = _files(directory)
    modes = _directories(directory)
    stamp = (directory / PROJECT_FILE).stat()

    # Act
    with pytest.raises(_Stopped):
        migrate_project_folders(directory, data_dir=None, on_step=_stop_after(step))
    stopped = layout_report(_plan(directory))
    document = read_project_file(directory)
    area = (
        None if document.area is None else read_project_area(directory, document.area)
    )
    plan = migrate_project_folders(directory, data_dir=None)

    # Assert
    assert not (directory / LOCK_NAME).exists()
    assert stopped.state == ("new" if step == "manifest" else "mixed")
    assert area == AREA.geometry
    assert plan.unchanged == (step == "manifest")
    assert _files(directory) == {_renamed(path): seen for path, seen in before.items()}
    assert _directories(directory) == {
        _renamed(path): mode for path, mode in modes.items()
    }
    assert read_project_json(directory) == _english(project.manifest)
    assert (directory / PROJECT_FILE).stat().st_mtime_ns == stamp.st_mtime_ns
    assert layout_report(_plan(directory)).state == "new"


@posix_only
def test_migration_folders_under_both_names_give_up_their_entries(
    tmp_path: Path,
) -> None:
    """What 0.5.0 wrote into a migrated project moves in beside what was there.

    An export under ``eksport/`` with its ZIP, snapshots under ``.wersje/``
    (one of a file whose ``.versions/`` folder exists, one of another file)
    and an area under ``obszary/`` that the manifest records: each moves into
    the folder of the new name, the snapshots' ``0555`` directories keep their
    mode, the old folders go, and the manifest names the area below
    ``areas/``, keeping ``layout`` and its time.
    """
    directory = tmp_path / "projekty" / "raba"
    write_project(directory, "en")
    write_export(directory / ENGLISH.exports, "hydrograf", zipped=True)
    data = directory / ENGLISH.data
    english = write_data(data, "en")
    # What Archiwista 0.5.0 wrote since: it reads no marker.
    write_export(directory / POLISH.exports, "raport", zipped=True)
    (data / "pomiary.csv").write_text("a;b\n5;6\n", encoding="utf-8")
    later = write_snapshot_fixture(
        data, "pomiary.csv", created_at=datetime(2026, 12, 1, tzinfo=UTC), layout="pl"
    )
    (data / "nowy.csv").write_text("x\n", encoding="utf-8")
    other = write_snapshot_fixture(
        data, "nowy.csv", created_at=datetime(2026, 12, 1, tzinfo=UTC), layout="pl"
    )
    ref = write_area_file(directory, OTHER_AREA, "pl")
    change_project_file(directory, lambda raw: raw.update(area=area_json(ref)))
    manifest = read_project_json(directory)
    stamp = (directory / PROJECT_FILE).stat()
    versions = data / ENGLISH.snapshots
    plan = _plan(directory)
    report = layout_report(plan)

    # Act
    migrate_project_folders(directory, data_dir=None)

    # Assert: the plan moved entries, the old folders are gone.
    assert [(p.kind, p.action) for p in plan.pairs] == [
        ("snapshots", "move_entries"),
        ("data", "unchanged"),
        ("exports", "move_entries"),
        ("areas", "move_entries"),
    ]
    old = data / POLISH.snapshots
    assert plan.pairs[0].moves == (
        (old / "nowy.csv", versions / "nowy.csv"),
        (old / "pomiary.csv" / later.label, versions / "pomiary.csv" / later.label),
    )
    assert report.state == "mixed"
    assert (old, versions) in report.pairs
    assert (directory / POLISH.exports, directory / ENGLISH.exports) in report.pairs
    for folder in (old, directory / POLISH.exports, directory / POLISH.areas):
        assert not folder.exists()
    assert sorted(path.name for path in (directory / ENGLISH.exports).iterdir()) == [
        "hydrograf",
        "hydrograf.zip",
        "raport",
        "raport.zip",
    ]
    moved = (
        versions / "pomiary.csv" / later.label,
        versions / "nowy.csv" / other.label,
        *english,
    )
    for snapshot in moved:
        assert stat.S_IMODE(snapshot.stat().st_mode) == 0o555
        assert sorted(path.name for path in snapshot.iterdir()) == sorted(
            [snapshot.parent.name, ENGLISH.snapshot_file]
        )
    assert (
        versions / "nowy.csv" / other.label / ENGLISH.snapshot_file
    ).read_bytes() == (
        json.dumps(other.document, ensure_ascii=False, indent=2) + "\n"
    ).encode()
    area = f"{OTHER_AREA.id}.geojson"
    assert sorted(os.listdir(directory / ENGLISH.areas)) == sorted(
        [f"{AREA.id}.geojson", area]
    )
    written = read_project_json(directory)
    assert written["area"]["path"] == f"{ENGLISH.areas}/{area}"
    assert written == {
        **manifest,
        "area": {**manifest["area"], "path": f"{ENGLISH.areas}/{area}"},
    }
    assert (directory / PROJECT_FILE).stat().st_mtime_ns == stamp.st_mtime_ns
    assert layout_report(_plan(directory)).state == "new"


def _both_data_folders(directory: Path) -> tuple[Path, Path]:
    (directory / ENGLISH.data).mkdir()
    (directory / ENGLISH.data / "nowe.csv").write_text("x\n", encoding="utf-8")
    return directory / POLISH.data, directory / ENGLISH.data


def _both_area_files(directory: Path) -> tuple[Path, Path]:
    name = f"{AREA.id}.geojson"
    (directory / ENGLISH.areas).mkdir()
    (directory / ENGLISH.areas / name).write_bytes(b"{}\n")
    return directory / POLISH.areas / name, directory / ENGLISH.areas / name


def _both_exports(directory: Path) -> tuple[Path, Path]:
    (directory / ENGLISH.exports).mkdir()
    (directory / ENGLISH.exports / "raport.zip").write_bytes(b"PK")
    return (
        directory / POLISH.exports / "raport",
        directory / ENGLISH.exports / "raport.zip",
    )


def _both_snapshots(directory: Path) -> tuple[Path, Path]:
    old = directory / POLISH.data / POLISH.snapshots / "pomiary.csv"
    label = min(os.listdir(old))
    new = directory / POLISH.data / ENGLISH.snapshots / "pomiary.csv" / label
    new.mkdir(parents=True)
    (new / ENGLISH.snapshot_file).write_text("{}", encoding="utf-8")
    return old / label, new


@posix_only
@pytest.mark.parametrize(
    "both",
    [_both_data_folders, _both_area_files, _both_exports, _both_snapshots],
    ids=["data_folder", "area_file", "export", "snapshot"],
)
def test_migration_an_entry_under_both_names_is_a_conflict_with_nothing_moved(
    tmp_path: Path, both: Callable[[Path], tuple[Path, Path]]
) -> None:
    """The plan lists the conflict; a run refuses it naming both paths."""
    directory = _old_project(tmp_path).directory
    old, new = both(directory)
    files, folders = _files(tmp_path), _directories(tmp_path)
    raw = (directory / PROJECT_FILE).read_bytes()

    # Act
    plan = _plan(directory)
    with pytest.raises(ConflictError) as raised:
        migrate_project_folders(directory, data_dir=None)

    # Assert
    assert plan.conflicts == (EntryConflict(old, new),)
    assert raised.value.details["reason"] == "migration_conflict"
    assert raised.value.details["paths"] == [str(old), str(new)]
    assert raised.value.details["conflicts"] == [[str(old), str(new)]]
    assert (_files(tmp_path), _directories(tmp_path)) == (files, folders)
    assert (directory / PROJECT_FILE).read_bytes() == raw
    assert not (directory / LOCK_NAME).exists()


@posix_only
@pytest.mark.parametrize("where", ["inside", "outside"])
def test_migration_keeps_the_name_of_a_data_folder_of_own_data_dirs(
    tmp_path: Path, where: str
) -> None:
    """A person's data folder keeps its name; only its snapshots' names move."""
    project = _old_project(tmp_path)
    directory = project.directory
    folder = directory / POLISH.data
    if where == "outside":
        folder = folder.rename(tmp_path / "moje-dane")
    snapshots = [
        folder / path.relative_to(directory / POLISH.data) for path in project.snapshots
    ]

    # Act
    plan = migrate_project_folders(directory, data_dir=folder)

    # Assert
    assert (plan.data_dir, plan.data_set) == (folder, True)
    assert [pair.kind for pair in plan.pairs] == ["snapshots", "exports", "areas"]
    assert folder.is_dir() and not (directory / ENGLISH.data).exists()
    assert not (folder / POLISH.snapshots).exists()
    for snapshot in snapshots:
        moved = (
            folder / ENGLISH.snapshots / snapshot.relative_to(folder / POLISH.snapshots)
        )
        assert (moved / ENGLISH.snapshot_file).is_file()
        assert not (moved / POLISH.snapshot_file).exists()
        assert stat.S_IMODE(moved.stat().st_mode) == 0o555
    assert (folder / "pomiary.csv").is_file()
    assert read_project_file(directory).layout == "en"


@posix_only
@pytest.mark.parametrize("names", [POLISH, ENGLISH], ids=["wersje", "versions"])
def test_migration_is_refused_while_a_snapshot_is_being_made(
    tmp_path: Path, names: FolderNames
) -> None:
    """A working directory in ``.incoming/`` refuses it: ``snapshot_running``."""
    directory = _old_project(tmp_path).directory
    incoming = directory / POLISH.data / names.snapshots / ".incoming"
    (incoming / "pomiary.csv_4242_0f3a9c1d").mkdir(parents=True)
    files, folders = _files(tmp_path), _directories(tmp_path)
    raw = (directory / PROJECT_FILE).read_bytes()

    # Act
    with pytest.raises(ConflictError) as raised:
        migrate_project_folders(directory, data_dir=None)

    # Assert
    assert raised.value.details == {"reason": "snapshot_running", "path": str(incoming)}
    assert (_files(tmp_path), _directories(tmp_path)) == (files, folders)
    assert (directory / PROJECT_FILE).read_bytes() == raw


def test_migration_is_refused_while_another_writer_holds_the_lock(
    tmp_path: Path,
) -> None:
    """A held lock is waited for, then ``project_locked``; nothing moves."""
    directory = _old_project(tmp_path).directory
    _hold_lock(directory)
    files = _files(tmp_path)

    # Act
    with pytest.raises(ProjectLockedError) as raised:
        migrate_project_folders(directory, data_dir=None, wait_s=0.2)

    # Assert
    assert raised.value.details["reason"] == "project_locked"
    assert _files(tmp_path) == files
    assert (directory / POLISH.areas).is_dir() and (directory / POLISH.exports).is_dir()


@pytest.mark.parametrize(
    ("change", "reason"),
    [
        ({"schema": "archiwista-project/2"}, "unsupported_project_schema"),
        ({"layout": "pl"}, "invalid_project_file"),
    ],
)
def test_migration_is_refused_for_a_project_file_it_cannot_read(
    tmp_path: Path, change: dict[str, str], reason: str
) -> None:
    """A newer or invalid file refuses it; nothing moves."""
    directory = _old_project(tmp_path).directory
    path = directory / PROJECT_FILE
    path.write_text(json.dumps({**read_project_json(directory), **change}), "utf-8")
    files = _files(tmp_path)

    # Act
    with pytest.raises(ProjectFileError) as raised:
        migrate_project_folders(directory, data_dir=None)

    # Assert
    assert raised.value.details["reason"] == reason
    assert _files(tmp_path) == files


def test_migration_new_project_is_in_the_new_names_already(tmp_path: Path) -> None:
    """A project 0.5.1 created is ``unchanged`` and its layout ``new``."""
    directory = tmp_path / "projekty" / "raba"
    write_project(directory, "en")
    write_export(directory / ENGLISH.exports, "hydrograf", zipped=False)
    write_data(directory / ENGLISH.data, "en")

    # Act
    plan = _plan(directory)

    # Assert
    assert plan.unchanged
    assert layout_report(plan).state == "new"
    assert parse_document(read_project_json(directory)).layout == "en"
    assert folder_names("en") == ENGLISH

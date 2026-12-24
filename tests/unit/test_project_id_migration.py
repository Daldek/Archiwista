"""A project's stable ``id``: given at its first load, kept across moves (A-ADR-071).

A project file written before the member ``id`` gets one when a scan reads it.
Its access entry, kept until then under its directory, and its history go by the
``id`` from that moment, wherever the directory lies. The file as it was stays
beside it, and so does the state database as it was before its schema 2.
"""

import json
import os
import shutil
import sqlite3
import subprocess
import sys
from collections.abc import Iterator
from contextlib import closing
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from itertools import count
from pathlib import Path

import pytest

from archiwista.auth import ALL_PROJECTS, LOCAL_OWNER, Principal, access_key
from archiwista.auth.authorize import Authorizer
from archiwista.config import AppSettings
from archiwista.doctor import project_id_checks
from archiwista.errors import ProjectFileError
from archiwista.index import IndexQueries, IndexWriter, initialize, scan_projects
from archiwista.index.projects import learn_projects
from archiwista.projects import (
    ID_COPY_NAME,
    LOCK_NAME,
    PROJECT_FILE,
    ProjectDocument,
    change_project_file,
    give_project_id,
    parse_document,
    read_project_file,
    remove_project_files,
)
from archiwista.state import (
    STATE_SCHEMA_VERSION,
    ActionQuery,
    StateStore,
    dump_state,
    export_state,
    import_state,
)
from archiwista.state.schema import MIGRATIONS, migration_copy
from archiwista.state.schema import initialize as initialize_state

CREATED = datetime(2026, 10, 1, 9, 0, tzinfo=UTC)
# A file of an older Archiwista, with a member this version does not know.
OLD_FILE = json.dumps(
    {
        "schema": "archiwista-project/1",
        "name": "Raba",
        "description": "Zlewnia",
        "created_at": "2026-10-01T09:00:00Z",
        "created_by": "ola",
        "stores": [],
        "groups": [],
        "uwagi": {"kolejność": [2, 1]},
    },
    ensure_ascii=False,
).encode()
OLA = Principal("ola", "user", frozenset(), frozenset())
JAN = Principal("jan", "user", frozenset(), frozenset())
# Reads a project as a scan does; the parent lets every process go at once.
LOADER = """
import sys
from pathlib import Path
from archiwista.index.projects import record_project
from archiwista.index import IndexWriter, initialize
from archiwista.state import StateStore
directory, state, index = map(Path, sys.argv[1:])
initialize(index)
sys.stdout.write("ready\\n"); sys.stdout.flush()
sys.stdin.readline()
with IndexWriter(index) as writer:
    record_project(
        writer, StateStore(state), directory, stores=(), host_store=None, geo=None
    )
"""


@dataclass
class World:
    """A project directory with one old project, its index and a state database."""

    projects: Path
    index: Path
    state_file: Path
    state: StateStore = field(init=False)

    def __post_init__(self) -> None:
        """Make the databases, with the accounts of two people."""
        self.state = StateStore(self.state_file)
        for person in ("ola", "jan"):
            self.state.add_user(person, name=person, actor=LOCAL_OWNER)
        initialize(self.index)

    @property
    def raba(self) -> Path:
        """Return the directory of the old project."""
        return self.projects / "raba"

    def scan(self) -> None:
        """Read the project files into the index, as a scan of a store does."""
        with IndexWriter(self.index) as writer:
            scan_projects(
                writer,
                state=self.state,
                project_dirs=[self.projects],
                stores=(),
                host_store=None,
                geo=None,
            )

    def listed(self) -> dict[str, tuple[str, str]]:
        """Return the access key and the index's key of each project by directory."""
        with IndexQueries(self.index) as queries:
            return {
                item.directory: (item.access_key, item.key)
                for item in queries.projects(visible=ALL_PROJECTS)
            }

    def seen(self, person: Principal) -> set[str]:
        """Return the directories of the projects ``person`` sees in the index."""
        visible = self.authorizer().visible_projects(person)
        with IndexQueries(self.index) as queries:
            return {item.directory for item in queries.projects(visible=visible)}

    def authorizer(self) -> Authorizer:
        """Return the decisions of an installation open to everyone by default."""
        return Authorizer(self.state, lambda: AppSettings(stores=()))

    def history(self, directory: Path) -> list[str]:
        """Return the actions of the project in ``directory``, the oldest first."""
        key = access_key(directory)
        found = self.state.project_activity(key, self.listed()[key][1])
        return [entry.action for entry in reversed(found.entries)]


@pytest.fixture
def world(tmp_path: Path) -> Iterator[World]:
    """Give a project of an older Archiwista: private to Ola, with a history."""
    made = World(
        tmp_path / "projekty", tmp_path / "index.sqlite", tmp_path / "state.sqlite"
    )
    _old_project(made.raba)
    key = access_key(made.raba)
    made.state.record(OLA, "project.create", key)
    made.state.set_project_access(
        key, owner="ola", visibility="private", actor=LOCAL_OWNER
    )
    yield made


def _old_project(directory: Path, content: bytes = OLD_FILE) -> None:
    directory.mkdir(parents=True)
    (directory / PROJECT_FILE).write_bytes(content)


def _id(directory: Path) -> str:
    found = read_project_file(directory).id
    assert found is not None
    return found


def test_a_moved_project_keeps_its_id_permissions_and_history(world: World) -> None:
    """The first load gives the ``id``; a move changes the directory alone."""
    # Arrange
    world.scan()
    given = _id(world.raba)
    first = world.listed()[access_key(world.raba)]
    world.state.record(OLA, "project.update", given)

    # Act
    moved = world.projects / "2026" / "raba-2026"
    moved.parent.mkdir()
    world.raba.rename(moved)
    world.scan()

    # Assert
    place = access_key(moved)
    assert _id(moved) == given
    assert world.listed() == {place: first} == {place: (given, "raba")}
    access = world.state.project_access(given)
    assert access is not None
    assert (access.owner, access.visibility, access.directory) == (
        "ola",
        "private",
        place,
    )
    assert world.history(moved) == [
        "project.create",
        "project.access",
        "project.update",
    ]
    assert (world.seen(OLA), world.seen(JAN)) == ({place}, set())
    assert world.authorizer().can(OLA, "project.write", place)
    assert not world.authorizer().can(JAN, "project.write", place)


def test_a_new_project_in_the_old_place_takes_nothing_of_the_moved_one(
    world: World,
) -> None:
    """The directory of a moved project is free: its next project is another one."""
    # Arrange
    world.scan()
    world.raba.rename(world.projects / "raba-stara")

    # Act
    _old_project(world.raba)
    world.scan()

    # Assert
    assert _id(world.raba) != _id(world.projects / "raba-stara")
    assert world.state.project_access(access_key(world.raba)) is None
    assert world.history(world.raba) == []
    assert world.history(world.projects / "raba-stara") == [
        "project.create",
        "project.access",
    ]
    assert world.seen(JAN) == {access_key(world.raba)}


def test_the_first_load_writes_once_and_keeps_the_file_as_it_was(world: World) -> None:
    """Every other member and the file's time stay; a second load writes nothing."""
    # Arrange
    file = world.raba / PROJECT_FILE
    os.utime(file, ns=(1_700_000_000_000_000_000,) * 2)

    # Act
    world.scan()
    once = file.read_bytes()
    known = world.state.project_ids()
    world.scan()
    give_project_id(world.raba)

    # Assert
    written = json.loads(once)
    given = written.pop("id")
    assert written == json.loads(OLD_FILE)
    assert (world.raba / ID_COPY_NAME).read_bytes() == OLD_FILE
    assert file.stat().st_mtime_ns == 1_700_000_000_000_000_000
    assert file.read_bytes() == once
    assert world.state.project_ids() == known
    assert [(item.id, item.directory, item.former_key) for item in known] == [
        (given, access_key(world.raba), access_key(world.raba))
    ]
    assert not (world.raba / LOCK_NAME).exists()


def test_putting_the_copy_back_undoes_the_migration_of_the_file(world: World) -> None:
    """The file is what it was, its next load gives an ``id``; the copy stays."""
    # Arrange
    world.scan()
    first = _id(world.raba)

    # Act
    shutil.copyfile(world.raba / ID_COPY_NAME, world.raba / PROJECT_FILE)
    restored = (world.raba / PROJECT_FILE).read_bytes()
    world.scan()

    # Assert
    assert restored == OLD_FILE
    assert _id(world.raba) != first
    assert (world.raba / ID_COPY_NAME).read_bytes() == OLD_FILE


def test_processes_loading_a_project_at_once_give_it_one_id(world: World) -> None:
    """One writes; the others take the ``id`` it wrote, and the access moves once."""
    # Arrange
    loaders = [
        subprocess.Popen(
            [
                sys.executable,
                "-c",
                LOADER,
                str(world.raba),
                str(world.state_file),
                str(world.index.with_name(f"index-{number}.sqlite")),
            ],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        for number in range(4)
    ]
    for loader in loaders:
        assert loader.stdout is not None
        assert loader.stdout.readline() == "ready\n"

    # Act
    for loader in loaders:
        assert loader.stdin is not None
        loader.stdin.write("\n")
        loader.stdin.flush()
    said = [loader.communicate(timeout=60)[1] for loader in loaders]

    # Assert
    assert [loader.returncode for loader in loaders] == [0] * 4, said
    given = _id(world.raba)
    keys = set()
    for number in range(4):
        with IndexQueries(world.index.with_name(f"index-{number}.sqlite")) as queries:
            (project,) = queries.projects(visible=ALL_PROJECTS)
            keys.add(project.access_key)
    assert keys == {given}
    assert [item.id for item in world.state.project_ids()] == [given]
    assert [item.project for item in world.state.project_accesses()] == [given]
    assert sorted(os.listdir(world.raba)) == [ID_COPY_NAME, PROJECT_FILE]
    assert (world.raba / ID_COPY_NAME).read_bytes() == OLD_FILE


def test_a_project_no_one_may_write_stays_known_by_its_directory(world: World) -> None:
    """Another writer's lock: no ``id`` yet, the access applies, the next scan gives."""
    # Arrange
    (world.raba / LOCK_NAME).mkdir()

    # Act
    world.scan()
    place = access_key(world.raba)
    before = world.listed(), world.seen(JAN), world.history(world.raba)
    (world.raba / LOCK_NAME).rmdir()
    world.scan()

    # Assert
    assert before == (
        {place: (place, "raba")},
        set(),
        ["project.create", "project.access"],
    )
    assert world.listed() == {place: (_id(world.raba), "raba")}
    assert world.seen(JAN) == set()


def test_a_linked_project_file_is_not_written(tmp_path: Path) -> None:
    """Its target may serve several projects: neither it nor the link changes."""
    # Arrange
    _old_project(tmp_path / "wzór")
    linked = tmp_path / "raba"
    linked.mkdir()
    (linked / PROJECT_FILE).symlink_to(tmp_path / "wzór" / PROJECT_FILE)

    # Act / Assert
    with pytest.raises(ProjectFileError):
        give_project_id(linked)
    assert (linked / PROJECT_FILE).is_symlink()
    assert (linked / PROJECT_FILE).read_bytes() == OLD_FILE


@pytest.mark.parametrize("value", ["raba", 7, "3F2504E0-4F89-41D3-9A0C-0305E82C3301"])
def test_an_id_that_is_no_lower_case_uuid_is_refused(value: object) -> None:
    """Two spellings of one ``id`` would be two projects."""
    with pytest.raises(ProjectFileError) as refused:
        parse_document({**json.loads(OLD_FILE), "id": value})
    assert refused.value.details["rule"] == "project_id"


def test_a_file_made_invalid_by_hand_does_not_open_a_private_project(
    world: World,
) -> None:
    """The index knows it by its directory again; the access entry still applies."""
    # Arrange
    world.scan()

    # Act
    (world.raba / PROJECT_FILE).write_bytes(b"{")
    world.scan()

    # Assert
    assert world.seen(JAN) == set()
    assert world.seen(OLA) == {access_key(world.raba)}


def test_a_copied_folder_is_the_same_project_until_its_id_is_removed(
    world: World,
) -> None:
    """The copy shares the access and is named by the doctor; then it is another."""
    # Arrange
    world.scan()
    copy = world.projects / "raba-kopia"
    shutil.copytree(world.raba, copy)
    world.scan()
    settings = AppSettings(stores=(), project_dirs=(world.projects,))

    # Act
    shared = project_id_checks(settings)
    both = world.seen(JAN)
    change_project_file(copy, lambda data: data.pop("id"))
    world.scan()

    # Assert
    assert [check.level for check in shared] == ["warning"]
    assert str(copy) in shared[0].message and str(world.raba) in shared[0].message
    assert both == set()
    assert project_id_checks(settings) == []
    assert _id(copy) != _id(world.raba)
    assert world.seen(JAN) == {access_key(copy)}
    access = world.state.project_access(_id(world.raba))
    assert access is not None
    assert access.directory == access_key(world.raba)


def test_deleting_a_project_takes_the_copy_of_its_file(world: World) -> None:
    """The kept copy is Archiwista's: an emptied directory goes."""
    world.scan()

    kept = remove_project_files(world.raba)

    assert kept == ()
    assert not world.raba.exists()


def _numbered_1(path: Path, directory: str) -> None:
    """Write a state database of schema 1 with one private project."""
    initialize_state(path, migrations=MIGRATIONS[:1])
    with closing(sqlite3.connect(path)) as connection, connection:
        connection.execute(
            "INSERT INTO project_acl (project, visibility, updated_at)"
            " VALUES (?, 'private', '2026-10-01T09:00:00+00:00')",
            (directory,),
        )


def test_the_state_database_is_kept_as_it_was_before_its_schema_2(
    tmp_path: Path,
) -> None:
    """The copy has the old schema and every row, readable by its owner only."""
    # Arrange
    path = tmp_path / "state.sqlite"
    _numbered_1(path, "/projekty/raba")

    # Act
    state = StateStore(path)
    state.adopt_project("3f2504e0-4f89-41d3-9a0c-0305e82c3301", "/projekty/raba")
    copy = migration_copy(path, 1)
    first = copy.read_bytes()
    StateStore(path)

    # Assert
    with closing(sqlite3.connect(copy)) as connection:
        assert connection.execute("PRAGMA user_version").fetchone() == (1,)
        assert connection.execute("SELECT project FROM project_acl").fetchall() == [
            ("/projekty/raba",)
        ]
    if sys.platform != "win32":
        assert copy.stat().st_mode & 0o777 == 0o600
    assert copy.read_bytes() == first
    assert STATE_SCHEMA_VERSION == 2
    assert [item.project for item in state.project_accesses()] == [
        "3f2504e0-4f89-41d3-9a0c-0305e82c3301"
    ]


def test_a_new_state_database_leaves_no_copy(tmp_path: Path) -> None:
    """There is nothing to keep of a database that did not exist."""
    StateStore(tmp_path / "state.sqlite")

    assert not list(tmp_path.glob("state-schema-*"))


def test_an_older_state_database_put_back_learns_the_projects_again(
    world: World, tmp_path: Path
) -> None:
    """The files have their ``id``; the entries kept by directory become theirs."""
    # Arrange
    world.scan()
    place = access_key(world.raba)
    older = tmp_path / "older.sqlite"
    _numbered_1(older, place)
    state = StateStore(older)

    # Act
    learn_projects(state, [(_id(world.raba), place)])

    # Assert
    access = state.project_access(_id(world.raba))
    assert access is not None
    assert (access.visibility, access.directory) == ("private", place)


def test_an_older_archiwista_finds_its_access_entries_in_the_index(
    world: World, tmp_path: Path
) -> None:
    """It reads ``access_key`` alone; the row it writes takes no ``id`` of before."""
    # Arrange
    world.scan()
    place = access_key(world.raba)
    with closing(sqlite3.connect(world.index)) as connection:
        read = connection.execute("SELECT access_key FROM projects").fetchall()

    # Act: gone back to it, with the project file and the state database of before
    shutil.copy2(world.raba / ID_COPY_NAME, world.raba / PROJECT_FILE)
    status = (world.raba / PROJECT_FILE).stat()
    with closing(sqlite3.connect(world.index)) as connection, connection:
        connection.execute(
            "UPDATE projects SET access_key = ?, file_mtime_ns = ?, file_size = ?,"
            " scanned_at = '2027-01-08T10:00:00+00:00'",
            (place, status.st_mtime_ns, status.st_size),
        )
    older = tmp_path / "older.sqlite"
    _numbered_1(older, place)
    world.state = StateStore(older)
    upgraded = world.listed()
    learn_projects(world.state, [(upgraded[place][0], place)])
    world.scan()

    # Assert
    assert read == [(place,)]
    assert upgraded == {place: (place, "raba")}
    assert world.listed() == {place: (_id(world.raba), "raba")}
    access = world.state.project_access(_id(world.raba))
    assert access is not None and access.visibility == "private"
    assert world.seen(JAN) == set()


def test_a_second_upgrade_keeps_the_state_database_of_its_own_time(
    tmp_path: Path,
) -> None:
    """What the older Archiwista changed since the way back is in a further copy."""
    # Arrange
    path = tmp_path / "state.sqlite"
    _numbered_1(path, "/projekty/raba")
    StateStore(path)
    first = migration_copy(path, 1)
    kept = first.read_bytes()

    # Act: a way back, a change made there, the upgrade
    shutil.copyfile(first, path)
    with closing(sqlite3.connect(path)) as connection, connection:
        connection.execute("UPDATE project_acl SET visibility = 'public'")
    StateStore(path)

    # Assert
    assert first.read_bytes() == kept
    (second,) = tmp_path.glob("state-schema-1-*.sqlite")
    with closing(sqlite3.connect(second)) as connection:
        assert connection.execute("PRAGMA user_version").fetchone() == (1,)
        found = connection.execute("SELECT visibility FROM project_acl").fetchall()
    assert found == [("public",)]
    if sys.platform != "win32":
        assert second.stat().st_mode & 0o777 == 0o600


def test_a_migration_that_fails_again_makes_no_further_copy(tmp_path: Path) -> None:
    """A server restarted in a loop does not fill the disk."""
    path = tmp_path / "state.sqlite"
    _numbered_1(path, "/projekty/raba")

    def broken(_: sqlite3.Connection) -> None:
        raise RuntimeError("no")

    for _ in range(2):
        with pytest.raises(RuntimeError):
            initialize_state(path, migrations=(*MIGRATIONS[:1], broken))

    assert sorted(item.name for item in tmp_path.glob("*state-schema-*")) == [
        "state-schema-1.sqlite"
    ]


def test_the_log_of_a_deleted_project_keeps_its_directory(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The next project there takes the place alone: no entry, access or history."""
    # Arrange: a second passes between two changes
    seconds = count()
    monkeypatch.setattr(
        "archiwista.state.store._now",
        lambda: (CREATED + timedelta(seconds=next(seconds))).isoformat(),
    )
    state = StateStore(tmp_path / "state.sqlite")
    state.add_user("ola", name="ola", actor=LOCAL_OWNER)
    first, second = (f"3f2504e0-4f89-41d3-9a0c-0305e82c330{n}" for n in (1, 2))
    place = "/projekty/raba"

    def act(project_id: str, *, read_only: bool = False) -> None:
        if not read_only:
            state.adopt_project(project_id, place)
        state.set_project_access(
            project_id, owner="ola", visibility="private", actor=LOCAL_OWNER
        )
        state.record(OLA, "project.pin", project_id)

    act(first)
    state.remove_project(
        first, actor=OLA, details={"name": "raba", "path": place, "kept": []}
    )
    deleted = state.actions(ActionQuery(target=place)).entries

    # Act: a project whose file cannot be written, then one with an ``id``
    bare = state.project_access(place), state.project_activity(place, "raba").entries
    act(place, read_only=True)
    read_only = state.project_activity(place, "raba").entries
    act(second)

    # Assert
    actions = ["project.delete", "project.pin", "project.access"]
    assert [entry.action for entry in deleted] == actions
    assert {(entry.target, entry.target_path) for entry in deleted} == {(first, place)}
    assert bare == (None, ())
    assert [(entry.action, entry.target) for entry in read_only] == [
        ("project.pin", place),
        ("project.access", place),
    ]
    everything = state.actions(ActionQuery(target=place)).entries
    assert {entry.target for entry in everything} == {first, place, second}
    assert {entry.target_path for entry in everything if entry.target != place} == {
        place
    }
    assert first not in {
        entry.target for entry in state.project_activity(second, "raba").entries
    }


def test_the_state_export_carries_the_ids(world: World, tmp_path: Path) -> None:
    """A backup restored elsewhere keeps the access and the whole history."""
    # Arrange
    world.scan()
    given = _id(world.raba)
    text = dump_state(export_state(world.state))
    restored = StateStore(tmp_path / "restored.sqlite")

    # Act
    import_state(restored, text)

    # Assert
    assert restored.project_ids() == world.state.project_ids()
    assert restored.project_accesses() == world.state.project_accesses()
    assert [
        entry.action for entry in restored.project_activity(given, "raba").entries
    ] == ["project.access", "project.create"]


def test_a_new_project_file_has_its_id_second(tmp_path: Path) -> None:
    """The member follows ``schema``; a file created with it needs no copy."""
    given = "3f2504e0-4f89-41d3-9a0c-0305e82c3301"
    change_project_file(
        tmp_path,
        create=ProjectDocument(
            name="Raba", description="", created_at=CREATED, created_by="ola", id=given
        ),
    )

    document, _ = give_project_id(tmp_path)

    assert document.id == given
    assert list(json.loads((tmp_path / PROJECT_FILE).read_text("utf-8")))[:2] == [
        "schema",
        "id",
    ]
    assert not (tmp_path / ID_COPY_NAME).exists()

"""Migrating a project to 0.5.1's folder names through the API and the CLI (A-ADR-062).

``POST /projects/{project}/migration`` and ``archiwista project migrate
PROJEKT [--check]`` over a project as Archiwista 0.5.0 left it (an area in
``obszary/``, two exports with ZIPs in ``eksport/``, own data in ``dane/``
with snapshots in ``.wersje/``), written by hand and recorded in the index
as a scan reads it: ``check`` answers the plan and changes nothing, a run
moves the folders, rewrites the manifest's paths with ``layout: "en"``,
indexes the card again, logs ``project.migrate`` and starts an ``own_scan``
of the data folder, and a run again is ``unchanged``. The owner and an
administrator may, the listed person may not, another person does not see
the project. A waiting job of the project (its snapshot and its scan too), a
snapshot being made and an entry under both names refuse it with nothing
moved. The world is an empty marked Kartograf store and a supervisor that
starts no job, so a project's job waits; the command runs its scan in the
foreground. Offline.
"""

import json
import os
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import kartograf
import pytest

from archiwista.auth import LOCAL_OWNER, access_key
from archiwista.cli import main
from archiwista.config import (
    AppPaths,
    AppSettings,
    ConfigStore,
    SettingsService,
    StoreConfig,
)
from archiwista.index import IndexWriter, initialize
from archiwista.index.projects import record_project
from archiwista.jobs import JobSupervisor
from archiwista.project_layout import ENGLISH, POLISH
from archiwista.projects import ID_COPY_NAME, PROJECT_FILE, read_project_json
from archiwista.sources.registry import load_registry
from archiwista.state import StateStore
from tests.fixtures.api_session import Api, assert_problem, running_api
from tests.fixtures.local_server import local_paths
from tests.fixtures.permissions import (
    WHO,
    Who,
    add_people,
    last_entry,
    log_entries,
    principal,
    share,
)
from tests.fixtures.project_folders import (
    AREA,
    OldProject,
    project_id,
    write_old_project,
)

STORE = "zespol"
AREA_FILE = f"{AREA.id}.geojson"
# What the owner, the listed person, another person and an administrator meet.
ANSWERS: dict[Who, tuple[int, str | None, str | None]] = {
    "owner": (200, None, None),
    "listed": (403, "forbidden", "permission_denied"),
    "other": (404, "not_found", None),
    "admin": (200, None, None),
}


@dataclass(frozen=True)
class World:
    """An installation with the project ``raba`` of 0.5.0 recorded in its index."""

    paths: AppPaths
    project: OldProject
    key: str

    @property
    def directory(self) -> Path:
        """The project directory."""
        return self.project.directory


@dataclass(frozen=True)
class Served:
    """The world served, with its supervisor."""

    world: World
    api: Api
    jobs: JobSupervisor

    def migrate(self, who: Who = "owner", **body: Any) -> Any:
        """Ask for the migration as ``who``."""
        person = self.api.session(principal(self.api.state, who))
        return person.request(
            "POST", f"/projects/{self.world.key}/migration", json=body
        )


def _world(tmp_path: Path) -> World:
    """Write the project of 0.5.0, the settings and the index that holds it."""
    store = tmp_path / "nas" / "kartograf"
    kartograf.init_store(store)
    projects = tmp_path / "nas" / "projekty"
    project = write_old_project(projects / "raba", store=str(store))
    paths = local_paths(tmp_path)
    config = StoreConfig(id=STORE, name="Zespół", kartograf=store, kind="local")
    settings = AppSettings(stores=(config,), project_dirs=(projects,))
    ConfigStore(paths.config_file).save(settings)
    initialize(paths.index_file)
    with IndexWriter(paths.index_file) as writer:
        writer.sync_stores({STORE: config.roots()})
        key = record_project(
            writer,
            StateStore(paths.state_file),
            project.directory,
            stores=settings.stores,
            host_store=None,
            geo=None,
        )
    return World(paths, project, key)


@contextmanager
def served(tmp_path: Path) -> Iterator[Served]:
    """Serve the world with a supervisor that starts no job."""
    made = _world(tmp_path)
    registry = load_registry(cache_dir=made.paths.cache_dir)
    settings = SettingsService(ConfigStore(made.paths.config_file), registry)
    state = StateStore(made.paths.state_file)
    with (
        JobSupervisor(made.paths, settings, max_jobs=0, record=state.record) as jobs,
        running_api(made.paths, registry, jobs=jobs) as api,
    ):
        add_people(api.state)
        share(api.state, access_key(made.directory), "users")
        yield Served(made, api, jobs)


def _tree(root: Path) -> dict[str, tuple[int, int]]:
    """Return every file and folder below ``root``: size (or -1) and time."""
    return {
        str(path.relative_to(root)): (
            path.lstat().st_size if path.is_file() else -1,
            path.lstat().st_mtime_ns,
        )
        for path in sorted(root.rglob("*"))
    }


def _folders(directory: Path, data: Path) -> list[dict[str, Any]]:
    """Return the four folders of the project of 0.5.0 as the plan names them."""
    return [
        {
            "folder": "snapshots",
            "old": str(data / POLISH.snapshots),
            "new": str(data / ENGLISH.snapshots),
            "action": "rename",
            "entries": 1,
        },
        {
            "folder": "data",
            "old": str(data),
            "new": str(directory / ENGLISH.data),
            "action": "rename",
            "entries": 1,
        },
        {
            "folder": "exports",
            "old": str(directory / POLISH.exports),
            "new": str(directory / ENGLISH.exports),
            "action": "rename",
            "entries": 1,
        },
        {
            "folder": "areas",
            "old": str(directory / POLISH.areas),
            "new": str(directory / ENGLISH.areas),
            "action": "rename",
            "entries": 1,
        },
    ]


def test_the_route_plans_migrates_and_then_finds_the_project_unchanged(
    tmp_path: Path,
) -> None:
    """`check` changes nothing; a run moves the project; a run again is unchanged."""
    with served(tmp_path) as made:
        directory = made.world.directory
        data = directory / POLISH.data
        before = _tree(directory)
        card_before = made.api.session(LOCAL_OWNER).request(
            "GET", f"/projects/{made.world.key}"
        )
        owner = made.api.session(principal(made.api.state, "owner"))
        listed_before = owner.request("GET", f"/projects/{made.world.key}/exports")
        since = last_entry(made.api.state)

        # Act
        planned = made.migrate(check=True)
        unchanged_tree = _tree(directory)
        migrated = made.migrate()
        card = owner.request("GET", f"/projects/{made.world.key}")
        listed = owner.request("GET", f"/projects/{made.world.key}/exports")
        scan = made.jobs.get(migrated.json()["scan_job"])
        made.jobs.cancel(migrated.json()["scan_job"])
        again = made.migrate()

        # Assert: the plan.
        assert planned.status_code == 200, planned.text
        plan = planned.json()
        assert (plan["status"], plan["layout"], plan["scan_job"]) == (
            "planned",
            "pl",
            None,
        )
        assert (plan["data_dir"], plan["data_dir_set"]) == (str(data), False)
        assert plan["folders"] == _folders(directory, data)
        assert sorted(plan["snapshot_files"]) == sorted(
            str(snapshot / POLISH.snapshot_file)
            for snapshot in made.world.project.snapshots
        )
        assert plan["manifest"] == {
            "area_path": {
                "old": f"{POLISH.areas}/{AREA_FILE}",
                "new": f"{ENGLISH.areas}/{AREA_FILE}",
            },
            "call_options": 2,
            "layout": True,
        }
        assert plan["conflicts"] == []
        assert unchanged_tree == before
        # The run: the answer, the card, the exports, the job, the log.
        assert migrated.status_code == 200, migrated.text
        assert {**migrated.json(), "status": "planned", "scan_job": None} == plan
        assert migrated.json()["status"] == "migrated"
        assert card_before.json()["layout"] == "pl"
        assert card.status_code == 200, card.text
        assert card.json()["layout"] == "en"
        assert card.json()["area"]["path"] == f"{ENGLISH.areas}/{AREA_FILE}"
        assert card.json()["area"]["state"] == "ok"
        assert read_project_json(directory)["layout"] == "en"
        assert [
            (item["name"], item["path"]["local"], item["changed_since"])
            for item in listed.json()["items"]
        ] == [
            (
                item["name"],
                item["path"]["local"].replace("/eksport/", "/exports/"),
                item["changed_since"],
            )
            for item in listed_before.json()["items"]
        ]
        assert [item["changed_since"] for item in listed.json()["items"]] == [
            True,
            False,
        ]
        assert scan is not None
        assert (scan.kind, scan.params, scan.state) == (
            "own_scan",
            {"project": made.world.key},
            "queued",
        )
        entries = [
            entry
            for entry in log_entries(made.api.state, after=since)
            if entry.action == "project.migrate"
        ]
        assert [(e.actor, e.target, e.before, e.after, e.details) for e in entries] == [
            (
                "olga",
                project_id(directory),
                {"layout": "pl"},
                {"layout": "en"},
                {
                    "folders": {
                        "snapshots": "rename",
                        "data": "rename",
                        "exports": "rename",
                        "areas": "rename",
                    },
                    "snapshot_files": 3,
                    "area_path": True,
                    "call_options": 2,
                },
            )
        ]
        assert again.status_code == 200, again.text
        assert (again.json()["status"], again.json()["scan_job"]) == ("unchanged", None)
        assert {item["action"] for item in again.json()["folders"]} == {"unchanged"}


@pytest.mark.parametrize("who", WHO)
def test_who_may_migrate_a_project(tmp_path: Path, who: Who) -> None:
    """The owner and an administrator may, the listed person not; others see none."""
    with served(tmp_path) as made:
        before = _tree(made.world.directory)

        # Act
        answered = made.migrate(who)

        # Assert
        status, code, reason = ANSWERS[who]
        if code is None:
            assert answered.status_code == status, answered.text
            assert answered.json()["status"] == "migrated"
            assert (made.world.directory / ENGLISH.areas / AREA_FILE).is_file()
        else:
            assert_problem(answered, status, code, reason)
            assert _tree(made.world.directory) == before


@pytest.mark.parametrize(
    ("kind", "params"),
    [
        ("project_verify", {"groups": None}),
        ("own_scan", {}),
        ("snapshot", {"file_id": "0123456789abcdef", "note": ""}),
    ],
)
@pytest.mark.parametrize("check", [True, False])
def test_a_waiting_job_of_the_project_refuses_the_migration(
    tmp_path: Path, kind: str, params: dict[str, Any], check: bool
) -> None:
    """A job of the project, its snapshot or scan too, is `409` naming the job."""
    with served(tmp_path) as made:
        job = made.jobs.submit(
            kind, params={"project": made.world.key, **params}, actor=LOCAL_OWNER
        )
        before = _tree(made.world.directory)

        # Act
        refused = made.migrate(check=check)

        # Assert
        assert_problem(refused, 409, "conflict")
        assert refused.json()["details"]["job"] == {
            "id": job.id,
            "kind": kind,
            "state": "queued",
        }
        assert _tree(made.world.directory) == before


@pytest.mark.parametrize("check", [True, False])
def test_a_snapshot_being_made_refuses_the_migration(
    tmp_path: Path, check: bool
) -> None:
    """A working directory in `.wersje/.incoming/` is `409 snapshot_running`."""
    with served(tmp_path) as made:
        incoming = made.world.directory / POLISH.data / POLISH.snapshots / ".incoming"
        (incoming / "pomiary.csv_4242_0f3a9c1d").mkdir(parents=True)
        before = _tree(made.world.directory)

        # Act
        refused = made.migrate(check=check)

        # Assert
        assert_problem(refused, 409, "conflict", "snapshot_running")
        assert refused.json()["details"]["path"] == str(incoming)
        assert _tree(made.world.directory) == before


def test_a_data_folder_under_both_names_is_listed_by_check_and_refuses_a_run(
    tmp_path: Path,
) -> None:
    """`check` lists the conflict (`200`); a run is `409 migration_conflict`."""
    with served(tmp_path) as made:
        directory = made.world.directory
        (directory / ENGLISH.data).mkdir()
        (directory / ENGLISH.data / "nowe.csv").write_text("x\n", encoding="utf-8")
        before = _tree(directory)
        old, new = str(directory / POLISH.data), str(directory / ENGLISH.data)

        # Act
        planned = made.migrate(check=True)
        refused = made.migrate()

        # Assert
        assert planned.status_code == 200, planned.text
        assert planned.json()["status"] == "planned"
        assert planned.json()["conflicts"] == [{"old": old, "new": new}]
        assert planned.json()["folders"][1]["action"] == "conflict"
        assert_problem(refused, 409, "conflict", "migration_conflict")
        assert refused.json()["details"]["paths"] == [old, new]
        assert refused.json()["details"]["conflicts"] == [[old, new]]
        assert _tree(directory) == before


def test_the_command_plans_and_migrates_as_the_route_does(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """`--check` prints the plan and changes nothing; a run moves and scans."""
    made = _world(tmp_path)
    directory = made.directory
    registry = load_registry(cache_dir=made.paths.cache_dir)
    before = _tree(directory)

    def run(*argv: str) -> tuple[int, str, str]:
        capsys.readouterr()
        status = main(
            ["project", "migrate", "--project", made.key, *argv],
            registry=registry,
            paths=made.paths,
        )
        captured = capsys.readouterr()
        return status, captured.out, captured.err

    # Act
    checked = run("--check", "--json")
    printed = run("--check")
    unchanged_tree = _tree(directory)
    migrated = run()
    again = run("--json")

    # Assert
    assert checked[0] == 0, checked[2]
    plan = json.loads(checked[1])
    assert (plan["status"], plan["layout"]) == ("planned", "pl")
    assert plan["folders"] == _folders(directory, directory / POLISH.data)
    assert printed[0] == 0, printed[2]
    for folder in plan["folders"]:
        assert folder["old"] in printed[1] and folder["new"] in printed[1]
    assert f"{POLISH.areas}/{AREA_FILE}" in printed[1]
    assert unchanged_tree == before
    assert migrated[0] == 0, migrated[2]
    assert str(directory / ENGLISH.exports) in migrated[1]
    assert read_project_json(directory)["layout"] == "en"
    assert sorted(os.listdir(directory)) == sorted(
        [ID_COPY_NAME, PROJECT_FILE, ENGLISH.areas, ENGLISH.data, ENGLISH.exports]
    )
    assert again[0] == 0, again[2]
    assert json.loads(again[1])["status"] == "unchanged"


def test_the_openapi_document_has_the_route(tmp_path: Path) -> None:
    """`POST /projects/{project}/migration` answers `200` and its refusals."""
    with served(tmp_path) as made:
        document = made.api.session(LOCAL_OWNER).request("GET", "/openapi.json").json()

    operation = document["paths"]["/projects/{project}/migration"]["post"]
    assert {"200", "403", "404", "409", "500"} <= set(operation["responses"])

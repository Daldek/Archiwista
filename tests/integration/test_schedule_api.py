"""The download schedule over HTTP, at the terminal and in the scheduler (A-ADR-065).

The entries call the stand-in producer (``tests/fixtures/actions.py``) in the
store ``STORE``; the supervisor runs no network job, so a run that starts
stays queued and nothing is downloaded.
"""

import json
import sqlite3
import tomllib
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

from archiwista.auth import LOCAL_OWNER
from archiwista.cli import main
from archiwista.config import AppPaths, ConfigStore, ScheduleEntry
from archiwista.jobs import JobSupervisor
from archiwista.jobs.downloads import DownloadScheduler, reload_request
from archiwista.sources.registry import PluginRegistry, load_registry
from tests.fixtures.actions import (
    STATION,
    STORE,
    action_paths,
    action_supervisor,
    standin_in_settings,
)
from tests.fixtures.api_session import Api, assert_problem, running_api
from tests.fixtures.availability import register_standin
from tests.fixtures.cli_errors import refusal
from tests.fixtures.jobs import worker_path
from tests.fixtures.permissions import WRITER, add_people, log_entries, principal

ENTRY: dict[str, Any] = {
    "id": "stacja",
    "name": "Stacja 150160180",
    "producer": "standin",
    "command": "series fetch",
    "options": STATION,
    "when": "*-*-* 00:30:00 UTC",
    "catch_up": True,
}
ELAPSE = datetime(2026, 12, 13, 0, 30, tzinfo=UTC)


@pytest.fixture
def standin(monkeypatch: pytest.MonkeyPatch) -> ModuleType:
    """Register the stand-in here and in workers, in every store's settings."""
    worker_path(monkeypatch)
    module = register_standin(monkeypatch)
    standin_in_settings(monkeypatch)
    return module


@pytest.fixture
def paths(tmp_path: Path, standin: ModuleType) -> AppPaths:
    """Return a fresh installation with the stand-in's store."""
    return action_paths(tmp_path)


@contextmanager
def _api(paths: AppPaths) -> Iterator[tuple[Api, JobSupervisor, PluginRegistry]]:
    """Serve the API with a supervisor that runs no network job."""
    with action_supervisor(paths, max_network_jobs=0) as jobs:
        registry = load_registry(cache_dir=paths.cache_dir)
        with running_api(paths, registry, jobs=jobs) as api:
            yield api, jobs, registry


def _file_schedule(paths: AppPaths) -> list[dict[str, Any]]:
    data = tomllib.loads(paths.config_file.read_text(encoding="utf-8"))
    entries: list[dict[str, Any]] = data.get("schedule", [])
    return entries


def test_schedule_api_an_administrator_adds_pauses_and_removes_an_entry(
    paths: AppPaths,
) -> None:
    """Each change is written to the file, shown at once and logged before and after."""
    with _api(paths) as (api, _, _):
        owner = api.session(LOCAL_OWNER)

        # Act
        added = owner.request("POST", "/schedule", json=ENTRY)
        in_file = _file_schedule(paths)
        paused = owner.request(
            "PUT", "/schedule/stacja", json={**ENTRY, "enabled": False}
        )
        listed = owner.request("GET", "/schedule").json()
        removed = owner.request("DELETE", "/schedule/stacja")
        entries = [
            entry
            for entry in log_entries(api.state)
            if entry.action == "schedule.update"
        ]

    # Assert
    assert added.status_code == 201, added.text
    assert added.headers["location"] == "/api/v1/schedule/stacja"
    assert added.json()["state"] == "scheduled"
    assert added.json()["next_run"] is not None
    assert [entry["id"] for entry in in_file] == ["stacja"]
    assert in_file[0]["options"] == STATION
    line = added.json()["line"]
    assert line is None or str(paths.config_file.parent.parent / STORE) in line
    assert paused.json()["state"] == "paused"
    assert [item["enabled"] for item in listed["items"]] == [False]
    assert removed.status_code == 204
    assert _file_schedule(paths) == []
    assert [
        (entry.target, entry.before is None, entry.after is None) for entry in entries
    ] == [
        ("stacja", True, False),
        ("stacja", False, False),
        ("stacja", False, True),
    ]
    assert entries[1].before is not None and entries[1].before["enabled"] is True
    assert entries[1].after is not None and entries[1].after["enabled"] is False


def test_schedule_api_only_an_administrator_changes_or_runs_the_schedule(
    paths: AppPaths,
) -> None:
    """Anyone reads it; a person without the role is refused every change."""
    with _api(paths) as (api, jobs, _):
        api.session(LOCAL_OWNER).request("POST", "/schedule", json=ENTRY)
        add_people(api.state)
        api.state.update_user("igor", roles=WRITER, actor=LOCAL_OWNER)
        person = api.session(principal(api.state, "other"))

        # Act
        read = person.request("GET", "/schedule")
        refused = [
            person.request("POST", "/schedule", json={**ENTRY, "id": "druga"}),
            person.request("PUT", "/schedule/stacja", json={**ENTRY, "enabled": False}),
            person.request("DELETE", "/schedule/stacja"),
            person.request("POST", "/schedule/stacja/run"),
            person.request("POST", "/schedule/stacja/check"),
        ]
        started = jobs.list().items

    # Assert
    assert [item["id"] for item in read.json()["items"]] == ["stacja"]
    for response in refused:
        assert_problem(response, 403, "forbidden", "permission_denied")
    assert started == ()
    assert [entry["id"] for entry in _file_schedule(paths)] == ["stacja"]


@pytest.mark.parametrize(
    ("change", "field"),
    [
        ({"command": "no such command"}, "command"),
        ({"when": "*-*-* 00:30:00"}, "when"),
        ({"after": "nobody"}, "after"),
        ({"store": "inny"}, "store"),
    ],
)
def test_schedule_api_refuses_an_entry_a_run_of_which_would_be_refused(
    paths: AppPaths, change: dict[str, Any], field: str
) -> None:
    """`400` with the problem of the field; the file stays as it was."""
    with _api(paths) as (api, _, _):
        owner = api.session(LOCAL_OWNER)

        # Act
        answered = owner.request("POST", "/schedule", json={**ENTRY, **change})

    # Assert
    assert answered.status_code == 400, answered.text
    problems = answered.json()["details"]["problems"]
    assert [problem["field"] for problem in problems] == [field]
    assert _file_schedule(paths) == []


def test_schedule_api_runs_and_checks_an_entry_now(paths: AppPaths) -> None:
    """A run now is the entry's (``params.schedule``) and is not started twice."""
    with _api(paths) as (api, _, _):
        owner = api.session(LOCAL_OWNER)
        owner.request("POST", "/schedule", json=ENTRY)
        conflict = owner.request("POST", "/schedule", json=ENTRY)

        # Act
        run = owner.request("POST", "/schedule/stacja/run")
        again = owner.request("POST", "/schedule/stacja/run")
        checked = owner.request("POST", "/schedule/stacja/check")
        listed = owner.request("GET", "/schedule").json()["items"][0]

    # Assert
    assert_problem(conflict, 409, "conflict", "schedule_entry_exists")
    assert run.status_code == 202, run.text
    assert (run.json()["kind"], run.json()["store"]) == ("download", STORE)
    assert run.json()["params"]["schedule"]["id"] == "stacja"
    assert_problem(again, 409, "conflict")
    assert again.json()["details"]["job"]["id"] == run.json()["id"]
    assert (checked.status_code, checked.json()["kind"]) == (202, "check")
    assert (listed["state"], listed["last_run"]["job"]) == ("queued", run.json()["id"])


def test_schedule_of_the_producers_earlier_names_runs_unchanged(
    paths: AppPaths,
) -> None:
    """The file stays as written; the job and a replaced entry have the names of now."""
    # Arrange
    old = {
        **ENTRY,
        "command": "series get",
        "options": {"gauge": STATION["station"], "kind": STATION["kind"]},
    }
    config = ConfigStore(paths.config_file)
    entry = ScheduleEntry.model_validate(old)
    config.save(config.load().model_copy(update={"schedule": (entry,)}))
    before = paths.config_file.read_bytes()
    with _api(paths) as (api, _, _):
        owner = api.session(LOCAL_OWNER)

        # Act
        listed = owner.request("GET", "/schedule").json()["items"][0]
        run = owner.request("POST", "/schedule/stacja/run")
        after = paths.config_file.read_bytes()
        paused = owner.request(
            "PUT", "/schedule/stacja", json={**old, "enabled": False}
        )

    # Assert
    assert (listed["state"], listed["problems"]) == ("scheduled", [])
    assert (listed["command"], listed["options"]) == ("series fetch", STATION)
    assert "series fetch --station" in listed["line"]
    assert run.status_code == 202, run.text
    assert run.json()["params"]["calls"] == [
        {"command": "series fetch", "options": STATION}
    ]
    assert after == before
    assert paused.status_code == 200, paused.text
    (replaced,) = _file_schedule(paths)
    assert (replaced["command"], replaced["options"]) == ("series fetch", STATION)


def test_schedule_api_when_reads_an_expression(paths: AppPaths) -> None:
    """The words and the next elapses of an expression; its problem otherwise."""
    with _api(paths) as (api, _, _):
        owner = api.session(LOCAL_OWNER)

        # Act
        read = owner.request(
            "POST",
            "/schedule/when",
            json={"when": "Sat 07:00 Europe/Warsaw"},
            accept_language="pl",
        )
        refused = owner.request("POST", "/schedule/when", json={"when": "Sat 07:00"})

    # Assert
    assert read.status_code == 200, read.text
    assert read.json()["normalized"] == "Sat *-*-* 07:00:00 Europe/Warsaw"
    assert len(read.json()["next_runs"]) == 3
    assert "07:00" in read.json()["text"]
    assert refused.status_code == 400
    assert refused.json()["details"]["problems"][0]["field"] == "when"


def test_schedule_scheduler_follows_a_change_without_a_restart(paths: AppPaths) -> None:
    """An entry added over HTTP runs at its next elapse as the scheduler's job, once."""
    with _api(paths) as (api, jobs, registry):
        app = api.client.app
        scheduler = DownloadScheduler(
            jobs,
            app.state.settings,  # type: ignore[attr-defined]
            registry,
            paths=paths,
            authorizer=app.state.authorizer,  # type: ignore[attr-defined]
            state=api.state,
            clock=lambda: datetime(2026, 12, 12, 10, tzinfo=UTC),
        )
        scheduler.start(run=False)
        try:
            api.session(LOCAL_OWNER).request("POST", "/schedule", json=ENTRY)

            # Act
            before = scheduler.tick(datetime(2026, 12, 12, 23, tzinfo=UTC))
            started = scheduler.tick(ELAPSE)
            again = scheduler.tick(datetime(2026, 12, 13, 0, 35, tzinfo=UTC))
        finally:
            scheduler.stop()

    # Assert
    assert before == ()
    assert [(job.kind, job.actor_kind) for job in started] == [
        ("download", "scheduler")
    ]
    assert started[0].params["schedule"] == {
        "id": "stacja",
        "due": ELAPSE.isoformat(),
    }
    assert again == ()


def test_schedule_scheduler_tries_a_failed_run_once_more(paths: AppPaths) -> None:
    """An hour after its failure, as a run of the same elapse, and never again."""
    with _api(paths) as (api, jobs, registry):
        app = api.client.app
        scheduler = DownloadScheduler(
            jobs,
            app.state.settings,  # type: ignore[attr-defined]
            registry,
            paths=paths,
            authorizer=app.state.authorizer,  # type: ignore[attr-defined]
            clock=lambda: ELAPSE - timedelta(hours=1),
        )
        scheduler.start(run=False)
        try:
            api.session(LOCAL_OWNER).request("POST", "/schedule", json=ENTRY)
            (first,) = scheduler.tick(ELAPSE)
            _fail(paths, first.id, ELAPSE + timedelta(minutes=10))

            # Act
            early = scheduler.tick(ELAPSE + timedelta(minutes=69))
            second = scheduler.tick(ELAPSE + timedelta(minutes=70))
            while_it_waits = scheduler.tick(ELAPSE + timedelta(minutes=71))
            _fail(paths, second[0].id, ELAPSE + timedelta(minutes=80))
            third = scheduler.tick(ELAPSE + timedelta(hours=9))
        finally:
            scheduler.stop()

    # Assert
    assert (early, while_it_waits, third) == ((), (), ())
    assert [job.params["schedule"] for job in second] == [first.params["schedule"]]


def test_schedule_scheduler_says_when_a_second_try_is_refused(paths: AppPaths) -> None:
    """Without its store the run becomes no job; the alerts are told, once."""
    with _api(paths) as (api, jobs, registry):
        app = api.client.app
        settings = app.state.settings  # type: ignore[attr-defined]
        refused: list[str] = []
        scheduler = DownloadScheduler(
            jobs,
            settings,
            registry,
            paths=paths,
            authorizer=app.state.authorizer,  # type: ignore[attr-defined]
            on_refused=refused.append,
            clock=lambda: ELAPSE - timedelta(hours=1),
        )
        scheduler.start(run=False)
        try:
            api.session(LOCAL_OWNER).request("POST", "/schedule", json=ENTRY)
            (first,) = scheduler.tick(ELAPSE)
            _fail(paths, first.id, ELAPSE + timedelta(minutes=10))
            settings.update(settings.get().model_copy(update={"stores": ()}))

            # Act
            started = scheduler.tick(ELAPSE + timedelta(minutes=70))
            again = scheduler.tick(ELAPSE + timedelta(minutes=71))
        finally:
            scheduler.stop()

    # Assert
    assert (started, again) == ((), ())
    assert refused == ["stacja"]


def _fail(paths: AppPaths, job_id: str, ended: datetime) -> None:
    """End a job as one whose provider did not answer."""
    with sqlite3.connect(paths.index_file) as connection:
        connection.execute(
            "UPDATE jobs SET state = 'failed', finished_at = ? WHERE id = ?",
            (ended.isoformat(), job_id),
        )
    connection.close()


def _cli(
    capsys: pytest.CaptureFixture[str], paths: AppPaths, *argv: str
) -> tuple[int, Any]:
    capsys.readouterr()
    status = main(
        ["schedule", *argv, "--json"],
        registry=load_registry(cache_dir=paths.cache_dir),
        paths=paths,
    )
    captured = capsys.readouterr()
    if status == 0:
        return status, json.loads(captured.out)
    return status, refusal(captured.out, captured.err, status)


def test_schedule_cli_lists_and_reloads_the_file(
    paths: AppPaths,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """``list`` prints the route's model; ``reload`` checks the file first."""
    # Arrange
    monkeypatch.setattr("archiwista.commands.schedule.RELOAD_WAIT_S", 0.5)
    config = ConfigStore(paths.config_file)
    entry = ScheduleEntry.model_validate(ENTRY)
    config.save(config.load().model_copy(update={"schedule": (entry,)}))

    # Act
    listed = _cli(capsys, paths, "list")
    reloaded = _cli(capsys, paths, "reload")
    text = paths.config_file.read_text(encoding="utf-8")
    paths.config_file.write_text(
        text.replace('command = "series fetch"', 'command = "no such command"'),
        encoding="utf-8",
    )
    refused = _cli(capsys, paths, "reload")

    # Assert
    assert listed[0] == 0
    assert [item["id"] for item in listed[1]["items"]] == ["stacja"]
    assert listed[1]["running"] is False
    assert reloaded == (0, {"entries": 1, "applied": False})
    assert not reload_request(paths).exists()
    assert refused[0] != 0
    assert refused[1]["code"] == "validation_error"

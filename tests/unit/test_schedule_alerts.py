"""The alert of a scheduled run that went wrong (A-ADR-065).

A run of the scheduler that failed, or ended ``partial`` after a ``partial``
run of the same entry, runs ``[schedule_alert] command`` with its summary as
JSON on standard input; the command here is a small Python script that keeps
what it read.
"""

import json
import sys
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, cast

import pytest

from archiwista.config import (
    AppSettings,
    ConfigStore,
    ScheduleAlert,
    ScheduleEntry,
    SettingsService,
)
from archiwista.jobs import JobRecord, JobState, JobSupervisor
from archiwista.jobs.alerts import (
    ALERT_SCHEMA,
    ScheduleAlerts,
    alert_reason,
    run_alert,
)
from archiwista.sources.registry import PluginRegistry
from tests.fixtures.local_server import NoSources

ASKED = datetime(2026, 12, 12, 0, 30, 21, tzinfo=UTC)
ENTRY = ScheduleEntry(
    id="imgw",
    name="IMGW-PIB",
    producer="obserwator",
    command="store sync",
    options={"datasets": ["pl.imgw.hydro_daily"]},
    when="*-*-* 00:30:00 UTC",
)
# Keeps its standard input in the file its first argument names; exits with
# the status of its second argument, after writing a line to standard error.
KEEPER = """
import sys
with open(sys.argv[1], "wb") as kept:
    kept.write(sys.stdin.buffer.read())
status = int(sys.argv[2])
if status:
    sys.stderr.write("no route to the bot\\n")
sys.exit(status)
"""


def _run(
    job_id: str,
    state: JobState,
    *,
    actor_kind: str = "scheduler",
    scheduled: bool = True,
) -> JobRecord:
    params: dict[str, Any] = {"producer": "obserwator", "calls": [], "plan_job": None}
    if scheduled:
        params["schedule"] = {"id": "imgw", "due": "2026-12-12T00:30:00+00:00"}
    return JobRecord(
        id=job_id,
        kind="download",
        state=state,
        actor="local",
        actor_kind=cast(Any, actor_kind),
        session=None,
        store="magazyn",
        params=params,
        created_at=ASKED,
        finished_at=ASKED,
    )


@pytest.mark.parametrize(
    ("job", "previous", "expected"),
    [
        (_run("b", "failed"), None, "failed"),
        (_run("b", "failed"), _run("a", "succeeded"), "failed"),
        (_run("b", "partial"), _run("a", "partial"), "partial_again"),
        (_run("b", "partial"), _run("a", "succeeded"), None),
        (_run("b", "partial"), None, None),
        (_run("b", "succeeded"), _run("a", "partial"), None),
        (_run("b", "failed", actor_kind="local_owner"), None, None),
        (_run("b", "failed", scheduled=False), None, None),
    ],
)
def test_alerts_alert_reason_failed_or_partial_twice_of_the_scheduler(
    job: JobRecord, previous: JobRecord | None, expected: str | None
) -> None:
    """Only a scheduled run alerts: when it failed, or was partial twice in a row."""
    assert alert_reason(job, previous) == expected


def _keeper(tmp_path: Path) -> Path:
    script = tmp_path / "keeper.py"
    script.write_text(KEEPER, encoding="utf-8")
    return script


def test_alerts_run_alert_gives_the_document_on_standard_input(tmp_path: Path) -> None:
    """The command reads the JSON document; its exit status is the outcome's."""
    # Arrange
    kept = tmp_path / "kept.json"
    argv = [sys.executable, str(_keeper(tmp_path)), str(kept), "0"]

    # Act
    outcome = run_alert(argv, {"schema": ALERT_SCHEMA, "ł": "ó"}, timeout_s=30)

    # Assert
    assert (outcome.status, outcome.detail) == (0, "exit status 0")
    assert json.loads(kept.read_text(encoding="utf-8")) == {
        "schema": ALERT_SCHEMA,
        "ł": "ó",
    }


def test_alerts_run_alert_reports_a_failure_of_the_command(tmp_path: Path) -> None:
    """A non-zero status carries the end of the command's standard error."""
    # Arrange
    argv = [sys.executable, str(_keeper(tmp_path)), str(tmp_path / "kept"), "3"]

    # Act
    outcome = run_alert(argv, {}, timeout_s=30)

    # Assert
    assert outcome.status == 3
    assert outcome.detail == "exit status 3: no route to the bot"


def test_alerts_run_alert_reports_a_program_that_does_not_run(tmp_path: Path) -> None:
    """A missing program and one past its timeout give no status, but a reason."""
    # Arrange
    sleeper = [sys.executable, "-c", "import time; time.sleep(30)"]

    # Act
    missing = run_alert([str(tmp_path / "no-such-program")], {}, timeout_s=30)
    slow = run_alert(sleeper, {}, timeout_s=0.5)

    # Assert
    assert missing.status is None
    assert missing.detail.startswith("did not run: ")
    assert (slow.status, slow.detail) == (None, "timed out after 0.5 s")


@dataclass
class _Jobs:
    """The supervisor's answers the alerts read: a job and the run before it."""

    jobs: dict[str, JobRecord] = field(default_factory=dict)
    before: dict[str, JobRecord] = field(default_factory=dict)

    def get(self, job_id: str) -> JobRecord | None:
        return self.jobs.get(job_id)

    def schedule_run_before(self, entry: str, job_id: str) -> JobRecord | None:
        return self.before.get(job_id)

    def schedule_runs(self) -> dict[str, tuple[JobRecord, ...]]:
        return {"imgw": tuple(reversed(self.jobs.values()))[:2]}

    def subscribe(self, listener: object) -> Callable[[], None]:
        return lambda: None


def _alerts(
    tmp_path: Path, jobs: _Jobs, *, status: int = 0
) -> tuple[ScheduleAlerts, Path]:
    kept = tmp_path / "kept.json"
    command = f"{sys.executable} {_keeper(tmp_path)} {kept} {status}"
    config = ConfigStore(tmp_path / "config.toml")
    config.save(
        AppSettings(schedule=(ENTRY,), schedule_alert=ScheduleAlert(command=command))
    )
    settings = SettingsService(config, cast(PluginRegistry, NoSources()))
    alerts = ScheduleAlerts(
        cast(JobSupervisor, jobs),
        settings,
        summarize=lambda job: {"id": job.id, "state": job.state},
    )
    return alerts, kept


def test_alerts_handle_sends_the_run_its_entry_and_the_run_before(
    tmp_path: Path,
) -> None:
    """The document names the reason, the entry, the run and the one before."""
    # Arrange
    previous = _run("a", "partial")
    jobs = _Jobs({"b": _run("b", "partial")}, {"b": previous})
    alerts, kept = _alerts(tmp_path, jobs)

    # Act
    outcome = alerts.handle("b")

    # Assert
    assert outcome is not None and outcome.status == 0
    document = json.loads(kept.read_text(encoding="utf-8"))
    assert document["schema"] == ALERT_SCHEMA
    assert document["reason"] == "partial_again"
    assert document["schedule"] == ENTRY.model_dump(mode="json")
    assert document["job"] == {"id": "b", "state": "partial"}
    assert document["previous_job"] == {
        "id": "a",
        "state": "partial",
        "finished_at": ASKED.isoformat(),
    }
    assert document["host"]


def test_alerts_handle_waits_for_the_second_try_of_a_failed_run(
    tmp_path: Path,
) -> None:
    """The first failure is silent, the second of one elapse is sent (DAT-9.3)."""
    # Arrange
    first = _run("a", "failed")
    jobs = _Jobs({"a": first, "b": _run("b", "failed")}, {"b": first})
    alerts, kept = _alerts(tmp_path, jobs)

    # Act
    waits = alerts.handle("a")
    sent = alerts.handle("b")

    # Assert
    assert waits is None
    assert sent is not None and sent.status == 0
    document = json.loads(kept.read_text(encoding="utf-8"))
    assert (document["reason"], document["job"]["id"]) == ("failed", "b")


def test_alerts_review_sends_a_held_alert_once_when_the_second_try_is_refused(
    tmp_path: Path,
) -> None:
    """The store went meanwhile: no job will report, so the first failure does."""
    # Arrange
    alerts, kept = _alerts(tmp_path, _Jobs({"a": _run("a", "failed")}))
    alerts.handle("a")

    # Act
    alerts.review(refused="another")
    others = kept.exists()
    alerts.review(refused="imgw")
    document = json.loads(kept.read_text(encoding="utf-8"))
    kept.unlink()
    alerts.review(refused="imgw")

    # Assert
    assert not others
    assert (document["reason"], document["job"]["id"]) == ("failed", "a")
    assert not kept.exists()


@pytest.mark.parametrize(
    "schedule", [(), (ENTRY.model_copy(update={"enabled": False}),)]
)
def test_alerts_send_a_held_alert_when_the_entry_is_paused_or_removed(
    tmp_path: Path, schedule: tuple[ScheduleEntry, ...]
) -> None:
    """Of a started service, also when the failure is of before its restart."""
    # Arrange
    alerts, kept = _alerts(tmp_path, _Jobs({"a": _run("a", "failed")}))
    settings = alerts._settings
    alerts.start()

    # Act
    settings.update(settings.get().model_copy(update={"schedule": schedule}))
    alerts.stop()

    # Assert
    assert json.loads(kept.read_text(encoding="utf-8"))["job"]["id"] == "a"


def test_alerts_review_leaves_a_failure_to_the_run_that_came_since(
    tmp_path: Path,
) -> None:
    """The second try goes on while somebody pauses the entry: nothing to say yet."""
    # Arrange
    jobs = _Jobs({"a": _run("a", "failed")})
    alerts, kept = _alerts(tmp_path, jobs)
    alerts.handle("a")
    jobs.jobs["b"] = _run("b", "running")

    # Act
    alerts.review(refused="imgw")

    # Assert
    assert not kept.exists()


def test_alerts_handle_sends_nothing_for_a_run_that_calls_for_none(
    tmp_path: Path,
) -> None:
    """A success, a first partial run and a person's failed run send no alert."""
    # Arrange
    jobs = _Jobs(
        {
            "ok": _run("ok", "succeeded"),
            "first": _run("first", "partial"),
            "person": _run("person", "failed", actor_kind="local_owner"),
        }
    )
    alerts, kept = _alerts(tmp_path, jobs)

    # Act
    outcomes = [alerts.handle(job_id) for job_id in ("ok", "first", "person", "gone")]

    # Assert
    assert outcomes == [None, None, None, None]
    assert not kept.exists()


def test_alerts_handle_sends_nothing_without_a_command(tmp_path: Path) -> None:
    """Without ``[schedule_alert]`` a failed run is only logged."""
    # Arrange
    config = ConfigStore(tmp_path / "config.toml")
    config.save(AppSettings(schedule=(ENTRY,)))
    settings = SettingsService(config, cast(PluginRegistry, NoSources()))
    jobs = _Jobs({"b": _run("b", "failed")})
    alerts = ScheduleAlerts(
        cast(JobSupervisor, jobs), settings, summarize=lambda job: {}
    )

    # Act
    outcome = alerts.handle("b")

    # Assert
    assert outcome is None

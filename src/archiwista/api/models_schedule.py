"""API models of the download schedule (A-ADR-065).

``ScheduleEntryBody`` is an entry as ``POST /schedule`` and ``PUT
/schedule/{entry}`` take it: the fields of a table ``[[schedule]]`` of the
configuration file. ``ScheduleItem`` is an entry as ``GET /schedule`` lists it:
those fields with the command line of its call, ``when`` in words, its next
and last run and its state; ``ScheduleList`` the whole schedule.
``WhenRequest`` and ``WhenPreview`` read an expression of ``when`` for a form
(``POST /schedule/when``). The request models refuse unknown fields.
"""

from datetime import datetime
from typing import Any, Self

from pydantic import BaseModel, ConfigDict, Field

from archiwista.api.models import JobDetail, JobFailure
from archiwista.auth import PrincipalKind
from archiwista.config import SettingsProblem
from archiwista.jobs import JobRecord, JobState
from archiwista.messages import current_language
from archiwista.services.schedule import EntryState, EntryView, WhenPreview

_ENTRY_EXAMPLE: dict[str, Any] = {
    "id": "imgw-night",
    "name": "IMGW-PIB: zbiory nocne",
    "producer": "obserwator",
    "command": "store sync",
    "options": {"datasets": ["pl.imgw.hydro_daily"], "years": [2025, 2026]},
    "store": None,
    "when": "*-*-* 00:30:00 UTC",
    "after": None,
    "catch_up": True,
    "enabled": True,
}
_RUN_EXAMPLE: dict[str, Any] = {
    "job": "3f9c1a7e5b2d4c60",
    "state": "succeeded",
    "actor": "local",
    "actor_kind": "scheduler",
    "due": "2026-12-12T00:30:00+00:00",
    "created_at": "2026-12-12T00:30:21.204113+00:00",
    "started_at": "2026-12-12T00:30:21.388402+00:00",
    "finished_at": "2026-12-12T01:12:47.120554+00:00",
    "error": None,
}
_ITEM_EXAMPLE: dict[str, Any] = {
    **_ENTRY_EXAMPLE,
    "line": ("obserwator store sync --datasets pl.imgw.hydro_daily --years 2025,2026"),
    "when_text": "every day at 00:30 (UTC)",
    "when_normalized": "*-*-* 00:30:00 UTC",
    "next_run": "2026-12-13T00:30:00+00:00",
    "last_run": _RUN_EXAMPLE,
    "state": "scheduled",
    "problems": [],
    "refusal": None,
    "waiting_since": None,
}


class ScheduleEntryBody(BaseModel):
    """An entry of the schedule: what to run, where and when."""

    model_config = ConfigDict(
        extra="forbid", json_schema_extra={"examples": [_ENTRY_EXAMPLE]}
    )

    id: str = Field(
        description=(
            "Short unique id: lower-case letters, digits, `-` and `_`, at most 32"
            " characters. `PUT` keeps the id of its address."
        )
    )
    name: str = Field(description="What the run is, for people.")
    producer: str = Field(description="Producer id (`GET /sources`).")
    command: str = Field(
        description=(
            "A command of the producer's catalog (`GET /commands`) that works on"
            " a store and has a check, e.g. `store sync`."
        )
    )
    options: dict[str, Any] = Field(
        default_factory=dict,
        description=(
            "The call's options in the JSON form of the catalog, as `POST"
            " /commands/parse` reads a pasted line; never the store root. The"
            " entry keeps them as the producer normalizes them."
        ),
    )
    store: str | None = Field(
        default=None,
        description=(
            "Id of the configured store the runs write; null: the first store"
            " with a store root of the producer."
        ),
    )
    when: str = Field(
        description=(
            "When it runs: systemd's `OnCalendar` syntax with a named zone, e.g."
            " `*-*-* 00:30:00 UTC`, `Sat 07:00 Europe/Warsaw`, `*-*-4 06:00"
            " Europe/Warsaw` (`systemd-analyze calendar` reads it too)."
        )
    )
    after: str | None = Field(
        default=None,
        description=(
            "Id of another entry whose run must end first: a run waits while"
            " one of that entry waits or runs."
        ),
    )
    catch_up: bool = Field(
        default=False,
        description=(
            "Run once when the server starts if an elapse was missed since the"
            " entry's last run (systemd's `Persistent=true`)."
        ),
    )
    enabled: bool = Field(default=True, description="False: kept but not run (paused).")


class ScheduleRun(BaseModel):
    """The newest run of an entry: its job and how far it got."""

    model_config = ConfigDict(json_schema_extra={"examples": [_RUN_EXAMPLE]})

    job: str = Field(description="Job id (`GET /jobs/{job_id}`).")
    state: JobState = Field(description="The job's state.")
    actor: str = Field(description="Who started it: `local` or an account.")
    actor_kind: PrincipalKind = Field(
        description="`scheduler` for a scheduled run; a person's kind for a run now."
    )
    due: datetime | None = Field(
        description=(
            "The elapse the scheduler started it at; for a run a person started,"
            " the time they asked."
        )
    )
    created_at: datetime
    started_at: datetime | None
    finished_at: datetime | None
    error: JobFailure | None = Field(
        description="Why it ended without success; null otherwise."
    )

    @classmethod
    def of(cls, job: JobRecord) -> Self:
        """Return the model of an entry's run, its error in the request's language."""
        schedule = job.params.get("schedule")
        due = schedule.get("due") if isinstance(schedule, dict) else None
        error = None if job.error is None else job.error.localized(current_language())
        return cls(
            job=job.id,
            state=job.state,
            actor=job.actor,
            actor_kind=job.actor_kind,
            due=datetime.fromisoformat(due) if isinstance(due, str) else None,
            created_at=job.created_at,
            started_at=job.started_at,
            finished_at=job.finished_at,
            error=None
            if error is None
            else JobFailure(
                code=error.code,
                detail=error.detail,
                hint=error.hint,
                details=dict(error.details),
            ),
        )


class ScheduleProblem(BaseModel):
    """Why an entry's runs would be refused now."""

    code: str = Field(description="Machine code, e.g. `source_unavailable`.")
    field: str = Field(
        description="The field: `producer`, `command`, `store` or `options.<name>`."
    )
    message: str = Field(description="Description in the language of the request.")
    hint: str | None = Field(description="How to fix it; null when not known.")

    @classmethod
    def of(cls, problem: SettingsProblem) -> Self:
        """Return the model of a problem."""
        return cls(
            code=problem.code,
            field=problem.field,
            message=problem.message,
            hint=problem.hint,
        )


class ScheduleRefusal(BaseModel):
    """A run the scheduler could not start, kept until a run of the entry starts."""

    due: datetime = Field(description="The elapse it was due at.")
    detail: str = Field(description="Why, as the refusal said it.")


class ScheduleItem(ScheduleEntryBody):
    """An entry of the schedule with its command line, its times and its state."""

    model_config = ConfigDict(json_schema_extra={"examples": [_ITEM_EXAMPLE]})

    line: str | None = Field(
        description=(
            "The producer's command line of the call in the root of the entry's"
            " store, as its `commands format` writes it and the run runs it; never"
            " the producer's default root; null when it cannot be written."
        )
    )
    when_text: str = Field(
        description="`when` in words, in the language of the request."
    )
    when_normalized: str = Field(description="`when` in systemd's normalized form.")
    next_run: datetime | None = Field(
        description=(
            "The next elapse; null for a paused entry or one whose elapses are over."
        )
    )
    last_run: ScheduleRun | None = Field(
        description="The newest run, the scheduler's or a person's; null: none yet."
    )
    state: EntryState = Field(
        description=(
            "`paused` (not enabled), `queued` or `running` (its newest run),"
            " `invalid` (a run would be refused now: `problems`), `waiting` (due,"
            " waiting for the entry of `after`), `ended` (no further elapse) or"
            " `scheduled`."
        )
    )
    problems: list[ScheduleProblem] = Field(
        description="Why a run would be refused now; empty when it would start."
    )
    refusal: ScheduleRefusal | None = Field(
        description="The last run the scheduler could not start, until one starts."
    )
    waiting_since: datetime | None = Field(
        description="The elapse a `waiting` entry is due at."
    )

    @classmethod
    def of(cls, view: EntryView) -> Self:
        """Return the model of an entry as the interfaces show it."""
        return cls(
            **view.entry.model_dump(),
            line=view.line,
            when_text=view.when_text,
            when_normalized=view.when_normalized,
            next_run=view.next_run,
            last_run=None if view.last_run is None else ScheduleRun.of(view.last_run),
            state=view.state,
            problems=[ScheduleProblem.of(problem) for problem in view.problems],
            refusal=None
            if view.refusal is None
            else ScheduleRefusal(due=view.refusal.due, detail=view.refusal.detail),
            waiting_since=view.waiting_since,
        )


class ScheduleList(BaseModel):
    """The download schedule, in the order of the configuration file."""

    items: list[ScheduleItem] = Field(description="The entries.")
    alerts: bool = Field(
        description=(
            "Whether `[schedule_alert]` names a command, run when a scheduled run"
            " fails or ends `partial` twice in a row."
        )
    )
    running: bool = Field(
        description=(
            "Whether this server's scheduler starts the runs; false when the"
            " server runs without its jobs."
        )
    )


class WhenRequest(BaseModel):
    """An expression of `when` to read (`POST /schedule/when`)."""

    model_config = ConfigDict(
        extra="forbid",
        json_schema_extra={"examples": [{"when": "Sat 07:00 Europe/Warsaw"}]},
    )

    when: str = Field(description="The expression, as an entry's `when`.")


class WhenAnswer(BaseModel):
    """An expression of `when` read: its forms and its next elapses."""

    model_config = ConfigDict(
        json_schema_extra={
            "examples": [
                {
                    "when": "Sat 07:00 Europe/Warsaw",
                    "normalized": "Sat *-*-* 07:00:00 Europe/Warsaw",
                    "text": "on Saturdays at 07:00 (Polish time)",
                    "next_runs": [
                        "2026-12-19T06:00:00+00:00",
                        "2026-12-26T06:00:00+00:00",
                        "2027-01-02T06:00:00+00:00",
                    ],
                }
            ]
        }
    )

    when: str = Field(description="The expression, its spaces collapsed.")
    normalized: str = Field(description="systemd's normalized form.")
    text: str = Field(description="In words, in the language of the request.")
    next_runs: list[datetime] = Field(
        description="The next three elapses (fewer when no more come), UTC."
    )

    @classmethod
    def of(cls, preview: WhenPreview) -> Self:
        """Return the model of a preview."""
        return cls(
            when=preview.when,
            normalized=preview.normalized,
            text=preview.text,
            next_runs=list(preview.next_runs),
        )


def entry_data(body: ScheduleEntryBody) -> dict[str, Any]:
    """Return a body's fields as the schedule's entry takes them."""
    return body.model_dump(mode="json")


class ScheduleReload(BaseModel):
    """What ``archiwista schedule reload --json`` prints."""

    entries: int = Field(description="The entries of the file's schedule.")
    applied: bool = Field(
        description=(
            "Whether a running server took the request; false: none runs, and the"
            " schedule takes effect when one starts."
        )
    )


def alert_summary(job: JobRecord) -> dict[str, Any]:
    """Return a run's summary for the alert's command: ``GET /jobs/{job_id}`` in JSON.

    Its texts are English: the alert is sent outside any request.
    """
    return JobDetail.of(job).model_dump(mode="json")

"""The alert of a scheduled run that went wrong (A-ADR-065).

A run the scheduler started (a ``download`` of the actor ``scheduler`` whose
``params.schedule`` names its schedule entry) that ends ``failed``, or ends
``partial`` when the entry's run before it ended ``partial`` too, runs the
command of ``[schedule_alert]`` with the run's summary as JSON on its standard
input (``archiwista-schedule-alert/1``): e.g. a script that sends it to a
chat. The alert of a failed run that will be tried once more
(``downloads.second_try_at``) is held back: its second try reports, and where
that try is refused or falls away (the entry paused, removed or given another
time) the held alert is sent. A run a person started (``Uruchom teraz``,
a retry) sends no alert, but it counts as the run before the next one. The
command runs without a shell, in a thread of its own, for at most
``ALERT_TIMEOUT_S``; its outcome goes to the server's log, never back to the
job.
"""

import json
import logging
import queue
import socket
import subprocess
import threading
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from functools import partial
from typing import Any, Literal

from archiwista.config import (
    AppSettings,
    ScheduleAlert,
    ScheduleEntry,
    SettingsService,
)
from archiwista.jobs.downloads import second_try_at
from archiwista.jobs.supervisor import JobEvent, JobRecord, JobSupervisor

logger = logging.getLogger(__name__)

# The schema of the alert's document.
ALERT_SCHEMA = "archiwista-schedule-alert/1"
# Seconds the alert's command may run before it is killed.
ALERT_TIMEOUT_S = 60.0
# The states of a run that may call for an alert.
_ALERT_STATES = frozenset({"failed", "partial"})

type AlertReason = Literal["failed", "partial_again"]


def alert_reason(job: JobRecord, previous: JobRecord | None) -> AlertReason | None:
    """Return why a run calls for an alert, ``None`` when it does not.

    Parameters
    ----------
    job : JobRecord
        A job that ended.
    previous : JobRecord or None
        The run of the same schedule entry asked for before it.

    Returns
    -------
    {"failed", "partial_again"} or None
        ``failed``: a run of the scheduler failed; ``partial_again``: it ended
        ``partial`` after a run that ended ``partial``.
    """
    if job.actor_kind != "scheduler" or not isinstance(
        job.params.get("schedule"), Mapping
    ):
        return None
    if job.state == "failed":
        return "failed"
    if job.state == "partial" and previous is not None and previous.state == "partial":
        return "partial_again"
    return None


def alert_document(
    reason: AlertReason,
    job: Mapping[str, Any],
    entry: ScheduleEntry | None,
    previous: JobRecord | None,
) -> dict[str, Any]:
    """Return the document the alert's command reads on its standard input.

    Parameters
    ----------
    reason : {"failed", "partial_again"}
        Why the alert is sent.
    job : Mapping[str, Any]
        The run's summary as ``GET /api/v1/jobs/{job_id}`` answers it.
    entry : ScheduleEntry or None
        The run's schedule entry; ``None`` when the schedule no longer has it.
    previous : JobRecord or None
        The entry's run before it.
    """
    return {
        "schema": ALERT_SCHEMA,
        "reason": reason,
        "host": socket.gethostname(),
        "schedule": None if entry is None else entry.model_dump(mode="json"),
        "job": dict(job),
        "previous_job": None
        if previous is None
        else {
            "id": previous.id,
            "state": previous.state,
            "finished_at": None
            if previous.finished_at is None
            else previous.finished_at.isoformat(),
        },
    }


@dataclass(frozen=True, slots=True)
class AlertOutcome:
    """How the alert's command ended: its exit status, or why it did not run."""

    status: int | None
    detail: str


class ScheduleAlerts:
    """Run the alert's command when a scheduled run goes wrong (see the module).

    Parameters
    ----------
    jobs : JobSupervisor
        The started supervisor whose jobs' ends are followed.
    settings : SettingsService
        Settings in effect: ``schedule_alert`` and the schedule's entries.
    summarize : Callable[[JobRecord], Mapping[str, Any]]
        The run's summary as the API answers it (``JobDetail`` in JSON).
    timeout_s : float, default 60.0
        Seconds the command may run.
    """

    def __init__(
        self,
        jobs: JobSupervisor,
        settings: SettingsService,
        *,
        summarize: Callable[[JobRecord], Mapping[str, Any]],
        timeout_s: float = ALERT_TIMEOUT_S,
    ) -> None:
        self._jobs = jobs
        self._settings = settings
        self._summarize = summarize
        self._timeout_s = timeout_s
        # What to do in the alerts' thread: a job that ended, a change of the
        # schedule, a run refused; ``None`` stops it.
        self._todo: queue.Queue[Callable[[], object] | None] = queue.Queue()
        # The failed runs whose alert waits for their second try, by entry.
        self._held: dict[str, str] = {}
        self._thread: threading.Thread | None = None
        self._unsubscribe: list[Callable[[], None]] = []

    def start(self) -> None:
        """Follow the ends of jobs; alerts are sent from a thread of their own.

        The second tries still to come are taken from the job history, so a
        restart within the hour loses no alert.
        """
        entries = {entry.id: entry for entry in self._settings.get().schedule}
        for entry_id, runs in self._jobs.schedule_runs().items():
            entry = entries.get(entry_id)
            run, before = (*runs, None)[:2]
            if (
                entry is not None
                and run is not None
                and second_try_at(entry, run, before) is not None
            ):
                self._held[entry_id] = run.id
        self._unsubscribe = [
            self._jobs.subscribe(self._event),
            self._settings.subscribe(self._changed),
        ]
        self._thread = threading.Thread(
            target=self._run, name="archiwista-alerts", daemon=True
        )
        self._thread.start()

    def stop(self) -> None:
        """Stop following; an alert being sent may finish within its timeout."""
        for unsubscribe in self._unsubscribe:
            unsubscribe()
        self._unsubscribe = []
        if self._thread is not None:
            self._todo.put(None)
            self._thread.join(self._timeout_s + 5)
            self._thread = None

    def handle(self, job_id: str, *, last: bool = False) -> AlertOutcome | None:
        """Send the alert a job that ended calls for, if any.

        Parameters
        ----------
        job_id : str
            The job that ended.
        last : bool, default False
            Its second try was refused: a failed run is reported now.

        Returns
        -------
        AlertOutcome or None
            How the command ended; ``None`` when no alert was due, when the run
            will be tried once more, or when no command is configured.
        """
        alert = self._settings.get().schedule_alert
        job = self._jobs.get(job_id)
        if alert is None or job is None:
            return None
        schedule = job.params.get("schedule")
        entry_id = schedule.get("id") if isinstance(schedule, Mapping) else None
        if not isinstance(entry_id, str):
            return None
        previous = self._jobs.schedule_run_before(entry_id, job.id)
        reason = alert_reason(job, previous)
        if reason is None:
            return None
        entry = next(
            (item for item in self._settings.get().schedule if item.id == entry_id),
            None,
        )
        if (
            reason == "failed"
            and not last
            and entry is not None
            and second_try_at(entry, job, previous) is not None
        ):
            self._held[entry_id] = job.id
            return None
        self._held.pop(entry_id, None)
        return self._send(alert, job, entry_id, entry, reason, previous)

    def refused(self, entry_id: str) -> None:
        """Note that a run of an entry could not start (``DownloadScheduler``)."""
        self._todo.put(partial(self.review, refused=entry_id))

    def review(self, *, refused: str | None = None) -> None:
        """Send the held alerts whose second try will not come.

        Parameters
        ----------
        refused : str or None, optional
            The entry whose run was just refused; ``None`` after a change of the
            settings, which may take the second try from any entry.
        """
        runs = self._jobs.schedule_runs()
        for entry_id, job_id in list(self._held.items()):
            newest = runs.get(entry_id, ())[:1]
            if not newest or newest[0].id != job_id:
                del self._held[entry_id]  # a later run reports for itself
            elif refused is None:
                self.handle(job_id)
            elif refused == entry_id:
                self.handle(job_id, last=True)

    def _send(
        self,
        alert: ScheduleAlert,
        job: JobRecord,
        entry_id: str,
        entry: ScheduleEntry | None,
        reason: AlertReason,
        previous: JobRecord | None,
    ) -> AlertOutcome:
        """Run the alert's command for a run and log how it ended."""
        document = alert_document(reason, self._summarize(job), entry, previous)
        outcome = run_alert(alert.argv(), document, timeout_s=self._timeout_s)
        log = logger.info if outcome.status == 0 else logger.warning
        log(
            "Alert of job %s (%s, schedule entry %s): %s",
            job.id,
            reason,
            entry_id,
            outcome.detail,
        )
        return outcome

    def _event(self, event: JobEvent) -> None:
        # Called under the supervisor's lock: only note the job.
        if event.type == "state" and event.data.get("state") in _ALERT_STATES:
            self._todo.put(partial(self.handle, event.job_id))

    def _changed(self, _previous: AppSettings, _current: AppSettings) -> None:
        self._todo.put(self.review)

    def _run(self) -> None:
        while True:
            act = self._todo.get()
            if act is None:
                return
            try:
                act()
            except Exception:  # an alert never stops the next one
                logger.exception("An alert failed: %s", act)


def run_alert(
    argv: list[str], document: Mapping[str, Any], *, timeout_s: float
) -> AlertOutcome:
    """Run the alert's command with ``document`` as JSON on its standard input.

    Parameters
    ----------
    argv : list[str]
        The command's words, the program first; no shell.
    document : Mapping[str, Any]
        What the command reads (``alert_document``).
    timeout_s : float
        Seconds before the command is killed.

    Returns
    -------
    AlertOutcome
        Its exit status and the end of its standard error, or why it did not
        run (not found, not executable, timed out).
    """
    data = json.dumps(document, ensure_ascii=False, indent=2).encode("utf-8")
    try:
        done = subprocess.run(
            argv,
            input=data,
            capture_output=True,
            timeout=timeout_s,
            check=False,
        )
    except subprocess.TimeoutExpired:
        return AlertOutcome(None, f"timed out after {timeout_s:g} s")
    except OSError as error:
        return AlertOutcome(None, f"did not run: {error}")
    tail = done.stderr.decode("utf-8", "replace").strip()[-500:]
    return AlertOutcome(
        done.returncode,
        f"exit status {done.returncode}" + (f": {tail}" if tail else ""),
    )

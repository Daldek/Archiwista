"""The download schedule over HTTP: ``/schedule`` (A-ADR-065; SPEC 9.2).

Any session reads the schedule (``GET /schedule``): each entry of the tables
``[[schedule]]`` of the configuration file with the command line of its call,
``when`` in words, its next elapse, its newest run and its state, which
``nogat-daily-check`` reads too; ``POST /schedule/when`` reads an expression of
``when`` for a form. An administrator (``schedule.manage``; the local owner is
one) adds an entry (``POST``), replaces one (``PUT``: also how it is paused or
resumed, ``enabled``) and removes one (``DELETE``): the change is checked
against the producer's catalog as a job would be (``400`` with the problems
of its fields), written back to the configuration file atomically as ``PUT
/settings`` writes it, applied without a restart, and logged as
``schedule.update`` with the entry before and after. ``POST
/schedule/{entry}/run`` starts the entry's run now as the person's
``download`` job (it also needs ``store.write``), ``POST
/schedule/{entry}/check`` a ``check`` job of its call; both answer ``202``
with the job. The routes translate only: ``archiwista.services.schedule``
does the work and asks the ``Authorizer``. The router is served with the job
supervisor.
"""

from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Path, Request, Response

from archiwista.api import API_PREFIX
from archiwista.api.dependencies import (
    app_paths,
    authorizer,
    index_queries,
    plugin_registry,
    settings_service,
    visible_projects,
)
from archiwista.api.errors import problem_responses
from archiwista.api.jobs import job_supervisor
from archiwista.api.models import JobDetail
from archiwista.api.models_schedule import (
    ScheduleEntryBody,
    ScheduleItem,
    ScheduleList,
    WhenAnswer,
    WhenRequest,
    entry_data,
)
from archiwista.auth import Principal, ProjectVisibility
from archiwista.auth.authorize import Authorizer
from archiwista.config import AppPaths, SettingsService
from archiwista.errors import NotFoundError
from archiwista.index import IndexQueries
from archiwista.jobs import JobSupervisor
from archiwista.jobs.downloads import DownloadScheduler
from archiwista.messages import message
from archiwista.security import current_principal
from archiwista.services import schedule as schedule_service
from archiwista.sources.registry import PluginRegistry

router = APIRouter(prefix="/schedule", tags=["schedule"])

_Principal = Annotated[Principal, Depends(current_principal)]
_Authorizer = Annotated[Authorizer, Depends(authorizer)]
_Registry = Annotated[PluginRegistry, Depends(plugin_registry)]
_Settings = Annotated[SettingsService, Depends(settings_service)]
_Jobs = Annotated[JobSupervisor, Depends(job_supervisor)]
_Queries = Annotated[IndexQueries, Depends(index_queries)]
_Visible = Annotated[ProjectVisibility, Depends(visible_projects)]
_Paths = Annotated[AppPaths, Depends(app_paths)]
_EntryId = Annotated[str, Path(description="The entry's id.", examples=["imgw-night"])]


def download_scheduler(request: Request) -> DownloadScheduler | None:
    """Return the server's scheduler of downloads; ``None`` when it runs none."""
    value: DownloadScheduler | None = request.app.state.download_scheduler
    return value


_Scheduler = Annotated[DownloadScheduler | None, Depends(download_scheduler)]


def _items(
    registry: PluginRegistry,
    settings: SettingsService,
    jobs: JobSupervisor,
    paths: AppPaths,
    scheduler: DownloadScheduler | None,
) -> list[ScheduleItem]:
    views = schedule_service.schedule_view(
        registry,
        settings.get(),
        jobs,
        areas=paths.areas_dir,
        now=datetime.now(UTC),
        scheduler=scheduler,
    )
    return [ScheduleItem.of(view) for view in views]


def _item(
    entry_id: str,
    registry: PluginRegistry,
    settings: SettingsService,
    jobs: JobSupervisor,
    paths: AppPaths,
    scheduler: DownloadScheduler | None,
) -> ScheduleItem:
    for item in _items(registry, settings, jobs, paths, scheduler):
        if item.id == entry_id:
            return item
    raise NotFoundError(message("schedule.entry_unknown", entry=entry_id))


@router.get("", response_model=ScheduleList, responses=problem_responses())
def list_schedule(
    principal: _Principal,
    registry: _Registry,
    settings: _Settings,
    jobs: _Jobs,
    paths: _Paths,
    scheduler: _Scheduler,
) -> ScheduleList:
    """Return the download schedule: each entry with its times, runs and state.

    In the order of the configuration file. `state` says where an entry is:
    `paused`, its newest run `queued` or `running`, `invalid` (a run would be
    refused now: `problems`, e.g. a producer that is not installed or an
    option it no longer takes), `waiting` for the entry of its `after`,
    `ended` (no further elapse) or `scheduled`. `last_run` names the newest
    run's job (`GET /jobs/{job_id}`); `refusal` the last run the scheduler could
    not start.
    """
    return ScheduleList(
        items=_items(registry, settings, jobs, paths, scheduler),
        alerts=settings.get().schedule_alert is not None,
        running=scheduler is not None,
    )


@router.post("/when", response_model=WhenAnswer, responses=problem_responses(400))
def read_when(body: WhenRequest, principal: _Principal) -> WhenAnswer:
    """Read an expression of `when`: its normalized form, words and next elapses.

    An expression that cannot be read is `400 validation_error` with the
    problem of the field `when` (no zone, an unknown zone, a value out of
    range, an expression that never elapses).
    """
    return WhenAnswer.of(
        schedule_service.preview_when(body.when, now=datetime.now(UTC))
    )


@router.get("/{entry}", response_model=ScheduleItem, responses=problem_responses(404))
def get_schedule_entry(
    entry: _EntryId,
    principal: _Principal,
    registry: _Registry,
    settings: _Settings,
    jobs: _Jobs,
    paths: _Paths,
    scheduler: _Scheduler,
) -> ScheduleItem:
    """Return one entry of the schedule as `GET /schedule` lists it."""
    return _item(entry, registry, settings, jobs, paths, scheduler)


@router.post(
    "",
    response_model=ScheduleItem,
    status_code=201,
    responses=problem_responses(400, 403, 409),
)
def add_schedule_entry(
    body: ScheduleEntryBody,
    principal: _Principal,
    decisions: _Authorizer,
    registry: _Registry,
    settings: _Settings,
    jobs: _Jobs,
    paths: _Paths,
    scheduler: _Scheduler,
    response: Response,
) -> ScheduleItem:
    """Add an entry at the end of the schedule (administrator).

    Checked as a job would be, without the network: the producer offers the
    command, it works on a store and has a check, the store resolves and the
    producer accepts the options (`400 validation_error` with `problems`, each
    naming its field: `producer`, `command`, `store`, `options.<name>`,
    `when`, `after`). An id already taken is `409` (`schedule_entry_exists`).
    The entry keeps the options as the producer normalizes them; the file is
    written atomically and the scheduler follows at once. The action log gets
    `schedule.update` with the entry after.
    """
    entry = schedule_service.add_entry(
        settings,
        registry,
        decisions,
        principal,
        entry_data(body),
        areas=paths.areas_dir,
    )
    response.headers["Location"] = f"{API_PREFIX}/schedule/{entry.id}"
    return _item(entry.id, registry, settings, jobs, paths, scheduler)


@router.put(
    "/{entry}",
    response_model=ScheduleItem,
    responses=problem_responses(400, 403, 404),
)
def replace_schedule_entry(
    entry: _EntryId,
    body: ScheduleEntryBody,
    principal: _Principal,
    decisions: _Authorizer,
    registry: _Registry,
    settings: _Settings,
    jobs: _Jobs,
    paths: _Paths,
    scheduler: _Scheduler,
) -> ScheduleItem:
    """Replace an entry in its place (administrator); also pauses and resumes it.

    Checked as `POST /schedule`; the body's `id` must be the address's
    (`400`, field `id`). A changed `when`, or an entry resumed, starts from
    now: no run of an elapse already past. The action log gets
    `schedule.update` with the entry before and after.
    """
    schedule_service.replace_entry(
        settings,
        registry,
        decisions,
        principal,
        entry,
        entry_data(body),
        areas=paths.areas_dir,
    )
    return _item(entry, registry, settings, jobs, paths, scheduler)


@router.delete("/{entry}", status_code=204, responses=problem_responses(400, 403, 404))
def delete_schedule_entry(
    entry: _EntryId,
    principal: _Principal,
    decisions: _Authorizer,
    settings: _Settings,
) -> Response:
    """Remove an entry from the schedule (administrator); its runs stay jobs.

    An entry another one waits for (`after`) is refused (`400`, field
    `after`). The action log gets `schedule.update` with the entry before.
    """
    schedule_service.remove_entry(settings, decisions, principal, entry)
    return Response(status_code=204)


@router.post(
    "/{entry}/run",
    response_model=JobDetail,
    status_code=202,
    responses=problem_responses(400, 403, 404, 409, 503),
)
def run_schedule_entry(
    entry: _EntryId,
    principal: _Principal,
    decisions: _Authorizer,
    visible: _Visible,
    registry: _Registry,
    settings: _Settings,
    jobs: _Jobs,
    queries: _Queries,
    paths: _Paths,
    response: Response,
) -> JobDetail:
    """Run an entry now (administrator who may write the stores): „Uruchom teraz”.

    A `download` job of the person, with the entry's call in its store, that
    counts as the entry's run (`params.schedule`, due now): the scheduler
    starts none beside it, and it sends no alert. A run of the entry still
    waiting or running is `409` naming it (`details.job`); otherwise refused
    as `POST /jobs` refuses a download. The answer is `202` with the job and
    its `Location`.
    """
    job = schedule_service.run_now(
        registry,
        settings.get(),
        jobs,
        queries,
        decisions,
        principal,
        entry,
        visible=visible,
        areas=paths.areas_dir,
        now=datetime.now(UTC),
    )
    response.headers["Location"] = f"{API_PREFIX}/jobs/{job.id}"
    return JobDetail.of(job)


@router.post(
    "/{entry}/check",
    response_model=JobDetail,
    status_code=202,
    responses=problem_responses(400, 403, 404, 409, 503),
)
def check_schedule_entry(
    entry: _EntryId,
    principal: _Principal,
    decisions: _Authorizer,
    visible: _Visible,
    registry: _Registry,
    settings: _Settings,
    jobs: _Jobs,
    queries: _Queries,
    paths: _Paths,
    response: Response,
) -> JobDetail:
    """Check what an entry's run would do now (administrator): „Sprawdź”.

    A `check` job of the person with the entry's call in its store, over
    the network and without effects; its plan is read with `GET
    /jobs/{job_id}/plan`. It is no run of the entry. Refused as `POST /jobs`
    refuses a check. The answer is `202` with the job and its `Location`.
    """
    job = schedule_service.check_now(
        registry,
        settings.get(),
        jobs,
        queries,
        decisions,
        principal,
        entry,
        visible=visible,
        areas=paths.areas_dir,
    )
    response.headers["Location"] = f"{API_PREFIX}/jobs/{job.id}"
    return JobDetail.of(job)

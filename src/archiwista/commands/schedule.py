"""``archiwista schedule``: the download schedule at the terminal (A-ADR-065).

``schedule list`` prints the schedule as ``GET /schedule`` answers it
(``ScheduleList`` with ``--json``), read from the configuration file with each
entry's newest run from the jobs; ``running`` is false and no entry is
``waiting``: what only the server's scheduler knows is not shown.
``schedule reload`` checks the file's schedule as ``archiwista doctor`` does
(each entry against its producer's catalog, ``services.schedule``) and, when
nothing is wrong, asks the running server to read it again: the file
``schedule.reload`` in Archiwista's data directory, which the server's
scheduler takes within seconds (``archiwista.jobs.downloads``). It says
whether a server took the request within ``RELOAD_WAIT_S``; when none did, no
server runs and the schedule takes effect when one starts. A schedule with a
problem is refused (``validation_error``, the problems in ``details``) and
nothing is asked. A refusal prints nothing on standard output and ends
standard error with its ``archiwista-error/1`` document.
"""

import argparse
import sqlite3
import time
from contextlib import ExitStack
from datetime import UTC, datetime
from typing import TextIO

from archiwista.api.models_schedule import (
    ScheduleItem,
    ScheduleList,
    ScheduleReload,
)
from archiwista.commands import Commands, add_parser
from archiwista.config import (
    AppPaths,
    SettingsService,
    SettingsValidationError,
    write_text_atomic,
)
from archiwista.default_store import open_settings
from archiwista.error_document import describe, exception_problem, refuse
from archiwista.errors import ArchiwistaError, StateError
from archiwista.jobs import JobSupervisor
from archiwista.jobs.downloads import reload_request
from archiwista.messages import label, message, with_detail
from archiwista.services.schedule import schedule_problems, schedule_view
from archiwista.sources.registry import PluginRegistry

COMMANDS = frozenset({"schedule"})
# Seconds ``schedule reload`` waits for a running server to take its request.
RELOAD_WAIT_S = 10.0
# Seconds between two looks at the request.
_POLL_S = 0.2
# What keeps the command from opening the settings or the jobs.
_UNUSABLE = (StateError, OSError, sqlite3.Error)


def add_commands(commands: Commands) -> None:
    """Add ``archiwista schedule`` and its actions (see the module).

    Parameters
    ----------
    commands : argparse._SubParsersAction
        Subcommands of the ``archiwista`` parser.
    """
    text = message("schedule.help")
    parser = commands.add_parser("schedule", help=text, description=text)
    actions = parser.add_subparsers(
        dest="action", required=True, metavar=message("metavar.action")
    )
    add_parser(actions, "list", "schedule.list_help")
    add_parser(actions, "reload", "schedule.reload_help")


def main(
    args: argparse.Namespace,
    paths: AppPaths,
    registry: PluginRegistry,
    out: TextIO,
    err: TextIO,
) -> int:
    """Run an action of ``archiwista schedule``; return the exit status.

    Parameters
    ----------
    args : argparse.Namespace
        Parsed arguments of ``schedule`` (``action`` names the action).
    paths : AppPaths
        Configuration, the jobs and the request of a reload.
    registry : PluginRegistry
        Producer plugins: each entry is checked by its producer's adapter.
    out, err : TextIO
        The schedule or the outcome of a reload (as JSON with ``--json``); a
        refusal's Polish message with its ``archiwista-error/1`` document goes
        to ``err``.

    Returns
    -------
    int
        ``0``; the exit code of the registry code of a refusal.
    """
    with ExitStack() as stack:
        try:
            service = open_settings(paths, registry)
        except SettingsValidationError as error:
            return refuse(describe(error), err)
        try:
            if args.action == "list":
                jobs = stack.enter_context(JobSupervisor(paths, service))
                views = schedule_view(
                    registry,
                    service.get(),
                    jobs,
                    areas=paths.areas_dir,
                    now=datetime.now(UTC),
                )
                listed = ScheduleList(
                    items=[ScheduleItem.of(view) for view in views],
                    alerts=service.get().schedule_alert is not None,
                    running=False,
                )
                text = listed.model_dump_json() if args.json else _list_text(listed)
                out.write(text + "\n")
                return 0
            return _reload(service, registry, paths, args, out)
        except ArchiwistaError as error:
            return refuse(describe(error), err)
        except _UNUSABLE as error:
            detail = with_detail(message("schedule.unreadable"), str(error))
            return refuse(exception_problem(error, detail), err)


def _reload(
    service: SettingsService,
    registry: PluginRegistry,
    paths: AppPaths,
    args: argparse.Namespace,
    out: TextIO,
) -> int:
    """Check the file's schedule, then ask a running server to read it again."""
    settings = service.get()
    problems = schedule_problems(registry, settings, areas=paths.areas_dir)
    if problems:
        raise SettingsValidationError(problems)
    request = reload_request(paths)
    write_text_atomic(request, datetime.now(UTC).isoformat() + "\n")
    deadline = time.monotonic() + RELOAD_WAIT_S
    while request.exists() and time.monotonic() < deadline:
        time.sleep(_POLL_S)
    applied = not request.exists()
    if not applied:
        request.unlink(missing_ok=True)
    answer = ScheduleReload(entries=len(settings.schedule), applied=applied)
    if args.json:
        out.write(answer.model_dump_json() + "\n")
    elif applied:
        out.write(message("schedule.reloaded", count=answer.entries) + "\n")
    else:
        text = message("schedule.reload_no_server", seconds=f"{RELOAD_WAIT_S:g}")
        out.write(text + "\n")
    return 0


def _list_text(listed: ScheduleList) -> str:
    """Return the schedule for people: one block per entry."""
    if not listed.items:
        return message("schedule.none")
    blocks = []
    for item in listed.items:
        lines = [f"{item.id}  {item.name}  [{label('schedule.state', item.state)}]"]
        lines.append(f"  {item.line or f'{item.producer} {item.command}'}")
        lines.append(f"  {item.when_text}  ({item.when})")
        if item.next_run is not None:
            next_run = item.next_run.astimezone().isoformat(timespec="minutes")
            lines.append(f"  {message('schedule.next_run', time=next_run)}")
        if item.last_run is not None:
            run = item.last_run
            lines.append(
                "  "
                + message(
                    "schedule.last_run",
                    job=run.job,
                    state=label("job.state", run.state),
                    time=run.created_at.astimezone().isoformat(timespec="minutes"),
                )
            )
        lines.extend(f"  ! {problem.message}" for problem in item.problems)
        blocks.append("\n".join(lines))
    return "\n\n".join(blocks)

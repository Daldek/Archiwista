"""When the schedule's runs start (A-ADR-065).

``RunPlanner`` is given the time of each planning, so these tests drive it
with a clock of their own: an elapse starts one run, a run still going skips
its next elapse, a missed elapse is caught up once at the start, ``after``
orders the runs of one elapse, and a change of the schedule never starts a
run of the past.
"""

from collections.abc import Sequence
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest

from archiwista.config import AppSettings, ScheduleEntry, StoreConfig
from archiwista.errors import CommandRequestError, NotFoundError
from archiwista.jobs import JobRecord
from archiwista.jobs.downloads import (
    PlannedRun,
    RunPlanner,
    entry_store,
    schedule_order,
    second_try_at,
)

DAY = datetime(2026, 12, 12, tzinfo=UTC)
NIGHT = "*-*-* 00:30:00 UTC"


def _entry(entry_id: str, when: str = NIGHT, **fields: object) -> ScheduleEntry:
    return ScheduleEntry.model_validate(
        {
            "id": entry_id,
            "name": entry_id.upper(),
            "producer": "obserwator",
            "command": "store sync",
            "when": when,
            **fields,
        }
    )


def _at(hours: float, *, day: int = 0) -> datetime:
    return DAY + timedelta(days=day, hours=hours)


def _due(planned: Sequence[PlannedRun]) -> list[tuple[str, datetime]]:
    return [(run.entry.id, run.due) for run in planned]


def _started(
    entries: Sequence[ScheduleEntry],
    *,
    now: datetime,
    last_asked: dict[str, datetime] | None = None,
) -> RunPlanner:
    planner = RunPlanner()
    planner.start(entries, last_asked or {}, now=now)
    return planner


def test_downloads_planner_due_starts_one_run_at_each_elapse() -> None:
    """Nothing before the elapse, one run at it, nothing again until the next one."""
    # Arrange
    planner = _started([_entry("imgw")], now=_at(10))

    # Act
    before = planner.due(_at(24.49), active=())
    at_elapse = planner.due(_at(24.5), active=())
    later = planner.due(_at(30), active=())
    next_day = planner.due(_at(48.6), active=())

    # Assert
    assert before == ()
    assert _due(at_elapse) == [("imgw", _at(24.5))]
    assert later == ()
    assert _due(next_day) == [("imgw", _at(48.5))]


def test_downloads_planner_due_runs_once_for_the_newest_of_many_elapses() -> None:
    """A planning after several elapses starts one run, due at the newest."""
    # Arrange
    planner = _started([_entry("current", "*:0/15 UTC")], now=_at(0.01))

    # Act
    planned = planner.due(_at(1.2), active=())

    # Assert
    assert _due(planned) == [("current", _at(1))]


def test_downloads_planner_due_skips_an_elapse_while_the_run_goes_on() -> None:
    """A run still waiting or running at its next elapse is not started twice."""
    # Arrange
    planner = _started([_entry("imgw")], now=_at(10))

    # Act
    while_running = planner.due(_at(24.5), active={"imgw"})
    after_it_ended = planner.due(_at(25), active=())
    next_elapse = planner.due(_at(48.5), active=())

    # Assert
    assert while_running == ()
    assert after_it_ended == ()
    assert _due(next_elapse) == [("imgw", _at(48.5))]


@pytest.mark.parametrize(
    ("catch_up", "last_asked", "expected"),
    [
        # Missed today's elapse (the newest run was yesterday's): once at once.
        (True, _at(-23.49), [("imgw", _at(0.5))]),
        # Not asked to catch up: it waits for its next elapse.
        (False, _at(-23.49), []),
        # Ran after today's elapse: nothing was missed.
        (True, _at(0.51), []),
        # Never ran: it missed nothing.
        (True, None, []),
    ],
)
def test_downloads_planner_start_catches_up_a_missed_elapse_once(
    catch_up: bool, last_asked: datetime | None, expected: list[tuple[str, datetime]]
) -> None:
    """At the server's start a missed elapse runs once with ``catch_up`` only."""
    # Arrange
    asked = {} if last_asked is None else {"imgw": last_asked}
    planner = _started(
        [_entry("imgw", catch_up=catch_up)], now=_at(8), last_asked=asked
    )

    # Act
    first = planner.due(_at(8), active=())
    second = planner.due(_at(8.1), active=())

    # Assert
    assert _due(first) == expected
    assert second == ()


def test_downloads_planner_start_catches_up_a_paused_entry_never() -> None:
    """A paused entry runs neither at the start nor at its elapses."""
    # Arrange
    entry = _entry("imgw", catch_up=True, enabled=False)
    planner = _started([entry], now=_at(8), last_asked={"imgw": _at(-23.49)})

    # Act
    planned = [planner.due(moment, active=()) for moment in (_at(8), _at(24.5))]

    # Assert
    assert planned == [(), ()]


def test_downloads_planner_due_starts_an_entry_after_the_one_it_waits_for() -> None:
    """Of two entries of one elapse, the one with ``after`` starts after the other."""
    # Arrange
    chmu = _entry("chmu", after="imgw")
    planner = _started([chmu, _entry("imgw")], now=_at(10))

    # Act
    first = planner.due(_at(24.5), active=())
    waiting = planner.waiting()
    while_running = planner.due(_at(25), active={"imgw"})
    after_it_ended = planner.due(_at(26), active=())

    # Assert
    assert _due(first) == [("imgw", _at(24.5))]
    assert waiting == {"chmu": _at(24.5)}
    assert while_running == ()
    assert _due(after_it_ended) == [("chmu", _at(24.5))]
    assert planner.waiting() == {}


def test_downloads_planner_due_waits_along_a_chain_of_after() -> None:
    """A third entry waits for the second, which waits for the first."""
    # Arrange
    entries = [_entry("c", after="b"), _entry("b", after="a"), _entry("a")]
    planner = _started(entries, now=_at(10))

    # Act
    ticks = [
        planner.due(_at(24.5), active=()),
        planner.due(_at(25), active={"a"}),
        planner.due(_at(26), active=()),
        planner.due(_at(27), active={"b"}),
        planner.due(_at(28), active=()),
    ]

    # Assert
    assert [_due(planned) for planned in ticks] == [
        [("a", _at(24.5))],
        [],
        [("b", _at(24.5))],
        [],
        [("c", _at(24.5))],
    ]


def test_downloads_planner_due_does_not_wait_for_a_paused_entry() -> None:
    """``after`` naming a paused entry does not hold the run back."""
    # Arrange
    entries = [_entry("imgw", enabled=False), _entry("chmu", after="imgw")]
    planner = _started(entries, now=_at(10))

    # Act
    planned = planner.due(_at(24.5), active=())

    # Assert
    assert _due(planned) == [("chmu", _at(24.5))]


def test_downloads_planner_due_waits_while_the_entry_before_still_runs() -> None:
    """A run of the entry before, still going from earlier, holds the run back."""
    # Arrange
    entries = [_entry("weekly"), _entry("smhi", "*-*-* 07:00:00 UTC", after="weekly")]
    planner = _started(entries, now=_at(1))

    # Act
    held = planner.due(_at(7), active={"weekly"})
    released = planner.due(_at(9), active=())

    # Assert
    assert held == ()
    assert _due(released) == [("smhi", _at(7))]


def test_downloads_planner_replace_never_starts_a_run_of_the_past() -> None:
    """A new entry, a changed ``when`` and a resumed entry start from the change."""
    # Arrange
    planner = _started([_entry("a"), _entry("b", enabled=False)], now=_at(0.1))

    # Act
    planner.replace(
        [_entry("a", "*-*-* 06:00:00 UTC"), _entry("b"), _entry("c")], now=_at(10)
    )
    at_change = planner.due(_at(10), active=())
    next_elapses = planner.due(_at(24.5), active=())

    # Assert
    assert at_change == ()
    assert _due(next_elapses) == [("b", _at(24.5)), ("c", _at(24.5))]


def test_downloads_planner_replace_keeps_a_run_waiting_for_its_after() -> None:
    """An unchanged entry waiting for ``after`` starts after a change elsewhere."""
    # Arrange
    entries = [_entry("imgw"), _entry("chmu", after="imgw")]
    planner = _started(entries, now=_at(10))
    planner.due(_at(24.5), active=())

    # Act
    planner.replace([*entries, _entry("other", "*-*-* 12:00:00 UTC")], now=_at(25))
    planned = planner.due(_at(26), active=())

    # Assert
    assert _due(planned) == [("chmu", _at(24.5))]


def test_downloads_planner_next_run_is_the_next_elapse() -> None:
    """The next elapse after a time; none for an entry the planner does not have."""
    # Arrange
    planner = _started([_entry("imgw")], now=_at(10))

    # Act
    found = planner.next_run("imgw", _at(10))
    missing = planner.next_run("other", _at(10))

    # Assert
    assert (found, missing) == (_at(24.5), None)


def test_downloads_schedule_order_puts_each_entry_after_the_one_it_waits_for() -> None:
    """The file's order is kept, but an entry comes after its ``after``."""
    # Arrange
    entries = [_entry("c", after="b"), _entry("x"), _entry("b", after="a"), _entry("a")]

    # Act
    ordered = schedule_order(entries)

    # Assert
    assert [entry.id for entry in ordered] == ["a", "b", "c", "x"]


def test_downloads_entry_store_is_the_named_store_else_the_first_of_the_producer() -> (
    None
):
    """``store`` when given; else the first store with the producer's store root."""
    # Arrange
    maps = StoreConfig(
        id="mapy", name="Mapy", kartograf=Path("/srv/mapy"), kind="local"
    )
    raw = StoreConfig(
        id="surowe", name="Surowe", obserwator=Path("/srv/raw"), kind="local"
    )
    data = StoreConfig(
        id="dane", name="Dane", obserwator_data=Path("/srv/dane"), kind="local"
    )
    settings = AppSettings(stores=(maps, data, raw))

    # Act
    default = entry_store(settings, _entry("a"))
    named = entry_store(settings, _entry("a", store="mapy"))

    # Assert
    assert (default, named) == ("surowe", "mapy")


def test_downloads_entry_store_refuses_a_missing_store() -> None:
    """A store that is not configured, or none with the producer's store root."""
    # Arrange
    data = StoreConfig(
        id="dane", name="Dane", obserwator_data=Path("/srv/dane"), kind="local"
    )
    settings = AppSettings(stores=(data,))

    # Act / Assert
    with pytest.raises(NotFoundError):
        entry_store(settings, _entry("a", store="inny"))
    with pytest.raises(CommandRequestError) as refused:
        entry_store(settings, _entry("a"))
    assert refused.value.details == {
        "reason": "store_without_producer",
        "option": "store",
    }


def _failed(job_id: str, due: datetime, ended: datetime, **changes: Any) -> JobRecord:
    fields: dict[str, Any] = {
        "id": job_id,
        "kind": "download",
        "state": "failed",
        "actor": "scheduler",
        "actor_kind": "scheduler",
        "session": None,
        "store": "dane",
        "params": {"schedule": {"id": "imgw", "due": due.isoformat()}},
        "created_at": due,
        "finished_at": ended,
    }
    return JobRecord(**{**fields, **changes})


def test_downloads_second_try_comes_an_hour_after_the_failure_and_once() -> None:
    """The run of the same elapse is made once more, never a third time."""
    entry = _entry("imgw")
    first = _failed("a", _at(0.5), _at(2))
    yesterday = _failed("x", _at(0.5, day=-1), _at(2, day=-1))
    second = _failed("b", _at(0.5), _at(3.5))

    assert second_try_at(entry, first, yesterday) == _at(3)
    assert second_try_at(entry, second, first) is None


@pytest.mark.parametrize(
    ("fields", "changes"),
    [
        # The next elapse comes within the hour.
        ({"when": "*:0/30 UTC"}, {}),
        ({"enabled": False}, {}),
        ({}, {"state": "succeeded"}),
        ({}, {"state": "partial"}),
        ({}, {"state": "cancelled"}),
        ({}, {"actor_kind": "local_owner"}),
    ],
)
def test_downloads_no_second_try(
    fields: dict[str, Any], changes: dict[str, Any]
) -> None:
    """A near elapse, a paused entry, a person's run and any other end have none."""
    run = _failed("a", _at(0.5), _at(2), **changes)

    assert second_try_at(_entry("imgw", **fields), run, None) is None

"""How often a project job asks the source about a set pinned from the store.

Each pinned sheet has a call of its own. The sheets of the Polish NMT are asked about
together (``JoinedCheckAdapter``: their outline in one call of Kartograf); calls that
cannot be joined are asked one by one, and above ``MAX_QUESTIONS`` only when a person
confirmed it. Kartograf's network is a stand-in here (``Source``); its calls, its search
of the sheets of an outline and its sidecars are real.
"""

import io
import json
from collections.abc import Iterator
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
from kartograf import find_sheets_for_geometry

from archiwista.adapter.kartograf import adapter as kartograf_adapter
from archiwista.config import AppSettings, ConfigStore, StoreConfig
from archiwista.errors import CheckFailedError, ConflictError, ProducerError
from archiwista.index import IndexWriter, initialize, scan_store
from archiwista.jobs import project_jobs
from archiwista.jobs.protocol import JobKind, JobSpec
from archiwista.jobs.worker import Emitter
from archiwista.projects import PROJECT_FILE
from archiwista.sources import ActionFile, ActionPlan, ActionResult, PlanEntry
from archiwista.sources.registry import load_registry
from tests.fixtures.api_session import running_api
from tests.fixtures.large_set import make_sheet_store, sheets
from tests.fixtures.local_server import local_paths
from tests.fixtures.permissions import add_people, principal

STORE = "duzy"
SHEETS = 12
LABEL = "2024-05-12"


@dataclass
class Source:
    """GUGiK's index as Kartograf's adapter would read it, and what it was asked."""

    asked: list[list[str]] = field(default_factory=list)
    ran: list[str] = field(default_factory=list)
    newer: set[str] = field(default_factory=set)
    withdrawn: set[str] = field(default_factory=set)
    down: bool = False

    def sheets_of(self, options: dict[str, Any]) -> list[str]:
        """Return the sheets a call selects, an outline's as Kartograf finds them."""
        if "sheet" in options:
            return [str(options["sheet"])]
        assert (options["country"], options["sheet_system"]) == ("pl", "1992")
        area = Path(options["geometry"])
        return find_sheets_for_geometry(area, "1:10000", sheet_system="1992")

    def check(
        self, _: object, command: str, options: dict[str, Any], **__: object
    ) -> ActionPlan:
        """Plan the call; a sheet without data refuses the whole of it."""
        found = self.sheets_of(options)
        self.asked.append(found)
        if self.down:
            raise ProducerError("kartograf", "X", "down", code="source_unavailable")
        if self.withdrawn & set(found):
            raise ProducerError("kartograf", "X", "no data", code="no_data")
        entries = tuple(
            PlanEntry(
                path=f"nmt/pl_1992_5m_evrf2007/{_folder(sheet)}/{sheet}.asc",
                unit=sheet,
                status="newer" if sheet in self.newer else "current",
                available_label=LABEL,
            )
            for sheet in found
        )
        now = datetime.now(UTC)
        return ActionPlan("kartograf", command, "plan/1", "/", now, entries)

    def run(
        self, _: object, command: str, options: dict[str, Any], **__: object
    ) -> ActionResult:
        """Download a newer version of the sheet of the call."""
        sheet = str(options["sheet"])
        self.ran.append(sheet)
        path = f"nmt/pl_1992_5m_evrf2007/{_folder(sheet)}/{sheet}.asc"
        file = ActionFile(
            path, sheet, "new", 10, "f" * 64, "2026-01-01_1", f"v/{sheet}"
        )
        return ActionResult("kartograf", command, "/", "ok", (file,))


def _folder(sheet: str) -> str:
    million, hundred, rest = sheet.split("-", 1)[0], *sheet.split("-", 2)[1:]
    return f"{million}-{hundred}/{rest.replace('-', '/')}"


@dataclass(frozen=True)
class Place:
    """A set of ``SHEETS`` pinned sheets and the jobs over it."""

    spec: JobSpec
    directory: Path
    names: list[str]

    def of(self, kind: JobKind, **params: object) -> JobSpec:
        """Return the job a worker receives for the set."""
        return replace(self.spec, kind=kind, params={**self.spec.params, **params})


@pytest.fixture
def source(monkeypatch: pytest.MonkeyPatch) -> Source:
    """Put the stand-in in place of Kartograf's network."""
    found = Source()
    adapter = kartograf_adapter.KartografAdapter
    monkeypatch.setattr(adapter, "check", lambda *a, **k: found.check(*a, **k))
    monkeypatch.setattr(adapter, "run", lambda *a, **k: found.run(*a, **k))
    return found


@pytest.fixture
def place(tmp_path: Path) -> Iterator[Place]:
    """Write the sheets, scan them and pin all of them by a query."""
    root = make_sheet_store(tmp_path / "store", SHEETS)
    projects = tmp_path / "store" / "projects"
    store = StoreConfig(id=STORE, name="Duży", kartograf=root, kind="local")
    settings = AppSettings(stores=(store,), project_dirs=(projects,))
    paths = local_paths(tmp_path)
    ConfigStore(paths.config_file).save(settings)
    registry = load_registry(cache_dir=paths.cache_dir)
    initialize(paths.index_file)
    with IndexWriter(paths.index_file) as writer:
        writer.sync_stores({STORE: {"kartograf": root}})
        scan_store(registry.adapter("kartograf"), writer, settings, STORE, mode="full")
    with running_api(paths, registry) as api:
        add_people(api.state)
        owner = api.session(principal(api.state, "owner"))
        made = owner.request("POST", "/projects", json={"path": str(projects / "odra")})
        project = made.json()["project"]
        body = {
            "name": "NMT",
            "from": "catalog",
            "query": {"store": STORE},
            "open": True,
        }
        pinned = owner.request("POST", f"/projects/{project}/groups", json=body)
        assert pinned.status_code == 201, pinned.text
        spec = JobSpec(
            job_id="1" * 16,
            kind="project_check",
            store=None,
            params={"project": project, "groups": ["NMT"]},
            actor="local",
            actor_kind="local_owner",
            session=None,
            index_path=paths.index_file,
            cache_dir=paths.cache_dir,
            previews_dir=paths.previews_dir,
            work_dir=paths.work_dir,
            areas_dir=paths.areas_dir,
            log_dir=paths.logs_dir,
            settings=settings,
        )
        names = [sheet for sheet, _ in zip(sheets(), range(SHEETS), strict=False)]
        yield Place(spec, projects / "odra", names)


def _statuses(summary: dict[str, Any]) -> dict[str, str]:
    return {row["unit"]: row["status"] for row in summary["pins"]}


def test_a_check_asks_about_the_sheets_of_a_set_together(
    place: Place, source: Source, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Twelve sheets, five to a question: three questions, each sheet its state."""
    # Arrange
    monkeypatch.setattr(project_jobs, "CALLS_TOGETHER", 5)
    monkeypatch.setattr(project_jobs, "MAX_QUESTIONS", 0)
    source.newer = {place.names[7]}

    # Act
    summary, ok = project_jobs.check(place.of("project_check"), Emitter(io.StringIO()))

    # Assert
    assert ok
    assert sorted(len(sheets) for sheets in source.asked) == [2, 5, 5]
    assert sorted(sum(source.asked, [])) == sorted(place.names)
    expected = dict.fromkeys(place.names, "current") | {place.names[7]: "newer"}
    assert _statuses(summary) == expected
    assert sorted(section["calls"] for section in summary["calls"]) == [2, 5, 5]
    assert all("--sheet" in section["line"] for section in summary["calls"])


def test_a_sheet_the_source_withdrew_does_not_hide_the_others(
    place: Place, source: Source
) -> None:
    """The refused question is asked again in halves down to the one sheet."""
    # Arrange
    gone = place.names[3]
    source.withdrawn = {gone}

    # Act
    summary, ok = project_jobs.check(place.of("project_check"), Emitter(io.StringIO()))

    # Assert
    assert not ok
    expected = dict.fromkeys(place.names, "current") | {gone: "check_failed"}
    assert _statuses(summary) == expected
    assert [gone] in source.asked
    assert len(source.asked) < SHEETS


def test_a_source_that_does_not_answer_is_not_asked_again_sheet_by_sheet(
    place: Place, source: Source
) -> None:
    """One question for the whole set, then the job fails."""
    # Arrange
    source.down = True

    # Act
    with pytest.raises(CheckFailedError, match="down"):
        project_jobs.check(place.of("project_check"), Emitter(io.StringIO()))

    # Assert
    assert len(source.asked) == 1


def test_many_single_questions_need_a_confirmation(
    place: Place, source: Source, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Calls that cannot be joined: refused with their number, asked once confirmed."""
    # Arrange
    monkeypatch.setattr(project_jobs, "MAX_QUESTIONS", 5)
    adapter = kartograf_adapter.KartografAdapter
    monkeypatch.setattr(adapter, "asked_together", lambda *_: None)

    # Act
    with pytest.raises(ConflictError) as refused:
        project_jobs.check(place.of("project_check"), Emitter(io.StringIO()))
    before = len(source.asked)
    confirmed = place.of("project_check", many_questions=True)
    summary, _ = project_jobs.check(confirmed, Emitter(io.StringIO()))

    # Assert
    assert refused.value.details["reason"] == "many_questions"
    assert refused.value.details["count"] == SHEETS
    assert before == 0
    assert len(source.asked) == SHEETS
    assert set(_statuses(summary).values()) == {"current"}


def test_a_repin_runs_only_the_calls_of_sheets_with_a_newer_version(
    place: Place, source: Source
) -> None:
    """The whole set is asked about at once; one sheet is downloaded and pinned anew."""
    # Arrange
    newer = place.names[4]
    source.newer = {newer}

    # Act
    summary, ok = project_jobs.repin(place.of("project_repin"), Emitter(io.StringIO()))

    # Assert
    assert ok
    assert (len(source.asked), source.ran) == (1, [newer])
    assert summary["pins"] == {"kept": SHEETS - 1, "new": 1, "dropped": 1}
    data = json.loads((place.directory / PROJECT_FILE).read_text("utf-8"))
    pins = {pin["unit"]: pin["version"] for pin in data["groups"][0]["pins"]}
    assert len(pins) == SHEETS
    assert pins[newer] == f"v/{newer}"

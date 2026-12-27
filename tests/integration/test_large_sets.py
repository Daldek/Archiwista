"""A set of a large basin: its card tells of every pin and lists only the first.

An index of ``SHEETS`` generated sheets of the store, pinned by one query of the
catalog. The card with ``pins`` lists that many pins and problems of each set and
counts all (``counts``); ``GET …/groups/{group}/pins`` finds the others; ``GET
/jobs?brief=true`` leaves the rows of pins out of the jobs' results.
"""

import json
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pytest

from archiwista.config import AppSettings, ConfigStore, StoreConfig
from archiwista.index import IndexWriter, initialize
from archiwista.projects import change_project_file
from archiwista.services import pins as pin_service
from archiwista.sources.registry import load_registry
from tests.fixtures.api_session import Api, Caller, assert_problem, running_api
from tests.fixtures.index_data import NMT, STORE, link, slot_path, version, write_pass
from tests.fixtures.large_set import sheets
from tests.fixtures.local_server import local_paths
from tests.fixtures.permissions import add_people, principal

SHEETS = 1_100
GONE = 30
SHOWN = 20


@dataclass(frozen=True)
class Place:
    """A served index of ``SHEETS`` sheets and an empty project."""

    api: Api
    index: Path
    directory: Path
    project: str
    owner: Caller

    def get(self, path: str) -> Any:
        """Read a path below the project; require ``200``."""
        answer = self.owner.request("GET", f"/projects/{self.project}{path}")
        assert answer.status_code == 200, answer.text
        return answer.json()

    def post(self, path: str, body: Any = None) -> Any:
        """Change the project; require success."""
        answer = self.owner.request(
            "POST", f"/projects/{self.project}{path}", json=body
        )
        assert answer.status_code in (200, 201), answer.text
        return answer.json()


def _entries(count: int) -> list[Any]:
    names = [sheet for sheet, _ in zip(sheets(), range(count), strict=False)]
    found = []
    for seed, sheet in enumerate(names, start=1):
        slot = slot_path(NMT, sheet)
        stored = version(slot, "2024-05-12_10000", seed)
        found += [stored, link(slot, stored)]
    return found


@pytest.fixture
def place(tmp_path: Path) -> Iterator[Place]:
    """Serve the index; the owner made the project ``odra``."""
    root = tmp_path / "nas" / "kartograf"
    projects = tmp_path / "projekty"
    for directory in (root, projects):
        directory.mkdir(parents=True)
    paths = local_paths(tmp_path)
    ConfigStore(paths.config_file).save(
        AppSettings(
            stores=(
                StoreConfig(id=STORE, name="Zespół", kartograf=root, kind="local"),
            ),
            project_dirs=(projects,),
        )
    )
    initialize(paths.index_file)
    with IndexWriter(paths.index_file) as writer:
        writer.sync_stores({STORE: {"kartograf": root}})
        write_pass(writer, _entries(SHEETS))
    with running_api(paths, load_registry(cache_dir=paths.cache_dir)) as api:
        add_people(api.state)
        owner = api.session(principal(api.state, "owner"))
        directory = projects / "odra"
        made = owner.request("POST", "/projects", json={"path": str(directory)})
        assert made.status_code == 201, made.text
        yield Place(api, paths.index_file, directory, made.json()["project"], owner)


def _pin_all(place: Place) -> Any:
    query = {"store": STORE, "product": "nmt"}
    body = {"name": "NMT", "from": "catalog", "query": query, "open": True}
    return place.post(f"/groups?pins={SHOWN}", body)


def test_the_card_of_a_large_set_lists_the_first_pins_and_counts_all(
    place: Place,
) -> None:
    """One query pins every sheet; the lists stay short, the counts do not."""
    # Act
    outcome = _pin_all(place)

    # Assert: the answer of the change is as short as the card.
    assert outcome["pinned"] == SHEETS
    [group] = outcome["project"]["groups"]
    assert len(group["pins"]) == SHOWN
    whole = place.get("")
    [every] = whole["groups"]
    assert len(every["pins"]) == SHEETS
    assert every["counts"] is None
    assert group["pins"] == every["pins"][:SHOWN]
    assert group["counts"] == {
        "total": SHEETS,
        "size_bytes": sum(pin["size_bytes"] for pin in every["pins"]),
        "states": {"ok": SHEETS, "missing": 0, "sha256_mismatch": 0, "unknown": 0},
        "producers": ["kartograf"],
        "own_calls": SHEETS,
        "own_not_rebuildable": 0,
        "only_call": None,
    }
    assert whole["pins"] == outcome["project"]["pins"] == SHEETS
    assert place.get("?pins=0")["groups"][0]["pins"] == []

    # Act: some sheets leave the store.
    with IndexWriter(place.index) as writer:
        write_pass(writer, _entries(SHEETS - GONE), full=True)
    card = place.get(f"?pins={SHOWN}")

    # Assert: the problems are the first ones too, their number whole.
    assert card["groups"][0]["counts"]["states"]["missing"] == GONE
    assert card["missing_pins"] == GONE
    assert [item["code"] for item in card["problems"]] == ["missing_pin"] * SHOWN
    assert card["problems"] == place.get("")["problems"][:SHOWN]


def test_the_pins_of_a_large_set_are_paged_and_found_by_text(place: Place) -> None:
    """``limit``, ``offset`` and ``q``; a hidden or unknown set is ``404``."""
    # Arrange
    _pin_all(place)
    every = place.get("")["groups"][0]["pins"]
    sheet = every[SHEETS - 1]["unit"]

    # Act
    page = place.get("/groups/nmt/pins?limit=50&offset=1080")
    found = place.get(f"/groups/NMT/pins?q={sheet.lower()}")
    nothing = place.get("/groups/NMT/pins?q=%25")
    unknown = place.owner.request("GET", f"/projects/{place.project}/groups/ORTO/pins")
    too_many = place.owner.request(
        "GET", f"/projects/{place.project}/groups/NMT/pins?limit=1001"
    )

    # Assert
    assert (page["total"], page["items"]) == (SHEETS, every[1080:])
    assert (found["total"], found["items"]) == (1, every[-1:])
    assert nothing == {"total": 0, "items": []}
    assert_problem(unknown, 404, "not_found", "group_not_found")
    assert_problem(too_many, 400, "validation_error")


def test_counts_of_a_plan_group_tell_what_each_call_alone_pinned(place: Place) -> None:
    """``only_call`` and ``own_calls``; a pin that names no calls leaves it unknown."""
    # Arrange
    _pin_all(place)

    def by_plan(data: dict[str, Any]) -> None:
        [group] = data["groups"]
        call = {"command": "elevation download", "options": {"product": "nmt"}}
        group["origin"] = {"kind": "plan", "producer": "kartograf", "calls": [call] * 2}
        group["pins"] = group["pins"][:6]
        places: list[list[int]] = [[0], [0], [1], [0, 1], [], []]
        for pin, calls in zip(group["pins"], places, strict=True):
            pin["calls"] = calls

    def older(data: dict[str, Any]) -> None:
        del data["groups"][0]["pins"][0]["calls"]

    # Act
    change_project_file(place.directory, by_plan)
    place.owner.request("PATCH", f"/projects/{place.project}", json={"name": "Odra"})
    counts = place.get("?pins=1")["groups"][0]["counts"]
    change_project_file(place.directory, older)
    place.owner.request("PATCH", f"/projects/{place.project}", json={"name": "Odra 2"})
    unknown = place.get("?pins=1")["groups"][0]["counts"]

    # Assert
    assert (counts["total"], counts["own_calls"], counts["only_call"]) == (6, 2, [2, 1])
    assert (unknown["total"], unknown["only_call"]) == (6, None)


def test_a_large_pin_does_not_ask_the_producer_for_each_call(
    place: Place, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Above ``MAX_ASKED_CALLS`` the calls wait for the job that needs them."""
    # Arrange
    asked: list[int] = []

    def keep(*args: Any) -> None:
        asked.append(len(args[-1]))

    monkeypatch.setattr(pin_service, "_keep_calls", keep)
    few = [
        {"store": STORE, "version": entry.relative_path.as_posix()}
        for entry in _entries(2)[::2]
    ]

    # Act
    _pin_all(place)
    place.post("/groups", {"name": "Dwa", "from": "file", "versions": few})

    # Assert
    assert asked == [2]


def test_every_sheet_of_a_large_set_can_be_named_in_one_request(place: Place) -> None:
    """A year layer of the map names its versions: more than 1 MiB of them fits."""
    # Arrange
    versions = [
        {"store": STORE, "version": entry.relative_path.as_posix()}
        for entry in _entries(SHEETS)[::2]
    ]
    # Named again, as many as a set may hold need some 10 MB.
    body = {"name": "Mapa", "from": "local_state", "versions": versions * 20}
    assert len(json.dumps(body)) > 2 * 1024**2

    # Act
    outcome = place.post("/groups?pins=0", body)

    # Assert
    assert outcome["pinned"] == SHEETS

"""A renamed dataset key: the next scan writes it, the old one goes on working.

The producer renames the scope of a provider's keys (``xx.cmems.latest`` to
``eu.cmems.latest``, Nogat DAT-2.2) and its files keep the key they were written
under. The test plays the release before the rename: the adapter reads a fixture
store while IMGW-PIB's keys begin with ``xx.imgw``, then Obserwator's own registry
is back, where they begin with ``pl.imgw``.
"""

import json
import shutil
import sqlite3
from collections.abc import Callable, Iterator
from contextlib import closing
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any, cast

import obserwator
import pytest

from archiwista.adapter.obserwator import adapter as reader
from archiwista.auth import LOCAL_OWNER
from archiwista.config import AppSettings, StoreConfig
from archiwista.index import (
    IndexQueries,
    IndexWriter,
    ScanMode,
    StationQuery,
    initialize,
    scan_store,
)
from archiwista.jobs import JobRecord
from archiwista.projects import (
    PROJECT_FILE,
    PlanOrigin,
    document_json,
    parse_document,
    read_project_file,
)
from archiwista.services.commands import current_call
from archiwista.sources import ActionAdapter, CommandCall, SourceAdapter
from archiwista.sources.registry import load_registry
from archiwista.vocabulary import height_system
from tests.fixtures.jobs import STORE as JOBS_STORE
from tests.fixtures.jobs import jobs_env
from tests.fixtures.obserwator_roots import store_fields

STORE = "dane"
OLD, NEW = "xx.imgw", "pl.imgw"
DAILY = "hydro_daily"


@dataclass
class Scanned:
    """A copy of a fixture store with the index of its scans."""

    root: Path
    index: Path
    adapter: SourceAdapter
    writer: IndexWriter
    settings: AppSettings

    def scan(self, mode: ScanMode = "incremental") -> ScanMode:
        """Scan the store as the interface does; return how its files were read."""
        return scan_store(
            self.adapter, self.writer, self.settings, STORE, mode=mode
        ).mode

    def column(self, statement: str) -> set[Any]:
        """Return the values of a statement's first column."""
        with closing(sqlite3.connect(self.index)) as connection:
            return {row[0] for row in connection.execute(statement)}

    def scopes(self) -> set[str]:
        """Return the scope and provider of each key the index holds."""
        found = self.column(
            "SELECT segment FROM segments UNION SELECT dataset_key FROM segments"
            " UNION SELECT dataset FROM series_catalogs"
            " UNION SELECT dataset FROM station_series"
        )
        return {".".join(str(key).split(".")[:2]) for key in found if key}


@pytest.fixture
def store(obserwator_store: Callable[[str], Path], tmp_path: Path) -> Iterator[Scanned]:
    """Return a private copy of ``complete_pl_cz``, not scanned yet."""
    root, index = tmp_path / "store", tmp_path / "index.sqlite"
    shutil.copytree(obserwator_store("complete_pl_cz"), root)
    initialize(index)
    config = StoreConfig(id=STORE, name="Dane", **store_fields(root), kind="local")
    adapter = load_registry(cache_dir=tmp_path / "cache").adapter("obserwator")
    with IndexWriter(index) as writer:
        writer.sync_stores({STORE: config.directory_paths()})
        yield Scanned(root, index, adapter, writer, AppSettings(stores=(config,)))


def _before_the_rename(monkeypatch: pytest.MonkeyPatch) -> None:
    """Give the adapter the registry of a release whose keys were ``xx.imgw``."""

    def old(key: str) -> str:
        return key.replace(f"{NEW}.", f"{OLD}.") if key.startswith(NEW) else key

    listed = tuple(
        replace(item, key_prefix=OLD) if item.key_prefix == NEW else item
        for item in obserwator.providers()
    )
    datasets = {old(item.key): item for item in obserwator.datasets()}

    def get_dataset(name: str) -> Any:
        found = datasets.get(name) or obserwator.get_dataset(name)
        return replace(found, key=old(found.key))

    monkeypatch.setattr(reader, "providers", lambda: listed)
    monkeypatch.setattr(reader, "get_dataset", get_dataset)


def test_the_next_scan_writes_the_new_keys(
    store: Scanned, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Segments, series and coverage under ``pl.imgw``, without a file changed."""
    # Arrange
    with monkeypatch.context() as earlier:
        _before_the_rename(earlier)
        store.scan()
        before = store.scopes()
    counted = "SELECT count(*) FROM {}"
    tables = ("versions", "slots", "segments", "stations", "station_series")
    rows = {name: store.column(counted.format(name)) for name in tables}
    files = {path: path.stat().st_mtime_ns for path in store.root.rglob("*")}

    # Act
    store.scan()

    # Assert
    assert (OLD in before, NEW in before) == (True, False)
    assert (OLD in store.scopes(), NEW in store.scopes()) == (False, True)
    assert {name: store.column(counted.format(name)) for name in tables} == rows
    assert {path: path.stat().st_mtime_ns for path in store.root.rglob("*")} == files


def test_a_store_read_by_an_earlier_archiwista_is_read_again_once(
    store: Scanned, monkeypatch: pytest.MonkeyPatch
) -> None:
    """An index without the record of its reading is filled anew, then never."""
    # Arrange
    store.scan()
    with closing(sqlite3.connect(store.index)) as connection, connection:
        connection.execute("DELETE FROM producer_readings")
        connection.execute("UPDATE stations SET name = 'stara'")
    asked: list[bool] = []
    entries = type(store.adapter).iter_entries

    def spy(self: Any, root: Path, *, scope: Any = None) -> Any:
        asked.append(bool(scope.known_versions))
        return entries(self, root, scope=scope)

    monkeypatch.setattr(type(store.adapter), "iter_entries", spy)

    # Act
    modes = [store.scan()]
    first, asked[:] = list(asked), []
    modes.append(store.scan())

    # Assert
    assert modes == ["full", "incremental"]
    assert first and not any(first)
    assert any(asked)
    assert "stara" not in store.column("SELECT name FROM stations")


@pytest.mark.filterwarnings("ignore:Dataset has no geotransform")
def test_the_scan_that_read_everything_again_is_the_full_scan_of_the_day(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The scheduler counts it, so no second one follows; a routine scan it does not."""
    with jobs_env(tmp_path, monkeypatch) as env:

        def scanned() -> JobRecord:
            params = {"mode": "incremental"}
            job = env.jobs.submit(
                "scan", store=JOBS_STORE, params=params, actor=LOCAL_OWNER
            )
            return env.wait(job.id)

        # Act: an index with no reading, as an earlier Archiwista left it
        again, routine = scanned(), scanned()
        history = env.jobs.scan_history(JOBS_STORE)

    # Assert
    assert again.result is not None and again.result["mode"] == "full"
    assert routine.result is not None and routine.result["mode"] == "incremental"
    assert history.full_at == again.finished_at
    assert history.finished_at == routine.finished_at


def test_a_query_with_the_old_key_finds_the_same(store: Scanned) -> None:
    """A link kept before the rename lists the stations and slots of the new key."""
    # Arrange
    store.scan()

    # Act
    with IndexQueries(store.index) as queries:
        stations, slots = (
            [
                [item.code for item in queries.stations(query).items]
                for query in (
                    StationQuery(dataset=f"{scope}.{DAILY}") for scope in (NEW, OLD)
                )
            ],
            [
                queries.station_coverage(
                    STORE, "IMGW", "149190310", dataset=f"{scope}.{DAILY}"
                )
                for scope in (NEW, OLD, "xx.other")
            ],
        )

    # Assert
    assert stations[0] and stations[0] == stations[1]
    assert slots[0] and slots[0] == slots[1]
    assert not slots[2]


def test_a_project_with_old_keys_opens_and_its_calls_run(
    store: Scanned, tmp_path: Path
) -> None:
    """The file stays as it is; the call the producer gets has the new key."""
    # Arrange
    written = {
        "schema": "archiwista-project/1",
        "name": "Raba",
        "created_at": "2026-10-31T12:04:11Z",
        "created_by": "local",
        "stores": [{"producer": "obserwator"}],
        "groups": [
            {
                "name": "Stany",
                "origin": {
                    "kind": "plan",
                    "producer": "obserwator",
                    "calls": [
                        {
                            "command": "store sync",
                            "options": {
                                "datasets": [f"{OLD}.{DAILY}"],
                                "years": "2024",
                            },
                        },
                        {
                            "command": "datasets download",
                            "options": {"dataset": f"{OLD}.{DAILY}", "years": "2024"},
                        },
                    ],
                },
                "pins": [],
            }
        ],
    }
    file = tmp_path / PROJECT_FILE
    file.write_text(json.dumps(written), encoding="utf-8")

    # Act
    document = read_project_file(tmp_path)
    origin = document.groups[0].origin
    assert isinstance(origin, PlanOrigin)
    calls = [current_call(store.adapter, call) for call in origin.calls]

    # Assert
    assert calls[0].options["datasets"] == [f"{NEW}.{DAILY}"]
    assert calls[1].options["dataset"] == f"{NEW}.{DAILY}"
    cast(ActionAdapter, store.adapter).validate(
        calls[0].command, calls[0].options, root=store.root
    )
    assert parse_document(document_json(document)) == document
    assert json.loads(file.read_text(encoding="utf-8")) == written


def test_a_call_without_an_old_key_is_unchanged(store: Scanned) -> None:
    """A slug, a key of today and a text that is no key stay as they are."""
    for name in ("imgw_hydro_daily", "cz.chmu.hydro_daily", "zz.nobody.hydro_daily"):
        call = CommandCall("obserwator", "store sync", {"datasets": [name]})

        assert current_call(store.adapter, call) == call


def test_the_height_system_of_a_gauges_zero_is_read_under_both_names(
    store: Scanned,
) -> None:
    """``gauge_zero_datum`` ``N60``, or ``gauge_zero_vertical_crs`` ``EPSG:5717``."""
    feature = next(
        item
        for path in store.root.rglob("stations.geojson")
        for item in obserwator.read_catalog(path)
    )

    def station(**properties: Any) -> Any:
        return reader._station(
            replace(feature, properties={**feature.properties, **properties})
        )

    old = station(gauge_zero_m=12.5, gauge_zero_datum="N60")
    new = station(gauge_zero_m=12.5, gauge_zero_vertical_crs="EPSG:5717")

    assert old.gauge_zero_vertical_crs == new.gauge_zero_vertical_crs == "EPSG:5717"
    assert station(gauge_zero_datum=None).gauge_zero_vertical_crs is None
    page = station(gauge_zero_datum="Kronsztad86")  # as IMGW-PIB's page has it
    assert page.gauge_zero_vertical_crs == "EPSG:9650"
    assert station(vertical_crs="EPSG:9651").vertical_crs == "EPSG:9651"
    assert height_system("Kronsztadt") == "Kronsztadt"

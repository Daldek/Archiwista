"""Both names of a producer's fields are read (Nogat DAT-1.2, DAT-2.1, DAT-3.4).

A producer renames a field in a later release; the files written before stay as
they are, so a reader takes the new name and the old one, and passes over a
member it does not know. A station's code is its provider's: two providers may
give one code.
"""

import json
import sqlite3
from datetime import date
from pathlib import Path
from typing import Any

import pytest
from kartograf import read_sidecar

from archiwista import attribution
from archiwista.adapter.kartograf.adapter import _entry_meta
from archiwista.api.models_stations import StationItem, StationLocationItem
from archiwista.api.stations import find_station
from archiwista.errors import IndexQueryError
from archiwista.index import IndexQueries, IndexWriter, initialize
from archiwista.index.series import hydrological_year
from archiwista.values import as_lines

REPOSITORY = Path(__file__).resolve().parents[2]
CASES = json.loads(
    (REPOSITORY / "schemas/nogat/hydrological_year.json").read_text(encoding="utf-8")
)
OLD: dict[str, Any] = {
    "schema": "kartograf-meta/1",
    "dataset": "pl.gugik.nmt",
    "sha256": "a" * 64,
    "size_bytes": 5,
    "license": {"id": "PZGiK-open", "attribution": "Główny Urząd Geodezji"},
    "downloaded_at": "2026-10-10T12:00:00+00:00",
    "kartograf_version": "0.12.0",
    "extra": {},
}
NEW: dict[str, Any] = {
    **{key: value for key, value in OLD.items() if key != "kartograf_version"},
    "license": {"id": "PZGiK-open"},
    "attribution": ["Główny Urząd Geodezji"],
    "terms_notice": ["Dane bez opłat"],
    "producer": "kartograf",
    "producer_version": "0.15.0",
    "a_member_of_a_later_release": {"value": 1},
}


def _meta(directory: Path, document: dict[str, Any]) -> Any:
    side = directory / "a.asc.meta.json"
    side.write_text(json.dumps(document), encoding="utf-8")
    (directory / "a.asc").write_bytes(b"12345")
    return _entry_meta(
        str(directory), Path("a.asc"), read_sidecar(directory / "a.asc"), None, None
    )


def test_a_sidecar_gives_its_writer_and_lines_under_both_names(tmp_path: Path) -> None:
    """``license.attribution`` and ``kartograf_version``, or the names of DAT-8.1."""
    old, new = _meta(tmp_path, OLD), _meta(tmp_path, NEW)

    assert (old.written_by, old.producer_version) == ("kartograf", "0.12.0")
    assert (new.written_by, new.producer_version) == ("kartograf", "0.15.0")
    assert old.attribution == "Główny Urząd Geodezji"
    assert new.attribution == "Główny Urząd Geodezji\nDane bez opłat"
    assert (new.license, new.downloaded_at) == (old.license, old.downloaded_at)
    assert new.raw_sidecar["a_member_of_a_later_release"] == {"value": 1}


def test_the_lines_of_a_sidecar_are_shown_one_by_one() -> None:
    """A text of two lines is two lines of an answer, a text of one is one."""
    lines = as_lines(None, ["Źródło: A", 7, ""], "Dane B")

    assert lines == "Źródło: A\nDane B"
    assert attribution.version(None, lines).attribution == ("Źródło: A", "Dane B")
    assert as_lines(None, [], "") is None


@pytest.mark.parametrize("case", CASES["days"], ids=lambda case: case["date"])
def test_the_hydrological_year_of_a_day_is_the_ecosystems(case: dict[str, Any]) -> None:
    """Nogat's reference cases: the year begins on 1 November."""
    assert hydrological_year(date.fromisoformat(case["date"])) == case["hydro_year"]


@pytest.mark.parametrize("case", CASES["years"], ids=lambda case: case["hydro_year"])
def test_a_hydrological_year_holds_its_first_and_last_day(case: dict[str, Any]) -> None:
    """Its first and last day lie in it, the days beside them do not."""
    first, last = (date.fromisoformat(case[end]) for end in ("start", "end"))

    assert (last - first).days + 1 == case["days"]
    assert {hydrological_year(first), hydrological_year(last)} == {case["hydro_year"]}
    assert hydrological_year(date.fromordinal(first.toordinal() - 1)) == (
        case["hydro_year"] - 1
    )
    assert hydrological_year(date.fromordinal(last.toordinal() + 1)) == (
        case["hydro_year"] + 1
    )


@pytest.fixture
def two_providers(tmp_path: Path) -> Path:
    """Return an index of one store where IMGW and SMHI give the code ``2357``."""
    index = tmp_path / "index.sqlite"
    initialize(index)
    with IndexWriter(index) as writer:
        writer.sync_stores({"dane": {"obserwator": tmp_path}})
    with sqlite3.connect(index) as connection:
        connection.executemany(
            "INSERT INTO stations (store_id, provider, code, name, location, lon, lat)"
            " SELECT id, ?, '2357', ?, 'point', ?, ? FROM stores",
            [("IMGW", "Raba", 20.1, 49.7), ("SMHI", "Abisko", 18.8, 68.3)],
        )
    connection.close()
    return index


def test_one_code_of_two_providers_is_two_stations(two_providers: Path) -> None:
    """The code alone is refused; ``<provider>:<code>`` names one (DAT-2.1)."""
    with IndexQueries(two_providers) as queries:
        polish = find_station(queries, "IMGW:2357", store=None, provider=None)
        swedish = find_station(queries, "SMHI:2357", store="dane", provider="SMHI")
        with pytest.raises(IndexQueryError) as refused:
            find_station(queries, "2357", store=None, provider=None)

    assert (polish.provider, polish.name) == ("IMGW", "Raba")
    assert (swedish.provider, swedish.name) == ("SMHI", "Abisko")
    assert refused.value.details["reason"] == "ambiguous_station"
    named = refused.value.details["stations"]
    assert sorted(item["provider"] for item in named) == ["IMGW", "SMHI"]


def test_an_answer_gives_the_new_names_beside_the_old(two_providers: Path) -> None:
    """A client of either release finds the station and its place."""
    with IndexQueries(two_providers) as queries:
        row = find_station(queries, "SMHI:2357", store=None, provider=None)

    station = StationItem.of(row, ()).model_dump(mode="json")

    assert station["station_code"] == station["code"] == "2357"
    place = station["location"]
    assert (place["longitude"], place["latitude"]) == (18.8, 68.3)
    assert (place["lon"], place["lat"]) == (18.8, 68.3)
    schema = StationLocationItem.model_json_schema(mode="serialization")
    assert {
        name for name, field in schema["properties"].items() if field.get("deprecated")
    } == {"lon", "lat"}

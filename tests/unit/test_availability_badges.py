"""The store badge of an availability row from the index (SPEC 6.4).

The badge counts the units of a variant's shown combination, its full and
partial sheets, of which the store holds a present version of the same
dataset (so format), year and campaign: a report names a campaign by its
survey work, which a version keeps as ``survey_work_id``. The expected
counts are worked out from the versions each test writes.
"""

from dataclasses import replace
from datetime import UTC, datetime

import pytest

from archiwista.index import IndexQueries, IndexWriter
from archiwista.services.availability import summary
from archiwista.sources import (
    AvailabilityArea,
    AvailabilityCombination,
    AvailabilityReport,
    AvailabilitySheet,
    SourceEntry,
)
from tests.fixtures.index_data import NMT, STORE, slot_path, version, write_pass

DATASET = "pl.gugik.nmt_1m"
LAND_M2 = 120_000_000.0


def _report(*combinations: AvailabilityCombination) -> AvailabilityReport:
    """Return a report of the combinations over 120 km² of land in PL."""
    return AvailabilityReport(
        producer="kartograf",
        schema="kartograf-availability/1",
        checked_at=datetime(2026, 10, 25, 8, 0, tzinfo=UTC),
        request={"product": "nmt"},
        areas=(
            AvailabilityArea("PL", "EPSG:2180", (0.0, 0.0, 1.0, 1.0), LAND_M2, LAND_M2),
        ),
        combinations=combinations,
    )


def _combination(
    year: int,
    campaign: str,
    *,
    file_format: str = "ASC",
    source: str = DATASET,
    vertical_crs: str = "EVRF2007",
) -> AvailabilityCombination:
    """Return 2022's partial combination: S1 to S3 full, S4 partial."""
    return AvailabilityCombination(
        country="PL",
        product="nmt",
        source=source,
        year=year,
        horizontal="PL-1992",
        resolution="1m",
        vertical_crs=vertical_crs,
        format=file_format,
        campaigns=(campaign,),
        complete=False,
        sheets_full=("S1", "S2", "S3"),
        sheets_partial=("S4",),
        sheets_missing=(),
        uncovered_m2=0.0,
        full_m2=69_600_000.0,
        sheet_records=tuple(
            AvailabilitySheet(sheet, campaign, full_sheet=sheet != "S4")
            for sheet in ("S1", "S2", "S3", "S4")
        ),
    )


def _version(
    unit: str,
    seed: int,
    *,
    year: int = 2022,
    work: str | None = "D",
    dataset: str = DATASET,
    vertical_crs: str | None = None,
) -> SourceEntry:
    """Return a version of a sheet of the NMT segment with its year and survey work.

    Its campaign id is the producer's own number, which no report names.
    """
    return version(
        slot_path(NMT, unit),
        f"{year}-05-01_{seed}",
        seed,
        dataset=dataset,
        campaign=str(seed),
        survey_work_id=work,
        data_year=year,
        vertical_crs=vertical_crs,
    )


def test_summary_counts_the_units_with_a_version_of_the_set(
    index: tuple[IndexWriter, IndexQueries],
) -> None:
    """Only S1 holds a version of 2022, survey work D, in the dataset of ASC.

    S2 holds one of 2021, S3 one of another survey work, S4 one of the dataset
    of another format, and S2's 2022 version went missing: 1 of 4 units.
    """
    writer, queries = index
    gone = _version("S2", 5)
    write_pass(
        writer,
        [
            _version("S1", 1),
            _version("S2", 2, year=2021),
            _version("S3", 3, work="X"),
            _version("S4", 4, dataset="pl.gugik.nmt_ascii_nmt_1m"),
            gone,
        ],
        full=True,
    )
    write_pass(
        writer,
        [
            _version("S1", 1),
            _version("S2", 2, year=2021),
            _version("S3", 3, work="X"),
            _version("S4", 4, dataset="pl.gugik.nmt_ascii_nmt_1m"),
        ],
        full=True,
    )

    (row,) = summary(queries, _report(_combination(2022, "D")), store=STORE)

    assert row.local is not None
    assert (row.local.store, row.local.units, row.local.of, row.local.state) == (
        STORE,
        1,
        4,
        "some",
    )


def test_summary_badge_is_all_or_none_and_absent_without_a_store(
    index: tuple[IndexWriter, IndexQueries],
) -> None:
    """Every unit held is "all"; another year's set has "none"; no store, no badge."""
    writer, queries = index
    write_pass(
        writer,
        [_version(unit, seed) for seed, unit in enumerate(("S1", "S2", "S3", "S4"))],
        full=True,
    )
    report = _report(_combination(2022, "D"), _combination(2021, "E"))

    held, other = summary(queries, report, store=STORE)
    unasked = summary(queries, report)

    assert held.local is not None and other.local is not None
    assert (held.local.units, held.local.of, held.local.state) == (4, 4, "all")
    assert (other.local.units, other.local.of, other.local.state) == (0, 4, "none")
    assert [row.local for row in unasked] == [None, None]


def test_summary_counts_a_tile_without_a_survey_work_by_its_file(
    index: tuple[IndexWriter, IndexQueries],
) -> None:
    """LAZ tiles written before Kartograf recorded the survey work name none.

    S1 is the file of the report's record; S2 one of another flight of the year.
    """
    writer, queries = index
    combination = _combination(2022, "D")
    asked = replace(
        combination,
        sheet_records=tuple(
            replace(record, file_name=f"{record.sheet}.asc")
            if record.sheet == "S1"
            else replace(record, file_name=f"other_{record.sheet}.asc")
            for record in combination.sheet_records
        ),
    )
    write_pass(
        writer,
        [_version("S1", 1, work=None), _version("S2", 2, work=None)],
        full=True,
    )

    (row,) = summary(queries, _report(asked), store=STORE)

    assert row.local is not None
    assert (row.local.units, row.local.of) == (1, 4)


@pytest.mark.parametrize(
    ("asked", "held"),
    [("EVRF2007", 3), ("Bpv", 2), ("KRON86", 1), ("Amsterdam", 4)],
)
def test_summary_counts_no_version_in_another_height_system(
    index: tuple[IndexWriter, IndexQueries], asked: str, held: int
) -> None:
    """The file of a Czech sheet in Bpv is about 0.13 m off the one in EVRF2007.

    S1 is in the Polish EVRF2007, S2 in the European one, S3 in Bpv; the sidecar of
    S4 names no system, so it counts for each, and an unknown name asks for any.
    """
    writer, queries = index
    systems = {"S1": "EPSG:9651", "S2": "EPSG:5621", "S3": "EPSG:8357", "S4": None}
    write_pass(
        writer,
        [
            _version(unit, seed, vertical_crs=code)
            for seed, (unit, code) in enumerate(systems.items())
        ],
        full=True,
    )

    (row,) = summary(
        queries, _report(_combination(2022, "D", vertical_crs=asked)), store=STORE
    )

    assert row.local is not None
    assert row.local.units == held


def test_summary_counts_a_package_in_the_segment_of_its_format(
    index: tuple[IndexWriter, IndexQueries],
) -> None:
    """The GPKG and the SHP of a county are one dataset, so the segment decides.

    1261 has the GeoPackage, 1206 only the SHP, 1219 nothing: 1 of 3 units.
    """
    writer, queries = index
    dataset = "pl.gugik.bdot10k"
    write_pass(
        writer,
        [
            version(
                f"landcover/pl_bdot10k_{kind}/teryt/{unit}.{ext}",
                f"2026-05-01_{seed}",
                seed,
                dataset=dataset,
                data_year=2026,
            )
            for seed, (kind, unit, ext) in enumerate(
                (("gpkg", "1261", "gpkg"), ("shp", "1206", "zip")), start=1
            )
        ],
        full=True,
    )
    current = replace(
        _combination(2022, "D"),
        product="bdot10k",
        source=dataset,
        year=None,
        vertical_crs=None,
        format="GPKG",
        campaigns=(),
        sheets_full=("1261", "1206", "1219"),
        sheets_partial=(),
        sheet_records=(),
        segment="landcover/pl_bdot10k_gpkg",
        units=True,
    )

    (row,) = summary(queries, _report(current), store=STORE)

    assert row.local is not None
    assert (row.local.units, row.local.of) == (1, 3)

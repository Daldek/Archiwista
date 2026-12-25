"""Which numbers a comparison marks as different (``services.compare``)."""

from pathlib import Path

import pytest

from archiwista.auth import ALL_PROJECTS
from archiwista.index import IndexQueries, IndexWriter
from archiwista.refs import VersionRef, format_ref
from archiwista.services.compare import compare
from archiwista.sources.registry import load_registry
from tests.fixtures.index_data import NMT, STORE, slot_path, version, write_pass


@pytest.mark.parametrize(
    ("a", "b", "differs"),
    [
        (-9999, -9999.0, False),
        (float("nan"), float("nan"), False),
        (-9999, float("nan"), True),
        (-9999, -32768.0, True),
        (1, True, True),
    ],
    ids=["integer-and-float", "both-nan", "one-nan", "other-value", "boolean"],
)
def test_sidecar_numbers_differ_by_value_not_by_how_they_are_written(
    index: tuple[IndexWriter, IndexQueries],
    tmp_path: Path,
    a: object,
    b: object,
    differs: bool,
) -> None:
    """``-9999`` and ``-9999.0`` are one NoData value; ``1`` and ``true`` are not."""
    writer, queries = index
    entries = [
        version(
            slot_path(NMT, "S1"),
            f"{year}-05-01_{year}",
            year,
            raw_sidecar={"schema": "kartograf-meta/1", "nodata": value},
        )
        for year, value in ((2021, a), (2022, b))
    ]
    write_pass(writer, entries, full=True)
    first, second = (
        format_ref(VersionRef(STORE, entry.relative_path.as_posix()))
        for entry in entries
    )

    found = compare(
        queries,
        first,
        second,
        visible=ALL_PROJECTS,
        registry=load_registry(cache_dir=tmp_path),
    )

    (row,) = (
        row for row in found.rows if row.group == "sidecar" and row.field == "nodata"
    )
    assert row.differs is differs

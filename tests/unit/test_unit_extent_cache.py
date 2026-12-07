"""Local memory of unit extents that Kartograf's offline footprints read."""

from pathlib import Path

import pytest
from kartograf import BBox, UnitExtent

from archiwista.adapter.kartograf.unit_cache import (
    UNIT_CACHE_FILE,
    UnitExtentCache,
    remove_former_cache,
)

TERYT = ("teryt", "1465")
KU = ("ku", "623164")
SM5 = ("sm5", "PRAH12")
COUNTY = {
    "type": "Polygon",
    "coordinates": [
        [
            [560_000.0, 240_000.0],
            [580_000.0, 240_000.0],
            [570_000.0, 260_000.0],
            [560_000.0, 240_000.0],
        ]
    ],
}


def test_unit_cache_missing_file_reads_empty_without_creating_it(
    tmp_path: Path,
) -> None:
    """Reading a cache that was never written creates no file or directory."""
    cache = UnitExtentCache(tmp_path / "cache" / UNIT_CACHE_FILE)

    found = (TERYT in cache, len(cache), list(cache))

    assert found == (False, 0, [])
    assert not (tmp_path / "cache").exists()


def test_unit_cache_extents_written_once_are_read_by_another_instance(
    tmp_path: Path,
) -> None:
    """Extents stored by one job are read later by another, then forgotten.

    A unit's boundary comes back as it went in; an SM5 sheet has none.
    """
    path = tmp_path / UNIT_CACHE_FILE
    writer = UnitExtentCache(path)
    county = UnitExtent(
        BBox(560_000.0, 240_000.0, 580_000.0, 260_000.0, "EPSG:2180"), COUNTY
    )
    sheet = UnitExtent(
        BBox(-750_000.0, -1_050_000.0, -745_000.0, -1_046_000.0, "EPSG:5514")
    )
    writer[TERYT] = county
    writer[KU] = UnitExtent(
        BBox(-470_000.0, -1_130_000.0, -460_000.0, -1_120_000.0, "EPSG:5514")
    )
    writer[SM5] = sheet
    writer.close()

    reader = UnitExtentCache(path)
    found = (reader[TERYT], reader[SM5])
    del reader[KU]

    assert found == (county, sheet)
    assert list(reader) == [SM5, TERYT]
    with pytest.raises(KeyError):
        del reader[KU]
    reader.close()


def test_unit_cache_of_envelopes_only_is_removed_with_its_journal(
    tmp_path: Path,
) -> None:
    """The envelopes of Archiwista 0.6.0 go, so their units are read again."""
    former = [
        tmp_path / name for name in ("unit_bboxes.sqlite", "unit_bboxes.sqlite-wal")
    ]
    for path in former:
        path.write_bytes(b"0.6.0")
    kept = UnitExtentCache(tmp_path / UNIT_CACHE_FILE)
    kept[TERYT] = UnitExtent(
        BBox(560_000.0, 240_000.0, 580_000.0, 260_000.0, "EPSG:2180"), COUNTY
    )
    kept.close()

    remove_former_cache(tmp_path)
    remove_former_cache(tmp_path)

    assert [path.exists() for path in former] == [False, False]
    assert list(UnitExtentCache(tmp_path / UNIT_CACHE_FILE)) == [TERYT]

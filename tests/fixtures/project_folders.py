"""Project folders in 0.5.0's names or 0.5.1's, as Archiwista writes them (A-ADR-062).

``write_project`` writes an ``archiwista-project/1`` file in a layout with an
area file and two groups: a ``plan`` group whose calls name the area file
twice, and a local group. In ``pl`` (0.5.0's names) the file has no member
``layout`` and the area lies below ``obszary/``; in ``en`` it carries
``layout: "en"`` and the area lies below ``areas/``. ``write_export`` writes
an export's folder (category folder, ``README.txt``) with its ZIP, and
``write_data`` own data with three snapshots in the layout's folder of
snapshots. ``write_old_project`` gives a project as 0.5.0 left it, with
every folder: the migration's fixture.
"""

import os
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from archiwista.index import AreaRecord
from archiwista.project_layout import POLISH, Layout
from archiwista.projects import (
    ProjectDocument,
    StoreRoot,
    area_json,
    change_project_file,
    read_project_json,
    write_area_file,
)
from tests.fixtures.own_data import write_snapshot_fixture

CREATED = datetime(2026, 10, 31, 12, 4, 11, tzinfo=UTC)
AREA = AreaRecord(
    id="5f2b9c0e7d41a3b6",
    source="drawn",
    geometry={
        "type": "Polygon",
        "coordinates": [
            [[19.0, 50.0], [19.1, 50.0], [19.1, 50.1], [19.0, 50.1], [19.0, 50.0]]
        ],
    },
    created_at=CREATED,
    area_km2=79.6,
    countries=("PL",),
    name="Raba",
)
# Another area: one an older Archiwista set in a migrated project.
OTHER_AREA = AreaRecord(
    id="0123456789abcdef",
    source="drawn",
    geometry={
        "type": "Polygon",
        "coordinates": [
            [[19.2, 50.0], [19.3, 50.0], [19.3, 50.1], [19.2, 50.1], [19.2, 50.0]]
        ],
    },
    created_at=CREATED,
    area_km2=79.6,
    countries=("PL",),
    name="Skawa",
)
PIN: dict[str, Any] = {
    "producer": "kartograf",
    "version": "nmt/pl_1992_1m_evrf2007/versions/N-34/2023-05-02_1_00000000/N-34.asc",
    "sha256": "0" * 64,
    "size_bytes": 12,
    "unit": None,
    "label": None,
    "pinned_at": "2026-10-31T12:00:00Z",
    "pinned_by": "local",
}
# The days of the snapshots (a label starts with its date).
FIRST = datetime(2026, 11, 2, 9, 0, tzinfo=UTC)
SECOND = datetime(2026, 11, 3, 9, 0, tzinfo=UTC)
# The data files ``write_data`` writes, each with a snapshot.
DATA_FILES = ("pomiary.csv", "sieci/rury.csv")


@dataclass(frozen=True)
class OldProject:
    """A project as 0.5.0 left it: its directory, file and snapshots."""

    directory: Path
    manifest: dict[str, Any]
    snapshots: tuple[Path, ...]


def plan_groups(area: str) -> list[dict[str, Any]]:
    """Return a plan group whose calls name ``area`` twice, and a local group."""
    return [
        {
            "name": "Hydrograf",
            "origin": {
                "kind": "plan",
                "producer": "kartograf",
                "calls": [
                    {
                        "command": "download",
                        "options": {"product": "nmt", "area": area},
                    },
                    {
                        "command": "download",
                        "options": {"product": "bdot", "boundary": area, "level": 2},
                    },
                    {"command": "download", "options": {"product": "orto"}},
                ],
            },
            "pins": [{**PIN, "calls": [0]}],
        },
        {
            "name": "Ręczny",
            "origin": {"kind": "local", "selections": [{"from": "file"}]},
            "pins": [{**PIN, "sha256": "1" * 64}],
        },
    ]


def project_id(directory: Path) -> str:
    """Return the stable ``id`` of a project's file: the key of its state."""
    return str(read_project_json(directory)["id"])


def write_project(
    directory: Path,
    layout: Layout,
    *,
    name: str = "Raba",
    area: AreaRecord = AREA,
    store: str = "/nas/kartograf",
) -> str:
    """Write a project file in ``layout`` with its area and groups.

    Returns the area file's path as the file records it.
    """
    directory.mkdir(parents=True, exist_ok=True)
    change_project_file(
        directory,
        create=ProjectDocument(
            name=name,
            description="Zlewnia Raby",
            created_at=CREATED,
            created_by="local",
            stores=(StoreRoot("kartograf", store),),
            layout=layout,
        ),
    )
    ref = write_area_file(directory, area, layout)
    change_project_file(
        directory,
        lambda data: data.update(area=area_json(ref), groups=plan_groups(ref.path)),
    )
    return ref.path


def write_export(base: Path, name: str, *, zipped: bool, old: bool = False) -> Path:
    """Write an export as Archiwista does: a category folder, README, a ZIP.

    ``old``: its ``README.txt`` dates from before the project file's last
    change (``changed_since``). Returns the export's folder.
    """
    folder = base / name
    (folder / "NMT").mkdir(parents=True)
    (folder / "NMT" / "N-34.asc").write_bytes(b"ncols 1\nnrows 1\n")
    (folder / "README.txt").write_text(f"Eksport „{name}”\n", encoding="utf-8")
    if zipped:
        (base / f"{name}.zip").write_bytes(b"PK\x05\x06" + bytes(18))
    if old:
        os.utime(folder / "README.txt", (1_600_000_000, 1_600_000_000))
    return folder


def write_data(folder: Path, layout: Layout) -> tuple[Path, ...]:
    """Write own data with three snapshots in ``layout``; return the snapshots.

    Two of ``pomiary.csv`` (two days, two contents) and one of
    ``sieci/rury.csv``, each a finished snapshot (``0555``, files ``0444``).
    """
    (folder / "sieci").mkdir(parents=True)
    (folder / "pomiary.csv").write_text("a;b\n1;2\n", encoding="utf-8")
    (folder / "sieci" / "rury.csv").write_text("dn\n300\n", encoding="utf-8")
    first = write_snapshot_fixture(
        folder, "pomiary.csv", created_at=FIRST, layout=layout
    )
    (folder / "pomiary.csv").write_text("a;b\n1;2\n3;4\n", encoding="utf-8")
    second = write_snapshot_fixture(
        folder, "pomiary.csv", created_at=SECOND, layout=layout
    )
    nested = write_snapshot_fixture(
        folder, "sieci/rury.csv", created_at=FIRST, layout=layout
    )
    return (first.directory, second.directory, nested.directory)


def write_old_project(
    directory: Path, *, name: str = "Raba", store: str = "/nas/kartograf"
) -> OldProject:
    """Write a project as 0.5.0 left it: an area, two exports, data, snapshots.

    The exports ``hydrograf`` (older than the project file) and ``raport``,
    each with its ZIP, in ``eksport/``; the data in ``dane/`` with its
    snapshots in ``.wersje/`` (``migawka.json``).
    """
    write_project(directory, "pl", name=name, store=store)
    write_export(directory / POLISH.exports, "hydrograf", zipped=True, old=True)
    write_export(directory / POLISH.exports, "raport", zipped=True)
    snapshots = write_data(directory / POLISH.data, "pl")
    return OldProject(directory, read_project_json(directory), snapshots)

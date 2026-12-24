"""The index of the demo mode: one closed set of one project, copied column by column.

``build_demo_index`` writes a new index that holds the versions one closed set pins,
their slots, segments and stores, the project with that set alone, and the project's
area. Every column it copies is named here (A-ADR-073): what is not named never
reaches the file the demo reads, so no route can give it away. Left out are the
project's description, its directory and the people who made, pinned and closed; every
other project, set and version; the sidecars and the producer commands; the jobs, the
sessions and the own data.

In the copy a slot's current version is the one the set pins: the demo shows the set,
not what the store holds beside it.
"""

import sqlite3
from pathlib import Path
from typing import Final

from archiwista.errors import ArchiwistaError
from archiwista.index.schema import connect, initialize
from archiwista.index.writer import INSERT_SEARCH
from archiwista.messages import message

DEMO_ACCESS_KEY: Final = "demo"
"""The access key and the path of the one project of the copy: no directory."""

_STORES = "id, key, status, indexed_at"
_SEGMENTS = (
    "id, store_id, producer, segment, product, country, dataset_key, name, known"
)
_SLOTS = "id, store_id, segment_id, path, name, slot_key, unit, product, country"
_VERSIONS = (
    "id, store_id, segment_id, slot_id, path, has_meta, label, label_source, sha256,"
    " content_sha256, size_bytes, data_year, data_date, dataset, dataset_key, provider,"
    " product, country, unit, campaign, survey_work_id, edition, full_sheet, coverage,"
    " license, attribution, horizontal_crs, vertical_crs, resolution, nodata, location,"
    " location_reason, location_source, native_crs, min_lon, min_lat, max_lon, max_lat,"
    " is_box, state, indexed_at, tier, publication"
)
_AREAS = (
    "id, source, geometry, area_km2, countries, min_lon, min_lat, max_lon, max_lat,"
    " created_at"
)
# A version of the set: indexed, on the disk at the last scan and with the content
# the set pins.
_SET = """
CREATE TEMP TABLE shown AS
SELECT DISTINCT v.id AS id, v.slot_id AS slot_id
FROM source.pins p
JOIN source.versions v ON v.store_id = p.store_id AND v.path = p.version_path
WHERE p.project_id = ? AND p.group_position = ? AND v.state = 'present'
    AND (v.sha256 IS NULL OR v.sha256 = p.sha256)
"""
_CURRENT = """
UPDATE slots SET (current_version_id, current_path, status) = (
    SELECT v.id, v.path, 'ok' FROM versions v
    WHERE v.slot_id = slots.id
    ORDER BY v.id = (
        SELECT s.current_version_id FROM source.slots s WHERE s.id = slots.id
    ) DESC, coalesce(v.data_date, '') DESC, v.path DESC
    LIMIT 1
)
"""


class DemoSetError(ArchiwistaError):
    """The demo mode cannot show the project and set of its settings.

    The reasons: ``demo_project_unknown`` and ``demo_set_unknown`` (not in the index),
    ``demo_set_open`` (a set in the making) and ``demo_set_empty`` (no version of the
    set is in an indexed store).
    """

    default_code = "validation_error"
    default_reason = "demo_set_unknown"


def build_demo_index(source: Path, target: Path, *, project: str, name: str) -> None:
    """Write the index of the demo mode, replacing the one of an earlier start.

    Parameters
    ----------
    source : Path
        The local index, as the last scan left it; only read.
    target : Path
        The file to write.
    project : str
        The project's key (``project`` of ``GET /projects``).
    name : str
        The name of its closed set.

    Raises
    ------
    DemoSetError
        The project or the set is not one the demo can show.
    """
    for suffix in ("", "-wal", "-shm"):
        Path(f"{target}{suffix}").unlink(missing_ok=True)
    initialize(target)
    connection = connect(target)
    try:
        connection.execute("ATTACH DATABASE ? AS source", (str(source),))
        connection.execute("BEGIN IMMEDIATE")
        project_id, position = _find(connection, project, name)
        connection.execute(_SET, (project_id, position))
        if connection.execute("SELECT 1 FROM shown").fetchone() is None:
            raise DemoSetError(
                message("demo.set_empty", project=project, set=name),
                reason="demo_set_empty",
                hint=message("demo.hint_scan"),
            )
        _copy_versions(connection)
        _copy_project(connection, project_id, position)
        connection.execute("COMMIT")
    finally:
        connection.close()  # An open transaction is rolled back.


def _find(connection: sqlite3.Connection, project: str, name: str) -> tuple[int, int]:
    """Return the row of the project and the place of its closed set."""
    found = connection.execute(
        "SELECT id FROM source.projects WHERE key = ? AND state = 'ok'", (project,)
    ).fetchone()
    if found is None:
        raise DemoSetError(
            message("demo.project_unknown", project=project),
            reason="demo_project_unknown",
            hint=message("demo.hint_scan"),
        )
    group = connection.execute(
        "SELECT position, state FROM source.pin_groups"
        " WHERE project_id = ? AND name = ?",
        (found[0], name),
    ).fetchone()
    if group is None:
        raise DemoSetError(
            message("demo.set_unknown", project=project, set=name),
            hint=message("demo.hint_scan"),
        )
    if group[1] != "closed":
        raise DemoSetError(
            message("demo.set_open", project=project, set=name),
            reason="demo_set_open",
            hint=message("demo.hint_set_open"),
        )
    return int(found[0]), int(group[0])


def _copy_versions(connection: sqlite3.Connection) -> None:
    """Copy the set's versions with their slots, segments, stores and outlines."""
    versions = "SELECT id FROM shown"
    slots = "SELECT slot_id FROM shown"
    segments = f"SELECT segment_id FROM source.slots WHERE id IN ({slots})"
    stores = f"SELECT store_id FROM source.slots WHERE id IN ({slots})"
    for table, columns, chosen in (
        ("stores", _STORES, stores),
        ("segments", _SEGMENTS, segments),
        ("slots", _SLOTS, slots),
        ("versions", _VERSIONS, "SELECT id FROM shown"),
        (
            "footprints",
            "id, min_lon, max_lon, min_lat, max_lat",
            "SELECT id FROM shown",
        ),
    ):
        connection.execute(
            f"INSERT INTO main.{table} ({columns})"
            f" SELECT {columns} FROM source.{table} WHERE id IN ({chosen})"
        )
    connection.execute(
        "INSERT INTO main.version_shapes (version_id, wgs84, native, display)"
        " SELECT version_id, wgs84, native, display FROM source.version_shapes"
        f" WHERE version_id IN ({versions})"
    )
    connection.execute(_CURRENT)
    ids = connection.execute("SELECT json_group_array(id) FROM main.slots").fetchone()
    connection.execute(INSERT_SEARCH, (ids[0],))


def _copy_project(
    connection: sqlite3.Connection, project_id: int, position: int
) -> None:
    """Copy the project's name, its area and the one set with its pins."""
    connection.execute(
        f"INSERT INTO main.areas ({_AREAS}) SELECT {_AREAS} FROM source.areas"
        " WHERE id = (SELECT area_id FROM source.projects"
        " WHERE id = ? AND area_state = 'ok')",
        (project_id,),
    )
    connection.execute(
        "INSERT INTO main.projects (id, key, name, state, scanned_at, path, access_key,"
        " area_id, area_state, area_path, area_sha256, file_mtime_ns, file_size)"
        " SELECT p.id, p.key, p.name, p.state, p.scanned_at, ?, ?,"
        " a.id, iif(a.id IS NULL, NULL, 'ok'), iif(a.id IS NULL, NULL, ''),"
        " iif(a.id IS NULL, NULL, ''), 0, 0"
        " FROM source.projects p LEFT JOIN main.areas a ON a.id = p.area_id"
        " WHERE p.id = ?",
        (DEMO_ACCESS_KEY, DEMO_ACCESS_KEY, project_id),
    )
    connection.execute(
        "INSERT INTO main.pin_groups (project_id, position, name, origin, state,"
        " closed_at)"
        " SELECT project_id, position, name, 'local', state, closed_at"
        " FROM source.pin_groups WHERE project_id = ? AND position = ?",
        (project_id, position),
    )
    # ``pinned_at`` and ``pinned_by`` must hold something: the time of the last scan
    # and nobody.
    connection.execute(
        "INSERT INTO main.pins (id, project_id, group_position, producer, store_id,"
        " version_path, sha256, content_sha256, size_bytes, unit, label, pinned_at,"
        " pinned_by)"
        " SELECT p.id, p.project_id, p.group_position, p.producer, s.id,"
        " p.version_path, p.sha256, p.content_sha256, p.size_bytes, p.unit, p.label,"
        " pr.scanned_at, ''"
        " FROM source.pins p JOIN source.projects pr ON pr.id = p.project_id"
        " LEFT JOIN main.stores s ON s.id = p.store_id"
        " WHERE p.project_id = ? AND p.group_position = ?",
        (project_id, position),
    )

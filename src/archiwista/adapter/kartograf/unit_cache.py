"""Local memory of unit extents (TERYT, KU, SM5) for Kartograf's footprints.

``file_footprint`` reads a unit's extent - its envelope and, of a TERYT unit
or a KU, its boundary (A-ADR-064) - from the caller's mapping even without
network, and adds the extents it reads from the store's boundary packages
or fetches with network. This mapping keeps them in a local SQLite file
(never on a share), so a scan without network outlines new versions of
units seen before. It replaced the envelopes-only ``unit_bboxes.sqlite`` of
Archiwista 0.6.0 and older, which ``remove_former_cache`` deletes.
"""

import json
import sqlite3
import threading
import weakref
from collections.abc import Iterator, MutableMapping
from pathlib import Path
from typing import Any

from kartograf import BBox, UnitExtent

from archiwista.wal import use_wal

type UnitKey = tuple[str, str]

# The file of the extents, in the plugin's local cache directory.
UNIT_CACHE_FILE = "unit_extents.sqlite"
# The envelopes-only file of Archiwista 0.6.0 and older.
_FORMER_FILE = "unit_bboxes.sqlite"
_BUSY_TIMEOUT_MS = 30_000
_SCHEMA = """
CREATE TABLE IF NOT EXISTS unit_extents (
    kind TEXT NOT NULL,
    code TEXT NOT NULL,
    bbox TEXT NOT NULL,
    outline TEXT,
    PRIMARY KEY (kind, code)
)
"""


def remove_former_cache(directory: Path) -> None:
    """Delete the envelopes-only memory of Archiwista 0.6.0 and older, if any.

    Its envelopes lack the boundaries a unit's files are outlined by now;
    the extents are read again from the store's boundary packages or, by the
    ``footprints`` job, from the unit indexes.
    """
    for suffix in ("", "-wal", "-shm"):
        (directory / f"{_FORMER_FILE}{suffix}").unlink(missing_ok=True)


class UnitExtentCache(MutableMapping[UnitKey, UnitExtent]):
    """Persistent ``(kind, code) -> UnitExtent`` mapping for ``file_footprint``.

    Parameters
    ----------
    path : Path
        SQLite file in the plugin's local cache directory. Nothing is created
        until the first extent is stored; a missing file reads as empty.

    Notes
    -----
    The envelope is stored as the JSON list of its five values ``[min_x,
    min_y, max_x, max_y, crs]``, the boundary as its GeoJSON text (``NULL``
    for an SM5 sheet). One connection serves all threads under a lock; other
    processes share the file through SQLite locking.
    """

    def __init__(self, path: Path) -> None:
        self.path = path
        self._lock = threading.Lock()
        self._connection: sqlite3.Connection | None = None
        self._finalizer: weakref.finalize[[], UnitExtentCache] | None = None

    def __getitem__(self, key: UnitKey) -> UnitExtent:
        """Return the stored extent of a unit."""
        rows = self._read(
            "SELECT bbox, outline FROM unit_extents WHERE kind = ? AND code = ?", key
        )
        if not rows:
            raise KeyError(key)
        bbox, outline = rows[0]
        min_x, min_y, max_x, max_y, crs = json.loads(bbox)
        return UnitExtent(
            BBox(min_x, min_y, max_x, max_y, crs),
            None if outline is None else json.loads(outline),
        )

    def __setitem__(self, key: UnitKey, value: UnitExtent) -> None:
        """Store or replace the extent of a unit."""
        box = value.bbox
        bbox = [
            float(box.min_x),
            float(box.min_y),
            float(box.max_x),
            float(box.max_y),
            str(box.crs),
        ]
        outline = (
            None
            if value.outline is None
            else json.dumps(value.outline, separators=(",", ":"))
        )
        with self._lock, self._open() as connection:
            connection.execute(
                "INSERT OR REPLACE INTO unit_extents (kind, code, bbox, outline)"
                " VALUES (?, ?, ?, ?)",
                (*key, json.dumps(bbox), outline),
            )

    def __delitem__(self, key: UnitKey) -> None:
        """Forget the extent of a unit."""
        rows = self._read(
            "DELETE FROM unit_extents WHERE kind = ? AND code = ? RETURNING code", key
        )
        if not rows:
            raise KeyError(key)

    def __iter__(self) -> Iterator[UnitKey]:
        """Iterate over the stored unit keys."""
        rows = self._read("SELECT kind, code FROM unit_extents ORDER BY kind, code")
        return iter([(str(kind), str(code)) for kind, code in rows])

    def __len__(self) -> int:
        """Return the number of stored extents."""
        rows = self._read("SELECT COUNT(*) FROM unit_extents")
        return int(rows[0][0]) if rows else 0

    def close(self) -> None:
        """Close the connection; a later access opens it again."""
        with self._lock:
            if self._finalizer is not None:
                self._finalizer()
            self._connection = self._finalizer = None

    def _read(self, sql: str, parameters: tuple[str, ...] = ()) -> list[Any]:
        """Run one statement on an existing file; nothing when it is missing."""
        with self._lock:
            if self._connection is None and not self.path.exists():
                return []
            with self._open() as connection:
                return connection.execute(sql, parameters).fetchall()

    def _open(self) -> sqlite3.Connection:
        """Return the shared connection, creating the file and table if needed."""
        if self._connection is None:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            connection = sqlite3.connect(
                self.path, timeout=_BUSY_TIMEOUT_MS / 1000, check_same_thread=False
            )
            try:
                use_wal(connection, timeout_ms=_BUSY_TIMEOUT_MS)
                connection.execute(_SCHEMA)
            except BaseException:
                connection.close()
                raise
            # Closed with the mapping, or at exit, never left to the collector.
            self._finalizer = weakref.finalize(self, connection.close)
            self._connection = connection
        return self._connection

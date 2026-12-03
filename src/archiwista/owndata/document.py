"""The ``archiwista-snapshot/1`` document of a snapshot (plan v0.2, decision 9).

A snapshot of a working file is a directory
``<data folder>/.versions/<file path>/<label>/`` with the copy of the file
(the whole set of a multi-file format) and ``snapshot.json``: this module's
``SnapshotDocument``; a project in 0.5.0's names keeps them as
``.wersje/<file path>/<label>/`` with ``migawka.json``, and both are read
(``archiwista.project_layout``, A-ADR-062). Writing gives exactly the fields
of the schema; reading ignores fields it does not know (``extra="ignore"``),
so a snapshot written by a newer Archiwista with a new optional field stays
valid. Another ``schema`` is ``UnknownSnapshotSchemaError``; a document that
is not valid JSON or misses a field is ``InvalidSnapshotError``.
"""

import json
import os
import re
import stat
from collections.abc import Sequence
from pathlib import Path
from typing import Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, ValidationError

from archiwista.owndata.content import ContentMethod, file_sha256
from archiwista.project_layout import ENGLISH, SNAPSHOT_FILES

type SnapshotFormat = Literal["archiwista-snapshot/1"]
type AuthorKind = Literal["local_owner", "user", "agent"]
type CopyMethod = Literal["sqlite_backup", "files"]

SNAPSHOT_SCHEMA: SnapshotFormat = "archiwista-snapshot/1"
# The working directories of snapshots being made, in the folder of the
# snapshots, on the same file system as their target (SPEC 4.7.1).
INCOMING_DIR = ".incoming"
MAX_NOTE_CHARS = 2000
# A snapshot's document larger than this is not a snapshot document.
MAX_DOCUMENT_BYTES = 1024**2
# ``<YYYY-MM-DD>_<sha8>``, then ``_<n>`` for the same content the same day.
LABEL_PATTERN = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}_[0-9a-f]{8}(?:_[0-9]+)?")
_SHA256 = r"^[0-9a-f]{64}$"
_BBOX = tuple[float, float, float, float]


class SnapshotError(ValueError):
    """A snapshot's document cannot be used as a snapshot document."""


class InvalidSnapshotError(SnapshotError):
    """Not JSON, not an object, or a field missing or of the wrong type."""


class UnknownSnapshotSchemaError(SnapshotError):
    """A ``schema`` other than ``archiwista-snapshot/1`` (a newer Archiwista)."""

    def __init__(self, schema: str) -> None:
        super().__init__(f"unknown snapshot schema {schema!r}")
        self.schema = schema


class _Part(BaseModel):
    model_config = ConfigDict(extra="ignore")


class SnapshotAuthor(_Part):
    """Who made the snapshot: an account, ``local``, and how they acted."""

    id: str
    kind: AuthorKind
    name: str | None
    session: str | None


class SnapshotSource(_Part):
    """The working file at the moment of the copy."""

    path: str = Field(description="Relative to the data folder, ``/`` separated.")
    format: str | None = Field(description="GDAL driver; ``None``: unrecognised.")
    size_bytes: int = Field(ge=0)
    modified_at: AwareDatetime


class SnapshotContent(_Part):
    """Content identity of the copy (decision 8); its first 8 characters label it."""

    method: ContentMethod
    sha256: str = Field(pattern=_SHA256)


class SnapshotCopy(_Part):
    """How the copy was made: SQLite's backup or a copy of the files."""

    method: CopyMethod


class SnapshotFile(_Part):
    """One file of the snapshot directory with its size and SHA-256."""

    name: str
    size_bytes: int = Field(ge=0)
    sha256: str = Field(pattern=_SHA256)


class SnapshotField(_Part):
    """A field of a vector layer."""

    name: str
    type: str


class SnapshotLayer(_Part):
    """A vector layer of the copy."""

    name: str
    geometry_type: str | None
    feature_count: int | None
    crs: str | None
    fields: list[SnapshotField]


class SnapshotRaster(_Part):
    """Raster parameters of the copy."""

    width: int
    height: int
    bands: int
    dtype: str
    crs: str | None
    resolution: tuple[float, float] | None
    nodata: float | None


class SnapshotExtent(_Part):
    """Extent of the copy in its CRS and in WGS84 (the pinned operation)."""

    crs: str | None
    bbox: _BBOX
    wgs84: _BBOX | None


class SnapshotDocument(_Part):
    """``snapshot.json``: the ``archiwista-snapshot/1`` document of a snapshot.

    Field names follow the schema of decision 9; ``schema`` and ``copy`` are
    the aliases of ``format`` and ``copied`` (names Pydantic keeps for
    itself). Dump with ``by_alias=True``.
    """

    model_config = ConfigDict(extra="ignore", populate_by_name=True)

    format: SnapshotFormat = Field(default=SNAPSHOT_SCHEMA, alias="schema")
    label: str = Field(pattern=LABEL_PATTERN.pattern)
    created_at: AwareDatetime
    author: SnapshotAuthor
    note: str = Field(max_length=MAX_NOTE_CHARS)
    source: SnapshotSource
    content: SnapshotContent
    copied: SnapshotCopy = Field(alias="copy")
    files: list[SnapshotFile]
    size_bytes: int = Field(ge=0)
    layers: list[SnapshotLayer] | None
    raster: SnapshotRaster | None
    feature_count: int | None
    extent: SnapshotExtent | None
    archiwista: str


def parse_snapshot_document(data: bytes) -> tuple[dict[str, object], SnapshotDocument]:
    """Read a snapshot's document (``snapshot.json``, ``migawka.json``).

    Parameters
    ----------
    data : bytes
        The file's bytes (UTF-8 JSON).

    Returns
    -------
    tuple[dict, SnapshotDocument]
        The document as written, with fields this version does not know,
        and its validated model.

    Raises
    ------
    UnknownSnapshotSchemaError
        Another ``schema`` (a format of a newer Archiwista).
    InvalidSnapshotError
        Not a JSON object, or not a valid ``archiwista-snapshot/1``.
    """
    try:
        raw = json.loads(data.decode("utf-8"))
    except (UnicodeDecodeError, ValueError) as error:
        raise InvalidSnapshotError(f"not JSON: {error}") from error
    if not isinstance(raw, dict):
        raise InvalidSnapshotError("not a JSON object")
    schema = raw.get("schema")
    if not isinstance(schema, str):
        raise InvalidSnapshotError("no schema")
    if schema != SNAPSHOT_SCHEMA:
        raise UnknownSnapshotSchemaError(schema)
    try:
        document = SnapshotDocument.model_validate(raw)
    except ValidationError as error:
        raise InvalidSnapshotError(str(error)) from error
    return raw, document


def read_snapshot_document(
    directory: Path, first: str = ENGLISH.snapshot_file
) -> tuple[dict[str, object], SnapshotDocument]:
    """Read the document of a snapshot directory (``parse_snapshot_document``).

    ``first`` (the name of the project's layout) when the directory holds
    it, else the other name (``SNAPSHOT_FILES``). A document that is a link,
    not a regular file or larger than ``MAX_DOCUMENT_BYTES`` is refused
    unread.

    Raises
    ------
    UnknownSnapshotSchemaError
        Another ``schema``.
    InvalidSnapshotError
        Not a regular file, too large, or not a valid document.
    OSError
        The file cannot be read; ``FileNotFoundError`` without a document.
    """
    path = directory / snapshot_document_name(directory, first)
    found = path.lstat()
    if not stat.S_ISREG(found.st_mode) or found.st_size > MAX_DOCUMENT_BYTES:
        raise InvalidSnapshotError("not a snapshot document")
    with path.open("rb") as stream:
        return parse_snapshot_document(stream.read(MAX_DOCUMENT_BYTES + 1))


def snapshot_document_name(directory: Path, first: str = ENGLISH.snapshot_file) -> str:
    """Return the name of a snapshot directory's document: ``first`` if present.

    Else the other name of ``SNAPSHOT_FILES`` when that is present, else
    ``first`` (which then does not exist).
    """
    for name in (first, *(other for other in SNAPSHOT_FILES if other != first)):
        if os.path.lexists(directory / name):
            return name
    return first


def snapshot_files_match(directory: Path, files: Sequence[SnapshotFile]) -> bool:
    """Whether a snapshot directory holds exactly its document's files.

    Every file the document names, with its size and SHA-256, and no other
    besides its document (``snapshot.json`` or ``migawka.json``, unless the
    document names a copied file of that name).

    Raises
    ------
    OSError
        The directory cannot be listed or a file read.
    """
    expected = {item.name: item for item in files}
    with os.scandir(directory) as entries:
        present = {
            entry.name: entry
            for entry in entries
            if entry.name in expected or entry.name not in SNAPSHOT_FILES
        }
    if present.keys() != expected.keys():
        return False
    for name, item in expected.items():
        entry = present[name]
        if not entry.is_file(follow_symlinks=False):
            return False
        if entry.stat(follow_symlinks=False).st_size != item.size_bytes:
            return False
        if file_sha256(Path(entry.path)) != item.sha256:
            return False
    return True

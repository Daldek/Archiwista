"""Local configuration: TOML settings, local data paths, and settings service."""

import ipaddress
import json
import logging
import os
import re
import shlex
import sys
import tempfile
import threading
import tomllib
from collections.abc import Callable, Collection, Iterable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path, PurePath, PurePosixPath, PureWindowsPath
from typing import Annotated, Any, Literal, Protocol, Self
from urllib.parse import urlsplit

import platformdirs
from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    Field,
    ValidationError,
    ValidationInfo,
    field_validator,
    model_validator,
)

from archiwista.basemaps import (
    NO_BASEMAP,
    WMS_BOX,
    catalogue,
    catalogue_entry,
    catalogue_ids,
    is_legacy,
    translate_legacy,
    wms_template,
)
from archiwista.basemaps import origin as basemap_origin
from archiwista.errors import ArchiwistaError
from archiwista.jobs.oncalendar import CalendarError, parse_calendar
from archiwista.messages import STORED_LANG, join, message, with_detail
from archiwista.project_layout import Layout, default_data_dir
from archiwista.shared_settings import SharedSettings, SharedValue
from archiwista.sources import DefaultRoot, DefaultRootSource, SourceState
from archiwista.sources.markers import (
    DATA_MARKERS,
    data_field,
    directory_field,
    field_producer,
    store_around,
    store_below,
)

logger = logging.getLogger(__name__)

APP_NAME = "archiwista"
CONFIG_FILE_NAME = "config.toml"
# The shared name of the Nogat tools' platform directories (Nogat DEV-18.2).
NOGAT_NAME = "nogat"
# The deployment's folder of backups in its data directory (Nogat DEV-18.7).
BACKUP_DIR_NAME = "backup"
DEFAULT_PORT = 8090
DEFAULT_SCAN_THREADS = 8
DEFAULT_SCAN_INTERVAL_LOCAL_MIN = 5
DEFAULT_SCAN_INTERVAL_SHARE_MIN = 15
DEFAULT_FULL_SCAN_INTERVAL_H = 24
# Preview cache limit in GB of 1024**3 bytes (SPEC 5.7: 20 GB, LRU).
DEFAULT_PREVIEW_CACHE_LIMIT_GB = 20
SHARE_FILESYSTEMS = frozenset({"cifs", "smb3", "smbfs", "nfs", "nfs4"})
MOUNTINFO_PATH = Path("/proc/self/mountinfo")
# A project's data folder unless the settings name another is
# ``data/``, ``dane/`` in 0.5.0's names (``project_layout.default_data_dir``).
# Network jobs one person runs at once, their agents' included (ADR-047).
DEFAULT_NETWORK_JOBS_PER_PERSON = 2
DEFAULT_ACTION_LOG_RETENTION_DAYS = 365
# Settings an earlier build wrote that are no longer read: ignored when the file
# is read, left out of its next save and named by ``archiwista doctor``. The
# year types of the station views became each person's preference (v0.4,
# ADR-047 erratum 1).
RETIRED_SETTINGS = frozenset({"year_types"})
# A trusted proxy of team mode is an address or a network of at most this many
# addresses (IPv4 /24, IPv6 /120), so a mistyped prefix cannot trust a whole
# network (ADR-046).
MAX_PROXY_ADDRESSES = 256
# The headers a proxy may not name the person in: the request's own, the
# forwarded ones Archiwista reads and its own (ADR-046).
_RESERVED_HEADERS = frozenset({"host", "cookie", "authorization", "origin"})
_RESERVED_HEADER_PREFIXES = ("x-forwarded-", "x-archiwista-")
# A header name is an HTTP token (RFC 9110, 5.6.2).
_HTTP_TOKEN = re.compile(r"[!#$%&'*+.^_`|~0-9A-Za-z-]+")
# A host name of an origin: labels of letters, digits and hyphens (punycode too).
_HOST_NAME = re.compile(
    r"[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?(\.[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?)*"
)
HTTPS_PORT = 443

type StoreKind = Literal["local", "share"]
type BasemapKind = Literal["xyz", "wms", "vector"]
type OwnFolderSource = Literal["default", "setting"]
# Why a project's data folder is not read: it leads out of the project's
# directory (``check_own_folder``) or breaks a rule of ``own_folder_conflict``.
type OwnFolderReason = Literal[
    "outside_project", "inside_store", "inside_app_data", "overlaps_project"
]
# Why a directory of the settings cannot be used; the suffix of a problem code.
type DirectoryProblem = Literal["missing", "not_directory", "unreadable"]
# Visibility of a project without its own access entry (A-ADR-029): everyone
# sees it, or administrators only until someone shares it.
type DefaultProjectVisibility = Literal["public", "private"]
type IPNetwork = ipaddress.IPv4Network | ipaddress.IPv6Network

DEFAULT_PROJECT_VISIBILITIES: tuple[DefaultProjectVisibility, ...] = (
    "public",
    "private",
)

_STORE_ID = re.compile(r"[a-z0-9][a-z0-9_-]{0,31}")
# Producers whose directory a store can name, in the order of its settings: the
# first one found decides the detected kind and the order of ``roots()``.
STORE_PRODUCERS = ("kartograf", "obserwator")
# Every directory a store can name, by its settings field: each producer's store
# root, then the data roots of the producers that keep one (A-ADR-056).
STORE_DIRECTORIES = (
    *STORE_PRODUCERS,
    *(data_field(producer) for producer in STORE_PRODUCERS if producer in DATA_MARKERS),
)
# The store Archiwista takes from the producers' default roots and the folder of
# the projects under ``data_dir`` of ``nogat.toml`` (ADR-066, Nogat DEV-18.7).
DEFAULT_STORE_ID = "nogat"
PROJECTS_DIR_NAME = "projects"
# The member of the settings in effect that holds what ``nogat.toml`` gives;
# never a key of ``config.toml``.
DERIVED_KEY = "derived"


def _directory_owner(field: str) -> tuple[str, bool]:
    """Return the producer of a field of ``STORE_DIRECTORIES`` and its data flag."""
    producer = field_producer(field)
    return producer, producer != field


class SourceRegistryView(Protocol):
    """Read-only view of producer plugin states used by settings and doctor.

    The plugin registry (``archiwista.sources.registry``) satisfies this
    protocol structurally.
    """

    def states(self) -> tuple[SourceState, ...]:
        """Return the state of every registered producer plugin."""
        ...

    def probe(self, producer: str, root: Path, *, data: bool = False) -> SourceState:
        """Probe a producer directory (``data``: its data root, A-ADR-056)."""
        ...


@dataclass(frozen=True, slots=True)
class AppPaths:
    """Locate the configuration file, the data, the local state and the caches.

    The data directory holds what cannot be rebuilt: the state database
    (A-ADR-029) and the areas' files. The local state (the index, the job
    logs, the processes' scratch directories and the server's logs) lies in
    ``state_home``, the caches in ``cache_home`` and the daily copies of the
    state database in ``backup_home`` (A-ADR-067). A home left ``None`` keeps
    its files in the data directory (the copies in ``<data_dir>/backup``), so
    the paths a test builds never reach the user's directories;
    ``AppPaths.default`` gives every home.

    Parameters
    ----------
    config_file : Path
        TOML settings file in the user configuration directory.
    data_dir : Path
        Archiwista's data folder: the state database and the areas.
    cache_home : Path or None, optional
        Directory of the caches (``<cache_dir>/archiwista``, Nogat DEV-18.2);
        ``None`` keeps them in ``data_dir``.
    state_home : Path or None, optional
        Directory of the local state (``<state_dir>/archiwista``, Nogat
        DEV-12.6, DEV-18.7); ``None`` keeps it in ``data_dir``.
    backup_home : Path or None, optional
        Directory of the daily copies of the state database
        (``<data_dir>/backup/archiwista`` of the deployment, Nogat DEV-18.7);
        ``None`` keeps them in ``<data_dir>/backup``.
    """

    config_file: Path
    data_dir: Path
    cache_home: Path | None = None
    state_home: Path | None = None
    backup_home: Path | None = None

    @classmethod
    def default(cls, shared: SharedSettings | None = None) -> Self:
        """Return the locations ``nogat.toml`` gives, else the per-user platform ones.

        Parameters
        ----------
        shared : SharedSettings or None, optional
            ``nogat.toml`` as read; read now when omitted. Its ``data_dir`` puts
            the data in ``<data_dir>/archiwista`` and the copies of the state
            in ``<data_dir>/backup/archiwista``, its ``cache_dir`` the caches
            in ``<cache_dir>/archiwista`` and its ``state_dir`` the local
            state in ``<state_dir>/archiwista`` (A-ADR-053, A-ADR-067); a
            file that cannot be used gives no value.

        Returns
        -------
        AppPaths
            The settings file in the user configuration directory of
            ``archiwista``; the data directory, by default the user data
            directory of ``archiwista``; the caches, the local state and the
            copies of the state by default in the user cache, state and data
            directories of ``nogat`` (Nogat DEV-18.2).
        """
        shared = SharedSettings.read() if shared is None else shared
        config_dir = platformdirs.user_config_path(APP_NAME, appauthor=False)
        data = shared.value("data_dir")
        cache = shared.value("cache_dir")
        state = shared.value("state_dir")
        deployment = (
            platformdirs.user_data_path(NOGAT_NAME)
            if data is None
            else Path(data.value)
        )
        return cls(
            config_file=config_dir / CONFIG_FILE_NAME,
            data_dir=(
                platformdirs.user_data_path(APP_NAME, appauthor=False)
                if data is None
                else deployment / APP_NAME
            ),
            cache_home=(
                platformdirs.user_cache_path(NOGAT_NAME)
                if cache is None
                else Path(cache.value)
            )
            / APP_NAME,
            state_home=(
                platformdirs.user_state_path(NOGAT_NAME)
                if state is None
                else Path(state.value)
            )
            / APP_NAME,
            backup_home=deployment / BACKUP_DIR_NAME / APP_NAME,
        )

    @property
    def local_state(self) -> Path:
        """Directory of the local state: ``state_home``, else the data directory.

        The index, the job logs, the processes' scratch directories and the
        server's logs, all rebuildable or needed by no one after a while
        (A-ADR-067).
        """
        return self.data_dir if self.state_home is None else self.state_home

    @property
    def index_file(self) -> Path:
        """Local SQLite index."""
        return self.local_state / "index.sqlite"

    @property
    def state_file(self) -> Path:
        """Local SQLite state: accounts, groups, project access (not rebuildable)."""
        return self.data_dir / "state.sqlite"

    @property
    def caches(self) -> Path:
        """Directory of the caches: ``cache_home``, else the data directory."""
        return self.data_dir if self.cache_home is None else self.cache_home

    @property
    def cache_dir(self) -> Path:
        """Local caches, one subdirectory per producer."""
        return self.caches / "cache"

    @property
    def jobs_dir(self) -> Path:
        """Background job logs."""
        return self.local_state / "jobs"

    @property
    def areas_dir(self) -> Path:
        """Local copies of uploaded area files."""
        return self.data_dir / "areas"

    @property
    def work_dir(self) -> Path:
        """Scratch directories of processes reading files, one per process."""
        return self.local_state / "work"

    @property
    def previews_dir(self) -> Path:
        """Preview cache: objects by content and their LRU accounting."""
        return self.caches / "previews"

    @property
    def logs_dir(self) -> Path:
        """The server's logs (Nogat DEV-12.6), in the local state.

        ``archiwista serve`` and its job and render processes write their
        ``nogat-log/1`` records there (``archiwista.logs``), one file per kind
        and UTC day; the server deletes each 14 days after its date.
        """
        return self.local_state / "logs"

    @property
    def backup_dir(self) -> Path:
        """The daily copies of the state database (``archiwista.state.backup``).

        ``backup_home``, else ``<data_dir>/backup``.
        """
        if self.backup_home is None:
            return self.data_dir / BACKUP_DIR_NAME
        return self.backup_home

    @property
    def own_dirs(self) -> tuple[Path, ...]:
        """Archiwista's own directories, which no project's data folder may overlap.

        The data directory, the local state, the producers' caches and the
        preview cache, each once: the local state and the caches lie apart
        from the data unless a test builds the paths (``own_folder_conflict``).
        """
        found = (self.data_dir, self.local_state, self.cache_dir, self.previews_dir)
        return tuple(dict.fromkeys(found))


def is_absolute_path(path: str) -> bool:
    """Return whether ``path`` is absolute on this computer, or a UNC path."""
    return Path(path).is_absolute() or _is_unc(path)


def _require_absolute(path: Path) -> Path:
    if not is_absolute_path(str(path)):
        raise ValueError(message("settings.path_not_absolute"))
    return path


def _require_text(value: str) -> str:
    stripped = value.strip()
    if not stripped:
        raise ValueError(message("settings.empty_text"))
    return stripped


AbsolutePath = Annotated[Path, AfterValidator(_require_absolute)]


def _is_unc(path: str) -> bool:
    return path.startswith(("\\\\", "//")) and len(path) > 2 and path[2] not in "\\/"


def _is_windows_path(path: str) -> bool:
    return _is_unc(path) or re.match(r"[A-Za-z]:[\\/]", path) is not None


@dataclass(frozen=True, slots=True)
class StoreDirectory:
    """One directory a store names: a producer's store root or its data root.

    Attributes
    ----------
    field : str
        The settings field: ``kartograf``, ``obserwator`` or ``obserwator_data``.
    producer : str
        The producer whose directory it is.
    data : bool
        Whether it is the producer's data root (A-ADR-056), not its store root.
    path : Path
        The directory.
    """

    field: str
    producer: str
    data: bool
    path: Path


class StoreConfig(BaseModel):
    r"""One configured store: a short id and its producer directories.

    Parameters
    ----------
    id : str
        Short name used in the API and interface, e.g. ``"zespol"``.
    name : str
        Human-readable store name.
    kartograf : Path or None
        Store root of Kartograf: the directory that holds ``kartograf-store.json``
        and the product directories (usually called ``data``).
    obserwator : Path or None
        Obserwator's raw root, the directory that holds ``obserwator-store.json``:
        the archives Archiwista downloads into (A-ADR-056).
    obserwator_data : Path or None
        Obserwator's data root, the directory that holds ``obserwator-data.json``:
        the series, station catalogs and analyses Obserwator builds from the
        raw root, which Archiwista only reads. At least one of the three
        directories is required; one left out is ``None``, never an empty path.
    kind : {"local", "share"}
        Detected from the file system when omitted; editable afterwards.
    path_aliases : dict[str, str]
        Local path prefix mapped to the same share's prefix on another
        computer, e.g. ``{"/mnt/nas/": "Z:\\"}``.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    id: str
    name: str
    kartograf: AbsolutePath | None = None
    obserwator: AbsolutePath | None = None
    obserwator_data: AbsolutePath | None = None
    kind: StoreKind
    path_aliases: dict[str, str] = Field(default_factory=dict)

    @model_validator(mode="before")
    @classmethod
    def _require_a_directory(cls, data: object) -> object:
        # Before the kind is looked for: a store without a directory has none.
        if isinstance(data, Mapping) and all(
            data.get(field) is None for field in STORE_DIRECTORIES
        ):
            raise ValueError(message("settings.store_needs_directory"))
        return data

    @model_validator(mode="before")
    @classmethod
    def _detect_kind(cls, data: object) -> object:
        if isinstance(data, Mapping) and data.get("kind") is None:
            for field in STORE_DIRECTORIES:
                root = data.get(field)
                if isinstance(root, str | Path):
                    return {**data, "kind": detect_store_kind(Path(root))}
        return data

    @field_validator("id")
    @classmethod
    def _check_id(cls, value: str) -> str:
        if _STORE_ID.fullmatch(value) is None:
            raise ValueError(message("settings.store_id_pattern"))
        return value

    @field_validator("name")
    @classmethod
    def _check_name(cls, value: str) -> str:
        return _require_text(value)

    @field_validator("path_aliases")
    @classmethod
    def _check_aliases(cls, value: dict[str, str]) -> dict[str, str]:
        for local, foreign in value.items():
            _require_absolute(Path(local))
            _require_text(foreign)
        return value

    def roots(self) -> dict[str, Path]:
        """Return the producers' store roots keyed by producer id.

        A store root is the directory a producer's commands write and its
        probe judges: Kartograf's store, Obserwator's raw root.
        """
        found = {"kartograf": self.kartograf, "obserwator": self.obserwator}
        return {producer: root for producer, root in found.items() if root is not None}

    def directories(self) -> tuple[StoreDirectory, ...]:
        """Return every configured directory, in the order of ``STORE_DIRECTORIES``."""
        found = {
            "kartograf": self.kartograf,
            "obserwator": self.obserwator,
            "obserwator_data": self.obserwator_data,
        }
        return tuple(
            StoreDirectory(field, *_directory_owner(field), path)
            for field in STORE_DIRECTORIES
            if (path := found[field]) is not None
        )

    def directory_paths(self) -> dict[str, Path]:
        """Return every configured directory keyed by its settings field."""
        return {directory.field: directory.path for directory in self.directories()}

    def producers(self) -> tuple[str, ...]:
        """Return the producers with a directory (store or data root) in the store."""
        return tuple(
            dict.fromkeys(directory.producer for directory in self.directories())
        )

    def producer_directories(self, producer: str) -> tuple[StoreDirectory, ...]:
        """Return a producer's directories: its store root, then its data root."""
        return tuple(
            directory
            for directory in self.directories()
            if directory.producer == producer
        )

    def directory(self, field: str) -> StoreDirectory | None:
        """Return the directory of a settings field, ``None`` when not configured.

        ``directory(directory_field(producer, path))`` is the one a path lies
        in, with its kind (a data root is probed by its own rules).
        """
        return next(
            (found for found in self.directories() if found.field == field), None
        )

    def producer_root(self, producer: str) -> Path | None:
        """Return the directory that stands for a producer in the store.

        Its store root, else its data root (A-ADR-056): a project file names
        the producer's store by one directory (A-ADR-049), which matches any
        of the producer's directories (``index.projects.match_store``).
        """
        found = self.producer_directories(producer)
        return found[0].path if found else None

    def root_of(self, producer: str, path: str | PurePath) -> Path | None:
        """Return the directory a producer's path lies in (A-ADR-056).

        Parameters
        ----------
        producer : str
            Producer id.
        path : str or PurePath
            A version, slot or file path relative to the producer's
            directories, as the index keeps it.

        Returns
        -------
        Path or None
            The data root for a path in a tree of the producer's data root
            (``sources.markers.DATA_TREES``), else its store root; ``None`` when
            that directory is not configured.
        """
        return self.directory_paths().get(directory_field(producer, path))

    def local_path(self, path: str) -> Path:
        r"""Translate a path written on another computer to this computer.

        Parameters
        ----------
        path : str
            Path as written elsewhere, e.g. ``Z:\kartograf\nmt`` in a
            project manifest; a path without a matching alias is returned
            unchanged.

        Returns
        -------
        Path
            The same location under this computer's local prefix.
        """
        for local, foreign in self.path_aliases.items():
            rest = _strip_prefix(path, foreign)
            if rest is not None:
                return Path(local).joinpath(*rest)
        return Path(path)

    def foreign_paths(self, path: Path) -> tuple[str, ...]:
        """Return a local path as written on every aliased computer.

        Parameters
        ----------
        path : Path
            Path on this computer.

        Returns
        -------
        tuple[str, ...]
            One path per alias whose local prefix contains ``path``.
        """
        return tuple(
            aliased
            for local, foreign in self.path_aliases.items()
            if (aliased := aliased_path(str(path), local, foreign)) is not None
        )


def aliased_path(path: str, prefix: str, alias: str) -> str | None:
    r"""Return ``path`` as written under ``alias`` when ``prefix`` holds it.

    The prefix is compared by path components (ignoring case for a Windows
    prefix), and what lies below it is joined to ``alias`` in the alias's own
    flavour: ``/mnt/nas/raba/a.tif`` under ``/mnt/nas/`` aliased as ``Y:\`` is
    ``Y:\raba\a.tif``. Only text: nothing is read from the disk.

    Returns
    -------
    str or None
        The aliased path; ``None`` when ``prefix`` does not hold ``path``.
    """
    rest = _strip_prefix(path, prefix)
    if rest is None:
        return None
    flavour = PureWindowsPath if _is_windows_path(alias) else PurePosixPath
    return str(flavour(alias).joinpath(*rest))


def _strip_prefix(path: str, prefix: str) -> tuple[str, ...] | None:
    """Return the components of ``path`` below ``prefix`` or ``None``."""
    windows = _is_windows_path(prefix)
    flavour = PureWindowsPath if windows else PurePosixPath
    parts = flavour(path).parts
    prefix_parts = flavour(prefix).parts
    if windows:
        parts = tuple(part.casefold() for part in parts)
        compare = tuple(part.casefold() for part in prefix_parts)
    else:
        compare = prefix_parts
    if len(parts) < len(compare) or parts[: len(compare)] != compare:
        return None
    return flavour(path).parts[len(compare) :]


class BasemapConfig(BaseModel):
    """A base map of the deployment's own, beside Nogat's catalogue (A-ADR-061).

    The table ``[[basemap_extra]]`` of the configuration file (Nogat's B11):
    the map offers it after the catalogue's entries and draws it with the
    kit's adapter, the browser asking its provider directly, never through
    the server; its origin is in the page's CSP.

    Parameters
    ----------
    id : str
        Identifier the switcher, the browser and the preferences keep:
        lower-case letters, digits, ``-`` and ``_``, at most 32 characters,
        never an id of the catalogue or ``none`` („bez podkładu”).
    name : str
        Name shown in the switcher.
    kind : {"xyz", "wms", "vector"}
        Raster tile template with ``{z}/{x}/{y}``, a WMS endpoint (drawn as
        GetMap tiles of 256 px in EPSG:3857), or the TileJSON of vector tiles
        in the OpenMapTiles schema, drawn in the kit's grey style.
    url : str
        Tile template, WMS address or TileJSON address (http or https). The
        tiles of a TileJSON must come from its origin: the page's CSP allows
        only the origin of this address, and the page refuses a TileJSON whose
        tiles lie elsewhere.
    attribution : str
        The credit the map shows for it, as the provider requires; required.
    grayscale : bool
        Draw raster tiles in grey so data outlines stay readable (the vector
        style is grey already).
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    id: str
    name: str
    kind: BasemapKind = "xyz"
    url: str
    attribution: str
    grayscale: bool = False

    @field_validator("id")
    @classmethod
    def _check_id(cls, value: str) -> str:
        if _STORE_ID.fullmatch(value) is None:
            raise ValueError(message("settings.store_id_pattern"))
        if value == NO_BASEMAP or value in catalogue_ids():
            raise ValueError(message("settings.basemap_id_taken", value=value))
        return value

    @field_validator("name", "attribution")
    @classmethod
    def _check_text(cls, value: str) -> str:
        return _require_text(value)

    @model_validator(mode="after")
    def _check_url(self) -> Self:
        if basemap_origin(self.url) is None:
            raise ValueError(message("settings.basemap_url"))
        tokens = [token in self.url for token in ("{z}", "{x}", "{y}")]
        if self.kind == "xyz" and not all(tokens):
            raise ValueError(message("settings.basemap_xyz"))
        if self.kind == "vector" and any(tokens):
            raise ValueError(message("settings.basemap_vector"))
        return self

    def entry(self) -> dict[str, Any]:
        """Return the base map as the page gets it, in the catalogue's shape.

        Returns
        -------
        dict
            ``label`` its name, ``kind`` ``vector`` or ``raster`` (a WMS made a
            tile template), ``url``, ``origin``, no zooms or bounds of its own,
            ``grey`` its ``grayscale``, ``default`` false, ``credit`` its
            attribution as given and no ``blocks`` (no regulamin block names
            it).
        """
        return {
            "id": self.id,
            "label": self.name,
            "kind": "vector" if self.kind == "vector" else "raster",
            "url": wms_template(self.url) if self.kind == "wms" else self.url,
            "origin": basemap_origin(self.url),
            "minzoom": None,
            "maxzoom": None,
            "bounds": None,
            "grey": self.grayscale,
            "default": False,
            "credit": {"text": self.attribution, "links": []},
            "blocks": None,
        }


def _check_mirror(entry_id: str, address: str) -> None:
    """Refuse a copy of a catalogue entry that the page could not draw as it."""
    entry = catalogue_entry(entry_id)
    if entry is None:
        known = ", ".join(catalogue_ids())
        raise ValueError(
            message("settings.unknown_basemap", value=entry_id, known=known)
        )
    tokens = [token in address for token in ("{z}", "{x}", "{y}")]
    if basemap_origin(address) is None:
        detail = message("settings.basemap_url")
    elif entry["kind"] == "vector" and any(tokens):
        detail = message("settings.basemap_vector")
    elif entry["kind"] == "raster" and not (all(tokens) or WMS_BOX in address):
        detail = message("settings.basemap_xyz")
    else:
        return
    raise ValueError(message("settings.basemap_mirror", value=entry_id, detail=detail))


def _check_catalogue_id(value: str) -> str:
    """Return an id of Nogat's catalogue of base maps, or refuse it."""
    if value not in catalogue_ids():
        known = ", ".join(catalogue_ids())
        raise ValueError(message("settings.unknown_basemap", value=value, known=known))
    return value


def _normalize_origin(value: str) -> str:
    """Return a team's origin lower-case and without the port 443, or refuse it.

    An origin is ``https://``, a host name or an IP address, and an optional
    port: nothing else, so that it compares with a browser's ``Origin``.
    """
    text = value.lower()
    parts = urlsplit(text)
    try:
        port = parts.port
    except ValueError:
        port = 0
    host = parts.hostname or ""
    bracketed = f"[{host}]" if ":" in host else host
    given = f"https://{bracketed}" + ("" if port is None else f":{port}")
    if text != given or port == 0 or not _valid_host(host):
        raise ValueError(message("settings.team_origin"))
    if port == HTTPS_PORT:
        return f"https://{bracketed}"
    return given


def _valid_host(host: str) -> bool:
    try:
        ipaddress.ip_address(host)
    except ValueError:
        return _HOST_NAME.fullmatch(host) is not None and not host.isdigit()
    return True


def _check_proxy(value: str) -> str:
    """Return a trusted proxy (an address or a small network), or refuse it."""
    text = value.strip()
    try:
        network = ipaddress.ip_network(text, strict=False)
    except ValueError:
        network = None
    if network is None or network.num_addresses > MAX_PROXY_ADDRESSES:
        raise ValueError(message("settings.team_proxy", limit=MAX_PROXY_ADDRESSES))
    return text


def _reserved_header(name: str) -> bool:
    """Return whether a proxy may not name the person in the header ``name``."""
    lowered = name.lower()
    return lowered in _RESERVED_HEADERS or lowered.startswith(_RESERVED_HEADER_PREFIXES)


class TeamSettings(BaseModel):
    """Team mode: the table ``[team]`` of the configuration file (ADR-046).

    The server reads it when it starts; the API neither shows nor changes
    it, so no session can widen the server's exposure.

    Parameters
    ----------
    enabled : bool
        Team mode: people sign in, every request comes over TLS, and the
        server may listen beyond ``127.0.0.1``.
    origin : str or None
        The address people open: ``https``, a host and an optional port,
        nothing else; kept lower-case and without the port 443. Required
        when ``enabled``.
    tls_cert, tls_key : Path or None
        TLS in the server: the certificate chain and its unencrypted private
        key (PEM files); both or neither.
    trusted_proxies : tuple[str, ...]
        Reverse proxies whose ``X-Forwarded-For``, ``X-Forwarded-Proto`` and
        ``proxy_user_header`` are believed: addresses, or networks of at most
        256 addresses (IPv4 ``/24``, IPv6 ``/120``).
    proxy_user_header : str or None
        Header in which a trusted proxy names the person (an HTTP token, not
        ``Host``, ``Cookie``, ``Authorization``, ``Origin``, an
        ``X-Forwarded-*`` or ``X-Archiwista-*`` name); needs
        ``trusted_proxies``.
    proxy_autocreate : bool
        Create a missing account, without roles, when the proxy names it;
        needs ``proxy_user_header``.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    enabled: bool = False
    origin: str | None = Field(default=None, validate_default=True)
    tls_cert: AbsolutePath | None = None
    tls_key: AbsolutePath | None = Field(default=None, validate_default=True)
    trusted_proxies: tuple[Annotated[str, AfterValidator(_check_proxy)], ...] = ()
    proxy_user_header: str | None = Field(default=None, validate_default=True)
    proxy_autocreate: bool = Field(default=False, validate_default=True)

    # A check of two fields runs on the second one, so that the problem names
    # it (``team.<name>``); it is skipped when the first one is itself invalid.

    @field_validator("origin")
    @classmethod
    def _check_origin(cls, value: str | None, info: ValidationInfo) -> str | None:
        if value is not None:
            return _normalize_origin(value)
        if info.data.get("enabled"):
            raise ValueError(message("settings.team_origin"))
        return None

    @field_validator("tls_key")
    @classmethod
    def _check_tls_pair(cls, value: Path | None, info: ValidationInfo) -> Path | None:
        if "tls_cert" in info.data and (value is None) != (
            info.data["tls_cert"] is None
        ):
            raise ValueError(message("settings.team_tls_pair"))
        return value

    @field_validator("proxy_user_header")
    @classmethod
    def _check_proxy_header(cls, value: str | None, info: ValidationInfo) -> str | None:
        if value is None:
            return None
        without_proxies = (
            "trusted_proxies" in info.data and not info.data["trusted_proxies"]
        )
        if (
            _HTTP_TOKEN.fullmatch(value) is None
            or _reserved_header(value)
            or without_proxies
        ):
            raise ValueError(message("settings.team_proxy_header"))
        return value

    @field_validator("proxy_autocreate")
    @classmethod
    def _check_autocreate(cls, value: bool, info: ValidationInfo) -> bool:
        if (
            value
            and "proxy_user_header" in info.data
            and info.data["proxy_user_header"] is None
        ):
            raise ValueError(message("settings.team_proxy_autocreate"))
        return value

    def trusted_networks(self) -> tuple[IPNetwork, ...]:
        """Return the trusted proxies as networks (an address is a ``/32``)."""
        return tuple(
            ipaddress.ip_network(value, strict=False) for value in self.trusted_proxies
        )


class DemoSettings(BaseModel):
    """The demo mode: the table ``[demo]`` of the configuration file (A-ADR-073).

    The server reads it when it starts; the API neither shows nor changes it.

    Parameters
    ----------
    enabled : bool
        Demo mode: anyone who reaches the server sees one closed set of one
        project, read only, and nothing else.
    project : str or None
        The project's key (``project`` of ``GET /projects`` and of the command
        line). Required when ``enabled``.
    set : str or None
        The name of its closed set. Required when ``enabled``.
    notice : Path or None
        The text file whose notice every visit opens with (A-ADR-074): the
        deployment's own, as Archiwista holds no text of one. Required when
        ``enabled``.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    enabled: bool = False
    project: str | None = Field(default=None, validate_default=True)
    set: str | None = Field(default=None, validate_default=True)
    notice: AbsolutePath | None = Field(default=None, validate_default=True)

    @field_validator("project", "set", "notice")
    @classmethod
    def _check_named[T: (str | None, Path | None)](
        cls, value: T, info: ValidationInfo
    ) -> T:
        if info.data.get("enabled") and not (value and str(value).strip()):
            raise ValueError(message("demo.value_required"))
        return value


# A producer id of a schedule entry: the ids of the plugins (``GET /sources``).
_PRODUCER_ID = re.compile(r"[a-z][a-z0-9_-]{0,31}")


class ScheduleEntry(BaseModel):
    """One scheduled run of a producer's command: a table ``[[schedule]]`` (A-ADR-065).

    The run is a ``download`` job of the ``scheduler`` with the one call
    ``command`` with ``options`` in the configured store ``store``; the
    scheduler starts it at each elapse of ``when`` (``archiwista.jobs.downloads``).

    Parameters
    ----------
    id : str
        Short unique id, like a store's (``[a-z0-9][a-z0-9_-]{0,31}``).
    name : str
        What the run is for people, e.g. "IMGW-PIB: zbiory nocne".
    producer : str
        The producer whose command it runs (``obserwator``, ``kartograf``).
    command : str
        A command of the producer's catalog, e.g. ``store sync``.
    options : dict[str, Any]
        The call's options in the JSON form of the catalog, as the producer
        normalizes them (its ``commands format`` writes its line from them);
        never the store root, which the store gives.
    store : str or None
        Id of the configured store the run writes; ``None``: the first store
        with a directory of the producer.
    when : str
        When it runs: systemd's ``OnCalendar`` syntax with a named zone,
        e.g. ``*-*-* 00:30:00 UTC`` or ``Sat 07:00 Europe/Warsaw``.
    after : str or None
        The id of an entry whose run of the day must end first: the run
        waits while one of that entry is queued or running.
    catch_up : bool
        Run once at the server's start when an elapse was missed since the
        entry's last run, as systemd's ``Persistent=true``.
    enabled : bool
        ``False``: the entry is kept but not run (paused).
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    id: str
    name: str
    producer: str
    command: str
    options: dict[str, Any] = Field(default_factory=dict)
    store: str | None = None
    when: str
    after: str | None = None
    catch_up: bool = False
    enabled: bool = True

    @field_validator("id", "after", "store")
    @classmethod
    def _check_id(cls, value: str | None) -> str | None:
        if value is not None and _STORE_ID.fullmatch(value) is None:
            raise ValueError(message("settings.store_id_pattern"))
        return value

    @field_validator("name", "command")
    @classmethod
    def _check_text(cls, value: str) -> str:
        return _require_text(value)

    @field_validator("producer")
    @classmethod
    def _check_producer(cls, value: str) -> str:
        if _PRODUCER_ID.fullmatch(value) is None:
            raise ValueError(message("schedule.producer_pattern"))
        return value

    @field_validator("options")
    @classmethod
    def _check_options(cls, value: dict[str, Any]) -> dict[str, Any]:
        for name, option in value.items():
            if not _json_value(option):
                raise ValueError(message("schedule.option_value", option=name))
        return value

    @field_validator("when")
    @classmethod
    def _check_when(cls, value: str) -> str:
        try:
            parse_calendar(value)
        except CalendarError as error:
            raise ValueError(_validator_text(error)) from error
        return " ".join(value.split())

    @model_validator(mode="after")
    def _not_after_itself(self) -> Self:
        if self.after == self.id:
            raise ValueError(message("schedule.after_itself", entry=self.id))
        return self

    def call_options(self) -> dict[str, Any]:
        """Return a copy of the options, for a call of the command."""
        copied: dict[str, Any] = json.loads(json.dumps(self.options))
        return copied


def _json_value(value: object) -> bool:
    """Whether a value is one TOML and JSON both hold: no null, no dates."""
    if isinstance(value, bool | int | float | str):
        return True
    if isinstance(value, list):
        return all(_json_value(item) for item in value)
    if isinstance(value, dict):
        return all(
            isinstance(key, str) and _json_value(item) for key, item in value.items()
        )
    return False


def schedule_links_problem(entries: Sequence[ScheduleEntry]) -> str | None:
    """Return why entries cannot stand together, ``None`` when they can.

    Their ids are unique, each ``after`` names another entry, and no entry
    waits for itself through others (a circle of ``after``).

    Parameters
    ----------
    entries : Sequence[ScheduleEntry]
        The entries of a schedule, in its order.

    Returns
    -------
    str or None
        A catalog message of the first problem found.
    """
    known: dict[str, ScheduleEntry] = {}
    for entry in entries:
        if entry.id in known:
            return message("schedule.duplicate_id", value=entry.id)
        known[entry.id] = entry
    for entry in entries:
        if entry.after is not None and entry.after not in known:
            return message("schedule.after_unknown", entry=entry.id, after=entry.after)
    for entry in entries:
        chain = [entry.id]
        current = entry
        while current.after is not None:
            current = known[current.after]
            if current.id == entry.id:
                return message("schedule.after_circle", entries=" → ".join(chain))
            if current.id in chain:
                break
            chain.append(current.id)
    return None


def parse_schedule_entry(data: Mapping[str, object]) -> ScheduleEntry:
    """Validate one schedule entry, describing the problems as ``parse_settings`` does.

    Parameters
    ----------
    data : Mapping[str, object]
        The fields of a table ``[[schedule]]``, from TOML or JSON.

    Returns
    -------
    ScheduleEntry
        The entry, its ``when`` with its spaces collapsed.

    Raises
    ------
    SettingsValidationError
        A field is missing, unknown or invalid; each problem names its field.
    """
    try:
        return ScheduleEntry.model_validate(data)
    except ValidationError as error:
        raise SettingsValidationError(
            [_problem_from_pydantic(item) for item in error.errors()]
        ) from error


class ScheduleAlert(BaseModel):
    """The command a scheduled run that went wrong runs: ``[schedule_alert]``.

    Parameters
    ----------
    command : str
        A command line, split like a POSIX shell's words (``shlex``) and run
        without a shell; it gets the job's summary as JSON on its standard
        input when a run of the scheduler ends ``failed``, or ``partial`` after
        a run of the same entry that ended ``partial`` too.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    command: str

    @field_validator("command")
    @classmethod
    def _check_command(cls, value: str) -> str:
        try:
            words = shlex.split(value)
        except ValueError as error:
            raise ValueError(
                message("schedule.alert_command_invalid", detail=str(error))
            ) from error
        if not words:
            raise ValueError(message("settings.empty_text"))
        return value

    def argv(self) -> list[str]:
        """Return the command's words, the program first."""
        return shlex.split(self.command)


class PathOrigin(BaseModel):
    """Where a directory Archiwista takes from ``nogat.toml`` was found (ADR-066).

    Parameters
    ----------
    source : {"default", "env", "dotenv", "file"}
        The layer of the settings that gave it: the producer's own default
        (``<data_dir>/<name>``), an environment variable, the same variable in
        a ``.env`` file (Obserwator) or ``nogat.toml``.
    name : str or None
        The variable or the key that gave it (``KARTOGRAF_ROOT``,
        ``[nogat] data_dir``); ``None`` for the producer's default.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    source: DefaultRootSource
    name: str | None = None


class DerivedPaths(BaseModel):
    """The default store and project directory Archiwista takes from ``nogat.toml``.

    Derived from the producers' default roots and ``data_dir`` each time the
    settings are read (``derive_paths``) and never written to ``config.toml``
    (ADR-066, Nogat DEV-18.7). The settings in effect carry it, so a job's
    process takes a project's store written without ``root`` as the server
    does.

    Parameters
    ----------
    store : StoreConfig or None
        The default store, ``DEFAULT_STORE_ID``: each producer's default root
        that exists with its marker, as the producer resolves it; the first of
        the stores in effect. ``None`` when there is none, or the file names
        stores of its own without ``default_store = true``.
    origins : dict[str, PathOrigin]
        Where each directory of ``store`` came from, by its settings field.
    project_dir : Path or None
        ``<data_dir>/projects`` of ``nogat.toml`` when that directory exists
        and the file does not name it: the first project directory in effect.
    data_dir : str or None
        The key of ``nogat.toml`` that gave the data directory of
        ``project_dir``, e.g. ``[nogat] data_dir``.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    store: StoreConfig | None = None
    origins: dict[str, PathOrigin] = Field(default_factory=dict)
    project_dir: AbsolutePath | None = None
    data_dir: str | None = None


class AppSettings(BaseModel):
    """All user settings stored in the TOML configuration file.

    Parameters
    ----------
    port : int
        Server port (on 127.0.0.1 in local mode).
    offline : bool
        Disable every external request made by the browser.
    scan_threads : int
        Threads reading the segments of a store on a share: they hide its
        I/O latency, not CPU. A local store is read by one thread.
    scan_interval_local_min, scan_interval_share_min : int
        Incremental scan interval for local stores and network shares.
    full_scan_interval_h : int
        Hours between two scheduled full control scans of a store:
        incremental scans do not list known version directories again, so
        only a full scan notices a file deleted or added inside one.
    project_dirs : tuple[Path, ...]
        Directories searched for producer project manifests; in the settings
        in effect ``derived.project_dir`` first, when there is one.
    stores : tuple[StoreConfig, ...]
        Configured stores with unique ids; in the settings in effect the
        default store ``derived.store`` first, when there is one.
    default_store : bool or None
        Whether the default store of ``nogat.toml`` (``derived.store``) is in
        effect beside the stores of the file (ADR-066): left out, only when
        the file names none, so a ``[[stores]]`` written by hand keeps working
        as before; ``True`` beside them (``SettingsService`` writes it when a
        store is added by hand while the default store is in effect);
        ``False`` never.
    derived : DerivedPaths
        What ``nogat.toml`` gives, already among ``stores`` and
        ``project_dirs``: never a key of the file (``ConfigStore.load``
        refuses it, ``dump_settings`` leaves it and its values out).
    basemaps : tuple[str, ...]
        The ids of the entries of Nogat's catalogue of base maps the map
        offers (``openfreemap``, ``gugik-osm``, ``gugik-ortho``), kept in the
        catalogue's order whatever the order given; every entry by default,
        ``()`` none (A-ADR-061).
    basemap_mirrors : dict[str, str]
        A deployment's copy of a catalogue entry: its id to the http(s)
        address of the copy (a TileJSON of a vector entry, a tile template of
        a raster one), which takes the entry's ``url`` and ``origin`` and keeps
        its label, style and credit; a copy of an entry not allowed is unused.
    basemap_extra : tuple[BasemapConfig, ...]
        The deployment's own base maps, offered after the catalogue's, with
        unique ids.
    store_write_for_all : bool
        Give everyone the store write permission, not only people with the
        ``store_writer`` role (A-ADR-029; checked from v0.3).
    default_project_visibility : {"public", "private"}
        Visibility of a project without its own access entry: everyone, or
        administrators only.
    preview_cache_limit_gb : int
        Size limit of the preview cache in GB (1024**3 bytes); past it the
        least recently used previews go (SPEC 5.7).
    preview_warm_after_scan : bool
        After a scan that indexed new versions of a store, the scheduler
        prepares the first look at them in a ``preview_warm`` job (SPEC 5.7,
        ADR-041); off by default.
    own_data_dirs : dict[str, str]
        Data folder of a project by the project directory after ``realpath``
        (its access key): absolute directories, set by the project's owner
        (inside its directory) or an administrator. Without an entry a
        project's folder is ``<project directory>/dane``.
    network_jobs_per_person : int
        Network jobs one person (with their agents) runs at once; further
        ones wait (ADR-047).
    action_log_retention_days : int
        Days the action log keeps an entry (ADR-047).
    team : TeamSettings
        Team mode, the table ``[team]``: read when the server starts, never
        shown or changed by the API (ADR-046).
    demo : DemoSettings
        The demo mode, the table ``[demo]``: read when the server starts, never
        shown or changed by the API (A-ADR-073).
    schedule : tuple[ScheduleEntry, ...]
        The scheduled runs of producers' commands, the tables ``[[schedule]]``
        with unique ids, each ``after`` naming another entry and no circle of
        them (A-ADR-065); ``PUT /settings`` keeps them, ``/schedule`` and
        ``archiwista schedule reload`` change them.
    schedule_alert : ScheduleAlert or None
        The table ``[schedule_alert]``: the command a scheduled run that went
        wrong runs; ``None``: no alert.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    port: int = Field(default=DEFAULT_PORT, ge=1024, le=65535)
    offline: bool = False
    scan_threads: int = Field(default=DEFAULT_SCAN_THREADS, ge=1, le=64)
    scan_interval_local_min: int = Field(
        default=DEFAULT_SCAN_INTERVAL_LOCAL_MIN, ge=1, le=1440
    )
    scan_interval_share_min: int = Field(
        default=DEFAULT_SCAN_INTERVAL_SHARE_MIN, ge=1, le=1440
    )
    full_scan_interval_h: int = Field(
        default=DEFAULT_FULL_SCAN_INTERVAL_H, ge=1, le=720
    )
    project_dirs: tuple[AbsolutePath, ...] = ()
    stores: tuple[StoreConfig, ...] = ()
    default_store: bool | None = None
    derived: DerivedPaths = Field(default_factory=DerivedPaths)
    basemaps: tuple[Annotated[str, AfterValidator(_check_catalogue_id)], ...] = Field(
        default_factory=catalogue_ids
    )
    basemap_mirrors: dict[str, str] = Field(default_factory=dict)
    basemap_extra: tuple[BasemapConfig, ...] = ()
    store_write_for_all: bool = False
    default_project_visibility: DefaultProjectVisibility = "public"
    preview_cache_limit_gb: int = Field(
        default=DEFAULT_PREVIEW_CACHE_LIMIT_GB, ge=1, le=10_000
    )
    preview_warm_after_scan: bool = False
    own_data_dirs: dict[str, str] = Field(default_factory=dict)
    network_jobs_per_person: int = Field(
        default=DEFAULT_NETWORK_JOBS_PER_PERSON, ge=1, le=10
    )
    action_log_retention_days: int = Field(
        default=DEFAULT_ACTION_LOG_RETENTION_DAYS, ge=30, le=3650
    )
    team: TeamSettings = Field(default_factory=TeamSettings)
    demo: DemoSettings = Field(default_factory=DemoSettings)
    schedule: tuple[ScheduleEntry, ...] = ()
    schedule_alert: ScheduleAlert | None = None

    @field_validator("default_project_visibility", mode="before")
    @classmethod
    def _check_default_visibility(cls, value: object) -> object:
        if value not in DEFAULT_PROJECT_VISIBILITIES:
            raise ValueError(message("settings.default_visibility"))
        return value

    @field_validator("stores")
    @classmethod
    def _check_store_ids(
        cls, value: tuple[StoreConfig, ...]
    ) -> tuple[StoreConfig, ...]:
        _require_unique([store.id for store in value], "settings.duplicate_store")
        return value

    @field_validator("schedule")
    @classmethod
    def _check_schedule(
        cls, value: tuple[ScheduleEntry, ...]
    ) -> tuple[ScheduleEntry, ...]:
        problem = schedule_links_problem(value)
        if problem is not None:
            raise ValueError(problem)
        return value

    @field_validator("basemaps")
    @classmethod
    def _in_catalogue_order(cls, value: tuple[str, ...]) -> tuple[str, ...]:
        return tuple(entry for entry in catalogue_ids() if entry in value)

    @field_validator("basemap_mirrors")
    @classmethod
    def _check_mirrors(cls, value: dict[str, str]) -> dict[str, str]:
        for entry, address in value.items():
            _check_mirror(entry, address)
        return value

    @field_validator("basemap_extra")
    @classmethod
    def _check_basemap_ids(
        cls, value: tuple[BasemapConfig, ...]
    ) -> tuple[BasemapConfig, ...]:
        _require_unique([basemap.id for basemap in value], "settings.duplicate_basemap")
        return value

    @field_validator("own_data_dirs")
    @classmethod
    def _check_own_data_dirs(cls, value: dict[str, str]) -> dict[str, str]:
        for project, folder in value.items():
            _require_absolute(Path(project))
            _require_absolute(Path(folder))
        return value

    def store(self, store_id: str) -> StoreConfig | None:
        """Return the store with ``store_id`` or ``None``."""
        return next((store for store in self.stores if store.id == store_id), None)

    def scan_interval_s(self, kind: StoreKind) -> int:
        """Return the incremental scan interval in seconds for a store kind."""
        minutes = (
            self.scan_interval_share_min
            if kind == "share"
            else self.scan_interval_local_min
        )
        return minutes * 60

    @property
    def preview_cache_limit_bytes(self) -> int:
        """Return the preview cache limit in bytes."""
        return self.preview_cache_limit_gb * 1024**3

    def own_data_dir(
        self, project: str, layout: Layout
    ) -> tuple[Path, OwnFolderSource]:
        """Return a project's data folder and where it comes from.

        Parameters
        ----------
        project : str
            The project directory after ``realpath`` (``access_key``).
        layout : {"en", "pl"}
            The names of the project's folders (``archiwista.project_layout``).

        Returns
        -------
        tuple[Path, {"default", "setting"}]
            The folder of ``own_data_dirs``, or the project's default one:
            ``data/`` (``dane/`` in 0.5.0's names), else the other name's
            when only that exists (``project_layout.default_data_dir``).
        """
        folder = self.own_data_dirs.get(project)
        if folder is not None:
            return Path(folder), "setting"
        return default_data_dir(Path(project), layout), "default"

    def allowed_basemaps(self) -> tuple[dict[str, Any], ...]:
        """Return the catalogue's entries ``basemaps`` allows, in its order.

        Returns
        -------
        tuple of dict
            Each in the catalogue's shape, a copy of ``basemap_mirrors`` in
            its provider's place (``url`` and ``origin``); whether the
            server is offline or not.
        """
        found: list[dict[str, Any]] = []
        for entry in catalogue():
            if entry["id"] not in self.basemaps:
                continue
            mirror = self.basemap_mirrors.get(entry["id"])
            if mirror is None:
                found.append(entry)
            else:
                found.append({**entry, "url": mirror, "origin": basemap_origin(mirror)})
        return tuple(found)

    def basemap_ids(self) -> tuple[str, ...]:
        """Return the ids a person may choose: the allowed entries', then the own.

        A preference ``basemap`` names one of them (``PUT /preferences``),
        whether the server is offline or not.
        """
        return (*self.basemaps, *(basemap.id for basemap in self.basemap_extra))

    def basemap_entries(self) -> tuple[dict[str, Any], ...]:
        """Return the base maps the map offers, in the catalogue's shape.

        Returns
        -------
        tuple of dict
            The allowed entries (``allowed_basemaps``), then the own base
            maps (``BasemapConfig.entry``); none in offline mode, which asks
            nothing outside Archiwista.
        """
        if self.offline:
            return ()
        own = (basemap.entry() for basemap in self.basemap_extra)
        return (*self.allowed_basemaps(), *own)

    def basemap_origins(self) -> tuple[str, ...]:
        """Return the origins the page asks for its base maps, each once (the CSP's)."""
        return tuple(
            dict.fromkeys(str(entry["origin"]) for entry in self.basemap_entries())
        )


def _require_unique(values: Sequence[str], key: str) -> None:
    seen: set[str] = set()
    for value in values:
        if value in seen:
            raise ValueError(message(key, value=value))
        seen.add(value)


def detect_store_kind(path: Path, *, mountinfo: Path = MOUNTINFO_PATH) -> StoreKind:
    """Detect whether a store directory is on a network share.

    Parameters
    ----------
    path : Path
        Store directory; it does not need to exist.
    mountinfo : Path, optional
        Linux mount table, replaceable in tests.

    Returns
    -------
    {"local", "share"}
        ``"share"`` for UNC paths, Windows network drives, and CIFS, SMB 3,
        or NFS mounts; otherwise ``"local"``.
    """
    if _is_unc(str(path)):
        return "share"
    if sys.platform == "win32":
        return "share" if _is_windows_network_drive(path) else "local"
    mount = mount_of(path, mountinfo=mountinfo)
    if mount is not None and mount.filesystem in SHARE_FILESYSTEMS:
        return "share"
    return "local"


@dataclass(frozen=True, slots=True)
class Mount:
    """A mount of the Linux mount table: its point, file system and options.

    Parameters
    ----------
    point : Path
        Where it is mounted.
    filesystem : str
        The type of its file system, e.g. ``ext4`` or ``cifs``.
    options : frozenset of str
        The mount's own options and those of its file system, e.g. ``posix``
        of an SMB 3 mount with the POSIX extensions.
    """

    point: Path
    filesystem: str
    options: frozenset[str]


def mount_of(path: Path, *, mountinfo: Path = MOUNTINFO_PATH) -> Mount | None:
    """Return the mount that holds ``path``: the longest mount point above it.

    Of two mounts on one point (autofs, then the share it mounts) the later
    one, on top, holds the files.

    Parameters
    ----------
    path : Path
        Any path; it does not need to exist (its real path as far as it does).
    mountinfo : Path, optional
        Linux mount table (``/proc/self/mountinfo``), replaceable in tests.

    Returns
    -------
    Mount or None
        ``None`` when the table cannot be read or names no mount above it.
    """
    try:
        lines = mountinfo.read_text(encoding="utf-8").splitlines()
    except OSError:
        return None
    target = Path(os.path.realpath(path))
    best: Mount | None = None
    for line in lines:
        fields, separator, rest = line.partition(" - ")
        parts = fields.split(" ")
        described = rest.split(" ")
        if not separator or len(parts) < 6 or not rest:
            continue
        point = Path(_unescape_mount(parts[4]))
        if not target.is_relative_to(point):
            continue
        if best is None or len(point.parts) >= len(best.point.parts):
            own = parts[5].split(",")
            system = described[2].split(",") if len(described) > 2 else []
            best = Mount(point, described[0], frozenset(own + system))
    return best


def _unescape_mount(value: str) -> str:
    return re.sub(r"\\([0-7]{3})", lambda match: chr(int(match[1], 8)), value)


def _is_windows_network_drive(path: Path) -> bool:  # pragma: no cover - Windows
    if sys.platform != "win32":
        return False
    import ctypes

    drive_remote = 4
    anchor = PureWindowsPath(path).anchor
    return bool(anchor) and ctypes.windll.kernel32.GetDriveTypeW(anchor) == drive_remote


@dataclass(frozen=True, slots=True)
class SettingsProblem:
    """One reason the settings cannot be used.

    Parameters
    ----------
    code : str
        Stable machine code, e.g. ``"root_missing"`` or ``"root_nested"``.
    field : str
        Settings location, e.g. ``"stores[0].kartograf"``.
    message : str
        Description for the user, a catalog message.
    reason : str or None, optional
        Machine code of the cause a producer gave for a directory it refuses
        (``SourceState.reason``, e.g. ``"no_marker"``).
    hint : str or None, optional
        One line telling how to fix it, a catalog message, when it is known.
    """

    code: str
    field: str
    message: str
    reason: str | None = None
    hint: str | None = None


class SettingsValidationError(ArchiwistaError):
    """Settings are malformed or point at unusable directories.

    A ``validation_error`` with the reason ``invalid_settings``; the problems
    are ``details["problems"]``: ``code``, ``field`` and ``message`` of each,
    and its ``reason`` and ``hint`` when it has them.
    """

    default_code = "validation_error"
    default_reason = "invalid_settings"

    def __init__(self, problems: Sequence[SettingsProblem]) -> None:
        self.problems = tuple(problems)
        super().__init__(
            join([problem.message for problem in self.problems]),
            details={"problems": [_problem_details(item) for item in self.problems]},
        )


def _problem_details(problem: SettingsProblem) -> dict[str, object]:
    """Return a problem as the JSON of ``details["problems"]``."""
    details: dict[str, object] = {
        "code": problem.code,
        "field": problem.field,
        "message": problem.message,
    }
    if problem.reason is not None:
        details["reason"] = problem.reason
    if problem.hint is not None:
        details["hint"] = problem.hint
    return details


_PYDANTIC_KEYS = {
    "missing": "settings.missing",
    "extra_forbidden": "settings.unknown_key",
    "int_type": "settings.not_integer",
    "int_parsing": "settings.not_integer",
    "int_from_float": "settings.not_integer",
    "bool_type": "settings.not_boolean",
    "bool_parsing": "settings.not_boolean",
    "string_type": "settings.not_text",
    "tuple_type": "settings.not_list",
    "list_type": "settings.not_list",
}


def parse_settings(data: Mapping[str, object]) -> AppSettings:
    """Validate raw settings data, describing the problems in catalog messages.

    A ``basemaps`` an earlier Archiwista wrote, a list of tables, is
    translated first (``basemaps.translate_legacy``): into the ids of Nogat's
    catalogue and own base maps in ``basemap_extra`` (A-ADR-061).

    Parameters
    ----------
    data : Mapping[str, object]
        Parsed TOML or JSON settings.

    Returns
    -------
    AppSettings
        Validated settings; omitted store kinds are detected.

    Raises
    ------
    SettingsValidationError
        If any value is missing, unknown, or out of range.
    """
    try:
        return AppSettings.model_validate(translate_legacy(data))
    except ValidationError as error:
        raise SettingsValidationError(
            [_problem_from_pydantic(item) for item in error.errors()]
        ) from error


def _problem_from_pydantic(item: Mapping[str, object]) -> SettingsProblem:
    loc = item.get("loc", ())
    field = _format_location(loc if isinstance(loc, tuple) else ())
    kind = str(item.get("type", ""))
    context = item.get("ctx")
    ctx = context if isinstance(context, Mapping) else {}
    if kind == "value_error":
        detail = _validator_text(ctx.get("error", message("settings.bad_value")))
    elif kind in ("greater_than_equal", "greater_than"):
        limit = ctx.get("ge", ctx.get("gt"))
        detail = message("settings.too_small", limit=limit)
    elif kind in ("less_than_equal", "less_than"):
        limit = ctx.get("le", ctx.get("lt"))
        detail = message("settings.too_large", limit=limit)
    else:
        detail = message(_PYDANTIC_KEYS.get(kind, "settings.bad_value"))
    return SettingsProblem(
        code="invalid_value",
        field=field,
        message=message("settings.invalid_value", field=field, detail=detail),
    )


def _validator_text(error: object) -> str:
    """Return what a validator said: its catalog message, else the error's text."""
    first = error.args[0] if isinstance(error, BaseException) and error.args else None
    return first if isinstance(first, str) else str(error)


def _format_location(loc: tuple[object, ...]) -> str:
    text = ""
    for part in loc:
        if isinstance(part, int):
            text += f"[{part}]"
        else:
            text += f".{part}" if text else str(part)
    return text


def validate_settings(
    settings: AppSettings,
    registry: SourceRegistryView,
    *,
    previous: AppSettings | None = None,
) -> tuple[SettingsProblem, ...]:
    """Check that settings point at usable, non-nested producer directories.

    Parameters
    ----------
    settings : AppSettings
        Candidate settings.
    registry : SourceRegistryView
        Producer plugins; each new or moved store directory is probed for
        a supported producer version and schema, a data root as one
        (A-ADR-056).
    previous : AppSettings, optional
        Settings in effect; directories unchanged since then are neither
        probed nor searched for store markers, so a disconnected share does
        not block unrelated edits.

    Returns
    -------
    tuple[SettingsProblem, ...]
        Empty when the settings can be saved.
    """
    old_roots = {
        (store.id, directory.field): directory.path
        for store in (previous.stores if previous else ())
        for directory in store.directories()
    }
    old_project_dirs = set(previous.project_dirs) if previous else set()
    problems: list[SettingsProblem] = []
    labelled: list[tuple[str, Path]] = []
    unchanged: set[str] = set()
    for index, store in enumerate(settings.stores):
        for directory in store.directories():
            field = f"stores[{index}].{directory.field}"
            labelled.append((field, directory.path))
            if old_roots.get((store.id, directory.field)) == directory.path:
                unchanged.add(field)
                continue
            root_problems = check_store_root(store, directory, field)
            problems.extend(
                root_problems or _probe_root(store, directory, field, registry)
            )
    problems.extend(check_nesting(labelled, skip_markers=unchanged))
    for index, path in enumerate(settings.project_dirs):
        if path not in old_project_dirs:
            problems.extend(check_project_dir(path, f"project_dirs[{index}]"))
    problems.extend(check_own_data_dirs(settings, previous=previous))
    return tuple(problems)


def check_own_data_dirs(
    settings: AppSettings, *, previous: AppSettings | None = None
) -> tuple[SettingsProblem, ...]:
    """Check the data folders of ``own_data_dirs`` (SPEC 4.7.1).

    A new or changed folder must be an existing, readable directory. Every
    folder must lie outside the stores' producer directories and apart from
    the other folders of the settings (``own_folder_conflict``). The
    folders of projects without an entry and Archiwista's data directory
    are not known here: the service setting a folder and every scan check
    them too.

    Parameters
    ----------
    settings : AppSettings
        Candidate settings.
    previous : AppSettings or None, optional
        Settings in effect; their folders are not checked on the disk again.

    Returns
    -------
    tuple[SettingsProblem, ...]
        At most one problem per folder.
    """
    old = previous.own_data_dirs if previous is not None else {}
    stores = [
        directory.path for store in settings.stores for directory in store.directories()
    ]
    problems: list[SettingsProblem] = []
    for project, folder in settings.own_data_dirs.items():
        field = f"own_data_dirs.{project}"
        if old.get(project) != folder:
            problem = _directory_problem(Path(folder))
            if problem is not None:
                text = message(f"own.data_dir_{problem}", project=project, path=folder)
                code = f"own_data_dir_{problem}"
                problems.append(SettingsProblem(code, field, text))
                continue
        others = [
            Path(other)
            for key, other in settings.own_data_dirs.items()
            if key != project
        ]
        conflict = own_folder_conflict(
            Path(folder), stores=stores, app_data=(), others=others
        )
        if conflict is not None:
            reason, directory = conflict
            text = message(
                f"own.data_dir_{reason}", project=project, path=folder, other=directory
            )
            code = f"own_data_dir_{reason}"
            problems.append(SettingsProblem(code, field, text))
    return tuple(problems)


def own_folder_conflict(
    folder: Path,
    *,
    stores: Iterable[Path],
    app_data: Iterable[Path],
    others: Iterable[Path],
) -> tuple[OwnFolderReason, Path] | None:
    """Return why a data folder may not be used, or ``None``.

    Paths are compared after ``realpath`` (a folder that does not exist is
    resolved as far as it does), so a symbolic link does not hide a store.
    A snapshot must never land in a store, a file belongs to one project
    (so to one visibility), and Archiwista's own data is never read as a
    project's.

    Parameters
    ----------
    folder : Path
        The data folder.
    stores : Iterable[Path]
        Producer directories of the stores: the folder must not be one of
        them or lie inside one.
    app_data : Iterable[Path]
        Archiwista's own directories (``AppPaths.own_dirs``: the data
        directory, the local state and the caches): the folder must neither
        contain one of them nor lie in one.
    others : Iterable[Path]
        Data folders of the other projects: the folder must neither contain
        one of them nor lie in one.

    Returns
    -------
    tuple[OwnFolderReason, Path] or None
        ``inside_store``, ``inside_app_data`` or ``overlaps_project`` with
        the directory in the way, checked in this order.
    """
    real = Path(os.path.realpath(folder))
    for store in stores:
        if real.is_relative_to(os.path.realpath(store)):
            return "inside_store", store
    for own in app_data:
        if _overlap(real, Path(os.path.realpath(own))):
            return "inside_app_data", own
    for other in others:
        if _overlap(real, Path(os.path.realpath(other))):
            return "overlaps_project", other
    return None


def _overlap(first: Path, second: Path) -> bool:
    """Whether two real directories are one, or one lies inside the other."""
    return first.is_relative_to(second) or second.is_relative_to(first)


def check_store_root(
    store: StoreConfig, directory: StoreDirectory, field: str
) -> tuple[SettingsProblem, ...]:
    """Check that a producer directory exists and can be listed and read.

    Parameters
    ----------
    store : StoreConfig
        Store owning the directory.
    directory : StoreDirectory
        One of ``store.directories()``; a problem names its settings field.
    field : str
        Settings location reported with a problem.

    Returns
    -------
    tuple[SettingsProblem, ...]
        At most one problem; nothing is created in the directory.
    """
    root = directory.path
    problem = _directory_problem(root)
    if problem is None:
        return ()
    text = message(
        f"root.{problem}", producer=directory.field, store=store.id, path=root
    )
    return (SettingsProblem(f"root_{problem}", field, text),)


def check_project_dir(path: Path, field: str) -> tuple[SettingsProblem, ...]:
    """Check that a project directory exists and can be listed and read."""
    problem = _directory_problem(path)
    if problem is None:
        return ()
    text = message(f"project.dir_{problem}", path=path)
    return (SettingsProblem(f"project_dir_{problem}", field, text),)


def _directory_problem(path: Path) -> DirectoryProblem | None:
    try:
        exists = path.exists()
        is_dir = path.is_dir()
    except OSError:
        exists = is_dir = False
    if not exists:
        return "missing"
    if not is_dir:
        return "not_directory"
    if not os.access(path, os.R_OK | os.X_OK):
        return "unreadable"
    return None


def check_nesting(
    roots: Sequence[tuple[str, Path]], *, skip_markers: Collection[str] = ()
) -> tuple[SettingsProblem, ...]:
    """Reject producer directories that are nested in a store (DEV-19.14).

    A directory is nested when it is equal to or inside another directory of
    the settings, which is judged by the paths alone, or when it lies inside a
    store that the settings do not name or holds one: an ancestor holds the
    marker file of a producer (``sources/markers.py``), or a directory within
    ``NESTING_DEPTH`` levels below it does (no link is followed). The
    producer's own writer looks at the whole tree below a directory, which
    holds tens of thousands of slots in a large store; this check stays
    bounded, so a store deeper down is found there.

    Parameters
    ----------
    roots : Sequence[tuple[str, Path]]
        Settings location and producer directory pairs of all stores.
    skip_markers : Collection[str], optional
        Settings locations of the directories whose surroundings are not
        searched for markers (unchanged directories: a share that is not
        connected must not block other edits).

    Returns
    -------
    tuple[SettingsProblem, ...]
        One ``root_nested`` problem per nested directory.
    """
    resolved = [(field, root, Path(os.path.realpath(root))) for field, root in roots]
    problems: list[SettingsProblem] = []
    for index, (field, root, real) in enumerate(resolved):
        for other_index, (_, other, other_real) in enumerate(resolved):
            if other_index == index or not real.is_relative_to(other_real):
                continue
            if real == other_real and other_index > index:
                continue
            text = message("root.nested", path=root, other=other)
            problems.append(SettingsProblem("root_nested", field, text))
            break
        else:
            if field not in skip_markers:
                problems.extend(_nested_by_markers(field, root, real))
    return tuple(problems)


def _nested_by_markers(
    field: str, root: Path, real: Path
) -> tuple[SettingsProblem, ...]:
    around = store_around(real)
    if around is not None:
        ancestor, marker = around
        text = message("root.in_store", path=root, other=ancestor, marker=marker)
        return (SettingsProblem("root_nested", field, text),)
    below = store_below(real)
    if below is not None:
        folder, marker = below
        text = message("root.holds_store", path=root, other=folder, marker=marker)
        return (SettingsProblem("root_nested", field, text),)
    return ()


def _probe_root(
    store: StoreConfig,
    directory: StoreDirectory,
    field: str,
    registry: SourceRegistryView,
) -> tuple[SettingsProblem, ...]:
    state = registry.probe(directory.producer, directory.path, data=directory.data)
    if state.status == "available":
        return ()
    text = message(
        "root.source",
        producer=directory.field,
        store=store.id,
        status=message(f"source.status_{state.status}"),
    )
    return (
        SettingsProblem(
            f"source_{state.status}",
            field,
            with_detail(text, state.detail),
            reason=state.reason,
            hint=state.hint,
        ),
    )


def wants_default_store(saved: AppSettings) -> bool:
    """Return whether settings as ``config.toml`` holds them take the default store.

    Without ``[[stores]]`` unless ``default_store = false``, and beside them
    only with ``default_store = true``: a file that names stores of its own
    keeps working as before (ADR-066).
    """
    if saved.default_store is None:
        return not saved.stores
    return saved.default_store


def derive_paths(
    saved: AppSettings,
    roots: Mapping[str, DefaultRoot | None],
    data_dir: SharedValue | None,
) -> DerivedPaths:
    """Return the default store and project directory ``nogat.toml`` gives (ADR-066).

    Parameters
    ----------
    saved : AppSettings
        The settings as ``config.toml`` holds them.
    roots : Mapping[str, DefaultRoot or None]
        Each producer's default root by the settings field of its kind
        (``STORE_DIRECTORIES``), as the producer resolves it from its
        variable, ``nogat.toml`` or its default (Nogat DEV-18.1,
        ``sources.registry.read_default_root``); used only when
        ``wants_default_store(saved)``.
    data_dir : SharedValue or None
        ``data_dir`` of ``nogat.toml`` as Archiwista reads it.

    Returns
    -------
    DerivedPaths
        The default store of the roots that exist and hold their producer's
        marker, none without such a root (a computer that never ran a
        producer, a share that is not mounted); the project directory
        ``<data_dir>/projects`` when it is a directory the file does not name.
    """
    found = {
        field: root
        for field in STORE_DIRECTORIES
        if (root := roots.get(field)) is not None and root.exists and root.marked
    }
    store = None
    if found and wants_default_store(saved):
        store = StoreConfig.model_validate(
            {
                "id": DEFAULT_STORE_ID,
                "name": message("settings.default_store_name", STORED_LANG),
                **{field: root.path for field, root in found.items()},
            }
        )
    origins = {
        field: PathOrigin(source=root.source, name=root.name)
        for field, root in found.items()
        if store is not None
    }
    project_dir: Path | None = None
    key: str | None = None
    if data_dir is not None:
        candidate = Path(data_dir.value) / PROJECTS_DIR_NAME
        if candidate.is_dir() and candidate not in saved.project_dirs:
            project_dir, key = candidate, data_dir.name
    return DerivedPaths(
        store=store, origins=origins, project_dir=project_dir, data_dir=key
    )


def in_effect(saved: AppSettings, derived: DerivedPaths) -> AppSettings:
    """Return the settings in effect: the file's, with what ``nogat.toml`` gives first.

    Parameters
    ----------
    saved : AppSettings
        The settings as ``config.toml`` holds them.
    derived : DerivedPaths
        The default store and project directory (``derive_paths``).

    Returns
    -------
    AppSettings
        ``saved`` with the default store first among its stores, the project
        directory first among its project directories, and ``derived``.

    Raises
    ------
    SettingsValidationError
        A store of the file takes the id of the default store.
    """
    problems = default_store_clash(saved.stores, derived)
    if problems:
        raise SettingsValidationError(problems)
    stores = saved.stores if derived.store is None else (derived.store, *saved.stores)
    project_dirs = (
        saved.project_dirs
        if derived.project_dir is None
        else (derived.project_dir, *saved.project_dirs)
    )
    return saved.model_copy(
        update={"stores": stores, "project_dirs": project_dirs, DERIVED_KEY: derived}
    )


def file_settings(
    settings: AppSettings, derived: DerivedPaths, *, default_store: bool | None
) -> AppSettings:
    """Return settings as ``config.toml`` keeps them: without what nogat.toml gives.

    Parameters
    ----------
    settings : AppSettings
        The settings in effect or a change of them, which may carry the
        default store and project directory back as they were given.
    derived : DerivedPaths
        What ``nogat.toml`` gave when the settings were read.
    default_store : bool or None
        ``default_store`` of the file before the change.

    Returns
    -------
    AppSettings
        Without the default store, the project directory of ``nogat.toml``
        and ``derived``. ``default_store`` becomes ``True`` when the default
        store is in effect and a store of the file's own stands beside it, so
        that the next start takes it again.
    """
    stores = tuple(store for store in settings.stores if store != derived.store)
    project_dirs = tuple(
        path for path in settings.project_dirs if path != derived.project_dir
    )
    if default_store is None and derived.store is not None and stores:
        default_store = True
    return settings.model_copy(
        update={
            "stores": stores,
            "project_dirs": project_dirs,
            "default_store": default_store,
            DERIVED_KEY: DerivedPaths(),
        }
    )


def default_store_clash(
    stores: Sequence[StoreConfig], derived: DerivedPaths
) -> tuple[SettingsProblem, ...]:
    """Return a problem for each store other than the default one with its id."""
    if derived.store is None:
        return ()
    found: list[SettingsProblem] = []
    for index, store in enumerate(stores):
        if store.id == derived.store.id and store != derived.store:
            field = f"stores[{index}].id"
            detail = message("settings.default_store_id", value=store.id)
            text = message("settings.invalid_value", field=field, detail=detail)
            found.append(SettingsProblem("invalid_value", field, text))
    return tuple(found)


def _checked_change(settings: AppSettings, derived: DerivedPaths) -> AppSettings:
    """Return a change as it is checked: what ``nogat.toml`` gives stays in effect.

    The default store and project directory a change leaves out follow its
    own, so a problem names a store or a directory by its place in the change.
    """
    stores = settings.stores
    if derived.store is not None and derived.store not in stores:
        stores = (*stores, derived.store)
    project_dirs = settings.project_dirs
    if derived.project_dir is not None and derived.project_dir not in project_dirs:
        project_dirs = (*project_dirs, derived.project_dir)
    return settings.model_copy(update={"stores": stores, "project_dirs": project_dirs})


def _unknown_setting(field: str) -> SettingsProblem:
    """Return the problem of a key the file may not hold, as an unknown one."""
    detail = message("settings.unknown_key")
    text = message("settings.invalid_value", field=field, detail=detail)
    return SettingsProblem("invalid_value", field, text)


class ConfigStore:
    """Read and atomically write the TOML settings file.

    Parameters
    ----------
    path : Path
        Settings file, normally ``AppPaths.default().config_file``.
    """

    def __init__(self, path: Path) -> None:
        self.path = path

    def exists(self) -> bool:
        """Return whether the settings file exists."""
        return self.path.is_file()

    def load(self) -> AppSettings:
        """Read the settings file, or defaults when it does not exist.

        A retired setting (``RETIRED_SETTINGS``) is ignored and a ``basemaps``
        of an earlier Archiwista translated (``parse_settings``); the next save
        leaves the one out and writes the other in its new form, and
        ``archiwista doctor`` names them until then. The settings are the
        file's own: what ``nogat.toml`` gives joins them in ``in_effect``.

        Raises
        ------
        SettingsValidationError
            If the file is not valid TOML or contains invalid settings, among
            them ``derived``, which only the settings in effect hold.
        """
        data = self._read()
        if data is None:
            return AppSettings()
        if DERIVED_KEY in data:
            raise SettingsValidationError([_unknown_setting(DERIVED_KEY)])
        return parse_settings(
            {key: value for key, value in data.items() if key not in RETIRED_SETTINGS}
        )

    def retired(self) -> tuple[str, ...]:
        """Return the retired settings the file still holds, sorted.

        Raises
        ------
        SettingsValidationError
            If the file is not valid TOML.
        """
        data = self._read()
        return () if data is None else tuple(sorted(RETIRED_SETTINGS & data.keys()))

    def translated(self) -> tuple[str, ...]:
        """Return the settings the file holds in an earlier form, read translated.

        ``basemaps`` as tables of an earlier Archiwista (A-ADR-061); the next
        save writes the new form.

        Raises
        ------
        SettingsValidationError
            If the file is not valid TOML.
        """
        data = self._read()
        legacy = data is not None and is_legacy(data.get("basemaps"))
        return ("basemaps",) if legacy else ()

    def save(self, settings: AppSettings) -> None:
        """Write settings atomically: a reader sees the old or the new file."""
        write_text_atomic(self.path, dump_settings(settings))

    def _read(self) -> dict[str, object] | None:
        """Return the file's TOML, ``None`` when the file does not exist."""
        try:
            with self.path.open("rb") as file:
                return tomllib.load(file)
        except FileNotFoundError:
            return None
        except tomllib.TOMLDecodeError as error:
            text = message("settings.invalid_toml", path=self.path, detail=error)
            raise SettingsValidationError(
                [SettingsProblem("invalid_toml", "", text)]
            ) from error


def write_text_atomic(path: Path, text: str) -> None:
    """Write a UTF-8 text file so that a reader sees the old or the new file.

    The text goes to a temporary file in the same directory, which is
    flushed to the disk and then renamed over ``path``; a failure leaves the
    old file as it was. On POSIX the file is its owner's only (mode ``0600``
    of ``tempfile.mkstemp``), which a backup of the state database relies on.

    Parameters
    ----------
    path : Path
        File to write; its directory is created when missing.
    text : str
        Content, written with LF line endings.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temp_name = tempfile.mkstemp(
        dir=path.parent, prefix=f".{path.name}.", suffix=".tmp"
    )
    temp_path = Path(temp_name)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8", newline="\n") as file:
            file.write(text)
            file.flush()
            os.fsync(file.fileno())
        os.replace(temp_path, path)
    except BaseException:
        temp_path.unlink(missing_ok=True)
        raise
    _fsync_directory(path.parent)


def _fsync_directory(path: Path) -> None:
    if sys.platform == "win32":  # pragma: no cover - directories cannot be opened
        return
    descriptor = os.open(path, os.O_RDONLY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def dump_settings(settings: AppSettings) -> str:
    """Serialize settings to TOML that ``ConfigStore.load`` reads back equal.

    What ``nogat.toml`` gives is never written (ADR-066): ``derived``, the
    default store and the project directory it holds (``file_settings``), so
    the settings in effect read back as the file's own.

    Parameters
    ----------
    settings : AppSettings
        Settings to serialize.

    Returns
    -------
    str
        TOML text with scalar settings first, then the tables ``[team]`` and
        ``[demo]`` unless they hold the defaults, the table ``[schedule_alert]``
        when there is
        one, and one table per store, own base map and schedule entry.
    """
    kept = file_settings(
        settings, settings.derived, default_store=settings.default_store
    )
    data = kept.model_dump(mode="json", exclude={DERIVED_KEY})
    modes: dict[str, dict[str, object]] = {
        name: data.pop(name) for name in ("team", "demo")
    }
    if settings.team == TeamSettings():
        del modes["team"]
    if settings.demo == DemoSettings():
        del modes["demo"]
    alert: dict[str, object] | None = data.pop("schedule_alert")
    lines: list[str] = []
    tables: list[tuple[str, list[dict[str, object]]]] = []
    for key, value in data.items():
        if isinstance(value, list) and value and isinstance(value[0], dict):
            tables.append((key, value))
        elif value is not None:
            lines.append(f"{_toml_key(key)} = {_toml_value(value)}")
    for table, values in modes.items():
        lines.extend(("", f"[{table}]"))
        lines.extend(
            f"{_toml_key(name)} = {_toml_value(value)}"
            for name, value in values.items()
            if value is not None
        )
    if alert is not None:
        lines.extend(("", "[schedule_alert]"))
        lines.extend(
            f"{_toml_key(name)} = {_toml_value(value)}" for name, value in alert.items()
        )
    for key, rows in tables:
        for row in rows:
            lines.extend(("", f"[[{_toml_key(key)}]]"))
            lines.extend(
                f"{_toml_key(name)} = {_toml_value(value)}"
                for name, value in row.items()
                if value is not None
            )
    return "\n".join(lines) + "\n"


def _toml_key(key: str) -> str:
    if re.fullmatch(r"[A-Za-z0-9_-]+", key):
        return key
    return _toml_string(key)


def _toml_value(value: object) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, int):
        return str(value)
    if isinstance(value, float):
        return repr(value)
    if isinstance(value, str):
        return _toml_string(value)
    if isinstance(value, list):
        return "[" + ", ".join(_toml_value(item) for item in value) + "]"
    if isinstance(value, dict):
        items = ", ".join(
            f"{_toml_key(str(key))} = {_toml_value(item)}"
            for key, item in value.items()
        )
        return "{ " + items + " }" if items else "{}"
    raise TypeError(f"Unsupported settings value: {value!r}")


_TOML_ESCAPES = {
    '"': '\\"',
    "\\": "\\\\",
    "\b": "\\b",
    "\t": "\\t",
    "\n": "\\n",
    "\f": "\\f",
    "\r": "\\r",
}


def _toml_string(value: str) -> str:
    escaped = "".join(
        _TOML_ESCAPES.get(char)
        or (f"\\u{ord(char):04X}" if ord(char) < 0x20 or ord(char) == 0x7F else char)
        for char in value
    )
    return f'"{escaped}"'


type SettingsListener = Callable[[AppSettings, AppSettings], None]
type PathDeriver = Callable[[AppSettings], DerivedPaths]


class SettingsService:
    """Hold the settings in effect, validate changes, and notify subscribers.

    The settings in effect are the file's with what ``nogat.toml`` gives
    (``in_effect``, ADR-066), derived once, when the service starts: a change
    keeps them in effect and never writes them (``file_settings``).

    Parameters
    ----------
    store : ConfigStore
        Settings file.
    registry : SourceRegistryView
        Producer plugins used to probe new store directories.
    derive : callable or None, optional
        Returns the default store and project directory of the file's
        settings (``default_store.deriver``); ``None`` derives nothing.

    Raises
    ------
    SettingsValidationError
        The file cannot be used, or a store of it takes the default store's id.
    """

    def __init__(
        self,
        store: ConfigStore,
        registry: SourceRegistryView,
        *,
        derive: PathDeriver | None = None,
    ) -> None:
        self._store = store
        self._registry = registry
        self._lock = threading.Lock()
        # Serializes the changes made from the settings in effect (``modify``).
        self._change_lock = threading.Lock()
        saved = store.load()
        self._derived = DerivedPaths() if derive is None else derive(saved)
        self._settings = in_effect(saved, self._derived)
        self._listeners: list[SettingsListener] = []

    def get(self) -> AppSettings:
        """Return the settings in effect."""
        return self._settings

    def update(self, settings: AppSettings) -> AppSettings:
        """Validate, save, and publish new settings.

        Parameters
        ----------
        settings : AppSettings
            Complete new settings (``PUT /settings`` replaces all of them).
            The default store and project directory of ``nogat.toml`` may be
            given back as ``get`` gave them, or left out: they stay in effect
            either way, and are never written; ``default_store`` and
            ``derived`` are the service's own.

        Returns
        -------
        AppSettings
            The settings now in effect.

        Raises
        ------
        SettingsValidationError
            If a new or moved directory is unusable, directories are nested
            or a store takes the default store's id; the file and the settings
            in effect stay unchanged.
        """
        with self._lock:
            previous = self._settings
            derived = self._derived
            problems = default_store_clash(settings.stores, derived) or (
                validate_settings(
                    _checked_change(settings, derived),
                    self._registry,
                    previous=previous,
                )
            )
            if problems:
                raise SettingsValidationError(problems)
            saved = file_settings(
                settings, derived, default_store=previous.default_store
            )
            current = in_effect(saved, derived)
            self._store.save(saved)
            self._settings = current
            listeners = tuple(self._listeners)
        for listener in listeners:
            try:
                listener(previous, current)
            except Exception:
                logger.exception("Settings listener %r failed", listener)
        return current

    def modify(
        self, change: Callable[[AppSettings], AppSettings]
    ) -> tuple[AppSettings, AppSettings]:
        """Change the settings in effect as ``update`` does, one change at a time.

        ``change`` gets the settings in effect and returns the new ones, so two
        changes made at once (an administrator's schedule and settings) do not
        undo each other.

        Returns
        -------
        tuple[AppSettings, AppSettings]
            The settings before and after the change.

        Raises
        ------
        SettingsValidationError
            As ``update``, and whatever ``change`` raises; nothing changes.
        """
        with self._change_lock:
            previous = self.get()
            return previous, self.update(change(previous))

    def reload_schedule(self) -> tuple[AppSettings, AppSettings]:
        """Take the file's schedule into the settings in effect, without a restart.

        The tables ``[[schedule]]`` and ``[schedule_alert]`` as the file holds
        them now replace those in effect (``archiwista schedule reload``); the
        other settings stay as the server read them, and the file is not
        written. Subscribers hear of the change.

        Returns
        -------
        tuple[AppSettings, AppSettings]
            The settings before and after.

        Raises
        ------
        SettingsValidationError
            The file cannot be read or holds invalid settings; nothing changes.
        """
        loaded = self._store.load()
        with self._change_lock:
            with self._lock:
                previous = self._settings
                current = previous.model_copy(
                    update={
                        "schedule": loaded.schedule,
                        "schedule_alert": loaded.schedule_alert,
                    }
                )
                self._settings = current
                listeners = tuple(self._listeners)
            for listener in listeners:
                try:
                    listener(previous, current)
                except Exception:
                    logger.exception("Settings listener %r failed", listener)
        return previous, current

    def subscribe(self, listener: SettingsListener) -> Callable[[], None]:
        """Call ``listener(previous, current)`` after every saved change.

        Returns
        -------
        Callable[[], None]
            Removes the subscription.
        """
        with self._lock:
            self._listeners.append(listener)

        def unsubscribe() -> None:
            with self._lock:
                if listener in self._listeners:
                    self._listeners.remove(listener)

        return unsubscribe

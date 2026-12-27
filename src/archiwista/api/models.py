"""Models of the read API: one Pydantic set for JSON responses and OpenAPI.

Each model carries an example, so ``/api/v1/openapi.json`` shows agents a
complete answer. Field names are English ``snake_case``; texts for people
(problem messages and instructions) are English, and Polish for a request
that says ``Accept-Language: pl``. Stores are named by their
configured id and files by paths relative to the store; the only absolute
paths are the file card's "copy path" (``CopyPath``), given for this
computer and for every alias of the store (SPEC 4.6), the settings and the
default store root of a producer that ``/sources`` reports.

Answers from the index carry ``stale`` and ``stale_stores``: a store that is
unavailable (a disconnected share) is still answered from the index as it
was at its last complete pass (``indexed_at``), never as an empty result.
The ``of`` constructors turn index and service values into these models;
the command line prints the same models (``--json``).
"""

import math
import re
from collections.abc import Collection, Iterable, Mapping, Sequence
from dataclasses import replace
from datetime import date, datetime
from typing import Annotated, Any, Literal, Self

from pydantic import (
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
    model_validator,
)

from archiwista.areas import area_crs
from archiwista.attribution import Attribution
from archiwista.auth import PrincipalKind, WritableProjects
from archiwista.basemaps import catalogue, catalogue_ids
from archiwista.config import (
    AppSettings,
    BasemapConfig,
    BasemapKind,
    DefaultProjectVisibility,
    DerivedPaths,
    StoreConfig,
    StoreKind,
    aliased_path,
    is_absolute_path,
)
from archiwista.error_document import REGISTRY_PAGE
from archiwista.index import (
    DEFAULT_GRID_COLUMNS,
    DEFAULT_PAGE_LIMIT,
    DEFAULT_YEAR_TYPES,
    MAP_FOOTPRINT_LIMIT,
    MAX_GRID_COLUMNS,
    MAX_GROUP_PINS_LIMIT,
    MAX_PAGE_LIMIT,
    AreaFilter,
    AreaRecord,
    BBox,
    DigestState,
    FootprintPage,
    GridCell,
    GroupMember,
    GroupPinPage,
    IndexStatus,
    JobRef,
    LocalCoverage,
    LocalCoverageReport,
    LocationCounts,
    LocationFilter,
    LocationRef,
    MapFootprint,
    MapQuery,
    PinCommand,
    PinCounts,
    PinGroupRef,
    PinRef,
    PinState,
    ProductSummary,
    ProductUsage,
    ProjectAreaRef,
    ProjectAreaState,
    ProjectPinRef,
    ProjectRef,
    ProjectState,
    ProjectStoreRef,
    RowStatus,
    ScanMode,
    SegmentRef,
    SlotDetail,
    SlotPage,
    SlotQuery,
    SlotRow,
    StoreFreshness,
    StoreIndexState,
    StoreStatus,
    StoreUsage,
    UnusedVersions,
    VersionDetail,
    VersionsMode,
    VersionState,
    VersionSummary,
    YearTypes,
)
from archiwista.index.geometry import polygon_bounds
from archiwista.jobs import (
    PROJECT_KINDS,
    JobKind,
    JobPage,
    JobRecord,
    JobState,
    LogTail,
    ScanHistory,
)
from archiwista.messages import current_language, message, with_detail
from archiwista.previews.cache import CacheUsage
from archiwista.product_names import product_name
from archiwista.project_layout import ENGLISH, POLISH, Layout
from archiwista.projects import (
    MAX_DESCRIPTION_CHARS,
    MAX_GROUP_NAME_CHARS,
    MAX_NAME_CHARS,
    OriginKind,
    SelectionSource,
    SetState,
)
from archiwista.refs import version_ref
from archiwista.services import Problem, ProjectDetail, StoreSummary
from archiwista.services.files import version_members
from archiwista.services.log import ExportFormat, LogPage, entry_document
from archiwista.services.pins import PinResult, SkipReason
from archiwista.sources import (
    DefaultRoot,
    DefaultRootSource,
    LocationKind,
    SourceState,
    SourceStatus,
)
from archiwista.state import ActionEntry, ActionQuery, ActorKind, Outcome

type Geometry = dict[str, Any]
type YearRange = tuple[int | None, int | None]

YEARS_PATTERN = r"^(\d{4}|\d{4}-\d{4}|\d{4}-|-\d{4})$"
WGS84 = "EPSG:4326"

_STORE = "zespol"
_PROJECT_DIRS = "/srv/data/projekty"
_SEGMENT = "nmt/pl_1992_1m_evrf2007"
_SLOT = f"{_SEGMENT}/N-34/130/D/d/2/4/N-34-130-D-d-2-4.asc"
_VERSION = (
    f"{_SEGMENT}/versions/N-34/130/D/d/2/4/2025-04-26_82710_fdd30535/"
    "N-34-130-D-d-2-4.asc"
)
_OLDER = (
    f"{_SEGMENT}/versions/N-34/130/D/d/2/4/2019-07-12_41022_a0b1c2d3/"
    "N-34-130-D-d-2-4.asc"
)
_SHA256 = "fdd30535e8085f861a106824ba4401a7e96187a6c54abc33511803acd87b4623"
_POLYGON: Geometry = {
    "type": "Polygon",
    "coordinates": [
        [
            [19.9375, 50.0417],
            [19.9688, 50.0417],
            [19.9688, 50.0625],
            [19.9375, 50.0625],
            [19.9375, 50.0417],
        ]
    ],
}
_SEGMENT_EXAMPLE = {
    "path": _SEGMENT,
    "label": "Numeryczny model terenu 1 m (siatka ASC) · PL-1992 · EVRF2007",
    "producer": "kartograf",
    "product": "nmt",
    "product_name": "Digital terrain model",
    "country": "PL",
    "dataset_key": "pl.gugik.nmt_1m",
    "known": True,
}
_LOCATION_EXAMPLE = {"kind": "footprint", "reason": None, "source": "sheet"}
_PIN_EXAMPLE = {
    "project": "raba",
    "name": "Raba",
    "group": "NMT 2023",
    "sha256": _SHA256,
    "state": "ok",
}
_VERSION_EXAMPLE = {
    "path": _VERSION,
    "ref": f"version:{_STORE}:{_VERSION}",
    "label": "2025-04-26_82710",
    "label_source": "campaign",
    "data_year": 2025,
    "data_date": "2025-04-26",
    "downloaded_at": "2026-05-04T09:12:44Z",
    "sha256": _SHA256,
    "size_bytes": 37798349,
    "full_sheet": True,
    "resolution": "1m",
    "crs": {"horizontal": "EPSG:2180", "vertical": "EPSG:9651"},
    "is_current": True,
    "is_full_sheet": True,
    "state": "present",
    "missing_since": None,
    "location": _LOCATION_EXAMPLE,
    "pinned_by": [_PIN_EXAMPLE],
    "tier": None,
    "publication": None,
}
_KARTOGRAF_REQUIREMENT = (
    "kartograf @ git+https://github.com/Daldek/Kartograf@v<version>"
)
_KARTOGRAF_FIX = message("fix.install", "en", requirement=_KARTOGRAF_REQUIREMENT)
_STALE_STORE_EXAMPLE = {
    "store": _STORE,
    "status": "unavailable",
    "status_at": "2026-10-18T13:40:00Z",
    "indexed_at": "2026-10-18T12:02:31Z",
    "detail": message("store.unreadable", "en", path="/srv/data/kartograf/data"),
}
_JOB_EXAMPLE = {
    "id": "j-2026-10-18-0007",
    "kind": "scan",
    "state": "succeeded",
    "actor": "local",
    "created_at": "2026-10-18T12:00:00Z",
    "started_at": "2026-10-18T12:00:01Z",
    "finished_at": "2026-10-18T12:02:31Z",
    "progress": {"current": 41, "total": 41},
}
_JOB_FAILURE_EXAMPLE = {
    "code": "store_unavailable",
    "detail": message("store.unreadable", "en", path="/srv/data/kartograf/data"),
    "hint": None,
    "details": {"reason": "store_unreadable"},
}
_JOB_DETAIL_EXAMPLE = {
    "id": "3f9c1a7e5b2d4c60",
    "kind": "scan",
    "state": "succeeded",
    "actor": "local",
    "actor_kind": "scheduler",
    "session": None,
    "store": _STORE,
    "params": {"mode": "incremental", "segment": None},
    "created_at": "2026-10-18T12:00:00Z",
    "started_at": "2026-10-18T12:00:01Z",
    "finished_at": "2026-10-18T12:00:20Z",
    "progress": {"current": 41, "total": 41, "segment": _SEGMENT, "entries": 80000},
    "result": {
        "store": _STORE,
        "mode": "incremental",
        "segment": None,
        "seconds": 19.2,
        "entries": 80000,
        "versions_written": 12,
        "links_changed": 3,
        "issues_added": 0,
        "footprints_written": 12,
        "footprints_failed": 0,
        "missing": 0,
        "reappeared": 0,
        "removed": 0,
        "slots_removed": 0,
        "unlinked": 0,
        "issues_resolved": 1,
        "segments": [
            {
                "producer": "kartograf",
                "segment": _SEGMENT,
                "entries": 52000,
                "seconds": 11.4,
            }
        ],
        "projects": {
            "found": 4,
            "read": 1,
            "unchanged": 3,
            "invalid": 0,
            "unknown_store": 0,
            "removed": 0,
            "unreadable_dirs": [],
        },
    },
    "error": None,
    "hidden": False,
}
_JOB_FAILED_EXAMPLE = {
    "id": "9b2e44d01c7f3a85",
    "kind": "footprints",
    "state": "failed",
    "actor": "local",
    "actor_kind": "agent",
    "session": "5b2d4c60",
    "store": _STORE,
    "params": {},
    "created_at": "2026-10-18T13:40:00Z",
    "started_at": "2026-10-18T13:40:00Z",
    "finished_at": "2026-10-18T13:40:02Z",
    "progress": None,
    "result": None,
    "error": _JOB_FAILURE_EXAMPLE,
    "hidden": False,
}
_STORE_STATE_EXAMPLE = {
    "status": "available",
    "status_at": "2026-10-18T12:02:31Z",
    "detail": None,
    "indexed_at": "2026-10-18T12:02:31Z",
    "full_scan_at": "2026-10-18T03:14:07Z",
    "slots": 50000,
    "versions": 80000,
    "missing_versions": 3,
    "unlocated_versions": 1204,
    "issues": 7,
    "last_scan": _JOB_EXAMPLE,
    "running_job": None,
    "stale": False,
}
_STORE_EXAMPLE = {
    "store": _STORE,
    "name": "Zespół",
    "kind": "share",
    "producers": ["kartograf"],
    "state": _STORE_STATE_EXAMPLE,
}
_SOURCE_EXAMPLE = {
    "producer": "kartograf",
    "status": "available",
    "package_version": "0.19.0",
    "supported_versions": ">=0.19.0.dev0,<0.20",
    "schemas": ["kartograf-meta/1", "kartograf-store/1"],
    "detail": None,
    "message": (
        "Wtyczka kartograf: wersja 0.19.0 (wspierane >=0.19.0.dev0,<0.20;"
        " schematy: kartograf-meta/1, kartograf-store/1)"
    ),
    "fix": None,
}
_DEFAULT_ROOT_EXAMPLE = {
    "path": "/srv/nogat/kartograf",
    "source": "default",
    "name": None,
    "exists": True,
    "marked": True,
    "message": message(
        "doctor.default_root",
        "en",
        producer="kartograf",
        path="/srv/nogat/kartograf",
        origin=message("doctor.default_root_default", "en"),
        state=message("doctor.default_root_marked", "en"),
    ),
}
_LISTED_SOURCE_EXAMPLE = {
    **_SOURCE_EXAMPLE,
    "default_root": _DEFAULT_ROOT_EXAMPLE,
    "default_data_root": None,
    "availability": ["nmt", "nmpt", "laz"],
    "availability_names": {
        "nmt": "Digital terrain model",
        "nmpt": "Digital surface model",
        "laz": "LIDAR point cloud",
    },
}
_PROJECT_STORE_EXAMPLE = {
    "producer": "kartograf",
    "root": "../../kartograf/data",
    "store": _STORE,
}
_PROJECT_AREA_EXAMPLE = {
    "path": f"{ENGLISH.areas}/5f2b9c0e7d41a3b6.geojson",
    "sha256": _SHA256,
    "state": "ok",
    "area_id": "5f2b9c0e7d41a3b6",
}
_PROJECT_EXAMPLE = {
    "project": "raba",
    "id": "7c2e9f4a1b3d5e60",
    "name": "Raba",
    "description": "Zlewnia Raby do Dobczyc",
    "state": "ok",
    "problem": None,
    "stores": [_PROJECT_STORE_EXAMPLE],
    "area": _PROJECT_AREA_EXAMPLE,
    "groups": 2,
    "open_groups": 1,
    "pins": 14,
    "missing_pins": 0,
    "scanned_at": "2026-10-18T12:02:30Z",
    "layout": "en",
    "project_write": True,
}
_PROJECT_ID = (
    "The stable id in the project's file, which the entries of the action log name"
    " it by (`target`); null while the file has none or cannot be read."
)
_PROJECT_LAYOUT = (
    "The names of the project's folders, as its file's member `layout` marks"
    f" them: `en` (`{ENGLISH.areas}/`, `{ENGLISH.exports}/`, `{ENGLISH.data}/`,"
    f" `{ENGLISH.snapshots}/` with `{ENGLISH.snapshot_file}`), or `pl` for a"
    f" project in the names of 0.5.0 (`{POLISH.areas}/`, `{POLISH.exports}/`,"
    f" `{POLISH.data}/`, `{POLISH.snapshots}/` with `{POLISH.snapshot_file}`),"
    " which `POST /projects/{project}/migration` moves. Both names are read;"
    " an invalid file is `pl`."
)
_PROJECT_WRITE = (
    "Whether the session's principal may change the project now (`project.write`:"
    " its owner or an administrator), read at each request: its name,"
    " description, area and stores. Without it those requests are `403"
    " permission_denied`."
)
_ISSUE_EXAMPLE = {
    "code": "missing_sidecar",
    "message": message(
        "problem.missing_sidecar",
        "en",
        path="nmt/pl_1992_1m_evrf2007/versions/…/N-34-130-D-d-2-4.asc",
    ),
    "instruction": message("fix.missing_sidecar", "en", producer="kartograf"),
    "path": f"{_SEGMENT}/versions/N-34/130/D/d/2/4/2016_1a2b3c4d/N-34-130-D-d-2-4.asc",
    "segment": _SEGMENT,
    "slot": _SLOT,
    "project": None,
    "group": None,
    "origin": "scan",
    "first_seen_at": "2026-10-18T12:02:30Z",
}
_FRESH = {"stale": False, "stale_stores": []}
_SLOT_ITEM_EXAMPLE = {
    "store": _STORE,
    "slot": _SLOT,
    "name": "N-34-130-D-d-2-4.asc",
    "segment": _SEGMENT_EXAMPLE,
    "unit": "N-34-130-D-d-2-4",
    "product": "nmt",
    "country": "PL",
    "status": "ok",
    "location": _LOCATION_EXAMPLE,
    "version": _VERSION_EXAMPLE,
    "versions_count": 3,
}
_GROUPS_EXAMPLE = {"footprint": 412, "country": 3, "none": 27}
_COPY_PATH_EXAMPLE = {
    "local": f"/srv/data/kartograf/data/{_VERSION}",
    "aliases": [
        "Z:\\kartograf\\data\\nmt\\pl_1992_1m_evrf2007\\versions\\N-34\\130"
        "\\D\\d\\2\\4\\2025-04-26_82710_fdd30535\\N-34-130-D-d-2-4.asc"
    ],
    "personal": (
        "Y:\\kartograf\\data\\nmt\\pl_1992_1m_evrf2007\\versions\\N-34\\130"
        "\\D\\d\\2\\4\\2025-04-26_82710_fdd30535\\N-34-130-D-d-2-4.asc"
    ),
}
_REQUEST_FILE_EXAMPLE = {
    "store": _STORE,
    "slot": "nmt/cz_dmr5g_bpv/bbox/18.5_49.6_18.9_49.8.tif",
    "version": (
        "nmt/cz_dmr5g_bpv/versions/bbox/2025-12-19_9a8b7c6d/18.5_49.6_18.9_49.8.tif"
    ),
    "segment": "nmt/cz_dmr5g_bpv",
    "country": "CZ",
    "label": "2025-12-19",
    "is_current": True,
}
_PRODUCT_EXAMPLE = {
    "product": "nmt",
    "countries": ["PL"],
    "slots": 31000,
    "versions": 52000,
    "segments": [
        {
            "store": _STORE,
            "segment": _SEGMENT_EXAMPLE,
            "slots": 31000,
            "versions": 52000,
            "resolution": "1m",
            "crs": {"horizontal": "EPSG:2180", "vertical": "EPSG:9651"},
        }
    ],
}
_FOOTPRINT_EXAMPLE = {
    "store": _STORE,
    "slot": _SLOT,
    "version": _VERSION,
    "segment": _SEGMENT,
    "product": "nmt",
    "label": "2025-04-26_82710",
    "data_year": 2025,
    "source": "sheet",
    "geometry": _POLYGON,
}
_USAGE_ROW_EXAMPLE = {
    "product": "nmt",
    "versions": 52000,
    "unique_bytes": 1960000000000,
}
_USAGE_EXAMPLE = {
    "products": [_USAGE_ROW_EXAMPLE],
    "versions": 80000,
    "unique_bytes": 2400000000000,
}
_UNUSED_EXAMPLE = {
    "products": [{"product": "nmt", "versions": 29767, "unique_bytes": 268000000}],
    "versions": 29767,
    "unique_bytes": 268000000,
    "reclaimable_bytes": 251000000,
}
_INDEX_EXAMPLE = {
    "schema_version": 1,
    "created_at": "2026-10-18T11:58:02Z",
    "size_bytes": 214958080,
}
_PROJECT_PIN_EXAMPLE = {
    "producer": "kartograf",
    "store": _STORE,
    "version": _OLDER,
    "sha256": _SHA256,
    "content_sha256": None,
    "size_bytes": 37001234,
    "unit": "N-34-130-D-d-2-4",
    "label": "2019-07-12_41022",
    "pinned_at": "2026-10-18T12:20:03Z",
    "pinned_by": "kasia",
    "state": "ok",
    "slot": _SLOT,
    "is_current": False,
    "command": "rebuildable",
    "command_refusal": None,
    "calls": [0],
}
_PIN_GROUP_EXAMPLE = {
    "name": "NMT 2023",
    "state": "closed",
    "closed_at": "2026-10-18T12:25:41Z",
    "closed_by": "kasia",
    "pins_sha256": "e7319a8d77a126fc2eb12f46b92ef5ac98a5b2132808474eebbb222fd5c691fe",
    "digest_state": "ok",
    "origin": {
        "kind": "plan",
        "producer": "kartograf",
        "calls": [
            {
                "command": "elevation download",
                "options": {"product": "nmt", "sheet": ["N-34-130-D-d-2-4"]},
            }
        ],
        "selections": [],
    },
    "pins": [_PROJECT_PIN_EXAMPLE],
    "counts": None,
}
_STORE_SETTINGS_EXAMPLE = {
    "id": _STORE,
    "name": "Zespół",
    "kartograf": "/srv/data/kartograf/data",
    "obserwator": "/srv/data/obserwator-raw",
    "obserwator_data": "/srv/data/obserwator",
    "kind": "share",
    "path_aliases": {"/srv/data/": "Z:\\"},
}
_DERIVED_DIRECTORY_EXAMPLE = {
    "path": "/srv/nogat/projects",
    "source": "file",
    "name": "[nogat] data_dir",
}
_DERIVED_EXAMPLE = {
    "store": "nogat",
    "directories": {
        "kartograf": {
            "path": "/srv/nogat/kartograf",
            "source": "default",
            "name": None,
        },
        "obserwator": {
            "path": "/srv/nogat/obserwator-raw",
            "source": "default",
            "name": None,
        },
    },
    "project_dir": _DERIVED_DIRECTORY_EXAMPLE,
}
_BASEMAP_EXAMPLE = {
    "id": "gmina",
    "name": "Mapa gminy",
    "kind": "xyz",
    "url": "https://kafle.example.org/gmina/{z}/{x}/{y}.png",
    "attribution": "© Gmina Przykładowa",
    "grayscale": False,
}
# The page's entries: the catalogue's first (OpenFreeMap), then the own base map.
_BASEMAP_ENTRY_EXAMPLES = [
    catalogue()[0],
    BasemapConfig.model_validate(_BASEMAP_EXAMPLE).entry(),
]


def _examples(*examples: dict[str, Any], closed: bool = False) -> ConfigDict:
    """Return a model configuration with OpenAPI examples.

    ``closed`` rejects unknown fields (``additionalProperties: false``).
    """
    config = ConfigDict(json_schema_extra={"examples": list(examples)})
    if closed:
        config["extra"] = "forbid"
    return config


# Problems and freshness ----------------------------------------------------


class ProblemDetails(BaseModel):
    """An error, as ``application/problem+json`` (RFC 9457, AGI-6.3).

    ``code`` is a code of the shared error registry; ``status`` is the HTTP
    status of that code. ``details.reason`` names the project's own cause
    (the machine codes of earlier versions, e.g. ``session_required``,
    ``preview_busy``) and does not depend on the language of the ``detail``. Other
    members of ``details`` give the context: ``source`` (an unavailable
    producer plugin and the pip requirement fixing it), ``kartograf`` or
    ``obserwator`` (the producer's exception and its unchanged message),
    ``problems`` (invalid settings, field by field), ``job`` (``id``,
    ``kind``, ``state`` of the job in the way of a ``409 conflict``),
    ``preview_reason`` (why a file has no preview), ``blocked_by`` (why a
    snapshot cannot be made now) and ``layers`` (the layers of an area file).
    ``errors`` lists the invalid values of a request.
    """

    model_config = ConfigDict(
        json_schema_extra={
            "examples": [
                {
                    "type": f"{REGISTRY_PAGE}#not_found",
                    "title": "Not found",
                    "status": 404,
                    "detail": message(
                        "api.slot_unknown", "en", slot=_SLOT, store="zespol"
                    ),
                    "instance": "/api/v1/stores/zespol/slots/…",
                    "code": "not_found",
                },
                {
                    "type": f"{REGISTRY_PAGE}#missing_dependency",
                    "title": "Missing optional dependency",
                    "status": 503,
                    "detail": message(
                        "api.source_problem",
                        "en",
                        message=with_detail(
                            message(
                                "source.unavailable_producer",
                                "en",
                                producer="kartograf",
                            ),
                            message("source.status_not_installed", "en"),
                        ),
                        fix=_KARTOGRAF_FIX,
                    ),
                    "instance": "/api/v1/stores",
                    "code": "missing_dependency",
                    "hint": _KARTOGRAF_FIX,
                    "details": {
                        "reason": "source_unavailable",
                        "source": {
                            "id": "kartograf",
                            "state": "not_installed",
                            "package_version": None,
                            "supported_versions": None,
                            "requirement": _KARTOGRAF_REQUIREMENT,
                        },
                    },
                },
            ]
        },
    )

    type: str = Field(
        description=(
            "The code's entry on the registry page (`ERROR_REGISTRY.md#<code>`)."
        )
    )
    title: str = Field(
        description=(
            "Registry title of the code: English, Polish with `Accept-Language: pl`."
        )
    )
    status: int = Field(description="HTTP status of the code (the registry's).")
    detail: str = Field(
        description=(
            "Description: what and how to fix. English, Polish with"
            " `Accept-Language: pl`."
        )
    )
    instance: str | None = Field(
        default=None, description="The request path that failed."
    )
    code: str = Field(
        description=(
            "Registry code: validation_error, not_found, conflict,"
            " missing_dependency, data_error, store_unavailable, forbidden,"
            " calculation_error, unsupported, unauthorized, method_not_allowed,"
            " rate_limited, internal_error."
        )
    )
    hint: str | None = Field(
        default=None,
        description=(
            "Line telling how to fix it, when known; in the language of `detail`."
        ),
    )
    details: dict[str, Any] | None = Field(
        default=None,
        description="`reason` (the project's cause) and the context of the error.",
    )
    errors: list[dict[str, Any]] | None = Field(
        default=None,
        description=(
            "Invalid values of a request: `pointer` (JSON Pointer, e.g."
            " `/query/limit`), `type` and `message`."
        ),
    )


class StaleStore(BaseModel):
    """A store answered from the index while it is unavailable."""

    model_config = _examples(_STALE_STORE_EXAMPLE)

    store: str = Field(description="Store id.")
    status: StoreStatus = Field(description="`unavailable`.")
    status_at: datetime | None = Field(description="Since when.")
    indexed_at: datetime | None = Field(
        description="End of the last complete pass: the answer's state."
    )
    detail: str | None = Field(description="Why the store is unavailable.")

    @classmethod
    def of(cls, freshness: StoreFreshness) -> Self:
        """Return the model of a store's freshness."""
        return cls(
            store=freshness.store,
            status=freshness.status,
            status_at=freshness.status_at,
            indexed_at=freshness.indexed_at,
            detail=freshness.detail,
        )


class IndexAnswer(BaseModel):
    """An answer from the local index, with the stores it could not refresh."""

    stale: bool = Field(
        description=(
            "True when a store of the answer is unavailable: its rows are as of"
            " the store's `indexed_at`, not proof that files are gone."
        )
    )
    stale_stores: list[StaleStore] = Field(
        description="Unavailable stores of the answer; empty when it is current."
    )


# The lines the data providers' terms require with the data of an answer
# (Nogat DEV §20, A-ADR-055), from ``archiwista.attribution``.
AttributionLines = Annotated[
    list[str],
    Field(
        description=(
            "The lines the terms of the providers of this answer's data require,"
            " verbatim and in Polish whatever `Accept-Language` says, in the"
            " order of Nogat's DEV-20.4 (IMGW-PIB, PMAXTP, ČHMÚ): show them with"
            " the data and carry them into every product made of it. Empty"
            " without such data."
        )
    ),
]
TermsNotice = Annotated[
    list[str],
    Field(
        description=(
            "The links to the IMGW-PIB terms that apply, one line each (DEV-20.7,"
            " ECO-065), shown after `attribution`; empty without IMGW-PIB data."
        )
    ),
]


def staleness(
    freshness: Iterable[StoreFreshness], stores: Collection[str] | None = None
) -> dict[str, Any]:
    """Return the ``stale`` and ``stale_stores`` fields of an index answer.

    Parameters
    ----------
    freshness : Iterable[StoreFreshness]
        Every store's freshness (``IndexQueries.freshness``).
    stores : Collection[str] or None, optional
        Stores the answer covers; all stores when omitted.
    """
    stale = [
        StaleStore.of(item)
        for item in freshness
        if item.stale and (stores is None or item.store in stores)
    ]
    return {"stale": bool(stale), "stale_stores": stale}


# Requests ------------------------------------------------------------------


def _year_range(text: str | None) -> YearRange | None:
    """Parse ``2023``, ``2020-2023``, ``2020-`` or ``-2023``."""
    if text is None:
        return None
    start, dash, end = text.partition("-")
    if not dash:
        return int(start), int(start)
    return (int(start) if start else None), (int(end) if end else None)


def parse_bbox(text: str) -> BBox:
    """Parse ``min_x,min_y,max_x,max_y`` (finite numbers) of a query parameter."""
    parts = text.split(",")
    try:
        values = [float(part) for part in parts]
    except ValueError:
        values = []
    if len(values) != 4 or not all(math.isfinite(value) for value in values):
        raise ValueError(message("api.bbox_invalid"))
    return values[0], values[1], values[2], values[3]


class CommonFilters(BaseModel):
    """Filters shared by the catalog (``/slots``) and the map (``/map/footprints``).

    Unknown parameters are refused (``422``), so a misspelt filter never
    silently widens an answer.
    """

    model_config = ConfigDict(extra="forbid")

    q: str | None = Field(
        default=None,
        description=(
            "Search text; every word must match: the unit (sheet code, TERYT,"
            " KU), file name, segment and product name, version label, survey"
            " work number, campaign or edition (word prefix, diacritics"
            " ignored); a word of 8–64 hex digits also matches the start of a"
            " SHA-256."
        ),
        examples=["N-34-130-D-d-2-4"],
    )
    store: str | None = Field(
        default=None, description="Store id (/stores).", examples=["zespol"]
    )
    product: str | None = Field(
        default=None, description="Product (/products).", examples=["nmt"]
    )
    country: str | None = Field(
        default=None, description="Country code.", examples=["PL"]
    )
    years: str | None = Field(
        default=None,
        description=(
            "Data year (never the download year): `2023`, `2020-2023`, `2020-`"
            " or `-2023`. Rows without a data year never match."
        ),
        examples=["2020-2023"],
        json_schema_extra={"pattern": YEARS_PATTERN},
    )
    unit: str | None = Field(
        default=None,
        description="Exact unit code of the slot: sheet, TERYT or KU.",
        examples=["1465"],
    )
    versions: VersionsMode = Field(
        default="current",
        description=(
            "Rows: `current` versions (slots without one too), `all` versions,"
            " versions of `full_sheet` links, versions `pinned` in projects the"
            " session's principal sees, or `noncurrent_unpinned` (no link, no"
            " project)."
        ),
    )
    status: RowStatus | None = Field(
        default=None,
        description=(
            "Row state: `ok`, `missing`, `no_sidecar`, `unreadable` or `unrecognized`."
        ),
    )
    project: str | None = Field(
        default=None,
        description=(
            "Only versions pinned in this project (`project` of /projects), on"
            " top of `versions` (`pinned` or `all` lists every pinned version,"
            " non-current ones too); a project not visible to the session's"
            " principal is `404`."
        ),
        examples=["raba"],
    )

    @field_validator("years")
    @classmethod
    def _check_years(cls, value: str | None) -> str | None:
        if value is not None and re.fullmatch(YEARS_PATTERN, value) is None:
            raise ValueError(message("api.years_invalid"))
        return value

    def year_range(self) -> YearRange | None:
        """Return ``years`` as an inclusive range with open ends as ``None``."""
        return _year_range(self.years)


class SlotFilters(CommonFilters):
    """Filters and area of ``GET /slots``: the rows of a query on every page.

    The query a pin request names (``POST /projects/{project}/groups``).
    """

    location: LocationFilter = Field(
        default="any",
        description=(
            "Location group: `any`, `with` (an outline — in the area when one is"
            " given — or a whole country) or `none` (no location: shown only in"
            " the catalog). `groups` counts every group whatever is chosen."
        ),
    )
    segment: str | None = Field(
        default=None,
        description=(
            "Store segment, the product's variant (`segments[].segment.path` of"
            " /products): only its rows. A Kartograf segment is"
            " `<product>/<variant>`; each keeps its own current version."
        ),
        examples=["nmt/pl_1992_1m_evrf2007"],
    )
    area_id: str | None = Field(
        default=None,
        description="Area kept by POST /areas; rows meeting it, its countries' files.",
    )
    bbox: str | None = Field(
        default=None,
        description="Area as a rectangle `min_x,min_y,max_x,max_y` in `bbox_crs`.",
        examples=["19.5,49.5,20.5,50.2"],
    )
    bbox_crs: str = Field(
        default=WGS84,
        description=(
            "CRS of `bbox`, e.g. `EPSG:2180`; other than WGS84 it is converted"
            " with the producer's pinned operation."
        ),
    )

    @field_validator("bbox")
    @classmethod
    def _check_bbox(cls, value: str | None) -> str | None:
        if value is not None:
            parse_bbox(value)
        return value

    def bbox_values(self) -> BBox | None:
        """Return ``bbox`` as four numbers."""
        return None if self.bbox is None else parse_bbox(self.bbox)


class CatalogFilters(SlotFilters):
    """Filters, area and page of ``GET /slots`` (catalog and search, SPEC 6.6)."""

    limit: int = Field(
        default=DEFAULT_PAGE_LIMIT,
        ge=1,
        le=MAX_PAGE_LIMIT,
        description="Page size.",
    )
    cursor: str | None = Field(
        default=None, description="`next_cursor` of the previous page of the query."
    )

    def slot_query(self, area: AreaFilter | None) -> SlotQuery:
        """Return the index query of these filters with a resolved area."""
        return SlotQuery(
            q=self.q,
            store=self.store,
            product=self.product,
            segment=self.segment,
            country=self.country,
            years=self.year_range(),
            unit=self.unit,
            location=self.location,
            versions=self.versions,
            status=self.status,
            project=self.project,
            area=area,
            limit=self.limit,
            cursor=self.cursor,
        )


class MapFilters(CommonFilters):
    """A map view and the filters of ``GET /map/footprints``."""

    bbox: str = Field(
        description="The view `min_lon,min_lat,max_lon,max_lat` in WGS84.",
        examples=["19.0,49.5,19.6,49.9"],
    )
    limit: int = Field(
        default=MAP_FOOTPRINT_LIMIT,
        ge=1,
        le=MAP_FOOTPRINT_LIMIT,
        description="Most outlines returned; above it the view is a grid.",
    )
    grid_columns: int = Field(
        default=DEFAULT_GRID_COLUMNS,
        ge=1,
        le=MAX_GRID_COLUMNS,
        description="Columns of the aggregation grid (rows follow the view's shape).",
    )

    @field_validator("bbox")
    @classmethod
    def _check_bbox(cls, value: str) -> str:
        parse_bbox(value)
        return value

    def map_query(self) -> MapQuery:
        """Return the index query of this view."""
        return MapQuery(
            bbox=parse_bbox(self.bbox),
            q=self.q,
            store=self.store,
            product=self.product,
            country=self.country,
            years=self.year_range(),
            unit=self.unit,
            versions=self.versions,
            status=self.status,
            project=self.project,
            limit=self.limit,
            grid_columns=self.grid_columns,
        )


class SheetFilters(BaseModel):
    """A map view and the sheet grid of ``GET /map/sheets``."""

    model_config = ConfigDict(extra="forbid")

    bbox: str = Field(
        description="The view `min_lon,min_lat,max_lon,max_lat` in WGS84.",
        examples=["19.0,49.5,19.6,49.9"],
    )
    system: str = Field(
        description="Sheet system of the producer, e.g. Kartograf's `1992` or `2000`.",
        examples=["1992"],
    )
    scale: str = Field(description="Sheet scale, e.g. `1:10000`.", examples=["1:10000"])
    producer: str = Field(
        default="kartograf", description="Producer whose sheet grid is drawn."
    )

    @field_validator("bbox")
    @classmethod
    def _check_bbox(cls, value: str) -> str:
        parse_bbox(value)
        return value

    def bbox_values(self) -> BBox:
        """Return the view as four numbers."""
        return parse_bbox(self.bbox)


# Catalog -------------------------------------------------------------------


class Segment(BaseModel):
    """A store segment (product variant) with the producer's name for it."""

    model_config = _examples(_SEGMENT_EXAMPLE)

    path: str | None = Field(
        description="Segment path in the store; null for a producer without segments."
    )
    label: str = Field(
        description="Producer's human-readable name of the segment, in Polish."
    )
    producer: str = Field(description="Producer id, e.g. `kartograf`.")
    product: str | None = Field(description="Product, e.g. `nmt`.")
    product_name: str | None = Field(
        description=(
            "Name of the product, in the language of the request; null for a segment"
            " not recognised or a producer whose products Archiwista does not name."
        )
    )
    country: str | None = Field(description="Country code, e.g. `PL`.")
    dataset_key: str | None = Field(description="Producer's source key.")
    known: bool = Field(description="Whether the producer recognises the segment.")

    @classmethod
    def of(cls, segment: SegmentRef) -> Self:
        """Return the model of an indexed segment."""
        return cls(
            path=segment.segment,
            label=segment.name,
            producer=segment.producer,
            product=segment.product,
            product_name=product_name(segment.producer, segment.product),
            country=segment.country,
            dataset_key=segment.dataset_key,
            known=segment.known,
        )


class Location(BaseModel):
    """Where a file is (A-ADR-022): an outline, a whole country, or nowhere."""

    model_config = _examples(
        _LOCATION_EXAMPLE, {"kind": "none", "reason": "no_source", "source": None}
    )

    kind: LocationKind = Field(description="`footprint`, `country` or `none`.")
    reason: str | None = Field(
        description=(
            "Why `none`: `no_source` (no outline), `unreadable`, `pending` (not"
            " computed yet) or `no_current` (no current version)."
        )
    )
    source: str | None = Field(
        description="Origin of a footprint: `request`, `sheet`, `header` or `unit`."
    )

    @classmethod
    def of(cls, location: LocationRef) -> Self:
        """Return the model of a location."""
        return cls(kind=location.kind, reason=location.reason, source=location.source)


class Crs(BaseModel):
    """Coordinate reference systems of a version."""

    model_config = _examples({"horizontal": "EPSG:2180", "vertical": "EPSG:9651"})

    horizontal: str | None
    vertical: str | None


class Pin(BaseModel):
    """A group of a project pinning a version (``Przypięta w: Raba (NMT 2023)``)."""

    model_config = _examples(_PIN_EXAMPLE)

    project: str = Field(description="Project id, as in /projects/{project}.")
    name: str = Field(description="Project name.")
    group: str = Field(description="Group of the project that pins the version.")
    sha256: str = Field(description="Content the project pinned.")
    state: PinState = Field(
        description=(
            "`ok`; `missing` (not in the store); `sha256_mismatch` (other"
            " content); `unknown` (the project's store is not configured)."
        )
    )

    @classmethod
    def of(cls, pin: PinRef) -> Self:
        """Return the model of a pin."""
        return cls(
            project=pin.project_key,
            name=pin.project,
            group=pin.group,
            sha256=pin.sha256,
            state=pin.state,
        )


class Version(BaseModel):
    """A version of a file: an immutable copy under `versions/`."""

    model_config = _examples(_VERSION_EXAMPLE)

    path: str = Field(description="Version path in the store.")
    ref: str = Field(
        description=(
            "Reference of the version (`version:<store>:<path>`) for its"
            " previews, `archiwista preview show` and comparisons; copy it, never"
            " build it."
        )
    )
    label: str | None = Field(description="Version label, e.g. `2025-04-26_82710`.")
    label_source: str | None = Field(
        description="What the label is: `campaign`, `edition` or `downloaded`."
    )
    data_year: int | None = Field(
        description="Year of the data (flight, edition) — never the download year."
    )
    data_date: date | None = Field(description="Date of the data.")
    downloaded_at: datetime | None = Field(description="When it was downloaded.")
    sha256: str | None
    size_bytes: int | None
    full_sheet: bool | None = Field(
        description="Producer's claim that the sheet is complete."
    )
    resolution: str | None = Field(
        description="Resolution of a raster, as the producer writes it, e.g. `1m`."
    )
    crs: Crs
    is_current: bool = Field(description="Held by the slot's standard path.")
    is_full_sheet: bool = Field(description="Held by the slot's `full_sheet/` link.")
    state: VersionState = Field(description="`present` or `missing` from the store.")
    missing_since: datetime | None
    location: Location
    pinned_by: list[Pin] = Field(
        description="Pins of projects the session's principal sees."
    )
    tier: str | None = Field(
        description=(
            "The tier of data that are not the verified archive, as the sidecar"
            " records it (Obserwator: `telemetry` or `operational`, unverified"
            " data); `null` for verified data and a producer without tiers."
        )
    )
    publication: str | None = Field(
        description=(
            "The publication state of the version's source when it was written, as"
            " the sidecar records it (`public` or `private`); `null` when it"
            " records none (public). Signed-in people may download a private"
            " version."
        )
    )

    @classmethod
    def of(cls, version: VersionSummary, store: str) -> Self:
        """Return the model of an indexed version of ``store``."""
        return cls(
            path=version.path,
            ref=version_ref(store, version.path),
            label=version.label,
            label_source=version.label_source,
            data_year=version.data_year,
            data_date=version.data_date,
            downloaded_at=version.downloaded_at,
            sha256=version.sha256,
            size_bytes=version.size_bytes,
            full_sheet=version.full_sheet,
            resolution=version.resolution,
            crs=Crs(horizontal=version.horizontal_crs, vertical=version.vertical_crs),
            is_current=version.is_current,
            is_full_sheet=version.is_full_sheet,
            state=version.state,
            missing_since=version.missing_since,
            location=Location.of(version.location),
            pinned_by=[Pin.of(pin) for pin in version.pinned_by],
            tier=version.tier,
            publication=version.publication,
        )


class SlotItem(BaseModel):
    """A catalog row: a slot (a file's place) with the version the query chose."""

    model_config = _examples(_SLOT_ITEM_EXAMPLE)

    store: str = Field(description="Store id.")
    slot: str = Field(description="Slot path (the standard path) in the store.")
    name: str = Field(description="File name.")
    segment: Segment
    unit: str | None = Field(description="Unit code: sheet, TERYT or KU.")
    product: str | None
    country: str | None
    status: RowStatus = Field(
        description="`ok`, `missing`, `no_sidecar`, `unreadable` or `unrecognized`."
    )
    location: Location
    version: Version | None = Field(
        description="The row's version; null for a slot without a current one."
    )
    versions_count: int = Field(description="Versions of the slot in the index.")

    @classmethod
    def of(cls, row: SlotRow) -> Self:
        """Return the model of a catalog row."""
        return cls(
            store=row.store,
            slot=row.slot,
            name=row.name,
            segment=Segment.of(row.segment),
            unit=row.unit,
            product=row.product,
            country=row.country,
            status=row.status,
            location=Location.of(row.location),
            version=(
                None if row.version is None else Version.of(row.version, row.store)
            ),
            versions_count=row.versions_count,
        )


class LocationGroups(BaseModel):
    """Rows per location group over the whole result, whatever `location` is."""

    model_config = _examples({"footprint": 412, "country": 3, "none": 27})

    footprint: int = Field(description="With an outline (in the area, with one).")
    country: int = Field(description="Whole-country files (of the area's countries).")
    none: int = Field(description="Without location: shown only in the catalog.")

    @classmethod
    def of(cls, counts: LocationCounts) -> Self:
        """Return the model of location group counts."""
        return cls(footprint=counts.footprint, country=counts.country, none=counts.none)


class CatalogPage(IndexAnswer):
    """A page of catalog rows; `next_cursor` continues it (keyset pagination)."""

    model_config = _examples(
        {
            "items": [_SLOT_ITEM_EXAMPLE],
            "next_cursor": "WzEsImU1Y2Y0…",
            "groups": {"footprint": 412, "country": 3, "none": 27},
            "attribution": [],
            "terms_notice": [],
            **_FRESH,
        }
    )

    items: list[SlotItem]
    next_cursor: str | None = Field(
        description=(
            "Opaque cursor of the next page of the same query; null on the last"
            " page. A cursor of other filters is rejected (422)."
        )
    )
    groups: LocationGroups
    attribution: AttributionLines = Field(
        description=(
            "The lines the terms of the providers of the page's versions require"
            " (Nogat DEV §20), merged in the standard's order; empty when no"
            " row's producer names its data's origin."
        )
    )
    terms_notice: TermsNotice

    @classmethod
    def of(cls, page: SlotPage, lines: Attribution, freshness: dict[str, Any]) -> Self:
        """Return the model of a catalog page with the lines of its versions."""
        return cls(
            items=[SlotItem.of(row) for row in page.items],
            next_cursor=page.next_cursor,
            groups=LocationGroups.of(page.groups),
            **lines.fields(),
            **freshness,
        )


class CopyPath(BaseModel):
    """Where the file is on this computer and on aliased ones (SPEC 4.6).

    `personal` is the person's own: their path aliases (`GET /preferences`)
    change only the paths shown and copied, never how the server reaches a
    file (SPEC 10.2).
    """

    model_config = _examples(_COPY_PATH_EXAMPLE)

    local: str = Field(description="Absolute path on this computer.")
    aliases: list[str] = Field(
        description="The same file as mounted on other computers (path aliases)."
    )
    personal: str | None = Field(
        description=(
            "The path through the first of the person's own path aliases whose"
            " prefix on the server holds it (`path_aliases` of `GET"
            " /preferences`); `null` without one."
        )
    )


class Issue(BaseModel):
    """A visible store or project problem with a fix instruction."""

    model_config = _examples(_ISSUE_EXAMPLE)

    code: str = Field(
        description=(
            "Stable code: missing_sidecar, invalid_sidecar, unknown_segment,"
            " legacy_campaigns, stale_incoming, link_mismatch, orphan_sidecar,"
            " missing_pin, pin_sha256_mismatch, invalid_project_file,"
            " unsupported_project_schema, unknown_store, area_missing,"
            " area_changed, area_invalid…"
        )
    )
    message: str = Field(description="What is wrong.")
    instruction: str = Field(description="How a person fixes it.")
    path: str | None = Field(description="Store-relative path concerned.")
    segment: str | None
    slot: str | None
    project: str | None = Field(description="Project id of a project problem.")
    group: str | None = Field(description="Group of a project's pin problem.")
    origin: Literal["scan", "check"] | None = Field(
        description="Found by a scan or by a check job."
    )
    first_seen_at: datetime | None

    @classmethod
    def of(cls, problem: Problem) -> Self:
        """Return the model of a problem."""
        return cls(
            code=problem.code,
            message=problem.message,
            instruction=problem.instruction,
            path=problem.path,
            segment=problem.segment,
            slot=problem.slot,
            project=problem.project,
            group=problem.group,
            origin=problem.origin,
            first_seen_at=problem.first_seen_at,
        )


class SlotCard(IndexAnswer):
    """File card: every version of a slot, current and full sheet, pins, problems."""

    model_config = _examples(
        {
            "store": _STORE,
            "slot": _SLOT,
            "name": "N-34-130-D-d-2-4.asc",
            "segment": _SEGMENT_EXAMPLE,
            "unit": "N-34-130-D-d-2-4",
            "product": "nmt",
            "country": "PL",
            "status": "ok",
            "current": _VERSION,
            "full_sheet": _VERSION,
            "paths": {
                "local": f"/srv/data/kartograf/data/{_SLOT}",
                "aliases": [
                    "Z:\\kartograf\\data\\nmt\\pl_1992_1m_evrf2007\\N-34\\130\\D\\d"
                    "\\2\\4\\N-34-130-D-d-2-4.asc"
                ],
                "personal": None,
            },
            "versions": [
                {
                    **_VERSION_EXAMPLE,
                    "path": _OLDER,
                    "label": "2019-07-12_41022",
                    "data_year": 2019,
                    "data_date": "2019-07-12",
                    "is_current": False,
                    "is_full_sheet": False,
                },
                _VERSION_EXAMPLE,
            ],
            "problems": [],
            **_FRESH,
        }
    )

    store: str
    slot: str
    name: str
    segment: Segment
    unit: str | None
    product: str | None
    country: str | None
    status: RowStatus
    current: str | None = Field(description="Path of the current version.")
    full_sheet: str | None = Field(description="Path of the `full_sheet/` version.")
    paths: CopyPath | None = Field(
        description="Copy path of the standard path; null if the store is gone."
    )
    versions: list[Version] = Field(description="Every version, by path.")
    problems: list[Issue]

    @classmethod
    def of(
        cls,
        detail: SlotDetail,
        problems: Sequence[Problem],
        paths: CopyPath | None,
        freshness: dict[str, Any],
    ) -> Self:
        """Return the model of a file card."""
        return cls(
            store=detail.store,
            slot=detail.slot,
            name=detail.name,
            segment=Segment.of(detail.segment),
            unit=detail.unit,
            product=detail.product,
            country=detail.country,
            status=detail.status,
            current=detail.current,
            full_sheet=detail.full_sheet,
            paths=paths,
            versions=[Version.of(item, detail.store) for item in detail.versions],
            problems=[Issue.of(problem) for problem in problems],
            **freshness,
        )


class VersionCard(IndexAnswer):
    """Every indexed value of one version, its raw sidecar and copy path."""

    model_config = _examples(
        {
            "store": _STORE,
            "slot": _SLOT,
            "ref": f"version:{_STORE}:{_VERSION}",
            "segment": _SEGMENT_EXAMPLE,
            "version": _VERSION_EXAMPLE,
            "dataset": "pl.gugik.nmt_1m",
            "dataset_key": "pl.gugik.nmt_1m",
            "product": "nmt",
            "country": "PL",
            "unit": "N-34-130-D-d-2-4",
            "campaign": "82710",
            "survey_work_id": "GK-FOTO.6201.11.2025",
            "edition": None,
            "coverage": 1.0,
            "parent_request": None,
            "license": "cc-by-4.0",
            "attribution": ["Główny Urząd Geodezji i Kartografii"],
            "terms_notice": [],
            "source_files": [],
            "members": ["N-34-130-D-d-2-4.asc"],
            "resolution": "1m",
            "nodata": -9999.0,
            "native_crs": "EPSG:2180",
            "footprint": _POLYGON,
            "has_meta": True,
            "paths": _COPY_PATH_EXAMPLE,
            "sidecar": {"schema": "kartograf-meta/1", "sha256": _SHA256},
            **_FRESH,
        }
    )

    store: str
    slot: str
    ref: str = Field(description="Reference of the version (`version:<store>:<path>`).")
    segment: Segment
    version: Version
    dataset: str | None
    dataset_key: str | None
    product: str | None
    country: str | None
    unit: str | None
    campaign: str | None
    survey_work_id: str | None = Field(description="Survey work (request) number.")
    edition: str | None
    coverage: float | None = Field(description="Share of the sheet with data, 0–1.")
    parent_request: str | None = Field(
        description=(
            "Key of the producer request; files of one request: /requests/{key}."
        )
    )
    license: str | None
    attribution: AttributionLines = Field(
        description=(
            "The lines the terms of the version's provider require (Nogat DEV"
            " §20), verbatim; for a producer that does not name its data's origin"
            " the attribution its sidecar gives (`license.attribution`), else"
            " empty."
        )
    )
    terms_notice: TermsNotice
    source_files: list[str] = Field(
        description="Store paths of the input versions of a derived file."
    )
    members: list[str] = Field(
        description=(
            "Names of the version's files, the main one first: the `member` of"
            " its download. More than one for a file kept as several (a Shapefile)."
        )
    )
    resolution: str | None
    nodata: float | None
    native_crs: str | None = Field(description="CRS of the native outline.")
    footprint: Geometry | None = Field(description="Outline: GeoJSON in WGS84.")
    has_meta: bool = Field(description="Whether a readable sidecar was indexed.")
    paths: CopyPath | None = Field(
        description="Copy path of this version; null if the store is gone."
    )
    sidecar: dict[str, Any] | None = Field(
        description="The producer's raw sidecar, unchanged; null without one."
    )

    @classmethod
    def of(
        cls,
        detail: VersionDetail,
        sidecar: dict[str, Any] | None,
        paths: CopyPath | None,
        lines: Attribution,
        freshness: dict[str, Any],
    ) -> Self:
        """Return the model of a version with the lines its data carry."""
        return cls(
            store=detail.store,
            slot=detail.slot,
            ref=version_ref(detail.store, detail.summary.path),
            segment=Segment.of(detail.segment),
            version=Version.of(detail.summary, detail.store),
            dataset=detail.dataset,
            dataset_key=detail.dataset_key,
            product=detail.product,
            country=detail.country,
            unit=detail.unit,
            campaign=detail.campaign,
            survey_work_id=detail.survey_work_id,
            edition=detail.edition,
            coverage=detail.coverage,
            parent_request=detail.parent_request,
            license=detail.license,
            **lines.fields(),
            source_files=list(detail.source_files),
            members=version_members(detail.summary.path, sidecar),
            resolution=detail.resolution,
            nodata=detail.nodata,
            native_crs=detail.native_crs,
            footprint=detail.footprint,
            has_meta=detail.has_meta,
            paths=paths,
            sidecar=sidecar,
            **freshness,
        )


class RequestFile(BaseModel):
    """A file of one producer request (e.g. both sides of a border)."""

    model_config = _examples(_REQUEST_FILE_EXAMPLE)

    store: str
    slot: str
    version: str = Field(description="Version path.")
    segment: str | None
    country: str | None
    label: str | None
    is_current: bool

    @classmethod
    def of(cls, member: GroupMember) -> Self:
        """Return the model of a request's file."""
        return cls(
            store=member.store,
            slot=member.slot,
            version=member.path,
            segment=member.segment,
            country=member.country,
            label=member.label,
            is_current=member.is_current,
        )


class RequestFiles(IndexAnswer):
    """Files of one producer request (``parent_request``)."""

    model_config = _examples(
        {
            "parent_request": '{"bbox":[18.5,49.6,18.9,49.8],"bbox_crs":"EPSG:4326"}',
            "items": [_REQUEST_FILE_EXAMPLE],
            **_FRESH,
        }
    )

    parent_request: str
    items: list[RequestFile]


class ProductSegment(BaseModel):
    """An indexed segment (variant) of a product in one store."""

    model_config = _examples(
        {
            "store": _STORE,
            "segment": _SEGMENT_EXAMPLE,
            "slots": 31000,
            "versions": 52000,
            "resolution": "1m",
            "crs": {"horizontal": "EPSG:2180", "vertical": "EPSG:9651"},
        }
    )

    store: str
    segment: Segment
    slots: int
    versions: int
    resolution: str | None = Field(
        description=(
            "The variant's resolution: what most of the segment's versions give"
            " (one segment is one variant), e.g. `1m`."
        )
    )
    crs: Crs = Field(
        description="The variant's coordinate systems, as most of its versions give."
    )


class Product(BaseModel):
    """An indexed product with its segments; names come from the producer."""

    model_config = _examples(_PRODUCT_EXAMPLE)

    product: str | None = Field(
        description="Product, e.g. `nmt`; null for segments not recognised."
    )
    name: str | None = Field(
        default=None,
        description=(
            "Name of the product, in the language of the request (`nmt`: `Digital"
            " terrain model`, `Numeryczny model terenu`); null when its producer"
            " names none, and the product is named after its biggest segment."
        ),
    )
    countries: list[str]
    slots: int
    versions: int
    segments: list[ProductSegment]

    @classmethod
    def of(cls, product: ProductSummary, name: str | None = None) -> Self:
        """Return the model of an indexed product with the producer's name."""
        return cls(
            product=product.product,
            name=name,
            countries=list(product.countries),
            slots=product.slots,
            versions=product.versions,
            segments=[
                ProductSegment(
                    store=item.store,
                    segment=Segment.of(item.segment),
                    slots=item.slots,
                    versions=item.versions,
                    resolution=item.resolution,
                    crs=Crs(horizontal=item.horizontal_crs, vertical=item.vertical_crs),
                )
                for item in product.segments
            ],
        )


class ProductList(IndexAnswer):
    """Products in the index: only what was scanned, nothing guessed."""

    model_config = _examples(
        {
            "items": [_PRODUCT_EXAMPLE],
            **_FRESH,
        }
    )

    items: list[Product]


# Map -----------------------------------------------------------------------


class Footprint(BaseModel):
    """One outline drawn on the map."""

    model_config = _examples(_FOOTPRINT_EXAMPLE)

    store: str
    slot: str
    version: str
    segment: str | None
    product: str | None
    label: str | None
    data_year: int | None
    source: str | None = Field(description="Origin of the outline.")
    geometry: Geometry = Field(description="GeoJSON in WGS84.")

    @classmethod
    def of(cls, footprint: MapFootprint) -> Self:
        """Return the model of a map footprint."""
        return cls(
            store=footprint.store,
            slot=footprint.slot,
            version=footprint.version,
            segment=footprint.segment,
            product=footprint.product,
            label=footprint.label,
            data_year=footprint.data_year,
            source=footprint.source,
            geometry=footprint.geometry,
        )


class Cell(BaseModel):
    """Number of footprints (by their centre) or stations in one grid cell (WGS84)."""

    model_config = _examples(
        {
            "min_lon": 19.0,
            "min_lat": 49.5,
            "max_lon": 19.25,
            "max_lat": 49.66,
            "count": 412,
        }
    )

    min_lon: float
    min_lat: float
    max_lon: float
    max_lat: float
    count: int

    @classmethod
    def of(cls, cell: GridCell) -> Self:
        """Return the model of a grid cell."""
        return cls(
            min_lon=cell.min_lon,
            min_lat=cell.min_lat,
            max_lon=cell.max_lon,
            max_lat=cell.max_lat,
            count=cell.count,
        )


class MapView(IndexAnswer):
    """Footprints of a map view or, above `limit`, their grid."""

    model_config = _examples(
        {
            "total": 2,
            "aggregated": False,
            "items": [_FOOTPRINT_EXAMPLE],
            "cells": [],
            "groups": {"footprint": 412, "country": 3, "none": 27},
            "extent": [19.6875, 49.875, 19.75, 49.90625],
            **_FRESH,
        }
    )

    total: int = Field(description="Footprints in the view.")
    aggregated: bool = Field(description="True: `cells` instead of `items`.")
    items: list[Footprint]
    cells: list[Cell]
    groups: LocationGroups = Field(
        description=(
            "Catalog counts of the same filters without the view: `none` is the"
            " 'files without outline' counter leading to the catalog."
        )
    )
    extent: list[float] | None = Field(
        description=(
            "`[min_lon, min_lat, max_lon, max_lat]` (WGS84) of every footprint"
            " counted in `total`, whole where it reaches out of the view; `null`"
            " without any. With the world as the view, what a map frames to show"
            " all the data the filters match (A-ADR-064)."
        ),
        min_length=4,
        max_length=4,
    )

    @classmethod
    def of(cls, page: FootprintPage, freshness: dict[str, Any]) -> Self:
        """Return the model of a map view."""
        return cls(
            total=page.total,
            aggregated=page.aggregated,
            items=[Footprint.of(item) for item in page.items],
            cells=[Cell.of(cell) for cell in page.cells],
            groups=LocationGroups.of(page.groups),
            extent=None if page.extent is None else list(page.extent),
            **freshness,
        )


class Sheet(BaseModel):
    """A sheet of a map sheet grid with its zone and outline."""

    model_config = _examples(
        {"sheet": "N-34-130-D-d-2-4", "zone": None, "geometry": _POLYGON}
    )

    sheet: str = Field(description="Sheet code (godło).")
    zone: int | None = Field(
        description=(
            "Zone of the sheet in its system: the PL-2000 zone (5-8) of the powiats"
            " it lies over; `null` in a system without zones (PL-1992)."
        )
    )
    geometry: Geometry = Field(
        description=(
            "GeoJSON Polygon or MultiPolygon in WGS84: the sheet, or the part of a"
            " PL-2000 sheet inside its zone where a zone boundary cuts it, so the"
            " sheets of two zones never overlap."
        )
    )


class SheetList(BaseModel):
    """Sheets of a sheet system and scale in a map view."""

    model_config = _examples(
        {
            "producer": "kartograf",
            "system": "1992",
            "scale": "1:10000",
            "status": "available",
            "items": [
                {"sheet": "N-34-130-D-d-2-4", "zone": None, "geometry": _POLYGON}
            ],
        }
    )

    producer: str
    system: str
    scale: str
    status: Literal["available", "unsupported"] = Field(
        description="`unsupported` for a producer without sheet grids."
    )
    items: list[Sheet]


# Sources, stores and health ------------------------------------------------


class SourceInfo(BaseModel):
    """A producer plugin: state, versions, schemas and how to fix it (SPEC 5.8)."""

    model_config = _examples(
        _SOURCE_EXAMPLE,
        {
            "producer": "obserwator",
            "status": "not_installed",
            "package_version": None,
            "supported_versions": None,
            "schemas": [],
            "detail": message("plugin.module_missing", "en", module="obserwator"),
            "message": with_detail(
                message("doctor.source_not_installed", "en", producer="obserwator"),
                message("plugin.module_missing", "en", module="obserwator"),
            ),
            "fix": message(
                "fix.install",
                "en",
                requirement=(
                    "archiwista[obserwator] @ "
                    "git+https://github.com/Daldek/Archiwista@v<version>"
                ),
            ),
        },
    )

    producer: str
    status: SourceStatus = Field(
        description="`available`, `not_installed`, `incompatible` or `error`."
    )
    package_version: str | None = Field(description="Installed producer library.")
    supported_versions: str | None = Field(description="Supported range (PEP 440).")
    schemas: list[str] = Field(description="Schemas the plugin reads.")
    detail: str | None
    message: str = Field(description="Description of the state.")
    fix: str | None = Field(description="Fix; null when available.")

    @classmethod
    def of(cls, state: SourceState, message: str, fix: str | None) -> Self:
        """Return the model of a plugin's state with its description."""
        return cls(
            producer=state.producer,
            status=state.status,
            package_version=state.package_version,
            supported_versions=state.supported_versions,
            schemas=list(state.schemas),
            detail=state.detail,
            message=message,
            fix=fix,
        )


class DefaultRootInfo(BaseModel):
    """The directory a producer uses for a root of a store when a call names none."""

    model_config = _examples(_DEFAULT_ROOT_EXAMPLE)

    path: str = Field(description="The directory; it may not exist.")
    source: DefaultRootSource = Field(
        description=(
            "Where the producer's settings found it: `default` (under the data"
            " directory), `env` (an environment variable), `dotenv` (the same"
            " variable in a `.env` file) or `file` (`nogat.toml`)."
        )
    )
    name: str | None = Field(
        description="The variable or the table that gave it; null for the default."
    )
    exists: bool = Field(description="Whether it is a directory.")
    marked: bool = Field(
        description=(
            "Whether it holds the producer's marker of that root: a store, or a"
            " data root."
        )
    )
    message: str = Field(description="Description of the root.")

    @classmethod
    def of(cls, root: DefaultRoot, message: str) -> Self:
        """Return the model of a producer's default root with its description."""
        return cls(
            path=str(root.path),
            source=root.source,
            name=root.name,
            exists=root.exists,
            marked=root.marked,
            message=message,
        )


class SourceListItem(SourceInfo):
    """A producer plugin of ``GET /sources``: its state and its default roots."""

    model_config = _examples(_LISTED_SOURCE_EXAMPLE)

    default_root: DefaultRootInfo | None = Field(
        description=(
            "The directory the producer uses for a store when a call names none"
            " (Obserwator's raw root): when it exists with its marker and the"
            " settings take the default store, it is a directory of that store"
            " (`GET /settings`, `derived`; ADR-066). Null when the plugin is not"
            " available or the producer has no such directory."
        )
    )
    default_data_root: DefaultRootInfo | None = Field(
        description=(
            "The directory the producer uses for its data root when a call names"
            " none (Obserwator's series, station catalogs and analyses,"
            " A-ADR-056), of the default store as `default_root`. Null when the"
            " plugin is not available or the producer keeps no data root."
        )
    )
    availability: list[str] = Field(
        description=(
            "Products whose availability at the source the producer checks"
            " (`POST /availability`), in its order; empty when the plugin is not"
            " available or checks none."
        )
    )
    availability_names: dict[str, str] = Field(
        description=(
            "Name of each product of `availability`, in the language of the request;"
            " the product itself when its producer names none."
        )
    )

    @classmethod
    def listed(
        cls,
        info: SourceInfo,
        root: DefaultRootInfo | None,
        data_root: DefaultRootInfo | None,
        availability: Mapping[str, str],
    ) -> Self:
        """Return the listing of a plugin: its state, default roots and products."""
        return cls(
            **info.model_dump(),
            default_root=root,
            default_data_root=data_root,
            availability=list(availability),
            availability_names=dict(availability),
        )


class SourceList(BaseModel):
    """Every registered producer plugin, ordered by producer."""

    model_config = _examples({"items": [_LISTED_SOURCE_EXAMPLE]})

    items: list[SourceListItem]


class Progress(BaseModel):
    """Progress of a job: its last progress event."""

    model_config = _examples({"current": 26, "total": 41})

    current: int
    total: int


class Job(BaseModel):
    """A background job next to a store's state."""

    model_config = _examples(_JOB_EXAMPLE)

    id: str
    kind: str = Field(description="`scan`, `footprints` or `link_check`.")
    state: str = Field(
        description="`queued`, `running`, `succeeded`, `failed` or `interrupted`."
    )
    actor: str = Field(description="Who started it (`local`, an account, an agent).")
    created_at: datetime
    started_at: datetime | None
    finished_at: datetime | None
    progress: Progress | None

    @classmethod
    def of(cls, job: JobRef) -> Self:
        """Return the model of a job."""
        return cls(
            id=job.id,
            kind=job.kind,
            state=job.state,
            actor=job.actor,
            created_at=job.created_at,
            started_at=job.started_at,
            finished_at=job.finished_at,
            progress=None
            if job.progress is None
            else Progress(current=job.progress[0], total=job.progress[1]),
        )


# Background jobs -----------------------------------------------------------


class JobFailure(BaseModel):
    """Why a job did not succeed: a registry code, a detail, the reason."""

    model_config = _examples(
        _JOB_FAILURE_EXAMPLE,
        {
            "code": "conflict",
            "detail": message(
                "snapshot.blocked_read_only_folder",
                "en",
                path=f"/srv/data/raba/{ENGLISH.data}/{ENGLISH.snapshots}",
            ),
            "hint": None,
            "details": {"reason": "snapshot_blocked", "blocked_by": "read_only_folder"},
        },
    )

    code: str = Field(
        description=(
            "Code of the shared error registry, as in a problem: `not_found`,"
            " `conflict`, `forbidden`, `unsupported`, `data_error`,"
            " `store_unavailable`, `missing_dependency`, `cancelled` or"
            " `internal_error`. The job's own cause is `details.reason`."
        )
    )
    detail: str = Field(
        description=(
            "Description in the language of the request; for a crashed worker it"
            " names the job log."
        )
    )
    hint: str | None = Field(
        description="Line telling how to fix it; null when no fix is known."
    )
    details: dict[str, Any] = Field(
        description=(
            "`reason`, the job's own cause, and the context. Reasons:"
            " `store_unreadable`, or the producer's refusal of the directory"
            " (`no_marker`, `unsupported_marker`, `foreign_store`, `not_a_store`,"
            " `wrong_root`; the `hint` has the command) (`store_unavailable`);"
            " `source_unavailable`"
            " or `source_incompatible` (a plugin; `details.source` and the fix),"
            " `own_reader_failed` and `renderer_not_started` (`missing_dependency`);"
            " `offline_mode` and"
            " `snapshot_blocked` (`conflict`; `details.blocked_by`:"
            " `folder_invalid`, `read_only_folder`, `insufficient_space` or"
            " `file_missing`); of a snapshot `inconsistent_copy` and"
            " `target_exists` (`conflict`), `checksum_mismatch` and"
            " `integrity_failed` (`data_error`); `path_outside_root`"
            " (`forbidden`); `kartograf_error` (`<package>_error`, a"
            " producer's own error, `data_error` or the producer's code;"
            " `details.kartograf`); `no_commands` (`unsupported`: the producer"
            " offers no actions); `run_failed` (no unit of a run, or no task of a"
            " project's download, succeeded: the code of the first failure,"
            " `details.task` the first failed task of a project); `check_failed`"
            " (`source_unavailable`: the source could be asked about nothing);"
            " `project_locked` (`conflict`: the lock of a project's manifest"
            " stays, `details.lock`) and `unknown_store` (`conflict`: the"
            " project's manifest names no configured store); `interrupted`"
            " (`cancelled`: the server stopped, safe to retry); `worker_crashed`"
            " and `protocol_error` (`internal_error`). None for `not_found`,"
            " `cancelled` and `internal_error`."
        )
    )


# The members of a project job's result with a row for each pin or call.
_PIN_ROWS = frozenset({"pins", "added", "calls"})


class JobDetail(BaseModel):
    """A background job: what it does, who asked, how far it got, how it ended.

    Its events (progress, notices, changes of state) stream from
    `GET /jobs/{job_id}/events`. A job only of projects the session does not
    see is listed `hidden` with its kind, store, who, state, times and
    progress counts, and answers `404` at its own address; a `preview` job
    lists only the refs (and failures) of visible projects, with whole counts.
    """

    model_config = _examples(_JOB_DETAIL_EXAMPLE, _JOB_FAILED_EXAMPLE)

    id: str = Field(description="Job id.")
    kind: JobKind = Field(
        description=(
            "`scan` (index the store), `footprints` (unit outlines over the"
            " network), `link_check` (which version a slot's link holds),"
            " `preview` (build local previews of files), `own_scan` (scan the"
            " projects' own data folders), `snapshot` (a snapshot of an"
            " own-data file), `availability` (what the source has for an"
            " area and a product, over the network), `check` (what a run of"
            " a producer's command would do in the store, over the network),"
            " `download` (a run of a producer's command in the store, over the"
            " network), `preview_warm`"
            " (the first look at current versions prepared in the preview"
            " cache ahead), or a job over a project's groups (A-ADR-049):"
            " `project_verify` (the pinned files hashed in the store),"
            " `project_check` (the pins compared with the source, over the"
            " network), `project_repin` (a group pinned anew to the source's"
            " newer versions) or `project_restore` (the missing pins downloaded"
            " again)."
        )
    )
    state: JobState = Field(
        description=(
            "`queued`, `running`, then `succeeded`, `partial` (part of its"
            " units failed: `result` names them), `failed`, `interrupted` (the"
            " server stopped meanwhile; safe to retry) or `cancelled`."
        )
    )
    actor: str = Field(
        description=(
            "Who started it: `local` or an account; an agent acts as the"
            " account that minted its token."
        )
    )
    actor_kind: PrincipalKind = Field(
        description=(
            "How: `local_owner` (the computer's owner), `user` (an account),"
            " `agent` (with a token `actor` issued) or `scheduler` (scheduled"
            " scans, for the owner)."
        )
    )
    session: str | None = Field(
        description=(
            "Label of the session it was started in (`label` of GET"
            " /api/v1/session); `null` at the terminal and for the scheduler."
        )
    )
    store: str | None = Field(
        description=(
            "Store id; `null` for `preview`, `own_scan`, `snapshot`,"
            " `availability` and `preview_warm` (its `params.store`)."
        )
    )
    params: dict[str, Any] = Field(
        description=(
            "`scan`: `mode` and `segment`; `link_check`: `slot`; `footprints`:"
            " none; `preview`: `refs`, their `contents` and `force`; `own_scan`:"
            " `project` (none: every project); `snapshot`: `project`, `file_id`"
            " and `note`; `availability`: `area_id`, `producer`, `product` and"
            " `force`; `check`: `producer` and `calls` (each `command` and"
            " `options`, in their order); `download`: those and `plan_job` (the"
            " `check` job whose plans it runs, or `null`);"
            " `preview_warm`: `store`, `product`, `segment`, `project`,"
            " `area_id` and `since` (each `null` when not given; `since` only"
            " from the warm-up after a scan); the `project_*` kinds: `project`"
            " and `groups` (`null`: every group), `project_repin` and"
            " `project_restore` also `plan_job` (the `project_check` job whose"
            " plan the person confirmed, or `null`)."
        )
    )
    created_at: datetime
    started_at: datetime | None
    finished_at: datetime | None
    progress: dict[str, Any] | None = Field(
        description=(
            "The last progress: `current` of `total` (segments of a scan,"
            " versions of `footprints`, contents of `preview`, project folders"
            " of `own_scan`, phases of `snapshot`); a scan adds `segment` and"
            " `entries`, `footprints` adds `written` and `failed`, `preview`"
            " adds `built`, `cached` and `failed`, `own_scan` adds `files` and"
            " `read`, `snapshot` adds `phase`; a `check` counts its calls"
            " planned; a `download` counts the units of the call it runs and"
            " adds `call` (its place in `calls`, from 0) and `calls` (their"
            " number) with the producer's `unit` (or `null`), `status` and"
            " `message`; `preview_warm` counts files and"
            " adds `warmed`, `cached`, `failed` and `skipped`."
        )
    )
    result: dict[str, Any] | None = Field(
        description=(
            "Summary of a job that succeeded or ended `partial`. `scan`: counts"
            " (`entries`, `versions_written`, `links_changed`, `missing`,"
            " `removed`…), `segments` and `projects`; `footprints`: `total`,"
            " `written`, `failed`; `link_check`: `status` (`confirmed`,"
            " `index_outdated`, `mismatch`, `missing` or `not_a_link`) with the"
            " `expected` and `confirmed` versions; `preview`: `built`, `cached`,"
            " `failed` (`ref`, `code`, `detail`) and `seconds`; `own_scan`:"
            " `projects`, `files`, `new`, `changed`, `missing`, `unreadable`,"
            " `snapshots`, `problems` and `seconds`; `snapshot`: `status`"
            " (`created` or `unchanged`), `label`, `content_sha256`,"
            " `size_bytes` and `seconds`; `availability`: `area_id`,"
            " `producer`, `product`, `checked_at` (when the source was asked),"
            " `ok` (every part checked), `combinations`, `kept` (false: a newer"
            " report was kept) and `seconds`; `check`: `producer`, `store`,"
            " `root`, `checked_at` (of the oldest plan), `ok`, `positions`,"
            " `counts` (of each status), `size_bytes` (of the positions to"
            " download as far as the producer tells them; `null` when it tells"
            " none), `size_complete`, `failed` (`call`, `path`, `error` of the"
            " positions not checked), `calls` (per call, in their order:"
            " `command`, `line` (the producer's command line of its run),"
            " `status` (`ok`, `partial`, `failed`: no plan), `positions`,"
            " `todo`, `error` (`code`, `reason`, `detail` of a failed call, else"
            " `null`)) and `seconds`; `download`: `producer`, `store`, `root`,"
            " `plan_job`, `status` (`ok`, `partial`), `counts` (files `new`,"
            " `unchanged`, `relabeled`), `files` (`path` and `version_path`"
            " below the root, `unit`, `status`, `size_bytes`, `sha256`, `label`,"
            " `call`), `items` (`id`, `status`, `code`, `reason`, `message` of"
            " each unit, `call`; a position the source changed since the plan:"
            " `conflict`, `stale_plan`), `failed` (units), `calls` (per call:"
            " `command`, `line`, `status` (`ok`, `partial`, `failed` or"
            " `skipped`), `reason` of a skipped one (`not_planned`: its check"
            " failed; `nothing_to_download`; `taken`: other downloads fetch all"
            " its positions to download), `files`, `failed`, `error`), `taken`"
            " (the positions to download another active download of the store"
            " fetches, left out of this one: `path`, `unit`, `job`, `actor`),"
            " `rescanned` (units read again into the index) and `seconds`;"
            " `preview_warm`: `versions` and `files` (own files) selected,"
            " `warmed` (prepared now), `cached` (ready before), `needs_build`"
            " (map tiles waiting for a `preview` job), `failed`, `failures`"
            " (the first 100: `ref`, `code`, `detail`), `skipped` (not reached"
            " when the preview cache had no more room), `stopped` (`cache_full`"
            " or `null`), `room_bytes` and `seconds`."
        )
    )
    error: JobFailure | None = Field(
        description="Why a job ended without success (`null` otherwise)."
    )
    hidden: bool = Field(
        default=False,
        description=(
            "True for a job only of projects the session does not see, as"
            " `GET /jobs` lists it (ADR-047): its `params` are empty, its"
            " `session`, `result` and `error` `null`, its `progress` has"
            " `current` and `total` only; `GET /jobs/{job_id}`, its events and its"
            " log answer `404`."
        ),
    )

    @classmethod
    def of(cls, job: JobRecord, *, brief: bool = False) -> Self:
        """Return the model of a job, its error in the language of the request.

        ``brief`` leaves the rows of each pin out of a project job's result.
        """
        error = None if job.error is None else job.error.localized(current_language())
        return cls(
            id=job.id,
            kind=job.kind,
            state=job.state,
            actor=job.actor,
            actor_kind=job.actor_kind,
            session=job.session,
            store=job.store,
            params=job.params,
            created_at=job.created_at,
            started_at=job.started_at,
            finished_at=job.finished_at,
            progress=job.progress,
            result=(
                {
                    name: value
                    for name, value in job.result.items()
                    if name not in _PIN_ROWS
                }
                if brief and job.result is not None and job.kind in PROJECT_KINDS
                else job.result
            ),
            error=None
            if error is None
            else JobFailure(
                code=error.code,
                detail=error.detail,
                hint=error.hint,
                details=dict(error.details),
            ),
            hidden=job.hidden,
        )


class JobList(BaseModel):
    """Background jobs, newest first; `next_cursor` continues the list."""

    model_config = _examples(
        {"items": [_JOB_DETAIL_EXAMPLE, _JOB_FAILED_EXAMPLE], "next_cursor": None}
    )

    items: list[JobDetail]
    next_cursor: str | None = Field(
        description="`cursor` of the next page; `null` on the last page."
    )

    @classmethod
    def of(cls, page: JobPage, *, brief: bool = False) -> Self:
        """Return the model of a page of jobs; ``brief`` (``JobFilters``)."""
        return cls(
            items=[JobDetail.of(job, brief=brief) for job in page.items],
            next_cursor=page.next_cursor,
        )


class JobLog(BaseModel):
    """The end of a job's log: its worker's standard error, in English.

    Python's log lines of Archiwista and of the producer (`INFO` and above)
    and whatever a library writes there; it grows while the job runs.
    """

    model_config = _examples(
        {
            "job": "9b2e44d01c7f3a85",
            "size_bytes": 182,
            "truncated": False,
            "text": (
                "2026-10-26 09:12:03,418 INFO archiwista.jobs.worker: job"
                " 9b2e44d01c7f3a85 (footprints) of store zespol started\n"
                "2026-10-26 09:12:04,002 WARNING kartograf: PRG WFS timed out\n"
            ),
        }
    )

    job: str = Field(description="Job id.")
    size_bytes: int = Field(
        ge=0, description="Size of the whole log when it was read, in bytes."
    )
    truncated: bool = Field(
        description=(
            "Whether `text` leaves the start out: it holds the last MiB, from the"
            " first line that starts in it."
        )
    )
    text: str = Field(
        description="The log as UTF-8; a byte that is no UTF-8 is replaced."
    )

    @classmethod
    def of(cls, job: str, tail: LogTail) -> Self:
        """Return the model of the end of a job's log."""
        return cls(
            job=job,
            size_bytes=tail.size_bytes,
            truncated=tail.truncated,
            text=tail.text,
        )


class JobFilters(BaseModel):
    """Filters and page of `GET /jobs`; unknown parameters are refused (`422`)."""

    model_config = ConfigDict(extra="forbid")

    kind: JobKind | None = Field(default=None, description="Only jobs of this kind.")
    store: str | None = Field(
        default=None,
        description="Only jobs of this store, also one no longer configured.",
        examples=[_STORE],
    )
    state: JobState | None = Field(default=None, description="Only jobs in this state.")
    project: str | None = Field(
        default=None,
        description=(
            "Only jobs with this project's data (`project` of /projects): its"
            " own-data scans, its snapshots, previews of its files; a project"
            " not visible to the session's principal is `404`."
        ),
        examples=["raba"],
    )
    limit: int = Field(
        default=DEFAULT_PAGE_LIMIT,
        ge=1,
        le=MAX_PAGE_LIMIT,
        description="Page size.",
    )
    cursor: str | None = Field(
        default=None,
        description="`next_cursor` of the previous page of the same filters.",
    )
    brief: bool = Field(
        default=False,
        description=(
            "Leave the rows of each pin (`pins`, `added`, `calls`) out of the"
            " results of project jobs: a large set has tens of thousands; `GET"
            " /jobs/{job_id}` gives them."
        ),
    )


class ScanRequest(BaseModel):
    """What `POST /stores/{store}/scan` reads; no body scans incrementally."""

    model_config = _examples(
        {"mode": "full"}, {"mode": "incremental", "segment": _SEGMENT}, closed=True
    )

    mode: ScanMode = Field(
        default="incremental",
        description=(
            "`incremental` (versions already indexed are not read again) or"
            " `full` (every sidecar is read again)."
        ),
    )
    segment: str | None = Field(
        default=None,
        min_length=1,
        description=(
            "Only this segment (`<product>/<variant>`, see /products); the"
            " whole store and its projects when omitted. A data source that reads"
            " only its whole directory (Obserwator: a segment is a dataset, a label)"
            " cannot scan one segment: the job fails with `unsupported`."
        ),
    )


class LinkCheckRequest(BaseModel):
    """The slot whose link `POST /stores/{store}/link-check` confirms."""

    model_config = _examples({"slot": _SLOT}, closed=True)

    slot: str = Field(
        min_length=1, description="Slot path in the store, as `slot` of /slots."
    )


class StoreState(BaseModel):
    """A store's index state: availability, counts, last scan, running job."""

    model_config = _examples(_STORE_STATE_EXAMPLE)

    status: StoreStatus = Field(
        description="`unknown` (not scanned yet), `available` or `unavailable`."
    )
    status_at: datetime | None
    detail: str | None = Field(
        description=(
            "Why the store is unavailable, as written when it was found (in Polish,"
            " whatever the language of the request)."
        )
    )
    indexed_at: datetime | None = Field(
        description="End of the last complete pass over the store."
    )
    full_scan_at: datetime | None = Field(
        description=(
            "End of the last successful full scan of the whole store;"
            " incremental scans trust known version directories, so this is"
            " the last check of their contents."
        )
    )
    slots: int
    versions: int
    missing_versions: int
    unlocated_versions: int = Field(description="Versions without location.")
    issues: int
    last_scan: Job | None = Field(description="Last finished scan, with its actor.")
    running_job: Job | None = Field(description="A queued or running job.")
    stale: bool = Field(description="Answers come from an index not refreshed.")

    @classmethod
    def of(cls, state: StoreIndexState | None) -> Self:
        """Return the model of a store's state; ``unknown`` before its first scan."""
        if state is None:
            return cls(
                status="unknown",
                status_at=None,
                detail=None,
                indexed_at=None,
                full_scan_at=None,
                slots=0,
                versions=0,
                missing_versions=0,
                unlocated_versions=0,
                issues=0,
                last_scan=None,
                running_job=None,
                stale=False,
            )
        return cls(
            status=state.status,
            status_at=state.status_at,
            detail=state.detail,
            indexed_at=state.indexed_at,
            full_scan_at=state.full_scan_at,
            slots=state.slots,
            versions=state.versions,
            missing_versions=state.missing_versions,
            unlocated_versions=state.unlocated_versions,
            issues=state.issues,
            last_scan=None if state.last_scan is None else Job.of(state.last_scan),
            running_job=None
            if state.running_job is None
            else Job.of(state.running_job),
            stale=state.stale,
        )


class StoreItem(BaseModel):
    """A configured store with its index state."""

    model_config = _examples(_STORE_EXAMPLE)

    store: str = Field(description="Store id.")
    name: str
    kind: StoreKind = Field(description="`local` disk or network `share`.")
    producers: list[str] = Field(
        description="Producers with a directory in it (a store root or a data root)."
    )
    state: StoreState

    @classmethod
    def of(cls, store: StoreConfig, state: StoreIndexState | None) -> Self:
        """Return the model of a configured store."""
        return cls(
            store=store.id,
            name=store.name,
            kind=store.kind,
            producers=list(store.producers()),
            state=StoreState.of(state),
        )


class StoreList(BaseModel):
    """Configured stores in settings order."""

    model_config = _examples({"items": [_STORE_EXAMPLE]})

    items: list[StoreItem]


class UsageRow(BaseModel):
    """Disk usage of one product's present versions, each content once."""

    model_config = _examples(_USAGE_ROW_EXAMPLE)

    product: str | None
    versions: int
    unique_bytes: int

    @classmethod
    def of(cls, usage: ProductUsage) -> Self:
        """Return the model of a product's usage."""
        return cls(
            product=usage.product,
            versions=usage.versions,
            unique_bytes=usage.unique_bytes,
        )


class Usage(BaseModel):
    """Disk usage of a store: links add nothing, a content counts once."""

    model_config = _examples(_USAGE_EXAMPLE)

    products: list[UsageRow]
    versions: int
    unique_bytes: int

    @classmethod
    def of(cls, usage: StoreUsage) -> Self:
        """Return the model of a store's usage."""
        return cls(
            products=[UsageRow.of(row) for row in usage.products],
            versions=usage.versions,
            unique_bytes=usage.unique_bytes,
        )


class Unused(BaseModel):
    """Present versions neither current, a full sheet, nor pinned by any project."""

    model_config = _examples(_UNUSED_EXAMPLE)

    products: list[UsageRow]
    versions: int
    unique_bytes: int
    reclaimable_bytes: int = Field(
        description="Contents no other present version holds."
    )

    @classmethod
    def of(cls, unused: UnusedVersions) -> Self:
        """Return the model of the clean-up report."""
        return cls(
            products=[UsageRow.of(row) for row in unused.products],
            versions=unused.versions,
            unique_bytes=unused.unique_bytes,
            reclaimable_bytes=unused.reclaimable_bytes,
        )


class ProjectStore(BaseModel):
    """The store of one producer's pins as the project file writes it."""

    model_config = _examples(_PROJECT_STORE_EXAMPLE)

    producer: str
    root: str | None = Field(
        description=(
            "The producer's directory of the store as the file writes it: relative"
            " to the project directory or absolute. Null when the file names none:"
            " this host's store of the producer, the default store's directory of"
            " it (ADR-066)."
        )
    )
    store: str | None = Field(
        description=(
            "The configured store `root` matches (by path or alias); null when"
            " none does (`unknown_store`)."
        )
    )

    @classmethod
    def of(cls, store: ProjectStoreRef) -> Self:
        """Return the model of a project's store."""
        return cls(producer=store.producer, root=store.root, store=store.store)


class ProjectArea(BaseModel):
    """A project's area file and what the index made of it."""

    model_config = _examples(_PROJECT_AREA_EXAMPLE)

    path: str = Field(description="The area file, relative to the project directory.")
    sha256: str = Field(description="SHA-256 of the file as the project records it.")
    state: ProjectAreaState | None = Field(
        description=(
            "`ok` (kept as the area `area_id`), `missing`, `changed` (other bytes:"
            " not used) or `invalid`; null while it was not read (no producer with"
            " coordinate operations)."
        )
    )
    area_id: str | None = Field(description="The area of `/areas` it was read into.")

    @classmethod
    def of(cls, area: ProjectAreaRef) -> Self:
        """Return the model of a project's area."""
        return cls(
            path=area.path, sha256=area.sha256, state=area.state, area_id=area.area_id
        )


class ProjectItem(BaseModel):
    """A discovered project the session's principal sees."""

    model_config = _examples(_PROJECT_EXAMPLE)

    project: str = Field(description="Project id: /projects/{project}.")
    id: str | None = Field(description=_PROJECT_ID)
    name: str = Field(
        description="The file's name; the directory's when the file is invalid."
    )
    description: str
    state: ProjectState = Field(
        description=(
            "`ok`; `invalid` (the file breaks a rule: nothing of it is used);"
            " `unsupported_schema` (a newer format: its groups are not read)."
        )
    )
    problem: str | None = Field(
        description=(
            "`invalid_project_file` or `unsupported_project_schema`; the card's"
            " `problems` say where and how to fix it."
        )
    )
    stores: list[ProjectStore] = Field(description="The store of each producer.")
    area: ProjectArea | None
    groups: int = Field(description="Groups of pinned versions.")
    open_groups: int = Field(
        description="Groups that are sets in the making (`state` `open`)."
    )
    pins: int = Field(description="Pins of every group.")
    missing_pins: int = Field(description="Pins missing from the store or other.")
    scanned_at: datetime = Field(description="When the project file was read.")
    layout: Layout = Field(description=_PROJECT_LAYOUT)
    project_write: bool = Field(description=_PROJECT_WRITE)

    @classmethod
    def of(cls, project: ProjectRef, *, writable: WritableProjects) -> Self:
        """Return the model of a listed project (``writable``: ``project.write``)."""
        return cls(**_project_fields(project, writable=writable), groups=project.groups)


def _project_fields(
    project: ProjectRef, *, writable: WritableProjects
) -> dict[str, Any]:
    """Return what a listed project and its card share."""
    return {
        "project": project.key,
        "id": None if project.access_key == project.directory else project.access_key,
        "name": project.name,
        "description": project.description,
        "state": project.state,
        "problem": project.problem,
        "stores": [ProjectStore.of(item) for item in project.stores],
        "area": None if project.area is None else ProjectArea.of(project.area),
        "open_groups": project.open_groups,
        "pins": project.pins,
        "missing_pins": project.missing_pins,
        "scanned_at": project.scanned_at,
        "layout": project.layout,
        "project_write": writable(project.access_key),
    }


class StoreDetail(BaseModel):
    """A store for the „Magazyn” view: usage, clean-up report, projects, problems."""

    model_config = _examples(
        {
            "store": _STORE,
            "name": "Zespół",
            "kind": "share",
            "producers": ["kartograf"],
            "state": _STORE_STATE_EXAMPLE,
            "usage": _USAGE_EXAMPLE,
            "unused": _UNUSED_EXAMPLE,
            "projects": [_PROJECT_EXAMPLE],
            "problems": [_ISSUE_EXAMPLE],
        }
    )

    store: str
    name: str
    kind: StoreKind
    producers: list[str]
    state: StoreState
    usage: Usage
    unused: Unused
    projects: list[ProjectItem] = Field(
        description=(
            "Projects the principal sees whose file names the store for one of"
            " its producers."
        )
    )
    problems: list[Issue]

    @classmethod
    def of(
        cls, summary: StoreSummary, store: StoreConfig, *, writable: WritableProjects
    ) -> Self:
        """Return the model of a store's summary (``writable``: ``project.write``)."""
        return cls(
            store=summary.store,
            name=summary.name,
            kind=summary.kind,
            producers=list(store.producers()),
            state=StoreState.of(summary.state),
            usage=Usage.of(summary.usage),
            unused=Unused.of(summary.unused),
            projects=[
                ProjectItem.of(project, writable=writable)
                for project in summary.projects
            ],
            problems=[Issue.of(problem) for problem in summary.problems],
        )


class IndexInfo(BaseModel):
    """The local index file."""

    model_config = _examples(_INDEX_EXAMPLE)

    schema_version: int
    created_at: datetime | None
    size_bytes: int


class PreviewsState(BaseModel):
    """The preview cache against its limit, and the render processes."""

    model_config = _examples(
        {
            "used_bytes": 1840000000,
            "limit_bytes": 21474836480,
            "objects": 5210,
            "workers": 4,
        }
    )

    used_bytes: int = Field(description="Bytes of the preview cache.")
    limit_bytes: int = Field(
        description="Its limit (`preview_cache_limit_gb`); least used go first."
    )
    objects: int = Field(description="Objects: previews of one content each.")
    workers: int = Field(description="Render processes at most.")

    @classmethod
    def of(cls, usage: CacheUsage, workers: int) -> Self:
        """Return the state of a preview cache and its render pool."""
        return cls(
            used_bytes=usage.used_bytes,
            limit_bytes=usage.limit_bytes,
            objects=usage.objects,
            workers=workers,
        )


class OwnDataState(BaseModel):
    """The scans of the projects' own data (`own_scan` of every project)."""

    model_config = _examples({"finished_at": "2026-10-18T03:20:44Z", "busy": False})

    finished_at: datetime | None = Field(
        description=(
            "End of the last scan of every project's own data, whatever its"
            " outcome; null before the first one."
        )
    )
    busy: bool = Field(description="Whether such a scan waits or runs.")

    @classmethod
    def of(cls, history: ScanHistory) -> Self:
        """Return the state of the own-data scans (``own_scan_history``)."""
        return cls(finished_at=history.finished_at, busy=history.busy)


class Health(BaseModel):
    """Versions, sources, the index and every configured store's state."""

    model_config = _examples(
        {
            "archiwista": "0.2.0",
            "sources": [_SOURCE_EXAMPLE],
            "index": _INDEX_EXAMPLE,
            "stores": [_STORE_EXAMPLE],
            "previews": {
                "used_bytes": 1840000000,
                "limit_bytes": 21474836480,
                "objects": 5210,
                "workers": 4,
            },
            "own_data": {"finished_at": "2026-10-18T03:20:44Z", "busy": False},
        }
    )

    archiwista: str = Field(description="Archiwista's version.")
    sources: list[SourceInfo] = Field(
        description="Producer plugins with their library versions."
    )
    index: IndexInfo
    stores: list[StoreItem] = Field(
        description="Configured stores: availability, last scan, running job."
    )
    previews: PreviewsState | None = Field(
        default=None,
        description=(
            "Preview cache and render processes of the server; null without"
            " them (`archiwista status`)."
        ),
    )
    own_data: OwnDataState | None = Field(
        default=None,
        description=(
            "The last scan of every project's own data and whether one waits"
            " or runs; null without the server's jobs (`archiwista status`)."
        ),
    )

    @classmethod
    def of(
        cls,
        version: str,
        sources: list[SourceInfo],
        status: IndexStatus,
        stores: Iterable[StoreConfig],
        previews: PreviewsState | None = None,
        own_data: OwnDataState | None = None,
    ) -> Self:
        """Return the health model of the index, stores, previews and own data."""
        states = {state.store: state for state in status.stores}
        return cls(
            archiwista=version,
            sources=sources,
            index=IndexInfo(
                schema_version=status.schema_version,
                created_at=status.created_at,
                size_bytes=status.size_bytes,
            ),
            stores=[StoreItem.of(store, states.get(store.id)) for store in stores],
            previews=previews,
            own_data=own_data,
        )


# Projects ------------------------------------------------------------------


class ProjectList(IndexAnswer):
    """Projects the session's principal sees, ordered by name."""

    model_config = _examples(
        {"items": [_PROJECT_EXAMPLE], "attribution": [], "terms_notice": [], **_FRESH}
    )

    items: list[ProjectItem]
    attribution: AttributionLines = Field(
        description=(
            "The lines the terms of the providers of the listed projects' pinned"
            " versions require (Nogat DEV §20), merged in the standard's order"
            " as `GET /projects/{project}` gives each project's."
        )
    )
    terms_notice: TermsNotice


class ProjectPin(BaseModel):
    """A version a group of the project pins, joined with the index."""

    model_config = _examples(_PROJECT_PIN_EXAMPLE)

    producer: str = Field(
        description="The producer in whose directory of the store the version lies."
    )
    store: str | None = Field(
        description=(
            "The configured store of the project's entry of `producer`; null"
            " without one (`state` `unknown`)."
        )
    )
    version: str = Field(
        description="Pinned version path, relative to the producer's directory."
    )
    sha256: str
    content_sha256: str | None = Field(
        description="SHA-256 of the canonical content, when the version records one."
    )
    size_bytes: int
    unit: str | None
    label: str | None
    pinned_at: datetime
    pinned_by: str = Field(description="The account that pinned it; `local`.")
    state: PinState = Field(
        description=(
            "`ok`; `missing` (not in the store); `sha256_mismatch` (other"
            " content); `unknown` (the project's store is not configured)."
        )
    )
    slot: str | None = Field(description="Standard path of the version's slot.")
    is_current: bool
    command: PinCommand = Field(
        description=(
            "Whether the producer rebuilds the call that selects the version"
            " again, as the index keeps its answer: `rebuildable`;"
            " `not_rebuildable` (its check, restore and re-pin are not"
            " attempted; `command_refusal` says why); `unknown` (not asked yet)."
        )
    )
    command_refusal: str | None = Field(
        description="The producer's text of a `not_rebuildable` call; null otherwise."
    )
    calls: list[int] | None = Field(
        description=(
            "A plan group's pin: the places in `origin.calls` (from 0) of the"
            " calls whose runs pinned it; `[]` for a pin added by hand, checked"
            " and re-pinned by its own call; null for a local group's pin or one"
            " written before the sets had states (it belongs to every call)."
        )
    )

    @classmethod
    def of(cls, pin: ProjectPinRef) -> Self:
        """Return the model of a project's pin."""
        return cls(
            producer=pin.producer,
            store=pin.store,
            version=pin.version,
            sha256=pin.sha256,
            content_sha256=pin.content_sha256,
            size_bytes=pin.size_bytes,
            unit=pin.unit,
            label=pin.label,
            pinned_at=pin.pinned_at,
            pinned_by=pin.pinned_by,
            state=pin.state,
            slot=pin.slot,
            is_current=pin.is_current,
            command=pin.command,
            command_refusal=pin.command_refusal,
            calls=None if pin.calls is None else list(pin.calls),
        )


class GroupCall(BaseModel):
    """A producer's call of a plan group, as the plan window ran it."""

    command: str
    options: dict[str, Any] = Field(
        description="Its options in the JSON form of the producer's catalog."
    )


class GroupSelection(BaseModel):
    """A request that added pins to a local group (a record, never run again)."""

    source: SelectionSource = Field(
        description=(
            "Where the versions were chosen (`from` of the file): `local_state`,"
            " `catalog` or `file`."
        )
    )
    query: dict[str, Any] | None = Field(
        description="The parameters of `GET /slots` that chose them."
    )


class GroupOrigin(BaseModel):
    """Where a group's versions came from."""

    kind: OriginKind = Field(
        description=(
            "`plan`: downloaded in the plan window by `calls`; `local`: what the"
            " store held, chosen by `selections`."
        )
    )
    producer: str | None = Field(description="The producer of a plan group.")
    calls: list[GroupCall] | None = Field(description="The calls of a plan group.")
    selections: list[GroupSelection] = Field(
        description=(
            "The requests that added the pins of a local group, or the pins added"
            " by hand to a plan group (a set in the making)."
        )
    )


class GroupPinCounts(BaseModel):
    """What the pins of a group say together, when the card lists only some."""

    total: int = Field(description="Pins of the group.")
    size_bytes: int = Field(description="Bytes of the pinned versions.")
    states: dict[PinState, int] = Field(
        description="Pins by their `state`, every state named."
    )
    producers: list[str] = Field(description="Producers of the pins, sorted.")
    own_calls: int = Field(
        description=(
            "Pins checked and re-pinned by their own call: a local group's, and"
            " those added by hand to a plan group (`calls` `[]`)."
        )
    )
    own_not_rebuildable: int = Field(
        description="Those of `own_calls` whose `command` is `not_rebuildable`."
    )
    only_call: list[int] | None = Field(
        description=(
            "For each call of `origin.calls` the pins only that call pinned, which"
            " go with it; null for a local group and when a pin's `calls` is null."
        )
    )

    @classmethod
    def of(cls, counts: PinCounts) -> Self:
        """Return the model of a group's counts."""
        return cls(
            total=counts.total,
            size_bytes=counts.size_bytes,
            states=dict(counts.states),
            producers=list(counts.producers),
            own_calls=counts.own_calls,
            own_not_rebuildable=counts.own_not_rebuildable,
            only_call=None if counts.only_call is None else list(counts.only_call),
        )


class GroupPins(BaseModel):
    """Some pins of a group (`GET /projects/{project}/groups/{group}/pins`)."""

    model_config = _examples({"total": 1, "items": [_PROJECT_PIN_EXAMPLE]})

    total: int = Field(description="Pins of the group that match `q`.")
    items: list[ProjectPin] = Field(description="At most `limit`, after `offset`.")

    @classmethod
    def of(cls, page: GroupPinPage) -> Self:
        """Return the model of some pins of a group."""
        return cls(total=page.total, items=[ProjectPin.of(pin) for pin in page.items])


class GroupPinsQuery(BaseModel):
    """Which pins of a group to list, in the file's order."""

    model_config = ConfigDict(extra="forbid")

    q: str | None = Field(
        default=None,
        max_length=200,
        description="Only pins whose version path or label holds this text.",
        examples=["N-34-130"],
    )
    limit: int = Field(
        default=DEFAULT_PAGE_LIMIT,
        ge=1,
        le=MAX_GROUP_PINS_LIMIT,
        description="How many pins.",
    )
    offset: int = Field(default=0, ge=0, description="How many first to skip.")


class ProjectGroup(BaseModel):
    """A group of pinned versions, a set („zestaw”), in the file's order."""

    model_config = _examples(_PIN_GROUP_EXAMPLE)

    name: str
    state: SetState = Field(
        description=(
            "`open`: a set in the making, whose pins and calls change; `closed`:"
            " a frozen set (no pin is added, removed or re-pinned until it is"
            " opened for editing). A group written before the sets had states is"
            " `closed`."
        )
    )
    closed_at: datetime | None = Field(
        description="When Archiwista closed the set; null without that closing."
    )
    closed_by: str | None = Field(
        description="The account that closed it (`local` for the local owner)."
    )
    pins_sha256: str | None = Field(
        description=(
            "The digest of the pins when the set was closed: the SHA-256 of the"
            " lines `<producer>\\t<version>\\t<sha256>\\n`, one per pin, sorted"
            " by producer and version (A-ADR-049 erratum 6)."
        )
    )
    digest_state: DigestState | None = Field(
        description=(
            "`ok`: `pins_sha256` is the digest of the pins the file holds;"
            " `mismatch`: the file was changed outside Archiwista since (open the"
            " set for editing and close it again); null without `pins_sha256`."
        )
    )
    origin: GroupOrigin
    pins: list[ProjectPin] = Field(
        description=(
            "Its pins in the file's order; the first ones when `pins` limits them."
        )
    )
    counts: GroupPinCounts | None = Field(
        description="Every pin of the group counted, when `pins` limits the list."
    )

    @classmethod
    def of(cls, group: PinGroupRef) -> Self:
        """Return the model of a project's group."""
        plan = group.origin == "plan"
        calls = [
            GroupCall(command=call.command, options=dict(call.options))
            for call in group.calls
        ]
        selections = [
            GroupSelection(
                source=item.source,
                query=None if item.query is None else dict(item.query),
            )
            for item in group.selections
        ]
        return cls(
            name=group.name,
            state=group.state,
            closed_at=group.closed_at,
            closed_by=group.closed_by,
            pins_sha256=group.pins_sha256,
            digest_state=group.digest_state,
            origin=GroupOrigin(
                kind=group.origin,
                producer=group.producer,
                calls=calls if plan else None,
                selections=selections,
            ),
            pins=[ProjectPin.of(pin) for pin in group.pins],
            counts=None if group.counts is None else GroupPinCounts.of(group.counts),
        )


class ProjectCard(IndexAnswer):
    """A project: its file's members, groups with their pins, and problems."""

    model_config = _examples(
        {
            **_PROJECT_EXAMPLE,
            "path": _COPY_PATH_EXAMPLE,
            "created_at": "2026-10-18T12:04:11Z",
            "created_by": "kasia",
            "groups": [_PIN_GROUP_EXAMPLE],
            "problems": [],
            "attribution": [],
            "terms_notice": [],
            **_FRESH,
        }
    )

    project: str = Field(description="Project id: /projects/{project}.")
    id: str | None = Field(description=_PROJECT_ID)
    name: str = Field(
        description="The file's name; the directory's when the file is invalid."
    )
    description: str
    state: ProjectState = Field(
        description=(
            "`ok`; `invalid` (the file breaks a rule: nothing of it is used);"
            " `unsupported_schema` (a newer format: its groups are not read)."
        )
    )
    problem: str | None = Field(
        description="`invalid_project_file` or `unsupported_project_schema`."
    )
    path: CopyPath = Field(description="The project directory.")
    created_at: datetime | None
    created_by: str | None
    stores: list[ProjectStore] = Field(description="The store of each producer.")
    area: ProjectArea | None
    groups: list[ProjectGroup] = Field(description="Groups in the file's order.")
    pins: int = Field(description="Pins of every group.")
    missing_pins: int = Field(description="Pins missing from the store or other.")
    scanned_at: datetime = Field(description="When the project file was read.")
    layout: Layout = Field(description=_PROJECT_LAYOUT)
    project_write: bool = Field(description=_PROJECT_WRITE)
    problems: list[Issue] = Field(
        description=(
            "An invalid or newer file, a store that matches no configured one, an"
            " area file not used, missing or other pinned versions."
        )
    )
    attribution: AttributionLines = Field(
        description=(
            "The lines the terms of the providers of the project's pinned versions"
            " require (Nogat DEV §20), merged in the standard's order: of each"
            " version the index knows, the lines of its data's origin, for a"
            " producer that names none the attribution its sidecar gives"
            " (`license.attribution`), as its export's `ATTRIBUTION.txt`; empty"
            " without such data."
        )
    )
    terms_notice: TermsNotice

    @classmethod
    def of(
        cls,
        detail: ProjectDetail,
        path: CopyPath,
        freshness: dict[str, Any],
        lines: Attribution,
        *,
        writable: WritableProjects,
    ) -> Self:
        """Return the model of a project's detail with the lines of its pinned data.

        ``writable`` says whether the principal may change the project
        (``project.write``).
        """
        project = detail.project
        return cls(
            **_project_fields(project, writable=writable),
            path=path,
            created_at=project.created_at,
            created_by=project.created_by,
            groups=[ProjectGroup.of(group) for group in detail.groups],
            problems=[Issue.of(problem) for problem in detail.problems],
            **lines.fields(),
            **freshness,
        )


class ProjectRequest(BaseModel):
    """A new project: Archiwista writes its file (`POST /projects`)."""

    model_config = _examples(
        {
            "path": f"{_PROJECT_DIRS}/raba",
            "name": "Raba",
            "description": "Zlewnia Raby do Dobczyc",
            "area_id": "5f2b9c0e7d41a3b6",
        },
        closed=True,
    )

    path: str = Field(
        min_length=1,
        description=(
            "Absolute path of the project directory, made when missing: a project"
            " directory of the settings or a directory at most four levels below"
            " one, in no hidden directory and no store, where a scan finds it."
        ),
    )
    name: str | None = Field(
        default=None,
        min_length=1,
        max_length=MAX_NAME_CHARS,
        description="The project's name; left out: the directory's name.",
    )
    description: str = Field(
        default="",
        max_length=MAX_DESCRIPTION_CHARS,
        description="The project's description, at most 2,000 characters.",
    )
    area_id: str | None = Field(
        default=None,
        min_length=1,
        description="An area of `/areas`, written into the new project's `areas/`.",
    )


class ProjectChange(BaseModel):
    """A project's new name or description (`PATCH /projects/{project}`)."""

    model_config = _examples(
        {"name": "Raba", "description": "Zlewnia Raby"}, closed=True
    )

    name: str | None = Field(
        default=None,
        min_length=1,
        max_length=MAX_NAME_CHARS,
        description=(
            "The project's name: 1 to 200 characters after NFC and trimming, no"
            " control character."
        ),
    )
    description: str | None = Field(
        default=None,
        max_length=MAX_DESCRIPTION_CHARS,
        description="The project's description, at most 2,000 characters.",
    )

    @model_validator(mode="after")
    def _one_at_least(self) -> Self:
        if self.name is None and self.description is None:
            raise ValueError("name or description is required")
        return self


class AreaChoice(BaseModel):
    """A project's area (`PUT /projects/{project}/area`)."""

    model_config = _examples(
        {"area_id": "5f2b9c0e7d41a3b6"}, {"area_id": None}, closed=True
    )

    area_id: str | None = Field(
        min_length=1,
        description=(
            f"An area of `/areas`, written into the project's `{ENGLISH.areas}/`"
            f" (`{POLISH.areas}/` in a project in 0.5.0's names); `null` clears the"
            " project's area (its file stays)."
        ),
    )


class StoreChoice(BaseModel):
    """The store of a producer's pins (`PUT /projects/{project}/stores/{producer}`)."""

    model_config = _examples({"store": _STORE}, closed=True)

    store: str = Field(
        min_length=1,
        description=(
            "Id of a configured store with a directory of the producer: written"
            " relative to the project directory when the store has path aliases,"
            " else absolute."
        ),
    )


class VersionChoice(BaseModel):
    """A version of a configured store, older ones too."""

    model_config = ConfigDict(extra="forbid")

    store: str = Field(min_length=1, description="Store id (/stores).")
    version: str = Field(
        min_length=1,
        description="Version path relative to the producer's directory.",
    )


_PIN_QUERY_EXAMPLE: dict[str, Any] = {
    "from": "catalog",
    "query": {"store": _STORE, "product": "nmt", "years": "2020-2023"},
}
_PIN_VERSIONS_EXAMPLE: dict[str, Any] = {
    "from": "file",
    "versions": [
        {"store": _STORE, "version": _PROJECT_PIN_EXAMPLE["version"]},
    ],
}


class _VersionsChoice(BaseModel):
    """The versions a pin request chooses: named, or by the query of `GET /slots`."""

    model_config = ConfigDict(
        extra="forbid",
        validate_by_name=True,
        validate_by_alias=True,
        serialize_by_alias=True,
    )

    versions: list[VersionChoice] | None = Field(
        default=None,
        min_length=1,
        description="Versions by store and path; older ones too.",
    )
    query: SlotFilters | None = Field(
        default=None,
        description=(
            "The filters and area of `GET /slots`: the versions of its rows on"
            " every page (`current` by default); more than 60,000 rows are"
            " refused (`too_many_pins`) before anything is written."
        ),
    )

    def chosen(self) -> list[tuple[str, str]] | None:
        """Return ``versions`` as ``(store, version)`` pairs."""
        if self.versions is None:
            return None
        return [(item.store, item.version) for item in self.versions]

    def _check_choice(self, source: SelectionSource | None) -> None:
        """Refuse anything but one choice that suits ``source``."""
        if (self.versions is None) == (self.query is None):
            raise ValueError("exactly one of versions and query is required")
        if source is None:
            raise ValueError("from names where the versions were chosen")
        if source == "file" and self.versions is None:
            raise ValueError("from file names versions")
        if source == "catalog" and self.query is None:
            raise ValueError("from catalog names a query")


_SOURCE = (
    "Where the versions were chosen: `file` (the file card: `versions`),"
    " `catalog` (`query`) or `local_state` (`query`, or `versions`: the"
    " year layer the map shows). Recorded in the group's `selections`, never"
    " run again."
)


class PinsRequest(_VersionsChoice):
    """Versions the store holds, pinned into an open group (A-ADR-049 decision 8).

    Exactly one of `versions` and `query`.
    """

    model_config = ConfigDict(
        json_schema_extra={"examples": [_PIN_QUERY_EXAMPLE, _PIN_VERSIONS_EXAMPLE]}
    )

    source: SelectionSource = Field(alias="from", description=_SOURCE)

    @model_validator(mode="after")
    def _one_choice(self) -> Self:
        self._check_choice(self.source)
        return self


class GroupRequest(_VersionsChoice):
    """A new group with its first pins, or an empty draft (`POST …/groups`).

    Exactly one of `versions` and `query`, with `from`; with `open` all three
    may be left out: a set in the making without pins.
    """

    model_config = ConfigDict(
        json_schema_extra={
            "examples": [
                {"name": "NMT Raba", **_PIN_QUERY_EXAMPLE},
                {"name": "Hydrograf 2020", "open": True},
            ]
        }
    )

    name: str = Field(
        min_length=1,
        max_length=MAX_GROUP_NAME_CHARS,
        description=(
            "The group's name: 1 to 80 characters, no control character, no"
            " `/`; unique in the project compared case-folded."
        ),
    )
    source: SelectionSource | None = Field(
        default=None, alias="from", description=f"{_SOURCE} Left out of an empty draft."
    )
    open: bool = Field(
        default=False,
        description=(
            "Leave the new group open, a set in the making (A-ADR-049 erratum 6);"
            " else it is written closed with its digest, unless every version was"
            " skipped."
        ),
    )

    @model_validator(mode="after")
    def _one_choice(self) -> Self:
        if self.open and self.versions is None and self.query is None:
            if self.source is not None:
                raise ValueError("an empty draft names no versions to say where from")
            return self
        self._check_choice(self.source)
        return self


class PinChoice(BaseModel):
    """A pin of a group, by producer and version."""

    model_config = ConfigDict(extra="forbid")

    producer: str = Field(min_length=1, examples=["kartograf"])
    version: str = Field(min_length=1, description="The pin's `version`.")


class UnpinRequest(BaseModel):
    """Pins removed from a group (`POST /projects/{project}/groups/{group}/unpin`)."""

    model_config = _examples(
        {
            "pins": [
                {
                    "producer": "kartograf",
                    "version": _PROJECT_PIN_EXAMPLE["version"],
                }
            ]
        },
        closed=True,
    )

    pins: list[PinChoice] = Field(min_length=1, description="The pins to remove.")


class SkippedPin(BaseModel):
    """A version a pin request named that was not pinned."""

    store: str
    version: str
    reason: SkipReason = Field(
        description=(
            "`missing` (not present in the index) or `no_sha256` (its metadata"
            " gives no SHA-256)."
        )
    )


class PinOutcome(BaseModel):
    """What a pin request did, with the project's card after it."""

    project: ProjectCard
    group: str = Field(description="The group's name as the file holds it.")
    pinned: int = Field(description="Versions added to the group.")
    already: int = Field(description="Versions the group pinned already.")
    skipped: list[SkippedPin] = Field(description="Versions not pinned, with why.")
    state: SetState = Field(
        description=(
            "The group's state after the request: `open` (a set in the making)"
            " or `closed`."
        )
    )

    @classmethod
    def of(cls, outcome: PinResult, card: ProjectCard) -> Self:
        """Return the model of a pin request's result."""
        return cls(
            project=card,
            group=outcome.group,
            pinned=outcome.pinned,
            already=outcome.already,
            skipped=[
                SkippedPin(store=item.store, version=item.version, reason=item.reason)
                for item in outcome.skipped
            ],
            state=outcome.state,
        )


# Settings ------------------------------------------------------------------


class StoreSettings(BaseModel):
    """A configured store: a short id and the producers' directories."""

    model_config = _examples(_STORE_SETTINGS_EXAMPLE)

    id: str = Field(
        description="Short id in the API: lowercase letters, digits, '_', '-' (≤ 32)."
    )
    name: str
    kartograf: str | None = Field(
        default=None,
        description=(
            "Kartograf's store root: the directory that holds kartograf-store.json"
            " and the product directories (usually called data). Left out when the"
            " store has only Obserwator's directories; one of the three directories"
            " is required."
        ),
    )
    obserwator: str | None = Field(
        default=None,
        description=(
            "Obserwator's raw root, the directory that holds"
            " `obserwator-store.json`: the archives Archiwista downloads into"
            " (A-ADR-056). A new or moved directory needs the source `obserwator`"
            " to be available (`GET /sources`); Obserwator's data root there is"
            " refused with the reason `wrong_root`."
        ),
    )
    obserwator_data: str | None = Field(
        default=None,
        description=(
            "Obserwator's data root, the directory that holds"
            " `obserwator-data.json`: the series, station catalogs and analyses"
            " Obserwator builds from its raw root, which Archiwista only reads"
            " (A-ADR-056). A new or moved directory needs the source `obserwator`"
            " to be available; a raw root, or a store written before Obserwator"
            " kept a data root and not yet split, is refused with the reason"
            " `wrong_root`."
        ),
    )
    kind: StoreKind | None = Field(
        default=None,
        description="`local` or `share`; detected from the file system when omitted.",
    )
    path_aliases: dict[str, str] = Field(
        default_factory=dict,
        description="Local path prefix → the same share's prefix on another computer.",
    )

    @classmethod
    def of(cls, store: StoreConfig) -> Self:
        """Return the model of a configured store."""
        return cls(
            id=store.id,
            name=store.name,
            kartograf=None if store.kartograf is None else str(store.kartograf),
            obserwator=None if store.obserwator is None else str(store.obserwator),
            obserwator_data=(
                None if store.obserwator_data is None else str(store.obserwator_data)
            ),
            kind=store.kind,
            path_aliases=dict(store.path_aliases),
        )


class BasemapSettings(BaseModel):
    """A base map of the deployment's own, after Nogat's catalogue (A-ADR-061)."""

    model_config = _examples(_BASEMAP_EXAMPLE)

    id: str = Field(
        description=(
            "Identifier the switcher and the preferences keep: lower-case letters,"
            " digits, `-` and `_`, at most 32 characters, never a catalogue id or"
            " `none`."
        )
    )
    name: str = Field(description="Name shown in the switcher.")
    kind: BasemapKind = Field(
        default="xyz",
        description=(
            "`xyz` raster tiles, `wms` (GetMap tiles of 256 px in EPSG:3857), or"
            " `vector`: the TileJSON of OpenMapTiles vector tiles, drawn in the"
            " kit's grey style with Polish names."
        ),
    )
    url: str = Field(
        description=(
            "Tile template with {z}/{x}/{y}, a WMS address, or a TileJSON address"
            " (its tiles on the same origin)."
        )
    )
    attribution: str = Field(description="The credit the map shows for it.")
    grayscale: bool = Field(default=False, description="Raster tiles in grey.")

    @classmethod
    def of(cls, basemap: BasemapConfig) -> Self:
        """Return the model of an own base map."""
        return cls(
            id=basemap.id,
            name=basemap.name,
            kind=basemap.kind,
            url=basemap.url,
            attribution=basemap.attribution,
            grayscale=basemap.grayscale,
        )


class BasemapCredit(BaseModel):
    """The credit of a base map: the words its attribution shows and their links."""

    model_config = _examples(_BASEMAP_ENTRY_EXAMPLES[0]["credit"])

    text: str
    links: list[tuple[str, str]] = Field(
        default_factory=list,
        description="Pairs of a word of `text` and the address it links to.",
    )


# An entry of the page passes the fields a later kit adds through.
_BASEMAP_ENTRY_CONFIG = _examples(*_BASEMAP_ENTRY_EXAMPLES)
_BASEMAP_ENTRY_CONFIG["extra"] = "allow"


class BasemapEntry(BaseModel):
    """A base map the map offers, in the shape of Nogat's catalogue.

    The kit's `nogat-basemaps.json` (Nogat's design/README.md, "Basemaps"),
    which the page hands its switcher and adapter as it is; a later kit may add
    fields, which pass through.
    """

    model_config = _BASEMAP_ENTRY_CONFIG

    id: str
    label: str = Field(description="The switcher's label.")
    kind: Literal["vector", "raster"] = Field(
        description=(
            "`vector`: `url` is a TileJSON of the OpenMapTiles schema; `raster`: a"
            " tile template with {z}, {x} and {y}, or a WMS with {bbox-epsg-3857}."
        )
    )
    url: str
    origin: str = Field(
        description="The origin of `url`, the only one the CSP names for it."
    )
    minzoom: int | float | None = None
    maxzoom: int | float | None = None
    bounds: list[float] | None = Field(
        default=None, description="`[west, south, east, north]` no request leaves."
    )
    grey: bool = Field(default=False, description="A raster drawn grey.")
    default: bool = Field(
        default=False,
        description="Whether the map may open on it: never for an own base map.",
    )
    credit: BasemapCredit
    blocks: list[str] | None = Field(
        default=None,
        description=(
            "The regulamin's blocks a catalogue entry needs; `null` for an own"
            " base map."
        ),
    )


class DerivedDirectory(BaseModel):
    """A directory Archiwista takes from `nogat.toml`, and where it was found."""

    model_config = _examples(_DERIVED_DIRECTORY_EXAMPLE)

    path: str
    source: DefaultRootSource = Field(
        description=(
            "Where it was found: `default` (the producer's own directory under the"
            " data directory), `env` (an environment variable), `dotenv` (the same"
            " variable in a `.env` file) or `file` (`nogat.toml`)."
        )
    )
    name: str | None = Field(
        description=(
            "The variable or the key that gave it (`[nogat] data_dir` for the"
            " project directory); null for a producer's default."
        )
    )


class DerivedSettings(BaseModel):
    """What Archiwista takes from `nogat.toml` (ADR-066), read only.

    The default store and the project directory are derived each time the
    server starts and never written to `config.toml`: `PUT /settings` keeps
    them in effect whether its body gives them back or leaves them out.
    """

    model_config = _examples(_DERIVED_EXAMPLE)

    store: str | None = Field(
        default=None,
        description=(
            "The id of the default store, the first of `stores`: the producers'"
            " default roots (`GET /sources`) that exist with their marker. Null"
            " without such a root, or when `config.toml` names stores of its own"
            " without `default_store = true`."
        ),
    )
    directories: dict[str, DerivedDirectory] = Field(
        default_factory=dict,
        description=(
            "Where each directory of the default store was found, by its field"
            " (`kartograf`, `obserwator`, `obserwator_data`)."
        ),
    )
    project_dir: DerivedDirectory | None = Field(
        default=None,
        description=(
            "`<data_dir>/projects` of `nogat.toml`, the first of `project_dirs`,"
            " when it exists; null otherwise."
        ),
    )

    @classmethod
    def of(cls, derived: DerivedPaths) -> Self:
        """Return the model of what the settings in effect take from nogat.toml."""
        store = derived.store
        directories = {} if store is None else store.directory_paths()
        return cls(
            store=None if store is None else store.id,
            directories={
                field: DerivedDirectory(
                    path=str(path),
                    source=derived.origins[field].source,
                    name=derived.origins[field].name,
                )
                for field, path in directories.items()
            },
            project_dir=(
                None
                if derived.project_dir is None
                else DerivedDirectory(
                    path=str(derived.project_dir), source="file", name=derived.data_dir
                )
            ),
        )


class Settings(BaseModel):
    """All settings; PUT replaces all of them (omitted fields take defaults).

    The table `[team]` of the configuration file (team mode) is neither shown
    nor changed here: the server reads it when it starts. Nor is the file's
    `default_store`: the server keeps it, and writes `true` when a body adds a
    store beside the default store (ADR-066). `basemap_entries` is read only:
    what the map offers, built from the base-map settings; so is `derived`,
    what `nogat.toml` gives.
    """

    model_config = _examples(
        {
            "port": 8090,
            "offline": False,
            "scan_threads": 8,
            "scan_interval_local_min": 5,
            "scan_interval_share_min": 15,
            "full_scan_interval_h": 24,
            "project_dirs": [_PROJECT_DIRS],
            "stores": [_STORE_SETTINGS_EXAMPLE],
            "basemaps": ["openfreemap", "gugik-osm", "gugik-ortho"],
            "basemap_mirrors": {},
            "basemap_extra": [_BASEMAP_EXAMPLE],
            "basemap_entries": _BASEMAP_ENTRY_EXAMPLES,
            "store_write_for_all": False,
            "default_project_visibility": "public",
            "preview_cache_limit_gb": 20,
            "preview_warm_after_scan": False,
            "network_jobs_per_person": 2,
            "action_log_retention_days": 365,
        },
        closed=True,
    )

    port: int = Field(
        default=8090,
        ge=1024,
        le=65535,
        description="Port of the server (on 127.0.0.1 in local mode).",
    )
    offline: bool = Field(
        default=False,
        description="No external request from the browser (no base maps).",
    )
    scan_threads: int = Field(
        default=8, ge=1, le=64, description="Threads reading a store on a share."
    )
    scan_interval_local_min: int = Field(default=5, ge=1, le=1440)
    scan_interval_share_min: int = Field(default=15, ge=1, le=1440)
    full_scan_interval_h: int = Field(
        default=24,
        ge=1,
        le=720,
        description=(
            "Hours between scheduled full control scans; only a full scan"
            " notices files deleted or added inside known version directories."
        ),
    )
    project_dirs: list[str] = Field(
        default_factory=list, description="Absolute directories searched for projects."
    )
    stores: list[StoreSettings] = Field(default_factory=list)
    derived: DerivedSettings = Field(
        default_factory=DerivedSettings,
        description=(
            "Read only, `PUT` ignores it: the default store and project directory"
            " of `nogat.toml` among `stores` and `project_dirs` (ADR-066)."
        ),
        json_schema_extra={"readOnly": True},
    )
    basemaps: list[str] = Field(
        default_factory=lambda: list(catalogue_ids()),
        description=(
            "The ids of the base maps of Nogat's catalogue the map offers"
            " (`nogat-basemaps.json`: `openfreemap`, `gugik-osm`, `gugik-ortho`),"
            " kept in the catalogue's order; every entry when omitted, `[]` none."
        ),
    )
    basemap_mirrors: dict[str, str] = Field(
        default_factory=dict,
        description=(
            "The deployment's copy of a catalogue entry: its id to the http(s)"
            " address of the copy (the TileJSON of a vector entry, the tile"
            " template of a raster one), drawn as the entry, its origin in the"
            " CSP in the provider's place."
        ),
    )
    basemap_extra: list[BasemapSettings] = Field(
        default_factory=list,
        description=(
            "The deployment's own base maps, offered after the catalogue's, each"
            " with its credit."
        ),
    )
    basemap_entries: list[BasemapEntry] = Field(
        default_factory=list,
        description=(
            "Read only, `PUT` ignores it: the base maps the map offers in the"
            " catalogue's shape, the allowed entries in its order with their"
            " copies, then the own base maps; none in offline mode."
        ),
        json_schema_extra={"readOnly": True},
    )
    store_write_for_all: bool = Field(
        default=False,
        description="Everyone may write to stores, not only `store_writer` (v0.3).",
    )
    default_project_visibility: DefaultProjectVisibility = Field(
        default="public",
        description="Visibility of a project without its own access entry.",
    )
    preview_cache_limit_gb: int = Field(
        default=20,
        ge=1,
        le=10_000,
        description="Preview cache limit in GB; the least recently used go first.",
    )
    preview_warm_after_scan: bool = Field(
        default=False,
        description=(
            "After a scan that indexed new versions of a store, prepare the first"
            " look at them (a `preview_warm` job of the scheduler, `params.since`"
            " the scan's start); off by default."
        ),
    )
    own_data_dirs: dict[str, str] = Field(
        default_factory=dict,
        description=(
            "Data folder of a project by its directory (after realpath); set with"
            " `PUT /projects/{project}/data-dir`. Without one:"
            f" `<project>/{ENGLISH.data}` (`<project>/{POLISH.data}` in a project in"
            " 0.5.0's names)."
        ),
    )
    network_jobs_per_person: int = Field(
        default=2,
        ge=1,
        le=10,
        description=(
            "Network jobs one person, with their agents, runs at once; further ones"
            " wait in the queue (v0.4)."
        ),
    )
    action_log_retention_days: int = Field(
        default=365,
        ge=30,
        le=3650,
        description="Days the action log keeps an entry (v0.4).",
    )

    @classmethod
    def of(cls, settings: AppSettings) -> Self:
        """Return the model of the settings in effect."""
        return cls(
            port=settings.port,
            offline=settings.offline,
            scan_threads=settings.scan_threads,
            scan_interval_local_min=settings.scan_interval_local_min,
            scan_interval_share_min=settings.scan_interval_share_min,
            full_scan_interval_h=settings.full_scan_interval_h,
            project_dirs=[str(path) for path in settings.project_dirs],
            stores=[StoreSettings.of(store) for store in settings.stores],
            derived=DerivedSettings.of(settings.derived),
            basemaps=list(settings.basemaps),
            basemap_mirrors=dict(settings.basemap_mirrors),
            basemap_extra=[BasemapSettings.of(item) for item in settings.basemap_extra],
            basemap_entries=[
                BasemapEntry.model_validate(entry)
                for entry in settings.basemap_entries()
            ],
            store_write_for_all=settings.store_write_for_all,
            default_project_visibility=settings.default_project_visibility,
            preview_cache_limit_gb=settings.preview_cache_limit_gb,
            preview_warm_after_scan=settings.preview_warm_after_scan,
            own_data_dirs=dict(settings.own_data_dirs),
            network_jobs_per_person=settings.network_jobs_per_person,
            action_log_retention_days=settings.action_log_retention_days,
        )


# Preferences ----------------------------------------------------------------

# The path aliases a person keeps, and the length of each of their prefixes.
MAX_PATH_ALIASES = 20
MAX_ALIAS_PREFIX_CHARS = 400


class PathAlias(BaseModel):
    """A prefix on the server and the same place on the person's computer.

    It changes only the paths the person is shown and copies
    (`CopyPath.personal`), never how the server reaches a file.
    """

    model_config = ConfigDict(extra="forbid")

    server: str = Field(
        min_length=1,
        max_length=MAX_ALIAS_PREFIX_CHARS,
        description="Absolute path prefix on the server, e.g. `/srv/data/`.",
    )
    personal: str = Field(
        min_length=1,
        max_length=MAX_ALIAS_PREFIX_CHARS,
        description="The same place as the person's computer has it, e.g. `Y:\\`.",
    )

    @field_validator("server")
    @classmethod
    def _absolute_on_the_server(cls, value: str) -> str:
        stripped = value.strip()
        if not is_absolute_path(stripped):
            raise ValueError(message("preferences.server_not_absolute"))
        return stripped

    @field_validator("personal")
    @classmethod
    def _not_blank(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError(message("preferences.personal_blank"))
        return stripped


class Preferences(BaseModel):
    """A person's own preferences (ADR-047 decision 6); PUT replaces them all.

    The local owner's in local mode; an agent has its account's. A field the
    body omits takes its default.
    """

    model_config = _examples(
        {
            "year_types": {"hydro": "hydrological", "meteo": "hydrological"},
            "basemap": "openfreemap",
            "path_aliases": [{"server": "/srv/data/", "personal": "Y:\\"}],
        },
        closed=True,
    )

    year_types: YearTypes = Field(
        default=DEFAULT_YEAR_TYPES,
        description=(
            "The year type remembered for hydro and for meteo data: the numbering"
            " of the station views without `year_type`."
        ),
    )
    basemap: str | None = Field(
        default=None,
        description=(
            "The base map of the map in team mode: the id of one the map offers"
            ' (`basemap_entries` of `GET /settings`), `""` for none, `null` for the'
            " default (the first allowed catalogue entry that is a default, else"
            " none). Outside team mode the browser keeps the choice."
        ),
    )
    path_aliases: list[PathAlias] = Field(
        default_factory=list,
        max_length=MAX_PATH_ALIASES,
        description=(
            "Prefixes on the server with the same places on the person's computer"
            " (at most 20): the first one whose prefix holds a path gives"
            " `personal` of its copy path. Only shown and copied, never used to"
            " reach a file."
        ),
    )

    def personal_path(self, path: str) -> str | None:
        """Return a path on the server through the first alias that holds it."""
        for alias in self.path_aliases:
            found = aliased_path(path, alias.server, alias.personal)
            if found is not None:
                return found
        return None


# The action log --------------------------------------------------------------

_ACTION_ENTRY_EXAMPLE = {
    "id": 1204,
    "at": "2026-10-26T13:02:11Z",
    "actor": "marek.lis",
    "actor_kind": "user",
    "session": "b7e3c1d94a",
    "client": "192.0.2.31",
    "action": "job.start",
    "target": "3f9c1a7e5b2d4c60",
    "outcome": "ok",
    "before": None,
    "after": None,
    "details": {"kind": "download", "store": _STORE},
    "target_path": None,
}
_ACTION_DENIED_EXAMPLE = {
    "id": 1203,
    "at": "2026-10-26T12:39:40Z",
    "actor": "kasia.wrona",
    "actor_kind": "user",
    "session": "51d0e8c2f7",
    "client": "192.0.2.22",
    "action": "permission.denied",
    "target": _STORE,
    "outcome": "denied",
    "before": None,
    "after": None,
    "details": {"action": "store.write", "route": "POST /jobs"},
    "target_path": None,
}
# An action's name (``session.login``) or a group's prefix (``session.``).
ACTION_FILTER_PATTERN = r"^[a-z][a-z_]*\.(?:[a-z][a-z_]*)?$"


class ActionEntryModel(BaseModel):
    """An entry of the action log: who did what, when, from where, how it ended."""

    model_config = _examples(_ACTION_ENTRY_EXAMPLE, _ACTION_DENIED_EXAMPLE)

    id: int = Field(description="Order of the entries: a later one has a greater id.")
    at: datetime = Field(description="When (UTC).")
    actor: str = Field(
        description=(
            "Who: an account id; `local`, the owner of a local installation, also"
            " for the server's scheduler; `-` before a sign-in."
        )
    )
    actor_kind: ActorKind | None = Field(
        description=(
            "How: `local_owner`, `user`, `agent` (acting for `actor`), `scheduler`"
            " or `anonymous`; null for an entry written before v0.4."
        )
    )
    session: str | None = Field(
        description=(
            "Label of the session the action came from; null at the terminal and"
            " for the scheduler."
        )
    )
    client: str | None = Field(
        description="Client address of the request; null at the terminal."
    )
    action: str = Field(
        description=(
            "What, e.g. `user.add`, `job.start`, `permission.denied`, `log.export`"
            " (the names of SPEC 10.2)."
        )
    )
    target: str = Field(
        description=(
            "What the action was about: an account, a group, a project's stable `id`"
            " (its directory while its file has none, and in entries from before it"
            " had one), a job id, a ref, `settings` or `log`."
        )
    )
    outcome: Outcome = Field(description="`ok`, `denied` or `failed`.")
    before: dict[str, Any] | None = Field(
        description=(
            "The state before a change; null before an addition and for an action"
            " that changes no state."
        )
    )
    after: dict[str, Any] | None = Field(
        description=(
            "The state after a change; null after a removal and for an action that"
            " changes no state."
        )
    )
    details: dict[str, Any] | None = Field(
        description="What else the action tells, e.g. a job's `kind` and `store`."
    )
    target_path: str | None = Field(
        description=(
            "The directory of the project `target` names by its `id`, where it was"
            " last loaded from or deleted; null for any other target."
        )
    )

    @classmethod
    def of(cls, entry: ActionEntry) -> Self:
        """Return the model of an entry, as an export writes it too."""
        return cls.model_validate(entry_document(entry))


class ActionPage(BaseModel):
    """A page of the action log, newest entry first; `next_cursor` continues it."""

    model_config = _examples(
        {
            "items": [_ACTION_ENTRY_EXAMPLE, _ACTION_DENIED_EXAMPLE],
            "total": 1204,
            "next_cursor": 1203,
        }
    )

    items: list[ActionEntryModel]
    total: int = Field(
        ge=0, description="How many entries the filters select, all pages together."
    )
    next_cursor: int | None = Field(
        description="`cursor` of the next page; null on the last page."
    )

    @classmethod
    def of(cls, found: LogPage) -> Self:
        """Return the model of a page of the log."""
        return cls(
            items=[ActionEntryModel.of(entry) for entry in found.page.entries],
            total=found.total,
            next_cursor=found.page.next_cursor,
        )


class ActionFilters(BaseModel):
    """Which entries of the action log; unknown parameters are refused (`400`)."""

    model_config = ConfigDict(extra="forbid")

    actor: str | None = Field(
        default=None,
        min_length=1,
        max_length=64,
        description="Only the entries of this actor: an account id, `local` or `-`.",
        examples=["marek.lis"],
    )
    action: str | None = Field(
        default=None,
        max_length=64,
        pattern=ACTION_FILTER_PATTERN,
        description=(
            "Only this action (`session.login`), or every action of a group by its"
            " prefix ending with a dot (`session.`)."
        ),
        examples=["job."],
    )
    outcome: Outcome | None = Field(
        default=None, description="Only the entries with this outcome."
    )
    target: str | None = Field(
        default=None,
        min_length=1,
        max_length=1024,
        description="Only the entries about this target.",
        examples=["settings"],
    )
    since: AwareDatetime | None = Field(
        default=None,
        description="Only the entries at or after this time (ISO 8601 with a zone).",
        examples=["2026-10-01T00:00:00+02:00"],
    )
    until: AwareDatetime | None = Field(
        default=None,
        description="Only the entries before this time (ISO 8601 with a zone).",
        examples=["2026-10-27T00:00:00+01:00"],
    )

    def query(self) -> ActionQuery:
        """Return the query of the state database for these filters."""
        return ActionQuery(
            actor=self.actor,
            action=self.action,
            outcome=self.outcome,
            target=self.target,
            since=self.since,
            until=self.until,
        )


class ActionPageQuery(ActionFilters):
    """Filters and page of `GET /log`, newest entry first."""

    limit: int = Field(
        default=DEFAULT_PAGE_LIMIT, ge=1, le=MAX_PAGE_LIMIT, description="Page size."
    )
    cursor: int | None = Field(
        default=None,
        ge=1,
        description="`next_cursor` of the previous page of the same filters.",
    )

    def query(self) -> ActionQuery:
        """Return the query of the state database for this page."""
        return replace(super().query(), limit=self.limit, cursor=self.cursor)


class ActionExportQuery(ActionFilters):
    """Filters and format of `GET /log/export`."""

    format: ExportFormat = Field(
        default="jsonl",
        description=(
            "`jsonl`: JSON Lines, an `ActionEntryModel` per line; `csv`: a column per"
            " field of `ActionEntryModel`, objects as JSON text."
        ),
    )


# Areas and local coverage ---------------------------------------------------

_AREA_ID = "5f2b9c0e7d41a3b6"
_AREA_EXAMPLE = {
    "id": _AREA_ID,
    "name": "N-34-64-C-c-2-4",
    "source": "sheet",
    "geometry": _POLYGON,
    "bbox": [19.9375, 50.0417, 19.9688, 50.0625],
    "area_km2": 5.17,
    "area_crs": "EPSG:2180",
    "countries": ["PL"],
    "created_at": "2026-10-18T12:05:00Z",
}
_COUNTRY_COVERAGE_EXAMPLE = {
    "country": "PL",
    "crs": "EPSG:2180",
    "ratio": 0.8312,
    "percent": 83,
    "area_km2": 5.17,
    "covered_km2": 4.297,
    "versions_count": 3,
    "reason": None,
    "label": message("local.coverage_percent", "en", percent=83),
}


class AreaInput(BaseModel):
    """An area drawn on the map, the map view or a sheet: GeoJSON in WGS84.

    A file (GeoJSON, GeoPackage, Shapefile in a ZIP archive) is sent as the
    raw body instead (see `POST /areas`).
    """

    model_config = _examples(
        {"geometry": _POLYGON, "name": "N-34-64-C-c-2-4", "source": "sheet"},
        closed=True,
    )

    geometry: Geometry = Field(
        description=(
            "GeoJSON `Polygon` or `MultiPolygon` in WGS84 (longitude, latitude),"
            " at most 100 000 vertices."
        )
    )
    name: str | None = Field(
        default=None,
        max_length=200,
        description="Name shown with the area, e.g. a sheet code.",
    )
    source: Literal["drawn", "view", "sheet"] = Field(
        default="drawn",
        description=(
            "How the area was chosen: `drawn` (rectangle or polygon), `view` (the"
            " map view) or `sheet`."
        ),
    )


class Area(BaseModel):
    """An area kept in the index: geometry in WGS84, planar area, countries."""

    model_config = _examples(_AREA_EXAMPLE)

    id: str = Field(
        description="Area id; it comes from the geometry, so the same area keeps it."
    )
    name: str | None = Field(description="Name shown with the area.")
    source: str = Field(description="`drawn`, `view`, `sheet` or `file`.")
    geometry: Geometry = Field(description="GeoJSON polygon in WGS84.")
    bbox: list[float] = Field(description="`[min_lon, min_lat, max_lon, max_lat]`.")
    area_km2: float | None = Field(
        description="Area in km², measured in `area_crs`; null without a planar CRS."
    )
    area_crs: str | None = Field(
        description=(
            "Planar CRS of `area_km2`: of the first of `countries` in the order"
            " PL (EPSG:2180), CZ (EPSG:5514); null for other countries."
        )
    )
    countries: list[str] = Field(description="The producer's countries the area meets.")
    created_at: datetime

    @classmethod
    def of(cls, record: AreaRecord) -> Self:
        """Return the model of a kept area."""
        measured = record.area_km2 is not None
        return cls(
            id=record.id,
            name=record.name,
            source=record.source,
            geometry=record.geometry,
            bbox=list(polygon_bounds(record.geometry) or ()),
            area_km2=record.area_km2,
            area_crs=area_crs(record.countries) if measured else None,
            countries=list(record.countries),
            created_at=record.created_at,
        )


class AreaRef(BaseModel):
    """The area an answer is about."""

    model_config = _examples(
        {key: _AREA_EXAMPLE[key] for key in ("id", "name", "area_km2", "countries")}
    )

    id: str
    name: str | None
    area_km2: float | None
    countries: list[str]

    @classmethod
    def of(cls, record: AreaRecord) -> Self:
        """Return the reference of a kept area."""
        return cls(
            id=record.id,
            name=record.name,
            area_km2=record.area_km2,
            countries=list(record.countries),
        )


class CountryCoverage(BaseModel):
    """Local coverage of the area by the product in one country."""

    model_config = _examples(
        _COUNTRY_COVERAGE_EXAMPLE,
        {
            **_COUNTRY_COVERAGE_EXAMPLE,
            "country": None,
            "crs": None,
            "ratio": None,
            "percent": None,
            "area_km2": None,
            "covered_km2": None,
            "versions_count": 1,
            "reason": "no_planar_crs",
            "label": message("local.coverage_no_planar_crs", "en"),
        },
    )

    country: str | None = Field(
        description="Country of the files, e.g. `PL`; null for files without one."
    )
    crs: str | None = Field(description="Planar CRS of the measurement.")
    ratio: float | None = Field(
        description=(
            "Share of the area under the outlines of the current versions, 0–1"
            " (overlaps count once); null with `reason`."
        )
    )
    percent: int | None = Field(
        description="`ratio` in whole percent, rounded down: 100 only if fully covered."
    )
    area_km2: float | None = Field(description="The area in `crs`, km².")
    covered_km2: float | None = Field(description="Its covered part, km².")
    versions_count: int = Field(
        description="Current versions whose outline shares interior with the area."
    )
    reason: str | None = Field(
        description="Why there is no share: `no_planar_crs` or `empty_area`."
    )
    label: str = Field(description="Text for a person, e.g. `locally 83% of the area`.")

    @classmethod
    def of(cls, item: LocalCoverage) -> Self:
        """Return the model of one country's local coverage."""
        percent = None if item.ratio is None else _percent(item.ratio)
        return cls(
            country=item.country,
            crs=item.crs,
            ratio=item.ratio,
            percent=percent,
            area_km2=item.area_km2,
            covered_km2=item.covered_km2,
            versions_count=item.versions_count,
            reason=item.reason,
            label=_coverage_label(item, percent),
        )


class AreaCoverage(IndexAnswer):
    """Local state of a product for an area („lokalnie 83% obszaru”).

    The slots of the area are rescanned first (at most 500); when the store is
    unavailable, the rescan runs out of time or the area holds more slots, the
    answer comes from the index with `stale` and `stale_reason`.
    """

    model_config = _examples(
        {
            "area": {
                key: _AREA_EXAMPLE[key]
                for key in ("id", "name", "area_km2", "countries")
            },
            "store": _STORE,
            "product": "nmt",
            "segment": None,
            "results": [_COUNTRY_COVERAGE_EXAMPLE],
            "stale_reason": None,
            **_FRESH,
        }
    )

    area: AreaRef
    store: str = Field(description="Store id.")
    product: str = Field(description="Product, e.g. `nmt`.")
    segment: str | None = Field(description="The only segment measured, if asked for.")
    results: list[CountryCoverage] = Field(
        description=(
            "One result per country; empty when the store holds no version of the"
            " product for the area."
        )
    )
    stale_reason: str | None = Field(
        description=(
            "Why the slots were not rescanned first: `store_unavailable`,"
            " `refresh_timeout` or `too_many_slots`; null when they were."
        )
    )

    @classmethod
    def of(
        cls,
        record: AreaRecord,
        report: LocalCoverageReport,
        *,
        segment: str | None,
        freshness: Iterable[StoreFreshness],
    ) -> Self:
        """Return the answer of a local coverage report (``stale`` included)."""
        fields = staleness(freshness, {report.store})
        return cls(
            area=AreaRef.of(record),
            store=report.store,
            product=report.product,
            segment=segment,
            results=[CountryCoverage.of(item) for item in report.results],
            stale=report.stale or fields["stale"],
            stale_reason=report.stale_reason,
            stale_stores=fields["stale_stores"],
        )


class CoverageQuery(BaseModel):
    """The area, product and store of ``GET /local-coverage``."""

    model_config = ConfigDict(extra="forbid")

    area_id: str = Field(description="Area id (`POST /areas`).", examples=[_AREA_ID])
    product: str = Field(description="Product, e.g. `nmt`.", examples=["nmt"])
    store: str = Field(description="Store id.", examples=[_STORE])
    segment: str | None = Field(
        default=None,
        description="Only this segment (variant) of the product.",
        examples=[_SEGMENT],
    )


def _percent(ratio: float) -> int:
    """Whole percent rounded down, so that 100 means fully covered.

    Rounding to a millionth of a percent first absorbs the floating-point
    error of a measured full coverage.
    """
    return math.floor(round(ratio * 100, 6))


def _coverage_label(item: LocalCoverage, percent: int | None) -> str:
    if item.ratio is None or percent is None:
        if item.reason == "empty_area":
            return message("local.coverage_empty_area")
        return message("local.coverage_no_planar_crs")
    if percent == 0 and item.ratio > 0:
        return message("local.coverage_below_one")
    return message("local.coverage_percent", percent=percent)

"""Local SQLite index: schema, connection settings and rebuild on change.

The index (A-ADR-002) lives only on the local disk (``index.sqlite`` in the
local state, ``<state_dir>/archiwista``, A-ADR-067), never on a share. It is a
cache rebuilt from the producers' files, so a different ``SCHEMA_VERSION``
(``PRAGMA user_version``) means an atomic rebuild instead of a migration (SPEC 4.4):
every object is dropped and the current schema created in one transaction,
which readers in other processes see either before or after. Until the first
release every format is version 1 (Nogat REL-1.4, ECO-072), so an index
numbered before that (up to 18) is rebuilt as one of any other version. An
addition within version 1 (Nogat ECO-085: a column, a table or a value of a
constraint that older code never reads) keeps the number: an index of version
1 written before it is completed in place, in one transaction, by
``initialize`` (``_ADDITIONS``, A-ADR-059; a table whose constraint widens is
rebuilt with its rows), and keeps everything it holds.

Tables (version 1): ``stores`` with ``producer_readings`` (with which reading
each producer's files were last read whole), ``segments``, ``slots`` (with ``slot_key``,
the producer's own name of a slot), ``versions`` (with ``provider``, the
organisation that publishes the data, ``content_sha256``, the producer's
canonical content, the ``tier`` and ``publication`` its sidecar records, and
``outline_pending``, a footprint that waits for its unit's boundary)
with the 1:1 ``version_sidecars`` (raw sidecar) and
``version_shapes`` (outlines that are not plain boxes, native outlines, and
the map's simplified copy of a detailed outline; a WGS84 outline is the
polygon of the native rectangle or the boundary of the file's unit,
A-ADR-064), ``observations`` (the
publication history of a slot: a source served other bytes with the content
of a version, so no version was written), ``footprints`` (R*Tree of WGS84
boxes, versions with a footprint only), ``search`` (FTS5, one row per slot)
and ``issues``; ``projects`` (what each ``archiwista-project.json`` says,
with its state ``ok``, ``invalid`` or ``unsupported_schema``, the file's
stamp and the names of its folders, A-ADR-049, A-ADR-062) with
``project_stores`` (the store of each producer as
written and the configured store it matches), ``pin_groups`` (the sets with
their origin, ``open`` or ``closed`` with the digest of their closing) and
``pins`` (each set's pinned versions); ``version_calls`` (the call that
selects each version the projects pin again, or the producer's refusal);
``areas`` and ``availability`` (the last report of the availability at the
source of each area, producer and product); ``jobs`` (a job may end
``partial``) with ``job_events``, ``plans`` (the plan of each call of a
``check`` job) and ``job_claims`` (the positions an active ``download`` with
a plan fetches); ``station_catalogs`` and ``stations`` with the R*Tree
``station_points`` (the stations of the current version of each provider's
station catalog in a store); ``series_catalogs``, ``station_series`` and
``series_years`` (the coverage of each dataset's current series of
stations, a series of one version per month joined over its months) and
``skipped_series`` (the series slots of a unit the index does not know);
``session_tokens``; the own data of projects: ``own_folders``,
``own_files``, ``own_file_states`` (observed states, at most 200 per file),
``snapshots`` (``.versions/`` or ``.wersje/`` of a folder) and ``own_problems``; and
``index_info``. Public keys are a store's configured id (``stores.key``) and
paths relative to the store's producer directory; integer ids never leave
the index.
"""

import sqlite3
import threading
import weakref
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal, NamedTuple

from archiwista.errors import ArchiwistaError
from archiwista.paths import private_directory
from archiwista.wal import use_wal

SCHEMA_VERSION = 1
# RETURNING, UPDATE FROM, row values, upserts and json_each.
MIN_SQLITE_VERSION = (3, 35, 0)

type SchemaState = Literal["created", "current", "completed", "rebuilt"]

BUSY_TIMEOUT_MS = 10_000
_CACHE_KIB = 32_768
_READER_CACHE_KIB = 4_096
_MMAP_BYTES = 256 * 1024 * 1024

_TABLES = """
CREATE TABLE index_info (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
) WITHOUT ROWID;

CREATE TABLE stores (
    id INTEGER PRIMARY KEY,
    key TEXT NOT NULL UNIQUE,
    roots TEXT NOT NULL DEFAULT '{}',
    status TEXT NOT NULL DEFAULT 'unknown'
        CHECK (status IN ('unknown', 'available', 'unavailable')),
    status_at TEXT,
    detail TEXT,
    indexed_at TEXT
);

-- With which reading of its files a producer's whole store was read last
-- (``scanner.READING``): an older one is read again whole.
CREATE TABLE producer_readings (
    store_id INTEGER NOT NULL REFERENCES stores(id) ON DELETE CASCADE,
    producer TEXT NOT NULL,
    reading INTEGER NOT NULL,
    PRIMARY KEY (store_id, producer)
) WITHOUT ROWID;

CREATE TABLE segments (
    id INTEGER PRIMARY KEY,
    store_id INTEGER NOT NULL REFERENCES stores(id) ON DELETE CASCADE,
    producer TEXT NOT NULL,
    segment TEXT NOT NULL,
    product TEXT,
    country TEXT,
    dataset_key TEXT,
    name TEXT NOT NULL,
    known INTEGER NOT NULL DEFAULT 1,
    UNIQUE (store_id, producer, segment)
);

CREATE TABLE slots (
    id INTEGER PRIMARY KEY,
    store_id INTEGER NOT NULL REFERENCES stores(id) ON DELETE CASCADE,
    segment_id INTEGER NOT NULL REFERENCES segments(id) ON DELETE CASCADE,
    path TEXT NOT NULL,
    name TEXT NOT NULL,
    -- The producer's own name of the slot (opaque to the index); NULL where the
    -- slot is the standard path.
    slot_key TEXT,
    unit TEXT,
    product TEXT,
    country TEXT,
    status TEXT NOT NULL DEFAULT 'missing'
        CHECK (status IN ('ok', 'missing', 'no_sidecar', 'unreadable')),
    current_path TEXT,
    current_version_id INTEGER REFERENCES versions(id) ON DELETE SET NULL,
    full_sheet_path TEXT,
    full_sheet_version_id INTEGER REFERENCES versions(id) ON DELETE SET NULL,
    UNIQUE (store_id, path)
);
CREATE INDEX slots_order ON slots (name, path, store_id);
CREATE INDEX slots_segment ON slots (segment_id);
CREATE INDEX slots_unit ON slots (unit);
CREATE INDEX slots_product ON slots (product, country);
CREATE INDEX slots_current ON slots (current_version_id);
CREATE INDEX slots_full_sheet ON slots (full_sheet_version_id)
    WHERE full_sheet_version_id IS NOT NULL;

CREATE TABLE versions (
    id INTEGER PRIMARY KEY,
    store_id INTEGER NOT NULL REFERENCES stores(id) ON DELETE CASCADE,
    segment_id INTEGER NOT NULL REFERENCES segments(id) ON DELETE CASCADE,
    slot_id INTEGER NOT NULL REFERENCES slots(id) ON DELETE CASCADE,
    path TEXT NOT NULL,
    has_meta INTEGER NOT NULL DEFAULT 0,
    digest INTEGER,
    label TEXT,
    label_source TEXT,
    sha256 TEXT,
    -- The digest of the producer's canonical content (EntryMeta.content_sha256).
    content_sha256 TEXT,
    size_bytes INTEGER,
    data_year INTEGER,
    data_date TEXT,
    downloaded_at TEXT,
    dataset TEXT,
    dataset_key TEXT,
    provider TEXT,
    product TEXT,
    country TEXT,
    unit TEXT,
    campaign TEXT,
    survey_work_id TEXT,
    edition TEXT,
    full_sheet INTEGER,
    coverage REAL,
    parent_request TEXT,
    license TEXT,
    attribution TEXT,
    source_files TEXT,
    horizontal_crs TEXT,
    vertical_crs TEXT,
    resolution TEXT,
    nodata REAL,
    location TEXT NOT NULL DEFAULT 'none'
        CHECK (location IN ('footprint', 'country', 'none')),
    location_reason TEXT DEFAULT 'pending',
    location_source TEXT,
    native_crs TEXT,
    min_lon REAL,
    min_lat REAL,
    max_lon REAL,
    max_lat REAL,
    is_box INTEGER NOT NULL DEFAULT 0,
    state TEXT NOT NULL DEFAULT 'present' CHECK (state IN ('present', 'missing')),
    missing_since TEXT,
    indexed_at TEXT NOT NULL,
    -- What the sidecar records of data that are not the verified archive (Nogat
    -- ECO-084, Obserwator ADR-030 D6): the tier (``telemetry``, ``operational``)
    -- and the publication state of the source (``public``, ``private``); NULL
    -- for none. Additions within version 1, last as ``_ADDITIONS`` adds them.
    tier TEXT,
    publication TEXT,
    -- 1: a footprint the producer can draw closer once it has the boundary of
    -- the file's unit (A-ADR-064); the next full scan and the ``footprints``
    -- job ask again. An addition within version 1.
    outline_pending INTEGER NOT NULL DEFAULT 0,
    UNIQUE (store_id, path)
);
CREATE INDEX versions_slot ON versions (slot_id, path);
CREATE INDEX versions_segment ON versions (segment_id);
CREATE INDEX versions_year ON versions (data_year);
-- SHA-256 prefix search; also covers disk usage (each content once).
CREATE INDEX versions_sha256
    ON versions (sha256, store_id, state, segment_id, size_bytes);
CREATE INDEX versions_group ON versions (parent_request)
    WHERE parent_request IS NOT NULL;
CREATE INDEX versions_missing ON versions (store_id) WHERE state = 'missing';
CREATE INDEX versions_unlocated ON versions (store_id) WHERE location = 'none';

-- The publication history of a slot: a source served other bytes with the
-- content of the version ``version_path``, so the producer wrote no version.
-- Never a version: no count, no current version and no usage follows from it.
CREATE TABLE observations (
    id INTEGER PRIMARY KEY,
    store_id INTEGER NOT NULL REFERENCES stores(id) ON DELETE CASCADE,
    segment_id INTEGER NOT NULL REFERENCES segments(id) ON DELETE CASCADE,
    slot_id INTEGER NOT NULL REFERENCES slots(id) ON DELETE CASCADE,
    path TEXT NOT NULL,
    version_path TEXT,
    seen_at TEXT NOT NULL,
    url TEXT,
    etag TEXT,
    last_modified TEXT,
    size_bytes INTEGER,
    sha256 TEXT,
    UNIQUE (store_id, path)
);
CREATE INDEX observations_slot ON observations (slot_id, seen_at);
CREATE INDEX observations_segment ON observations (segment_id);

CREATE TABLE version_sidecars (
    version_id INTEGER PRIMARY KEY REFERENCES versions(id) ON DELETE CASCADE,
    raw TEXT NOT NULL
);

-- ``display``: the WGS84 outline simplified for the map (A-ADR-064), when
-- that saves much; ``wgs84`` stays the outline of the area tests and the card.
CREATE TABLE version_shapes (
    version_id INTEGER PRIMARY KEY REFERENCES versions(id) ON DELETE CASCADE,
    wgs84 TEXT,
    native TEXT,
    display TEXT
);

CREATE VIRTUAL TABLE footprints USING rtree (
    id, min_lon, max_lon, min_lat, max_lat
);

CREATE VIRTUAL TABLE search USING fts5 (
    unit, name, segment, labels, tokenize = 'unicode61 remove_diacritics 2'
);

CREATE TABLE issues (
    id INTEGER PRIMARY KEY,
    store_id INTEGER NOT NULL REFERENCES stores(id) ON DELETE CASCADE,
    segment_id INTEGER NOT NULL REFERENCES segments(id) ON DELETE CASCADE,
    slot_id INTEGER REFERENCES slots(id) ON DELETE CASCADE,
    path TEXT NOT NULL,
    code TEXT NOT NULL,
    origin TEXT NOT NULL DEFAULT 'scan' CHECK (origin IN ('scan', 'check')),
    first_seen_at TEXT NOT NULL,
    UNIQUE (store_id, path, code)
);
CREATE INDEX issues_segment ON issues (segment_id);
CREATE INDEX issues_slot ON issues (slot_id);

-- A project is its directory holding archiwista-project.json (A-ADR-049).
CREATE TABLE projects (
    id INTEGER PRIMARY KEY,
    key TEXT NOT NULL UNIQUE,
    path TEXT NOT NULL UNIQUE,
    -- The project directory after realpath: the key of its data folder
    -- (own_folders.project), of its folder in the settings and, while its
    -- file has no stable id, of its access entry in the state database.
    access_key TEXT NOT NULL,
    name TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    state TEXT NOT NULL CHECK (state IN ('ok', 'invalid', 'unsupported_schema')),
    problem TEXT,
    -- JSON: the pointer and rule of an invalid file, the schema of a newer one.
    problem_detail TEXT,
    created_at TEXT,
    created_by TEXT,
    area_path TEXT,
    area_sha256 TEXT,
    area_id TEXT REFERENCES areas(id) ON DELETE SET NULL,
    area_state TEXT CHECK (area_state IN ('ok', 'missing', 'changed', 'invalid')),
    file_mtime_ns INTEGER NOT NULL,
    file_size INTEGER NOT NULL,
    scanned_at TEXT NOT NULL,
    -- The names of the project's folders: 'en' (the file's member layout) or
    -- 'pl' (none); NULL until the file is read again: a row written before
    -- the addition, read again at the next scan (``project_stamps``). An
    -- addition within version 1 (``_ADDITIONS``, A-ADR-062).
    layout TEXT,
    -- The stable id of the project's file (A-ADR-071), then the key of its
    -- access entry, and the ``scanned_at`` of the write that read it
    -- (``PROJECT_ACCESS_KEY``); NULL while the file has none. Additions within
    -- version 1: an older Archiwista reads ``access_key`` alone, so a private
    -- project stays private when a person goes back to it, and a row it writes
    -- has another ``scanned_at``, so its file is read again.
    stable_id TEXT,
    stable_id_at TEXT
);
CREATE INDEX projects_access ON projects (access_key);

-- The store of one producer's pins as the file writes it, and the configured
-- store it matches (NULL: none). An empty root: the file names none, this
-- host's store of the producer (ADR-066, within version 1).
CREATE TABLE project_stores (
    project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    producer TEXT NOT NULL,
    root TEXT NOT NULL,
    store_id INTEGER REFERENCES stores(id) ON DELETE SET NULL,
    PRIMARY KEY (project_id, producer)
) WITHOUT ROWID;

CREATE TABLE pin_groups (
    project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    position INTEGER NOT NULL,
    name TEXT NOT NULL,
    origin TEXT NOT NULL CHECK (origin IN ('plan', 'local')),
    producer TEXT,
    -- JSON: the calls of a plan group; the selections of either origin.
    calls TEXT,
    selections TEXT,
    -- A set in the making (open) or a frozen one (closed), with its closing.
    state TEXT NOT NULL DEFAULT 'closed' CHECK (state IN ('open', 'closed')),
    closed_at TEXT,
    closed_by TEXT,
    pins_sha256 TEXT,
    -- The recorded pins_sha256 against the digest of the pins (NULL: none).
    digest_state TEXT CHECK (digest_state IN ('ok', 'mismatch')),
    PRIMARY KEY (project_id, position)
) WITHOUT ROWID;

CREATE TABLE pins (
    id INTEGER PRIMARY KEY,
    project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    group_position INTEGER NOT NULL,
    producer TEXT NOT NULL,
    store_id INTEGER REFERENCES stores(id) ON DELETE SET NULL,
    version_path TEXT NOT NULL,
    sha256 TEXT NOT NULL,
    content_sha256 TEXT,
    size_bytes INTEGER NOT NULL,
    unit TEXT,
    label TEXT,
    pinned_at TEXT NOT NULL,
    pinned_by TEXT NOT NULL,
    -- JSON: the places of a plan group's calls whose runs pinned it.
    calls TEXT
);
CREATE INDEX pins_version ON pins (store_id, version_path);
CREATE INDEX pins_project ON pins (project_id, group_position);

-- The call that selects a stored version again (VersionCommandAdapter), or
-- the producer's text why there is none, as the producer of that version
-- (producer_version) answered: a version never changes, so its answer changes
-- only with the producer (A-ADR-049 D-10). A row whose producer_version is
-- not the installed one is asked again. call is the JSON of the CommandCall.
-- refusal is the English text and refusal_pl the Polish one, an addition within
-- version 1: NULL for a text that is the same in both or was kept in one only.
CREATE TABLE version_calls (
    store_id INTEGER NOT NULL REFERENCES stores(id) ON DELETE CASCADE,
    version_path TEXT NOT NULL,
    producer_version TEXT NOT NULL,
    call TEXT,
    refusal TEXT,
    refusal_pl TEXT,
    PRIMARY KEY (store_id, version_path)
) WITHOUT ROWID;

CREATE TABLE areas (
    id TEXT PRIMARY KEY,
    name TEXT,
    source TEXT NOT NULL,
    geometry TEXT NOT NULL,
    area_km2 REAL,
    countries TEXT NOT NULL DEFAULT '[]',
    min_lon REAL NOT NULL,
    min_lat REAL NOT NULL,
    max_lon REAL NOT NULL,
    max_lat REAL NOT NULL,
    created_at TEXT NOT NULL
);

-- The last report of each area, producer and product; the job is kept by id
-- only, as jobs are pruned.
CREATE TABLE availability (
    area_id TEXT NOT NULL REFERENCES areas(id) ON DELETE CASCADE,
    producer TEXT NOT NULL,
    product TEXT NOT NULL,
    checked_at TEXT NOT NULL,
    report TEXT NOT NULL,
    job_id TEXT,
    PRIMARY KEY (area_id, producer, product)
) WITHOUT ROWID;

CREATE TABLE jobs (
    id TEXT PRIMARY KEY,
    kind TEXT NOT NULL,
    actor TEXT NOT NULL,
    actor_kind TEXT NOT NULL CHECK (
        actor_kind IN ('local_owner', 'user', 'agent', 'scheduler')
    ),
    session TEXT,
    store TEXT,
    params TEXT NOT NULL DEFAULT '{}',
    state TEXT NOT NULL CHECK (
        state IN (
            'queued', 'running', 'succeeded', 'partial', 'failed', 'interrupted',
            'cancelled'
        )
    ),
    created_at TEXT NOT NULL,
    started_at TEXT,
    finished_at TEXT,
    pid INTEGER,
    summary TEXT,
    error TEXT
);
CREATE INDEX jobs_store ON jobs (store, kind, created_at);
CREATE INDEX jobs_state ON jobs (state);
-- GET /jobs pages newest first.
CREATE INDEX jobs_created ON jobs (created_at, id);

CREATE TABLE job_events (
    job_id TEXT NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
    seq INTEGER NOT NULL,
    type TEXT NOT NULL,
    data TEXT NOT NULL DEFAULT '{}',
    at TEXT NOT NULL,
    PRIMARY KEY (job_id, seq)
) WITHOUT ROWID;

-- The plan of each call of a ``check`` job: what a run of the call would do in a
-- store (``call`` is its place in the job's ``calls``).
CREATE TABLE plans (
    job_id TEXT NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
    call INTEGER NOT NULL,
    store TEXT NOT NULL,
    line TEXT NOT NULL,
    plan TEXT NOT NULL,
    PRIMARY KEY (job_id, call)
) WITHOUT ROWID;

-- The positions to download a running ``download`` with a plan fetches (ADR-047):
-- one claimant per store and path, so another download of the store leaves
-- the position out. Claims end with their job.
CREATE TABLE job_claims (
    job_id TEXT NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
    store TEXT NOT NULL,
    path TEXT NOT NULL,
    unit TEXT NOT NULL,
    PRIMARY KEY (store, path)
) WITHOUT ROWID;
CREATE INDEX job_claims_job ON job_claims (job_id);

-- The catalog version each provider's stations were read from (SPEC 4.4): the
-- rows are replaced when the current version of the catalog's slot changes.
CREATE TABLE station_catalogs (
    store_id INTEGER NOT NULL REFERENCES stores(id) ON DELETE CASCADE,
    provider TEXT NOT NULL,
    producer TEXT NOT NULL,
    slot_path TEXT NOT NULL,
    version_path TEXT NOT NULL,
    read_at TEXT NOT NULL,
    PRIMARY KEY (store_id, provider)
) WITHOUT ROWID;

-- The stations of the current catalog of each provider (SPEC 4.3, 4.8.1). A
-- code is text and belongs to its provider; a station without a point keeps
-- the catalog's reason (P13, A-ADR-022).
CREATE TABLE stations (
    id INTEGER PRIMARY KEY,
    store_id INTEGER NOT NULL REFERENCES stores(id) ON DELETE CASCADE,
    provider TEXT NOT NULL,
    code TEXT NOT NULL,
    kind TEXT,
    meteo_kind TEXT,
    name TEXT,
    river TEXT,
    hydrographic_code TEXT,
    river_order INTEGER,
    location TEXT NOT NULL CHECK (location IN ('point', 'none')),
    location_reason TEXT,
    location_source TEXT,
    location_uncertainty_m REAL,
    lon REAL,
    lat REAL,
    active INTEGER,
    established_year INTEGER,
    gauge_zero_m REAL,
    river_km REAL,
    elevation_m REAL,
    -- A groundwater object's kind (``bore``, ``spring``; Obserwator ADR-032),
    -- an addition within version 1 (``_ADDITIONS``).
    groundwater_kind TEXT,
    -- The systems of ``gauge_zero_m`` and ``elevation_m`` (Nogat DAT-5.2),
    -- additions within version 1.
    gauge_zero_vertical_crs TEXT,
    vertical_crs TEXT,
    UNIQUE (store_id, provider, code)
);
CREATE INDEX stations_code ON stations (code);
-- "The river with its tributaries" (P19) is a prefix of the code: a range scan.
CREATE INDEX stations_hydrographic ON stations (hydrographic_code);
CREATE INDEX stations_unlocated ON stations (store_id) WHERE location = 'none';

CREATE VIRTUAL TABLE station_points USING rtree (
    id, min_lon, max_lon, min_lat, max_lat
);

-- The series version each dataset's coverage was read from (SPEC 4.4, 4.8.4),
-- with what the labels need of it: the unit, the numbering of its archives,
-- the first year the source publishes and the known periods (JSON
-- [[from, to], ...], ISO dates). The rows are replaced when the current
-- version of the series' slot changes. A series kept as one version per
-- calendar month (Obserwator's hourly series) is one row of its dataset whose
-- ``slot_path`` and ``version_path`` are those of its latest month and
-- ``months`` every month read (JSON [[month, slot, version], ...] in month
-- order; NULL for a series of one version). The units ``week`` and ``hour`` and
-- ``months`` are an addition within version 1 (``_ADDITIONS``: the table is
-- rebuilt, its rows kept); a series of a unit the index does not know never
-- comes here (``skipped_series``).
CREATE TABLE series_catalogs (
    store_id INTEGER NOT NULL REFERENCES stores(id) ON DELETE CASCADE,
    dataset TEXT NOT NULL,
    producer TEXT NOT NULL,
    provider TEXT NOT NULL,
    kind TEXT,
    time_unit TEXT NOT NULL
        CHECK (time_unit IN ('day', 'week', 'month', 'half_year', 'hour')),
    year_type TEXT NOT NULL CHECK (year_type IN ('hydrological', 'calendar')),
    first_year INTEGER,
    periods TEXT NOT NULL,
    slot_path TEXT NOT NULL,
    version_path TEXT NOT NULL,
    read_at TEXT NOT NULL,
    months TEXT,
    PRIMARY KEY (store_id, dataset)
) WITHOUT ROWID;

-- A slot of a dataset's series whose coverage the index does not hold, with the
-- current version the producer refused because the index knows no series of
-- its unit (``read_series_index`` raised ``UnsupportedError``: a unit a later
-- producer may add; Nogat ECO-085, A-ADR-059). A scan reports a dataset when
-- the version of one of its slots changes and on a full scan. An addition
-- within version 1 (``_ADDITIONS``).
CREATE TABLE skipped_series (
    store_id INTEGER NOT NULL REFERENCES stores(id) ON DELETE CASCADE,
    slot_path TEXT NOT NULL,
    producer TEXT NOT NULL,
    dataset TEXT NOT NULL,
    version_path TEXT NOT NULL,
    read_at TEXT NOT NULL,
    PRIMARY KEY (store_id, slot_path)
) WITHOUT ROWID;

-- A variable of a station's series in the current version of a dataset's
-- series (IMGW-8): ``variable_key`` names it in the series index (``Q``,
-- ``Q_max@winter``); the first and last date with a value, the gaps between
-- them and the station's own known periods (JSON, NULL: the version's) as the
-- index gives them (of an hourly series the starts of hours, UTC times
-- ``YYYY-MM-DDTHH:MM:SSZ``, and the periods days; of a series of months joined
-- over its months), and the station's series file relative to the store (of
-- its latest month).
CREATE TABLE station_series (
    id INTEGER PRIMARY KEY,
    store_id INTEGER NOT NULL REFERENCES stores(id) ON DELETE CASCADE,
    dataset TEXT NOT NULL,
    provider TEXT NOT NULL,
    code TEXT NOT NULL,
    variable_key TEXT NOT NULL,
    variable TEXT NOT NULL,
    unit TEXT NOT NULL,
    period TEXT,
    first_date TEXT,
    last_date TEXT,
    with_value INTEGER NOT NULL,
    accumulated INTEGER NOT NULL,
    gaps TEXT NOT NULL,
    periods TEXT,
    file TEXT NOT NULL,
    sha256 TEXT NOT NULL,
    row_count INTEGER NOT NULL,
    UNIQUE (store_id, dataset, code, variable_key)
);
CREATE INDEX station_series_station ON station_series (provider, code);

-- Each year of a variable in both year types (one for half-year
-- characteristics): its units, the known ones and those with a value, from the
-- first year with a known unit to the last (SPEC 4.8.4).
CREATE TABLE series_years (
    series_id INTEGER NOT NULL REFERENCES station_series(id) ON DELETE CASCADE,
    year_type TEXT NOT NULL CHECK (year_type IN ('hydrological', 'calendar')),
    year INTEGER NOT NULL,
    units INTEGER NOT NULL,
    known INTEGER NOT NULL,
    with_value INTEGER NOT NULL,
    PRIMARY KEY (series_id, year_type, year)
) WITHOUT ROWID;

-- One-time session tokens (SHA-256 only) with who minted each (JSON: id and
-- kind; roles and groups are read for every request) and the label of the
-- session each opens; ``index_info`` holds the agent-session generation.
CREATE TABLE session_tokens (
    hash TEXT PRIMARY KEY,
    kind TEXT NOT NULL CHECK (kind IN ('startup', 'agent')),
    principal TEXT NOT NULL,
    label TEXT NOT NULL,
    created_at TEXT NOT NULL,
    expires_at TEXT NOT NULL,
    used_at TEXT
) WITHOUT ROWID;

CREATE TABLE own_folders (
    id INTEGER PRIMARY KEY,
    -- The project directory after realpath (projects.access_key).
    project TEXT NOT NULL UNIQUE,
    path TEXT NOT NULL,
    source TEXT NOT NULL CHECK (source IN ('default', 'setting')),
    state TEXT NOT NULL CHECK (state IN ('ok', 'missing', 'unreadable', 'invalid')),
    reason TEXT,
    scanned_at TEXT NOT NULL,
    files INTEGER NOT NULL DEFAULT 0,
    size_bytes INTEGER NOT NULL DEFAULT 0,
    snapshots INTEGER NOT NULL DEFAULT 0,
    snapshots_bytes INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE own_files (
    id INTEGER PRIMARY KEY,
    folder_id INTEGER NOT NULL REFERENCES own_folders(id) ON DELETE CASCADE,
    -- Relative to the folder, '/' separated, NFC; disk_path as named on disk.
    path TEXT NOT NULL,
    file_id TEXT NOT NULL,
    disk_path TEXT NOT NULL,
    -- Sizes and times of the file's files when it was read (JSON).
    stamp TEXT NOT NULL,
    kind TEXT NOT NULL,
    driver TEXT,
    members TEXT NOT NULL DEFAULT '[]',
    size_bytes INTEGER NOT NULL,
    modified_ns INTEGER NOT NULL,
    read_state TEXT NOT NULL
        CHECK (read_state IN ('ok', 'unrecognized', 'unreadable')),
    read_error TEXT,
    read_detail TEXT,
    retry INTEGER NOT NULL DEFAULT 0,
    content_method TEXT,
    content_sha256 TEXT,
    layers TEXT NOT NULL DEFAULT '[]',
    raster TEXT,
    feature_count INTEGER,
    native_crs TEXT,
    native_bbox TEXT,
    wgs84 TEXT,
    location_reason TEXT,
    change TEXT NOT NULL DEFAULT 'unsnapshotted'
        CHECK (change IN ('unsnapshotted', 'unchanged', 'changed')),
    last_snapshot TEXT,
    first_seen_at TEXT NOT NULL,
    changed_at TEXT NOT NULL,
    missing_since TEXT,
    UNIQUE (folder_id, path)
);
CREATE UNIQUE INDEX own_files_id ON own_files (folder_id, file_id);

CREATE TABLE own_file_states (
    own_file_id INTEGER NOT NULL REFERENCES own_files(id) ON DELETE CASCADE,
    seq INTEGER NOT NULL,
    observed_at TEXT NOT NULL,
    size_bytes INTEGER NOT NULL,
    modified_ns INTEGER NOT NULL,
    content_sha256 TEXT,
    feature_count INTEGER,
    PRIMARY KEY (own_file_id, seq)
) WITHOUT ROWID;

CREATE TABLE snapshots (
    id INTEGER PRIMARY KEY,
    folder_id INTEGER NOT NULL REFERENCES own_folders(id) ON DELETE CASCADE,
    -- The working file it copies (own_files.path; the file may be gone).
    path TEXT NOT NULL,
    file_id TEXT NOT NULL,
    label TEXT NOT NULL,
    state TEXT NOT NULL CHECK (state IN ('ok', 'invalid', 'modified')),
    created_at TEXT,
    content_method TEXT,
    content_sha256 TEXT,
    size_bytes INTEGER NOT NULL DEFAULT 0,
    stamp TEXT NOT NULL,
    document TEXT,
    -- The folder of the snapshots it lies in: '.versions', or '.wersje' (NULL:
    -- written before 0.5.1, which knew only '.wersje'). An addition within
    -- version 1 (``_ADDITIONS``, A-ADR-062).
    folder TEXT,
    UNIQUE (folder_id, path, label)
);
CREATE INDEX snapshots_file ON snapshots (folder_id, file_id, created_at);

-- Problems of a folder ('' path), its files and snapshots.
CREATE TABLE own_problems (
    folder_id INTEGER NOT NULL REFERENCES own_folders(id) ON DELETE CASCADE,
    code TEXT NOT NULL,
    path TEXT NOT NULL DEFAULT '',
    reason TEXT,
    first_seen_at TEXT NOT NULL,
    PRIMARY KEY (folder_id, code, path)
) WITHOUT ROWID;

CREATE TRIGGER versions_footprint_delete AFTER DELETE ON versions BEGIN
    DELETE FROM footprints WHERE id = OLD.id;
END;

CREATE TRIGGER slots_search_delete AFTER DELETE ON slots BEGIN
    DELETE FROM search WHERE rowid = OLD.id;
END;

CREATE TRIGGER stations_point_delete AFTER DELETE ON stations BEGIN
    DELETE FROM station_points WHERE id = OLD.id;
END;
"""


class _Addition(NamedTuple):
    """An addition within version 1 an index written before it lacks.

    A column (``column``, with its type) added last to ``table``, as ``ALTER
    TABLE`` adds it, so a new index and a completed one have the same columns;
    a whole table (``column`` ``None``: its statement of ``_TABLES``); or, with
    ``rebuilt``, a table that gets a constraint ``ALTER TABLE`` cannot change
    beside its new last ``column``: renamed, created again by its statement of
    ``_TABLES`` and given the rows of the old one, which is dropped. ``then``
    are statements run once, right after the addition, on the rows an index
    written before it holds (a new index has none to change).
    """

    table: str
    column: str | None = None
    rebuilt: bool = False
    then: tuple[str, ...] = ()


# Additions within version 1 (Nogat ECO-085, A-ADR-059), in the order they came:
# the tier and publication state of a version and a groundwater object's kind
# (Obserwator ADR-030, ADR-032), the series slots of a unit the index does not
# know, the units ``week`` and ``hour`` of ``series_catalogs`` with the months
# of a series kept as one version per month (its ADR-031, ADR-032), a
# project's layout with the folder of each snapshot (A-ADR-062), the
# footprints a unit's boundary may outline with the map's simplified outlines
# (A-ADR-064): a footprint taken from a file's header or its unit's envelope
# before them is asked again once, so a file of one unit gets its unit's
# boundary; a project's stable id (A-ADR-071); the Polish text of a refusal; and the
# systems of a station's heights with the reading each producer's store was last read
# with (A-ADR-076).
_ADDITIONS: tuple[_Addition, ...] = (
    _Addition("versions", "tier TEXT"),
    _Addition("versions", "publication TEXT"),
    _Addition("stations", "groundwater_kind TEXT"),
    _Addition("skipped_series"),
    _Addition("series_catalogs", "months TEXT", rebuilt=True),
    _Addition("projects", "layout TEXT"),
    _Addition("snapshots", "folder TEXT"),
    _Addition(
        "versions",
        "outline_pending INTEGER NOT NULL DEFAULT 0",
        then=(
            "UPDATE versions SET outline_pending = 1 WHERE location = 'footprint'"
            " AND location_source IN ('header', 'unit')",
        ),
    ),
    _Addition("version_shapes", "display TEXT"),
    _Addition("projects", "stable_id TEXT"),
    _Addition("projects", "stable_id_at TEXT"),
    _Addition("version_calls", "refusal_pl TEXT"),
    _Addition("stations", "gauge_zero_vertical_crs TEXT"),
    _Addition("stations", "vertical_crs TEXT"),
    _Addition("producer_readings"),
)
# The key of a project's access entry in the state database (``projects pr``).
PROJECT_ACCESS_KEY = "iif(pr.stable_id_at = pr.scanned_at, pr.stable_id, pr.access_key)"
# The name an old table takes while a rebuild copies its rows.
_REBUILT_SUFFIX = "_before_completion"


class IndexUnsupportedError(ArchiwistaError, RuntimeError):
    """The Python SQLite library lacks a feature the index needs.

    A ``store_unavailable`` (reason ``index_unsupported``).
    """

    default_code = "store_unavailable"
    default_reason = "index_unsupported"


def connect(path: Path, *, readonly: bool = False) -> sqlite3.Connection:
    """Open the index with Archiwista's connection settings.

    Parameters
    ----------
    path : Path
        The index file; ``initialize`` must have created it.
    readonly : bool, default False
        Refuse changes to the index (``query_only``); used by queries. A
        reader keeps a small private page cache and maps nothing: a server
        holds one reader per thread, and each memory map would count the
        same index pages again in its resident memory (SPEC 4.5: ≤ 500 MB);
        pages come from the operating system's file cache instead.

    Returns
    -------
    sqlite3.Connection
        In autocommit mode (``isolation_level=None``): callers open their
        transactions explicitly. It may be passed between threads but must
        be used by one thread at a time. The SQL function ``casefold(text)``
        folds the case of a text as Python does (SQLite's ``lower`` folds
        ASCII letters only); station searches compare names with it.
    """
    connection = sqlite3.connect(
        path,
        timeout=BUSY_TIMEOUT_MS / 1000,
        isolation_level=None,
        check_same_thread=False,
    )
    connection.execute(f"PRAGMA busy_timeout = {BUSY_TIMEOUT_MS}")
    connection.execute("PRAGMA synchronous = NORMAL")
    connection.execute("PRAGMA foreign_keys = ON")
    connection.execute("PRAGMA temp_store = MEMORY")
    cache_kib = _READER_CACHE_KIB if readonly else _CACHE_KIB
    connection.execute(f"PRAGMA cache_size = -{cache_kib}")
    connection.execute(f"PRAGMA mmap_size = {0 if readonly else _MMAP_BYTES}")
    connection.create_function("casefold", 1, _casefold, deterministic=True)
    if readonly:
        connection.execute("PRAGMA query_only = ON")
    return connection


def _casefold(text: str | None) -> str | None:
    """Return the case-folded text (``NULL`` stays ``NULL``): ``casefold`` of SQL."""
    return None if text is None else text.casefold()


class ThreadReaders:
    """Read-only connections of the index, one per live thread.

    Parameters
    ----------
    path : Path
        The index file; ``initialize`` must have created it before the first
        ``connection``.

    Notes
    -----
    A thread opens its connection (``connect(path, readonly=True)``, rows as
    ``sqlite3.Row``) on its first ``connection``. The connection lies in the
    thread's slot of a ``threading.local`` and closes when the thread ends,
    which releases the slot: a server's threads come and go (its thread pool
    ends a worker idle for 10 s), and every connection holds two file
    descriptors, the index's and its WAL's, so the connections open never
    outnumber the threads alive. ``close`` closes the connections of the
    threads still alive; a thread's next ``connection`` opens a new one.
    """

    def __init__(self, path: Path) -> None:
        self._path = path
        self._lock = threading.Lock()
        self._local = threading.local()
        # The finalizers of the open connections, and of those closed with
        # their threads since the last opening (dropped by the next).
        self._finalizers: list[weakref.finalize[[], _Reader]] = []

    def connection(self) -> sqlite3.Connection:
        """Return this thread's connection, opened on the thread's first call."""
        reader: _Reader | None = getattr(self._local, "reader", None)
        if reader is None:
            connection = connect(self._path, readonly=True)
            connection.row_factory = sqlite3.Row
            reader = _Reader(connection)
            with self._lock:
                self._finalizers = [item for item in self._finalizers if item.alive]
                self._finalizers.append(weakref.finalize(reader, connection.close))
                self._local.reader = reader
        return reader.connection

    def close(self) -> None:
        """Close the connection of every thread."""
        with self._lock:
            finalizers, self._finalizers = self._finalizers, []
            self._local = threading.local()
        for finalizer in finalizers:
            finalizer()


class _Reader:
    """A thread's connection, held by the thread's slot of ``ThreadReaders`` alone.

    The slot's release at the thread's end drops it, and its finalizer closes
    the connection.
    """

    __slots__ = ("__weakref__", "connection")

    def __init__(self, connection: sqlite3.Connection) -> None:
        self.connection = connection


def initialize(path: Path) -> SchemaState:
    """Create the index, keep a current one, or rebuild one of another version.

    Parameters
    ----------
    path : Path
        Index file; its directory is created when missing, and on POSIX
        closed to other accounts (``0700``, ``private_directory``).

    Returns
    -------
    SchemaState
        ``created`` for a new file, ``current`` when the schema already
        matches ``SCHEMA_VERSION``, ``completed`` when an index of
        ``SCHEMA_VERSION`` written before an addition within it got the
        additions (``_ADDITIONS``: what it holds stays), ``rebuilt`` when an
        index of another version (older or newer) was emptied and recreated.
        A rebuilt index is empty: the next full scan fills it again.

    Raises
    ------
    IndexUnsupportedError
        SQLite older than ``MIN_SQLITE_VERSION`` or built without FTS5,
        R*Tree or JSON functions.
    """
    _require_sqlite_features()
    private_directory(path.parent)
    connection = connect(path)
    try:
        use_wal(connection, timeout_ms=BUSY_TIMEOUT_MS)
        if _user_version(connection) == SCHEMA_VERSION:
            return _complete(connection)
        # Dropping tables with foreign keys enabled runs checked deletes; a
        # rebuild removes everything anyway.
        connection.execute("PRAGMA foreign_keys = OFF")
        connection.execute("BEGIN IMMEDIATE")
        try:
            version = _user_version(connection)
            if version == SCHEMA_VERSION:
                connection.execute("COMMIT")
                return _complete(connection)
            existing = _drop_all(connection)
            _create(connection, rebuilt_from=version if existing else None)
            connection.execute("COMMIT")
        except BaseException:
            connection.execute("ROLLBACK")
            raise
        if existing:
            # The rebuilt index is empty: give the dropped pages back.
            connection.execute("VACUUM")
        return "rebuilt" if existing else "created"
    finally:
        connection.close()


def _complete(connection: sqlite3.Connection) -> SchemaState:
    """Add to an index of ``SCHEMA_VERSION`` the additions it lacks, in place.

    One transaction, so a reader sees the index before or after it whole; the
    additions are looked for again inside it, so two processes opening an
    index at once add each one once.
    """
    if not _lacking(connection):
        return "current"
    connection.execute("BEGIN IMMEDIATE")
    try:
        lacking = _lacking(connection)
        for statement in lacking:
            connection.execute(statement)
        connection.execute("COMMIT")
    except BaseException:
        connection.execute("ROLLBACK")
        raise
    return "completed" if lacking else "current"


def _lacking(connection: sqlite3.Connection) -> list[str]:
    """Return the statements of the additions an index lacks, in their order."""
    tables = {
        str(name)
        for (name,) in connection.execute(
            "SELECT name FROM sqlite_schema WHERE type = 'table'"
        )
    }
    found: list[str] = []
    for table, column, rebuilt, then in _ADDITIONS:
        if column is None:
            if table not in tables:
                found += [_table_statement(table), *then]
            continue
        columns = [
            str(row[1]) for row in connection.execute(f'PRAGMA table_info("{table}")')
        ]
        if column.partition(" ")[0] in columns:
            continue
        if not rebuilt:
            found += [f'ALTER TABLE "{table}" ADD COLUMN {column}', *then]
            continue
        # No index, trigger or view names a rebuilt table, and no foreign key
        # refers to it: renaming it moves nothing else.
        old = f"{table}{_REBUILT_SUFFIX}"
        kept = ", ".join(f'"{name}"' for name in columns)
        found += [
            f'ALTER TABLE "{table}" RENAME TO "{old}"',
            _table_statement(table),
            f'INSERT INTO "{table}" ({kept}) SELECT {kept} FROM "{old}"',
            f'DROP TABLE "{old}"',
            *then,
        ]
    return found


def _table_statement(table: str) -> str:
    """Return the statement of ``_TABLES`` that creates a table."""
    return next(
        statement
        for statement in _statements(_TABLES)
        if f"CREATE TABLE {table} (" in statement
    )


def _require_sqlite_features() -> None:
    if sqlite3.sqlite_version_info < MIN_SQLITE_VERSION:
        minimum = ".".join(str(part) for part in MIN_SQLITE_VERSION)
        raise IndexUnsupportedError(
            f"SQLite {sqlite3.sqlite_version} is older than {minimum}"
        )
    probe = sqlite3.connect(":memory:")
    try:
        probe.execute("CREATE VIRTUAL TABLE f USING fts5 (a)")
        probe.execute("CREATE VIRTUAL TABLE r USING rtree (id, x0, x1, y0, y1)")
        probe.execute("SELECT value FROM json_each('[1]')")
    except sqlite3.OperationalError as error:
        raise IndexUnsupportedError(f"SQLite lacks a feature: {error}") from error
    finally:
        probe.close()


def _user_version(connection: sqlite3.Connection) -> int:
    return int(connection.execute("PRAGMA user_version").fetchone()[0])


def _drop_all(connection: sqlite3.Connection) -> bool:
    """Drop every schema object; return whether there was any."""
    objects = connection.execute(
        "SELECT type, name, sql FROM sqlite_schema"
        " WHERE type IN ('table', 'view') AND name NOT LIKE 'sqlite_%'"
    ).fetchall()
    # A virtual table drops its own shadow tables, so it goes first.
    for kind, name, sql in objects:
        if kind == "table" and str(sql or "").upper().startswith("CREATE VIRTUAL"):
            connection.execute(f'DROP TABLE IF EXISTS "{name}"')
    for kind, name in connection.execute(
        "SELECT type, name FROM sqlite_schema"
        " WHERE type IN ('table', 'view') AND name NOT LIKE 'sqlite_%'"
    ).fetchall():
        connection.execute(f'DROP {str(kind).upper()} IF EXISTS "{name}"')
    # Planner statistics of the old schema would mislead the new one.
    stats = connection.execute(
        "SELECT name FROM sqlite_schema WHERE name = 'sqlite_stat1'"
    ).fetchone()
    if stats is not None:
        connection.execute("DELETE FROM sqlite_stat1")
    return bool(objects)


def _create(connection: sqlite3.Connection, *, rebuilt_from: int | None) -> None:
    for statement in _statements(_TABLES):
        connection.execute(statement)
    now = datetime.now(UTC).isoformat(timespec="seconds")
    info = [("created_at", now)]
    if rebuilt_from is not None:
        info.append(("rebuilt_from", str(rebuilt_from)))
    connection.executemany("INSERT INTO index_info (key, value) VALUES (?, ?)", info)
    connection.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")


def _statements(script: str) -> list[str]:
    """Split the DDL script into statements (triggers contain semicolons)."""
    statements: list[str] = []
    current: list[str] = []
    for line in script.strip().splitlines():
        current.append(line)
        text = "\n".join(current).strip()
        if text and sqlite3.complete_statement(text):
            statements.append(text)
            current = []
    return statements

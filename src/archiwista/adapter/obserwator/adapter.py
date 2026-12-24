"""Obserwator store reads behind Archiwista's producer-neutral source interface.

Only names of ``obserwator.__all__`` are used. An Obserwator store is two roots
(Obserwator ADR-017, A-ADR-056): the raw root (``obserwator-store.json``) holds
the archives Archiwista downloads and the PMAXTP cells, the data root
(``obserwator-data.json``) the series, station catalogs, analyses, catchments
(Obserwator ADR-037) and profiles (its ADR-047) Obserwator builds from them.
``probe`` judges a raw root and ``probe_data`` a data root
(``DataRootAdapter``); every other method takes the root its path lies in,
which Archiwista tells by the path's first part
(``archiwista.sources.markers.DATA_TREES``). A scan maps the entries of
``iter_store`` of each root to ``SourceEntry`` values: archives, series,
station catalogs, analyses, catchments, profiles and PMAXTP cells are
``version`` entries, a version or an observation the producer cannot read is a
``problem`` with the producer's own problem code, and the observation register
of an archive slot (a source that republished the same content under a new
signal) is ``observation`` entries, never versions. The producer's own record
rides along as the entry's handle. The profiles of a dataset are listed as the
versions of one slot per calendar month (``profiles:<key>:<YYYY-MM>``), like
the months of a sub-daily series, and nothing in them is read: they are no
series (A-ADR-063).

Obserwator has no links and cannot scan one segment alone: a slot is the
directory that holds its versions (``<slot>/<label>_<sha8>/<file>``), named
by the producer's own slot (``slot_key``, e.g.
``archive:pl.imgw.hydro_daily:2024/codz_2024.zip``), and an entry's
``segment`` is its dataset, so the files of IMGW-PIB and ČHMÚ never mix.
``describe_segment`` names each dataset for people and gives it the family the
producer declares for it as a product (``hydro``, ``meteo``), which only groups
the datasets. The versions the index knows (``ScanScope.known_versions``) are
the ``skip_versions`` of ``iter_store``: they come back ``skipped``, with no
sidecar read. A slot has no link, so ``current_version`` asks Obserwator which
version of a slot is the current one, ``read_stations`` reads a provider's
station catalog version with ``read_catalog``, ``read_series_index`` the
index of a dataset's series version with ``read_series_index`` and
``read_values`` a station's values from it with ``read_series`` (Obserwator
reads the Parquet file; Archiwista imports no ``pyarrow``). Exceptions of the
producer surface as ``ProducerError`` with the message unchanged.
"""

import os
import re
import shlex
import tempfile
from collections.abc import Callable, Collection, Iterator, Mapping, Sequence
from contextlib import contextmanager
from datetime import date, datetime
from functools import cache
from pathlib import Path, PurePosixPath
from types import MappingProxyType
from typing import cast

from obserwator import (
    DatasetDescriptor,
    Meta,
    NormalizedRecord,
    ObserwatorError,
    SeriesIndex,
    StationCoverage,
    StationFeature,
    StationSeriesIndex,
    StoreEntry,
    StoreInfo,
    __version__,
    attribution,
    command_for_version,
    dataset_origins,
    datasets,
    get_dataset,
    get_provider,
    iter_store,
    provider_origin,
    providers,
    read_catalog,
    read_series,
    read_series_index,
    store_info,
    store_root,
)
from obserwator import current_version as current_of_slot
from obserwator import read_meta as read_sidecar

from archiwista.adapter.obserwator import PACKAGE, PRODUCER, SCHEMAS, actions
from archiwista.errors import (
    NotFoundError,
    ProducerError,
    SourceUnavailableError,
    UnsupportedError,
)
from archiwista.messages import message, with_detail
from archiwista.sources import (
    ActionPlan,
    ActionProgress,
    ActionResult,
    AreaCommand,
    AvailabilityNotice,
    AvailabilityReport,
    CommandCall,
    CommandInfo,
    DataOrigin,
    DefaultRoot,
    DefaultRootSource,
    EntryKind,
    EntryMeta,
    Extreme,
    Footprint,
    GeoJSONGeometry,
    OriginLines,
    ProviderCatalog,
    ScanScope,
    SeriesListing,
    SeriesValues,
    SourceEntry,
    SourceObservation,
    SourceSegment,
    SourceState,
    SourceStatus,
    Station,
    StationSeries,
    Statistic,
    TimeUnit,
    VariableCoverage,
)
from archiwista.sources.markers import (
    DATA_MARKERS,
    DATA_TREES,
    STORE_MARKERS,
    directory_field,
    foreign_markers,
)
from archiwista.values import as_mapping, as_text
from archiwista.vocabulary import height_system

# The marker of each root, and the schema of the marker, by whether it is the
# data root (Obserwator ADR-017).
_MARKERS: Mapping[bool, str] = MappingProxyType(
    {False: STORE_MARKERS[PRODUCER], True: DATA_MARKERS[PRODUCER]}
)
_SCHEMAS: Mapping[bool, str] = MappingProxyType(
    {False: "obserwator-store/1", True: "obserwator-data/1"}
)
# Obserwator's reason of a version whose call its metadata do not rebuild, and
# the option of a call that names the store root (A-ADR-049 D-10).
_NOT_REBUILDABLE = "command_not_rebuildable"
_ROOT = "root"
# The trees whose presence is the layout of a root of each kind, and the state
# file the server keeps in a default root: Obserwator's own rules
# (``init_store``; the data root's trees include ``profiles/`` of its ADR-047).
# A contract test compares them with its verdicts.
_LAYOUTS: Mapping[bool, frozenset[str]] = MappingProxyType(
    {False: frozenset({"archives", "pmaxtp"}), True: DATA_TREES[PRODUCER]}
)
_STATE_FILES = frozenset({"api_keys.json"})
# The codes of ``StoreInfo.problem_codes`` of a marker the producer refuses: a
# file that is no JSON object with a schema, one of another schema, or both
# markers in one directory.
_MARKER_REFUSED = frozenset(
    {"invalid_marker", "unsupported_store", "conflicting_markers"}
)
# A directory beside the versions of an archive slot: its observation register.
_REGISTER = "observations"
# Kinds of a slot ``<kind>:<dataset>[:<selector>]`` (Obserwator spec 13.7): the
# catchments (``catchments:pl.imgw.catchments``, Obserwator ADR-037) and the
# profiles of a month (``profiles:<key>:<YYYY-MM>``, its ADR-047) among them.
_SLOT_KINDS = frozenset(
    {"archive", "series", "catalog", "analyses", "catchments", "profiles", "pmaxtp"}
)
# The last part of the key of a provider's station catalog (``pl.imgw.stations``)
# and of its stored analyses (``pl.imgw.analyses``): slots of the data root that
# are no datasets of the registry.
_CATALOG = "stations"
_ANALYSES = "analyses"
# Obserwator's `meteo_kind` values by their name in the index (Obserwator ADR-022
# D5: a station of the current synop series is `synop`).
_METEO_KINDS = MappingProxyType({"synop": "synoptic"})
# The slot of a dataset's series: ``series:<dataset key>``, or one slot per month
# ``series:<dataset key>:<YYYY-MM>`` of a sub-daily series (Obserwator ADR-031),
# whose versions lie in ``series/versions/<slug>/…``.
_SERIES = "series"
_SERIES_TREE = ("series", "versions")
# The unit of each series a dataset builds, by the registry's time unit: the
# days, the weeks of ČHMÚ's weekly groundwater readings (ADR-032), the months,
# the half-years and the hours of a sub-daily series, one version per month
# (ADR-031). A series of any other unit, one Obserwator may add later, is refused
# as ``unsupported`` (reason ``series_unit``): its versions are listed, the
# coverage of its stations is not read (Nogat ECO-085, A-ADR-059).
_SERIES_UNITS: Mapping[str, TimeUnit] = {
    "day": "day",
    "week": "week",
    "month": "month",
    "half_year": "half_year",
    "hour": "hour",
}
_SERIES_UNIT = "series_unit"
# The month of a version of a sub-daily series, ``request.month`` of its sidecar.
_MONTH = re.compile(r"([0-9]{4})-(0[1-9]|1[0-2])")
# The unit of a dataset of half-year characteristics, and the statistics of
# its characteristics that are extremes, in the order of the registry.
_HALF_YEAR = "half_year"
_EXTREMES: tuple[Extreme, ...] = ("min", "max")
# The units of the datasets that hold statistics of a variable as variables of
# their own, ``<variable>_<statistic>`` (``Q_min``, ``Q_mean``, ``Q_max``).
_STATISTIC_UNITS = frozenset({"month", "half_year"})
_STATISTICS: Mapping[str, Statistic] = {"min": "min", "mean": "mean", "max": "max"}
# What a unit has when nothing is flagged, dated or counted (shared, never changed).
_NO_FLAGS: frozenset[str] = frozenset()
_NO_DATES: Mapping[str, tuple[datetime | None, datetime | None]] = MappingProxyType({})
_NO_COUNTS: Mapping[str, int] = MappingProxyType({})
# Trees whose files cover a whole country; the others have no place.
_COUNTRY_TREES = frozenset({"archives", "series"})
# The form of the data of each tree, for the lines their terms require
# (A-ADR-055): an archive is the provider's file as published, a series and an
# analysis are Obserwator's processed forms, a station catalog a processed form
# with its stations' positions. Their lines are Obserwator's (`_catalog`).
_FILE = "file"
_PROCESSED = "processed"
_POSITIONS = "stations"
_FORMS: Mapping[str, str] = MappingProxyType(
    {
        "archives": _FILE,
        "series": _PROCESSED,
        "analyses": _PROCESSED,
        "stations": _POSITIONS,
    }
)
# The origins whose lines a provider's station positions add to its own: the
# IMGW-PIB catalog takes them from the hydrological service hydro.imgw.pl
# (Obserwator's origin ``imgw_hydro``, A-ADR-055).
_POSITION_ORIGINS: Mapping[str, tuple[str, ...]] = MappingProxyType(
    {"IMGW": ("imgw_hydro",)}
)
# The state borders Obserwator checks station positions against (GUGiK's PRG,
# ČÚZK's RÚIAN): their lines G and Z hold their place in the order of the lines.
_BORDER_ORIGINS = ("gugik", "cuzk")
_PMAXTP_TREE = "pmaxtp"
# The dataset of a PMAXTP cell, whatever its provider.
_PMAXTP_DATASET = "pl.imgw.pmaxtp"
# The codes of an Obserwator error that say a slot has no current version, not that
# the store is unusable: a version of the slot is broken (``data_error``) or the
# producer cannot read the slot (``validation_error``: a link in its path, a key it
# does not know). ``io_error`` is a file the system cannot read and
# ``store_unavailable`` a root that is no store anymore.
_SLOT_UNREADABLE = frozenset({"data_error", "validation_error"})


class ObserwatorAdapter:
    """Read an Obserwator store, its raw root and its data root, for Archiwista.

    Parameters
    ----------
    supported_versions : str
        Obserwator versions Archiwista supports, e.g. ``">=3.2.0,<4"``.

    Notes
    -----
    Implements the source interface, ``DataRootAdapter`` (the data root beside
    the raw root, A-ADR-056), ``SegmentDescriptionAdapter`` (a
    dataset is a segment that cannot be read alone), ``CurrentVersionAdapter``
    (a slot has no link), ``StationCatalogAdapter`` (each provider's station
    catalog), ``SeriesIndexAdapter`` (the index of each dataset's series),
    ``SeriesValuesAdapter`` (a station's values), ``DefaultRootAdapter``
    (``store_root(kind="raw")``), ``VersionCommandAdapter``
    (``command_for_version`` of the raw root's versions),
    ``ExportFolderAdapter`` (every version under ``IMGW``),
    ``DataOriginAdapter`` (an archive is a provider's file as published, the
    other trees processed forms), ``ActionAdapter``
    (the download into the raw root, ``actions.py``),
    ``AreaCommandAdapter`` (which refuses every area: the archives are
    national files), ``RenamedCallAdapter`` (the names of a call of an earlier
    version, ``parse_command``) and ``ProductNameAdapter`` (a family is named
    after its stations); no other optional capability. ``cache_dir`` is the
    plugin's local directory (``SourceContext.cache_dir``): a run of a kept
    plan hands Obserwator its plan file there, outside every store.
    All methods may run in several threads at once; one iterator of
    ``iter_entries`` belongs to one thread.
    """

    producer = PRODUCER
    package = PACKAGE
    schemas: tuple[str, ...] = SCHEMAS

    def __init__(
        self, *, supported_versions: str, cache_dir: Path | None = None
    ) -> None:
        self.supported_versions = supported_versions
        self._cache_dir = cache_dir

    def probe(self, root: Path) -> SourceState:
        """Report whether ``root`` is a raw root of Obserwator that Archiwista reads.

        The marker is judged by its file name and schema (DEV-19.12), the
        other states by the names in the directory.

        Parameters
        ----------
        root : Path
            The raw root: the directory that holds ``obserwator-store.json``.

        Returns
        -------
        SourceState
            ``available`` for a raw root with a supported marker and for a new
            one (an empty directory, or one holding only the server's
            ``api_keys.json``: its first write creates the marker);
            ``incompatible`` with ``reason`` ``no_marker`` (the layout of a
            raw root without its marker: the ``hint`` is the command that
            writes it), ``wrong_root`` (Obserwator's data root),
            ``unsupported_marker`` (another schema, no usable marker, or both
            markers), ``foreign_store`` (the marker of another producer) or
            ``not_a_store`` (anything else, e.g. the parent of a store);
            ``error`` when the directory cannot be listed or Obserwator
            refuses the path.
        """
        return self._probe(root, data=False)

    def probe_data(self, root: Path) -> SourceState:
        """Report whether ``root`` is a data root of Obserwator that Archiwista reads.

        As ``probe``, for the directory that holds ``obserwator-data.json``:
        ``incompatible`` with ``reason`` ``wrong_root`` is a raw root, or a
        store written before Obserwator's ADR-017 that is not yet split (its
        marker is the raw root's); ``no_marker`` a data root without its
        marker (the hint is ``obserwator store init --kind data``).
        """
        return self._probe(root, data=True)

    def default_root(self) -> DefaultRoot:
        """Report the raw root Obserwator uses when a call names none.

        Read from ``obserwator.store_root(kind="raw")``: ``OBSERWATOR_RAW_ROOT``,
        the same variable in a ``.env`` file, ``[obserwator] raw_root`` of
        ``nogat.toml``, else ``<data_dir>/obserwator-raw`` (DEV-19.2, Obserwator
        ADR-017 D5). Archiwista names the root in every call, so it never uses
        this directory; it is an offer. The report looks for one file, the
        marker, and reads no store.

        Returns
        -------
        DefaultRoot
            The directory, the layer of the settings that gave it, whether it
            exists and whether it holds ``obserwator-store.json``.
        """
        return _default_root(data=False)

    def default_data_root(self) -> DefaultRoot:
        """Report the data root Obserwator uses when a call names none.

        Read from ``obserwator.store_root(kind="data")``: ``OBSERWATOR_ROOT``, the
        same variable in a ``.env`` file, ``[obserwator] root`` of
        ``nogat.toml``, else ``<data_dir>/obserwator``; ``marked`` tells whether
        it holds ``obserwator-data.json``. An offer, as ``default_root``.
        """
        return _default_root(data=True)

    def iter_entries(
        self, root: Path, *, scope: ScanScope | None = None
    ) -> Iterator[SourceEntry]:
        """Yield the entries of ``iter_store`` with the metadata of the pass.

        Parameters
        ----------
        root : Path
            The raw root or the data root: ``iter_store`` reads a root by its
            marker, and each entry's path is relative to it.
        scope : ScanScope or None, optional
            The store has no segments, units or parts, so only an empty scope
            is valid; ``known_versions`` becomes ``skip_versions``: the named
            versions come back ``skipped`` without ``meta``, and their
            directories are neither listed nor read.

        Yields
        ------
        SourceEntry
            Versions with their metadata (or ``skipped``), problems and
            observations; the ``handle`` is the producer's ``StoreEntry``.

        Raises
        ------
        SourceUnavailableError
            The store cannot be listed or becomes unreadable during the scan
            (e.g. a disconnected share).
        ProducerError
            Obserwator refused the path (a link in it, or ``..``).
        ValueError
            A scan of a segment, units or a part was asked for.
        """
        if scope is not None and (
            scope.segment is not None
            or scope.units is not None
            or scope.partition is not None
        ):
            raise ValueError(f"producer {self.producer!r} has no segments")
        return self._entries(root, {} if scope is None else scope.known_versions)

    def read_meta(self, entry: SourceEntry) -> EntryMeta:
        """Read the metadata of one entry again, on demand.

        Raises
        ------
        ProducerError
            The sidecar is missing, unreadable or of another schema.
        SourceUnavailableError
            The system cannot read it.
        """
        try:
            meta = read_sidecar(Path(entry.store) / entry.relative_path)
        except ObserwatorError as error:
            raise _failure(entry.store, error) from error
        return _entry_meta(entry.store, entry.relative_path, meta)

    def describe_segment(self, segment: str) -> SourceSegment:
        """Describe a dataset for people, from the producer's registry.

        No disk access. A dataset of the registry has its Polish title for a
        name, its provider's country and the family the registry declares for
        it as a product; a station catalog (``pl.imgw.stations``,
        ``cz.chmu.stations``) and a provider's stored analyses
        (``pl.imgw.analyses``, ``cz.chmu.analyses``), slots of the data root
        that are no datasets of the registry, are named after their provider
        and are of the family ``stations`` or ``analyses``; any other key is
        not recognised and is its own name.

        Parameters
        ----------
        segment : str
            A dataset key, the ``segment`` of an entry.

        Returns
        -------
        SourceSegment
            ``dataset_key`` is the current key of the dataset. ``product`` is
            its family: the ``kind`` of the registry (``hydro``, ``meteo``,
            ``groundwater``), for the dataset that has none (PMAXTP) its slug,
            ``imgw_pmaxtp``, ``stations`` for a catalog and ``analyses`` for
            stored analyses;
            ``None`` for a key that is not recognised. Obserwator has no
            products, so it only groups the datasets, and the key itself is
            not read (SPEC 4.2.1).
        """
        return _describe(segment)

    def product_name(self, product: str) -> str | None:
        """Name a family of datasets after its stations, the map's product.

        A family (``hydro``, ``meteo``, ``groundwater``: ČHMÚ's bores and
        springs, Obserwator ADR-032) holds datasets of several kinds (daily,
        monthly, half-year data, the station list), and the map draws it as its
        stations; the stored analyses are named as such; any other product
        keeps the default name.
        """
        if product == "hydro":
            return str(message("source.obserwator_product_hydro", "pl"))
        if product == "meteo":
            return str(message("source.obserwator_product_meteo", "pl"))
        if product == "groundwater":
            return str(message("source.obserwator_product_groundwater", "pl"))
        if product == _ANALYSES:
            return str(message("source.obserwator_product_analyses", "pl"))
        return None

    def current_version(self, root: Path, slot_key: str) -> Path | None:
        """Return the current version of a slot, as Obserwator chooses it.

        Obserwator reads every sidecar of the slot: the newest ``Last-Modified``
        of an archive and the newest download of a series, a catalog or a PMAXTP
        cell win. A version directory without its sidecar is an interrupted
        publication and is skipped.

        Parameters
        ----------
        root : Path
            The root of the slot: the data root for a series, a catalog,
            analyses, catchments or the profiles of a month, else the raw root
            (a root of the other kind is Obserwator's ``store_unavailable``,
            ``wrong_root``).
        slot_key : str
            The producer's own key of the slot (``SourceEntry.slot_key``), e.g.
            ``archive:pl.imgw.hydro_daily:2024/codz_2024.zip``.

        Returns
        -------
        Path or None
            The version's file relative to ``root``. ``None`` when the slot has
            no version, when one of its versions is broken (an invalid
            sidecar, another schema, a size that differs from the sidecar's;
            a stray file; Obserwator never chooses an older version in its
            place, and ``iter_entries`` reports the broken one) and when the
            producer cannot read the slot at all (a link in its path, a key it
            no longer knows): a slot the index still holds from an earlier
            pass must not fail the scan that finds it gone.

        Raises
        ------
        SourceUnavailableError
            The system cannot read a file of the slot.
        ProducerError
            Obserwator refused the store itself (it is no longer a store).
        """
        try:
            found = current_of_slot(root, slot=slot_key)
        except OSError as error:
            raise _unavailable(str(root), str(error)) from error
        except ObserwatorError as error:
            if error.code in _SLOT_UNREADABLE:
                return None
            raise _failure(str(root), error) from error
        if found is None or found.version is None:
            return None
        return found.version.relative_to(root.expanduser().absolute())

    def station_catalog(self, slot_key: str) -> str | None:
        """Return the provider whose station catalog a slot is.

        A provider's catalog is the slot ``catalog:<key prefix>.stations`` of
        the producer's registry (``catalog:pl.imgw.stations`` is IMGW-PIB's,
        ``catalog:cz.chmu.stations`` ČHMÚ's); no disk access.

        Parameters
        ----------
        slot_key : str
            The producer's key of a slot (``SourceEntry.slot_key``).

        Returns
        -------
        str or None
            The provider's id (``IMGW``, ``CHMU``); ``None`` for any other
            slot.
        """
        kind, _, dataset = slot_key.partition(":")
        if kind != "catalog":
            return None
        dataset = _current_key(dataset)
        for provider in providers():
            if dataset == f"{provider.key_prefix}.{_CATALOG}":
                return str(provider.id)
        return None

    def read_stations(self, root: Path, version: Path) -> tuple[Station, ...]:
        """Read every station of a catalog version with ``read_catalog``.

        Obserwator checks the file against the SHA-256 and size of its sidecar
        and names the provider from the sidecar. A station without a location
        keeps the catalog's reason.

        Parameters
        ----------
        root : Path
            The data root.
        version : Path
            The version's ``stations.geojson``, relative to ``root``.

        Returns
        -------
        tuple of Station
            In the catalog's order.

        Raises
        ------
        SourceUnavailableError
            The system cannot read the file.
        ProducerError
            Obserwator refused the version: broken, unlike its sidecar, or no
            station catalog.
        """
        path = root / version
        try:
            features = read_catalog(path)
        except OSError as error:
            raise _unavailable(str(path), str(error)) from error
        except ObserwatorError as error:
            raise _failure(str(path), error) from error
        return tuple(_station(feature) for feature in features)

    def series_dataset(self, slot_key: str) -> str | None:
        """Return the dataset whose series a slot is.

        A dataset's series is the slot ``series:<dataset key>`` of a dataset
        of the producer's registry, or one slot per calendar month
        ``series:<dataset key>:<YYYY-MM>`` of a sub-daily series (Obserwator
        ADR-031); no disk access.

        Parameters
        ----------
        slot_key : str
            The producer's key of a slot (``SourceEntry.slot_key``).

        Returns
        -------
        str or None
            The dataset key (``pl.imgw.hydro_daily``, ``pl.imgw.hydro_subdaily``
            of ``series:pl.imgw.hydro_subdaily:2026-10``); ``None`` for any
            other slot.
        """
        kind, _, rest = slot_key.partition(":")
        if kind != _SERIES:
            return None
        try:
            return str(get_dataset(_current_key(rest.partition(":")[0])).key)
        except ObserwatorError:
            return None

    def read_series_index(self, root: Path, version: Path) -> SeriesListing:
        """Read the index of a series version with ``read_series_index``.

        Obserwator checks ``series.json`` against its sidecar and that every
        station's series file is there, without reading one. The dataset's
        provider, family, unit and first year come from the registry entry
        the index names. A version of a sub-daily series (Obserwator ADR-031)
        holds one calendar month (``SeriesListing.month``) and its coverage
        gives the starts of hours, aware UTC times; a weekly one (ČHMÚ's
        groundwater, its ADR-032) the dates of its readings and the Mondays of
        the weeks without one.

        Parameters
        ----------
        root : Path
            The data root.
        version : Path
            The version's ``series.json``, relative to ``root``.

        Returns
        -------
        SeriesListing
            The stations in the index's order, each file relative to
            ``root``.

        Raises
        ------
        UnsupportedError
            The dataset's series are kept by a unit the index does not know
            (reason ``series_unit``, ``details`` ``dataset`` and ``unit``): one
            a later Obserwator may add beside the days, weeks, months,
            half-years and hours. Told from the registry by the dataset whose
            directory the version lies in (``series/versions/<slug>/…``),
            before the file is read.
        SourceUnavailableError
            The system cannot read the file.
        ProducerError
            Obserwator refused the version: broken, unlike its sidecar, or no
            series index.
        """
        named = _series_directory_dataset(version)
        if named is not None:
            _series_unit(named)
        path = root / version
        try:
            index = read_series_index(path)
            dataset = get_dataset(_current_key(index.dataset))
        except OSError as error:
            raise _unavailable(str(path), str(error)) from error
        except ObserwatorError as error:
            raise _failure(str(path), error) from error
        unit = _series_unit(dataset)
        directory = PurePosixPath(version.as_posix()).parent
        return _series_listing(index, dataset, directory, unit)

    def read_values(
        self,
        root: Path,
        version: Path,
        *,
        station: str,
        variables: Sequence[str],
        start: date | None = None,
        end: date | None = None,
    ) -> Iterator[SeriesValues]:
        """Yield a station's values of a series version with ``read_series``.

        Obserwator checks the index against its sidecar and the station's
        Parquet file against the index before the first unit. A unit the
        builder filled in, a gap or a unit that is not known, is ``missing``:
        its value ``None``.

        Parameters
        ----------
        root : Path
            The data root.
        version : Path
            The version's ``series.json``, relative to ``root``.
        station : str
            The station's code.
        variables : Sequence[str]
            Variables of the dataset (``H``, ``Q_max``), at least one.
        start, end : date or None
            The first and last unit to give, by its first day; ``None``: no
            bound.

        Yields
        ------
        SeriesValues
            The units of the station's file in its order.

        Raises
        ------
        NotFoundError
            The station has no series in the version.
        SourceUnavailableError
            The system cannot read a file of the version.
        ProducerError
            Obserwator refused the version, a variable or the range.
        """
        path = root / version
        try:
            for record in read_series(
                path, station=station, variables=variables, start=start, end=end
            ):
                yield _series_values(record)
        except OSError as error:
            raise _unavailable(str(path), str(error)) from error
        except ObserwatorError as error:
            if error.details.get("option") == "station":
                text = message(
                    "source.obserwator_series_station", station=station, version=version
                )
                raise NotFoundError(text) from error
            raise _failure(str(path), error) from error

    def characteristics_dataset(self, dataset: str) -> str | None:
        """Return the dataset of the half-year characteristics of a dataset.

        From the registry (``datasets``): the one other dataset of the same
        provider and family with the unit ``half_year`` that the store keeps
        (``pl.imgw.hydro_semiannual`` for ``pl.imgw.hydro_daily``); no disk
        access.

        Parameters
        ----------
        dataset : str
            A dataset key.

        Returns
        -------
        str or None
            Its key; ``None`` when the registry has none or several, and for a
            dataset Obserwator does not know or one without a family.
        """
        try:
            descriptor = get_dataset(dataset)
        except ObserwatorError:
            return None
        if descriptor.kind is None:
            return None
        found = [
            item.key
            for item in datasets(kind=descriptor.kind, provider=descriptor.provider)
            if item.time_unit == _HALF_YEAR
            and item.in_store
            and item.key != descriptor.key
        ]
        return str(found[0]) if len(found) == 1 else None

    def extremes_of(self, dataset: str, variable: str) -> Mapping[Extreme, str]:
        """Return the characteristics that hold a variable's extremes.

        Obserwator names the characteristics of a variable after it and their
        statistic (``Q_min``, ``Q_mean``, ``Q_max``: the variables of its
        registry); one is an extreme of the variable when the characteristics
        dataset holds it in the variable's unit. No disk access.

        Parameters
        ----------
        dataset : str
            The dataset key of the variable.
        variable : str
            A variable of the dataset (``Q``).

        Returns
        -------
        Mapping[str, str]
            The characteristic of each statistic (``min``, ``max``); empty
            without a characteristics dataset, for a variable the dataset does
            not have and for one without characteristics.
        """
        characteristics = self.characteristics_dataset(dataset)
        if characteristics is None:
            return {}
        unit = get_dataset(dataset).variables.get(variable)
        held = get_dataset(characteristics).variables
        return {
            extreme: f"{variable}_{extreme}"
            for extreme in _EXTREMES
            if unit is not None and held.get(f"{variable}_{extreme}") == unit
        }

    def statistics_of(self, dataset: str) -> Mapping[str, Mapping[Statistic, str]]:
        """Return the variables whose statistics a dataset holds, with their names.

        A dataset of months or half-years (``pl.imgw.hydro_monthly``,
        ``pl.imgw.hydro_semiannual``) holds each variable's least, mean and
        greatest value of a unit as variables of their own, which Obserwator
        names after the variable and the statistic (``Q_min``, ``Q_mean``,
        ``Q_max``: the variables of its registry). A variable is given when
        the registry holds all three, in one unit. No disk access.

        Parameters
        ----------
        dataset : str
            A dataset key.

        Returns
        -------
        Mapping[str, Mapping[str, str]]
            The name of each statistic (``min``, ``mean``, ``max``) of each
            variable (``Q``), in the registry's order; empty for a dataset of
            days and for one Obserwator does not know.
        """
        try:
            descriptor = get_dataset(dataset)
        except ObserwatorError:
            return {}
        if descriptor.time_unit not in _STATISTIC_UNITS:
            return {}
        units: dict[str, set[str]] = {}
        found: dict[str, dict[Statistic, str]] = {}
        for name, unit in descriptor.variables.items():
            variable, _, suffix = name.rpartition("_")
            statistic = _STATISTICS.get(suffix)
            if variable and statistic is not None:
                found.setdefault(variable, {})[statistic] = name
                units.setdefault(variable, set()).add(unit)
        return {
            variable: held
            for variable, held in found.items()
            if len(held) == len(_STATISTICS) and len(units[variable]) == 1
        }

    def footprint(self, entry: SourceEntry, *, network: bool = False) -> Footprint:
        """Place a file: its country for an archive or a series, else nowhere.

        Parameters
        ----------
        entry : SourceEntry
            An entry of ``iter_entries`` or one rebuilt from the index.
        network : bool, default False
            Ignored: Obserwator needs no request to place a file.

        Returns
        -------
        Footprint
            ``country`` for an archive or a series (its metadata name the
            country), ``none`` with reason ``no_source`` for a station catalog
            or a PMAXTP cell and ``unreadable`` for a problem.
        """
        tree = entry.relative_path.parts[:1]
        if entry.kind == "version" and tree and tree[0] in _COUNTRY_TREES:
            return Footprint(location="country", source="country")
        reason = "unreadable" if entry.kind == "problem" else "no_source"
        return Footprint(location="none", reason=reason)

    def export_folder(self, product: str | None, dataset_key: str | None) -> str | None:
        """Return the export folder of a version: its provider's id.

        The provider of the dataset key's prefix (``pl.imgw.hydro_daily`` is
        ``IMGW``, ``se.smhi.hydro_daily`` ``SMHI``); a version of no known
        dataset leaves the default.
        """
        return _provider_of(dataset_key)

    def data_origin(self, path: str, segment: str | None) -> DataOrigin | None:
        """Return the origin of a version by its tree and its dataset.

        ``segment`` is the version's dataset (``pl.imgw.hydro_daily``): an
        archive holds the data of its dataset's origins as published, a series
        or an analysis processed, a station catalog processed with its
        provider's positions, a PMAXTP cell PMAXTP's processed; a dataset
        Obserwator does not list has its provider's origin. A path outside
        these trees, or a dataset of no provider, has none.
        """
        segment = None if segment is None else _current_key(segment)
        tree = PurePosixPath(path).parts[:1]
        if tree == (_PMAXTP_TREE,):
            return _origin_key(dataset_origins(_PMAXTP_DATASET), _PROCESSED)
        form = _FORMS.get(tree[0]) if tree else None
        provider = _provider_of(segment)
        if form is None or segment is None or provider is None:
            return None
        own = (provider_origin(provider),)
        if form == _POSITIONS:
            return _origin_key(own, _POSITIONS)
        if segment in _dataset_keys():
            return _origin_key(dataset_origins(segment), form)
        return _origin_key(own, form)

    def provider_catalog(self) -> ProviderCatalog:
        """Return Obserwator's providers and the lines of their data (A-ADR-055)."""
        return _catalog()

    def commands(self) -> tuple[CommandInfo, ...]:
        """Return the commands that write the store (``command_schema``)."""
        return actions.catalog()

    def parse(self, line: str) -> CommandCall:
        """Read an ``obserwator …`` line with ``parse_command``."""
        return actions.parse(line)

    def validate(
        self, command: str, options: Mapping[str, object], *, root: Path | None
    ) -> Mapping[str, object]:
        """Check a call with ``validate_command``, naming the store's root."""
        return actions.validate(command, options, root=root)

    def format(self, call: CommandCall) -> str:
        """Return the canonical ``obserwator …`` line of a call (``format_command``)."""
        return actions.format_line(call)

    def availability_products(self) -> tuple[str, ...]:
        """Return no product: Obserwator has no availability report of an area."""
        return ()

    def availability(
        self,
        product: str,
        *,
        area_file: Path,
        countries: tuple[str, ...],
        force: bool = False,
        on_notice: Callable[[AvailabilityNotice], None] | None = None,
    ) -> AvailabilityReport:
        """Refuse a report of an area (``no_availability``)."""
        return actions.availability(product)

    def check(
        self,
        command: str,
        options: Mapping[str, object],
        *,
        root: Path,
        on_notice: Callable[[AvailabilityNotice], None] | None = None,
    ) -> ActionPlan:
        """Plan a run in the store at ``root`` (``check_command``)."""
        return actions.check(command, options, root=root, on_notice=on_notice)

    def run(
        self,
        command: str,
        options: Mapping[str, object],
        *,
        root: Path,
        plan: ActionPlan | None = None,
        upgrade: bool = False,
        on_progress: Callable[[ActionProgress], None] | None = None,
        on_notice: Callable[[AvailabilityNotice], None] | None = None,
    ) -> ActionResult:
        """Run a command in the store at ``root`` (``run_command``).

        A run without a plan always takes the source's newer versions: that is
        Obserwator's only mode, so ``upgrade`` changes nothing.
        """
        with self._plans() as directory:
            return actions.run(
                command,
                options,
                root=root,
                cache_dir=directory,
                plan=plan,
                on_progress=on_progress,
                on_notice=on_notice,
            )

    def scope(self, path: str) -> ScanScope:
        """Return the scope of a slot's path: the whole store."""
        return actions.scope(path)

    def narrow(self, plan: ActionPlan, paths: Collection[str]) -> ActionPlan:
        """Return the plan keeping only the archives to download at ``paths``."""
        return actions.narrow(plan, paths)

    def current_call(self, call: CommandCall) -> CommandCall:
        """Return a call under Obserwator's names now (``parse_command``).

        The keys of datasets among its values too (``current_key``).
        """
        return actions.current_call(call, _current_key)

    def current_key(self, key: str) -> str:
        """Return the key a dataset has now, by its provider's prefix."""
        return _current_key(key)

    def with_area(
        self,
        call: CommandCall,
        *,
        area_file: Path,
        geometry: GeoJSONGeometry,
        countries: tuple[str, ...],
    ) -> AreaCommand:
        """Refuse an area: no command that writes the store takes one."""
        return actions.with_area(call)

    @contextmanager
    def _plans(self) -> Iterator[Path]:
        """Yield the directory of a run's plan file: the plugin's cache directory."""
        if self._cache_dir is not None:
            yield self._cache_dir
            return
        with tempfile.TemporaryDirectory(prefix="archiwista-obserwator-") as name:
            yield Path(name)

    def command_for_version(self, version: str, *, root: Path) -> CommandCall:
        """Return the call that selects a stored version again (Obserwator's).

        Obserwator rebuilds it offline from the version's sidecar and the
        root's layout; its root (``options["root"]``) is no option of the
        producer-neutral call, whose caller names the configured store. A
        version of the data root (a series, a station catalog, analyses,
        catchments, profiles) is built by Obserwator from the raw root or from
        Kartograf's store, never downloaded: Archiwista runs no call of it
        (A-ADR-056).

        Parameters
        ----------
        version : str
            The version's path relative to ``root``.
        root : Path
            The root the version lies in: the raw root, or the data root for a
            path in one of its trees.

        Raises
        ------
        UnsupportedError
            Obserwator cannot rebuild the call (``unsupported``, reason
            ``command_not_rebuildable``), its text and hint unchanged; or the
            version lies in the data root (the same reason, Archiwista's text
            naming Obserwator's command).
        ProducerError
            Any other refusal (``not_found``, ``data_error``,
            ``validation_error``, ``store_unavailable``) with its code and hint.
        """
        try:
            call = command_for_version(version, root=root)
        except ObserwatorError as error:
            details = dict(error.details)
            if (
                error.code == "unsupported"
                and details.get("reason") == _NOT_REBUILDABLE
            ):
                raise UnsupportedError(
                    str(error),
                    details={"producer": PRODUCER, "version": version, **details},
                    hint=error.hint,
                ) from error
            raise ProducerError(
                PACKAGE,
                type(error).__name__,
                str(error),
                code=error.code,
                hint=error.hint,
                details=details,
            ) from error
        if directory_field(PRODUCER, version) != PRODUCER:
            raise UnsupportedError(
                message("source.obserwator_data_version", command=call.command),
                details={
                    "producer": PRODUCER,
                    "version": version,
                    "reason": _NOT_REBUILDABLE,
                },
            )
        options = {name: value for name, value in call.options.items() if name != _ROOT}
        return CommandCall(PRODUCER, call.command, options, dict(call.run))

    def _probe(self, root: Path, *, data: bool) -> SourceState:
        """Judge a raw root (``data`` false) or a data root by ``store_info``."""
        try:
            names = frozenset(os.listdir(root))
            info = store_info(root)
        except (OSError, ObserwatorError) as error:
            return self._state("error", root, detail=str(error))
        own, other = _MARKERS[data], _MARKERS[not data]
        if info.supported and own in names:
            return self._state("available", root)
        if other in names and own not in names:
            text = (
                message("source.obserwator_found_raw_root", found=other, expected=own)
                if data
                else message(
                    "source.obserwator_found_data_root", found=other, expected=own
                )
            )
            detail = with_detail(text, "; ".join(info.problems))
            return self._state("incompatible", root, detail=detail, reason="wrong_root")
        return self._unsupported(root, info, names, data=data)

    def _state(
        self,
        status: SourceStatus,
        root: Path,
        *,
        detail: str | None = None,
        reason: str | None = None,
        hint: str | None = None,
    ) -> SourceState:
        return SourceState(
            producer=self.producer,
            status=status,
            store=str(root),
            package_version=str(__version__),
            supported_versions=self.supported_versions,
            schemas=self.schemas,
            detail=detail,
            reason=reason,
            hint=hint,
        )

    def _unsupported(
        self, root: Path, info: StoreInfo, names: frozenset[str], *, data: bool
    ) -> SourceState:
        """Judge a directory Obserwator does not read, by the codes of ``store_info``.

        ``invalid_marker`` and ``unsupported_store`` are a marker the producer
        refuses, ``conflicting_markers`` both markers in one directory.
        ``missing_marker`` is one code for the layout of a root without its
        marker and for a directory that is no store, and the marker of another
        producer is a marker it does not know, so the names in the directory
        tell those apart; the layout is that of the root of the kind asked for.
        """
        codes = frozenset(info.problem_codes)
        own = _MARKERS[data]
        if "missing_store" in codes:
            return self._state("error", root, detail="; ".join(info.problems))
        if codes & _MARKER_REFUSED:
            text = message(
                "source.obserwator_unsupported_marker",
                marker=own,
                found=info.store_schema or message("source.schema_unknown"),
                expected=_SCHEMAS[data],
            )
            detail = with_detail(text, "; ".join(info.problems))
            return self._state(
                "incompatible", root, detail=detail, reason="unsupported_marker"
            )
        foreign = next(
            (name for name in foreign_markers(PRODUCER) if name in names), None
        )
        if foreign is not None:
            detail = message("source.obserwator_foreign_store", marker=foreign)
            return self._state(
                "incompatible", root, detail=detail, reason="foreign_store"
            )
        if names & _LAYOUTS[data]:
            kind = " --kind data" if data else ""
            hint = f"obserwator store init{kind} --root {shlex.quote(str(root))}"
            detail = message("source.obserwator_no_marker", marker=own, hint=hint)
            return self._state(
                "incompatible", root, detail=detail, reason="no_marker", hint=hint
            )
        if names - _STATE_FILES:
            detail = message("source.obserwator_not_store", marker=own)
            return self._state(
                "incompatible", root, detail=detail, reason="not_a_store"
            )
        return self._state("available", root)

    def _entries(
        self, root: Path, known: Mapping[str, tuple[str, ...]]
    ) -> Iterator[SourceEntry]:
        store = str(root)
        base = root.expanduser().absolute()
        try:
            os.listdir(root)
            for entry in iter_store(root, skip_versions=known or None):
                yield _source_entry(store, base, entry)
        except OSError as error:
            raise _unavailable(store, str(error)) from error
        except ObserwatorError as error:
            raise _failure(store, error) from error


def _source_entry(store: str, base: Path, entry: StoreEntry) -> SourceEntry:
    """Obserwator's entry as a producer-neutral one, paths relative to the root."""
    path = base if entry.version is None else entry.version
    relative = path.relative_to(base)
    kind = _kind(entry)
    slot_path = _slot_path(kind, relative, entry.slot)
    meta = None
    if kind == "version" and entry.meta is not None:
        meta = _entry_meta(store, relative, entry.meta)
    return SourceEntry(
        producer=PRODUCER,
        store=store,
        relative_path=relative,
        kind=kind,
        segment=_dataset(entry.slot),
        slot_path=slot_path,
        version_path=_version_path(kind, relative, slot_path, entry),
        problem=(entry.problem_code or "unknown") if kind == "problem" else None,
        skipped=entry.skipped,
        meta=meta,
        slot_key=entry.slot,
        slot_name=_slot_name(entry.slot),
        observation=_observation(entry),
        handle=entry,
    )


def _kind(entry: StoreEntry) -> EntryKind:
    """Return the kind of an entry (archives, series and catalogs are versions)."""
    if entry.kind == "problem":
        return "problem"
    if entry.kind == "observation":
        return "observation"
    return "version"


def _dataset(slot: str | None) -> str | None:
    """Dataset key of a slot ``<kind>:<dataset>[:<selector>]``; ``None`` without one."""
    kind, _, rest = (slot or "").partition(":")
    if kind not in _SLOT_KINDS or not rest:
        return None
    return _current_key(rest.partition(":")[0])


def _current_key(key: str) -> str:
    """Return the key the installed Obserwator gives a dataset.

    A dataset keeps its provider and its name when the scope of the provider's keys
    changes (Nogat DAT-2.2): ``xx.cmems.latest`` is ``eu.cmems.latest`` once
    the provider's prefix is ``eu.cmems``. Any other key comes back as it is.
    """
    _, dot, rest = key.partition(".")
    provider, _, name = rest.partition(".")
    if not (dot and name):
        return key
    return next(
        (
            f"{item.key_prefix}.{name}"
            for item in providers()
            if item.key_prefix.partition(".")[2] == provider
        ),
        key,
    )


def _slot_path(kind: str, relative: Path, slot: str | None) -> Path | None:
    """Return the directory that holds a slot's versions.

    It is the file's place in every version.

    A version's file and an observation lie two levels below it; a problem is
    a version directory, or an observation file, or has no slot.
    """
    if kind != "problem":
        return relative.parent.parent
    if _dataset(slot) is None:
        return None
    parent = relative.parent
    return parent.parent if parent.name == _REGISTER else parent


def _slot_name(slot: str | None) -> str | None:
    """Name a slot for people where the name of its directory is none.

    An archive is named by its file (its directory has no extension), a
    station catalog and a provider's stored analyses by their key (their
    directories are named after the provider: ``imgw_stations``,
    ``chmu_stations``, ``pl.imgw``, ``cz.chmu``); a series, the catchments
    (``imgw_catchments``), the profiles of a month (``2026-11``) and a PMAXTP
    cell keep the name of their directory (``None``).
    """
    kind, _, rest = (slot or "").partition(":")
    if kind == "archive":
        return PurePosixPath(rest.partition(":")[2]).name or None
    if kind in ("catalog", _ANALYSES):
        return rest or None
    return None


def _version_path(
    kind: str, relative: Path, slot_path: Path | None, entry: StoreEntry
) -> Path | None:
    """Return the version an entry is, or an observation repeats the content of.

    A version is its own. An observation names the directory of the version
    with the same content, whose file is the slot's (``None`` when the slot
    has no file name).
    """
    if kind == "version":
        return relative
    record = entry.observation
    name = _slot_name(entry.slot)
    if kind != "observation" or record is None or slot_path is None or name is None:
        return None
    return slot_path / record.same_content_as / name


def _observation(entry: StoreEntry) -> SourceObservation | None:
    """Return the record of an observation as the producer-neutral one."""
    record = entry.observation
    if entry.kind != "observation" or record is None:
        return None
    return SourceObservation(
        seen_at=datetime.fromisoformat(record.seen_at),
        url=record.url,
        etag=record.etag,
        last_modified=record.last_modified,
        size_bytes=record.size_bytes,
        sha256=record.sha256,
    )


def _describe(segment: str) -> SourceSegment:
    """Describe a dataset key: a registry dataset, a catalog, analyses, or none."""
    try:
        dataset = get_dataset(segment)
    except ObserwatorError:
        pass
    else:
        country = get_provider(dataset.provider).country
        title = _polish(dataset.title)
        family = dataset.kind or dataset.slug
        return SourceSegment(segment, family, country, dataset.key, title, True)
    for provider in providers():
        if segment == f"{provider.key_prefix}.{_CATALOG}":
            name = message(
                "source.obserwator_catalog", "pl", provider=provider.short_name
            )
            return SourceSegment(
                segment, _CATALOG, provider.country, segment, str(name), True
            )
        if segment == f"{provider.key_prefix}.{_ANALYSES}":
            name = message(
                "source.obserwator_analyses", "pl", provider=provider.short_name
            )
            return SourceSegment(
                segment, _ANALYSES, provider.country, segment, str(name), True
            )
    return SourceSegment(segment, None, None, None, segment, False)


def _default_root(*, data: bool) -> DefaultRoot:
    """Report Obserwator's default root of a kind (``store_root``, ADR-017 D5)."""
    default = store_root(kind="data" if data else "raw")
    return DefaultRoot(
        path=default.root,
        # The four layers ``StoreRoot.source`` documents.
        source=cast(DefaultRootSource, default.source),
        name=default.name,
        exists=default.root.is_dir(),
        marked=default.marker_exists,
    )


def _polish(text: str) -> str:
    """Return a text of the producer's catalog in Polish.

    The registry's titles are catalog messages that render again in another
    language (a ``str`` subclass with ``localized``); the producer's type
    says ``str``, and anything else stays as it is.
    """
    localized = getattr(text, "localized", None)
    return str(localized("pl")) if callable(localized) else str(text)


def _entry_meta(store: str, relative: Path, meta: Meta) -> EntryMeta:
    """Producer-neutral metadata from a parsed ``obserwator-meta/1`` sidecar.

    The year of the data is the sidecar's period, or the year of the month a
    version of a sub-daily series holds (``request.month``, ADR-031). ``tier``
    and ``publication`` are the sidecar's (ADR-030 D6): only a version of data
    that are not the verified archive records them.
    """
    version = as_mapping(meta.extra.get("version"))
    period = as_mapping(meta.extra.get("period"))
    return EntryMeta(
        producer=PRODUCER,
        store=store,
        relative_path=relative,
        dataset=meta.dataset,
        dataset_key=meta.dataset_key,
        label=as_text(version.get("label")),
        label_source=as_text(version.get("label_source")),
        data_year=_data_year(period.get("year"), meta.request.get("month")),
        downloaded_at=meta.downloaded_at,
        sha256=meta.sha256,
        size_bytes=meta.size_bytes,
        license=as_text(meta.license.id),
        attribution=as_text(meta.license.attribution),
        source_files=_source_files(meta.extra.get("source_files")),
        raw_sidecar=_raw_sidecar(meta),
        country=meta.country,
        provider=meta.provider,
        written_by=meta.producer,
        producer_version=meta.producer_version,
        content_sha256=meta.content_sha256,
        content_form=meta.content_form,
        tier=meta.tier,
        publication=meta.publication,
    )


def _raw_sidecar(meta: Meta) -> dict[str, object]:
    """Return the sidecar as Obserwator parsed it, for display.

    ``Meta`` does not keep the text of the file, so this is the document of
    its fields, not the file.
    """
    raw: dict[str, object] = {
        "schema": meta.schema,
        "producer": meta.producer,
        "producer_version": meta.producer_version,
        "dataset": meta.dataset,
        "provider": meta.provider,
        "country": meta.country,
        "sha256": meta.sha256,
        "size_bytes": meta.size_bytes,
        "downloaded_at": meta.downloaded_at.isoformat(),
        "license": {
            "id": meta.license.id,
            "attribution": meta.license.attribution,
            "url": meta.license.url,
            "terms_url": meta.license.terms_url,
        },
        "request": dict(meta.request),
        "extra": dict(meta.extra),
    }
    if meta.content_sha256 is not None:
        raw["content_sha256"] = meta.content_sha256
        raw["content_form"] = meta.content_form
    if meta.tier is not None:
        raw["tier"] = meta.tier
    if meta.publication is not None:
        raw["publication"] = meta.publication
    return raw


def _meteo_kind(value: str | None) -> str | None:
    """Return the index's name of a meteo station's kind (``synop`` → ``synoptic``)."""
    return None if value is None else _METEO_KINDS.get(value, value)


def _station(feature: StationFeature) -> Station:
    """Convert a station of ``stations.geojson`` to the producer-neutral one."""
    properties = feature.properties
    return Station(
        provider=feature.provider,
        code=feature.station_code,
        kind=as_text(properties.get("kind")),
        name=as_text(properties.get("name")),
        meteo_kind=_meteo_kind(as_text(properties.get("meteo_kind"))),
        river=as_text(properties.get("river")),
        hydrographic_code=as_text(properties.get("hydrographic_code")),
        river_order=_year(properties.get("river_order")),
        point=feature.geometry,
        location_reason=as_text(properties.get("location_missing_reason")),
        location_source=as_text(properties.get("location_source")),
        location_uncertainty_m=_number(properties.get("location_uncertainty_m")),
        active=_flag(properties.get("active")),
        established_year=_year(properties.get("established_year")),
        gauge_zero_m=_number(properties.get("gauge_zero_m")),
        gauge_zero_vertical_crs=height_system(
            as_text(properties.get("gauge_zero_vertical_crs"))
            or as_text(properties.get("gauge_zero_datum"))
        ),
        river_km=_number(properties.get("river_km")),
        elevation_m=_number(properties.get("elevation_m")),
        vertical_crs=height_system(as_text(properties.get("vertical_crs"))),
        groundwater_kind=as_text(properties.get("groundwater_kind")),
    )


def _series_listing(
    index: SeriesIndex,
    dataset: DatasetDescriptor,
    directory: PurePosixPath,
    unit: TimeUnit,
) -> SeriesListing:
    """Convert a series index; each station's file relative to the store.

    ``month`` is the month a version of a sub-daily series holds (ADR-031).
    """
    return SeriesListing(
        dataset=dataset.key,
        provider=dataset.provider,
        kind=dataset.kind,
        time_unit=unit,
        year_type=index.year_type,
        first_year=dataset.first_year,
        periods=tuple(index.periods),
        stations=tuple(
            _station_series(code, station, directory)
            for code, station in index.stations.items()
        ),
        month=index.month,
    )


def _station_series(
    code: str, station: StationSeriesIndex, directory: PurePosixPath
) -> StationSeries:
    """Convert a station's entry of ``series.json``."""
    return StationSeries(
        code=code,
        file=(directory / station.file.as_posix()).as_posix(),
        sha256=station.sha256,
        rows=station.rows,
        variables=tuple(
            _variable_coverage(key, coverage)
            for key, coverage in station.variables.items()
        ),
        periods=None if station.periods is None else tuple(station.periods),
    )


def _variable_coverage(key: str, coverage: StationCoverage) -> VariableCoverage:
    """Convert the coverage of one key (``Q``, ``Q_max@winter``) of a station."""
    return VariableCoverage(
        key=key,
        variable=coverage.variable,
        unit=coverage.unit,
        period=coverage.period,
        first=coverage.first,
        last=coverage.last,
        with_value=coverage.with_value,
        accumulated=coverage.accumulated,
        gaps=tuple(coverage.gaps),
    )


def _series_values(record: NormalizedRecord) -> SeriesValues:
    """Convert a station's record of one unit; a measurement's value or ``None``."""
    measurements = record.measurements
    accumulated = [
        name
        for name, measured in measurements.items()
        if measured.flag == "accumulated"
    ]
    dated = {
        name: dates
        for name, dates in record.extrema_dates.items()
        if dates[0] is not None or dates[1] is not None
    }
    counted = record.extrema_occurrences
    return SeriesValues(
        start=record.date,
        period=record.period,
        values={name: measured.value for name, measured in measurements.items()},
        accumulated=frozenset(accumulated) if accumulated else _NO_FLAGS,
        extremes=dated or _NO_DATES,
        occurrences=dict(counted) if counted else _NO_COUNTS,
    )


def _failure(
    where: str, error: ObserwatorError
) -> ProducerError | SourceUnavailableError:
    """Return the Archiwista error for a producer's own.

    A file the system cannot read (``io_error``) is an unavailable store;
    anything else is the producer's error with its message and hint unchanged.
    """
    if error.code == "io_error":
        return _unavailable(where, str(error))
    return ProducerError(PACKAGE, type(error).__name__, str(error), hint=error.hint)


def _unavailable(where: str, detail: str) -> SourceUnavailableError:
    text = message("store.unreadable", path=where)
    return SourceUnavailableError(with_detail(text, detail))


def _year(value: object) -> int | None:
    return value if isinstance(value, int) and not isinstance(value, bool) else None


def _data_year(year: object, month: object) -> int | None:
    """Return the year of a version's period, else of its month (ADR-031)."""
    found = _year(year)
    if found is not None or not isinstance(month, str):
        return found
    match = _MONTH.fullmatch(month)
    return None if match is None else int(match[1])


def _series_directory_dataset(version: Path) -> DatasetDescriptor | None:
    """Return the dataset whose directory a series version lies in, if any.

    A series version is ``series/versions/<slug>/…`` (Obserwator ADR-001, its
    months ``series/versions/<slug>/<YYYY-MM>/…``, ADR-031); ``None`` for a path
    of another form or a slug the registry does not know.
    """
    parts = PurePosixPath(version.as_posix()).parts
    if len(parts) < 3 or parts[:2] != _SERIES_TREE:
        return None
    try:
        return get_dataset(parts[2])
    except ObserwatorError:
        return None


def _series_unit(dataset: DatasetDescriptor) -> TimeUnit:
    """Return the unit of a dataset's series the index holds.

    Raises
    ------
    UnsupportedError
        Any other unit (reason ``series_unit``): the series is left out of the
        coverage, its versions stay listed (Nogat ECO-085).
    """
    unit = _SERIES_UNITS.get(dataset.time_unit)
    if unit is None:
        text = message(
            "source.obserwator_series_unit", dataset=dataset.key, unit=dataset.time_unit
        )
        raise UnsupportedError(
            text,
            reason=_SERIES_UNIT,
            details={"dataset": dataset.key, "unit": dataset.time_unit},
        )
    return unit


def _provider_of(dataset_key: str | None) -> str | None:
    """Return the id of the provider whose key prefix the dataset key has."""
    if dataset_key is None:
        return None
    dataset_key = _current_key(dataset_key)
    return next(
        (
            str(item.id)
            for item in providers()
            if dataset_key.startswith(f"{item.key_prefix}.")
        ),
        None,
    )


@cache
def _dataset_keys() -> frozenset[str]:
    """Return the keys of every dataset of Obserwator's registry."""
    return frozenset(item.key for item in datasets())


def _origin_key(origins: Sequence[str], form: str) -> DataOrigin:
    """Return the name of Obserwator's origins in a form: ``imgw_processed``."""
    return f"{'+'.join(origins)}_{form}"


@cache
def _catalog() -> ProviderCatalog:
    """Return the providers of Obserwator's registry and the lines of their data.

    Every line is ``obserwator.attribution``'s: each provider's own origin and
    each dataset's origins as published and processed, each provider's
    station catalog with the origins of its positions, every line in the
    order of the standard (the borders' G and Z in their place).
    """
    origins: dict[DataOrigin, OriginLines] = {}
    stations: dict[str, DataOrigin] = {}
    series: dict[str, DataOrigin] = {}

    def add(own: tuple[str, ...], form: str, *extra: str) -> DataOrigin:
        found = attribution(*own, *extra, processed=form != _FILE)
        key = _origin_key(own, form)
        origins[key] = OriginLines(found.attribution, found.terms_notice)
        return key

    every: list[tuple[str, ...]] = [dataset_origins(item.key) for item in datasets()]
    for provider in providers():
        own: tuple[str, ...] = (provider_origin(provider.id),)
        every.append(own)
        series[provider.id] = _origin_key(own, _PROCESSED)
        stations[provider.id] = add(
            own, _POSITIONS, *_POSITION_ORIGINS.get(provider.id, ())
        )
    for found in every:
        add(found, _FILE)
        add(found, _PROCESSED)
    known = tuple(dict.fromkeys(origin for found in every for origin in found))
    lines = attribution(*known, *_BORDER_ORIGINS)
    return ProviderCatalog(
        names=MappingProxyType({str(item.id): item.short_name for item in providers()}),
        origins=MappingProxyType(origins),
        stations=MappingProxyType(stations),
        series=MappingProxyType(series),
        order=lines.attribution,
        terms_order=lines.terms_notice,
    )


def _source_files(value: object) -> tuple[str, ...]:
    """Store paths of the input versions of a derived file."""
    if not isinstance(value, list):
        return ()
    return tuple(
        item["file"]
        for item in value
        if isinstance(item, Mapping) and isinstance(item.get("file"), str)
    )


def _number(value: object) -> float | None:
    if isinstance(value, int | float) and not isinstance(value, bool):
        return float(value)
    return None


def _flag(value: object) -> bool | None:
    return value if isinstance(value, bool) else None

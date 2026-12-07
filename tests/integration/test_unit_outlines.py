"""County outlines of BDOT10k files from the store's PRG package (A-ADR-064).

Every test scans a store of one county GeoPackage
(``tests.fixtures.county_store``) through the real Kartograf adapter, offline:
with the whole-country PRG package the file is outlined by its county, without
it its header envelope waits for the boundary.
"""

import json
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

import shapely
from shapely.geometry import shape

from archiwista.auth import ALL_PROJECTS, LOCAL_OWNER
from archiwista.config import AppPaths, AppSettings, ConfigStore, StoreConfig
from archiwista.index import (
    AreaFilter,
    IndexQueries,
    IndexWriter,
    LocationRef,
    SlotQuery,
    initialize,
    scan_store,
)
from archiwista.sources import GeoJSONGeometry
from archiwista.sources.registry import SourceRegistry, load_registry
from tests.fixtures.api_session import Caller, running_api
from tests.fixtures.county_store import (
    COUNTY_POSITIONS,
    CountyStore,
    add_prg_package,
    county_store,
)
from tests.fixtures.local_server import local_paths

STORE = "zespol"
POLAND = "14,49,24.2,55"


@dataclass
class _Env:
    """A county store with the settings and the registry that scan it."""

    county: CountyStore
    paths: AppPaths
    settings: AppSettings
    registry: SourceRegistry

    @property
    def slot(self) -> str:
        return self.county.gpkg.relative_to(self.county.root).as_posix()

    @property
    def path(self) -> str:
        return self.county.version.relative_to(self.county.root).as_posix()

    def scan(self) -> None:
        with IndexWriter(self.paths.index_file) as writer:
            adapter = self.registry.adapter("kartograf")
            scan_store(adapter, writer, self.settings, STORE, mode="full")

    def location(self) -> tuple[LocationRef, GeoJSONGeometry | None, bool]:
        """Return the version's location, its WGS84 outline and whether it waits."""
        with IndexQueries(self.paths.index_file) as queries:
            version = queries.version(STORE, self.path, visible=ALL_PROJECTS)
            waiting = queries.entries_without_footprint(STORE)
        assert version is not None
        pending = any(item.relative_path.as_posix() == self.path for item in waiting)
        return version.summary.location, version.footprint, pending

    def in_area(self, area: shapely.Polygon) -> bool:
        """Whether the catalog's area filter keeps the county's slot."""
        geometry: GeoJSONGeometry = json.loads(shapely.to_geojson(area))
        query = SlotQuery(store=STORE, area=AreaFilter(geometry, ("PL",)))
        with IndexQueries(self.paths.index_file) as queries:
            page = queries.slots(query, visible=ALL_PROJECTS)
        return self.slot in {row.slot for row in page.items}

    @contextmanager
    def owner(self) -> Iterator[Caller]:
        with running_api(self.paths, self.registry) as api:
            yield api.session(LOCAL_OWNER)


@contextmanager
def _env(tmp_path: Path, *, package: bool) -> Iterator[_Env]:
    county = county_store(tmp_path / "store", package=package)
    paths = local_paths(tmp_path)
    config = StoreConfig(id=STORE, name="Zespół", kartograf=county.root, kind="local")
    settings = AppSettings(stores=(config,))
    ConfigStore(paths.config_file).save(settings)
    initialize(paths.index_file)
    with IndexWriter(paths.index_file) as writer:
        writer.sync_stores({STORE: {"kartograf": county.root}})
    yield _Env(county, paths, settings, load_registry(cache_dir=paths.cache_dir))


def _positions(geometry: GeoJSONGeometry) -> int:
    polygon = shape(geometry)
    return len(polygon.exterior.coords) + sum(
        len(ring.coords) for ring in polygon.interiors
    )


def _overlap(geometry: GeoJSONGeometry, county: shapely.Polygon) -> float:
    """Intersection over union of an outline and the county."""
    outline = shape(geometry)
    return float(outline.intersection(county).area / outline.union(county).area)


def _corner(county: shapely.Polygon) -> shapely.Polygon:
    """Return a small area in the north-east corner of the county's envelope."""
    _, _, max_lon, max_lat = county.bounds
    return shapely.box(max_lon - 0.01, max_lat - 0.01, max_lon - 0.002, max_lat - 0.002)


def test_full_scan_outlines_county_file_by_prg_boundary(tmp_path: Path) -> None:
    """A full scan gives the GeoPackage its county's boundary, not waiting."""
    with _env(tmp_path, package=True) as env:
        # Act
        env.scan()
        location, outline, pending = env.location()

    # Assert
    assert location == LocationRef("footprint", None, "unit")
    assert not pending
    assert outline is not None
    assert _positions(outline) > COUNTY_POSITIONS
    assert _overlap(outline, env.county.wgs84) > 0.999


def test_map_draws_display_outline_and_frames_county(tmp_path: Path) -> None:
    """The map gets the simplified outline; ``extent`` covers the county."""
    # Arrange
    with _env(tmp_path, package=True) as env:
        env.scan()
        _, outline, _ = env.location()
        with env.owner() as owner:
            # Act
            response = owner.request("GET", f"/map/footprints?bbox={POLAND}")

    # Assert
    assert response.status_code == 200, response.text
    view = response.json()
    [item] = [item for item in view["items"] if item["slot"] == env.slot]
    drawn = item["geometry"]
    assert outline is not None
    assert 5 < _positions(drawn) < _positions(outline)
    assert _overlap(drawn, env.county.wgs84) > 0.99
    west, south, east, north = view["extent"]
    min_lon, min_lat, max_lon, max_lat = env.county.wgs84.bounds
    tolerance = 1e-6
    assert west <= min_lon + tolerance and south <= min_lat + tolerance
    assert east >= max_lon - tolerance and north >= max_lat - tolerance


def test_area_filter_follows_county_boundary(tmp_path: Path) -> None:
    """An area in the envelope's corner, outside the county, leaves its file out."""
    # Arrange
    with _env(tmp_path, package=True) as env:
        env.scan()
        county = env.county.wgs84
        corner = _corner(county)
        centre = county.centroid.buffer(0.01)

        # Act
        in_corner = env.in_area(corner)
        in_centre = env.in_area(centre)

    # Assert
    assert corner.within(shapely.box(*county.bounds))
    assert not corner.intersects(county)
    assert not in_corner
    assert in_centre


def test_full_scan_replaces_pending_envelope_once_package_arrives(
    tmp_path: Path,
) -> None:
    """Without the package the header envelope waits; a later full scan replaces it."""
    # Arrange
    with _env(tmp_path, package=False) as env:
        env.scan()
        waiting, envelope, pending = env.location()
        corner_before = env.in_area(_corner(env.county.wgs84))
        add_prg_package(env.county)

        # Act
        env.scan()
        location, outline, pending_after = env.location()
        corner_after = env.in_area(_corner(env.county.wgs84))

    # Assert
    assert waiting == LocationRef("footprint", None, "header")
    assert pending
    # The county fills pi/4 of its envelope.
    assert envelope is not None and _overlap(envelope, env.county.wgs84) < 0.8
    assert corner_before
    assert location == LocationRef("footprint", None, "unit")
    assert not pending_after
    assert outline is not None and _overlap(outline, env.county.wgs84) > 0.999
    assert not corner_after

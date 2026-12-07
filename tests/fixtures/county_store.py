"""A Kartograf store with a BDOT10k county file and its PRG boundary (A-ADR-064).

``county_store(root)`` writes a marked store (``store_marker``) with one
county GeoPackage slot, ``landcover/pl_bdot10k_gpkg/teryt/<code>.gpkg`` (one
version, the standard-path link and their sidecars in the shape
``make_store`` writes, ``request: {"teryt": code}``, a header envelope in
EPSG:2180), and - unless ``package=False`` - the whole-country PRG package
``boundaries/pl_prg_shp/country/pl.zip`` whose ZIP holds the county layer
``A02_Granice_powiatow`` (EPSG:4258, code field ``JPT_KOD_JE``), the way
Kartograf's own tests build it. ``add_prg_package`` writes the package into a
store built without it.

The county is round with teeth of ``TOOTH_M`` metres at every other one of
its ``COUNTY_POSITIONS`` positions: Kartograf's 10 m simplification keeps
them, the map's display tolerance drops them, and the corners of its
envelope lie well outside it. The GeoPackage's header envelope is the
county's envelope.
"""

import hashlib
import json
import os
import tempfile
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import kartograf
import numpy as np
import shapely
from kartograf import describe_segment, pinned_transform
from pyogrio.raw import write as write_features

from tests.fixtures import store_files
from tests.fixtures.store_marker import mark_store

COUNTY_SEGMENT = "landcover/pl_bdot10k_gpkg"
PRG_SEGMENT = "boundaries/pl_prg_shp"
PRG_PACKAGE = "boundaries/pl_prg_shp/country/pl.zip"
COUNTY_LAYER = "A02_Granice_powiatow"
COUNTY_CODE = "3021"
COUNTY_CENTRE = (16.9, 52.4)
"""WGS84 centre of the county (lon, lat): near Poznan."""
COUNTY_RADIUS_M = 10_000.0
COUNTY_POSITIONS = 400
TOOTH_M = 25.0

_LABEL = "2024"
_DOWNLOADED_AT = "2025-03-01T10:00:00+00:00"
_LICENSE = {
    "id": "fixture",
    "attribution": "Archiwista synthetic test store",
    "url": None,
}


@dataclass(frozen=True)
class CountyStore:
    """What ``county_store`` wrote.

    ``county`` is the county polygon in EPSG:2180; ``gpkg`` the standard-path
    link and ``version`` its version file; ``package`` the PRG package
    (``None`` when left out).
    """

    root: Path
    code: str
    county: shapely.Polygon
    gpkg: Path
    version: Path
    package: Path | None

    @property
    def wgs84(self) -> shapely.Polygon:
        """The county in WGS84 (lon, lat)."""
        return _moved(self.county, "EPSG:2180", "EPSG:4326")


def county_polygon(
    centre: tuple[float, float] = COUNTY_CENTRE,
    *,
    radius_m: float = COUNTY_RADIUS_M,
    positions: int = COUNTY_POSITIONS,
    tooth_m: float = TOOTH_M,
) -> shapely.Polygon:
    """Return a round county with teeth in EPSG:2180 around a WGS84 ``centre``."""
    x, y = pinned_transform("EPSG:4326", "EPSG:2180").transform(*centre)
    angles = np.linspace(0.0, 2 * np.pi, positions, endpoint=False)
    radii = radius_m - tooth_m * (np.arange(positions) % 2)
    return shapely.Polygon(
        np.column_stack([x + radii * np.cos(angles), y + radii * np.sin(angles)])
    )


def county_store(
    root: Path,
    *,
    code: str = COUNTY_CODE,
    county: shapely.Polygon | None = None,
    package: bool = True,
) -> CountyStore:
    """Write a marked store with a county GeoPackage and its PRG package.

    Parameters
    ----------
    root : Path
        Missing or empty directory: the store root.
    code : str, default ``COUNTY_CODE``
        TERYT code of the county (four digits).
    county : shapely.Polygon, optional
        The county in EPSG:2180; default ``county_polygon()``.
    package : bool, default True
        Write ``boundaries/pl_prg_shp/country/pl.zip``; ``False`` leaves the
        store without any boundary package.

    Returns
    -------
    CountyStore
        Paths and the county polygon.
    """
    mark_store(root)
    shape = county_polygon() if county is None else county
    body = store_files.geopackage(shape.bounds, 2180, 1)
    version, link = _slot(
        root,
        COUNTY_SEGMENT,
        f"teryt/{code}.gpkg",
        body,
        crs="EPSG:2180",
        request={"teryt": code},
    )
    store = CountyStore(root, code, shape, link, version, None)
    return add_prg_package(store) if package else store


def add_prg_package(store: CountyStore) -> CountyStore:
    """Write the PRG package with the store's county; return the store with it."""
    units = {store.code: _moved(store.county, "EPSG:2180", "EPSG:4258")}
    _, link = _slot(
        store.root,
        PRG_SEGMENT,
        "country/pl.zip",
        _shapefile_zip(f"{COUNTY_LAYER}.shp", "JPT_KOD_JE", "EPSG:4258", units),
        crs="EPSG:2180",
        request={"whole_country": True},
    )
    return CountyStore(
        store.root, store.code, store.county, store.gpkg, store.version, link
    )


def _moved(geometry: shapely.Polygon, src: str, dst: str) -> shapely.Polygon:
    pinned = pinned_transform(src, dst)
    moved: shapely.Polygon = shapely.transform(
        geometry, lambda xy: np.column_stack(pinned.transform(xy[:, 0], xy[:, 1]))
    )
    return moved


def _shapefile_zip(
    member: str, field: str, crs: str, units: dict[str, shapely.Polygon]
) -> bytes:
    """Zip one shapefile layer, as GUGiK publishes whole-country boundaries."""
    with tempfile.TemporaryDirectory() as work:
        shp = Path(work) / member
        write_features(
            shp,
            geometry=np.array([shapely.to_wkb(unit) for unit in units.values()]),
            field_data=[np.array(list(units), dtype=object)],
            fields=[field],
            geometry_type="Polygon",
            crs=crs,
            driver="ESRI Shapefile",
        )
        archive = Path(work) / "package.zip"
        with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as package:
            for part in sorted(shp.parent.glob(f"{shp.stem}.*")):
                package.write(part, Path(member).with_suffix(part.suffix).as_posix())
        return archive.read_bytes()


def _slot(
    root: Path,
    segment: str,
    name: str,
    body: bytes,
    *,
    crs: str,
    request: dict[str, Any],
) -> tuple[Path, Path]:
    """Write one version, its standard-path link and both sidecars (ARCH 3.2-3.4).

    ``name`` is ``<hierarchy>/<file>``. Returns the version and the link.
    """
    hierarchy, filename = name.split("/")
    base = root.joinpath(*segment.split("/"))
    sha256 = hashlib.sha256(body).hexdigest()
    version = base / "versions" / hierarchy / f"{_LABEL}_{sha256[:8]}" / filename
    version.parent.mkdir(parents=True)
    version.write_bytes(body)
    info = describe_segment(segment)
    meta: dict[str, Any] = {
        "schema": "kartograf-meta/1",
        "dataset": info.dataset_key,
        "country": info.country,
        "product": info.product,
        "provider": "GUGiK",
        "horizontal_crs": crs,
        "vertical_crs": None,
        "vertical_source": None,
        "resolution": None,
        "nodata": None,
        "request": request,
        "license": dict(_LICENSE),
        "downloaded_at": _DOWNLOADED_AT,
        "kartograf_version": kartograf.__version__,
        "transform": None,
        "extra": {"version": {"label": _LABEL, "label_source": "edition"}},
        "sha256": sha256,
        "size_bytes": len(body),
    }
    _write_json(_sidecar_path(version), meta)
    link = base / hierarchy / filename
    link.parent.mkdir(parents=True, exist_ok=True)
    os.link(version, link)
    target = Path(os.path.relpath(version, link.parent)).as_posix()
    linked = {
        **meta,
        "extra": {**meta["extra"], "link": "hardlink", "link_target": target},
    }
    _write_json(_sidecar_path(link), linked)
    return version, link


def _sidecar_path(path: Path) -> Path:
    return path.with_name(path.name + ".meta.json")


def _write_json(path: Path, content: dict[str, Any]) -> None:
    path.write_text(
        json.dumps(content, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

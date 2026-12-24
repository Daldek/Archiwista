"""A store and a project as their owner keeps them, and the demo of one of its sets.

``demo_site`` writes the store of ``layer_store`` and the project ``PROJECT`` with the
closed set ``SET`` beside what the demo must never show, each named by a text no public
value holds (``SECRETS``): the description, the accounts, the directory, another set,
another project, own data, a sidecar's request. ``demo_client`` serves the demo of it,
``normal_app`` the normal mode over the same files.
"""

import hashlib
import json
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from uuid import uuid4

from fastapi import FastAPI
from fastapi.testclient import TestClient

from archiwista.app import create_app
from archiwista.config import (
    AppPaths,
    AppSettings,
    ConfigStore,
    DemoSettings,
    SettingsService,
    StoreConfig,
)
from archiwista.demo import DemoSite
from archiwista.index import IndexWriter, initialize, scan_store
from archiwista.index.demo import build_demo_index
from archiwista.index.projects import scan_projects
from archiwista.jobs import JobSupervisor
from archiwista.previews.pool import RenderPool
from archiwista.projects.document import seal_group
from archiwista.sources.registry import SourceRegistry, load_registry
from archiwista.state import StateStore
from tests.fixtures.api_session import BASE_URL, PORT
from tests.fixtures.layer_store import (
    AREA_SHEET,
    SHEET_NE,
    SHEET_NW,
    SHEET_SW,
    LayerStore,
    make_layer_store,
    sheet_polygon,
)
from tests.fixtures.local_server import local_paths

STORE = "nizina"
PROJECT = "dolina"
SET = "2026-1"
OTHER_SET = "2027-tajny-zestaw"
OTHER_PROJECT = "inny-projekt"
ACCOUNT = "jan.sekretny"
DESCRIPTION = "Zlecenie-4711 dla klienta"
OWNER_DIR = "katalog-autora"
SHOWN = ((SHEET_NW, "82710"), (SHEET_NE, "82710"), (SHEET_SW, "82710"))
"""The sheets and campaigns ``SET`` pins; of ``SHEET_NE`` a newer one is current."""
NOTICE = """# Przykładowe demo

Kontakt: <demo@example.org>

## Źródła

> Dane: Przykładowy Dostawca

- [warunki](https://example.org/warunki)
- bez gwarancji
"""
"""An invented notice, as a deployment would write its own."""
HIDDEN = (SHEET_NE, "83501")
"""The current version of ``SHEET_NE``, which only ``OTHER_SET`` pins."""
SECRETS = (
    OTHER_SET,
    OTHER_PROJECT,
    ACCOUNT,
    "Zlecenie-4711",
    OWNER_DIR,
    "83501",
    "wlasny-plik",
    "Z:\\",
)


@dataclass(frozen=True)
class DemoFiles:
    """The scanned files of the demo's owner, their settings and plugins."""

    base: Path
    store: LayerStore
    paths: AppPaths
    registry: SourceRegistry
    notice: Path

    @property
    def secrets(self) -> tuple[str, ...]:
        """The texts no answer of the demo may hold."""
        return (*SECRETS, str(self.base))


def demo_files(directory: Path, **settings_of: Any) -> DemoFiles:
    """Write the store and the projects under ``directory`` and scan them.

    ``settings_of`` are further settings, e.g. ``offline`` or the table ``team``.
    """
    base = directory / OWNER_DIR
    store = make_layer_store(base)
    projects = store.manifest.projects_dir
    sets = [_set(store, SET, SHOWN), _set(store, OTHER_SET, (HIDDEN,))]
    _project(projects / PROJECT, "Dolina", store, sets)
    _project(projects / OTHER_PROJECT, OTHER_PROJECT, store, [_set(store, SET, SHOWN)])
    own = projects / PROJECT / "data" / "wlasny-plik.geojson"
    own.parent.mkdir()
    own.write_text(json.dumps(sheet_polygon(SHEET_NW)), encoding="utf-8")

    notice = directory / "komunikat.md"
    notice.write_text(NOTICE, encoding="utf-8")
    paths = local_paths(directory)
    settings = AppSettings.model_validate(
        {
            "stores": (
                StoreConfig(
                    id=STORE,
                    name="Nizina",
                    kartograf=store.root,
                    kind="local",
                    path_aliases={f"{base}/": "Z:\\"},
                ),
            ),
            "project_dirs": (projects,),
            "demo": DemoSettings(enabled=True, project=PROJECT, set=SET, notice=notice),
            **settings_of,
        }
    )
    ConfigStore(paths.config_file).save(settings)
    registry = load_registry(cache_dir=paths.cache_dir)
    kartograf = registry.adapter("kartograf")
    initialize(paths.index_file)
    with IndexWriter(paths.index_file) as writer:
        writer.sync_stores({STORE: {"kartograf": store.root}})
        scan_store(kartograf, writer, settings, STORE, mode="full")
        scan_projects(
            writer,
            state=None,
            project_dirs=settings.project_dirs,
            stores=settings.stores,
            host_store=None,
            geo=kartograf,  # type: ignore[arg-type]
        )
    return DemoFiles(base, store, paths, registry, notice)


@contextmanager
def demo_client(
    files: DemoFiles, *, previews: RenderPool | None = None
) -> Iterator[TestClient]:
    """Serve the demo of ``SET`` to a visitor who sends nothing but the address."""
    index = files.paths.local_state / f"demo-{uuid4()}.sqlite"
    site = DemoSite(PROJECT, SET, index, files.notice)
    build_demo_index(files.paths.index_file, site.index_file, project=PROJECT, name=SET)
    app = create_app(
        port=PORT,
        settings=_service(files),
        paths=files.paths,
        state=StateStore(files.paths.state_file),
        registry=files.registry,
        previews=previews,
        demo=site,
    )
    with TestClient(app, base_url=BASE_URL) as client:
        yield client


def normal_app(files: DemoFiles) -> FastAPI:
    """Return the application of the normal mode, with the routes of its jobs."""
    settings = _service(files)
    return create_app(
        port=PORT,
        settings=settings,
        paths=files.paths,
        state=StateStore(files.paths.state_file),
        registry=files.registry,
        jobs=JobSupervisor(files.paths, settings),
    )


def _service(files: DemoFiles) -> SettingsService:
    return SettingsService(ConfigStore(files.paths.config_file), files.registry)


def _set(
    store: LayerStore, name: str, sheets: tuple[tuple[str, str], ...]
) -> dict[str, Any]:
    """Return a closed set that pins the versions, as the project file holds it."""
    pins = []
    for sheet, campaign in sheets:
        path = store.version(sheet, campaign).path
        content = (store.root / path).read_bytes()
        pins.append(
            {
                "producer": "kartograf",
                "version": path,
                "sha256": hashlib.sha256(content).hexdigest(),
                "size_bytes": len(content),
                "unit": sheet,
                "label": f"kampania {campaign}",
                "pinned_at": "2026-03-01T10:00:00Z",
                "pinned_by": ACCOUNT,
                "calls": [0],
            }
        )
    group: dict[str, Any] = {
        "name": name,
        "origin": {
            "kind": "plan",
            "producer": "kartograf",
            "calls": [{"command": "download data", "options": {"geometry": OWNER_DIR}}],
        },
        "pins": pins,
    }
    seal_group(group, closed_at="2026-03-02T10:00:00Z", closed_by=ACCOUNT)
    return group


def _project(
    directory: Path, name: str, store: LayerStore, groups: list[dict[str, Any]]
) -> None:
    """Write a project file with its area and sets."""
    area = {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "properties": {},
                "geometry": sheet_polygon(AREA_SHEET),
            }
        ],
    }
    content = json.dumps(area).encode()
    folder = directory / "areas"
    folder.mkdir(parents=True)
    (folder / "obszar.geojson").write_bytes(content)
    document = {
        "schema": "archiwista-project/1",
        "id": f"00000000-0000-4000-8000-{len(name):012d}",
        "layout": "en",
        "name": name,
        "description": DESCRIPTION,
        "created_at": "2026-02-01T10:00:00Z",
        "created_by": ACCOUNT,
        "area": {
            "path": "areas/obszar.geojson",
            "sha256": hashlib.sha256(content).hexdigest(),
        },
        "stores": [{"producer": "kartograf", "root": str(store.root)}],
        "groups": groups,
    }
    (directory / "archiwista-project.json").write_text(
        json.dumps(document), encoding="utf-8"
    )

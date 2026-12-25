"""The default store and project directory from ``nogat.toml`` (ADR-066).

Nogat DEV-18.7:
without ``[[stores]]`` in ``config.toml``, Archiwista takes one default store,
``nogat``, from the producers' default roots as Kartograf and Obserwator
resolve them through ``nogat.toml``, and its project directory from
``<data_dir>/projects``; a root that is not there with its marker is left out.
Neither is ever written to ``config.toml``: a change of the settings, through
``SettingsService.update`` or ``PUT /settings``, keeps them in effect. A
``[[stores]]`` written by hand takes the default store's place unless
``default_store = true`` keeps it beside them. A project's store without
``root`` is this host's store of the producer, the default store, so the
project follows its store's move; Archiwista writes none for the default
store and the root of a store added by hand.
"""

import json
import os
import tomllib
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest

from archiwista.auth import ALL_PROJECTS, LOCAL_OWNER
from archiwista.config import (
    AppPaths,
    AppSettings,
    ConfigStore,
    DerivedPaths,
    PathOrigin,
    SettingsValidationError,
    StoreConfig,
)
from archiwista.default_store import open_settings
from archiwista.index import IndexQueries, IndexWriter, initialize, scan_projects
from archiwista.projects import (
    PROJECT_FILE,
    ProjectDocument,
    StoreRoot,
    change_project_file,
)
from archiwista.services import project_detail
from archiwista.sources.registry import PluginRegistry, load_registry
from archiwista.state import StateStore
from tests.fixtures.api_session import Caller, running_api
from tests.fixtures.index_data import NMT, PRODUCER, slot_path, version, write_pass
from tests.fixtures.local_server import local_paths
from tests.fixtures.make_store import make_store

pytestmark = pytest.mark.filterwarnings("ignore:Dataset has no geotransform")

# The variables of the canary (``tests/conftest.py``) that would win over the
# file: without them the producers resolve their roots from ``nogat.toml``.
PRODUCER_VARIABLES = (
    "KARTOGRAF_ROOT",
    "OBSERWATOR_ROOT",
    "OBSERWATOR_RAW_ROOT",
    "NOGAT_DATA_DIR",
    "KARTOGRAF_DATA_DIR",
    "OBSERWATOR_DATA_DIR",
)


def write_nogat(file: Path, data_dir: Path, **roots: Path) -> None:
    """Write ``nogat.toml``: ``[nogat] data_dir`` and a ``root`` per producer."""
    lines = ["[nogat]", f'data_dir = "{data_dir}"']
    for producer, root in roots.items():
        lines += [f"[{producer}]", f'root = "{root}"']
    file.write_text("\n".join(lines) + "\n", encoding="utf-8")


@pytest.fixture
def data_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Return ``data_dir`` of the ``nogat.toml`` that alone places the data."""
    data = tmp_path / "nogat"
    data.mkdir()
    write_nogat(tmp_path / "nogat.toml", data)
    monkeypatch.setenv("NOGAT_CONFIG", str(tmp_path / "nogat.toml"))
    for name in PRODUCER_VARIABLES:
        monkeypatch.delenv(name, raising=False)
    return data


@pytest.fixture
def kartograf_root(tmp_path: Path, data_dir: Path) -> Path:
    """Return a Kartograf store that ``[kartograf] root`` of ``nogat.toml`` names."""
    root = make_store(tmp_path / "kartograf", slots=24, seed=7).root
    write_nogat(tmp_path / "nogat.toml", data_dir, kartograf=root)
    return root


def registry_of(paths: AppPaths) -> PluginRegistry:
    """Return the real producer plugins."""
    return load_registry(cache_dir=paths.cache_dir)


def hand_store(tmp_path: Path) -> StoreConfig:
    """Return a store of Kartograf a person adds by hand."""
    root = make_store(tmp_path / "zespol", slots=24, seed=11).root
    return StoreConfig(id="zespol", name="Zespół", kartograf=root, kind="share")


def test_default_store_open_settings_takes_the_producers_roots_and_the_projects(
    tmp_path: Path, data_dir: Path, kartograf_root: Path
) -> None:
    """Each root as its producer resolves it, the projects under ``data_dir``."""
    # Arrange
    obserwator = pytest.importorskip("obserwator")
    obserwator.init_store(data_dir / "obserwator-raw")
    obserwator.init_store(data_dir / "obserwator", kind="data")
    (data_dir / "projects").mkdir()
    paths = local_paths(tmp_path)

    # Act
    settings = open_settings(paths, registry_of(paths)).get()

    # Assert
    (store,) = settings.stores
    assert (store.id, store.name) == ("nogat", "Magazyn domyślny")
    assert store.directory_paths() == {
        "kartograf": kartograf_root,
        "obserwator": data_dir / "obserwator-raw",
        "obserwator_data": data_dir / "obserwator",
    }
    assert settings.project_dirs == (data_dir / "projects",)
    assert settings.derived.store == store
    assert settings.derived.origins == {
        "kartograf": PathOrigin(source="file", name="[kartograf]"),
        "obserwator": PathOrigin(source="default"),
        "obserwator_data": PathOrigin(source="default"),
    }
    assert settings.derived.data_dir == "[nogat] data_dir"
    assert not paths.config_file.exists()


@pytest.mark.parametrize("exists", [False, True], ids=["no-directory", "no-marker"])
def test_default_store_open_settings_leaves_out_a_root_that_is_no_store(
    tmp_path: Path, data_dir: Path, exists: bool
) -> None:
    """A computer that never ran a producer has neither store nor project directory."""
    # Arrange
    if exists:
        for name in ("kartograf", "obserwator-raw", "obserwator"):
            (data_dir / name).mkdir()
    paths = local_paths(tmp_path)

    # Act
    settings = open_settings(paths, registry_of(paths)).get()

    # Assert
    assert settings == AppSettings()
    assert settings.derived == DerivedPaths()


@pytest.mark.parametrize(
    ("default_store", "expected"),
    [(None, ["zespol"]), (True, ["nogat", "zespol"]), (False, ["zespol"])],
    ids=["left-out", "true", "false"],
)
def test_default_store_open_settings_stores_by_hand_replace_it_unless_it_is_kept(
    tmp_path: Path,
    data_dir: Path,
    kartograf_root: Path,
    default_store: bool | None,
    expected: list[str],
) -> None:
    """A ``[[stores]]`` written by hand works as before; ``true`` keeps both."""
    # Arrange
    (data_dir / "projects").mkdir()
    paths = local_paths(tmp_path)
    saved = AppSettings(stores=(hand_store(tmp_path),), default_store=default_store)
    ConfigStore(paths.config_file).save(saved)

    # Act
    settings = open_settings(paths, registry_of(paths)).get()

    # Assert
    assert [store.id for store in settings.stores] == expected
    assert settings.project_dirs == (data_dir / "projects",)


def test_default_store_update_writes_nothing_of_nogat_toml_and_keeps_it(
    tmp_path: Path, data_dir: Path, kartograf_root: Path
) -> None:
    """A change of another setting leaves ``config.toml`` without either path."""
    # Arrange
    (data_dir / "projects").mkdir()
    paths = local_paths(tmp_path)
    registry = registry_of(paths)
    service = open_settings(paths, registry)
    before = service.get()

    # Act
    after = service.update(service.get().model_copy(update={"offline": True}))

    # Assert
    written = tomllib.loads(paths.config_file.read_text("utf-8"))
    assert (written["stores"], written["project_dirs"]) == ([], [])
    assert "default_store" not in written
    assert "derived" not in written
    assert after == before.model_copy(update={"offline": True})
    assert service.get() == after
    assert open_settings(paths, registry).get() == after


def test_default_store_update_keeps_a_store_added_by_hand_beside_it(
    tmp_path: Path, data_dir: Path, kartograf_root: Path
) -> None:
    """The store added is written with ``default_store = true``, the default not."""
    # Arrange
    paths = local_paths(tmp_path)
    registry = registry_of(paths)
    service = open_settings(paths, registry)
    added = hand_store(tmp_path)
    current = service.get()

    # Act
    service.update(current.model_copy(update={"stores": (*current.stores, added)}))

    # Assert
    saved = ConfigStore(paths.config_file).load()
    assert (saved.stores, saved.default_store) == ((added,), True)
    restarted = open_settings(paths, registry).get()
    assert [store.id for store in restarted.stores] == ["nogat", "zespol"]


def test_default_store_open_settings_refuses_a_store_by_hand_with_its_id(
    tmp_path: Path, data_dir: Path, kartograf_root: Path
) -> None:
    """``nogat`` is the default store's: no store of the file or change may take it."""
    # Arrange
    paths = local_paths(tmp_path)
    registry = registry_of(paths)
    service = open_settings(paths, registry)
    current = service.get()
    taken = hand_store(tmp_path).model_copy(update={"id": "nogat"})
    ConfigStore(tmp_path / "taken.toml").save(
        AppSettings(stores=(taken,), default_store=True)
    )

    # Act
    with pytest.raises(SettingsValidationError) as changed:
        service.update(current.model_copy(update={"stores": (taken,)}))
    with pytest.raises(SettingsValidationError) as written:
        open_settings(
            AppPaths(config_file=tmp_path / "taken.toml", data_dir=paths.data_dir),
            registry,
        )

    # Assert
    assert [problem.field for problem in changed.value.problems] == ["stores[0].id"]
    assert [problem.field for problem in written.value.problems] == ["stores[0].id"]
    assert service.get() == current
    assert not paths.config_file.exists()


def test_default_store_put_settings_shows_and_keeps_what_nogat_toml_gives(
    tmp_path: Path, data_dir: Path, kartograf_root: Path
) -> None:
    """``derived`` names both; a body with or without them writes neither."""
    # Arrange
    (data_dir / "projects").mkdir()
    paths = local_paths(tmp_path)
    registry = registry_of(paths)
    with running_api(paths, registry, settings=open_settings(paths, registry)) as api:
        owner = api.session(LOCAL_OWNER)
        current = owner.request("GET", "/settings").json()

        # Act
        echoed = owner.request("PUT", "/settings", json={**current, "offline": True})
        bare = {**current, "stores": [], "project_dirs": [], "offline": False}
        omitted = owner.request("PUT", "/settings", json=bare)

    # Assert
    projects = str(data_dir / "projects")
    assert [store["id"] for store in current["stores"]] == ["nogat"]
    assert current["project_dirs"] == [projects]
    assert current["derived"] == {
        "store": "nogat",
        "directories": {
            "kartograf": {
                "path": str(kartograf_root),
                "source": "file",
                "name": "[kartograf]",
            }
        },
        "project_dir": {"path": projects, "source": "file", "name": "[nogat] data_dir"},
    }
    for answer in (echoed, omitted):
        assert answer.status_code == 200, answer.text
        assert answer.json()["stores"] == current["stores"]
        assert answer.json()["project_dirs"] == [projects]
    written = tomllib.loads(paths.config_file.read_text("utf-8"))
    assert (written["stores"], written["project_dirs"]) == ([], [])


def write_project(directory: Path, root: str | None) -> None:
    """Write a project file naming Kartograf's store by ``root``, or by none."""
    directory.mkdir(parents=True, exist_ok=True)
    change_project_file(
        directory,
        create=ProjectDocument(
            name=directory.name,
            description="",
            created_at=datetime(2026, 12, 12, tzinfo=UTC),
            created_by="local",
            stores=(StoreRoot("kartograf", root),),
        ),
    )


def file_stores(directory: Path) -> Any:
    """Return the member ``stores`` of a project file as written."""
    return json.loads((directory / PROJECT_FILE).read_text("utf-8"))["stores"]


def index_projects(paths: AppPaths, settings: AppSettings) -> dict[str, Any]:
    """Index the project directories as a scan does; say what each project is.

    By project key: its state, each store as ``(producer, root, store)`` and
    the codes of its problems.
    """
    initialize(paths.index_file)
    with (
        IndexWriter(paths.index_file) as writer,
        IndexQueries(paths.index_file) as queries,
    ):
        writer.sync_stores({s.id: s.directory_paths() for s in settings.stores})
        scan_projects(
            writer,
            state=StateStore(paths.state_file),
            project_dirs=settings.project_dirs,
            stores=settings.stores,
            host_store=settings.derived.store,
            geo=None,
        )
        found: dict[str, Any] = {}
        for project in queries.projects(visible=ALL_PROJECTS):
            detail = project_detail(queries, project.key, visible=ALL_PROJECTS)
            assert detail is not None
            found[project.key] = (
                project.state,
                [(s.producer, s.root, s.store) for s in project.stores],
                [problem.code for problem in detail.problems],
            )
    return found


def test_default_store_project_without_root_opens_where_the_store_moved(
    tmp_path: Path, data_dir: Path
) -> None:
    """The check of step S2: a project naming no root follows its store's move.

    The store moves and ``[kartograf] root`` of ``nogat.toml`` follows it: a
    project written without ``root`` is this host's store of Kartograf again,
    while one naming the old directory is read as written and matches nothing.
    """
    # Arrange
    made = make_store(tmp_path / "stary", slots=24, seed=7)
    projects = data_dir / "projects"
    write_project(projects / "kaczawa", None)
    write_project(projects / "sztywny", str(made.root))
    moved = made.base.rename(tmp_path / "nowy")
    root = moved / made.root.relative_to(made.base)
    write_nogat(tmp_path / "nogat.toml", data_dir, kartograf=root)
    paths = local_paths(tmp_path)

    # Act
    settings = open_settings(paths, registry_of(paths)).get()
    found = index_projects(paths, settings)

    # Assert
    assert settings.derived.store is not None
    assert settings.derived.store.directory_paths() == {"kartograf": root}
    assert found["kaczawa"] == ("ok", [("kartograf", None, "nogat")], [])
    assert found["sztywny"] == (
        "ok",
        [("kartograf", str(made.root), None)],
        ["unknown_store"],
    )


@pytest.mark.parametrize("written", ["absent", "null"])
def test_default_store_project_root_named_by_the_file_still_wins(
    tmp_path: Path, data_dir: Path, kartograf_root: Path, written: str
) -> None:
    """A root the file names, absolute or relative, is matched as written.

    Only a store without ``root`` (no member, or ``null``) is the default
    store; without one, it matches nothing and the card says how to fix it.
    """
    # Arrange
    hand = hand_store(tmp_path)
    assert hand.kartograf is not None
    projects = data_dir / "projects"
    write_project(projects / "absolutny", str(hand.kartograf))
    relative = os.path.relpath(hand.kartograf, projects / "wzgledny")
    write_project(projects / "wzgledny", relative)
    write_project(projects / "domyslny", None)
    if written == "null":
        file = projects / "domyslny" / PROJECT_FILE
        data = json.loads(file.read_text("utf-8"))
        data["stores"][0]["root"] = None
        file.write_text(json.dumps(data), encoding="utf-8")
    paths = local_paths(tmp_path)
    ConfigStore(paths.config_file).save(AppSettings(stores=(hand,), default_store=True))
    alone = local_paths(tmp_path / "bez-domyslnego")
    ConfigStore(alone.config_file).save(AppSettings(stores=(hand,)))

    # Act
    settings = open_settings(paths, registry_of(paths)).get()
    found = index_projects(paths, settings)
    without = open_settings(alone, registry_of(alone)).get()
    unmatched = index_projects(alone, without)

    # Assert
    assert [store.id for store in settings.stores] == ["nogat", "zespol"]
    assert found == {
        "absolutny": ("ok", [("kartograf", str(hand.kartograf), "zespol")], []),
        "wzgledny": ("ok", [("kartograf", relative, "zespol")], []),
        "domyslny": ("ok", [("kartograf", None, "nogat")], []),
    }
    assert [store.id for store in without.stores] == ["zespol"]
    assert unmatched["domyslny"] == (
        "ok",
        [("kartograf", None, None)],
        ["unknown_store"],
    )
    assert unmatched["absolutny"][1] == [("kartograf", str(hand.kartograf), "zespol")]


def new_project(owner: Caller, directory: Path) -> str:
    """Create a project in ``directory``; return its key."""
    created = owner.request("POST", "/projects", json={"path": str(directory)})
    assert created.status_code == 201, created.text
    key: str = created.json()["project"]
    return key


def test_default_store_project_store_written_without_root(
    tmp_path: Path, data_dir: Path, kartograf_root: Path
) -> None:
    """The default store's entry names no root; a store added by hand its own.

    So written by a project's first pin of the default store and by a choice
    of the store (``PUT /projects/{project}/stores/{producer}``); a choice of
    the default store after another drops the root.
    """
    # Arrange
    hand = hand_store(tmp_path)
    paths = local_paths(tmp_path)
    ConfigStore(paths.config_file).save(AppSettings(stores=(hand,), default_store=True))
    projects = data_dir / "projects"
    projects.mkdir()
    entry = version(slot_path(NMT, "M-34-1-A"), "2024-05-01_1", 1)
    initialize(paths.index_file)
    with IndexWriter(paths.index_file) as writer:
        writer.sync_stores(
            {"nogat": {PRODUCER: kartograf_root}, hand.id: hand.directory_paths()}
        )
        write_pass(writer, [entry], store="nogat")
    registry = registry_of(paths)
    with running_api(paths, registry, settings=open_settings(paths, registry)) as api:
        owner = api.session(LOCAL_OWNER)
        pinned = new_project(owner, projects / "przypiety")
        chosen = new_project(owner, projects / "wskazany")

        # Act
        pin = owner.request(
            "POST",
            f"/projects/{pinned}/groups",
            json={
                "name": "NMT",
                "from": "file",
                "versions": [
                    {"store": "nogat", "version": entry.relative_path.as_posix()}
                ],
            },
        )
        by_hand = owner.request(
            "PUT", f"/projects/{chosen}/stores/kartograf", json={"store": hand.id}
        )
        with_root = file_stores(projects / "wskazany")
        default = owner.request(
            "PUT", f"/projects/{chosen}/stores/kartograf", json={"store": "nogat"}
        )

    # Assert
    assert pin.status_code == 201, pin.text
    assert file_stores(projects / "przypiety") == [{"producer": "kartograf"}]
    assert pin.json()["project"]["stores"] == [
        {"producer": "kartograf", "root": None, "store": "nogat"}
    ]
    assert by_hand.status_code == 200, by_hand.text
    assert with_root == [{"producer": "kartograf", "root": str(hand.kartograf)}]
    assert default.status_code == 200, default.text
    assert file_stores(projects / "wskazany") == [{"producer": "kartograf"}]
    assert default.json()["stores"] == [
        {"producer": "kartograf", "root": None, "store": "nogat"}
    ]

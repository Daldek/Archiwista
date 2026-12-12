"""The default store and project directory from ``nogat.toml`` (ADR-066).

Nogat DEV-18.7 (the plan ``2026-12-12-one-place-for-paths``, questions 1 and 2):
without ``[[stores]]`` in ``config.toml``, Archiwista takes one default store,
``nogat``, from the producers' default roots as Kartograf and Obserwator
resolve them through ``nogat.toml``, and its project directory from
``<data_dir>/projects``; a root that is not there with its marker is left out.
Neither is ever written to ``config.toml``: a change of the settings, through
``SettingsService.update`` or ``PUT /settings``, keeps them in effect. A
``[[stores]]`` written by hand takes the default store's place unless
``default_store = true`` keeps it beside them.
"""

import tomllib
from pathlib import Path

import pytest

from archiwista.auth import LOCAL_OWNER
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
from archiwista.sources.registry import PluginRegistry, load_registry
from tests.fixtures.api_session import running_api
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

"""Consumer-facing checks for ``archiwista doctor`` diagnostics."""

import os
import shutil
import socket
import stat
import time
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from typing import cast

import pytest

from archiwista.cli import main
from archiwista.config import AppPaths, AppSettings, ConfigStore, StoreConfig
from archiwista.doctor import DoctorReport, is_port_available, run_doctor
from archiwista.project_layout import ENGLISH, POLISH
from archiwista.projects import PROJECT_FILE
from archiwista.projects.migration import MigrationStep, migrate_project_folders
from archiwista.shared_settings import SharedSettings
from archiwista.sources import DefaultRoot, SourceAdapter, SourceState
from archiwista.sources.registry import install_requirement, source_error
from tests.fixtures.project_folders import (
    write_export,
    write_old_project,
    write_project,
)

KARTOGRAF = SourceState(
    producer="kartograf",
    status="available",
    package_version="0.8.0",
    supported_versions=">=0.8.0,<0.9",
    schemas=("kartograf-meta/1", "kartograf-store/1"),
)
OBSERWATOR = SourceState(
    producer="obserwator",
    status="available",
    package_version="0.4.0",
    supported_versions=">=0.4.0,<0.5",
    schemas=("obserwator-store/1", "obserwator-data/1"),
)


@dataclass(frozen=True)
class DefaultRootOnly:
    """An adapter that reports one default root and can do nothing else."""

    root: DefaultRoot

    def default_root(self) -> DefaultRoot:
        """Return the root it was given."""
        return self.root


@dataclass(frozen=True)
class DefaultRoots(DefaultRootOnly):
    """An adapter that reports a default store root and a default data root."""

    data_root: DefaultRoot

    def default_data_root(self) -> DefaultRoot:
        """Return the data root it was given."""
        return self.data_root

    def probe_data(self, root: Path) -> SourceState:
        """Refuse to judge a data root: the doctor reads no store."""
        raise AssertionError(root)


@dataclass
class FakeRegistry:
    """Plugin registry with fixed states; probes mirror the plugin state.

    ``roots`` gives the available plugins the capability ``default_root``,
    ``data_roots`` (with a root) the capability ``default_data_root``.
    """

    source_states: tuple[SourceState, ...] = (KARTOGRAF,)
    failing: dict[Path, SourceState] = field(default_factory=dict)
    roots: dict[str, DefaultRoot] = field(default_factory=dict)
    data_roots: dict[str, DefaultRoot] = field(default_factory=dict)

    def producers(self) -> tuple[str, ...]:
        """Return the producers of the configured states."""
        return tuple(state.producer for state in self.source_states)

    def states(self) -> tuple[SourceState, ...]:
        """Return the configured plugin states."""
        return self.source_states

    def state(self, producer: str) -> SourceState:
        """Return a producer's configured state (``not_installed`` if none)."""
        found = (s for s in self.source_states if s.producer == producer)
        return next(found, SourceState(producer=producer, status="not_installed"))

    def adapter(self, producer: str) -> SourceAdapter:
        """Refuse every producer but one with a root: the doctor reads no store."""
        if self.state(producer).status == "available" and producer in self.roots:
            root = self.roots[producer]
            if producer in self.data_roots:
                adapter = DefaultRoots(root, self.data_roots[producer])
                return cast(SourceAdapter, adapter)
            return cast(SourceAdapter, DefaultRootOnly(root))
        raise source_error(self.state(producer))

    def probe(self, producer: str, root: Path, *, data: bool = False) -> SourceState:
        """Return the plugin state, or a listed root's own failure."""
        state = self.state(producer)
        if state.status != "available":
            return state
        return self.failing.get(root, replace(state, store=str(root)))


@pytest.fixture
def paths(tmp_path: Path) -> AppPaths:
    """Place configuration and local data inside the test directory."""
    return AppPaths(
        config_file=tmp_path / "config" / "config.toml",
        data_dir=tmp_path / "data",
    )


@pytest.fixture
def store_root(tmp_path: Path) -> Path:
    """Create a Kartograf store directory with one file."""
    root = tmp_path / "nas" / "kartograf"
    (root / "nmt").mkdir(parents=True)
    (root / "nmt" / "a.txt").write_text("x", encoding="utf-8")
    return root


def configure(paths: AppPaths, root: Path, **values: object) -> None:
    """Write settings with one store at ``root``."""
    store = StoreConfig(id="zespol", name="Zespół", kartograf=root, kind="share")
    settings = AppSettings(stores=(store,)).model_copy(update=values)
    ConfigStore(paths.config_file).save(settings)


def run_cli(
    paths: AppPaths, registry: FakeRegistry, capsys: pytest.CaptureFixture[str]
) -> tuple[int, str]:
    """Run ``archiwista doctor`` and return its exit status and output."""
    status = main(["doctor"], registry=registry, paths=paths)
    return status, capsys.readouterr().out


def free_port() -> int:
    """Return a loopback port no server listens on now."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
        probe.bind(("127.0.0.1", 0))
        return int(probe.getsockname()[1])


def tree(root: Path) -> list[str]:
    """Return every path under ``root``."""
    return sorted(str(path.relative_to(root)) for path in root.rglob("*"))


def test_doctor_healthy_store_exits_zero_and_writes_nothing(
    tmp_path: Path,
    paths: AppPaths,
    store_root: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Diagnostics only read: no file appears in the store or local data."""
    projects = tmp_path / "projekty"
    projects.mkdir()
    configure(paths, store_root, project_dirs=(projects,))
    before = tree(tmp_path)

    status, out = run_cli(paths, FakeRegistry(), capsys)

    assert status == 0
    assert tree(tmp_path) == before
    assert "[OK] Wtyczka kartograf: wersja 0.8.0" in out
    assert "Magazyn „zespol” (kartograf, udział sieciowy)" in out
    assert "Wynik: błędy 0" in out


def test_doctor_disconnected_store_explains_fix_and_fails(
    tmp_path: Path, paths: AppPaths, capsys: pytest.CaptureFixture[str]
) -> None:
    """An unplugged share is an error with a Polish repair hint."""
    configure(paths, tmp_path / "unplugged")

    status, out = run_cli(paths, FakeRegistry(), capsys)

    assert status == 10  # partial: the other checks passed
    assert "[BŁĄD] Katalog kartograf magazynu „zespol” nie istnieje" in out
    assert "Naprawa: podłącz udział albo popraw ścieżkę magazynu" in out
    assert not (tmp_path / "unplugged").exists()


def test_doctor_missing_plugin_shows_install_command(
    paths: AppPaths, store_root: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A store whose producer is not installed fails with a pip command."""
    configure(paths, store_root)
    registry = FakeRegistry(
        source_states=(
            SourceState(
                producer="kartograf",
                status="not_installed",
                detail="No module named 'kartograf'",
            ),
        )
    )

    status, out = run_cli(paths, registry, capsys)

    assert status == 10
    assert "[BŁĄD] Wtyczka kartograf: pakiet producenta nie jest zainstalowany" in out
    assert f'pip install "{install_requirement("kartograf")}"' in out


def test_doctor_unregistered_plugin_for_store_fails(
    paths: AppPaths, store_root: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A store whose producer has no entry point is not reported as healthy."""
    configure(paths, store_root)

    status, out = run_cli(paths, FakeRegistry(source_states=()), capsys)

    assert status == 10
    assert "Wtyczka kartograf nie jest zarejestrowana" in out


def test_doctor_wrong_version_shows_installed_supported_and_fix(
    paths: AppPaths, store_root: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """An incompatible producer names both versions and how to install."""
    configure(paths, store_root)
    registry = FakeRegistry(
        source_states=(
            replace(
                KARTOGRAF,
                status="incompatible",
                package_version="0.7.2",
                detail="version outside range",
            ),
        )
    )

    status, out = run_cli(paths, registry, capsys)

    assert status == 10
    assert "zainstalowana wersja 0.7.2 jest niezgodna (wspierane >=0.8.0,<0.9" in out
    assert 'Naprawa: zainstaluj zgodną wersję: pip install "kartograf' in out


def test_doctor_refused_store_shows_the_fix_the_producer_gave(
    paths: AppPaths, store_root: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The hint of a store the producer refuses is the fix the person is shown."""
    configure(paths, store_root, port=free_port())  # a busy port adds its own fix
    refused = replace(
        KARTOGRAF,
        status="incompatible",
        store=str(store_root),
        detail="to nie jest magazyn",
        reason="no_marker",
        hint="uruchom raz: kartograf store init",
    )

    status, out = run_cli(paths, FakeRegistry(failing={store_root: refused}), capsys)

    assert status == 10
    assert "to nie jest magazyn" in out
    assert "Naprawa: uruchom raz: kartograf store init" in out
    assert out.count("Naprawa:") == 1  # the hint replaces the generic fix


def test_doctor_optional_plugin_missing_is_only_a_warning(
    paths: AppPaths, store_root: Path
) -> None:
    """A producer no store uses does not fail the diagnostics."""
    configure(paths, store_root)
    obserwator = SourceState(producer="obserwator", status="not_installed")

    report = run_doctor(
        paths,
        FakeRegistry(source_states=(KARTOGRAF, obserwator)),
        port_available=lambda port: True,
    )

    assert report.errors == 0
    assert any(
        check.level == "warning"
        and f'pip install "{install_requirement("obserwator")}"' in str(check.fix)
        for check in report.checks
    )


def test_doctor_invalid_config_is_an_error(
    paths: AppPaths, capsys: pytest.CaptureFixture[str]
) -> None:
    """A broken settings file is reported instead of crashing the command."""
    paths.config_file.parent.mkdir(parents=True)
    paths.config_file.write_text("port = 1\n", encoding="utf-8")

    status, out = run_cli(paths, FakeRegistry(), capsys)

    assert status == 10
    assert "Niepoprawne ustawienie „port”" in out
    assert "Naprawa: popraw plik konfiguracji" in out


def test_doctor_without_config_warns_but_passes(paths: AppPaths) -> None:
    """A fresh installation points at the setup wizard without failing."""
    report = run_doctor(paths, FakeRegistry(), port_available=lambda port: True)

    assert report.errors == 0
    assert report.warnings == 2
    assert not paths.config_file.exists()
    assert not paths.data_dir.exists()


@pytest.mark.usefixtures("polish")
def test_doctor_names_a_retired_setting_as_a_warning_with_its_fix(
    paths: AppPaths, store_root: Path
) -> None:
    """An earlier build's ``year_types`` is ignored: a warning and its fix, no error."""
    configure(paths, store_root)
    with paths.config_file.open("a", encoding="utf-8") as file:
        file.write('\n[year_types]\nhydro = "calendar"\n')

    report = run_doctor(paths, FakeRegistry(), port_available=lambda port: True)

    assert report.errors == 0
    (retired,) = [check for check in report.checks if "year_types" in check.message]
    assert (retired.level, retired.message) == (
        "warning",
        f"Konfiguracja {paths.config_file} zawiera year_types, którego Archiwista"
        " już nie czyta: jest pomijane",
    )
    assert retired.fix is not None and "PUT /api/v1/preferences" in retired.fix
    assert "year_types" in paths.config_file.read_text(encoding="utf-8")


@pytest.mark.usefixtures("polish")
def test_doctor_names_old_basemaps_as_a_warning_until_a_save(
    paths: AppPaths, store_root: Path
) -> None:
    """Tables of ``basemaps`` before 0.5 are read translated: a warning, no error."""
    # Arrange
    configure(paths, store_root)
    config = ConfigStore(paths.config_file)
    text = config.path.read_text(encoding="utf-8")
    written = next(line for line in text.splitlines() if line.startswith("basemaps ="))
    table = 'name = "Mapa gminy"\nurl = "https://kafle.example/{z}/{x}/{y}.png"\n'
    config.path.write_text(
        text.replace(f"{written}\n", "") + f"\n[[basemaps]]\n{table}",
        encoding="utf-8",
    )

    # Act
    before = run_doctor(paths, FakeRegistry(), port_available=lambda port: True)
    config.save(config.load())
    after = run_doctor(paths, FakeRegistry(), port_available=lambda port: True)

    # Assert
    # The test directory's name holds "basemaps": only the warnings are told apart.
    assert before.errors == 0
    (translated,) = [check for check in before.checks if check.level == "warning"]
    assert translated.message == (
        f"Konfiguracja {paths.config_file} zawiera basemaps jako tabele Archiwisty"
        " sprzed 0.5: są czytane jako identyfikatory podkładów Nogata i własne"
        " podkłady (basemap_extra)"
    )
    assert translated.fix is not None and "„Tryb pracy”" in translated.fix
    assert [check for check in after.checks if check.level == "warning"] == []


@pytest.mark.usefixtures("polish")
def test_doctor_busy_port_is_a_warning(paths: AppPaths, store_root: Path) -> None:
    """A port in use (possibly by a running server) is reported, not fatal."""
    configure(paths, store_root, port=8123)

    report = run_doctor(paths, FakeRegistry(), port_available=lambda port: False)

    assert report.errors == 0
    assert [check.message for check in report.checks if check.level == "warning"] == [
        "Port 8123 na 127.0.0.1 jest zajęty (może działać już Archiwista)"
    ]


@pytest.mark.skipif(os.name != "posix", reason="POSIX modes")
@pytest.mark.parametrize(
    ("mode", "warned"), [(0o755, True), (0o750, True), (0o700, False)]
)
@pytest.mark.usefixtures("polish")
def test_doctor_warns_when_local_data_open_to_others(
    paths: AppPaths, store_root: Path, mode: int, warned: bool
) -> None:
    """Local data other accounts may enter is a warning naming the fix; 0700 is not."""
    configure(paths, store_root)
    paths.data_dir.mkdir(parents=True)
    paths.data_dir.chmod(mode)

    report = run_doctor(paths, FakeRegistry(), port_available=lambda port: True)

    warnings = [check for check in report.checks if check.level == "warning"]
    assert report.errors == 0
    assert stat.S_IMODE(paths.data_dir.stat().st_mode) == mode
    if warned:
        [warning] = warnings
        assert warning.message == (
            f"Folder danych {paths.data_dir} jest dostępny dla innych kont tego"
            f" komputera (uprawnienia {mode:04o}): konta, hasła i obszary."
        )
        assert f"chmod 700 {paths.data_dir}" in str(warning.fix)
    else:
        assert warnings == []


def test_doctor_is_port_available_detects_listener() -> None:
    """A listening socket makes its port unavailable to the server."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
        listener.bind(("127.0.0.1", 0))
        listener.listen()
        port = listener.getsockname()[1]

        assert is_port_available(port) is False


@pytest.mark.parametrize(
    ("root", "described"),
    [
        (
            DefaultRoot(Path("/srv/nogat/kartograf"), "default", None, False, False),
            "(w katalogu danych; nie istnieje)",
        ),
        (
            DefaultRoot(
                Path("/srv/nogat/kartograf"), "env", "KARTOGRAF_ROOT", True, False
            ),
            "(zmienna KARTOGRAF_ROOT; istnieje, bez znacznika magazynu)",
        ),
        (
            DefaultRoot(
                Path("/srv/nogat/kartograf"), "dotenv", "KARTOGRAF_ROOT", True, True
            ),
            "(zmienna KARTOGRAF_ROOT w pliku .env; magazyn ze znacznikiem)",
        ),
        (
            DefaultRoot(
                Path("/srv/nogat/kartograf"), "file", "[kartograf]", True, True
            ),
            "([kartograf] w pliku nogat.toml; magazyn ze znacznikiem)",
        ),
    ],
)
def test_doctor_shows_the_default_store_root_with_its_source_and_state(
    paths: AppPaths,
    store_root: Path,
    capsys: pytest.CaptureFixture[str],
    root: DefaultRoot,
    described: str,
) -> None:
    """The root a producer would use is reported next to its plugin, not judged."""
    # Arrange
    configure(paths, store_root)

    # Act
    status, out = run_cli(paths, FakeRegistry(roots={"kartograf": root}), capsys)

    # Assert
    plugin, default_root = [
        line for line in out.splitlines() if "Wtyczka kartograf" in line
    ]
    assert status == 0
    assert plugin.startswith("[OK] Wtyczka kartograf: wersja")
    assert default_root == (
        "[OK] Wtyczka kartograf: domyślny katalog główny magazynu"
        f" /srv/nogat/kartograf {described}"
    )


@pytest.mark.parametrize(
    ("exists", "marked", "state"),
    [
        (False, False, "nie istnieje"),
        (True, False, "istnieje, bez znacznika katalogu danych"),
        (True, True, "katalog danych ze znacznikiem"),
    ],
)
def test_doctor_shows_the_default_data_root_after_the_default_store_root(
    paths: AppPaths,
    store_root: Path,
    capsys: pytest.CaptureFixture[str],
    exists: bool,
    marked: bool,
    state: str,
) -> None:
    """A producer with a data root reports both default roots, each by its kind."""
    # Arrange
    configure(paths, store_root)
    raw = DefaultRoot(Path("/srv/raw"), "env", "OBSERWATOR_RAW_ROOT", True, True)
    data = DefaultRoot(Path("/srv/data"), "env", "OBSERWATOR_ROOT", exists, marked)
    registry = FakeRegistry(
        source_states=(KARTOGRAF, OBSERWATOR),
        roots={"obserwator": raw},
        data_roots={"obserwator": data},
    )

    # Act
    status, out = run_cli(paths, registry, capsys)

    # Assert
    lines = [line for line in out.splitlines() if "Wtyczka obserwator:" in line]
    assert status == 0
    assert lines[1:] == [
        "[OK] Wtyczka obserwator: domyślny katalog główny magazynu /srv/raw"
        " (zmienna OBSERWATOR_RAW_ROOT; magazyn ze znacznikiem)",
        "[OK] Wtyczka obserwator: domyślny katalog danych /srv/data"
        f" (zmienna OBSERWATOR_ROOT; {state})",
    ]


def test_doctor_names_each_directory_of_a_store_by_its_field(
    tmp_path: Path, paths: AppPaths, capsys: pytest.CaptureFixture[str]
) -> None:
    """Obserwator's raw root and data root are two lines of one store."""
    # Arrange
    raw, data = tmp_path / "nas" / "raw", tmp_path / "nas" / "data"
    raw.mkdir(parents=True)
    data.mkdir()
    store = StoreConfig(
        id="zespol", name="Zespół", obserwator=raw, obserwator_data=data, kind="share"
    )
    ConfigStore(paths.config_file).save(AppSettings(stores=(store,)))

    # Act
    status, out = run_cli(
        paths, FakeRegistry(source_states=(KARTOGRAF, OBSERWATOR)), capsys
    )

    # Assert
    assert status == 0
    assert f"[OK] Magazyn „zespol” (obserwator, udział sieciowy): {raw}" in out
    assert f"[OK] Magazyn „zespol” (obserwator_data, udział sieciowy): {data}" in out


def test_doctor_a_data_root_without_its_plugin_shows_the_plugins_install_command(
    tmp_path: Path, paths: AppPaths, capsys: pytest.CaptureFixture[str]
) -> None:
    """A store with only Obserwator's data root needs the Obserwator plugin."""
    # Arrange
    data = tmp_path / "nas" / "data"
    data.mkdir(parents=True)
    store = StoreConfig(id="zespol", name="Zespół", obserwator_data=data, kind="share")
    ConfigStore(paths.config_file).save(AppSettings(stores=(store,)))
    missing = SourceState(producer="obserwator", status="not_installed")

    # Act
    status, out = run_cli(
        paths, FakeRegistry(source_states=(KARTOGRAF, missing)), capsys
    )

    # Assert
    assert status == 10
    assert "[BŁĄD] Katalog obserwator_data magazynu „zespol” nie jest zgodnym" in out
    # the plugin's line and the directory's line both name the plugin's package
    assert out.count(f'pip install "{install_requirement("obserwator")}"') == 2


def test_doctor_shows_no_default_root_of_a_plugin_that_is_not_available(
    paths: AppPaths, store_root: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A plugin that cannot be loaded or used has no root to report."""
    # Arrange
    configure(paths, store_root)
    root = DefaultRoot(Path("/srv/nogat/kartograf"), "default", None, False, False)
    broken = replace(KARTOGRAF, status="incompatible", package_version="0.7.2")
    registry = FakeRegistry(source_states=(broken,), roots={"kartograf": root})

    # Act
    status, out = run_cli(paths, registry, capsys)

    # Assert
    assert status == 10
    assert "domyślny katalog główny" not in out


def test_doctor_reports_the_default_store_and_projects_with_their_source(
    tmp_path: Path,
    paths: AppPaths,
    store_root: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Without ``[[stores]]``: the producer's root, ``<data_dir>/projects``."""
    # Arrange
    shared_data = tmp_path / "shared"
    projects = shared_data / "projects"
    projects.mkdir(parents=True)
    settings = tmp_path / "nogat.toml"
    settings.write_text(f'[nogat]\ndata_dir = "{shared_data}"\n', encoding="utf-8")
    monkeypatch.setenv("NOGAT_CONFIG", str(settings))
    root = DefaultRoot(store_root, "env", "KARTOGRAF_ROOT", True, True)

    # Act
    status, out = run_cli(paths, FakeRegistry(roots={"kartograf": root}), capsys)

    # Assert
    assert status == 0
    assert (
        "[OK] Wtyczka kartograf: domyślny katalog główny magazynu"
        f" {store_root} (zmienna KARTOGRAF_ROOT; magazyn ze znacznikiem)"
    ) in out
    assert (
        "[OK] Magazyn domyślny „nogat”: istniejące ze znacznikiem katalogi domyślne"
        f" producentów wyżej (nogat.toml), nigdy niezapisywane w {paths.config_file}"
    ) in out
    assert f"[OK] Magazyn „nogat” (kartograf, dysk lokalny): {store_root}" in out
    assert (
        f"[OK] Katalog projektów: {projects} ([nogat] data_dir w pliku nogat.toml)"
    ) in out
    assert not paths.config_file.exists()


@pytest.mark.parametrize(
    ("stores", "default_store", "marked", "said"),
    [
        (True, None, True, "wymienia własne magazyny; default_store = true"),
        (False, False, True, "ustawia default_store = false"),
        (False, None, False, "żaden katalog domyślny producenta nie istnieje"),
    ],
    ids=["own-stores", "turned-off", "no-root"],
)
def test_doctor_says_why_there_is_no_default_store(
    paths: AppPaths,
    store_root: Path,
    capsys: pytest.CaptureFixture[str],
    stores: bool,
    default_store: bool | None,
    marked: bool,
    said: str,
) -> None:
    """Stores of the file's own, ``default_store = false`` or no root to take."""
    # Arrange
    if stores:
        configure(paths, store_root)
    else:
        ConfigStore(paths.config_file).save(AppSettings(default_store=default_store))
    root = DefaultRoot(store_root, "default", None, True, marked)

    # Act
    _, out = run_cli(paths, FakeRegistry(roots={"kartograf": root}), capsys)

    # Assert
    (line,) = [line for line in out.splitlines() if "magazynu domyślnego" in line]
    assert line.startswith("[OK] Brak magazynu domyślnego: ")
    assert said in line
    assert "„nogat”" not in out


def test_doctor_names_nogat_toml_and_where_each_value_comes_from(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The shared file and where each folder, the language and the GUIs come from."""
    # Arrange
    settings = tmp_path / "nogat.toml"
    shared_data = tmp_path / "shared-data"
    settings.write_text(
        f'[nogat]\ndata_dir = "{shared_data}"\n[archiwista]\nlang = "en"\n'
        '[nogat.gui]\nhydrolog = "http://127.0.0.1:8070/"\narchiwista = "/"\n',
        encoding="utf-8",
    )
    monkeypatch.setenv("NOGAT_CONFIG", str(settings))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "xdg-config"))
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "xdg-state"))
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path / "xdg-cache"))
    shared = SharedSettings.read()
    paths = AppPaths.default(shared)

    # Act
    report = run_doctor(
        paths, FakeRegistry(), port_available=lambda port: True, shared=shared
    )

    # Assert
    data = shared_data / "archiwista"
    state = tmp_path / "xdg-state" / "nogat" / "archiwista"
    caches = tmp_path / "xdg-cache" / "nogat" / "archiwista"
    copies = shared_data / "backup" / "archiwista"
    lines = [check.message for check in report.checks if check.level == "ok"]
    assert (
        f"Settings of the Nogat tools: {settings} (variable NOGAT_CONFIG; read)"
        in lines
    )
    assert (
        f"Data folder (state database, areas): {data} ([nogat] data_dir of nogat.toml)"
    ) in lines
    assert (
        "State folder (index, job logs, scratch, server logs deleted after 14"
        f" days): {state} (built-in default)"
    ) in lines
    assert f"Caches (previews, producers' caches): {caches} (built-in default)" in lines
    assert (
        f"Copies of the state database (daily, kept 30 days): {copies}"
        " ([nogat] data_dir of nogat.toml); no copy yet"
    ) in lines
    assert (
        "Language of the command line for a person: en"
        " ([archiwista] lang of nogat.toml)"
    ) in lines
    assert (
        "GUIs of the interface's menu „Aplikacje”: hydrolog http://127.0.0.1:8070/,"
        " archiwista / ([nogat] gui of nogat.toml)"
    ) in lines
    assert not data.exists()
    assert not state.exists()
    assert not caches.exists()


def test_doctor_names_each_project_by_the_names_of_its_folders(
    tmp_path: Path,
    paths: AppPaths,
    store_root: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Old and new names are reported; a mixed project warns with both paths.

    A project of 0.5.0, a new one, and a new one into which an older
    Archiwista wrote an export under ``eksport/``; a file Archiwista cannot
    read is left to the list of projects. Nothing is written.
    """
    projects = tmp_path / "projekty"
    old = write_old_project(projects / "h07", name="h07").directory
    new = projects / "kaczawa"
    write_project(new, "en", name="kaczawa")
    mixed = projects / "zespol" / "raba"
    write_project(mixed, "en", name="raba")
    write_export(mixed / POLISH.exports, "raport", zipped=True)
    broken = projects / "zepsuty"
    broken.mkdir()
    (broken / PROJECT_FILE).write_text("{", encoding="utf-8")
    configure(paths, store_root, project_dirs=(projects,))
    before = tree(tmp_path)

    # Act
    status, out = run_cli(paths, FakeRegistry(), capsys)

    # Assert
    assert status == 0
    assert tree(tmp_path) == before
    lines = out.splitlines()
    assert (
        f"[OK] Projekt h07 ({old}): foldery w nazwach Archiwisty 0.5.0 (obszary/,"
        " eksport/, dane/); archiwista project migrate przenosi je na nazwy"
        " angielskie"
    ) in lines
    assert (
        f"[OK] Projekt kaczawa ({new}): foldery w nazwach angielskich (areas/,"
        " exports/, data/), czytają go tylko Archiwista 0.5.1 lub nowsza i"
        " Hydrograf 0.8.1 lub nowszy"
    ) in lines
    warning = (
        f"[UWAGA] Projekt raba ({mixed}) ma foldery pod obiema nazwami:"
        f" {mixed / POLISH.exports} i {mixed / ENGLISH.exports}"
    )
    assert warning in lines
    assert lines[lines.index(warning) + 1].startswith(
        "    Naprawa: Uruchom archiwista project migrate z identyfikatorem projektu"
    )
    assert not any(str(broken) in line for line in lines)
    assert sum(line.startswith("[UWAGA] Projekt") for line in lines) == 1


@pytest.mark.parametrize("step", ["snapshots", "exports"])
def test_doctor_names_a_migration_stopped_midway_mixed_until_run_again(
    tmp_path: Path, paths: AppPaths, store_root: Path, step: MigrationStep
) -> None:
    """A run stopped before the manifest is mixed; run again, the names are new."""
    project = write_old_project(tmp_path / "projekty" / "h07", name="h07")
    directory = project.directory
    configure(paths, store_root, project_dirs=(tmp_path / "projekty",))

    def stop(done: MigrationStep) -> None:
        if done == step:
            raise KeyboardInterrupt

    with pytest.raises(KeyboardInterrupt):
        migrate_project_folders(directory, data_dir=None, on_step=stop)

    # Act
    stopped = run_doctor(paths, FakeRegistry(), port_available=lambda port: True)
    migrate_project_folders(directory, data_dir=None)
    completed = run_doctor(paths, FakeRegistry(), port_available=lambda port: True)

    # Assert
    data = directory / (POLISH.data if step == "snapshots" else ENGLISH.data)
    found = [check for check in stopped.checks if str(directory) in check.message]
    assert [check.level for check in found] == ["warning"]
    pair = f"{data / POLISH.snapshots} and {data / ENGLISH.snapshots}"
    assert pair in found[0].message
    exports = f"{directory / POLISH.exports} and {directory / ENGLISH.exports}"
    assert (exports in found[0].message) == (step == "exports")
    assert [
        (check.level, "folders in the English names" in check.message)
        for check in completed.checks
        if str(directory) in check.message
    ] == [("ok", True)]


def apart(tmp_path: Path) -> AppPaths:
    """Return paths whose local state, caches and copies lie apart from the data."""
    return AppPaths(
        config_file=tmp_path / "config" / "config.toml",
        data_dir=tmp_path / "data" / "archiwista",
        cache_home=tmp_path / "cache" / "archiwista",
        state_home=tmp_path / "state" / "archiwista",
        backup_home=tmp_path / "data" / "backup" / "archiwista",
    )


def checks_of(report: DoctorReport, level: str) -> list[tuple[str, str | None]]:
    """Return the message and fix of each check of ``level``."""
    return [
        (check.message, check.fix) for check in report.checks if check.level == level
    ]


def test_doctor_refuses_sqlite_on_an_smb_share_as_serve_does(
    tmp_path: Path, store_root: Path
) -> None:
    """A folder of SQLite files on cifs without ``posix``: an error naming its key."""
    # Arrange
    paths = apart(tmp_path)
    configure(paths, store_root)
    share = Path(os.path.realpath(tmp_path)) / "state"
    mountinfo = tmp_path / "mountinfo"
    mountinfo.write_text(
        "22 1 8:1 / / rw - ext4 /dev/sda1 rw\n"
        f"40 22 0:50 / {share} rw - cifs //nas/state rw,vers=3.1.1\n",
        encoding="utf-8",
    )

    # Act
    report = run_doctor(
        paths, FakeRegistry(), port_available=lambda port: True, mountinfo=mountinfo
    )

    # Assert
    assert checks_of(report, "error") == [
        (
            f"{paths.local_state} lies on the share {share} (cifs without the option"
            " posix), where SQLite cannot write from Linux",
            "Run Archiwista on the computer that holds the data, or set [archiwista]"
            " state_dir in nogat.toml to a local directory.",
        )
    ]


def test_doctor_notes_files_waiting_for_the_move_and_moves_nothing(
    tmp_path: Path, store_root: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """An index, job logs and previews of 0.8 are a note; the doctor moves nothing."""
    # Arrange
    paths = apart(tmp_path)
    configure(paths, store_root)
    for name in ("index.sqlite", "jobs/1.log", "previews/cache.sqlite"):
        (paths.data_dir / name).parent.mkdir(parents=True, exist_ok=True)
        (paths.data_dir / name).write_bytes(b"")

    # Act
    report = run_doctor(paths, FakeRegistry(), port_available=lambda port: True)
    status, out = run_cli(paths, FakeRegistry(), capsys)

    # Assert
    assert checks_of(report, "note") == [
        (
            f"Still in the data folder {paths.data_dir}: index.sqlite, jobs/,"
            " previews/; the next archiwista command other than doctor moves them"
            " to the state folder and the caches",
            None,
        )
    ]
    assert status == 0
    assert f"[INFO] Wciąż w folderze danych {paths.data_dir}: index.sqlite" in out
    assert (paths.data_dir / "index.sqlite").is_file()
    assert not paths.local_state.exists()


def test_doctor_warns_when_the_copies_of_the_state_stopped(
    tmp_path: Path, store_root: Path
) -> None:
    """The newest copy three days old is a warning, with the line of the copies."""
    # Arrange
    paths = apart(tmp_path)
    configure(paths, store_root)
    paths.backup_dir.mkdir(parents=True)
    copy = paths.backup_dir / "state-2026-12-01.sqlite"
    copy.write_bytes(b"x")
    written = time.time() - 3 * 24 * 3600 - 60
    os.utime(copy, (written, written))

    # Act
    report = run_doctor(paths, FakeRegistry(), port_available=lambda port: True)

    # Assert
    assert (
        f"Copies of the state database (daily, kept 30 days): {paths.backup_dir}"
        " (built-in default); the newest state-2026-12-01.sqlite, 3 days old",
        None,
    ) in checks_of(report, "ok")
    assert checks_of(report, "warning") == [
        (
            "The newest copy of the state database, state-2026-12-01.sqlite, is 3"
            " days old: the server writes one every day",
            "start archiwista serve and look for the copy's errors in its log, or"
            " write a copy with archiwista state backup.",
        )
    ]


@pytest.mark.skipif(os.name != "posix", reason="POSIX modes")
def test_doctor_warns_of_missing_copies_after_a_day_of_the_server(
    tmp_path: Path, store_root: Path
) -> None:
    """No copy though the server ran on an earlier day, a folder it cannot write."""
    # Arrange
    paths = apart(tmp_path)
    configure(paths, store_root)
    day = (datetime.now(UTC) - timedelta(days=2)).date()
    paths.logs_dir.mkdir(parents=True)
    paths.local_state.chmod(0o700)
    (paths.logs_dir / f"lifecycle-{day.isoformat()}.jsonl").write_bytes(b"")
    paths.backup_dir.mkdir(parents=True)
    paths.backup_dir.chmod(0o500)

    # Act
    try:
        report = run_doctor(paths, FakeRegistry(), port_available=lambda port: True)
    finally:
        paths.backup_dir.chmod(0o700)

    # Assert
    assert checks_of(report, "warning") == [
        (
            f"No copy of the state database in {paths.backup_dir}, though the"
            f" server has run since {day.isoformat()}",
            "start archiwista serve and look for the copy's errors in its log, or"
            " write a copy with archiwista state backup.",
        ),
        (
            "The folder of the copies of the state database"
            f" {paths.backup_dir} cannot be written",
            f"grant Archiwista's account write permission to {paths.backup_dir}"
            " or its parent.",
        ),
    ]


def test_doctor_warns_of_a_state_folder_with_less_room_than_its_index(
    tmp_path: Path, store_root: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A rebuild of the index writes a second copy: less free space is a warning."""
    # Arrange
    paths = apart(tmp_path)
    configure(paths, store_root)
    paths.local_state.mkdir(parents=True, mode=0o700)
    paths.index_file.write_bytes(b"i" * 3_000_000)
    monkeypatch.setattr(
        shutil, "disk_usage", lambda path: SimpleNamespace(free=1_000_000)
    )

    # Act
    report = run_doctor(paths, FakeRegistry(), port_available=lambda port: True)

    # Assert
    assert checks_of(report, "warning") == [
        (
            f"The state folder {paths.local_state} has 1 MB free, less than the"
            " index (3 MB): a rebuild of the index writes a second copy",
            "free space there, or name a folder with room as state_dir in nogat.toml.",
        )
    ]

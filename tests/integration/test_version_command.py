"""The call of a stored version over HTTP and the command line (A-ADR-049 D-10).

``GET /stores/{store}/versions/{version}/command`` and ``archiwista
version-command`` answer alike over a store of the stand-in producer
(``tests/fixtures/action_source``), which gives the call of a file from its
path and refuses its ``derived`` files. The producer is asked once per
version: the index keeps its answer (``version_calls``), the refusal too.

``archiwista version list-pinned`` lists every version the projects pin, once, from
the project files, or refuses when one of them cannot be read (A-ADR-072).
"""

import json
import re
from datetime import UTC, datetime
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

from archiwista.auth import LOCAL_OWNER
from archiwista.cli import main
from archiwista.config import AppPaths, AppSettings, ConfigStore, StoreConfig
from archiwista.errors import UnsupportedError
from archiwista.index import IndexWriter, initialize, scan_store
from archiwista.messages import both
from archiwista.projects import (
    PROJECT_FILE,
    LocalOrigin,
    PinGroup,
    ProjectDocument,
    StoreRoot,
    change_project_file,
)
from archiwista.sources.registry import PluginRegistry, load_registry
from tests.fixtures.actions import (
    STORE,
    action_paths,
    standin_in_settings,
    store_root,
)
from tests.fixtures.api_session import assert_problem, running_api
from tests.fixtures.availability import register_standin
from tests.fixtures.cli_errors import assert_same_error, refusal
from tests.fixtures.index_data import NMT, pin, sha, slot_path, write_pass
from tests.fixtures.index_data import version as index_version
from tests.fixtures.local_server import local_paths
from tests.fixtures.network import no_network

STATION = "150160180"
FETCHED = f"hydro/{STATION}/2023.csv"
DERIVED = f"derived/{STATION}/opad.csv"


@pytest.fixture
def standin(monkeypatch: pytest.MonkeyPatch) -> ModuleType:
    """Register the stand-in with each store's directory; return its producer."""
    producer = register_standin(monkeypatch)
    standin_in_settings(monkeypatch)
    return producer


def _indexed(tmp_path: Path) -> tuple[AppPaths, PluginRegistry]:
    """Return an installation whose index holds a fetched and a derived file."""
    paths = action_paths(tmp_path)
    for version in (FETCHED, DERIVED):
        place = store_root(tmp_path) / version
        place.parent.mkdir(parents=True)
        place.write_text(f"{STATION},{version},2023-12-31\n", encoding="utf-8")
    registry = load_registry(cache_dir=paths.cache_dir)
    settings = ConfigStore(paths.config_file).load()
    config = settings.store(STORE)
    assert config is not None
    initialize(paths.index_file)
    with IndexWriter(paths.index_file) as writer:
        writer.sync_stores({STORE: config.directory_paths()})
        scan_store(registry.adapter("standin"), writer, settings, STORE, mode="full")
    return paths, registry


def _cli(
    capsys: pytest.CaptureFixture[str],
    paths: AppPaths,
    registry: PluginRegistry,
    version: str,
    *,
    status: int = 0,
) -> Any:
    """Run ``archiwista version command … --json``; a refusal gives its document."""
    capsys.readouterr()
    code = main(
        ["version", "command", "--store", STORE, "--version-id", version, "--json"],
        registry=registry,
        paths=paths,
    )
    captured = capsys.readouterr()
    assert code == status, captured.err
    if status == 0:
        return json.loads(captured.out)
    return refusal(captured.out, captured.err, code)


def _asked(producer: ModuleType) -> list[str]:
    """Return the versions the producer was asked the call of, in order."""
    return [path for name, path, _ in producer.CALLS if name == "command_for_version"]


def test_version_command_route_equals_the_command_and_asks_the_producer_once(
    tmp_path: Path, standin: ModuleType, capsys: pytest.CaptureFixture[str]
) -> None:
    """The call without the root, its line with it; the second answer is the index's."""
    # Arrange
    paths, registry = _indexed(tmp_path)
    root = store_root(tmp_path)

    with running_api(paths, registry) as api, no_network() as attempts:
        owner = api.session(LOCAL_OWNER)
        # Act
        served = owner.request("GET", f"/stores/{STORE}/versions/{FETCHED}/command")
        printed = _cli(capsys, paths, registry, FETCHED)
        unknown = owner.request("GET", f"/stores/{STORE}/versions/nic/a/b.csv/command")

    # Assert
    assert served.status_code == 200, served.text
    assert served.json() == {
        "producer": "standin",
        "command": "series fetch",
        "options": {"station": STATION, "kind": "hydro"},
        "line": (
            f"standin series fetch --station {STATION} --kind hydro --root {root}"
        ),
    }
    assert printed == served.json()
    assert _asked(standin) == [FETCHED]
    assert_problem(unknown, 404, "not_found")
    assert attempts == []


def test_version_command_of_a_derived_file_is_the_producers_kept_refusal(
    tmp_path: Path, standin: ModuleType, capsys: pytest.CaptureFixture[str]
) -> None:
    """``422 unsupported`` ``command_not_rebuildable`` with its text, asked once."""
    # Arrange
    paths, registry = _indexed(tmp_path)

    with running_api(paths, registry) as api:
        owner = api.session(LOCAL_OWNER)
        # Act
        served = owner.request("GET", f"/stores/{STORE}/versions/{DERIVED}/command")
        document = _cli(capsys, paths, registry, DERIVED, status=15)

    # Assert
    assert_problem(served, 422, "unsupported", "command_not_rebuildable")
    problem = served.json()
    assert problem["detail"] == (
        f"No command fetches the derived file {DERIVED} again: pin it as it is."
    )
    assert problem["details"]["version"] == DERIVED
    assert_same_error(document, problem)
    assert _asked(standin) == [DERIVED]


def test_the_kept_refusal_is_in_the_language_of_each_reader(
    tmp_path: Path,
    standin: ModuleType,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A Polish command line keeps it; its document and the API are English."""
    # Arrange
    paths, registry = _indexed(tmp_path)
    plugin = type(registry.adapter("standin"))

    def refuse(self: object, version: str, *, root: Path) -> None:
        raise UnsupportedError(
            both("Not to fetch again.", "Nie do pobrania."),
            reason="command_not_rebuildable",
        )

    monkeypatch.setattr(plugin, "command_for_version", refuse)

    # Act
    code = main(
        ["version", "command", "--store", STORE, "--version-id", DERIVED]
        + ["--lang", "pl"],
        registry=registry,
        paths=paths,
    )
    *shown, last = capsys.readouterr().err.splitlines()
    with running_api(paths, registry) as api:
        owner = api.session(LOCAL_OWNER)
        path = f"/stores/{STORE}/versions/{DERIVED}/command"
        english = owner.request("GET", path)
        polish = owner.request("GET", path, accept_language="pl")

    # Assert
    assert code == 15
    assert shown[0] == "Nie do pobrania."
    assert json.loads(last)["message"] == "Not to fetch again."
    assert english.json()["detail"] == "Not to fetch again."
    assert polish.json()["detail"] == "Nie do pobrania."


def test_version_command_of_a_producer_without_the_capability_is_no_commands(
    tmp_path: Path,
    standin: ModuleType,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """``422 unsupported`` ``no_commands`` by both; the producer is never asked."""
    # Arrange
    paths, registry = _indexed(tmp_path)
    plugin = type(registry.adapter("standin"))
    monkeypatch.delattr(plugin, "command_for_version")

    with running_api(paths, registry) as api:
        owner = api.session(LOCAL_OWNER)
        # Act
        served = owner.request("GET", f"/stores/{STORE}/versions/{FETCHED}/command")
        document = _cli(capsys, paths, registry, FETCHED, status=15)

    # Assert
    assert_problem(served, 422, "unsupported", "no_commands")
    problem = served.json()
    assert_same_error(document, problem)
    assert _asked(standin) == []


SHEET_A = slot_path(NMT, "M-34-100-C-c-4-1")
# The versions the two projects pin: two of one indexed sheet, one series.
OLD, NEW = (
    index_version(SHEET_A, "2023-05-02", 1),
    index_version(SHEET_A, "2025-04-26", 2),
)
SERIES = "series/pl.imgw.hydro_daily/versions/2026-12-01_0a1b2c3d/dataset.json"


def _pinning_projects(tmp_path: Path) -> AppPaths:
    """Write two projects that pin three versions, one of them in both."""
    paths = local_paths(tmp_path)
    store = StoreConfig(
        id="zespol",
        name="Zespół",
        kartograf=tmp_path / "kartograf",
        obserwator=tmp_path / "surowe",
        obserwator_data=tmp_path / "obserwator",
        kind="local",
    )
    settings = AppSettings(stores=(store,), project_dirs=(tmp_path / "projekty",))
    ConfigStore(paths.config_file).save(settings)
    stores = (
        StoreRoot("kartograf", str(store.kartograf)),
        StoreRoot("obserwator", str(store.obserwator)),
    )
    old, new = (
        pin(entry.relative_path, entry.meta.sha256)
        for entry in (OLD, NEW)
        if entry.meta is not None and entry.meta.sha256 is not None
    )
    series = pin(SERIES, sha(3), producer="obserwator")
    for name, groups in {
        "raba": (("2023", (old,)), ("szeregi", (series,))),
        "skawa": (("2023", (old,)), ("2025", (new,))),
    }.items():
        directory = tmp_path / "projekty" / name
        directory.mkdir(parents=True)
        change_project_file(
            directory,
            create=ProjectDocument(
                name=name,
                description="",
                created_at=datetime(2026, 12, 1, tzinfo=UTC),
                created_by="local",
                stores=stores,
                groups=tuple(
                    PinGroup(group, LocalOrigin(), pins) for group, pins in groups
                ),
            ),
        )
    initialize(paths.index_file)
    with IndexWriter(paths.index_file) as writer:
        writer.sync_stores({"zespol": store.directory_paths()})
        write_pass(writer, [OLD, NEW], store="zespol")
    return paths


def _pinned(
    capsys: pytest.CaptureFixture[str], paths: AppPaths, *options: str
) -> tuple[int, str, str]:
    """Run ``archiwista version list-pinned``; return its status and what it wrote."""
    capsys.readouterr()
    code = main(
        ["version", "list-pinned", *options],
        registry=load_registry(cache_dir=paths.cache_dir),
        paths=paths,
    )
    captured = capsys.readouterr()
    return code, captured.out, captured.err


def test_pinned_versions_lists_exactly_what_the_projects_pin(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Three versions of two projects, the shared one once; no project is written."""
    # Arrange
    paths = _pinning_projects(tmp_path)
    projects = tmp_path / "projekty"
    before = {path: path.read_bytes() for path in projects.rglob("*") if path.is_file()}
    started = datetime.now(UTC).replace(microsecond=0)

    # Act
    code, out, err = _pinned(capsys, paths, "--json")
    text = _pinned(capsys, paths)[1]

    # Assert
    assert code == 0, err
    listed = json.loads(out)
    assert re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ", listed["listed_at"])
    assert started <= datetime.fromisoformat(listed["listed_at"]) <= datetime.now(UTC)
    raba, skawa = (
        {"id": None, "name": name, "path": str(projects / name)}
        for name in ("raba", "skawa")
    )
    sheet = Path(SHEET_A).name
    assert listed["projects"] == 2
    assert [
        (item["dataset"], item["root"], item["version"], item["file"], item["projects"])
        for item in listed["items"]
    ] == [
        (
            "pl.gugik.nmt_1m",
            str(tmp_path / "kartograf"),
            OLD.relative_path.parent.as_posix(),
            sheet,
            [raba, skawa],
        ),
        (
            "pl.gugik.nmt_1m",
            str(tmp_path / "kartograf"),
            NEW.relative_path.parent.as_posix(),
            sheet,
            [skawa],
        ),
        (
            None,
            str(tmp_path / "obserwator"),
            "series/pl.imgw.hydro_daily/versions/2026-12-01_0a1b2c3d",
            "dataset.json",
            [raba],
        ),
    ]
    assert [(item["store"], item["producer"]) for item in listed["items"]] == [
        ("zespol", "kartograf"),
        ("zespol", "kartograf"),
        ("zespol", "obserwator"),
    ]
    assert listed["items"][2]["sha256"] == sha(3)
    assert SERIES in text and "pl.gugik.nmt_1m" in text
    after = {path: path.read_bytes() for path in projects.rglob("*") if path.is_file()}
    assert after == before


def test_pinned_versions_of_a_store_not_configured_here_are_listed_too(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A copy that left them out would lose them: ``store`` and ``root`` are null."""
    # Arrange
    paths = _pinning_projects(tmp_path)
    change_project_file(
        tmp_path / "projekty" / "raba",
        lambda data: data["stores"][1].update(root="/gdzie/indziej"),
    )

    # Act
    code, out, err = _pinned(capsys, paths, "--json")

    # Assert
    assert code == 0, err
    (elsewhere,) = [
        item for item in json.loads(out)["items"] if item["producer"] == "obserwator"
    ]
    assert (elsewhere["store"], elsewhere["root"]) == (None, None)
    assert f"{elsewhere['version']}/{elsewhere['file']}" == SERIES


def test_pinned_versions_without_a_project_directory_are_refused(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """An empty list would tell a script that nothing is pinned."""
    paths = _pinning_projects(tmp_path)
    store = ConfigStore(paths.config_file)
    store.save(store.load().model_copy(update={"project_dirs": ()}))

    code, out, err = _pinned(capsys, paths, "--json")

    document = refusal(out, err, code)
    assert out == ""
    assert (document["code"], document["details"]["reason"], document["exit_code"]) == (
        "data_error",
        "no_project_dirs",
        7,
    )
    assert "project_dirs" in document["hint"]


@pytest.mark.parametrize("broken", ["invalid", "newer", "linked out", "out of reach"])
def test_pinned_versions_refuses_a_list_that_could_be_short(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], broken: str
) -> None:
    """One project that cannot be read may pin more: nothing is listed, it is named."""
    # Arrange
    paths = _pinning_projects(tmp_path)
    place = tmp_path / "projekty" / "skawa"
    file = place / PROJECT_FILE
    if broken == "invalid":
        file.write_text("{", encoding="utf-8")
    elif broken == "newer":
        file.write_text('{"schema": "archiwista-project/2"}', encoding="utf-8")
    elif broken == "linked out":
        file.replace(tmp_path / "poza.json")
        file.symlink_to(tmp_path / "poza.json")
    else:
        store = ConfigStore(paths.config_file)
        place = tmp_path / "udzial"
        settings = store.load()
        dirs = (*settings.project_dirs, place)
        store.save(settings.model_copy(update={"project_dirs": dirs}))

    # Act
    code, out, err = _pinned(capsys, paths, "--json")

    # Assert
    document = refusal(out, err, code)
    assert (document["code"], document["details"]["reason"]) == (
        "data_error",
        "projects_unreadable",
    )
    assert [item["path"] for item in document["details"]["places"]] == [str(place)]

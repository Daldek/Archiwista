"""The demo mode: one closed set for anyone, read only, and nothing else (A-ADR-073).

``demo_client`` serves the demo of ``tests.fixtures.demo_site``, whose owner's files
hold texts no answer may hold (``DemoFiles.secrets``). The walk over every route of the
normal application is the guard for later ones: a new route is decided in
``archiwista.demo.shown.SHOWN`` or in ``REFUSED`` here, or the test fails.
"""

import re
import shutil
import sqlite3
from collections.abc import Iterator
from contextlib import closing
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from typing import Any
from unittest import mock

import httpx
import pytest
from fastapi.testclient import TestClient

import archiwista.server
from archiwista.auth import LOCAL_OWNER
from archiwista.config import (
    AppSettings,
    ConfigStore,
    DemoSettings,
    SettingsValidationError,
    parse_settings,
)
from archiwista.demo.shown import SHOWN, shown_part
from archiwista.doctor import run_doctor
from archiwista.index.demo import DemoSetError, build_demo_index
from archiwista.previews.cache import PreviewCache
from archiwista.previews.pool import RenderBudget, RenderPool
from archiwista.security import CSRF_HEADER, SESSION_COOKIE, issue_one_time_token
from tests.fixtures.demo_site import (
    HIDDEN,
    OTHER_PROJECT,
    PROJECT,
    SET,
    STORE,
    DemoFiles,
    demo_client,
    demo_files,
    normal_app,
)
from tests.fixtures.demo_site import (
    SHOWN as SHOWN_SHEETS,
)
from tests.fixtures.layer_store import SHEET_NE
from tests.fixtures.local_server import serving

ROOT = Path(__file__).resolve().parents[2]
ANYWHERE = "bbox=-180,-85,180,85"
# The routes of the normal mode the demo refuses, with their methods: writes, jobs,
# downloads, accounts, the log, own data, stations, the API's own documents.
REFUSED = """
/api/admin/feedback GET
/api/admin/feedback/{feedback_id} DELETE PATCH
/api/docs GET HEAD
/api/feedback POST
/api/projects/{project}/files/{file_id}/snapshots/{label}/tiles/{z}/{x}/{y}.png GET
/api/projects/{project}/files/{file_id}/tiles/{z}/{x}/{y}.png GET
/api/v1/areas POST
/api/v1/availability GET POST
/api/v1/commands GET
/api/v1/commands/area POST
/api/v1/commands/format POST
/api/v1/commands/parse POST
/api/v1/commands/validate POST
/api/v1/compare GET
/api/v1/directory GET
/api/v1/docs GET HEAD
/api/v1/docs/ GET HEAD
/api/v1/docs/nogat-api-docs.css GET HEAD
/api/v1/docs/nogat-api-docs.js GET HEAD
/api/v1/groups GET POST
/api/v1/groups/{group_id} DELETE
/api/v1/groups/{group_id}/members PUT
/api/v1/jobs GET POST
/api/v1/jobs/{job_id} GET
/api/v1/jobs/{job_id}/cancel POST
/api/v1/jobs/{job_id}/events GET
/api/v1/jobs/{job_id}/log GET
/api/v1/jobs/{job_id}/plan GET
/api/v1/jobs/{job_id}/retry POST
/api/v1/local-coverage GET
/api/v1/log GET
/api/v1/log/export GET
/api/v1/map/sheets GET
/api/v1/map/stations GET
/api/v1/openapi.json GET HEAD
/api/v1/preferences GET PUT
/api/v1/previews/warm POST
/api/v1/projects POST
/api/v1/projects/{project} DELETE PATCH
/api/v1/projects/{project}/access GET PUT
/api/v1/projects/{project}/activity GET
/api/v1/projects/{project}/area PUT
/api/v1/projects/{project}/data-dir PUT
/api/v1/projects/{project}/exports GET POST
/api/v1/projects/{project}/exports/{name}/zip GET
/api/v1/projects/{project}/files GET
/api/v1/projects/{project}/files/{file_id} GET
/api/v1/projects/{project}/files/{file_id}/features GET
/api/v1/projects/{project}/files/{file_id}/file GET HEAD
/api/v1/projects/{project}/files/{file_id}/layers GET
/api/v1/projects/{project}/files/{file_id}/members GET
/api/v1/projects/{project}/files/{file_id}/preview GET POST
/api/v1/projects/{project}/files/{file_id}/preview.png GET
/api/v1/projects/{project}/files/{file_id}/snapshot-plan GET
/api/v1/projects/{project}/files/{file_id}/snapshots POST
/api/v1/projects/{project}/files/{file_id}/snapshots/{label}/features GET
/api/v1/projects/{project}/files/{file_id}/snapshots/{label}/file GET HEAD
/api/v1/projects/{project}/files/{file_id}/snapshots/{label}/members GET
/api/v1/projects/{project}/files/{file_id}/snapshots/{label}/preview GET POST
/api/v1/projects/{project}/files/{file_id}/snapshots/{label}/preview.png GET
/api/v1/projects/{project}/groups POST
/api/v1/projects/{project}/groups/{group} DELETE
/api/v1/projects/{project}/groups/{group}/calls/{call} DELETE
/api/v1/projects/{project}/groups/{group}/close POST
/api/v1/projects/{project}/groups/{group}/pins POST
/api/v1/projects/{project}/groups/{group}/reopen POST
/api/v1/projects/{project}/groups/{group}/unpin POST
/api/v1/projects/{project}/jobs POST
/api/v1/projects/{project}/migration POST
/api/v1/projects/{project}/scan POST
/api/v1/projects/{project}/stores/{producer} PUT
/api/v1/requests/{parent_request:path} GET
/api/v1/schedule GET POST
/api/v1/schedule/when POST
/api/v1/schedule/{entry} DELETE GET PUT
/api/v1/schedule/{entry}/check POST
/api/v1/schedule/{entry}/run POST
/api/v1/server GET HEAD
/api/v1/session DELETE POST
/api/v1/session/login POST
/api/v1/session/password PUT
/api/v1/session/proxy POST
/api/v1/session/tokens POST
/api/v1/sessions GET
/api/v1/sessions/{label} DELETE
/api/v1/settings PUT
/api/v1/sources GET
/api/v1/stations GET
/api/v1/stations/compare GET
/api/v1/stations/datasets GET
/api/v1/stations/timeline GET
/api/v1/stations/{code} GET
/api/v1/stations/{code}/coverage GET
/api/v1/stations/{code}/handoff GET
/api/v1/stations/{code}/series GET
/api/v1/stores GET
/api/v1/stores/{store} GET
/api/v1/stores/{store}/footprints POST
/api/v1/stores/{store}/link-check POST
/api/v1/stores/{store}/scan POST
/api/v1/stores/{store}/versions/{version:path}/command GET
/api/v1/stores/{store}/versions/{version:path}/file GET HEAD
/api/v1/stores/{store}/versions/{version:path}/members GET
/api/v1/stores/{store}/versions/{version:path}/preview POST
/api/v1/stores/{store}/versions/{version:path}/sidecar GET
/api/v1/users GET POST
/api/v1/users/{user_id} DELETE PATCH
/api/v1/users/{user_id}/password POST
/api/v1/users/{user_id}/sessions DELETE
"""


def refused_requests() -> list[tuple[str, str]]:
    """Return the method and path template of each refused route."""
    lines = [line.split() for line in REFUSED.split("\n") if line]
    return [(method, path) for path, *methods in lines for method in methods]


@pytest.fixture(scope="module")
def files(tmp_path_factory: pytest.TempPathFactory) -> DemoFiles:
    """Return the owner's files, scanned once; the tests only read them."""
    return demo_files(tmp_path_factory.mktemp("demo"))


@pytest.fixture(scope="module")
def pool(files: DemoFiles) -> Iterator[RenderPool]:
    """Yield the render pool of the demo, with room for the tests' renders."""
    with (
        PreviewCache(files.paths.previews_dir, limit_bytes=1024**3) as cache,
        RenderPool(workers=1, cache=cache, work_dir=files.paths.work_dir) as pool,
    ):
        yield pool


@pytest.fixture(scope="module")
def demo(files: DemoFiles, pool: RenderPool) -> Iterator[TestClient]:
    """Yield a visitor of the demo: a client without cookie, token or header."""
    with demo_client(files, previews=pool) as client:
        yield client


def normal_routes(files: DemoFiles) -> set[tuple[str, str]]:
    """Return every route of the normal application, by method and path."""
    spec = spec_from_file_location(
        "nogat_interface", ROOT / "scripts" / "nogat_interface.py"
    )
    assert spec is not None and spec.loader is not None
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    [app] = module.read_routes({"app": normal_app(files)}, "archiwista")["apps"]
    return {
        (method, route["path"])
        for route in app["routes"]
        for method in route.get("methods") or ["GET"]  # a mount: static files
    }


def version_of(files: DemoFiles, sheet: str, campaign: str) -> str:
    """Return the path of a sheet's version in the store."""
    return files.store.version(sheet, campaign).path


def filled(files: DemoFiles, path: str, version: str) -> str:
    """Return an address of a path template with values of the owner's files."""
    values = {
        "store": STORE,
        "version:path": version,
        "slot:path": version,
        "project": PROJECT,
        "group": SET,
        "user_id": "admin",
        "z": "10",
        "x": "577",
        "y": "336",
    }
    return re.sub(r"\{([^}]+)\}", lambda m: values.get(m[1], "x"), path)


def assert_refused(response: httpx.Response, files: DemoFiles) -> None:
    """Check a refusal in the demo's own words."""
    assert response.status_code in (400, 403, 404), response.text
    body = response.json()
    assert "emo" in body["detail"]
    assert not [text for text in files.secrets if text in body["detail"]]


def test_every_route_is_decided(files: DemoFiles) -> None:
    """A route of the normal mode is on the demo's list or on the refused one."""
    shown = {
        (method, path)
        for method, path in normal_routes(files)
        if path in SHOWN and (method == "GET" or SHOWN[path].page)
    }
    refused = refused_requests()

    assert not shown & set(refused)
    undecided = normal_routes(files) - shown - set(refused)
    assert not undecided, f"decide in SHOWN or REFUSED: {sorted(undecided)}"
    assert set(refused) <= normal_routes(files), "REFUSED names a route that is gone"
    assert set(SHOWN) == {path for _, path in shown}


@pytest.mark.parametrize(("method", "path"), refused_requests())
def test_refused_route_answers_nothing(
    demo: TestClient, files: DemoFiles, method: str, path: str
) -> None:
    """No write, download, account, job or log route answers a visitor."""
    version = version_of(files, *SHOWN_SHEETS[0])

    response = demo.request(method, filled(files, path, version), json=None)

    if method == "HEAD":
        assert response.status_code in (403, 404)
    else:
        assert_refused(response, files)


@pytest.mark.parametrize("method", ["POST", "PUT", "PATCH", "DELETE", "OPTIONS"])
def test_shown_routes_take_reads_only(
    demo: TestClient, files: DemoFiles, method: str
) -> None:
    """A write to an address the demo shows is refused before a route sees it."""
    version = version_of(files, *SHOWN_SHEETS[0])
    for path in SHOWN:
        response = demo.request(method, filled(files, path, version), json={})
        assert response.status_code == 403, path
        assert response.json()["details"]["reason"] == "demo_read_only"


def test_a_session_of_the_normal_mode_opens_nothing(
    demo: TestClient, files: DemoFiles
) -> None:
    """A one-time token of the same computer and a cookie change nothing."""
    issued = issue_one_time_token(
        files.paths.index_file, "startup", minted_by=LOCAL_OWNER
    )

    exchanged = demo.post("/api/v1/session", json={"token": issued.token})
    listed = demo.get(
        "/api/v1/users",
        headers={"cookie": f"{SESSION_COOKIE}=x", CSRF_HEADER: "x"},
    )

    assert_refused(exchanged, files)
    assert_refused(listed, files)


def test_the_answers_hold_the_set_and_nothing_of_its_owner(
    demo: TestClient, files: DemoFiles
) -> None:
    """Every answer a page of the demo reads: the set's versions, no secret."""
    area = demo.get("/api/v1/projects").json()["items"][0]["area"]["area_id"]
    layers = f"store={STORE}&product=nmt&area_id={area}"
    addresses = [
        "/",
        "/health",
        "/api/v1/session",
        "/api/v1/session/methods",
        "/api/v1/health",
        "/api/v1/settings",
        "/api/v1/products",
        "/api/v1/slots?versions=all",
        f"/api/v1/map/footprints?versions=all&{ANYWHERE}",
        f"/api/v1/local-layers?{layers}",
        "/api/v1/projects",
        f"/api/v1/projects/{PROJECT}",
        f"/api/v1/projects/{PROJECT}/groups/{SET}/pins",
        f"/api/v1/areas/{area}",
    ]
    slots = demo.get("/api/v1/slots?versions=all").json()["items"]
    for item in slots:
        version = f"/api/v1/stores/{STORE}/versions/{item['version']['path']}"
        addresses += [
            f"/api/v1/stores/{STORE}/slots/{item['slot']}",
            version,
            f"{version}/preview",
        ]

    for address in addresses:
        response = demo.get(address, headers={"accept-language": "pl"})
        assert response.status_code == 200, (address, response.text)
        sent = response.text + str(response.headers)
        found = [text for text in files.secrets if text in sent]
        assert not found, (address, found)
        assert "set-cookie" not in response.headers

    pinned = {version_of(files, *sheet) for sheet in SHOWN_SHEETS}
    assert {item["version"]["path"] for item in slots} == pinned
    card = demo.get(f"/api/v1/projects/{PROJECT}").json()
    assert [group["name"] for group in card["groups"]] == [SET]
    assert {pin["version"] for pin in card["groups"][0]["pins"]} == pinned
    assert (card["description"], card["path"]) == (None, None)


@pytest.mark.parametrize("route", ["", "/preview", "/preview.png", "/features"])
def test_what_the_set_does_not_pin_does_not_exist(
    demo: TestClient, files: DemoFiles, route: str
) -> None:
    """A version of the store beside the set is answered as one that is not there."""
    hidden = version_of(files, *HIDDEN)
    query = f"?{ANYWHERE}&zoom=10" if route == "/features" else ""

    response = demo.get(f"/api/v1/stores/{STORE}/versions/{hidden}{route}{query}")

    assert response.status_code == 404
    assert_refused(response, files)


@pytest.mark.parametrize(
    "address",
    [
        f"/api/v1/projects/{OTHER_PROJECT}",
        f"/api/v1/slots?project={OTHER_PROJECT}",
        "/api/v1/slots?q=83501",
        "/api/v1/slots?q=tajny",
    ],
)
def test_a_search_finds_nothing_beside_the_set(demo: TestClient, address: str) -> None:
    """Another project is unknown, and the search holds words of the set only."""
    response = demo.get(address)

    assert response.status_code == 404 or response.json()["items"] == []


@pytest.mark.parametrize(
    "address",
    [
        "/api/v1/slots?bbox=1,1,2,2&bbox_crs=EPSG:2180",
        "/api/v1/slots?store=nieznany",
        "/api/v1/slots?limit=100000",
        "{version}/preview.png?bbox=1,1,2,2&bbox_crs=EPSG:2180",
        "{version}/preview.png?size=77",
    ],
)
def test_a_query_beyond_the_list_is_refused(
    demo: TestClient, files: DemoFiles, address: str
) -> None:
    """An unlisted parameter or value is refused in the demo's words."""
    version = version_of(files, *SHOWN_SHEETS[0])

    response = demo.get(
        address.format(version=f"/api/v1/stores/{STORE}/versions/{version}")
    )

    assert response.status_code == 400
    assert_refused(response, files)


def test_the_fields_of_the_list_are_the_api_s_own(files: DemoFiles) -> None:
    """Every listed field exists, and no model is shown whole."""
    document = normal_app(files).openapi()
    models = document["components"]["schemas"]

    def branches(schema: dict[str, Any]) -> list[dict[str, Any]]:
        """Return the objects a schema stands for: through a list, null or a union."""
        if "$ref" in schema:
            return branches(models[schema["$ref"].rsplit("/", 1)[1]])
        if "anyOf" in schema:
            return [found for item in schema["anyOf"] for found in branches(item)]
        if schema.get("type") == "array":
            return branches(schema.get("items", {}))
        return [schema] if schema.get("properties") else []

    def check(fields: Any, schema: dict[str, Any], where: str) -> None:
        found = branches(schema)
        known: dict[str, Any] = {}
        for part in found:
            known.update(part["properties"])
        assert set(fields) <= set(known), where
        for name, part in fields.items():
            if part is None:
                assert not branches(known[name]), f"{where}.{name} is a model"
            else:
                check(part, known[name], f"{where}.{name}")

    checked = 0
    for path, route in SHOWN.items():
        if route.fields is None or route.own:
            continue
        name = re.sub(r":path\}", "}", path.removeprefix("/api/v1"))
        answer = document["paths"][name]["get"]["responses"]["200"]
        check(route.fields, answer["content"]["application/json"]["schema"], name)
        checked += 1
    assert checked > 10


def test_shown_part_empties_what_is_not_listed() -> None:
    """A field added later is answered empty, in the shape the page knows."""
    value = {"a": 1, "new": "secret", "list": ["secret"], "b": [{"c": 1, "d": {}}]}

    assert shown_part(value, {"a": None, "b": {"c": None}}) == {
        "a": 1,
        "new": None,
        "list": [],
        "b": [{"c": 1, "d": None}],
    }


def test_a_missing_preview_gives_no_advice_a_visitor_cannot_follow() -> None:
    """``fix`` names the buttons and settings of the full application."""
    route = SHOWN["/api/v1/stores/{store}/versions/{version:path}/preview"]
    assert route.fields is not None
    reason = {"code": "too_large", "message": "Za duży.", "fix": "Użyj „Zbuduj”."}

    shown = shown_part({"reason": reason}, route.fields)

    assert shown == {"reason": {**reason, "fix": None}}


def test_the_layers_of_the_area_read_no_store(files: DemoFiles) -> None:
    """The map's layers come from the demo's index: no rescan and no write."""
    with demo_client(files) as client:
        index: Path = client.app.state.index_path  # type: ignore[attr-defined]
        before = index.read_bytes()
        area = client.get("/api/v1/projects").json()["items"][0]["area"]["area_id"]
        with mock.patch("archiwista.api.areas.refresh_view") as rescanned:
            answer = client.get(
                f"/api/v1/local-layers?store={STORE}&product=nmt&area_id={area}"
            )

        found = [layer["versions_count"] for layer in answer.json()["layers"]]
        assert sum(found) == len(SHOWN_SHEETS)
        rescanned.assert_not_called()
        assert index.read_bytes() == before


def test_images_past_the_budget_wait(files: DemoFiles, tmp_path: Path) -> None:
    """A visitor cannot make the server render without a bound; the cache answers."""
    version = version_of(files, *SHOWN_SHEETS[0])
    image = f"/api/v1/stores/{STORE}/versions/{version}/preview.png"
    with (
        PreviewCache(tmp_path / "previews", limit_bytes=1024**3) as cache,
        RenderPool(
            workers=1,
            cache=cache,
            work_dir=files.paths.work_dir,
            budget=RenderBudget(2, 600.0),  # the file's probe and one image
        ) as pool,
        demo_client(files, previews=pool) as client,
    ):
        first = client.get(f"{image}?size=128")
        second = client.get(f"{image}?size=256")
        again = client.get(f"{image}?size=128")

    assert (first.status_code, again.status_code) == (200, 200)
    assert second.status_code == 429
    assert 0 < int(second.headers["retry-after"]) <= 600
    assert "demo" in second.json()["detail"]


def test_a_render_budget_frees_after_its_window() -> None:
    """The oldest render stops counting once the window has passed."""
    budget = RenderBudget(2, 10.0)

    assert [budget.take(0.0), budget.take(4.0)] == [None, None]
    assert budget.take(5.0) == 5.0
    assert budget.take(10.0) is None
    assert budget.take(11.0) == 3.0


def test_serve_starts_no_job_schedule_or_token(files: DemoFiles) -> None:
    """``archiwista serve`` in demo mode runs neither scheduler nor jobs."""
    names = ("JobSupervisor", "ScanScheduler", "DownloadScheduler", "ScheduleAlerts")
    state = files.paths.state_file
    with (
        mock.patch.multiple(
            archiwista.server,
            **{name: mock.Mock(side_effect=AssertionError(name)) for name in names},
        ),
        serving(files.paths, registry=files.registry, terminal=True) as (server, out),
    ):
        written = state.read_bytes()
        base = f"http://127.0.0.1:{server.port}"
        page = httpx.get(f"{base}/")
        visit = httpx.get(f"{base}/api/v1/session").json()
        refused = httpx.post(f"{base}/api/v1/jobs", json={})
        foreign = httpx.get(f"{base}/", headers={"host": "example.org"})

        assert server.launch is None
        assert state.read_bytes() == written

    assert page.status_code == 200
    assert (visit["demo"]["project"], visit["demo"]["set"]) == (PROJECT, SET)
    assert (refused.status_code, foreign.status_code) == (403, 403)
    assert "token" not in out
    assert SET in out


@pytest.mark.parametrize(
    ("project", "name", "reason"),
    [
        ("nieznany", SET, "demo_project_unknown"),
        (PROJECT, "nieznany", "demo_set_unknown"),
    ],
)
def test_a_set_the_index_lacks_refuses_to_start(
    files: DemoFiles, tmp_path: Path, project: str, name: str, reason: str
) -> None:
    """A wrong setting stops the start instead of showing something else."""
    with pytest.raises(DemoSetError) as raised:
        build_demo_index(
            files.paths.index_file, tmp_path / "demo.sqlite", project=project, name=name
        )

    assert raised.value.details["reason"] == reason


def test_an_open_set_refuses_to_start(files: DemoFiles, tmp_path: Path) -> None:
    """A set in the making is not published."""
    index = tmp_path / "index.sqlite"
    shutil.copy(files.paths.index_file, index)
    with closing(sqlite3.connect(index, isolation_level=None)) as connection:
        connection.execute("UPDATE pin_groups SET state = 'open'")

    with pytest.raises(DemoSetError) as raised:
        build_demo_index(index, tmp_path / "demo.sqlite", project=PROJECT, name=SET)

    assert raised.value.details["reason"] == "demo_set_open"


def test_the_current_version_is_the_pinned_one(demo: TestClient) -> None:
    """A slot shows the set's version, whatever the owner's store has as current."""
    [slot] = [
        item
        for item in demo.get("/api/v1/slots").json()["items"]
        if item["unit"] == SHEET_NE
    ]

    assert slot["version"]["is_current"] is True
    assert "82710" in slot["version"]["path"]


@pytest.mark.parametrize("missing", ["project", "set", "notice"])
def test_demo_settings_name_what_the_demo_shows(missing: str) -> None:
    """The mode does not turn on without what it shows."""
    table = {
        "enabled": True,
        "project": PROJECT,
        "set": SET,
        "notice": "/srv/demo/notice.md",
    }
    del table[missing]

    with pytest.raises(SettingsValidationError) as raised:
        parse_settings({"demo": table})

    assert [problem.field for problem in raised.value.problems] == [f"demo.{missing}"]


def test_demo_settings_survive_a_save(tmp_path: Path) -> None:
    """The table ``[demo]`` reads back as it was written, beside ``[team]``."""
    store = ConfigStore(tmp_path / "config.toml")
    demo = DemoSettings(
        enabled=True, project="a", set='b "c"', notice=Path("/srv/notice.md")
    )
    settings = AppSettings(demo=demo)

    store.save(settings)

    assert store.load() == settings


def test_doctor_names_the_demo_and_asks_for_no_administrator(files: DemoFiles) -> None:
    """``archiwista doctor`` says what anyone sees."""
    checks = run_doctor(files.paths, files.registry).checks

    [named, notice] = [check for check in checks if "Demo mode" in check.message]
    assert (notice.level, str(files.notice) in notice.message) == ("ok", True)
    assert SET in named.message and named.level == "ok"

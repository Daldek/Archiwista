"""A set of a large basin through ``archiwista serve`` and its card in Chromium.

Run explicitly; the store is generated under the test's directory::

    .venv/bin/python -m pytest -m perf tests/perf/test_large_set_perf.py --no-cov -s

``ARCHIWISTA_PERF_SHEETS`` sets the number of sheets (default 60 000, the limit of a
set; the NMT of the Odra at 5 m is 24 587). No request of a person may take
``REQUEST_S``: what takes longer (a verification, an export) is a job. The page of the
card may not stop for ``STOP_MS`` at once, on a desk and on a phone.
"""

import os
import time
from pathlib import Path
from typing import Any

import pytest
from playwright.sync_api import expect, sync_playwright

from archiwista.config import AppSettings, StoreConfig
from tests.fixtures.large_set import make_sheet_store
from tests.fixtures.perf_server import (
    ServerProcess,
    load,
    memory_status,
    refuse_coverage,
    serve_process,
)

pytestmark = pytest.mark.perf

SHEETS = int(os.environ.get("ARCHIWISTA_PERF_SHEETS", "60000"))
REQUEST_S = 10.0
STOP_MS = 500.0
JOB_S = 1800.0
STORE = "large"
VIEWPORTS = ((1366, 768), (393, 745))
_STOPS = """() => {
  window.stops = [];
  new PerformanceObserver((list) => {
    for (const entry of list.getEntries()) window.stops.push(entry.duration);
  }).observe({ type: "longtask", buffered: true });
}"""


def _timed(
    server: ServerProcess, method: str, path: str, body: Any = None
) -> dict[str, Any]:
    started = time.perf_counter()
    answer = server.client.request(method, f"/api/v1{path}", json=body)
    seconds = time.perf_counter() - started
    print(f"{method} {path[:70]}: {seconds:.2f} s, {len(answer.content) / 1e6:.2f} MB")
    assert answer.status_code < 300, answer.text
    assert seconds < REQUEST_S, (path, seconds)
    found: dict[str, Any] = answer.json()
    return found


def _open_card(server: ServerProcess, project: str) -> None:
    """Open the card, list more pins and search; print and check the longest stop."""
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        for width, height in VIEWPORTS:
            token = server.post("/session/tokens", None)["token"]
            page = browser.new_context(
                viewport={"width": width, "height": height}, locale="pl-PL"
            ).new_page()
            page.add_init_script(f"({_STOPS})()")
            page.goto(f"{server.base}/#token={token}")
            page.get_by_role("navigation", name="Widoki").wait_for()
            started = time.perf_counter()
            page.goto(f"{server.base}/?view=projects&project={project}")
            rows = page.locator(".pc-pin")
            rows.first.wait_for()
            opened = time.perf_counter() - started
            page.get_by_role("button", name="Pokaż więcej").click()
            rows.nth(300).wait_for()
            page.get_by_role("searchbox", name="Szukaj wersji w zestawie NMT").fill(
                "N-33-1-A-a-1-1"
            )
            expect(rows).to_have_count(1)
            expect(rows).to_contain_text("N-33-1-A-a-1-1")  # the sheet, not its date
            stops: list[float] = page.evaluate("window.stops")
            longest = max(stops, default=0.0)
            print(f"card at {width} px: {opened:.2f} s, longest stop {longest:.0f} ms")
            assert longest < STOP_MS
        browser.close()


def test_a_large_set_is_pinned_closed_shown_and_exported(tmp_path: Path) -> None:
    """Every request under ``REQUEST_S``, the card without a stop, the rest as jobs."""
    refuse_coverage()
    root = make_sheet_store(tmp_path / "store", SHEETS)
    projects = tmp_path / "store" / "projects"
    store = StoreConfig(id=STORE, name="Duży", kartograf=root, kind="local")
    settings = AppSettings(offline=True, stores=(store,), project_dirs=(projects,))
    with serve_process(tmp_path / "work", settings) as server:
        while server.get("/health")["stores"][0]["state"]["indexed_at"] is None:
            time.sleep(1.0)
        print(f"{SHEETS} sheets, load {load()}")
        made = server.post("/projects", {"path": str(projects / "odra")})
        project = f"/projects/{made['project']}"
        query = {"store": STORE, "product": "nmt"}
        pinned = _timed(
            server,
            "POST",
            f"{project}/groups?pins=0",
            {"name": "NMT", "from": "catalog", "query": query, "open": True},
        )
        assert pinned["pinned"] == SHEETS
        for path in (
            f"{project}?pins=200",
            f"{project}/groups/NMT/pins?q=A-a-1-1",
            "/projects",
            f"/slots?versions=pinned&project={made['project']}",
        ):
            _timed(server, "GET", path)
        _timed(server, "PATCH", f"{project}?pins=0", {"description": "Dorzecze"})
        _timed(server, "POST", f"{project}/groups/NMT/close?pins=0")
        _open_card(server, made["project"])
        for body in ({"kind": "verify"}, {"kind": "export", "name": "odra"}):
            started = time.perf_counter()
            job = _timed(server, "POST", f"{project}/jobs", body)
            ended = server.wait(job["id"], JOB_S)
            print(f"{body['kind']}: {time.perf_counter() - started:.1f} s")
            assert ended["state"] == "succeeded", ended["error"]
        _open_card(server, made["project"])
        _timed(server, "GET", "/jobs?brief=true")
        _timed(server, "GET", f"{project}/exports")
        _timed(server, "POST", f"{project}/groups/NMT/reopen?pins=0")
        _timed(server, "DELETE", f"{project}/groups/NMT?pins=0")
        print(f"memory of the server: {memory_status(server.process.pid)}")

"""The texts that name a project's folders name its own, in Chromium and Firefox.

A project created through the API is in the English names of 0.5.1
(``layout: "en"``): „Usuń projekt…” says its area files in ``areas/``, its
exports in ``exports/`` and its own data in ``data/`` with ``.versions/``,
„Eksport” writes into ``exports/<nazwa>/`` and „Dane własne” names the
default folder ``data/``. A project whose file is written by hand without
``layout`` is in the names of 0.5.0 (A-ADR-049, Nogat plan
``2026-12-02-english-identifiers`` E15): the same texts say ``obszary/``,
``eksport/``, ``dane/`` and ``.wersje/``.
"""

import json
import re
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

from playwright.sync_api import Page, expect

from archiwista.config import AppSettings, StoreConfig
from archiwista.projects import PROJECT_FILE
from tests.fixtures.browser import Served, Tab
from tests.fixtures.make_store import make_store

Serve = Callable[..., Served]

INDEX_TIMEOUT_S = 60.0
API = """async ([method, path, body]) => {
  const headers = { "X-Archiwista-CSRF": sessionStorage.getItem("archiwista_csrf") };
  if (body !== null) headers["Content-Type"] = "application/json";
  const answer = await fetch(`/api/v1${path}`, { method, headers, body });
  return { status: answer.status, body: await answer.json() };
}"""
# A project file of Archiwista 0.5.0: no member ``layout``.
POLISH_PROJECT = {
    "schema": "archiwista-project/1",
    "name": "Stary",
    "description": "Projekt w nazwach 0.5.0",
    "created_at": "2026-11-30T10:00:00Z",
    "created_by": "local",
    "stores": [],
    "groups": [],
}


def call(page: Page, method: str, path: str, body: dict[str, Any] | None = None) -> Any:
    """Return the JSON answer of an API request made with the page's session."""
    data = None if body is None else json.dumps(body)
    answer: dict[str, Any] = page.evaluate(API, [method, path, data])
    assert answer["status"] in (200, 201), answer
    return answer["body"]


def open_session(page: Page, served: Served) -> None:
    """Start a session and wait until the store is scanned."""
    page.goto(served.token_url())
    expect(page.get_by_role("navigation", name="Widoki")).to_be_visible()
    deadline = time.monotonic() + INDEX_TIMEOUT_S
    while not all(
        item["state"]["last_scan"] is not None and item["state"]["running_job"] is None
        for item in call(page, "GET", "/health")["stores"]
    ):
        assert time.monotonic() < deadline, "the store was not scanned in time"
        page.wait_for_timeout(200)


def assert_folders(
    page: Page, served: Served, project: str, folders: tuple[str, str, str, str]
) -> None:
    """Open a project's card: its dialog and texts name ``folders``.

    ``folders`` are its area, export, data and snapshot folders; the other
    layout's area folder appears nowhere in the dialog.
    """
    areas, exports, data, snapshots = folders
    page.goto(f"{served.base}/?view=projects&project={project}")
    panel = page.get_by_role("complementary", name="Projekt")
    expect(panel.locator(".own-group .own-folder")).to_contain_text(
        f"domyślny folder {data}/ projektu"
    )
    expect(panel).to_contain_text(f"do folderu {exports}/<nazwa>/ projektu")
    panel.get_by_role("group", name="Działania projektu").get_by_role(
        "button", name="Usuń projekt…"
    ).click()
    dialog = page.get_by_role("dialog", name=re.compile(r"^Usuń projekt „"))
    expect(dialog).to_contain_text(f"pliki obszarów w katalogu {areas}/,")
    expect(dialog).to_contain_text(f"eksporty w katalogu {exports}/.")
    expect(dialog).to_contain_text(
        f"dane własne w katalogu {data}/ i ich wersje w {snapshots}/,"
    )
    other = "obszary" if areas == "areas" else "areas"
    expect(dialog).not_to_contain_text(f"{other}/")
    dialog.get_by_role("button", name="Anuluj").click()
    expect(dialog).to_be_hidden()


def test_the_delete_dialog_and_the_data_folder_name_the_projects_own_folders(
    serve: Serve, engine_tab: Tab, tmp_path: Path
) -> None:
    """An API project names areas/, exports/, data/; one of 0.5.0 obszary/ and so on."""
    # Arrange: a store with its project directory and a project of 0.5.0.
    tab = engine_tab
    store = make_store(tmp_path / "store", slots=24, seed=7)
    old_dir = store.projects_dir / "stary"
    old_dir.mkdir()
    (old_dir / PROJECT_FILE).write_text(json.dumps(POLISH_PROJECT), encoding="utf-8")
    served = serve(
        AppSettings(
            offline=True,
            stores=(
                StoreConfig(
                    id="zespol", name="Zespół", kartograf=store.root, kind="local"
                ),
            ),
            project_dirs=(store.projects_dir,),
        )
    )
    page = tab.page
    open_session(page, served)
    new = call(page, "POST", "/projects", {"path": str(store.projects_dir / "nowy")})
    old = next(
        item
        for item in call(page, "GET", "/projects")["items"]
        if item["name"] == POLISH_PROJECT["name"]
    )
    assert (new["layout"], old["layout"]) == ("en", "pl")
    tab.settle()

    # Act / Assert: the new project names the English folders…
    assert_folders(
        page, served, new["project"], ("areas", "exports", "data", ".versions")
    )
    tab.settle()

    # …the project of 0.5.0 its own Polish ones.
    assert_folders(
        page, served, old["project"], ("obszary", "eksport", "dane", ".wersje")
    )
    tab.assert_clean()

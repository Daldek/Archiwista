"""The shell in Chromium on a real server.

A session from the one-time token of the address, the instruction without a
session, the menu „Aplikacje” of the GUIs ``nogat.toml`` names (Nogat's kit,
A-ADR-054), the first-run wizard and the default store of ``nogat.toml`` it
shows read-only (ADR-066), offline mode with MapLibre's worker and the
packaged glyphs under the CSP, every ES module loading without errors (the
syntax check without Node.js), in Chromium and Firefox an interface
upgraded on the same address reaching the next visit, view modules included,
a module the browser could not fetch: the page loads once more, and when
that load fails too it says so with a button loading it again, and in both
the loads Firefox stops on a page being left raising no error of the page.
"""

import os
import re
import shutil
import time
from collections.abc import Callable
from pathlib import Path
from urllib.parse import parse_qsl, urlsplit

import pytest
from playwright.sync_api import Browser, Page, Route, expect

import archiwista.web
from archiwista.config import AppSettings, ConfigStore, StoreConfig
from tests.fixtures.browser import Served, Tab
from tests.fixtures.local_server import local_paths, serving
from tests.fixtures.make_store import make_store

WEB_DIR = Path(archiwista.web.__file__).resolve().parent
# The map view's panel, a module the view imports once the page has loaded.
PANEL_MODULE = "src/map/panel.js"
# A file this old stays fresh by heuristic for a tenth of its age (three
# days): a browser would reuse it without asking, were it not ``no-cache``.
MONTH_S = 30 * 24 * 3600
GLYPHS = "/static/vendor/glyphs/noto-sans-regular/"
# A map like a map view's: a polygon and a label whose letters need three
# glyph ranges (Latin-1, Latin Extended-A for „Ł” and „ź”, punctuation „–”).
DRAW_MAP = """
async () => {
  const { GLYPHS, GLYPH_FONT, loadMapLibre } = await import("/static/src/maplibre.js");
  const maplibre = await loadMapLibre();
  const box = document.createElement("div");
  box.style.cssText = "position:fixed;left:0;top:0;width:480px;height:320px";
  document.body.append(box);
  const map = new maplibre.Map({
    container: box,
    attributionControl: false,
    center: [19.95, 50.05],
    zoom: 10,
    style: {
      version: 8,
      glyphs: GLYPHS,
      sources: {
        area: {
          type: "geojson",
          data: {
            type: "Feature",
            properties: { name: "Łódź – N-34-130" },
            geometry: {
              type: "Polygon",
              coordinates: [
                [[19.9, 50.0], [20.0, 50.0], [20.0, 50.1], [19.9, 50.1], [19.9, 50.0]],
              ],
            },
          },
        },
      },
      layers: [
        { id: "background", type: "background", paint: { "background-color": "#eee" } },
        { id: "fill", type: "fill", source: "area", paint: { "fill-color": "#46e" } },
        {
          id: "label",
          type: "symbol",
          source: "area",
          layout: { "text-field": ["get", "name"], "text-font": [GLYPH_FONT] },
        },
      ],
    },
  });
  await new Promise((resolve, reject) => {
    map.once("idle", resolve);
    map.once("error", (event) => reject(event.error));
  });
  const labels = map.queryRenderedFeatures({ layers: ["label"] }).length;
  map.remove();
  box.remove();
  return { version: maplibre.getVersion(), labels };
}
"""
IMPORT_ALL = """
async (paths) => {
  const results = await Promise.allSettled(
    paths.map((path) => import(`/static/${path}`)),
  );
  return results.flatMap((result, index) =>
    result.status === "rejected" ? [`${paths[index]}: ${result.reason}`] : []);
}
"""
# A module of the interface's start (``labels/index.js`` imports it), which the
# browser fails to fetch as Chromium does when the computer's network changes.
START_MODULE = "**/static/src/labels/common.js"
START_FAILED = "Nie udało się wczytać Archiwisty."
# The stylesheets of parts of the shell shown without waiting for them (the
# downloads, the search, „Zgłoś uwagę”).
SHELL_STYLES = re.compile(r"/static/src/(downloads|search|feedback)\.css$")
# What Firefox does to the loads of a page being left, before ``pagehide``,
# while it still runs the page's handlers (Chromium drops the page without
# running them): once ``window.__stopBodies`` is set, the body of every answer
# rejects with ``AbortError`` when it is read; ``window.__stopped`` counts them.
STOP_BODIES = """
window.__stopBodies = false;
window.__stopped = 0;
const fetchAnswer = window.fetch;
window.fetch = async (...args) => {
  const response = await fetchAnswer(...args);
  if (!window.__stopBodies) return response;
  window.__stopped += 1;
  const body = new ReadableStream({
    start(controller) {
      controller.error(new DOMException("The operation was aborted. ", "AbortError"));
    },
  });
  return new Response(body, { status: response.status, headers: response.headers });
};
"""
# The shell reads the queue's running jobs, the session's downloads and the
# server's health again when the page becomes visible.
SHOW_PAGE = """() => {
  window.__stopBodies = true;
  document.dispatchEvent(new Event("visibilitychange"));
}"""

Serve = Callable[..., Served]


def open_shell(page: Page, url: str) -> None:
    """Open an address and wait for the shell of a started session."""
    page.goto(url)
    expect(page.get_by_role("navigation", name="Widoki")).to_be_visible()


def open_map_view(page: Page, served: Served) -> None:
    """Open the map view with a new session, in one page load."""
    fragment = urlsplit(served.token_url()).fragment
    page.goto(f"{served.base}/?view=map#{fragment}")


def zespol(root: Path) -> StoreConfig:
    """Return the generated store as the ``zespol`` store."""
    return StoreConfig(id="zespol", name="Zespół", kartograf=root, kind="local")


def page_loads(tab: Tab, served: Served) -> int:
    """Return how many times the tab loaded the page at ``/``."""
    return tab.requests.count(f"{served.base}/")


def interface_copy(directory: Path, build: str, modified: float) -> Path:
    """Copy the interface, dated ``modified``; its panel marks the page ``build``."""
    shutil.copytree(WEB_DIR, directory)
    panel = directory / PANEL_MODULE
    mark = f'\ndocument.documentElement.dataset.build = "{build}";\n'
    panel.write_text(panel.read_text("utf-8") + mark, "utf-8")
    for path in directory.rglob("*"):
        os.utime(path, (modified, modified))
    return directory


def test_fragment_token_starts_session_and_is_removed_from_url(
    serve: Serve, tab: Tab, chromium: Browser
) -> None:
    """The token of ``#token=`` becomes a session and leaves the address at once."""
    served = serve()
    url = served.token_url()
    token = url.partition("#token=")[2]

    open_shell(tab.page, url)
    address = tab.page.url
    cookies = {cookie["name"]: cookie for cookie in tab.page.context.cookies()}
    tab.page.reload()
    expect(tab.page.get_by_text("Sesja: właściciel lokalny")).to_be_visible()
    other = chromium.new_context()
    replay = other.new_page()
    replay.goto(url)

    assert token not in address
    assert urlsplit(address).fragment == ""
    assert cookies["archiwista_session"]["httpOnly"] is True
    assert cookies["archiwista_session"]["sameSite"] == "Strict"
    # The CSRF token stays in the tab (sessionStorage), never in a cookie.
    assert "archiwista_csrf" not in cookies
    assert tab.page.evaluate("() => sessionStorage.getItem('archiwista_csrf')")
    expect(replay.get_by_role("heading", name="Wymagana sesja")).to_be_visible()
    expect(
        replay.get_by_text("Token jest nieznany, wygasł albo został już użyty")
    ).to_be_visible()
    other.close()
    tab.assert_clean()


def test_no_session_shows_instruction(serve: Serve, tab: Tab) -> None:
    """Without a session — or once it is gone — the page says how to open one."""
    served = serve()

    tab.page.goto(served.base + "/")
    expect(tab.page.get_by_role("heading", name="Wymagana sesja")).to_be_visible()
    expect(
        tab.page.get_by_text("Ta karta przeglądarki nie ma jeszcze dostępu")
    ).to_be_visible()
    expect(tab.page.get_by_text("Otwórz adres z terminala")).to_be_visible()
    expect(tab.page.get_by_text("archiwista token create", exact=True)).to_be_visible()
    open_shell(tab.page, served.token_url())
    tab.page.context.clear_cookies()
    tab.page.evaluate("document.dispatchEvent(new Event('visibilitychange'))")

    expect(
        tab.page.get_by_text("Sesja wygasła albo serwer został uruchomiony ponownie.")
    ).to_be_visible()
    expect(tab.page.get_by_role("navigation", name="Widoki")).to_have_count(0)
    tab.assert_clean()


def test_the_menu_aplikacje_opens_each_gui_of_nogat_toml_in_its_own_tab(
    serve: Serve, tab: Tab
) -> None:
    """The deployment's GUIs with their marks; Archiwista marked, the others links."""
    # Arrange
    served = serve(
        gui={
            "archiwista": "/",
            "hydrolog": "http://127.0.0.1:8070/",
            "hydrograf": "https://hydrograf.example/",
        }
    )
    open_shell(tab.page, served.token_url())
    # The first run's wizard takes the focus once the settings arrive, which
    # closes an open menu (the kit's rule): open it after that.
    expect(
        tab.page.get_by_role("heading", name="Pierwsze uruchomienie")
    ).to_be_visible()
    menu = tab.page.locator("nogat-app-menu")

    # Act
    menu.get_by_role("button", name="Aplikacje").click()

    # Assert
    listed = menu.get_by_role("list", name="Aplikacje ekosystemu")
    expect(listed.get_by_role("listitem")).to_have_count(3)
    current = listed.locator("[aria-current=page]")
    expect(current).to_contain_text("Archiwista")
    expect(current).to_contain_text("Ta aplikacja")
    links = listed.get_by_role("link")
    expect(links).to_have_count(2)
    expect(links.nth(0)).to_have_attribute("href", "http://127.0.0.1:8070/")
    expect(links.nth(0)).to_have_attribute("target", "nogat-hydrolog")
    expect(links.nth(1)).to_have_attribute("href", "https://hydrograf.example/")
    expect(links.nth(1)).to_have_attribute("target", "nogat-hydrograf")
    tab.page.wait_for_function(
        "() => [...document.querySelectorAll('nogat-app-menu img')]"
        ".every((mark) => mark.complete && mark.naturalWidth > 0)"
    )
    tab.page.keyboard.press("Escape")
    expect(listed).to_be_hidden()
    tab.assert_clean()


def test_without_a_table_gui_in_nogat_toml_there_is_no_menu(
    serve: Serve, tab: Tab
) -> None:
    """No built-in addresses: the menu „Aplikacje” waits for the deployment's."""
    # Arrange
    served = serve()

    # Act
    open_shell(tab.page, served.token_url())

    # Assert
    expect(tab.page.locator("nogat-app-menu")).to_be_hidden()
    expect(tab.page.get_by_role("button", name="Aplikacje")).to_have_count(0)
    tab.assert_clean()


def test_first_run_wizard_saves_settings(
    serve: Serve, tab: Tab, tmp_path: Path
) -> None:
    """The wizard saves a store and project directory; the server then indexes it."""
    store = make_store(tmp_path / "store", slots=24, seed=7)
    served = serve()
    page = tab.page
    open_shell(page, served.token_url())
    expect(page.get_by_role("heading", name="Pierwsze uruchomienie")).to_be_visible()
    expect(
        page.get_by_text("Nie skonfigurowano jeszcze żadnego magazynu")
    ).to_be_visible()

    page.get_by_label("Nazwa", exact=True).fill("Zespół")
    page.get_by_label("Katalog Kartografa").fill(str(tmp_path / "missing"))
    page.get_by_role("button", name="Dalej").click()
    page.get_by_role("button", name="Dodaj katalog").click()
    page.get_by_label("Katalog projektów 1").fill(str(store.projects_dir))
    page.get_by_role("button", name="Dalej").click()
    page.get_by_role("button", name="Dalej").click()
    page.get_by_role("button", name="Zapisz i zindeksuj").click()
    field = page.get_by_label("Katalog Kartografa")
    expect(field).to_have_attribute("aria-invalid", "true")
    expect(
        page.get_by_text("nie istnieje albo udział nie jest podłączony")
    ).to_be_visible()
    refused = served.settings()
    expect(page.get_by_label("Identyfikator")).to_have_value("zespol")
    field.fill(str(store.root))
    page.get_by_role("button", name=re.compile("Zapis$")).click()
    page.get_by_role("button", name="Zapisz i zindeksuj").click()
    expect(page.get_by_text("Zapisano ustawienia.")).to_be_visible()
    expect(page.get_by_text("Magazyn „Zespół” zindeksowany")).to_be_visible(
        timeout=60_000
    )
    saved = served.settings()

    assert refused.stores == ()
    assert saved.stores == (zespol(store.root),)
    assert saved.project_dirs == (store.projects_dir,)
    query = dict(parse_qsl(urlsplit(page.url).query))
    assert query == {"view": "setup", "step": "save", "saved": "1"}
    tab.assert_clean()


def test_wizard_shows_the_default_store_of_nogat_toml_read_only_and_saves_without_it(
    serve: Serve, tab: Tab, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The default store and project directory are shown, never asked for nor sent."""
    # Arrange: Kartograf's own store by its variable, the projects under data_dir.
    default = make_store(tmp_path / "default", slots=24, seed=7)
    added = make_store(tmp_path / "zespol", slots=24, seed=11)
    data_dir = tmp_path / "nogat"
    (data_dir / "projects").mkdir(parents=True)
    nogat = tmp_path / "nogat.toml"
    nogat.write_text(f'[nogat]\ndata_dir = "{data_dir}"\n', encoding="utf-8")
    monkeypatch.setenv("NOGAT_CONFIG", str(nogat))
    monkeypatch.setenv("KARTOGRAF_ROOT", str(default.root))
    served = serve()
    page = tab.page
    open_shell(page, served.token_url())
    page.goto(f"{served.base}/?view=setup")
    steps = page.get_by_role("list", name="Kroki kreatora")
    shown = page.get_by_role("group", name="Magazyn domyślny z pliku nogat.toml")
    projects = page.get_by_role("group", name="Katalogi projektów")

    # Act and assert: the default store read-only, no first store asked for.
    expect(page.get_by_role("heading", name="Ustawienia")).to_be_visible()
    expect(shown.locator("b")).to_have_text("Magazyn domyślny")
    expect(shown.locator("code")).to_have_text("nogat")
    expect(shown).to_contain_text(f"{default.root} (zmienna KARTOGRAF_ROOT)")
    expect(shown.get_by_role("textbox")).to_have_count(0)
    expect(page.get_by_label("Nazwa", exact=True)).to_have_count(0)
    page.get_by_role("button", name="Dalej").click()
    expect(projects).to_contain_text(
        f"{data_dir / 'projects'} ([nogat] data_dir w pliku nogat.toml)"
    )
    expect(projects.get_by_role("textbox")).to_have_count(0)
    expect(projects).not_to_contain_text("Bez katalogów projektów.")

    # Act: a store of the person's own beside it.
    steps.get_by_role("button", name=re.compile("Magazyny$")).click()
    page.get_by_role("button", name="Dodaj magazyn").click()
    page.get_by_label("Nazwa", exact=True).fill("Zespół")
    page.get_by_label("Katalog Kartografa").fill(str(added.root))
    steps.get_by_role("button", name=re.compile("Zapis$")).click()
    summary = page.get_by_role("group", name="Podsumowanie")
    expect(summary).to_contain_text("Magazyn domyślny z pliku nogat.toml")
    expect(summary).to_contain_text(str(default.root))
    expect(summary).to_contain_text(str(data_dir / "projects"))
    expect(summary).to_contain_text("Zespół")
    with page.expect_request(
        lambda request: (
            request.method == "PUT" and request.url.endswith("/api/v1/settings")
        )
    ) as sent:
        page.get_by_role("button", name="Zapisz ustawienia").click()
    expect(page.get_by_text("Zapisano ustawienia.")).to_be_visible()
    for name in ("Magazyn domyślny", "Zespół"):
        expect(page.get_by_text(f"Magazyn „{name}” zindeksowany")).to_be_visible(
            timeout=60_000
        )
    body = sent.value.post_data_json
    assert body is not None
    saved = served.settings()

    # Assert: the body and config.toml hold only the person's own.
    assert [store["id"] for store in body["stores"]] == ["zespol"]
    assert body["project_dirs"] == []
    assert "derived" not in body
    assert saved.stores == (zespol(added.root),)
    assert saved.project_dirs == ()
    assert saved.default_store is True
    tab.assert_clean()


def test_no_csp_violations_offline(serve: Serve, tab: Tab, tmp_path: Path) -> None:
    """Offline, the shell and MapLibre (worker, glyphs) stay within the CSP."""
    store = make_store(tmp_path / "store", slots=24, seed=7)
    served = serve(
        AppSettings(
            offline=True,
            stores=(zespol(store.root),),
            project_dirs=(store.projects_dir,),
        )
    )
    page = tab.page
    open_shell(page, served.token_url())
    document = page.goto(served.base + "/?view=setup")
    expect(page.get_by_role("heading", name="Ustawienia")).to_be_visible()
    for step in ("Projekty", "Zapis", "Tryb pracy"):
        page.get_by_role("button", name=re.compile(f"{step}$")).click()
        expect(page.locator("[aria-current=step]")).to_contain_text(step)
    expect(page.get_by_label("Tryb offline")).to_be_checked()
    page.goto(served.base + "/?view=nieznany")
    expect(page.get_by_text("Nie ma widoku „nieznany”.")).to_be_visible()

    drawn = page.evaluate(DRAW_MAP)

    assert document is not None
    policy = document.headers["content-security-policy"]
    assert "worker-src 'self';" in policy
    assert "http" not in policy
    assert drawn == {"version": "6.14.0", "labels": 1}
    assert {urlsplit(url).path for url in tab.workers} == {
        "/static/vendor/maplibre-gl/maplibre-gl-worker.mjs"
    }
    glyphs = {
        f"{served.base}{GLYPHS}{part}.pbf" for part in ("0-255", "256-511", "8192-8447")
    }
    assert glyphs <= set(tab.requests)
    assert tab.foreign_requests(served.base) == []
    tab.assert_clean()


def test_all_modules_load_without_errors(serve: Serve, tab: Tab) -> None:
    """Every module of src/ and every vendored module imports in Chromium."""
    served = serve()
    open_shell(tab.page, served.token_url())
    sources = sorted(
        path.relative_to(WEB_DIR).as_posix() for path in (WEB_DIR / "src").rglob("*.js")
    )
    vendored = sorted(
        path.relative_to(WEB_DIR).as_posix()
        for path in (WEB_DIR / "vendor").rglob("*.mjs")
        if not path.name.endswith("-worker.mjs")
    )

    failures = tab.page.evaluate(IMPORT_ALL, sources + vendored)

    assert {"src/main.js", "src/setup.js", "src/labels/index.js"} <= set(sources)
    assert "vendor/maplibre-gl/maplibre-gl.mjs" in vendored
    assert failures == []
    tab.assert_clean()


def test_an_upgraded_interface_reaches_the_next_visit(
    engine_tab: Tab, tmp_path: Path
) -> None:
    """After an upgrade on the same address the next visit runs the new modules.

    A view's modules are imported after the page has loaded, so not even a
    forced reload asks for them again: a browser that kept the previous
    build's by heuristic freshness went on showing its map panel (without
    „U źródła”) for days. Every file is ``no-cache``, so it asks each time.
    Each visit is one page load in a tab of its own in the same browser (one
    cache); the first tab closes before its server stops.
    """
    now = time.time()
    previous = interface_copy(tmp_path / "previous", "previous", now - MONTH_S)
    upgraded = interface_copy(tmp_path / "upgraded", "upgraded", now)
    paths = local_paths(tmp_path)
    ConfigStore(paths.config_file).save(AppSettings(offline=True))
    context = engine_tab.page.context

    with serving(paths, web_dir=previous) as (server, _):
        open_map_view(engine_tab.page, Served(server, paths))
        expect(engine_tab.page.locator("html")).to_have_attribute(
            "data-build", "previous"
        )
        engine_tab.assert_clean()
        engine_tab.page.close()
        port = server.port
    with serving(paths, port=port, web_dir=upgraded) as (server, _):
        again = Tab(context.new_page())
        again.watch()
        open_map_view(again.page, Served(server, paths))

        expect(again.page.locator("html")).to_have_attribute("data-build", "upgraded")
        again.assert_clean()


def test_a_module_that_failed_once_is_fetched_again_with_the_page(
    serve: Serve, tab: Tab
) -> None:
    """A module the browser could not fetch: the page loads once more and starts.

    Chromium cancels the requests still waiting for a connection when the
    computer's network changes (``net::ERR_NETWORK_CHANGED``); one module
    missing failed the whole interface, which stayed on its spinner. The
    session's one-time address is still whole when the page loads again.
    """
    served = serve()
    refused: list[str] = []

    def refuse_once(route: Route) -> None:
        if refused:
            route.continue_()
        else:
            refused.append(route.request.url)
            route.abort()

    tab.page.route(START_MODULE, refuse_once)

    open_shell(tab.page, served.token_url())

    assert len(refused) == 1
    assert page_loads(tab, served) == 2
    tab.assert_clean()


def test_a_module_that_never_loads_leaves_a_message_not_a_reload_loop(
    serve: Serve, tab: Tab
) -> None:
    """The page loads once more, then says it did not start; its button loads it."""
    served = serve()
    tab.page.route(START_MODULE, lambda route: route.abort())
    message = tab.page.get_by_role("alert")
    again = message.get_by_role("button", name="Wczytaj ponownie")

    tab.page.goto(f"{served.base}/")
    expect(message).to_contain_text(START_FAILED)
    loads = page_loads(tab, served)
    with tab.page.expect_navigation():
        again.click()
    expect(again).to_be_visible()

    assert loads == 2
    assert page_loads(tab, served) == 3
    expect(tab.page.locator(".boot .spinner")).to_have_count(0)
    tab.assert_clean()


def test_leaving_the_page_while_its_modules_load_goes_where_the_person_went(
    serve: Serve, engine_tab: Tab
) -> None:
    """Firefox fails the imports of the page being left; it is not loaded again."""
    served = serve()
    page = engine_tab.page
    waiting: list[Route] = []
    page.route(START_MODULE, lambda route: waiting.append(route))
    page.goto(f"{served.base}/", wait_until="commit")
    while not waiting:
        page.wait_for_timeout(20)

    page.goto(f"{served.base}/guide")

    assert urlsplit(page.url).path == "/guide"
    page.wait_for_timeout(300)
    assert urlsplit(page.url).path == "/guide"
    assert page_loads(engine_tab, served) == 1


def test_modules_that_never_come_leave_a_message_and_still_start_the_page(
    serve: Serve, tab: Tab
) -> None:
    """A browser may leave a request pending for good: the spinner has an end."""
    served = serve()
    page = tab.page
    waiting: list[Route] = []
    page.route(START_MODULE, lambda route: waiting.append(route))
    page.clock.install()
    page.goto(served.token_url(), wait_until="commit")
    while not waiting:
        page.wait_for_timeout(20)
    expect(page.locator(".boot .spinner")).to_be_visible()

    page.clock.fast_forward(30_000)
    expect(page.get_by_role("alert")).to_contain_text(START_FAILED)
    waiting[0].continue_()

    expect(page.get_by_role("alert")).to_have_count(0)
    expect(page.get_by_role("navigation").first).to_be_visible()
    assert page_loads(tab, served) == 1


def test_loads_the_browser_stops_on_leaving_a_page_raise_no_error_of_the_page(
    serve: Serve, engine_tab: Tab
) -> None:
    """Stylesheets that fail and answers whose bodies stop are no page errors.

    Firefox fails the loads of a page being left before ``pagehide`` and runs
    the page's handlers: an answer's body being read rejects with
    ``AbortError``, which the shell's readers took for a fault of the page
    (CI of ``develop`` ``9e9e365``, 2026-11-21), and a stylesheet the shell
    added after it was shown rejected unhandled. Here both happen on a page
    that stays, in Chromium and Firefox.
    """
    served = serve()
    page = engine_tab.page
    page.route(SHELL_STYLES, lambda route: route.abort())
    page.add_init_script(STOP_BODIES)
    open_shell(page, served.token_url())

    page.evaluate(SHOW_PAGE)
    page.wait_for_function("() => window.__stopped >= 3")
    engine_tab.settle()

    expect(page.get_by_role("navigation", name="Widoki")).to_be_visible()
    engine_tab.assert_clean()

"""The map view in Chromium on a real server.

The area tools (rectangle, polygon, the map view, a sheet typed or clicked in
the sheet grid, a geometry file), the local state of an area after the
store changed, more than 5000 outlines shown as their grid, the counter of
files without outline leading to the catalog, an own base map from a tile
server on another origin within the CSP, offline mode without a single
external request, keyboard and ARIA, the layout at 1440 and 390 px, and in
Chromium and Firefox the panel scrolled by the wheel to its last step. The
map's position (A-ADR-064): an address of nothing but a position, opened
anew, frames every outline and loses the position, as „Pokaż cały zasięg
danych” does; a person's move writes it and a reload keeps it. A county file
is drawn as its county, not as its envelope.
"""

import json
import re
import time
from collections import Counter
from collections.abc import Callable
from pathlib import Path
from typing import Any
from urllib.parse import parse_qsl, urlsplit

import pytest
from kartograf.testing import build_fixture_store
from playwright.sync_api import (
    FloatRect,
    Locator,
    Page,
    ViewportSize,
    expect,
)

from archiwista.config import AppSettings, BasemapConfig, StoreConfig
from tests.fixtures.basemap_pages import (
    NAME,
    NO_BASEMAP,
    basemap_button,
    choose,
    credit,
    labels,
    radio,
    remembered,
)
from tests.fixtures.browser import Served, Tab
from tests.fixtures.county_store import county_store
from tests.fixtures.make_store import (
    BUILDINGS,
    BUILDINGS_LOD2,
    NMT,
    ExpectedEntry,
    StoreManifest,
    make_store,
)
from tests.fixtures.station_browser import hover_until, screen_point
from tests.fixtures.store_edits import sidecar_path
from tests.fixtures.tile_server import tile_server

Serve = Callable[..., Served]

INDEX_TIMEOUT_S = 120.0
# Slots of a store whose current outlines exceed the 5000 drawn one by one.
MANY_SLOTS = 5400
# The map is still when its address has not changed for this long.
STILL_S = 0.6
WORLD = "-180,-85,180,85"
FOOTPRINTS = "**/api/v1/map/footprints?*"
HEALTH = """async () => {
  const token = sessionStorage.getItem("archiwista_csrf");
  const headers = { "X-Archiwista-CSRF": token };
  const answer = await fetch("/api/v1/health", { headers });
  const health = await answer.json();
  return health.stores.length > 0 && health.stores.every(
    (item) => item.state.indexed_at !== null && item.state.running_job === null);
}"""
API_GET = """async (path) => {
  const token = sessionStorage.getItem("archiwista_csrf");
  const headers = { "X-Archiwista-CSRF": token };
  const answer = await fetch(`/api/v1${path}`, { headers });
  return { status: answer.status, body: await answer.json() };
}"""
API_POST = """async ([path, body]) => {
  const headers = {
    "X-Archiwista-CSRF": sessionStorage.getItem("archiwista_csrf"),
    "Content-Type": "application/json",
  };
  const answer = await fetch(`/api/v1${path}`, {
    method: "POST", headers, body: JSON.stringify(body),
  });
  return { status: answer.status, body: await answer.json() };
}"""
LOADED = re.compile("w widoku|Brak obrysów")
# Installed before any page script: the canvas has no WebGL2 context to give.
NO_WEBGL2 = """
const getContext = HTMLCanvasElement.prototype.getContext;
HTMLCanvasElement.prototype.getContext = function (kind, ...options) {
  return kind === "webgl2" ? null : getContext.call(this, kind, ...options);
};
"""
# A laptop's window: the panel's steps reach below its fold.
SMALL: ViewportSize = {"width": 1280, "height": 600}
LAPTOP: ViewportSize = {"width": 1366, "height": 768}
PHONE: ViewportSize = {"width": 393, "height": 745}
# The button over the zoom buttons that frames everything the filters match.
EXTENT = "Pokaż cały zasięg danych"


def zespol(root: Path) -> StoreConfig:
    """Return the generated store as the ``zespol`` store."""
    return StoreConfig(id="zespol", name="Zespół", kartograf=root, kind="local")


def offline_settings(store: StoreManifest) -> AppSettings:
    """Return test server settings: the store and its projects, offline."""
    return AppSettings(
        offline=True, stores=(zespol(store.root),), project_dirs=(store.projects_dir,)
    )


def api_get(page: Page, path: str) -> Any:
    """Return the JSON answer of an API read made with the page's session."""
    answer: dict[str, Any] = page.evaluate(API_GET, path)
    assert answer["status"] == 200, answer
    return answer["body"]


def wait_indexed(page: Page) -> None:
    """Wait for the first scan of the stores; the page has a session."""
    expect(page.get_by_role("navigation", name="Widoki")).to_be_visible()
    deadline = time.monotonic() + INDEX_TIMEOUT_S
    while not page.evaluate(HEALTH):
        assert time.monotonic() < deadline, "the store was not indexed in time"
        page.wait_for_timeout(250)


def open_map(tab: Tab, served: Served, query: str = "&show=all") -> Page:
    """Start a session, wait for the first scan and open the map, all of it shown."""
    page = tab.page
    page.goto(served.token_url())
    wait_indexed(page)
    page.goto(f"{served.base}/?view=map{query}")
    expect(counter(page)).to_have_text(LOADED, timeout=30_000)
    return page


def counter(page: Page) -> Locator:
    """Return the counter of outlines in the view."""
    return page.locator(".map-count")


def wait_still(page: Page) -> None:
    """Wait until the map stopped moving and the outlines of its view arrived.

    The address changes only when a move ends, so the wait starts after the
    longest framing animation (600 ms).
    """
    page.wait_for_timeout(700)
    deadline = time.monotonic() + 20
    address = page.url
    since = time.monotonic()
    while time.monotonic() - since < STILL_S:
        assert time.monotonic() < deadline, "the map did not stop"
        page.wait_for_timeout(100)
        if page.url != address:
            address = page.url
            since = time.monotonic()
    expect(page.locator(".map-counts .loading")).to_have_count(0)
    expect(counter(page)).to_have_text(LOADED)


def query_of(page: Page) -> dict[str, str]:
    """Return the parameters of the page's address."""
    return dict(parse_qsl(urlsplit(page.url).query))


def map_box(page: Page) -> FloatRect:
    """Return the map's box on the page."""
    box = page.locator(".map-gl").bounding_box()
    assert box is not None
    return box


def outlines_in_view(total: int) -> re.Pattern[str]:
    """Return the counter's text for ``total`` outlines in the view."""
    return re.compile(rf"^{total} obrys\S* w widoku$")


def shown(page: Page) -> int:
    """Return how many outlines the counter counts in the view."""
    text = counter(page).inner_text()
    found = re.match(r"(\d+) obrys", text)
    assert found is not None, text
    return int(found.group(1))


def outline_centre(page: Page) -> str:
    """Return the middle of a polygon outline of the stores as ``center``."""
    items = api_get(page, f"/map/footprints?bbox={WORLD}&limit=5000")["items"]
    ring = next(
        item["geometry"]["coordinates"][0]
        for item in items
        if item["geometry"]["type"] == "Polygon"
    )
    lons = [point[0] for point in ring]
    lats = [point[1] for point in ring]
    return f"{(min(lons) + max(lons)) / 2:.5f},{(min(lats) + max(lats)) / 2:.5f}"


def drag(page: Page, start: tuple[float, float]) -> None:
    """Drag the map from a point by a short way, as a person moves it."""
    x, y = start
    page.mouse.move(x, y)
    page.mouse.down()
    page.mouse.move(x + 90, y + 60, steps=8)
    page.mouse.up()


def nmt_sheets(store: StoreManifest) -> list[ExpectedEntry]:
    """Return the regular NMT sheets of the store (standard paths)."""
    return [
        entry
        for entry in store.by_kind("link")
        if entry.segment == NMT
        and entry.family == "asc_sheet"
        and entry.case == "regular"
    ]


def choose_area_sheet(page: Page, sheet: str) -> None:
    """Type a sheet code into the area tools, wait for the area and the map."""
    page.get_by_label("Godło arkusza").fill(sheet)
    page.get_by_role("button", name="Wybierz", exact=True).click()
    expect(page.locator(".area-card .big")).to_have_text(sheet)
    wait_still(page)


def area_of(page: Page) -> dict[str, Any]:
    """Return the area of the address as the API keeps it."""
    area: dict[str, Any] = api_get(page, f"/areas/{query_of(page)['area_id']}")
    return area


def create_project_area(
    page: Page,
    projects_dir: Path,
    *,
    name: str = "Kamiennik",
    geometry: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Write a usable area into a new project, using a store footprint by default."""
    if geometry is None:
        footprints = api_get(page, f"/map/footprints?bbox={WORLD}&limit=5000")
        geometry = footprints["items"][0]["geometry"]
    saved = page.evaluate(API_POST, ["/areas", {"geometry": geometry, "name": name}])
    assert saved["status"] == 201, saved
    created = page.evaluate(
        API_POST,
        [
            "/projects",
            {
                "path": str(projects_dir / "kamiennik"),
                "name": name,
                "area_id": saved["body"]["id"],
            },
        ],
    )
    assert created["status"] == 201, created
    return {"area_id": saved["body"]["id"], "project": created["body"]["project"]}


def test_project_area_is_chosen_on_map_with_its_local_state(
    serve: Serve, tab: Tab, tmp_path: Path
) -> None:
    """A project's saved area can be picked at step 1 and used at steps 3 and 4."""
    # Arrange
    store = make_store(tmp_path / "store", slots=24, seed=7)
    served = serve(offline_settings(store))
    page = open_map(tab, served)
    created = create_project_area(page, store.projects_dir)
    page.goto(f"{served.base}/?view=map")

    # Act
    select = page.get_by_role("combobox", name="Obszar projektu", exact=True)
    select.select_option(created["project"])

    # Assert
    expect(page).to_have_url(re.compile(f"area_id={created['area_id']}"))
    card = page.locator(".step-anchor .area-card")
    expect(card).to_contain_text("Obszar projektu Kamiennik")
    expect(page.get_by_role("region", name="Stan lokalny")).to_contain_text(
        "Pliki w obszarze:"
    )
    expect(
        page.get_by_role("link", name="Pokaż pliki obszaru w Katalogu")
    ).to_be_visible()
    expect(select).to_have_value(created["project"])
    expect(page.get_by_role("combobox", name="Obszar polecenia")).to_have_value(
        "current"
    )
    tab.assert_clean()


def test_draw_rectangle_and_polygon_areas(
    serve: Serve, tab: Tab, tmp_path: Path
) -> None:
    """A dragged rectangle and clicked polygon become areas; Esc cancels drawing."""
    store = make_store(tmp_path / "store", slots=24, seed=7)
    served = serve(offline_settings(store))
    page = open_map(tab, served)
    wait_still(page)
    box = map_box(page)
    rectangle = page.get_by_role("button", name="Prostokąt")
    polygon = page.get_by_role("button", name="Wielokąt")

    rectangle.click()
    expect(rectangle).to_have_attribute("aria-pressed", "true")
    expect(
        page.get_by_role("status").filter(has_text="Przeciągnij po mapie")
    ).to_be_visible()
    page.keyboard.press("Escape")
    expect(rectangle).to_have_attribute("aria-pressed", "false")
    rectangle.click()
    page.mouse.move(box["x"] + 300, box["y"] + 200)
    page.mouse.down()
    page.mouse.move(box["x"] + 450, box["y"] + 300, steps=5)
    page.mouse.move(box["x"] + 600, box["y"] + 420, steps=5)
    page.mouse.up()
    expect(page.locator(".area-card .big")).to_have_text("Prostokąt")
    drawn = area_of(page)
    wait_still(page)
    polygon.click()
    for x, y in ((320, 180), (620, 210), (660, 480), (330, 500)):
        page.mouse.click(box["x"] + x, box["y"] + y)
    expect(
        page.get_by_role("status").filter(has_text="stawiać wierzchołki (4)")
    ).to_be_visible()
    page.keyboard.press("Backspace")
    expect(
        page.get_by_role("status").filter(has_text="stawiać wierzchołki (3)")
    ).to_be_visible()
    page.keyboard.press("Enter")
    expect(page.locator(".area-card .big")).to_have_text("Wielokąt")
    shape = area_of(page)

    assert (drawn["source"], drawn["name"]) == ("drawn", "Prostokąt")
    assert "PL" in drawn["countries"]
    assert len(drawn["geometry"]["coordinates"][0]) == 5
    assert (shape["source"], shape["name"]) == ("drawn", "Wielokąt")
    assert len(shape["geometry"]["coordinates"][0]) == 4
    expect(page.locator(".area-badge")).to_contain_text("Obszar: Wielokąt")
    expect(page.locator(".area-card")).to_contain_text("km²")
    tab.assert_clean()


def test_area_from_map_view_sheet_and_geometry_file(
    serve: Serve, tab: Tab, tmp_path: Path
) -> None:
    """The view, a sheet typed or clicked in the grid, and a file become areas."""
    store = make_store(tmp_path / "store", slots=24, seed=7)
    sheet = nmt_sheets(store)[0].unit
    assert sheet is not None
    served = serve(offline_settings(store))
    page = open_map(tab, served)
    ring = [
        [15.69, 54.75],
        [15.75, 54.75],
        [15.75, 54.78],
        [15.69, 54.78],
        [15.69, 54.75],
    ]
    geojson = tmp_path / "zlewnia.geojson"
    geojson.write_text(
        json.dumps(
            {
                "type": "Feature",
                "properties": {},
                "geometry": {"type": "Polygon", "coordinates": [ring]},
            }
        ),
        encoding="utf-8",
    )
    broken = tmp_path / "zepsuty.geojson"
    broken.write_text("{nie json", encoding="utf-8")
    grid = page.get_by_role("button", name="Siatka godeł")

    page.get_by_role("button", name="Widok mapy").click()
    expect(page.locator(".area-card .big")).to_have_text("Widok mapy")
    view = area_of(page)
    choose_area_sheet(page, sheet)
    typed = area_of(page)
    grid.click()
    expect(
        page.get_by_text(re.compile(r"Kliknij arkusz siatki PL-1992 1:10\s000"))
    ).to_be_visible()
    box = map_box(page)
    # The grid's features are queryable once MapLibre has tiled them.
    deadline = time.monotonic() + 15
    while page.locator(".area-card .big").inner_text() == sheet:
        assert time.monotonic() < deadline, "no sheet of the grid was chosen"
        page.mouse.click(box["x"] + 16, box["y"] + box["height"] / 2)
        page.wait_for_timeout(500)
    clicked = area_of(page)
    grid.click()
    page.get_by_label("Godło arkusza").fill("N-34-999-Z")
    page.get_by_role("button", name="Wybierz", exact=True).click()
    expect(page.get_by_text("Nie ma arkusza „N-34-999-Z”")).to_be_visible()
    page.get_by_label("Plik geometrii obszaru").set_input_files(geojson)
    expect(page.locator(".area-card .big")).to_have_text("zlewnia.geojson")
    uploaded = area_of(page)
    page.get_by_label("Plik geometrii obszaru").set_input_files(broken)
    expect(
        page.get_by_role("alert").filter(has_text="Nie można odczytać")
    ).to_be_visible()

    assert (view["source"], view["name"]) == ("view", "Widok mapy")
    assert (typed["source"], typed["name"]) == ("sheet", sheet)
    assert clicked["source"] == "sheet"
    assert re.fullmatch(r"[A-Z]-\d{2}-[\w-]+", clicked["name"])
    assert clicked["name"] != sheet
    assert clicked["bbox"][2] == pytest.approx(typed["bbox"][0])
    assert (uploaded["source"], uploaded["name"]) == ("file", "zlewnia.geojson")
    assert uploaded["bbox"] == pytest.approx([15.69, 54.75, 15.75, 54.78])
    tab.assert_clean()


def test_local_coverage_after_refresh(serve: Serve, tab: Tab, tmp_path: Path) -> None:
    """The local state re-reads the area's slots: a removed file is gone at once."""
    store = make_store(tmp_path / "store", slots=24, seed=7)
    link = nmt_sheets(store)[0]
    assert link.unit is not None
    served = serve(offline_settings(store))
    page = open_map(tab, served, "&product=nmt")
    choose_area_sheet(page, link.unit)
    local = page.get_by_role("region", name="Stan lokalny")
    expect(local.get_by_text("lokalnie 100% obszaru")).to_be_visible()
    expect(local).to_contain_text("Polska")
    before = counter(page).inner_text()

    (store.root / link.path).unlink()
    sidecar_path(store.root, link.path).unlink()
    local.get_by_role("button", name="Odśwież").click()

    expect(local.get_by_text("lokalnie 100% obszaru")).to_have_count(0)
    expect(
        local.get_by_text(re.compile(r"lokalnie (?:<1|[0-9]{1,2})% obszaru"))
    ).to_be_visible()
    expect(local).to_contain_text("0 plików z obrysem w obszarze")
    expect(counter(page)).not_to_have_text(before)
    slot = api_get(page, f"/stores/zespol/slots/{link.path}")
    assert slot["current"] is None
    tab.assert_clean()


def test_more_than_5000_footprints_aggregate_to_grid(
    serve: Serve, tab: Tab, tmp_path: Path
) -> None:
    """Above 5000 outlines the view is their grid; closer in, the outlines."""
    store = make_store(tmp_path / "store", slots=MANY_SLOTS, seed=3)
    served = serve(offline_settings(store))
    page = open_map(tab, served)
    whole = api_get(page, f"/map/footprints?bbox={WORLD}&limit=5000&grid_columns=64")
    densest = max(whole["cells"], key=lambda cell: cell["count"])
    box = ",".join(
        str(densest[key]) for key in ("min_lon", "min_lat", "max_lon", "max_lat")
    )
    inside = api_get(page, f"/map/footprints?bbox={box}&limit=5000")
    lon, lat = inside["items"][0]["geometry"]["coordinates"][0][0]

    expect(counter(page)).to_contain_text("siatka zagęszczenia")
    expect(page.get_by_text("Siatka zagęszczenia: liczba obrysów")).to_be_visible()
    # A link naming the store keeps its position: a position alone frames all.
    closer_in = f"store=zespol&center={lon:.5f},{lat:.5f}&zoom=11"
    with page.expect_response(re.compile("/api/v1/map/footprints")) as answered:
        page.goto(f"{served.base}/?view=map&show=all&{closer_in}")
    closer = answered.value.json()
    expect(counter(page)).to_have_text(re.compile(r"^\d+ obrys\S* w widoku$"))

    assert whole["aggregated"] is True
    assert whole["total"] > 5000
    assert sum(cell["count"] for cell in whole["cells"]) == whole["total"]
    assert inside["aggregated"] is False
    assert closer["aggregated"] is False
    assert 0 < len(closer["items"]) <= 5000
    expect(page.get_by_text("Obrysy plików (wersje: bieżące)")).to_be_visible()
    tab.assert_clean()


def test_no_outline_counter_opens_catalog(
    serve: Serve, tab: Tab, tmp_path: Path
) -> None:
    """Files without outline are counted on the map and open in the catalog."""
    store = make_store(tmp_path / "store", slots=24, seed=7)
    # Buildings come as ZIP packages per TERYT unit: none has an outline.
    buildings = [
        entry
        for entry in store.by_kind("link")
        if entry.segment in (BUILDINGS, BUILDINGS_LOD2)
    ]
    unit = next(
        entry.unit
        for entry in buildings
        if entry.family == "zip_teryt" and entry.case == "regular"
    )
    assert unit is not None
    served = serve(offline_settings(store))
    page = open_map(tab, served, "&product=buildings&versions=all")
    every = f"/map/footprints?bbox={WORLD}&product=buildings&versions=all"
    unlocated = api_get(page, every)["groups"]["none"]
    in_unit = api_get(page, f"{every}&unit={unit}")["groups"]["none"]
    link = page.get_by_role("link", name=re.compile("bez obrysu"))
    expect(link).to_have_text(re.compile(rf"^{unlocated} plik\S* bez obrysu"))
    filters = page.locator("details.map-filters")
    expect(filters).to_have_attribute("open", "")
    filters.get_by_label("Kod jednostki").fill(unit)
    filters.get_by_label("Kod jednostki").press("Enter")
    expect(
        page.get_by_role("listitem").filter(has_text=f"jednostka: {unit}")
    ).to_be_visible()
    expect(link).to_have_text(re.compile(rf"^{in_unit} plik\S* bez obrysu"))

    link.click()

    expect(page).to_have_url(re.compile(r"view=catalog"))
    assert query_of(page) == {
        "view": "catalog",
        "product": "buildings",
        "versions": "all",
        "unit": unit,
        "location": "none",
    }
    assert (unlocated, in_unit) == (
        len(buildings),
        sum(entry.unit == unit for entry in buildings),
    )
    assert in_unit < unlocated
    tab.assert_clean()


def test_online_basemap_from_local_tile_server_without_csp_violations(
    serve: Serve, tab: Tab, tmp_path: Path
) -> None:
    """An own base map on another origin, chosen, loads within the CSP, no Referer.

    Only an own base map is offered (``basemaps = []``): never a default, so
    the map opens on „bez podkładu” and asks for no tile until it is chosen.
    """
    store = make_store(tmp_path / "store", slots=24, seed=7)
    with tile_server() as tiles:
        basemap = BasemapConfig(
            id="kafle-testowe",
            name="Kafle testowe",
            url=tiles.template,
            attribution="© Kafle testowe",
            grayscale=True,
        )
        served = serve(
            AppSettings(
                offline=False,
                basemaps=(),
                basemap_extra=(basemap,),
                stores=(zespol(store.root),),
                project_dirs=(store.projects_dir,),
            )
        )
        page = tab.page
        page.goto(served.token_url())
        expect(page.get_by_role("navigation", name="Widoki")).to_be_visible()
        # A link naming the store keeps its position: the map stays still.
        poland = "store=zespol&center=19.0,52.0&zoom=6"
        document = page.goto(f"{served.base}/?view=map&show=all&{poland}")
        expect(labels(page)).to_have_text(["Kafle testowe", NO_BASEMAP])
        expect(radio(page, NO_BASEMAP)).to_be_checked()
        wait_still(page)
        unasked = list(tiles.requests)
        choose(page, "Kafle testowe")
        expect(credit(page)).to_have_text("© Kafle testowe")
        deadline = time.monotonic() + 30
        while not tiles.tiles():
            assert time.monotonic() < deadline, "no base map tile was requested"
            page.wait_for_timeout(100)
        wait_still(page)
        requested = tiles.tiles()

    assert unasked == []
    assert document is not None
    policy = document.headers["content-security-policy"]
    assert f"img-src 'self' data: blob: {tiles.origin};" in policy
    assert f"connect-src 'self' {tiles.origin};" in policy
    assert {request.referer for request in requested} == {None}
    assert {request.origin for request in requested} <= {served.base, None}
    foreign = tab.foreign_requests(served.base)
    assert foreign
    assert all(url.startswith(f"{tiles.origin}/") for url in foreign)
    assert remembered(page) == "kafle-testowe"
    tab.assert_clean()


def test_offline_makes_no_external_requests(
    serve: Serve, tab: Tab, tmp_path: Path
) -> None:
    """Offline, the whole flow asks nothing outside Archiwista.

    Every entry of the catalogue stays allowed: no TileJSON and no tile is
    asked for, the CSP names no other origin and the map has no button
    „Podkład mapy”.
    """
    store = make_store(tmp_path / "store", slots=24, seed=7)
    sheet = nmt_sheets(store)[0].unit
    assert sheet is not None
    served = serve(offline_settings(store))
    page = open_map(tab, served, "&product=nmt")
    document = page.goto(page.url)
    expect(counter(page)).to_have_text(LOADED)

    choose_area_sheet(page, sheet)
    expect(page.get_by_text("lokalnie 100% obszaru")).to_be_visible()
    page.get_by_role("button", name="Siatka godeł").click()
    expect(page.get_by_text(re.compile("Kliknij arkusz siatki"))).to_be_visible()
    wait_still(page)

    assert document is not None
    policy = document.headers["content-security-policy"]
    assert "img-src 'self' data: blob:;" in policy
    assert "connect-src 'self';" in policy
    assert tab.foreign_requests(served.base) == []
    expect(page.get_by_text("Tryb offline: bez podkładu")).to_be_visible()
    expect(basemap_button(page)).to_have_count(0)
    expect(page.get_by_role("radiogroup", name=NAME)).to_have_count(0)
    tab.assert_clean()


def test_legend_stands_bottom_left_with_its_parts_and_keeps_its_fold(
    serve: Serve, tab: Tab, tmp_path: Path
) -> None:
    """The kit's legend in the map's corner: files, area, sheet grid, offline's note.

    Each part stands under its subheading, offline mode's note last without
    one; the fold a person chooses is kept in the browser
    (``archiwista/map-legend``), so after a reload the legend opens folded.
    """
    store = make_store(tmp_path / "store", slots=24, seed=7)
    sheet = nmt_sheets(store)[0].unit
    assert sheet is not None
    served = serve(offline_settings(store))
    page = open_map(tab, served, "&product=nmt")
    legend = page.locator(".maplibregl-ctrl-bottom-left nogat-map-legend")
    parts = legend.locator("> section[data-part]")
    fold = legend.get_by_role("button", name="Legenda", exact=True)
    expect(parts).to_have_count(2)

    choose_area_sheet(page, sheet)
    page.get_by_role("button", name="Siatka godeł").click()
    expect(parts).to_have_count(4)
    expect(legend.locator(".nogat-map-legend-label")).to_have_text(
        ["Pliki w magazynie", "Obszar", "Siatka godeł"]
    )
    expect(legend.locator(".nogat-legend-row")).to_have_text(
        ["Obrysy plików (wersje: bieżące)", sheet, re.compile(r"^PL-1992 · 1:10\s000$")]
    )
    expect(parts.last).to_have_text(
        "Tryb offline: bez podkładu i bez zapytań poza Archiwistę."
    )
    ids = parts.evaluate_all("(found) => found.map((part) => part.dataset.part)")
    frame, card = map_box(page), legend.bounding_box()
    expect(fold).to_have_attribute("aria-expanded", "true")
    fold.click()
    expect(fold).to_have_attribute("aria-expanded", "false")
    expect(parts.first).to_be_hidden()
    kept = page.evaluate("() => localStorage.getItem('archiwista/map-legend')")
    page.reload()
    expect(counter(page)).to_have_text(LOADED)
    expect(legend).to_have_attribute("folded", "")
    expect(fold).to_have_attribute("aria-expanded", "false")
    fold.click()
    expect(parts.first).to_be_visible()
    reopened = page.evaluate("() => localStorage.getItem('archiwista/map-legend')")

    assert ids == ["files", "area", "sheets", "offline"]
    # MapLibre's bottom-left corner: the card 10 px inside the map's edges.
    assert card is not None
    assert frame["x"] <= card["x"] <= frame["x"] + 20
    bottom = frame["y"] + frame["height"]
    assert bottom - 20 <= card["y"] + card["height"] <= bottom
    assert (kept, reopened) == ("folded", "open")
    tab.assert_clean()


def test_map_keyboard_and_aria(serve: Serve, tab: Tab, tmp_path: Path) -> None:
    """The map moves with keys; tools, panel, legend and the file list speak ARIA."""
    store = make_store(tmp_path / "store", slots=24, seed=7)
    versions = Counter(
        entry.unit
        for entry in store.by_kind("version")
        if entry.segment == NMT
        and entry.family == "asc_sheet"
        and entry.case == "regular"
    )
    sheet, count = versions.most_common(1)[0]
    assert sheet is not None and count >= 2
    served = serve(offline_settings(store))
    page = open_map(tab, served, "&product=nmt&versions=all")
    wait_still(page)
    toggle = page.get_by_role("button", name="Wybór", exact=True)
    panel = page.get_by_role("complementary", name="Wybór")
    legend = page.get_by_role("button", name="Legenda")

    expect(toggle).to_have_attribute("aria-expanded", "true")
    expect(panel).to_be_visible()
    toggle.click()
    expect(toggle).to_have_attribute("aria-expanded", "false")
    expect(panel).to_be_hidden()
    toggle.click()
    expect(panel).to_be_visible()
    expect(legend).to_have_attribute("aria-expanded", "true")
    legend.click()
    expect(legend).to_have_attribute("aria-expanded", "false")
    framed = query_of(page)
    page.get_by_role("region", name=re.compile("Mapa magazynu")).focus()
    page.keyboard.press("ArrowRight")
    wait_still(page)
    panned = query_of(page)
    page.keyboard.press("Equal")
    wait_still(page)
    moved = query_of(page)
    choose_area_sheet(page, sheet)
    box = map_box(page)
    page.mouse.move(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
    expect(page.get_by_text("Kliknij, aby otworzyć kartę pliku")).to_be_visible()
    page.mouse.click(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
    files = page.get_by_role("dialog", name="Pliki w tym miejscu")
    expect(files).to_be_visible()
    choices = files.get_by_role("button", name=re.compile(re.escape(sheet)))
    expect(choices).to_have_count(count)
    page.keyboard.press("Escape")
    expect(files).to_have_count(0)

    # The framing and the panel's folding wrote no position; the keys' moves did.
    assert not {"center", "zoom"} & set(framed)
    assert {"center", "zoom"} <= set(panned)
    assert float(moved["zoom"]) > float(panned["zoom"])
    tab.assert_clean()


def test_a_bookmarked_position_and_the_extent_button_frame_every_outline(
    serve: Serve, tab: Tab, tmp_path: Path
) -> None:
    """A position alone, opened anew, frames all and leaves; a link naming more stays.

    An address of nothing but ``center`` and ``zoom`` opened anew (a bookmark,
    a history entry) is no shared view: the map shows every outline and the
    address loses the position. The same position in a link naming the store
    is kept, closer in, until „Pokaż cały zasięg danych” frames everything.
    """
    store = make_store(tmp_path / "store", slots=24, seed=7)
    served = serve(offline_settings(store))
    page = open_map(tab, served)
    total = api_get(page, f"/map/footprints?bbox={WORLD}&limit=5000")["total"]
    position = f"center={outline_centre(page)}&zoom=12"

    page.goto(f"{served.base}/?view=map&show=all&{position}")
    expect(counter(page)).to_have_text(outlines_in_view(total))
    wait_still(page)
    bookmarked = query_of(page)
    page.goto(f"{served.base}/?view=map&show=all&store=zespol&{position}")
    wait_still(page)
    shared = query_of(page)
    closer = shown(page)
    page.get_by_role("button", name=EXTENT).click()
    expect(counter(page)).to_have_text(outlines_in_view(total))
    wait_still(page)

    every = {"view": "map", "show": "all"}
    assert bookmarked == every
    assert shared == {**every, "store": "zespol", **dict(parse_qsl(position))}
    assert closer < total
    assert query_of(page) == {**every, "store": "zespol"}
    tab.assert_clean()


def test_a_persons_move_writes_the_position_and_a_reload_keeps_it(
    serve: Serve, tab: Tab, tmp_path: Path
) -> None:
    """The framing of the data writes no position; a drag does and a reload keeps it."""
    store = make_store(tmp_path / "store", slots=24, seed=7)
    served = serve(offline_settings(store))
    page = open_map(tab, served)
    wait_still(page)
    framed = query_of(page)
    box = map_box(page)

    drag(page, (box["x"] + box["width"] / 2, box["y"] + box["height"] / 2))
    wait_still(page)
    moved = query_of(page)
    page.reload()
    expect(counter(page)).to_have_text(LOADED)
    wait_still(page)

    assert framed == {"view": "map", "show": "all"}
    assert set(moved) == {"view", "show", "center", "zoom"}
    assert query_of(page) == moved
    tab.assert_clean()


def test_a_county_file_is_drawn_as_its_county(
    serve: Serve, tab: Tab, tmp_path: Path
) -> None:
    """A BDOT10k county lies on the map as its PRG boundary, not its envelope.

    The store holds the county's GeoPackage and the PRG package, so the scan
    outlines the file by its county (A-ADR-064): the pointer over the round
    county finds the file, and in a corner of its envelope nothing.
    """
    county = county_store(tmp_path / "store")
    served = serve(AppSettings(offline=True, stores=(zespol(county.root),)))
    shape = county.wgs84
    middle = shape.centroid
    west, south, _, _ = shape.bounds
    # A tenth of the way from the envelope's corner in: outside the county.
    corner = (west + (middle.x - west) / 10, south + (middle.y - south) / 10)
    centre = f"{middle.x:.5f},{middle.y:.5f}"
    page = open_map(tab, served, f"&product=bdot10k&center={centre}&zoom=10")
    expect(counter(page)).to_have_text(outlines_in_view(1))
    tooltip = page.locator(".map-tooltip")

    hover_until(page, screen_point(page, middle.x, middle.y), tooltip)
    page.mouse.move(*screen_point(page, *corner))

    expect(tooltip).to_have_count(0)
    tab.assert_clean()


def test_a_browser_without_webgl2_is_told_why_the_map_is_missing(
    serve: Serve, tab: Tab
) -> None:
    """Without WebGL2 a short reason, the library's text a click away, the Catalog."""
    served = serve(AppSettings(offline=True))
    page = tab.page
    page.add_init_script(NO_WEBGL2)
    fragment = urlsplit(served.token_url()).fragment

    page.goto(f"{served.base}/?view=map&product=nmt#{fragment}")

    note = page.get_by_role("alert")
    expect(note).to_have_text(
        re.compile(r"^\s*Ta przeglądarka nie może .* \(brak WebGL2\)\.\s*Otwórz dane w")
    )
    expect(page.get_by_role("complementary", name="Wybór")).to_be_visible()
    note.get_by_role("button", name="Pokaż wartość techniczną").click()
    expect(note.locator("code")).to_contain_text("WebGL2 is required")
    note.get_by_role("link", name="Otwórz dane w Katalogu").click()
    expect(page.get_by_label("Produkt", exact=True)).to_be_visible()
    assert "view=catalog" in page.url and "product=nmt" in page.url
    tab.assert_clean()


def test_a_product_of_two_countries_has_one_name(
    serve: Serve, tab: Tab, tmp_path: Path
) -> None:
    """The NMT of Kartograf's PL and CZ files: the product's name, not a dataset's.

    The map's panel and the Catalog name it alike; the Czech dataset keeps its
    own name at its variant.
    """
    store = build_fixture_store(tmp_path / "store")
    served = serve(AppSettings(offline=True, stores=(zespol(store.root),)))
    page = open_map(tab, served)
    products = page.get_by_role("group", name="Dane w magazynie")

    expect(products.locator(".product-name")).to_have_text(
        ["Pokaż wszystko", "Numeryczny model terenu"]
    )
    products.get_by_role("button", name="Numeryczny model terenu").click()
    page.get_by_text("Warianty (segmenty) (2)").click()
    for button in page.locator(".variants .tech-toggle").all():
        button.click()
    expect(page.locator(".variants")).to_contain_text("DMR 4G")
    page.goto(f"{served.base}/?view=catalog&product=nmt")

    expect(page.get_by_label("Produkt", exact=True)).to_contain_text(
        "Numeryczny model terenu"
    )
    tab.assert_clean()


@pytest.mark.parametrize("size", [LAPTOP, PHONE], ids=["1366", "393"])
def test_the_map_opens_empty_and_keeps_what_a_person_switches_on(
    serve: Serve, tab: Tab, tmp_path: Path, size: ViewportSize
) -> None:
    """No outline before a choice; a product goes on and off; the browser keeps it."""
    store = make_store(tmp_path / "store", slots=24, seed=7)
    served = serve(offline_settings(store))
    page = tab.page
    page.set_viewport_size(size)
    asked: list[str] = []
    page.on("request", lambda request: asked.append(request.url))
    page.goto(served.token_url())
    wait_indexed(page)
    empty = page.locator(".map-hint-card").filter(has_text="Wybierz, co pokazać")
    panel = page.get_by_role("complementary", name="Wybór")
    products = panel.get_by_role("group", name="Dane w magazynie")
    toggle = page.get_by_role("button", name="Wybór", exact=True)

    page.goto(f"{served.base}/")
    expect(empty).to_be_visible()
    expect(page.locator("nogat-map-legend [data-part=files]")).to_have_count(0)
    page.wait_for_timeout(700)
    # The boxes that frame the map ask for one outline; nothing is asked to be drawn.
    outlines = [url for url in asked if "/api/v1/map/" in url]
    drawn = [url for url in outlines if "limit=1&" not in url]
    assert drawn == []

    if size is PHONE:
        empty.get_by_role("button", name="Wybierz dane").click()
    nmt = products.get_by_role("button", name="Numeryczny model terenu")
    expect(nmt).to_have_attribute("aria-pressed", "false")
    nmt.click()
    expect(counter(page)).to_have_text(LOADED)
    expect(empty).to_have_count(0)
    assert query_of(page)["product"] == "nmt"

    # The next map starts with the choice; a click on what is on switches it off.
    page.goto(f"{served.base}/")
    expect(counter(page)).to_have_text(LOADED)
    assert query_of(page)["product"] == "nmt"
    if size is PHONE:
        toggle.click()
    panel.get_by_role("button", name="Numeryczny model terenu").click()
    expect(products.get_by_role("button", name="Pokaż wszystko")).to_be_visible()
    assert "product" not in query_of(page)
    page.goto(f"{served.base}/")
    expect(empty).to_be_visible()

    empty.get_by_role("button", name="Pokaż wszystko").click()
    expect(counter(page)).to_have_text(LOADED)
    assert query_of(page)["show"] == "all"
    tab.assert_clean()


def test_a_search_shows_its_files_and_the_catalog_its_result(
    serve: Serve, tab: Tab, tmp_path: Path
) -> None:
    """A unit in the filters and „Pokaż na mapie” of a file draw their outlines."""
    store = make_store(tmp_path / "store", slots=24, seed=7)
    sheet = nmt_sheets(store)[0].unit
    assert sheet is not None
    served = serve(offline_settings(store))
    page = open_map(tab, served, f"&unit={sheet}")
    assert shown(page) >= 1

    page.goto(f"{served.base}/?view=catalog")
    page.get_by_role("link", name="Pokaż wynik na mapie").click()
    expect(counter(page)).to_have_text(LOADED)
    assert query_of(page)["show"] == "all"

    page.goto(f"{served.base}/?view=catalog&q={sheet}")
    page.get_by_role("button", name=re.compile("^Pokaż na mapie")).first.click()
    expect(counter(page)).to_have_text(outlines_in_view(1))
    assert query_of(page)["unit"] == sheet
    tab.assert_clean()


def test_outlines_over_one_another_do_not_add_up_in_colour(
    serve: Serve, tab: Tab, tmp_path: Path
) -> None:
    """Sixteen files of one extent tint the map exactly as one file does."""
    store = make_store(tmp_path / "store", slots=24, seed=7)
    served = serve(offline_settings(store))
    page = open_map(tab, served, "&product=nmt")
    every = api_get(page, f"/map/footprints?bbox={WORLD}&product=nmt&limit=50")
    square = [[20.0, 50.0], [20.2, 50.0], [20.2, 50.1], [20.0, 50.1], [20.0, 50.0]]
    outline = {"type": "Polygon", "coordinates": [square]}
    item = {**every["items"][0], "geometry": outline}

    def tint(copies: int) -> tuple[bytes, bytes]:
        """Return the pictures of the map inside the outlines and beside them."""
        view = {**every, "items": [item] * copies, "total": copies}
        page.route(FOOTPRINTS, lambda route: route.fulfill(json=view))
        page.goto(f"{served.base}/?view=map&product=nmt&center=20.1,50.05&zoom=10")
        expect(counter(page)).to_have_text(outlines_in_view(copies))
        wait_still(page)
        page.unroute(FOOTPRINTS)
        box = map_box(page)
        x, y = box["x"] + box["width"] / 2, box["y"] + box["height"] / 2
        inside, beside = (
            page.screenshot(clip={"x": left, "y": y, "width": 20, "height": 20})
            for left in (x, x - 200)
        )
        return inside, beside

    one, background = tint(1)
    many, _ = tint(16)

    assert one != background
    assert many == one
    tab.assert_clean()


def test_map_layout_at_1440_and_390(serve: Serve, tab: Tab, tmp_path: Path) -> None:
    """At 1440 px the panel stands beside the map; at 390 px it is a bottom sheet."""
    store = make_store(tmp_path / "store", slots=24, seed=7)
    served = serve(offline_settings(store))
    page = open_map(tab, served)
    toggle = page.get_by_role("button", name="Wybór", exact=True)
    panel = page.get_by_role("complementary", name="Wybór")
    overflow = "() => document.documentElement.scrollWidth - innerWidth"

    wide_panel = panel.bounding_box()
    wide_map = map_box(page)
    wide_overflow = page.evaluate(overflow)
    page.set_viewport_size({"width": 390, "height": 844})
    page.reload()
    expect(counter(page)).to_have_text(LOADED)
    expect(toggle).to_have_attribute("aria-expanded", "false")
    expect(panel).to_be_hidden()
    narrow_map = map_box(page)
    toggle.click()
    expect(panel).to_be_visible()
    expect(panel.get_by_role("button", name="Prostokąt")).to_be_visible()
    sheet = panel.bounding_box()
    panel.get_by_role("button", name="Zwiń panel „Wybór”").click()
    expect(panel).to_be_hidden()

    assert wide_panel is not None and wide_panel["x"] < wide_map["x"]
    assert wide_map["width"] >= 900
    assert narrow_map["width"] == 390
    assert sheet is not None and sheet["width"] == 390
    assert (wide_overflow, page.evaluate(overflow)) == (0, 0)
    tab.assert_clean()


def test_wheel_over_the_panel_brings_its_last_step_into_view(
    serve: Serve, engine_tab: Tab, tmp_path: Path
) -> None:
    """At 1280×600 the panel scrolls itself under the wheel, inside the window.

    The map opens in one page load: Firefox fails the stylesheets of a page
    left while they load, an uncaught rejection of the shell. Headless Firefox
    has no WebGL2, so there the map only says it cannot be drawn; the panel
    beside it is the same. The panel is measured once the shell's index
    banner is gone: the shell polls the health every 2 s during a scan, so its
    scan line can stand above the panel after ``wait_indexed`` and leave later,
    which moves the panel up.
    """
    store = make_store(tmp_path / "store", slots=24, seed=7)
    sheet = nmt_sheets(store)[0].unit
    assert sheet is not None
    served = serve(offline_settings(store))
    page = engine_tab.page
    page.set_viewport_size(SMALL)
    fragment = urlsplit(served.token_url()).fragment
    page.goto(f"{served.base}/?view=map&product=nmt#{fragment}")
    wait_indexed(page)
    expect(page.get_by_role("region", name="Stan indeksu")).to_have_count(0)
    panel = page.get_by_role("complementary", name="Wybór")
    panel.get_by_label("Godło arkusza").fill(sheet)
    panel.get_by_role("button", name="Wybierz", exact=True).click()
    expect(panel.get_by_text("lokalnie 100% obszaru")).to_be_visible()
    source = panel.get_by_role("heading", name="U źródła")
    expect(source).not_to_be_in_viewport()
    box = panel.bounding_box()
    assert box is not None

    page.mouse.move(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
    for _ in range(40):
        page.mouse.wheel(0, 100)
        page.wait_for_timeout(25)
        if source.evaluate(
            "(heading) => { const rect = heading.getBoundingClientRect();"
            " return rect.top >= 0 && rect.bottom <= innerHeight; }"
        ):
            break

    # The panel's content moved, not the panel: the page did not scroll.
    expect(source).to_be_in_viewport()
    assert panel.bounding_box() == box
    assert box["y"] + box["height"] <= SMALL["height"]
    engine_tab.assert_clean()

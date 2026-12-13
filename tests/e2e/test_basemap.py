"""The base maps of Nogat's catalogue on the map, on a real server (A-ADR-061).

Nogat's plan shared-base-maps, step 3. Local tile servers, each on an origin
of its own, stand in for the providers, so no request leaves the computer and
each server's requests tell which base map the page asked for: the
deployment's copies (``basemap_mirrors``) of the catalogue's three entries —
OpenFreeMap's TileJSON and vector tiles, GUGiK's OSM and orthophoto tiles —
and its own base maps (``basemap_extra``), a raster one and a vector one whose
TileJSON the server does not have.

The switcher is the map's: the kit's button „Podkład mapy” in the map's
top-right corner (plan 0.9.0 G6) opens a dialog holding a radiogroup
„Podkład kartograficzny” of the catalogue's entries in its order, then the
own base maps, then „bez podkładu”; the map opens on OpenFreeMap's copy, and
the CSP names exactly the servers' origins. Esc and a click outside close
the dialog and the focus returns to the button. The browser keeps a choice
(``nogat-basemap``) and opens on it after a reload, or on the default once
the settings view's step „Tryb pracy” no longer allows it, the copies and
the own base maps kept. Offline there is no button, the legend says why and
the CSP names no other origin, in Chromium and Firefox.

Only Chromium draws a map here (headless Firefox has no WebGL), so the
button, which stands on the map, is Chromium's: the default's names in
Polish from the packaged glyphs, its credit the catalogue's and not the
TileJSON's, shown in full at 1440 px; a switch draws the other base map
under the outlines and keeps the view, and „bez podkładu” asks nothing; a
base map that does not answer, or whose TileJSON points elsewhere, is marked
„Podkład nie odpowiada”, the map says so and shows its background and data,
and another can be chosen. At 390 px the dialog is a sheet from the bottom
with „Zamknij”, the legend opens folded and stays within reach above the
credit shown when the map opens, which folds behind „i” at the first drag.
"""

import json
import re
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from playwright.sync_api import Page, ViewportSize, expect

from archiwista.basemaps import catalogue
from archiwista.config import AppSettings, BasemapConfig
from tests.e2e.test_map import (
    LOADED,
    WORLD,
    api_get,
    counter,
    drag,
    map_box,
    open_map,
    query_of,
    wait_still,
    zespol,
)
from tests.fixtures.basemap_pages import (
    CATALOGUE,
    CONTROL,
    CREDIT_BUTTON,
    CREDITS,
    FAILED,
    GUGIK_ORTHO,
    GUGIK_OSM,
    NO_BASEMAP,
    NOTE,
    OPENFREEMAP,
    basemap_button,
    choose,
    credit,
    entry_row,
    labels,
    open_basemaps,
    pixel,
    radio,
    remembered,
)
from tests.fixtures.browser import Served, Tab
from tests.fixtures.make_store import make_store
from tests.fixtures.tile_server import (
    TILEJSON_ATTRIBUTION,
    TILEJSON_PATH,
    TileServer,
    tile_server,
)

Serve = Callable[..., Served]
GLYPHS = "/static/vendor/glyphs/noto-sans-regular/"
# Latin Extended-A („ń”, „ł”), Cyrillic, Georgian (not packaged).
POLISH, CYRILLIC, GEORGIAN = "256-511", "1024-1279", "4096-4351"
WAIT_S = 30
PHONE: ViewportSize = {"width": 390, "height": 844}
# Whether the legend's fold button is the topmost element at a point of the page.
FOLD_ON_TOP = """([x, y]) => Boolean(
  document.elementFromPoint(x, y)?.closest("nogat-map-legend .nogat-map-legend-fold"))"""
# The fold of the legend the browser keeps (the kit's ``storage-key``).
LEGEND_FOLD = "() => localStorage.getItem('archiwista/map-legend')"
# The deployment's own base maps: a raster one and a vector one without a TileJSON.
OWN, OWN_CREDIT = "Kafle testowe", "© Kafle testowe"
BROKEN, BROKEN_CREDIT = "Wektor bez kafli", "© Wektor bez kafli"
OFFERED = [*CATALOGUE, OWN, BROKEN, NO_BASEMAP]
# The providers of the catalogue: no test asks them anything.
PROVIDERS = {entry["origin"] for entry in catalogue()}
# GUGiK's entries are drawn only within the box of Poland.
GUGIK_BOX = (13.8, 48.8, 24.4, 55.0)


@dataclass(frozen=True)
class Copies:
    """The tile servers of the catalogue's copies and of the own base maps."""

    vector: TileServer
    osm: TileServer
    ortho: TileServer
    own: TileServer

    @property
    def servers(self) -> tuple[TileServer, ...]:
        """Return the servers in the order the CSP names their origins."""
        return (self.vector, self.osm, self.ortho, self.own)

    def asked(self) -> list[int]:
        """Return how many requests each server has answered."""
        return [len(server.requests) for server in self.servers]


@contextmanager
def copies() -> Iterator[Copies]:
    """Run a tile server for each copy of the catalogue and one for the own."""
    with (
        tile_server() as vector,
        tile_server() as osm,
        tile_server() as ortho,
        tile_server() as own,
    ):
        yield Copies(vector, osm, ortho, own)


def online(tiles: Copies, **settings: Any) -> AppSettings:
    """Return settings allowing every entry, each a copy, and two own base maps."""
    return AppSettings(
        offline=False,
        basemap_mirrors={
            "openfreemap": tiles.vector.tilejson,
            "gugik-osm": tiles.osm.template,
            "gugik-ortho": tiles.ortho.template,
        },
        basemap_extra=(
            BasemapConfig(
                id="kafle-testowe",
                name=OWN,
                url=tiles.own.template,
                attribution=OWN_CREDIT,
                grayscale=True,
            ),
            BasemapConfig(
                id="wektor-bez-kafli",
                name=BROKEN,
                kind="vector",
                url=f"{tiles.own.origin}/brak",
                attribution=BROKEN_CREDIT,
            ),
        ),
        **settings,
    )


def open_session(tab: Tab, served: Served) -> Page:
    """Start a session in the tab; wait for its shell and for the page to settle."""
    page = tab.page
    page.goto(served.token_url())
    expect(page.get_by_role("navigation", name="Widoki")).to_be_visible()
    tab.settle()
    return page


def policy_origins(policy: str, directive: str) -> list[str]:
    """Return the sources of a directive of a CSP after the ones of the page."""
    found = re.search(rf"(?:^|; ){directive} ([^;]*)", policy)
    assert found is not None, policy
    own = {"'self'", "data:", "blob:"}
    return [source for source in found.group(1).split() if source not in own]


def tinted(colour: tuple[int, int, int]) -> bool:
    """Whether a colour has the blue of the outlines over a grey."""
    red, _, blue = colour
    return blue - red >= 10


def steady(
    page: Page,
    point: tuple[float, float],
    shown: Callable[[tuple[int, int, int]], bool],
    what: str,
) -> tuple[int, int, int]:
    """Wait until the colour at a point stays the same and is ``shown``; return it.

    MapLibre fades raster tiles in, so one reading may catch a tile half drawn.
    """
    deadline = time.monotonic() + WAIT_S
    last = None
    while True:
        colour = pixel(page, *point)
        if colour == last and shown(colour):
            return colour
        assert time.monotonic() < deadline, f"{what}: {colour}"
        last = colour
        page.wait_for_timeout(300)


def outline_middle(page: Page) -> tuple[float, float]:
    """Return the middle of an outline that GUGiK's entries cover."""
    west, south, east, north = GUGIK_BOX
    for item in api_get(page, f"/map/footprints?bbox={WORLD}&limit=5000")["items"]:
        geometry = item["geometry"]
        if geometry["type"] != "Polygon":
            continue
        lons = [point[0] for point in geometry["coordinates"][0]]
        lats = [point[1] for point in geometry["coordinates"][0]]
        lon, lat = (min(lons) + max(lons)) / 2, (min(lats) + max(lats)) / 2
        if west < lon < east and south < lat < north:
            return lon, lat
    raise AssertionError("no outline lies in Poland")


def position(page: Page) -> tuple[str, str]:
    """Return the map's centre and zoom as its address keeps them."""
    query = query_of(page)
    return query["center"], query["zoom"]


def wait_asked(server: TileServer, what: str) -> None:
    """Wait until a tile server has been asked for tiles."""
    deadline = time.monotonic() + WAIT_S
    while not server.tiles():
        assert time.monotonic() < deadline, f"no tile of {what} was asked"
        time.sleep(0.1)


def test_basemap_button_top_right_lists_the_catalogue_then_own_then_none(
    serve: Serve, tab: Tab
) -> None:
    """„Podkład mapy” top right offers the copies in order, the own, then none."""
    with copies() as tiles:
        served = serve(online(tiles))
        page = open_session(tab, served)
        document = page.goto(f"{served.base}/?view=map")
        button = basemap_button(page)
        expect(button).to_have_attribute("aria-expanded", "false")
        corner = button.bounding_box()
        frame = map_box(page)
        dialog = open_basemaps(page)
        expect(button).to_have_attribute("aria-expanded", "true")
        expect(dialog.get_by_role("heading", name=CONTROL)).to_be_visible()
        expect(labels(page)).to_have_text(OFFERED)
        expect(dialog.get_by_role("radio")).to_have_count(len(OFFERED))
        expect(radio(page, OPENFREEMAP)).to_be_checked()
        expect(page.locator("nogat-basemaps")).not_to_have_attribute("remember", "none")
        tab.settle()

    # MapLibre's top-right corner: the button 10 px inside the map's edges.
    assert corner is not None
    right = frame["x"] + frame["width"]
    assert right - corner["width"] - 20 <= corner["x"] <= right - corner["width"]
    assert frame["y"] <= corner["y"] <= frame["y"] + 20
    assert document is not None
    policy = document.headers["content-security-policy"]
    origins = [server.origin for server in tiles.servers]
    assert policy_origins(policy, "img-src") == origins
    assert policy_origins(policy, "connect-src") == origins
    assert not any(provider in policy for provider in PROVIDERS)
    assert remembered(page) is None
    foreign = tab.foreign_requests(served.base)
    assert all(url.startswith(tuple(f"{o}/" for o in origins)) for url in foreign)
    tab.assert_clean()


def test_basemap_dialog_closes_by_esc_and_a_click_outside_and_gives_the_focus_back(
    serve: Serve, tab: Tab
) -> None:
    """Esc or a click beside the dialog closes it unchanged; the button has the focus."""
    with copies() as tiles:
        served = serve(online(tiles))
        page = open_session(tab, served)
        page.goto(f"{served.base}/?view=map")
        button = basemap_button(page)
        frame = map_box(page)

        dialog = open_basemaps(page)
        expect(radio(page, OPENFREEMAP)).to_be_focused()
        page.keyboard.press("Escape")
        expect(dialog).to_be_hidden()
        expect(button).to_be_focused()
        expect(button).to_have_attribute("aria-expanded", "false")

        open_basemaps(page)
        page.mouse.click(frame["x"] + 40, frame["y"] + frame["height"] / 2)
        expect(dialog).to_be_hidden()
        expect(button).to_be_focused()
        expect(radio(page, OPENFREEMAP)).to_be_checked()
        expect(credit(page)).to_have_text(CREDITS[OPENFREEMAP])
        tab.settle()

    assert remembered(page) is None
    tab.assert_clean()


def test_basemap_default_drawn_within_the_csp_with_the_catalogues_credit(
    serve: Serve, tab: Tab
) -> None:
    """OpenFreeMap's copy is drawn with Polish names and the catalogue's credit."""
    with copies() as tiles:
        served = serve(online(tiles))

        def glyphs(part: str) -> str:
            return f"{served.base}{GLYPHS}{part}.pbf"

        page = open_session(tab, served)
        page.goto(f"{served.base}/?view=map")
        expect(credit(page)).to_have_text(CREDITS[OPENFREEMAP])
        deadline = time.monotonic() + WAIT_S
        while not {glyphs(POLISH), glyphs(GEORGIAN)} <= set(tab.requests):
            assert time.monotonic() < deadline, "the base map's names were not laid out"
            page.wait_for_timeout(100)
        page.wait_for_timeout(500)
        requested = list(tiles.vector.requests)
        others = [list(server.requests) for server in tiles.servers[1:]]

    assert requested[0].path == TILEJSON_PATH
    assert tiles.vector.tiles()
    assert others == [[], [], []]
    assert {request.referer for request in requested} == {None}
    assert {request.origin for request in requested} <= {served.base, None}
    foreign = tab.foreign_requests(served.base)
    assert all(url.startswith(f"{tiles.vector.origin}/") for url in foreign)
    # „Lwów” of name:pl, not the local „Львів”.
    assert glyphs(CYRILLIC) not in tab.requests
    expect(credit(page).get_by_role("link")).to_have_text(
        ["OpenFreeMap", "OpenMapTiles", "OpenStreetMap"]
    )
    expect(credit(page).get_by_role("link", name="OpenStreetMap")).to_have_attribute(
        "href", "https://www.openstreetmap.org/copyright"
    )
    # The TileJSON's own words are never shown.
    tilejson_credit = re.sub(r"<[^>]+>", "", TILEJSON_ATTRIBUTION)
    expect(page.get_by_text(tilejson_credit)).to_have_count(0)
    # At 1440 px the credit is shown whole, never folded.
    control = page.locator(".maplibregl-ctrl-attrib")
    expect(control).not_to_have_class(re.compile(r"\bmaplibregl-compact\b"))
    expect(credit(page)).to_be_visible()
    expect(page.locator(".map-failure")).to_have_count(0)
    expect(page.get_by_text(FAILED)).to_have_count(0)
    tab.assert_clean()


def test_basemap_switch_draws_under_the_data_and_none_asks_nothing(
    serve: Serve, tab: Tab, tmp_path: Path
) -> None:
    """A switch draws GUGiK's copy under the outlines, in place; none asks nothing.

    The map is centred on an outline: its pixel there shows the outlines'
    blue over the background without a base map, and over GUGiK's grey tiles
    once they are drawn, so the base map lies under the data.
    """
    store = make_store(tmp_path / "store", slots=24, seed=7)
    with copies() as tiles:
        served = serve(online(tiles, stores=(zespol(store.root),)))
        page = open_map(tab, served)
        lon, lat = outline_middle(page)
        tab.settle()
        # A link naming the store keeps its position: the map stays on the outline.
        centred = f"store=zespol&center={lon:.5f},{lat:.5f}&zoom=12"
        page.goto(f"{served.base}/?view=map&{centred}")
        expect(counter(page)).to_have_text(LOADED)
        expect(credit(page)).to_have_text(CREDITS[OPENFREEMAP])
        wait_still(page)
        view = position(page)
        box = map_box(page)
        middle = (box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)

        choose(page, NO_BASEMAP)
        expect(credit(page)).to_have_text("")
        bare = steady(page, middle, tinted, "the outlines on the background")
        choose(page, GUGIK_OSM)
        expect(credit(page)).to_have_text(CREDITS[GUGIK_OSM])
        wait_asked(tiles.osm, GUGIK_OSM)
        drawn = steady(
            page,
            middle,
            lambda colour: tinted(colour) and colour[0] <= bare[0] - 10,
            "the outlines over GUGiK's grey",
        )
        kept = position(page)

        choose(page, NO_BASEMAP)
        expect(credit(page)).to_have_text("")
        page.wait_for_timeout(500)
        asked = tiles.asked()
        drag(page, middle)
        wait_still(page)
        moved = position(page)
        page.wait_for_timeout(500)
        still = tiles.asked()

    assert drawn != bare
    assert kept == view
    assert moved != view
    assert still == asked
    assert remembered(page) == "none"
    expect(page.locator(".map-note")).to_have_count(0)
    tab.assert_clean()


def test_basemap_choice_is_kept_in_the_browser_across_a_reload(
    serve: Serve, tab: Tab
) -> None:
    """The browser keeps the chosen base map, „bez podkładu” too, and opens on it."""
    with copies() as tiles:
        served = serve(online(tiles))
        page = open_session(tab, served)
        page.goto(f"{served.base}/?view=map")
        expect(radio(page, OPENFREEMAP)).to_be_checked()

        choose(page, GUGIK_ORTHO)
        chosen = remembered(page)
        tab.settle()
        page.reload()
        expect(radio(page, GUGIK_ORTHO)).to_be_checked()
        expect(radio(page, OPENFREEMAP)).not_to_be_checked()

        choose(page, NO_BASEMAP)
        none = remembered(page)
        tab.settle()
        page.reload()
        expect(radio(page, NO_BASEMAP)).to_be_checked()
        tab.settle()

    assert (chosen, none) == ("gugik-ortho", "none")
    tab.assert_clean()


def test_settings_mode_step_narrows_basemaps_and_a_remembered_one_falls_back(
    serve: Serve, tab: Tab, tmp_path: Path
) -> None:
    """Unticking an entry in „Tryb pracy” takes it off the map; copies and own stay.

    The browser still keeps the orthophoto chosen before; no longer offered,
    the map opens on the default.
    """
    store = make_store(tmp_path / "store", slots=24, seed=7)
    with copies() as tiles:
        settings = online(tiles, stores=(zespol(store.root),))
        served = serve(settings)
        page = open_session(tab, served)
        page.goto(f"{served.base}/?view=map")
        choose(page, GUGIK_ORTHO)
        tab.settle()

        page.goto(f"{served.base}/?view=setup&step=mode")
        boxes = {label: page.get_by_role("checkbox", name=label) for label in CATALOGUE}
        for label, box in boxes.items():
            expect(box).to_be_checked()
            expect(box).to_have_accessible_description(CREDITS[label])
        own = f"{OWN} ({OWN_CREDIT}), {BROKEN} ({BROKEN_CREDIT})"
        expect(page.get_by_text(re.compile(rf"\b{re.escape(own)}$"))).to_be_visible()
        boxes[GUGIK_ORTHO].uncheck()
        page.get_by_role("button", name="Dalej").click()
        with page.expect_navigation():
            page.get_by_role("button", name="Zapisz ustawienia").click()
        expect(page.get_by_text("Zapisano ustawienia.")).to_be_visible()
        saved = served.settings()
        tab.settle()

        document = page.goto(f"{served.base}/?view=map")
        narrowed = [OPENFREEMAP, GUGIK_OSM, OWN, BROKEN, NO_BASEMAP]
        expect(labels(page)).to_have_text(narrowed)
        expect(radio(page, OPENFREEMAP)).to_be_checked()
        tab.settle()

    assert saved.basemaps == ("openfreemap", "gugik-osm")
    assert saved.basemap_mirrors == settings.basemap_mirrors
    assert saved.basemap_extra == settings.basemap_extra
    assert remembered(page) == "gugik-ortho"
    assert document is not None
    origins = policy_origins(document.headers["content-security-policy"], "img-src")
    assert origins == [tiles.vector.origin, tiles.osm.origin, tiles.own.origin]
    tab.assert_clean()


def test_basemap_offline_has_no_button_and_the_legend_says_why(
    serve: Serve, engine_tab: Tab
) -> None:
    """Offline the copies and own base maps stay unused: no button, no request."""
    with copies() as tiles:
        served = serve(online(tiles).model_copy(update={"offline": True}))
        page = open_session(engine_tab, served)
        document = page.goto(f"{served.base}/?view=map")
        offline = page.locator("nogat-map-legend > section[data-part='offline']")
        expect(offline).to_have_text(
            "Tryb offline: bez podkładu i bez zapytań poza Archiwistę."
        )
        page.wait_for_timeout(1000)
        engine_tab.settle()

    assert document is not None
    policy = document.headers["content-security-policy"]
    assert "img-src 'self' data: blob:;" in policy
    assert "connect-src 'self';" in policy
    assert tiles.asked() == [0, 0, 0, 0]
    assert engine_tab.foreign_requests(served.base) == []
    expect(basemap_button(page)).to_have_count(0)
    expect(page.get_by_role("radiogroup")).to_have_count(0)
    engine_tab.assert_clean()


def test_basemap_that_does_not_answer_is_marked_and_another_can_be_chosen(
    serve: Serve, tab: Tab, tmp_path: Path
) -> None:
    """A TileJSON that is not there: the mark, the note, the data; then another."""
    store = make_store(tmp_path / "store", slots=24, seed=7)
    with copies() as tiles:
        served = serve(online(tiles, stores=(zespol(store.root),)))
        page = open_map(tab, served)
        expect(credit(page)).to_have_text(CREDITS[OPENFREEMAP])
        outlines = counter(page).inner_text()

        choose(page, BROKEN)
        expect(entry_row(page, BROKEN)).to_contain_text(FAILED)
        expect(page.locator(".map-note")).to_have_text(NOTE)
        # Nothing switches by itself: the choice stays, the map shows its
        # background and its data.
        expect(radio(page, BROKEN)).to_be_checked()
        expect(credit(page)).to_have_text("")
        expect(counter(page)).to_have_text(outlines)
        broken = [request.path for request in tiles.own.requests]

        choose(page, GUGIK_OSM)
        expect(credit(page)).to_have_text(CREDITS[GUGIK_OSM])
        wait_asked(tiles.osm, GUGIK_OSM)
        expect(page.locator(".map-note")).to_have_count(0)
        expect(entry_row(page, BROKEN)).to_contain_text(FAILED)
        expect(entry_row(page, GUGIK_OSM)).not_to_contain_text(FAILED)
        wait_still(page)

    assert broken == ["/brak"]
    expect(page.locator(".map-failure")).to_have_count(0)
    tab.assert_clean()


def test_basemap_tilejson_with_tiles_elsewhere_is_refused_before_any_tile(
    serve: Serve, tab: Tab
) -> None:
    """A copy's TileJSON naming tiles on another origin: a note, no such request."""
    with copies() as tiles:
        served = serve(online(tiles))
        page = tab.page
        foreign = "https://other.example.invalid/planet/{z}/{x}/{y}.pbf"
        tilejson = {
            "tilejson": "3.0.0",
            "tiles": [f"{tiles.vector.origin}/planet/{{z}}/{{x}}/{{y}}.pbf", foreign],
        }
        page.route(
            tiles.vector.tilejson,
            lambda route: route.fulfill(
                status=200,
                content_type="application/json",
                headers={"Access-Control-Allow-Origin": "*"},
                body=json.dumps(tilejson),
            ),
        )
        open_session(tab, served)
        page.goto(f"{served.base}/?view=map")
        expect(page.locator(".map-note")).to_have_text(NOTE)
        expect(entry_row(page, OPENFREEMAP)).to_contain_text(FAILED)
        expect(radio(page, OPENFREEMAP)).to_be_checked()
        expect(page.locator(".maplibregl-canvas")).to_be_visible()
        page.wait_for_timeout(500)

    assert tiles.vector.tiles() == []
    assert all("other.example.invalid" not in url for url in tab.requests)
    tab.assert_clean()


def test_basemap_sheet_legend_and_credit_on_a_phone(serve: Serve, tab: Tab) -> None:
    """At 390 px a sheet from the bottom, the folded legend in reach, the credit folds.

    At the map's first view the credit is open across the map's foot, and the
    legend, folded, stands above it: its button is the topmost element where a
    finger presses it (question 10 of the plan of 0.9.0, Nogat issue #6). The
    fold a person chooses is kept in the browser.
    """
    with copies() as tiles:
        served = serve(online(tiles))
        page = tab.page
        page.set_viewport_size(PHONE)
        open_session(tab, served)
        page.goto(f"{served.base}/?view=map")
        control = page.locator(".maplibregl-ctrl-attrib")
        expect(credit(page)).to_have_text(CREDITS[OPENFREEMAP])
        expect(control).to_have_class(re.compile(r"\bmaplibregl-compact-show\b"))
        expect(credit(page)).to_be_visible()

        legend = page.locator(".maplibregl-ctrl-bottom-left nogat-map-legend")
        fold = legend.get_by_role("button", name="Legenda", exact=True)
        expect(legend).to_have_attribute("folded", "")
        expect(fold).to_have_attribute("aria-expanded", "false")
        expect(fold).to_be_in_viewport()
        folded, opened = fold.bounding_box(), control.bounding_box()
        assert folded is not None
        topmost = page.evaluate(FOLD_ON_TOP, [folded["x"] + 8, folded["y"] + 8])
        fold.click()
        expect(fold).to_have_attribute("aria-expanded", "true")
        fold.click()
        expect(fold).to_have_attribute("aria-expanded", "false")
        kept = page.evaluate(LEGEND_FOLD)

        dialog = open_basemaps(page)
        sheet = dialog.bounding_box()
        dialog.get_by_role("button", name="Zamknij", exact=True).click()
        expect(dialog).to_be_hidden()
        expect(basemap_button(page)).to_be_focused()
        choose(page, GUGIK_OSM)
        expect(credit(page)).to_have_text(CREDITS[GUGIK_OSM])
        wait_asked(tiles.osm, GUGIK_OSM)
        expect(control).to_have_class(re.compile(r"\bmaplibregl-compact-show\b"))

        box = map_box(page)
        drag(page, (box["x"] + box["width"] / 2, box["y"] + box["height"] / 3))
        expect(control).not_to_have_class(re.compile(r"\bmaplibregl-compact-show\b"))
        expect(credit(page)).to_be_hidden()
        dropped = fold.bounding_box()
        toggle = control.locator(".maplibregl-ctrl-attrib-button")
        expect(toggle).to_have_attribute("title", CREDIT_BUTTON)
        toggle.click()
        expect(control).to_have_class(re.compile(r"\bmaplibregl-compact-show\b"))
        expect(credit(page)).to_be_visible()
        expect(credit(page)).to_have_text(CREDITS[GUGIK_OSM])
        width = page.evaluate("() => document.documentElement.scrollWidth")

    # The folded legend above the open credit, then at the map's foot once it folds.
    assert opened is not None and dropped is not None
    assert folded["y"] + folded["height"] <= opened["y"]
    assert topmost
    assert dropped["y"] > folded["y"]
    assert kept == "folded"
    # The sheet: the window's width, its bottom edge the window's.
    assert sheet is not None
    assert abs(sheet["x"]) < 1 and abs(sheet["width"] - PHONE["width"]) < 1
    assert abs(sheet["y"] + sheet["height"] - PHONE["height"]) < 1
    assert width <= PHONE["width"]
    tab.assert_clean()

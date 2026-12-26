"""The stations of an Obserwator product on the map (ADR-045).

A product of the producer ``obserwator`` shows its stations in place of outlines:
a point's tooltip names the station, its type and river and labels every
variable of the chosen dataset; far stations at a low zoom form a neutral
cluster that zooms in on a click, stations at one position spread around it
until ``Esc``, and above the limit the grid's cells fit on a click. These
are drawn on the WebGL canvas, so they run in Chromium. Beside the canvas,
in Chromium and Firefox (whose headless build has no WebGL2: the map says
so, and the view still counts the stations of the view it would show), the
legend names the three shapes and five fills, the counter of stations
without a position equals ``counts.unlocated`` and opens the Catalog with
``location=none``, and the "Kolor punktów" and dataset chips change the
address and the next request. The view's one strip under the map shows S
and P of the IMGW-PIB lines and the catalog's G with the stations of the
view and their positions (Nogat DEV §20, DEV-20.5); its dialog lists every
line, byte for byte those of ``GET /map/stations``.
"""

import json
import re
from collections.abc import Callable
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlsplit

import pytest
from playwright.sync_api import Locator, Page, Request, Response, Route, expect

from tests.fixtures.browser import FIREFOX_KNOWN_CRASH, Served, Tab
from tests.fixtures.provider_lines import (
    GUGIK_PRG,
    IMGW_PROCESSED,
    IMGW_SOURCE,
    IMGW_TERMS_HYDRO,
    IMGW_TERMS_PUBLIC_DATA,
)
from tests.fixtures.station_browser import (
    SOURCES,
    STORE,
    WORLD,
    address,
    api,
    dialog_lines,
    expect_tooltip,
    hover_until,
    mercator_lat,
    open_session,
    query_of,
    screen_point,
    station_settings,
    strip_lines,
    wait_still,
)

Serve = Callable[..., Served]
Stores = Callable[[str], Path]

DAILY = "pl.imgw.hydro_daily"
CZ_DAILY = "cz.chmu.hydro_daily"
STATIONS = re.compile(r"/api/v1/map/stations\?")
LOADED = re.compile(r"\bstacj\w* w widoku|Brak stacji w widoku")
LEGEND = (
    "wodowskaz",
    "stacja klimatologiczna albo synoptyczna",
    "posterunek opadowy",
    "ciągły — wartość w każdej znanej jednostce",
    "luki — braki w znanych latach",
    "częściowy — zaczyna się albo kończy w zakresie lat",
    "brak danych — znane lata bez wartości",
    "nieznane — żaden rok zakresu nie jest znany",
    "skupisko: liczba stacji, bez koloru pokrycia",
)


def counter(page: Page) -> Locator:
    """Return the counter of stations in the view."""
    return page.locator(".map-count")


def tooltip(page: Page) -> Locator:
    """Return the tooltip of the map."""
    return page.locator(".map-tooltip")


def open_stations(page: Page, served: Served, **params: str) -> None:
    """Open the map of a station product; wait for its stations."""
    page.goto(address(served, view="map", **params))
    expect(counter(page)).to_have_text(LOADED)


def located(page: Page) -> list[dict[str, Any]]:
    """Return the located stations of the store, of every kind."""
    items: list[dict[str, Any]] = api(page, f"/map/stations?bbox={WORLD}")["items"]
    return items


def between(first: dict[str, Any], second: dict[str, Any]) -> tuple[float, float]:
    """Return the position of two stations' cluster: their Mercator middle."""
    lon = (float(first["longitude"]) + float(second["longitude"])) / 2
    return lon, mercator_lat(float(first["latitude"]), float(second["latitude"]))


def test_the_tooltip_of_a_water_gauge_names_it_and_leaves_its_variables_to_the_card(
    serve: Serve, tab: Tab, obserwator_store: Stores, tmp_path: Path
) -> None:
    """Centred on the water gauge: its name, type, river and code, no labels."""
    # Arrange
    served = serve(station_settings(obserwator_store("complete"), tmp_path))
    page = open_session(tab, served)
    query = f"/map/stations?bbox={WORLD}&dataset={DAILY}&kind=hydro"
    (gauge,) = api(page, query)["items"]
    centre = f"{gauge['longitude']},{gauge['latitude']}"

    # Act
    open_stations(page, served, product="hydro", center=centre, zoom="9")

    # Assert
    expect(counter(page)).to_have_text("1 stacja w widoku")
    expect_tooltip(
        page,
        screen_point(page, gauge["longitude"], gauge["latitude"]),
        tooltip(page),
        "Raba Górna"
        "wodowskaz · Raba"
        f"{gauge['station_code']} · IMGW-PIB"
        "Kliknij, aby otworzyć kartę stacji",
    )
    tab.assert_clean()


def test_all_products_draw_the_stations_of_every_kind_without_a_fill(
    serve: Serve, tab: Tab, obserwator_store: Stores, tmp_path: Path
) -> None:
    """„Pokaż wszystko” shows the stations beside the outlines (Chromium)."""
    # Arrange
    served = serve(station_settings(obserwator_store("complete"), tmp_path))
    page = open_session(tab, served)
    query = f"/map/stations?bbox={WORLD}&dataset={DAILY}&kind=hydro"
    (gauge,) = api(page, query)["items"]
    centre = f"{gauge['longitude']},{gauge['latitude']}"

    # Act: a link naming the store keeps its position (a position alone frames all).
    with page.expect_response(lambda response: bool(STATIONS.search(response.url))):
        page.goto(
            address(
                served, view="map", show="all", store=STORE, center=centre, zoom="9"
            )
        )
    point = screen_point(page, gauge["longitude"], gauge["latitude"])

    # Assert
    expect_tooltip(page, point, tooltip(page), re.compile("Raba Górna"))
    stations = page.locator("nogat-map-legend > section[data-part='stations']")
    expect(stations).to_contain_text("stacja dowolnego typu, bez koloru pokrycia")
    tab.assert_clean()


def test_far_stations_at_a_low_zoom_form_a_cluster_that_zooms_in(
    serve: Serve, tab: Tab, obserwator_store: Stores, tmp_path: Path
) -> None:
    """Raba Górna and Warszawa at zoom 2 are one cluster; a click zooms in."""
    # Arrange
    served = serve(station_settings(obserwator_store("complete"), tmp_path))
    page = open_session(tab, served)
    lon, lat = between(*located(page))
    open_stations(page, served, product="stations", center=f"{lon},{lat}", zoom="2")

    # Act
    hover_until(page, screen_point(page, lon, lat), tooltip(page))
    shown = tooltip(page).inner_text()
    page.mouse.click(*screen_point(page, lon, lat))
    expect(page).not_to_have_url(re.compile(r"[?&]zoom=2(\.00)?(&|$)"))
    wait_still(page)

    # Assert
    assert "2 stacje w skupisku" in shown
    assert float(query_of(page)["zoom"]) > 2
    expect(counter(page)).to_have_text("2 stacje w widoku")
    tab.assert_clean()


def test_stations_at_one_position_spread_around_their_cluster(
    serve: Serve, tab: Tab, obserwator_store: Stores, tmp_path: Path
) -> None:
    """A cluster that cannot fall apart spreads its stations until ``Esc``."""
    # Arrange
    served = serve(station_settings(obserwator_store("complete"), tmp_path))
    page = open_session(tab, served)
    first, second = located(page)
    lon, lat = float(first["longitude"]), float(first["latitude"])

    def one_position(route: Route) -> None:
        # Both stations, wherever the view is, at the first one's position.
        url = re.sub(r"bbox=[^&]+", f"bbox={WORLD}", route.request.url)
        answer = route.fetch(url=url)
        body = answer.json()
        for item in body["items"]:
            item["longitude"], item["latitude"] = lon, lat
        route.fulfill(response=answer, body=json.dumps(body))

    page.route("**/api/v1/map/stations?*", one_position)
    open_stations(page, served, product="stations", center=f"{lon},{lat}", zoom="9")
    centre = screen_point(page, lon, lat)
    hover_until(page, centre, tooltip(page))
    clustered = tooltip(page).inner_text()

    # Act
    page.mouse.click(*centre)
    above = (centre[0], centre[1] - 34)
    hover_until(page, above, tooltip(page).filter(has_text="IMGW-PIB"))
    spread = tooltip(page).inner_text()
    page.keyboard.press("Escape")
    expect(tooltip(page)).to_have_count(0)
    # The spread drawn again would show its tooltip on the next move there.
    page.wait_for_timeout(300)
    page.mouse.move(above[0] + 1, above[1])
    page.wait_for_timeout(300)

    # Assert
    assert "2 stacje w skupisku" in clustered
    assert any(item["name"] in spread for item in (first, second))
    expect(tooltip(page)).to_have_count(0)
    assert float(query_of(page)["zoom"]) == 9
    tab.assert_clean()


def test_above_the_limit_the_cells_are_drawn_and_fit_on_click(
    serve: Serve, tab: Tab, obserwator_store: Stores, tmp_path: Path
) -> None:
    """``limit=1``: the grid's cells are neutral circles that fit on a click."""
    # Arrange
    served = serve(station_settings(obserwator_store("complete"), tmp_path))
    page = open_session(tab, served)
    lon, lat = between(*located(page))

    def limit_one(route: Route) -> None:
        url = re.sub(r"([?&])limit=\d+", r"\g<1>limit=1", route.request.url)
        route.continue_(url=url)

    answers: list[Response] = []
    page.on("response", lambda response: answers.append(response))
    page.route("**/api/v1/map/stations?*", limit_one)
    open_stations(page, served, product="stations", center=f"{lon},{lat}", zoom="5")
    expect(counter(page)).to_contain_text("siatka zagęszczenia")
    # The longer counter may wrap the bar: the map is asked again at its new size.
    wait_still(page)
    page.wait_for_load_state("networkidle")
    drawn = [answer for answer in answers if STATIONS.search(answer.url)]
    view = drawn[-1].json()
    cell = view["cells"][0]
    middle = (
        (cell["min_lon"] + cell["max_lon"]) / 2,
        (cell["min_lat"] + cell["max_lat"]) / 2,
    )

    # Act
    hover_until(page, screen_point(page, *middle), tooltip(page))
    shown = tooltip(page).inner_text()
    page.mouse.click(*screen_point(page, *middle))
    wait_still(page)

    # Assert
    assert view["aggregated"] is True
    assert f"{cell['count']} stacja w tej komórce" in shown
    query = query_of(page)
    centre_lon, centre_lat = (float(value) for value in query["center"].split(","))
    assert cell["min_lon"] <= centre_lon <= cell["max_lon"]
    assert cell["min_lat"] <= centre_lat <= cell["max_lat"]
    assert float(query["zoom"]) > 5
    tab.assert_clean()


@pytest.mark.parametrize("engine_tab", ["chromium", FIREFOX_KNOWN_CRASH], indirect=True)
def test_legend_counter_and_chips_stand_beside_the_map(
    serve: Serve, engine_tab: Tab, obserwator_store: Stores, tmp_path: Path
) -> None:
    """Shapes and fills by text, the unlocated counter, "Kolor punktów", datasets."""
    # Arrange
    served = serve(station_settings(obserwator_store("complete_pl_cz"), tmp_path))
    page = open_session(engine_tab, served)
    answer = api(page, "/stations/datasets")
    datasets = [item["dataset"] for item in answer["items"] if item["kind"] == "hydro"]
    query = f"/map/stations?bbox={WORLD}&dataset={DAILY}&kind=hydro"
    counts = api(page, query)["counts"]
    open_stations(page, served, product="hydro")
    legend = page.locator("nogat-map-legend > section[data-part='stations']")
    colours = page.get_by_role("group", name="Kolor punktów")
    unlocated = page.get_by_role("link", name=re.compile("bez położenia"))

    def of_daily(request: Request) -> bool:
        asked = parse_qs(urlsplit(request.url).query)
        return bool(STATIONS.search(request.url)) and asked.get("dataset") == [DAILY]

    # Act
    expect(legend.locator(".nogat-legend-row").last).to_contain_text(LEGEND[-1])
    rows = [
        text.strip() for text in legend.locator(".nogat-legend-row").all_inner_texts()
    ]
    colours.get_by_role("button", name="przepływ", exact=True).click()
    coloured = query_of(page)
    with page.expect_response(lambda response: of_daily(response.request)):
        page.get_by_role("button", name="Dane hydrologiczne dobowe", exact=True).click()
    rechosen = query_of(page)
    expect(unlocated).to_have_text(
        re.compile(rf"^{counts['unlocated']} stacj\w* bez położenia")
    )
    unlocated.click()

    # Assert
    assert datasets == [CZ_DAILY, DAILY]
    # A row is its symbol (the cluster's count) and its text.
    assert all(any(row.endswith(text) for row in rows) for text in LEGEND), rows
    assert coloured["color"] == "Q"
    assert (rechosen["dataset"], "color" in rechosen) == (DAILY, False)
    assert counts["unlocated"] > 0
    expect(page).to_have_url(re.compile(r"[?&]view=catalog(&|$)"))
    catalog = query_of(page)
    assert (catalog["location"], catalog["product"]) == ("none", "hydro")
    engine_tab.assert_clean()


def test_map_screen_station_lines_stand_in_a_strip_under_the_map(
    serve: Serve, engine_tab: Tab, obserwator_store: Stores, tmp_path: Path
) -> None:
    """Raba Górna in the view: S, P and G in the strip under the map, all behind."""
    # Arrange
    served = serve(station_settings(obserwator_store("complete"), tmp_path))
    page = open_session(engine_tab, served)
    query = f"/map/stations?bbox={WORLD}&dataset={DAILY}&kind=hydro"
    view = api(page, query)
    (gauge,) = view["items"]
    centre = f"{gauge['longitude']},{gauge['latitude']}"

    # Act
    open_stations(page, served, product="hydro", center=centre, zoom="9")
    expect(counter(page)).to_have_text("1 stacja w widoku")
    strip = page.locator(".map-view").locator(SOURCES)
    shown = strip_lines(strip)
    full = dialog_lines(strip)
    pane = page.locator(".map-pane").bounding_box()
    box = strip.bounding_box()

    # Assert
    assert shown == [IMGW_SOURCE, IMGW_PROCESSED, "Źródło: GUGiK (PRG)"]
    assert full == [*view["attribution"], *view["terms_notice"]]
    assert full == [
        IMGW_SOURCE,
        IMGW_PROCESSED,
        GUGIK_PRG,
        IMGW_TERMS_PUBLIC_DATA,
        IMGW_TERMS_HYDRO,
    ]
    expect(page.locator(SOURCES)).to_have_count(1)
    assert pane is not None and box is not None
    assert box["y"] >= pane["y"] + pane["height"]
    engine_tab.assert_clean()

"""Nogat's tokens and the dark theme in Chromium on a real server (A-ADR-068).

A browser that prefers the dark scheme (``color_scheme="dark"``) gets the tokens'
dark theme at once: the page, the top bar with Archiwista's mark and the guide.
„Motyw” in the top bar goes from the system's theme to the light one, the dark
one and back; the choice is kept in the browser (``nogat-theme``) and
``theme-init.js`` sets it again before the first paint of the next page. The map
repaints its background and its data layers at each change, which the pixel at
its middle shows: the outlines' blue over the base map's grey, in the colours
of the theme shown.
"""

import time
from collections.abc import Callable, Iterator
from itertools import pairwise
from pathlib import Path

import pytest
from playwright.sync_api import Browser, Locator, Page, expect

from tests.e2e.test_map import (
    LOADED,
    WORLD,
    api_get,
    counter,
    map_box,
    offline_settings,
    open_map,
    wait_still,
)
from tests.fixtures.basemap_pages import pixel
from tests.fixtures.browser import VIEWPORT, Served, Tab
from tests.fixtures.make_store import make_store

Serve = Callable[..., Served]

KEY = "nogat-theme"
THEME = "Motyw: {}"
# The tokens' page background in each theme, and `--tool-archiwista` of the dark one
# as computed (nogat/tokens.css).
BG = {"light": "#faf8f8", "dark": "#0d1117"}
TOOL_DARK = "rgb(127, 191, 174)"
# Installed before any page script: when ``<html>`` got ``data-theme`` and what it held
# when ``<body>`` was parsed.
THEME_AT_START = """
window.__themeSet = null;
window.__themeAtBody = undefined;
new MutationObserver(() => {
  const theme = document.documentElement.dataset.theme ?? null;
  if (window.__themeSet === null && theme) window.__themeSet = performance.now();
  if (window.__themeAtBody === undefined && document.body) window.__themeAtBody = theme;
}).observe(document, { attributes: true, childList: true, subtree: true });
"""
START = """() => ({
  set: window.__themeSet,
  atBody: window.__themeAtBody,
  paint: performance.getEntriesByName("first-paint")[0]?.startTime ?? null,
})"""
TOKEN = (
    "(name) => getComputedStyle(document.documentElement).getPropertyValue(name).trim()"
)
BACKGROUND = "(node) => getComputedStyle(node).backgroundColor"
# The colours the map takes, as the page computes them now (red, green, blue).
MAP_COLOURS = """() => {
  const probe = document.createElement("span");
  document.body.append(probe);
  const read = (value) => {
    probe.style.color = value;
    return getComputedStyle(probe).color.match(/[\\d.]+/g).slice(0, 3).map(Number);
  };
  const colours = {
    footprint: read("var(--map-footprint)"),
    ground: read("var(--nogat-basemap-bg)"),
  };
  probe.remove();
  return colours;
}"""
# map/canvas.js: an outline's fill, not under the pointer.
FILL_OPACITY = 0.1
WAIT_S = 30


@pytest.fixture
def dark_tab(chromium: Browser) -> Iterator[Tab]:
    """Yield a recording Chromium page of a browser that prefers the dark scheme."""
    context = chromium.new_context(
        viewport=VIEWPORT,
        locale="pl-PL",
        timezone_id="Europe/Warsaw",
        color_scheme="dark",
    )
    recorded = Tab(context.new_page())
    recorded.watch()
    yield recorded
    context.close()


def theme_button(page: Page, theme: str) -> Locator:
    """Return „Motyw” of the top bar while it names ``theme`` („systemowy”, …)."""
    return page.get_by_role("banner").get_by_role("button", name=THEME.format(theme))


def token(page: Page, name: str) -> str:
    """Return a token as the page's ``<html>`` computes it."""
    value: str = page.evaluate(TOKEN, name)
    return value


def lone_outline_centre(page: Page) -> tuple[float, float]:
    """Return the middle of an outline that no other outline covers there."""
    rings = [
        item["geometry"]["coordinates"][0]
        for item in api_get(page, f"/map/footprints?bbox={WORLD}&limit=5000")["items"]
        if item["geometry"]["type"] == "Polygon"
    ]

    def inside(point: tuple[float, float], ring: list[list[float]]) -> bool:
        x, y = point
        crossings = 0
        for (x1, y1), (x2, y2) in pairwise(ring):
            if (y1 > y) != (y2 > y) and x < x1 + (y - y1) * (x2 - x1) / (y2 - y1):
                crossings += 1
        return crossings % 2 == 1

    for ring in rings:
        lons = [point[0] for point in ring]
        lats = [point[1] for point in ring]
        centre = ((min(lons) + max(lons)) / 2, (min(lats) + max(lats)) / 2)
        if sum(inside(centre, other) for other in rings) == 1:
            return centre
    raise AssertionError("every outline's middle lies under another")


def steady(page: Page, point: tuple[float, float], wanted: tuple[int, ...]) -> None:
    """Wait until the colour at a point is ``wanted``, each channel within 3."""
    deadline = time.monotonic() + WAIT_S
    while True:
        colour = pixel(page, *point)
        if all(abs(a - b) <= 3 for a, b in zip(colour, wanted, strict=True)):
            return
        assert time.monotonic() < deadline, f"{colour} is not {wanted}"
        page.wait_for_timeout(200)


def outline_over_ground(page: Page) -> tuple[int, ...]:
    """Return the colour of an outline's fill over the base map's grey, as drawn now."""
    colours = page.evaluate(MAP_COLOURS)
    return tuple(
        round(FILL_OPACITY * fill + (1 - FILL_OPACITY) * ground)
        for fill, ground in zip(colours["footprint"], colours["ground"], strict=True)
    )


def test_a_browser_that_prefers_dark_gets_the_dark_tokens_and_the_mark(
    serve: Serve, dark_tab: Tab
) -> None:
    """The tokens' dark ``--bg``, no ``data-theme``, the mark at 24 px and the name."""
    # Arrange
    served = serve()
    page = dark_tab.page

    # Act
    page.goto(served.token_url())
    expect(page.get_by_role("heading", name="Pierwsze uruchomienie")).to_be_visible()
    mark = page.locator(".topbar .brand-mark")

    # Assert
    assert token(page, "--bg") == BG["dark"]
    assert page.evaluate("document.documentElement.dataset.theme") is None
    expect(theme_button(page, "systemowy")).to_be_visible()
    expect(mark).to_have_attribute("src", "/static/nogat/marks/archiwista.svg")
    assert mark.evaluate("(image) => image.complete && image.naturalWidth > 0")
    box = mark.bounding_box()
    assert box is not None and (box["width"], box["height"]) == (24, 24)
    name = page.locator(".topbar .brand-name")
    expect(name).to_have_text("Archiwista")
    assert name.evaluate("(node) => getComputedStyle(node).color") == TOOL_DARK
    dark_tab.assert_clean()


def test_motyw_cycles_the_themes_and_the_choice_is_set_before_the_first_paint(
    serve: Serve, dark_tab: Tab
) -> None:
    """System, light, dark, system; a reload keeps the choice from its first paint."""
    # Arrange
    served = serve()
    page = dark_tab.page
    page.goto(served.token_url())
    expect(theme_button(page, "systemowy")).to_be_visible()

    # Act: light, kept across a reload.
    theme_button(page, "systemowy").click()
    expect(theme_button(page, "jasny")).to_be_visible()
    light = token(page, "--bg")
    page.add_init_script(THEME_AT_START)
    dark_tab.settle()
    page.reload()
    expect(theme_button(page, "jasny")).to_be_visible()
    start = page.evaluate(START)
    reloaded = token(page, "--bg")
    kept = page.evaluate(f"() => localStorage.getItem('{KEY}')")
    # Then dark and back to the system's.
    theme_button(page, "jasny").click()
    expect(theme_button(page, "ciemny")).to_be_visible()
    dark = (
        page.evaluate("document.documentElement.dataset.theme"),
        token(page, "--bg"),
    )
    theme_button(page, "ciemny").click()
    expect(theme_button(page, "systemowy")).to_be_visible()

    # Assert
    assert light == reloaded == BG["light"]
    assert kept == "light"
    assert start["atBody"] == "light"
    assert start["paint"] is not None and start["set"] < start["paint"]
    assert dark == ("dark", BG["dark"])
    assert page.evaluate("document.documentElement.dataset.theme") is None
    assert token(page, "--bg") == BG["dark"]
    assert page.evaluate(f"() => localStorage.getItem('{KEY}')") == "auto"
    dark_tab.assert_clean()


def test_a_change_of_theme_repaints_the_map_and_its_outlines(
    serve: Serve, dark_tab: Tab, tmp_path: Path
) -> None:
    """The pixel in an outline: its blue over the grey of each theme, as chosen."""
    # Arrange: the map on an outline that no other covers, the pointer away.
    store = make_store(tmp_path / "store", slots=24, seed=7)
    served = serve(offline_settings(store))
    page = open_map(dark_tab, served)
    lon, lat = lone_outline_centre(page)
    dark_tab.settle()
    page.goto(
        f"{served.base}/?view=map&show=all&store=zespol&center={lon:.5f},{lat:.5f}&zoom=12"
    )
    expect(counter(page)).to_have_text(LOADED)
    wait_still(page)
    box = map_box(page)
    middle = (box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
    page.mouse.move(1, 1)
    system = outline_over_ground(page)
    steady(page, middle, system)

    # Act
    theme_button(page, "systemowy").click()
    expect(theme_button(page, "jasny")).to_be_visible()
    light = outline_over_ground(page)
    steady(page, middle, light)
    theme_button(page, "jasny").click()
    expect(theme_button(page, "ciemny")).to_be_visible()
    dark = outline_over_ground(page)
    steady(page, middle, dark)

    # Assert
    assert dark == system
    assert min(light) > 180 and max(dark) < 90
    assert light[2] > light[0] and dark[2] > dark[0]
    dark_tab.assert_clean()


def test_the_guide_follows_the_system_and_the_chosen_theme(
    serve: Serve, dark_tab: Tab
) -> None:
    """``/guide`` is dark with the system, light once „Motyw” chose it."""
    # Arrange
    served = serve()
    page = dark_tab.page
    slide = page.locator(".g-slide:not(.g-dark)").first

    # Act
    page.goto(f"{served.base}/guide")
    dark = (token(page, "--bg"), slide.evaluate(BACKGROUND))
    page.goto(served.token_url())
    theme_button(page, "systemowy").click()
    expect(theme_button(page, "jasny")).to_be_visible()
    dark_tab.settle()
    page.goto(f"{served.base}/guide")
    light = (token(page, "--bg"), slide.evaluate(BACKGROUND))

    # Assert
    assert dark == (BG["dark"], "rgb(22, 27, 34)")
    assert light == (BG["light"], "rgb(255, 255, 255)")
    assert page.evaluate("document.documentElement.dataset.theme") == "light"
    dark_tab.assert_clean()

"""The base maps of a page in the interface tests (A-ADR-061).

Nogat's catalogue of base maps (``nogat-basemaps.json``) as a person meets
it: the legend's switcher ``<nogat-basemaps>``, a radiogroup „Podkład
kartograficzny” under „Podkłady kartograficzne”, the catalogue's entries by
their labels and credits, the note of a base map that does not answer, the
credit in MapLibre's attribution control and the choice the browser keeps
(``nogat-basemap``). ``pixel`` reads the colour the page shows at a point of
the screen, so a test sees what is drawn over what.
"""

import struct
import zlib

from playwright.sync_api import Locator, Page

# The catalogue's entries as the switcher labels them, in its order.
OPENFREEMAP = "OpenFreeMap szary"
GUGIK_OSM = "OSM GUGiK szary (tylko Polska)"
GUGIK_ORTHO = "Ortofotomapa GUGiK"
CATALOGUE = (OPENFREEMAP, GUGIK_OSM, GUGIK_ORTHO)
# Each entry's credit as the map's corner shows it (Nogat's B5).
CREDITS = {
    OPENFREEMAP: "OpenFreeMap © OpenMapTiles, dane © autorzy OpenStreetMap",
    GUGIK_OSM: "© autorzy OpenStreetMap, GUGiK",
    GUGIK_ORTHO: "Ortofotomapa © GUGiK",
}
GROUP = "Podkłady kartograficzne"
NAME = "Podkład kartograficzny"
NO_BASEMAP = "bez podkładu"
FAILED = "Podkład nie odpowiada"
NOTE = (
    "Podkład nie odpowiada — sprawdź połączenie albo wybierz inny podkład w "
    "legendzie mapy."
)
CREDIT_BUTTON = "Pokaż lub ukryj źródło podkładu"
STORAGE = "nogat-basemap"
_REMEMBERED = f"() => localStorage.getItem('{STORAGE}')"


def switcher(page: Page) -> Locator:
    """Return the legend's radiogroup of base maps."""
    basemaps = page.locator(".legend-basemaps")
    return basemaps.get_by_role("radiogroup", name=NAME, exact=True)


def radio(page: Page, label: str) -> Locator:
    """Return a base map's radio in the switcher, by its label alone."""
    return switcher(page).get_by_role("radio", name=label, exact=True)


def entry_row(page: Page, label: str) -> Locator:
    """Return a base map's row in the switcher: its radio, label and any mark."""
    rows = switcher(page).locator(".nogat-basemaps-entry")
    return rows.filter(has=page.get_by_text(label, exact=True))


def labels(page: Page) -> Locator:
    """Return the labels of the switcher's radios, in their order."""
    return switcher(page).locator(".nogat-basemaps-label")


def credit(scope: Page | Locator) -> Locator:
    """Return the words of the base map's credit in a map's attribution control."""
    return scope.locator(".maplibregl-ctrl-attrib-inner")


def remembered(page: Page) -> str | None:
    """Return the base map the browser keeps for the page's origin."""
    kept: str | None = page.evaluate(_REMEMBERED)
    return kept


def pixel(page: Page, x: float, y: float) -> tuple[int, int, int]:
    """Return the colour the page shows at a point of the screen.

    A screenshot of the one pixel is a PNG of one row with one pixel, 8 bits
    per channel: every filter of PNG predicts its bytes from zeros, so the
    bytes after the row's filter type are its colour.
    """
    png = page.screenshot(clip={"x": x, "y": y, "width": 1, "height": 1})
    at, data = 8, b""
    header = b""
    while at < len(png):
        (length,) = struct.unpack(">I", png[at : at + 4])
        kind, body = png[at + 4 : at + 8], png[at + 8 : at + 8 + length]
        if kind == b"IHDR":
            header = body
        elif kind == b"IDAT":
            data += body
        at += 12 + length
    width, height, depth, colours = struct.unpack(">IIBB", header[:10])
    assert (width, height, depth) == (1, 1, 8) and colours in (2, 6), header
    row = zlib.decompress(data)
    return row[1], row[2], row[3]

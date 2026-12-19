"""The base maps of a page in the interface tests (A-ADR-061).

Nogat's catalogue of base maps (``nogat-basemaps.json``) as a person meets
it: the map's button „Podkład mapy”, top right, whose dialog holds the kit's
switcher ``<nogat-basemaps>``, a radiogroup „Podkład kartograficzny”, with
the catalogue's entries by their labels and credits, the note of a base map
that does not answer, the credit in MapLibre's attribution control and the
choice the browser keeps (``nogat-basemap``). ``choose`` opens the dialog and
picks an entry as a person does; ``radio`` finds an entry's radio with the
dialog open or closed, so a test reads the base map shown without opening
it. ``pixel`` reads the colour the page shows at a point of the screen, so a
test sees what is drawn over what.
"""

import struct
import zlib

from playwright.sync_api import Locator, Page, expect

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
CONTROL = "Podkład mapy"
NAME = "Podkład kartograficzny"
NO_BASEMAP = "bez podkładu"
FAILED = "Podkład nie odpowiada"
NOTE = (
    "Podkład nie odpowiada — sprawdź połączenie albo wybierz inny podkład "
    "przyciskiem „Podkład mapy”."
)
CREDIT_BUTTON = "Pokaż lub ukryj źródło podkładu"
STORAGE = "nogat-basemap"
_REMEMBERED = f"() => localStorage.getItem('{STORAGE}')"


def basemap_button(scope: Page | Locator) -> Locator:
    """Return the button „Podkład mapy” in a map's top-right corner."""
    corner = scope.locator(".maplibregl-ctrl-top-right")
    return corner.get_by_role("button", name=CONTROL, exact=True)


def basemap_dialog(page: Page) -> Locator:
    """Return the open dialog „Podkład mapy” that holds the switcher."""
    return page.get_by_role("dialog", name=CONTROL, exact=True)


def open_basemaps(page: Page) -> Locator:
    """Open the dialog „Podkład mapy” by its button; return the dialog."""
    basemap_button(page).click()
    dialog = basemap_dialog(page)
    expect(dialog).to_be_visible()
    return dialog


def switcher(page: Page) -> Locator:
    """Return the switcher's radiogroup, with the dialog open or closed."""
    return page.locator("nogat-basemaps").get_by_role(
        "radiogroup", name=NAME, exact=True, include_hidden=True
    )


def entry_row(page: Page, label: str) -> Locator:
    """Return a base map's row in the switcher: its radio, label and any mark."""
    rows = switcher(page).locator(".nogat-basemaps-entry")
    return rows.filter(has=page.get_by_text(label, exact=True))


def radio(page: Page, label: str) -> Locator:
    """Return a base map's radio in the switcher, by its label, marked or not."""
    return entry_row(page, label).locator("input[type=radio]")


def choose(page: Page, label: str) -> None:
    """Choose a base map as a person does: the button, then its radio.

    A choice by the pointer closes the dialog, and the focus returns to the
    button.
    """
    dialog = open_basemaps(page)
    radio(page, label).click()
    expect(dialog).to_be_hidden()
    expect(radio(page, label)).to_be_checked()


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

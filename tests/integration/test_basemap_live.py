"""The catalogue's base maps really serve Archiwista's browsers (A-ADR-061).

The application sends ``Referrer-Policy: no-referrer``, so tile requests carry no
``Referer``. Some providers (tile.openstreetmap.org) then answer ``200`` with a
small "Access blocked" picture instead of the map; the entries of Nogat's
catalogue (``archiwista.basemaps.catalogue``) must not. MapLibre reads tiles and
a TileJSON with ``fetch`` from the page's origin, so they must allow it (CORS),
and every request must go to the entry's ``origin``: the page's CSP allows no
other, and the kit refuses a TileJSON whose tiles lie elsewhere.
"""

import gzip
import json
import urllib.request
from dataclasses import dataclass
from typing import Any

import pytest

from archiwista.basemaps import catalogue, origin

USER_AGENT = "Mozilla/5.0 (X11; Linux x86_64; rv:131.0) Gecko/20100101 Firefox/131.0"
APP_ORIGIN = "http://127.0.0.1:8090"
APP_REFERER = f"{APP_ORIGIN}/"
# A tile near Kraków.
TILE = {"z": 10, "x": 568, "y": 346}
MIN_TILE_BYTES = 10_000
# Source layers drawn by the kit's vector style (web/nogat/nogat-basemaps.js).
STYLE_LAYERS = {
    "boundary",
    "landuse",
    "place",
    "transportation",
    "water",
    "water_name",
    "waterway",
}


@dataclass(frozen=True)
class Answer:
    """A fetched resource.

    Parameters
    ----------
    status : int
        HTTP status of the response.
    content_type : str
        ``Content-Type`` header of the response.
    allow_origin : str or None
        ``Access-Control-Allow-Origin`` header of the response.
    body : bytes
        The body, gzip already undone.
    """

    status: int
    content_type: str
    allow_origin: str | None
    body: bytes


def _fetch(url: str, referer: str | None) -> Answer:
    """Fetch like MapLibre in the page, optionally with a ``Referer``.

    Parameters
    ----------
    url : str
        Address of a tile or a TileJSON.
    referer : str or None
        Value of the ``Referer`` header; ``None`` sends no header.

    Returns
    -------
    Answer
        Status, content type, CORS header and body of the response.
    """
    headers = {"User-Agent": USER_AGENT, "Origin": APP_ORIGIN}
    if referer is not None:
        headers["Referer"] = referer
    request = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(request, timeout=30) as response:
        body = response.read()
        return Answer(
            status=response.status,
            content_type=response.headers.get("Content-Type", ""),
            allow_origin=response.headers.get("Access-Control-Allow-Origin"),
            body=gzip.decompress(body) if body[:2] == b"\x1f\x8b" else body,
        )


def _entries(kind: str) -> list[dict[str, Any]]:
    """Return the catalogue's entries of a kind (``vector`` or ``raster``)."""
    return [entry for entry in catalogue() if entry["kind"] == kind]


def _tile(template: str) -> str:
    """Return the address of ``TILE`` in a tile template, as the map fills it."""
    for token, value in TILE.items():
        template = template.replace(f"{{{token}}}", str(value))
    return template


@pytest.mark.live
@pytest.mark.parametrize("entry", _entries("vector"), ids=lambda entry: entry["id"])
def test_vector_basemap_serves_tilejson_and_tiles_without_referer(
    entry: dict[str, Any],
) -> None:
    """The TileJSON and its tiles answer without a Referer, on the entry's origin."""
    # Act
    tilejson = _fetch(entry["url"], referer=None)
    document = json.loads(tilejson.body)
    template = document["tiles"][0]
    anonymous = _fetch(_tile(template), referer=None)
    referred = _fetch(_tile(template), referer=APP_REFERER)

    # Assert
    assert tilejson.status == 200
    assert tilejson.allow_origin in ("*", APP_ORIGIN)
    assert {layer["id"] for layer in document["vector_layers"]} >= STYLE_LAYERS
    assert origin(entry["url"]) == origin(template) == entry["origin"]
    assert anonymous.status == 200
    assert referred.status == 200
    assert anonymous.allow_origin in ("*", APP_ORIGIN)
    assert anonymous.body == referred.body
    assert len(anonymous.body) > MIN_TILE_BYTES
    assert "Kraków".encode() in anonymous.body


@pytest.mark.live
@pytest.mark.parametrize("entry", _entries("raster"), ids=lambda entry: entry["id"])
def test_raster_basemap_serves_tiles_without_referer(entry: dict[str, Any]) -> None:
    """Without a Referer each raster entry gives the same real tile as with one."""
    # Arrange
    url = _tile(entry["url"])

    # Act
    anonymous = _fetch(url, referer=None)
    referred = _fetch(url, referer=APP_REFERER)

    # Assert
    assert origin(url) == entry["origin"]
    assert anonymous.status == 200
    assert referred.status == 200
    assert anonymous.content_type.startswith("image/")
    assert anonymous.allow_origin in ("*", APP_ORIGIN)
    assert anonymous.body == referred.body
    assert len(anonymous.body) > MIN_TILE_BYTES

"""The map's base maps: Nogat's shared catalogue and a deployment's own (A-ADR-061).

Nogat's kit lists the base maps every GUI with a map shares in its catalogue
``nogat-basemaps.json``, copied byte for byte into ``web/nogat/`` (DEV-15.6,
DEV-15.15), in its order: ``openfreemap`` (OpenFreeMap's TileJSON drawn in the
kit's grey style, the default), ``gugik-osm`` and ``gugik-ortho`` (GUGiK's
OpenStreetMap base map and orthophoto, in Poland's box, never the default).
The settings (``config.AppSettings``) allow some of them (``basemaps``), serve
an allowed one from the deployment's copy (``basemap_mirrors``) and add the
deployment's own base maps (``basemap_extra``). This module reads the
catalogue once, writes the origin of an address as a browser writes it (the
page's check of an entry and the CSP compare it), turns a WMS address into a
tile template, and translates the ``basemaps`` an earlier Archiwista wrote: a
list of tables, which became ids of the catalogue and own base maps.
"""

import ipaddress
import json
import re
import unicodedata
from collections.abc import Mapping
from functools import cache
from pathlib import Path
from typing import Any, TypeGuard
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

CATALOGUE_FILE = (
    Path(__file__).resolve().parent / "web" / "nogat" / "nogat-basemaps.json"
)
"""The kit's catalogue of base maps (Nogat kit 1.4.1), package data."""
NO_BASEMAP = "none"
"""The switcher's value of „bez podkładu”: never the id of a base map."""
WMS_BOX = "{bbox-epsg-3857}"
"""The box of a tile in a WMS template, which the map fills."""
# The two base maps an earlier Archiwista built in, by their kind and address:
# a list of exactly these is unset now (every entry of the catalogue).
LEGACY_DEFAULTS = frozenset(
    {
        ("vector", "https://tiles.openfreemap.org/planet"),
        (
            "xyz",
            (
                "https://mapy.geoportal.gov.pl/wss/ext/OSM/BaseMap/wmts/osm_3857"
                "/GLOBAL_WEBMERCATOR/{z}/{x}/{y}.png"
            ),
        ),
    }
)
# The names of those two base maps, which a person's preference ``basemap``
# held, and the ids of their catalogue entries.
LEGACY_PREFERENCE_NAMES = {
    "OpenFreeMap szary": "openfreemap",
    "OSM GUGiK szary (tylko Polska)": "gugik-osm",
}
# The catalogue's kind of an earlier table's kind: a TileJSON is ``vector``, a
# tile template ``raster``; a WMS address is no entry's.
_LEGACY_KINDS = {"vector": "vector", "xyz": "raster"}
_LEGACY_KIND = "xyz"
_ID_LENGTH = 32
_ID_FALLBACK = "basemap"
_PORTS = {"http": 80, "https": 443}
# A host name as a browser keeps it in an origin (and a CSP source), or an IPv4 address.
_HOST = re.compile(r"[a-z0-9](?:[a-z0-9.-]*[a-z0-9])?")
TILE_PX = 256
# The GetMap parameters a WMS address gets unless it gives them itself.
_WMS_DEFAULTS = (
    ("SERVICE", "WMS"),
    ("REQUEST", "GetMap"),
    ("VERSION", "1.1.1"),
    ("STYLES", ""),
    ("FORMAT", "image/png"),
    ("TRANSPARENT", "TRUE"),
)
# The parameters of a tile, which the template sets itself.
_WMS_TILE_KEYS = frozenset({"SRS", "CRS", "BBOX", "WIDTH", "HEIGHT"})


@cache
def catalogue() -> tuple[dict[str, Any], ...]:
    """Return the entries of the kit's catalogue, in its order.

    Returns
    -------
    tuple of dict
        Each entry as the file has it: ``id``, ``label``, ``kind``, ``url``,
        ``origin``, ``minzoom``, ``maxzoom``, ``bounds``, ``grey``, ``default``,
        ``credit`` and ``blocks`` (Nogat's ``design/README.md``, "Basemaps").
        Shared by every caller: never changed.
    """
    document = json.loads(CATALOGUE_FILE.read_text(encoding="utf-8"))
    return tuple(document["entries"])


@cache
def catalogue_ids() -> tuple[str, ...]:
    """Return the ids of the catalogue's entries, in its order."""
    return tuple(str(entry["id"]) for entry in catalogue())


def catalogue_entry(entry_id: str) -> dict[str, Any] | None:
    """Return the catalogue's entry of ``entry_id``, or ``None``."""
    return next((entry for entry in catalogue() if entry["id"] == entry_id), None)


def origin(address: str) -> str | None:
    """Return the origin of an http or https address as a browser writes it.

    ``new URL(address).origin``: the scheme, the host in lower case (an IPv6
    address in brackets) and the port unless it is the scheme's own, so that
    the page's check of a base map's address against its origin
    (``nogat-basemaps.js``) and the CSP agree.

    Parameters
    ----------
    address : str
        An address of a base map: a TileJSON, a tile template or a WMS.

    Returns
    -------
    str or None
        The origin; ``None`` for another scheme, an address with white space
        or without a host, or a host that is no DNS name or IP address.
    """
    if any(char.isspace() for char in address):
        return None
    try:
        parts = urlsplit(address)
        host, port = parts.hostname, parts.port
    except ValueError:  # a port out of range, a bracket left open
        return None
    if parts.scheme not in _PORTS or not host:
        return None
    if ":" in host:
        try:
            ip = ipaddress.IPv6Address(host)
        except ValueError:
            return None
        # WHATWG's URL writes every piece in hex, an IPv4 address mapped into IPv6 too.
        mapped = ip.ipv4_mapped
        written = (
            ip.compressed
            if mapped is None
            else f"::ffff:{int(mapped) >> 16:x}:{int(mapped) & 0xFFFF:x}"
        )
        host = f"[{written}]"
    else:
        try:
            host = host.encode("idna").decode("ascii")
        except UnicodeError:
            return None
        if not _HOST.fullmatch(host):
            return None
    shown = "" if port is None or port == _PORTS[parts.scheme] else f":{port}"
    return f"{parts.scheme}://{host}{shown}"


def wms_template(address: str) -> str:
    """Return the GetMap template of 256 px EPSG:3857 tiles of a WMS address.

    The parameters the address gives are kept (``LAYERS``, say), ``SERVICE``,
    ``REQUEST``, ``VERSION`` (1.1.1), ``STYLES``, ``FORMAT`` (PNG) and
    ``TRANSPARENT`` are added where it gives none, and a tile's own ones are
    set: ``SRS`` (``CRS`` from version 1.3) ``EPSG:3857``, ``WIDTH`` and
    ``HEIGHT`` 256 and ``BBOX`` ``{bbox-epsg-3857}``, which the map fills.

    Parameters
    ----------
    address : str
        The WMS service's address, with or without parameters.

    Returns
    -------
    str
        The tile template, its braces left unencoded.
    """
    parts = urlsplit(address)
    given = [
        (key, value)
        for key, value in parse_qsl(parts.query, keep_blank_values=True)
        if key.upper() not in _WMS_TILE_KEYS
    ]
    named = {key.upper() for key, _ in given}
    given += [(key, value) for key, value in _WMS_DEFAULTS if key not in named]
    version = next(value for key, value in given if key.upper() == "VERSION")
    system = "CRS" if version.startswith("1.3") else "SRS"
    given += [(system, "EPSG:3857"), ("WIDTH", str(TILE_PX)), ("HEIGHT", str(TILE_PX))]
    query = urlencode(given)
    base = urlunsplit((parts.scheme, parts.netloc, parts.path or "/", query, ""))
    return f"{base}&BBOX={WMS_BOX}"


def is_legacy(value: object) -> TypeGuard[list[Mapping[str, object]]]:
    """Return whether ``basemaps`` is in an earlier Archiwista's form: tables."""
    return (
        isinstance(value, list)
        and bool(value)
        and all(isinstance(item, Mapping) for item in value)
    )


def translate_legacy(data: Mapping[str, object]) -> Mapping[str, object]:
    """Translate the ``basemaps`` an earlier Archiwista wrote, a list of tables.

    A list of exactly the two base maps it built in (``LEGACY_DEFAULTS``, by
    kind and address) becomes unset: every entry of the catalogue, the
    orthophoto included. Otherwise a table whose kind and address are those of
    a catalogue entry (a TileJSON a ``vector`` entry's, a tile template a
    ``raster`` entry's) becomes that entry's id in ``basemaps``, and every
    other table an own base map in ``basemap_extra``, after those already
    there: its ``id`` made from its name (lower-case ASCII, ``-`` between the
    words, at most 32 characters, made unique, never a catalogue id or
    ``none``) and its ``attribution`` its name when it had none, so that it
    keeps a credit.

    Parameters
    ----------
    data : Mapping[str, object]
        Parsed TOML or JSON settings.

    Returns
    -------
    Mapping[str, object]
        ``data`` itself when ``basemaps`` is not a list of tables, else a
        translated copy.
    """
    tables = data.get("basemaps")
    if not is_legacy(tables):
        return data
    translated = {key: value for key, value in data.items() if key != "basemaps"}
    given = [_address(table) for table in tables]
    if len(given) == len(LEGACY_DEFAULTS) and set(given) == LEGACY_DEFAULTS:
        return translated
    known = {
        (str(entry["kind"]), str(entry["url"])): str(entry["id"])
        for entry in catalogue()
    }
    present = data.get("basemap_extra")
    extra: list[object] = list(present) if isinstance(present, list) else []
    taken = {*catalogue_ids(), NO_BASEMAP}
    taken |= {
        str(item["id"]) for item in extra if isinstance(item, Mapping) and "id" in item
    }
    ids: list[str] = []
    for table, (kind, url) in zip(tables, given, strict=True):
        found = known.get((_LEGACY_KINDS.get(kind, ""), url))
        if found is not None:
            ids.append(found)
            continue
        name = table.get("name")
        identifier = _unique(_slug(name if isinstance(name, str) else ""), taken)
        taken.add(identifier)
        attribution = table.get("attribution")
        credit = attribution if isinstance(attribution, str) and attribution else name
        extra.append({**table, "id": identifier, "attribution": credit})
    translated["basemaps"] = list(dict.fromkeys(ids))
    if extra:
        translated["basemap_extra"] = extra
    return translated


def _address(table: Mapping[str, object]) -> tuple[str, str]:
    """Return an earlier table's kind (``xyz`` when it gave none) and address."""
    kind = table.get("kind", _LEGACY_KIND)
    url = table.get("url")
    return str(kind), url if isinstance(url, str) else ""


def _slug(name: str) -> str:
    """Return an id made from a name: lower-case ASCII words joined by ``-``."""
    text = unicodedata.normalize("NFKD", name.lower().replace("ł", "l"))
    ascii_text = text.encode("ascii", "ignore").decode("ascii")
    words = re.sub(r"[^a-z0-9]+", "-", ascii_text).strip("-")
    return words[:_ID_LENGTH].rstrip("-") or _ID_FALLBACK


def _unique(identifier: str, taken: set[str]) -> str:
    """Return ``identifier``, or it with its first free suffix (``-2``, ``-3`` …)."""
    found = identifier
    number = 1
    while found in taken:
        number += 1
        suffix = f"-{number}"
        found = identifier[: _ID_LENGTH - len(suffix)].rstrip("-") + suffix
    return found

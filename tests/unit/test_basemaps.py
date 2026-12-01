"""The origin and the WMS template of a base map's address (A-ADR-061).

The page compares a base map's address with the origin the server gives it,
and the CSP names that origin, so both must be written as a browser writes
``new URL(address).origin``. A WMS address becomes the tile template the map
fills with each tile's box.
"""

from urllib.parse import parse_qsl, urlsplit

import pytest

from archiwista.basemaps import origin, wms_template


@pytest.mark.parametrize(
    ("address", "expected"),
    [
        ("https://Tiles.Example.ORG/planet", "https://tiles.example.org"),
        ("https://tiles.example.org:443/planet", "https://tiles.example.org"),
        ("http://tiles.example.org:80/{z}/{x}/{y}.png", "http://tiles.example.org"),
        ("https://tiles.example.org:8443/planet", "https://tiles.example.org:8443"),
        ("http://[2001:DB8:0:0::1]:8080/wms", "http://[2001:db8::1]:8080"),
        ("https://żółw.example.pl/planet", "https://xn--w-uga1v8h.example.pl"),
    ],
    ids=["upper_case", "https_port", "http_port", "own_port", "ipv6", "idna"],
)
def test_basemaps_origin_written_as_a_browser_writes_it(
    address: str, expected: str
) -> None:
    """Lower-case host, IPv6 in brackets, IDNA, the scheme's own port left out."""
    assert origin(address) == expected


@pytest.mark.parametrize(
    "address",
    [
        "ftp://tiles.example.org/planet",
        "https:///planet",
        "https://tiles example.org/planet",
        "https://tiles.example.org:99999/planet",
        "tiles.example.org/{z}/{x}/{y}.png",
    ],
    ids=["scheme", "no_host", "white_space", "port_range", "relative"],
)
def test_basemaps_origin_none_for_an_address_no_browser_could_ask(address: str) -> None:
    """No origin: the setting is refused instead of a broken CSP source."""
    assert origin(address) is None


def test_basemaps_wms_template_keeps_layers_and_sets_the_tile() -> None:
    """The address's own parameters stay; its box, size and system become a tile's."""
    # Arrange
    address = (
        "https://wms.example.org/service?layers=Raster,Granice&FORMAT=image/jpeg"
        "&srs=EPSG:2180&BBOX=1,2,3,4&WIDTH=1024"
    )

    # Act
    template = wms_template(address)

    # Assert
    base, box = template.rsplit("&", 1)
    parts = urlsplit(base)
    parameters = parse_qsl(parts.query, keep_blank_values=True)
    assert box == "BBOX={bbox-epsg-3857}"
    assert f"{parts.scheme}://{parts.netloc}{parts.path}" == (
        "https://wms.example.org/service"
    )
    assert dict(parameters) == {
        "layers": "Raster,Granice",
        "FORMAT": "image/jpeg",
        "SERVICE": "WMS",
        "REQUEST": "GetMap",
        "VERSION": "1.1.1",
        "STYLES": "",
        "TRANSPARENT": "TRUE",
        "SRS": "EPSG:3857",
        "WIDTH": "256",
        "HEIGHT": "256",
    }
    assert len(parameters) == len(dict(parameters))


@pytest.mark.parametrize(
    ("version", "system"),
    [("1.3.0", "CRS"), ("1.1.1", "SRS")],
)
def test_basemaps_wms_template_names_the_system_as_its_version_does(
    version: str, system: str
) -> None:
    """WMS 1.3 reads ``CRS``, earlier versions ``SRS``: the other is never sent."""
    # Act
    template = wms_template(f"https://wms.example.org/?LAYERS=a&VERSION={version}")

    # Assert
    query = dict(parse_qsl(urlsplit(template.rsplit("&", 1)[0]).query))
    other = "SRS" if system == "CRS" else "CRS"
    assert query[system] == "EPSG:3857"
    assert other not in query
    assert query["VERSION"] == version

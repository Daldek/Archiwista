"""The start page's social preview and the favicon (Nogat DEV-15.3, DEV-15.18).

``create_app`` over Starlette's ``TestClient`` with the package's own interface
files: the start page's Open Graph tags with or without Archiwista's address in
``[nogat] gui``, the image they name, and the kit mark every page links as its
icon.
"""

import hashlib
import struct
from collections.abc import Callable, Iterator, Mapping
from html.parser import HTMLParser
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from archiwista.app import PREVIEW_TAGLINE, WEB_DIR, create_app
from archiwista.config import AppPaths, ConfigStore, SettingsService
from archiwista.index.schema import initialize
from archiwista.state import StateStore
from tests.fixtures.local_server import NoSources

PORT = 8090
BASE_URL = f"http://127.0.0.1:{PORT}"
ADDRESS = "https://archiwista.example/"
ICON = "/static/nogat/marks/archiwista.svg"
# Nogat's design/marks/archiwista.svg (the record web/nogat/nogat.json names it).
MARK_SHA256 = "5a163b2bb0470a6940b0039bada21193f6aef8f3b97ba5cd445960850e895293"
type Serve = Callable[[Mapping[str, str] | None], TestClient]
FIXED_TAGS = {
    "description": PREVIEW_TAGLINE,
    "og:type": "website",
    "og:site_name": "Archiwista",
    "og:title": "Archiwista",
    "og:description": PREVIEW_TAGLINE,
    "twitter:card": "summary_large_image",
}


class _Head(HTMLParser):
    """The ``<meta>`` tags of a page by ``property`` or ``name``, and its icons."""

    def __init__(self, text: str) -> None:
        super().__init__()
        self.tags: dict[str, str] = {}
        self.icons: list[str] = []
        self.feed(text)

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        values = dict(attrs)
        key = values.get("property") or values.get("name")
        if tag == "meta" and key and values.get("content") is not None:
            self.tags[key] = str(values["content"])
        if tag == "link" and values.get("rel") == "icon":
            self.icons.append(str(values.get("href")))


@pytest.fixture
def serve(tmp_path: Path) -> Iterator[Serve]:
    """Return a factory of clients of the application with the given ``gui``."""
    initialize(tmp_path / "index.sqlite")
    clients: list[TestClient] = []

    def client(gui: Mapping[str, str] | None) -> TestClient:
        app = create_app(
            port=PORT,
            settings=SettingsService(
                ConfigStore(tmp_path / "config.toml"), NoSources()
            ),
            paths=AppPaths(config_file=tmp_path / "config.toml", data_dir=tmp_path),
            state=StateStore(tmp_path / "state.sqlite"),
            registry=NoSources(),
            gui=gui,
        )
        started = TestClient(app, base_url=BASE_URL)
        clients.append(started.__enter__())
        return started

    yield client
    for started in clients:
        started.__exit__(None, None, None)


def test_app_start_page_names_its_address_from_nogat_gui(serve: Serve) -> None:
    """With its entry the page names its address, the query kept, the image there."""
    # Arrange
    client = serve({"archiwista": ADDRESS, "hydrolog": "https://hydrolog.example/"})

    # Act
    start = client.get("/?view=catalog&store=k%C5%82odzko")
    image = client.get("/static/nogat/og-image.png")

    # Assert
    head = _Head(start.text)
    assert start.status_code == 200
    assert start.headers["content-type"].startswith("text/html")
    assert start.headers["cache-control"] == "no-cache"
    assert "<!-- og:address -->" not in start.text
    url = "https://archiwista.example/?view=catalog&amp;store=k%C5%82odzko"
    assert f'<meta property="og:url" content="{url}">' in start.text
    assert head.tags == {
        **FIXED_TAGS,
        "viewport": "width=device-width, initial-scale=1",
        "og:url": "https://archiwista.example/?view=catalog&store=k%C5%82odzko",
        "og:image": "https://archiwista.example/static/nogat/og-image.png",
        "og:image:type": "image/png",
        "og:image:width": "1200",
        "og:image:height": "630",
        "og:image:alt": f"Archiwista, Nogat ecosystem: {PREVIEW_TAGLINE}",
    }
    assert _Head(client.get("/").text).tags["og:url"] == ADDRESS
    assert image.status_code == 200
    assert image.headers["content-type"] == "image/png"
    assert image.content[:8] == b"\x89PNG\r\n\x1a\n"
    assert struct.unpack(">II", image.content[16:24]) == (1200, 630)


def test_app_start_page_address_without_its_slash_is_joined(serve: Serve) -> None:
    """An entry without its final ``/`` is joined below itself, not beside."""
    # Arrange
    client = serve({"archiwista": "https://example.org/archiwista"})

    # Act
    tags = _Head(client.get("/").text).tags

    # Assert
    assert tags["og:url"] == "https://example.org/archiwista/"
    image = "https://example.org/archiwista/static/nogat/og-image.png"
    assert tags["og:image"] == image


@pytest.mark.parametrize(
    "gui",
    [
        None,
        {"hydrolog": "https://hydrolog.example/"},
        {"archiwista": "/archiwista/"},
    ],
    ids=["no-table", "other-gui-only", "path-on-this-host"],
)
def test_app_start_page_without_its_absolute_address_names_none(
    serve: Serve, gui: Mapping[str, str] | None
) -> None:
    """Without an absolute entry no tag names an address; the request's Host never."""
    # Arrange
    client = serve(gui)

    # Act
    start = client.get("/?view=catalog")

    # Assert
    tags = _Head(start.text).tags
    assert start.status_code == 200
    assert "<!-- og:address -->" not in start.text
    assert {key: tags[key] for key in FIXED_TAGS} == FIXED_TAGS
    assert not [key for key in tags if key.startswith(("og:url", "og:image"))]


def test_app_start_page_revalidates_its_filled_page(serve: Serve) -> None:
    """The ETag is the filled page's: the same query is ``304``, another is not."""
    # Arrange
    client = serve({"archiwista": ADDRESS})
    first = client.get("/?view=catalog")
    known = {"if-none-match": first.headers["etag"]}

    # Act
    again = client.get("/?view=catalog", headers=known)
    other = client.get("/?view=map", headers=known)

    # Assert
    assert again.status_code == 304
    assert again.headers["cache-control"] == "no-cache"
    assert other.status_code == 200
    assert _Head(other.text).tags["og:url"] == f"{ADDRESS}?view=map"


def test_app_pages_link_the_kit_mark_as_their_icon(serve: Serve) -> None:
    """The page and the guide link Nogat's mark; the old favicon is gone, unnamed."""
    # Arrange
    client = serve(None)

    # Act
    pages = [client.get("/"), client.get("/guide")]
    icon = client.get(ICON)
    old = client.get("/static/favicon.svg")

    # Assert
    assert [_Head(page.text).icons for page in pages] == [[ICON], [ICON]]
    assert icon.status_code == 200
    assert icon.headers["content-type"] == "image/svg+xml"
    assert hashlib.sha256(icon.content).hexdigest() == MARK_SHA256
    assert old.status_code == 404
    own = [
        path
        for path in WEB_DIR.rglob("*")
        if path.suffix in {".html", ".js", ".css"} and "vendor" not in path.parts
    ]
    assert [path for path in own if "favicon.svg" in path.read_text("utf-8")] == []

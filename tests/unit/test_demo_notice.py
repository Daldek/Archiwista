"""The notice of the demo mode comes from the deployment's file (A-ADR-074).

The blocks ``parse_notice`` gives, the file read at every visit, and what is gone from
the normal mode: Archiwista has no terms page and holds no text of one.
"""

import io
from pathlib import Path
from typing import Any

import httpx
import pytest

from archiwista.app import WEB_DIR
from archiwista.config import ConfigStore, SettingsService
from archiwista.demo.notice import (
    MAX_NOTICE_BYTES,
    DemoNoticeError,
    parse_notice,
    read_notice,
)
from archiwista.server import serve_main
from tests.fixtures.api_session import running_api
from tests.fixtures.demo_site import NOTICE, DemoFiles, demo_client, demo_files
from tests.fixtures.local_server import local_paths


def plain(text: str) -> dict[str, str | None]:
    """Return a span without a link."""
    return {"text": text, "href": None}


@pytest.fixture(scope="module")
def files(tmp_path_factory: pytest.TempPathFactory) -> DemoFiles:
    """Return the owner's files with the notice ``NOTICE``."""
    return demo_files(tmp_path_factory.mktemp("notice"))


def notice_of(response: httpx.Response) -> Any:
    """Return the notice of an answered visit."""
    assert response.status_code == 200, response.text
    return response.json()["demo"]["notice"]


def test_every_visit_reads_the_named_file(files: DemoFiles) -> None:
    """The notice is the file's, again at the second visit, and new once it changes."""
    with demo_client(files) as client:
        first = notice_of(client.get("/api/v1/session"))
        second = notice_of(client.get("/api/v1/session"))
        files.notice.write_text("Nowa treść", encoding="utf-8")
        try:
            changed = notice_of(client.get("/api/v1/session"))
        finally:
            files.notice.write_text(NOTICE, encoding="utf-8")

    assert first == second == parse_notice(NOTICE)
    assert first[0] == {
        "kind": "heading",
        "level": 1,
        "spans": [plain("Przykładowe demo")],
    }
    assert changed == [{"kind": "paragraph", "spans": [plain("Nowa treść")]}]


def test_the_notice_s_markdown_becomes_blocks() -> None:
    """Headings, quotes, lists, paragraphs over several lines, and links."""
    text = (
        "## Kontakt ##\r\nPierwsza linia\ndruga <https://example.org/a_b>.\n\n"
        "> cytat\n> dalej\nakapit\n"
        "- jeden\n  ciąg dalszy\n* [dwa](mailto:a@example.org)\n"
    )

    assert parse_notice(text) == [
        {"kind": "heading", "level": 2, "spans": [plain("Kontakt")]},
        {
            "kind": "paragraph",
            "spans": [
                plain("Pierwsza linia druga "),
                {"text": "https://example.org/a_b", "href": "https://example.org/a_b"},
                plain("."),
            ],
        },
        {"kind": "quote", "spans": [plain("cytat dalej")]},
        {"kind": "paragraph", "spans": [plain("akapit")]},
        {
            "kind": "list",
            "items": [
                [plain("jeden ciąg dalszy")],
                [{"text": "dwa", "href": "mailto:a@example.org"}],
            ],
        },
    ]


@pytest.mark.parametrize(
    "text",
    [
        "[x](javascript:alert)",
        "[x](JavaScript:alert)",
        "[x](data:text/html,a)",
        "[x](file:///etc/passwd)",
        "[x](//example.org)",
        "[x](/api/v1/session)",
        "[x](https:)",
        "[x](https://[bad)",
        "[x](mailto:nobody)",
        "<vbscript:x>",
        "<script>alert(1)</script>",
        "<img src=x onerror=alert(1)>",
        "&lt;b&gt;",
    ],
)
def test_markup_and_other_addresses_stay_text(text: str) -> None:
    """HTML and an address of another scheme are shown as they are written."""
    assert parse_notice(text) == [{"kind": "paragraph", "spans": [plain(text)]}]


def test_an_address_in_angle_brackets_is_a_link() -> None:
    """``<name@host>`` writes to it."""
    [block] = parse_notice("<demo@example.org>")

    assert block["spans"] == [
        {"text": "demo@example.org", "href": "mailto:demo@example.org"}
    ]


@pytest.mark.parametrize(
    "content", [None, b"", b" \n\n", b"\xff\xfe", b"x" * (MAX_NOTICE_BYTES + 1)]
)
def test_a_file_that_cannot_be_shown_is_refused(
    tmp_path: Path, content: bytes | None
) -> None:
    """A missing, empty, binary or huge file is no notice."""
    path = tmp_path / "notice.md"
    if content is not None:
        path.write_bytes(content)

    with pytest.raises(DemoNoticeError) as raised:
        read_notice(path)

    assert raised.value.details["reason"] == "demo_notice_unusable"


def test_a_visit_without_the_file_gets_nothing(files: DemoFiles) -> None:
    """A notice lost while the demo runs closes it, without naming the file."""
    files.notice.unlink()
    try:
        with demo_client(files) as client:
            response = client.get("/api/v1/session")
    finally:
        files.notice.write_text(NOTICE, encoding="utf-8")

    assert response.status_code == 500
    assert response.json()["code"] == "io_error"
    assert files.notice.name not in response.text


def test_the_demo_does_not_start_without_its_notice(
    files: DemoFiles, tmp_path: Path
) -> None:
    """``archiwista serve`` refuses, naming the file to its operator."""
    paths = local_paths(tmp_path)
    settings = ConfigStore(files.paths.config_file).load()
    gone = tmp_path / "gone.md"
    demo = settings.demo.model_copy(update={"notice": gone})
    ConfigStore(paths.config_file).save(settings.model_copy(update={"demo": demo}))
    err = io.StringIO()

    status = serve_main(paths, files.registry, io.StringIO(), err, port=0)

    assert status == 9
    assert str(gone) in err.getvalue()


def test_the_normal_mode_has_no_terms(tmp_path: Path) -> None:
    """No terms page is served or shipped, and the visit says nothing of a notice."""
    with running_api(local_paths(tmp_path)) as api:
        for address in ("/terms.html", "/regulamin.html", "/terms", "/regulamin"):
            assert api.client.get(address).status_code == 404, address
        methods = api.client.get("/api/v1/session/methods").json()

    assert methods["mode"] == "local"
    assert not list(WEB_DIR.rglob("*terms*"))


def test_settings_keep_the_notice_through_the_interface(files: DemoFiles) -> None:
    """A change of other settings writes the table ``[demo]`` back as it was."""
    store = ConfigStore(files.paths.config_file)
    service = SettingsService(store, files.registry)

    service.modify(lambda current: current.model_copy(update={"offline": True}))

    assert store.load().demo.notice == files.notice

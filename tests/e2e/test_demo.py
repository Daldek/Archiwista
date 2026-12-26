"""The demo mode in Chromium, on a real server (A-ADR-073).

Every visit opens with the deployment's notice (A-ADR-074), before the page asks for
anything else. A visitor then walks what the page offers: nothing asks for a
session, every request the page makes is one the server answers, and no control for a
change, a download or an account is on the page. ``demo_files`` gives the owner's
files, whose names and paths may stand nowhere in the page's text.
"""

import re
from collections.abc import Iterator

import pytest
from playwright.sync_api import Browser, Page, Response, ViewportSize, expect

from tests.fixtures.browser import VIEWPORT, Served, Tab
from tests.fixtures.demo_site import PROJECT, SET, DemoFiles, demo_files
from tests.fixtures.layer_store import SHEET_NW
from tests.fixtures.local_server import serving

PHONE: ViewportSize = {"width": 390, "height": 844}
# What the demo leaves out, by the words of its controls.
ACTIONS = re.compile(
    "Pobierz|Dodaj do projektu|Zgłoś|Prostokąt|Zbuduj|Potwierdź bieżącą|Porównaj z|"
    "Ustawienia|Zadania|Magazyn$|Konta|Dziennik|Sesja|Wyloguj"
)


@pytest.fixture(scope="module")
def files(tmp_path_factory: pytest.TempPathFactory) -> DemoFiles:
    """Return the owner's files, scanned once."""
    return demo_files(tmp_path_factory.mktemp("demo"), offline=True)


@pytest.fixture(scope="module")
def served(files: DemoFiles) -> Iterator[Served]:
    """Run ``archiwista serve`` in demo mode."""
    with serving(files.paths, registry=files.registry) as (server, _):
        yield Served(server, files.paths)


@pytest.fixture(params=["computer", "phone"])
def visitor(request: pytest.FixtureRequest, chromium: Browser) -> Iterator[Tab]:
    """Yield a browser that was never here, on a computer and on a phone."""
    context = chromium.new_context(
        viewport=VIEWPORT if request.param == "computer" else PHONE,
        locale="pl-PL",
        timezone_id="Europe/Warsaw",
    )
    recorded = Tab(context.new_page())
    recorded.watch()
    yield recorded
    context.close()


def enter(page: Page) -> None:
    """Read the notice a visit opens with and go on to the demo."""
    notice = page.get_by_role("region", name="Informacja o wersji demonstracyjnej")
    expect(notice.get_by_role("heading", name="Przykładowe demo")).to_be_visible()
    notice.get_by_role("button", name="Przejdź do demo").click()
    expect(notice).to_have_count(0)
    expect(page.locator(".boot")).to_have_count(0)


def assert_only_looks(page: Page, files: DemoFiles) -> None:
    """Check that no action is offered and nothing of the owner is written."""
    for role in ("button", "link"):
        expect(page.get_by_role(role, name=ACTIONS)).to_have_count(0)
    text = page.locator("body").inner_text()
    assert not [secret for secret in files.secrets if secret in text]
    page_fits = "() => document.documentElement.scrollWidth <= window.innerWidth"
    assert page.evaluate(page_fits)


def test_a_visitor_walks_the_demo(
    visitor: Tab, served: Served, files: DemoFiles
) -> None:
    """The set, its map, the catalog and a file card, without one refused request."""
    page = visitor.page
    refused: list[str] = []

    def answered(response: Response) -> None:
        if response.status >= 400:
            refused.append(f"{response.status} {response.url}")

    page.on("response", answered)

    page.goto(f"{served.base}/")
    enter(page)
    page.get_by_role("button", name="Pokaż wszystko").first.click()
    expect(page.get_by_role("status").filter(has_text="3 obrysy")).to_be_visible()
    assert_only_looks(page, files)

    navigation = page.get_by_role("navigation", name="Widoki")
    navigation.get_by_role("link", name="Zestaw").click()
    expect(page.get_by_role("heading", name=f"Zestaw {SET}")).to_be_visible()
    rows = page.get_by_role("table").get_by_role("row")
    expect(rows).to_have_count(4)
    assert_only_looks(page, files)

    navigation.get_by_role("link", name="Katalog").click()
    row = page.get_by_text(f"{SHEET_NW}.asc").first
    expect(row).to_be_visible()
    names = page.locator(".cat-rows .c-prod")
    expect(names.last).to_contain_text("Numeryczny model terenu")
    assert_only_looks(page, files)

    row.click()
    card = page.get_by_role("dialog")
    expect(card.get_by_role("heading", name=f"{SHEET_NW}.asc")).to_be_visible()
    expect(card.get_by_text("Podgląd")).to_be_visible()
    assert_only_looks(page, files)
    card.get_by_role("tab", name="Podgląd").click()
    expect(card.locator("img.pv-image")).to_be_visible()
    assert_only_looks(page, files)

    visitor.settle()
    assert refused == []
    assert visitor.foreign_requests(served.base) == []
    visitor.assert_clean()


def test_the_area_of_the_project_shows_the_years(
    visitor: Tab, served: Served, files: DemoFiles
) -> None:
    """„Pokaż na mapie” opens the area; its layers are drawn from the set."""
    page = visitor.page
    page.goto(f"{served.base}/?view=projects&project={PROJECT}")
    enter(page)
    page.get_by_role("main").get_by_role("link", name="Pokaż na mapie").click()
    expect(page.locator(".area-badge")).to_be_visible()

    page.goto(f"{page.url}&product=nmt&mode=fan")
    enter(page)

    expect(page.locator(".fan-pane")).to_contain_text("2023")
    assert_only_looks(page, files)
    visitor.settle()
    visitor.assert_clean()


@pytest.mark.parametrize("address", ["view=jobs", "view=setup", "view=accounts"])
def test_a_view_of_the_normal_mode_is_not_there(
    tab: Tab, served: Served, address: str
) -> None:
    """An address of another installation opens no view the demo leaves out."""
    tab.page.goto(f"{served.base}/?{address}")
    enter(tab.page)

    expect(tab.page.get_by_text("Nie ma widoku")).to_be_visible()


def test_every_visit_opens_with_the_notice(visitor: Tab, served: Served) -> None:
    """A second visit shows it again; nothing else is asked for before it is read."""
    page = visitor.page
    asked: list[str] = []
    page.on("request", lambda request: asked.append(request.url))

    for _ in range(2):
        asked.clear()
        page.goto(f"{served.base}/")
        expect(page.get_by_role("heading", name="Przykładowe demo")).to_be_visible()
        visitor.settle()
        api = [url for url in asked if "/api/" in url]
        assert [url.rsplit("/api/v1/")[1] for url in api] == [
            "session/methods",
            "session",
        ]
        link = page.get_by_role("link", name="warunki")
        expect(link).to_have_attribute("href", "https://example.org/warunki")
        enter(page)
        # what the page asks for once the notice is read belongs to this visit
        visitor.settle()

    page.get_by_role("button", name="Wersja demonstracyjna").click()
    window = page.get_by_role("dialog", name="Informacja o wersji demonstracyjnej")
    expect(window.get_by_text("Przykładowy Dostawca")).to_be_visible()
    window.get_by_role("button", name="Zamknij").click()
    expect(window).to_have_count(0)
    visitor.settle()
    visitor.assert_clean()


def test_a_notice_that_is_gone_closes_the_demo(
    tab: Tab, served: Served, files: DemoFiles
) -> None:
    """Without its notice the demo shows nothing, and not where the file was."""
    kept = files.notice.read_bytes()
    files.notice.unlink()
    try:
        tab.page.goto(f"{served.base}/")
        alert = tab.page.get_by_role("alert")
        expect(alert).to_contain_text("nie może teraz tego pokazać")
        assert files.notice.name not in alert.inner_text()
    finally:
        files.notice.write_bytes(kept)

"""A phone held upright, from the first load, in Chromium's mobile emulation.

An iPhone's browser (WebKit, whichever app) zooms the page in when a field
whose text is smaller than 16 px takes the focus, and keeps that zoom after
the field: the shell opened after the sign-in form wider than the screen,
its bottom navigation overflowing until a rotation reset the zoom. So on a
phone every field has 16 px text, and each view opens within the width of
the screen with all of the navigation on it; a computer's fields keep the
size of the text around them. The names of the views stay whole: an
administrator's further views stand in a menu under „Więcej”. That menu and
the account's open over the sheets of a view. The phone is Chromium's
emulation: Firefox has none, and WebKit is not among the engines of these
tests (``ENGINES``).
"""

import re
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any, Literal

import pytest
from playwright.sync_api import Browser, Locator, Page, ViewportSize, expect

from tests.e2e.test_map import offline_settings, wait_indexed
from tests.e2e.test_projects_view import served_store
from tests.fixtures.browser import Served, Tab
from tests.fixtures.make_store import make_store
from tests.fixtures.station_browser import (
    STORE,
    address,
    open_session,
    station_settings,
)
from tests.fixtures.team_pages import (
    expect_shell,
    fill_sign_in,
    open_sign_in,
    sign_in,
    signed_in,
)
from tests.fixtures.team_server import (
    ADMIN_ACCOUNT,
    ADMIN_PASSWORD,
    TeamServed,
    add_person,
)

type Theme = Literal["light", "dark"]
Serve = Callable[..., Served]
TeamServe = Callable[..., TeamServed]
TeamTab = Callable[..., Tab]

# An iPhone 15 upright (Playwright's „iPhone 15”: the page below the browser's bars).
PHONE: ViewportSize = {"width": 393, "height": 659}
# Narrower phones: a common one, and the narrowest in use.
NARROWER: tuple[ViewportSize, ...] = (
    {"width": 390, "height": 745},
    {"width": 360, "height": 640},
)
# Smallest text of a field that iOS does not zoom in on when it takes the focus.
LEGIBLE_PX = 16
# The shown fields one types or chooses in (a closed bottom sheet's are hidden),
# with the size of their text.
FIELDS = """
() => [...document.querySelectorAll("input, select, textarea")]
  .filter((field) => field.checkVisibility({ visibilityProperty: true })
    && !["checkbox", "radio", "range", "hidden"].includes(field.type))
  .map((field) => ({
    field: field.labels?.[0]?.textContent.trim()
      || field.getAttribute("aria-label") || field.name,
    px: parseFloat(getComputedStyle(field).fontSize),
  }))
"""
PASSWORD = "zielony-most-nad-Raba"
# How far the page reaches past the window, and the items of the navigation (the
# closed menu „Więcej” aside) outside it or with a name cut short.
WIDTH = """
() => ({
  overflow: document.documentElement.scrollWidth - innerWidth,
  outside: [...document.querySelectorAll('nav[aria-label="Widoki"] .rail-item')]
    .filter((item) => item.checkVisibility())
    .filter((item) => {
      const box = item.getBoundingClientRect();
      const name = item.querySelector("span");
      return box.left < 0 || box.right > innerWidth
        || name.scrollWidth > name.clientWidth;
    })
    .map((item) => item.textContent.trim()),
})
"""
# Of some elements those that reach past the window, with their edges [CSS px].
OUTSIDE = """
(elements) => elements
  .map((element) => ({ name: element.className || element.tagName,
    left: element.getBoundingClientRect().left,
    right: element.getBoundingClientRect().right }))
  .filter(({ left, right }) => left < 0 || right > innerWidth + 0.5)
"""
THEMES: tuple[Theme, ...] = ("light", "dark")
# The views of the navigation's bar, then those an administrator has under „Więcej”.
BAR = ["Mapa", "Katalog", "Projekty", "Zadania", "Magazyn", "Więcej"]
MORE = ["Ustawienia", "Konta", "Grupy", "Zgłoszenia", "Dziennik"]
# What shows each view has opened at its address.
VIEWS: dict[str, Callable[[Page], Locator]] = {
    "map": lambda page: page.get_by_role("button", name="Wybór", exact=True),
    "catalog": lambda page: page.get_by_role("grid", name="Lista plików katalogu"),
    "projects": lambda page: page.locator(".projects-table"),
}


@pytest.fixture
def phone(chromium: Browser) -> Iterator[Callable[..., Tab]]:
    """Yield ``phone(theme="light")``: a page of an emulated phone held upright."""
    contexts = []

    def new(theme: Theme = "light") -> Tab:
        context = chromium.new_context(
            viewport=PHONE,
            device_scale_factor=3,
            is_mobile=True,
            has_touch=True,
            locale="pl-PL",
            timezone_id="Europe/Warsaw",
            color_scheme=theme,
            ignore_https_errors=True,
        )
        contexts.append(context)
        recorded = Tab(context.new_page())
        recorded.watch()
        return recorded

    yield new
    for context in contexts:
        context.close()


def small_fields(page: Page) -> list[dict[str, Any]]:
    """Return the shown fields whose text iOS zooms in on."""
    fields: list[dict[str, Any]] = page.evaluate(FIELDS)
    return [field for field in fields if field["px"] < LEGIBLE_PX]


def assert_fits(page: Page) -> None:
    """Assert the page fits the window and names every item of its navigation."""
    assert page.evaluate(WIDTH) == {"overflow": 0, "outside": []}


@pytest.mark.parametrize("view", list(VIEWS))
def test_each_view_opens_on_a_phone_within_its_width(
    serve: Serve, phone: Callable[[], Tab], tmp_path: Path, view: str
) -> None:
    """Opened at its address upright, a view fits the screen; no field needs a zoom."""
    _, served = served_store(serve, tmp_path)
    tab = phone()
    page = tab.page
    page.goto(served.token_url())
    wait_indexed(page)

    page.goto(f"{served.base}/?view={view}")
    expect(VIEWS[view](page)).to_be_visible()

    assert_fits(page)
    if view == "catalog":
        expect(page.get_by_role("searchbox")).to_be_visible()
    assert small_fields(page) == []
    tab.assert_clean()


def test_a_phone_signs_in_and_opens_the_map_within_its_width(
    team_serve: TeamServe, phone: Callable[[], Tab], tmp_path: Path
) -> None:
    """The sign-in fields need no zoom; then the map and its panel fit the screen."""
    store = make_store(tmp_path / "store", slots=24, seed=7)
    served = team_serve(offline_settings(store))
    tab = phone()
    page = tab.page
    panel = page.get_by_role("complementary", name="Wybór")

    open_sign_in(page, served.origin)
    sign_in_small = small_fields(page)
    fill_sign_in(page, ADMIN_ACCOUNT, ADMIN_PASSWORD)
    sign_in(page)
    expect_shell(page)
    page.get_by_role("button", name="Wybór", exact=True).click()
    expect(panel).to_be_visible()

    assert sign_in_small == []
    assert page.evaluate(FIELDS) != []
    assert small_fields(page) == []
    assert_fits(page)
    tab.assert_clean()


@pytest.mark.parametrize("theme", THEMES)
def test_an_administrators_views_keep_their_names_on_a_phone(
    team_serve: TeamServe, phone: Callable[..., Tab], theme: Theme
) -> None:
    """Five views and „Więcej” in the bar; its menu names the others and opens one."""
    served = team_serve()
    tab = phone(theme)
    page = tab.page
    signed_in(page, served.origin, ADMIN_ACCOUNT, ADMIN_PASSWORD)
    navigation = page.get_by_role("navigation", name="Widoki")
    items = navigation.locator(".rail-item:visible > span:first-of-type")
    more = navigation.get_by_role("button", name="Więcej")

    # The first run's wizard takes the focus once it has loaded.
    expect(page.get_by_role("heading", name="Pierwsze uruchomienie")).to_be_focused()
    expect(items).to_have_text(BAR)
    assert_fits(page)
    more.click()
    expect(items).to_have_text([*BAR, *MORE])
    expect(navigation.get_by_role("link", name="Ustawienia")).to_be_focused()
    assert_fits(page)
    page.keyboard.press("Escape")
    expect(items).to_have_text(BAR)
    expect(more).to_be_focused()
    more.click()
    navigation.get_by_role("link", name="Dziennik").click()

    expect(page.get_by_role("heading", name="Dziennik działań")).to_be_visible()
    expect(items).to_have_text(BAR)
    expect(more).to_have_class(re.compile(r"\bactive\b"))
    assert_fits(page)
    tab.assert_clean()


@pytest.mark.parametrize("theme", THEMES)
def test_the_menus_open_over_a_projects_sheet_on_a_phone(
    team_serve: TeamServe, phone: Callable[..., Tab], tmp_path: Path, theme: Theme
) -> None:
    """With a project's sheet open the account menu and „Więcej” take a touch."""
    store = make_store(tmp_path / "store", slots=24, seed=7)
    served = team_serve(offline_settings(store))
    tab = phone(theme)
    page = tab.page
    sheet = page.get_by_role("complementary", name="Projekt")
    signed_in(page, served.origin, ADMIN_ACCOUNT, ADMIN_PASSWORD)
    wait_indexed(page)
    page.goto(f"{served.origin}/?view=projects")
    page.locator(".projects-table tbody tr").first.click()
    expect(sheet.get_by_role("button", name="Weryfikuj")).to_be_visible()

    page.get_by_role("button", name="Konto: ").click()
    page.get_by_role("button", name="Moje ścieżki…").tap()

    window = page.get_by_role("dialog", name="Moje ścieżki")
    expect(window).to_be_visible()
    window.get_by_role("button", name="Zamknij").click()
    expect(sheet).to_be_visible()
    page.get_by_role("button", name="Więcej").click()
    page.get_by_role("link", name="Ustawienia").tap()
    expect(page.get_by_role("heading", name="Ustawienia")).to_be_visible()
    tab.assert_clean()


def test_the_account_menu_opens_over_a_file_card_on_a_computer(
    team_serve: TeamServe, team_tab: TeamTab, tmp_path: Path
) -> None:
    """The file card stands under the account's button: its menu takes a click."""
    store = make_store(tmp_path / "store", slots=24, seed=7)
    served = team_serve(offline_settings(store))
    tab = team_tab()
    page = tab.page
    signed_in(page, served.origin, ADMIN_ACCOUNT, ADMIN_PASSWORD)
    wait_indexed(page)
    tab.settle()
    page.goto(f"{served.origin}/?view=catalog&product=nmt")
    page.locator(".cat-row:not(.head)").first.click()
    expect(page.locator(".file-card")).to_be_visible()

    page.get_by_role("button", name="Konto: ").click()
    page.get_by_role("button", name="Moje ścieżki…").click()

    expect(page.get_by_role("dialog", name="Moje ścieżki")).to_be_visible()
    tab.assert_clean()


def test_a_computer_keeps_its_fields_at_the_size_of_its_text(
    team_serve: TeamServe, team_tab: TeamTab
) -> None:
    """In a computer's window a sign-in field's text is the form's, not a phone's."""
    served = team_serve()
    page = team_tab().page

    open_sign_in(page, served.origin)
    sizes = page.get_by_label("Konto").evaluate(
        "(field) => [field.form, field].map((node) => getComputedStyle(node).fontSize)"
    )

    assert sizes[0] == sizes[1] != f"{LEGIBLE_PX}px"


def test_the_top_bar_of_an_account_with_applications_fits_every_phone(
    team_serve: TeamServe, phone: Callable[[], Tab], tmp_path: Path
) -> None:
    """The menu „Aplikacje” and a long account name leave „Filtry” its close button."""
    store = make_store(tmp_path / "store", slots=24, seed=7)
    gui = {
        name: f"https://{name}.example/" for name in ("hydrograf", "kartograf", "koga")
    }
    served = team_serve(offline_settings(store), gui=gui)
    add_person(served.paths, "ola", PASSWORD, name="Aleksandra Przykładowa-Nowakowska")
    tab = phone()
    page = tab.page
    signed_in(page, served.origin, "ola", PASSWORD)
    account = page.locator(".account-toggle")
    filters = page.get_by_role("complementary", name="Filtry")

    for size in (PHONE, *NARROWER):
        page.set_viewport_size(size)
        page.goto(f"{served.origin}/?view=catalog")
        page.get_by_role("button", name="Filtry", exact=True).click()
        close = filters.get_by_role("button", name="Zwiń panel „Filtry”")

        expect(close).to_be_in_viewport(ratio=1)
        expect(account).to_be_in_viewport(ratio=1)
        assert_fits(page)
        close.click()
        expect(filters).to_be_hidden()
    tab.assert_clean()


@pytest.mark.parametrize("view", ["compare", "card"])
def test_the_charts_of_stations_are_as_wide_as_a_phone(
    serve: Serve,
    phone: Callable[[], Tab],
    obserwator_store: Callable[[str], Path],
    tmp_path: Path,
    view: str,
) -> None:
    """Nothing of the comparison and of a card's chart starts or ends off the screen."""
    raba, other = f"{STORE}/IMGW/149190310", f"{STORE}/IMGW/149190311"
    served = serve(station_settings(obserwator_store("complete_pl_cz"), tmp_path))
    tab = phone()
    page = open_session(tab, served)
    part, params = {
        "compare": (
            ".scmp",
            {
                "view": "station-compare",
                "stations": f"{raba},{other}",
                "dataset": "pl.imgw.hydro_daily",
                "variable": "H",
            },
        ),
        "card": (".sch", {"view": "catalog", "product": "hydro", "station": raba}),
    }[view]

    page.goto(address(served, **params))
    expect(page.locator(f"{part} svg.nogat-chart-svg").first).to_be_visible()

    assert page.locator(f"{part} > *").evaluate_all(OUTSIDE) == []
    if view == "card":
        assert page.locator(f"{part} select").evaluate_all(OUTSIDE) == []
    tab.assert_clean()


def test_the_active_filters_of_stations_are_named(
    serve: Serve,
    phone: Callable[[], Tab],
    obserwator_store: Callable[[str], Path],
    tmp_path: Path,
) -> None:
    """A phone's closed panel shows them as chips: names, not keys, within its width."""
    served = serve(station_settings(obserwator_store("complete_pl_cz"), tmp_path))
    tab = phone()
    page = open_session(tab, served)

    page.goto(
        address(
            served,
            view="catalog",
            product="hydro",
            dataset="pl.imgw.hydro_daily",
            active="true",
            coverage="Q:continuous,Q:gaps,Q:partial,Q:no_data,Q:unknown",
        )
    )
    chips = page.get_by_role("group", name="Aktywne filtry").get_by_role("button")

    expect(chips.filter(has_text="Zbiór danych")).to_contain_text(
        "Dane hydrologiczne dobowe"
    )
    expect(chips.filter(has_text="Stacje")).to_contain_text("tylko czynne")
    expect(chips.filter(has_text="Filtry pokrycia")).to_contain_text(
        "przepływ: ciągły, "
    )
    assert chips.evaluate_all(OUTSIDE) == []
    tab.assert_clean()

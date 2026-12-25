"""Obserwator's two directories in the first-run wizard and the settings.

SPEC 5.8, A-ADR-056: the fields „Katalog surowy Obserwatora” (its raw root) and
„Katalog danych Obserwatora” (its data root) are offered while the source
``obserwator`` is available or the store already has an Obserwator directory;
Obserwator's two roots alone make a store, a root of the other kind is refused
at its field, without the package a first run shows no such field, and a raw
root saved earlier stays in the settings. A person without the role ``admin``
reads the settings without a control that changes them.
"""

import re
from collections.abc import Callable
from pathlib import Path
from urllib.parse import urlsplit

import pytest
from playwright.sync_api import Page, expect

from archiwista.config import AppSettings, StoreConfig
from archiwista.state import StateStore
from tests.e2e.test_jobs_view import session_url
from tests.fixtures.browser import Served, Tab
from tests.fixtures.local_server import local_paths
from tests.fixtures.make_store import make_store
from tests.fixtures.missing_package import hide_packages
from tests.fixtures.obserwator_roots import data_root, raw_root
from tests.fixtures.permissions import add_people, principal

Serve = Callable[..., Served]

RAW = "Katalog surowy Obserwatora"
DATA = "Katalog danych Obserwatora"


def open_shell(page: Page, url: str) -> None:
    """Open an address and wait for the shell of a started session."""
    page.goto(url)
    expect(page.get_by_role("navigation", name="Widoki")).to_be_visible()


def to_save_step(page: Page) -> None:
    """Walk from the stores step to the last one, which saves."""
    for _ in range(3):
        page.get_by_role("button", name="Dalej").click()


def test_wizard_saves_a_store_of_only_obserwators_two_roots(
    serve: Serve, tab: Tab, obserwator_store: Callable[[str], Path]
) -> None:
    """Obserwator's raw and data roots are enough; the scheduler indexes the store."""
    # Arrange
    pytest.importorskip("obserwator")
    store = obserwator_store("complete")
    served = serve()
    page = tab.page
    open_shell(page, served.token_url())
    expect(page.get_by_role("heading", name="Pierwsze uruchomienie")).to_be_visible()
    page.get_by_label("Nazwa", exact=True).fill("Dane IMGW")

    # Act
    page.get_by_role("button", name="Dalej").click()
    refused = page.get_by_text(
        "Wpisz pełną ścieżkę katalogu Kartografa, katalogu surowego Obserwatora albo "
        "katalogu danych Obserwatora."
    )
    expect(refused).to_be_visible()
    page.get_by_label(RAW, exact=True).fill(str(raw_root(store)))
    page.get_by_label(DATA, exact=True).fill(str(data_root(store)))
    to_save_step(page)
    summary = page.locator(".summary-store")
    expect(summary.locator(".path")).to_have_text(
        [
            f"Obserwator (katalog surowy): {raw_root(store)}",
            f"Obserwator (katalog danych): {data_root(store)}",
        ]
    )
    page.get_by_role("button", name="Zapisz i zindeksuj").click()
    expect(page.get_by_text("Zapisano ustawienia.")).to_be_visible()
    expect(page.get_by_text("Magazyn „Dane IMGW” zindeksowany")).to_be_visible(
        timeout=60_000
    )

    # Assert
    (saved,) = served.settings().stores
    assert (saved.kartograf, saved.obserwator, saved.obserwator_data) == (
        None,
        raw_root(store),
        data_root(store),
    )
    tab.assert_clean()


def test_wizard_refuses_obserwators_roots_entered_in_each_others_fields(
    serve: Serve, tab: Tab, obserwator_store: Callable[[str], Path]
) -> None:
    """The data root as the raw one and the reverse: each field says which it is."""
    # Arrange
    pytest.importorskip("obserwator")
    store = obserwator_store("complete")
    served = serve()
    page = tab.page
    open_shell(page, served.token_url())
    page.get_by_label("Nazwa", exact=True).fill("Dane IMGW")
    raw = page.get_by_label(RAW, exact=True)
    data = page.get_by_label(DATA, exact=True)
    raw.fill(str(data_root(store)))
    data.fill(str(raw_root(store)))
    to_save_step(page)

    # Act
    page.get_by_role("button", name="Zapisz i zindeksuj").click()

    # Assert
    expect(
        page.get_by_text("Ustawienia nie zostały zapisane — popraw zaznaczone pola.")
    ).to_be_visible()
    expect(raw).to_have_attribute("aria-invalid", "true")
    expect(raw).to_have_accessible_description(
        re.compile("to katalog danych Obserwatora")
    )
    expect(data).to_have_attribute("aria-invalid", "true")
    expect(data).to_have_accessible_description(
        re.compile("to katalog surowy Obserwatora")
    )
    assert served.settings().stores == ()
    tab.assert_clean()


def test_wizard_offers_no_obserwator_field_without_the_source(
    serve: Serve, tab: Tab, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A first run without Obserwator asks for Kartograf's directory only."""
    # Arrange
    hide_packages(monkeypatch, "obserwator")
    served = serve()
    page = tab.page
    open_shell(page, served.token_url())
    expect(page.get_by_role("heading", name="Pierwsze uruchomienie")).to_be_visible()

    # Act
    page.get_by_label("Nazwa", exact=True).fill("Zespół")
    page.get_by_role("button", name="Dalej").click()

    # Assert
    expect(page.get_by_label("Katalog Kartografa")).to_have_attribute(
        "aria-invalid", "true"
    )
    expect(page.get_by_text("Wpisz pełną ścieżkę katalogu Kartografa.")).to_be_visible()
    expect(page.get_by_label(RAW, exact=True)).to_have_count(0)
    expect(page.get_by_label(DATA, exact=True)).to_have_count(0)
    expect(page.locator(".source.bad")).to_contain_text("obserwator")
    tab.assert_clean()


def test_settings_are_read_only_without_the_role_admin(
    serve: Serve, tab: Tab, tmp_path: Path
) -> None:
    """Igor, without ``admin``, reads every step; nothing to change or to save."""
    # Arrange
    state = StateStore(local_paths(tmp_path).state_file)
    add_people(state)
    store = make_store(tmp_path / "store", slots=24, seed=7)
    config = StoreConfig(id="zespol", name="Zespół", kartograf=store.root, kind="local")
    served = serve(
        AppSettings(offline=True, stores=(config,), project_dirs=(store.projects_dir,))
    )
    url = session_url(served, principal(state, "other"))
    page = tab.page
    steps = page.get_by_role("list", name="Kroki kreatora")
    fields = page.locator(".wizard-form :is(input, select)")
    editable = page.locator(
        ".wizard-form :is(input:not([type=checkbox]):not([readonly]),"
        " input[type=checkbox]:enabled, select:enabled)"
    )

    # Act
    page.goto(f"{served.base}/?view=setup#{urlsplit(url).fragment}")

    # Assert: the role from the first step on, the values without a control to change.
    expect(page.get_by_role("heading", name="Ustawienia")).to_be_visible()
    expect(steps.get_by_role("button")).to_have_text(
        [re.compile("Magazyny$"), re.compile("Projekty$"), re.compile("Tryb pracy$")]
    )
    for shown in (
        page.get_by_label("Katalog Kartografa"),
        page.get_by_label("Katalog projektów 1"),
        page.get_by_label("Tryb offline"),
    ):
        expect(shown).to_be_visible()
        expect(
            page.get_by_text("Zmieniać ustawienia może administrator (rola admin).")
        ).to_be_visible()
        assert fields.count() > 0
        expect(editable).to_have_count(0)
        change = page.get_by_role("button", name=re.compile("^(Dodaj|Usuń)"))
        expect(change).to_have_count(0)
        if page.get_by_role("button", name="Dalej").count():
            page.get_by_role("button", name="Dalej").click()
    expect(page.get_by_role("button", name="Dalej")).to_have_count(0)

    # Act: the address of the step that saves.
    page.goto(f"{served.base}/?view=setup&step=save")

    # Assert
    expect(page.locator("[aria-current=step]")).to_contain_text("Magazyny")
    expect(page.get_by_role("button", name=re.compile("^Zapisz"))).to_have_count(0)
    tab.assert_clean()


def test_wizard_keeps_a_saved_obserwator_raw_root_while_its_source_is_missing(
    serve: Serve, tab: Tab, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """The saved raw root is shown, and saving the form does not drop it."""
    # Arrange
    store = make_store(tmp_path / "store", slots=24, seed=7)
    obserwator = tmp_path / "obserwator-raw"
    obserwator.mkdir()
    saved = AppSettings(
        offline=True,
        stores=(
            StoreConfig(
                id="zespol",
                name="Zespół",
                kartograf=store.root,
                obserwator=obserwator,
                kind="local",
            ),
        ),
    )
    hide_packages(monkeypatch, "obserwator")
    served = serve(saved)
    page = tab.page
    open_shell(page, served.token_url())
    page.goto(f"{served.base}/?view=setup")
    expect(page.get_by_role("heading", name="Ustawienia")).to_be_visible()

    # Act
    expect(page.get_by_label(RAW, exact=True)).to_have_value(str(obserwator))
    expect(page.get_by_label(DATA, exact=True)).to_have_value("")
    expect(page.locator(".source.bad")).to_contain_text("obserwator")
    to_save_step(page)
    page.get_by_role("button", name=re.compile("Zapisz ustawienia")).click()
    expect(page.get_by_text("Zapisano ustawienia.")).to_be_visible()

    # Assert
    assert served.settings() == saved
    tab.assert_clean()

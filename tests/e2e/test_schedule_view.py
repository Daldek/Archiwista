"""„Harmonogram” of „Zadania”: the download schedule in Chromium (A-ADR-065).

Archiwista serves an empty Obserwator raw root ``imgw`` offline, so nothing
can reach the network, with one entry written to its ``config.toml`` before
it starts: IMGW-PIB's nightly ``store sync`` at ``*-*-* 00:30:00 UTC``. The tab
„Harmonogram” lists it with its command line in the store's root, ``when`` in
Polish words and its next run in the browser's time. The computer's owner, an
administrator, pauses and resumes it, turns on „Nadrób pominięte…” in its form
(filled in from the entry, whose options come back unchanged), and „Uruchom
teraz” shows offline mode's refusal; through „Nowy wpis” they add a second
entry from a pasted command line with the pattern „Co tydzień w … o …”,
waiting for the first (an identifier the server refuses is said at its
field), and remove it after the question. Each change is in ``config.toml``,
and no job ran. A person without the role ``admin`` sees the table only. On a phone the
columns keep their width and the table says and shows that it scrolls. An
administrator without „zapis do magazynu” reads what „Uruchom teraz” needs. With
``ARCHIWISTA_SCREENSHOTS=<directory>`` the tab with both entries is kept as
``harmonogram.png``.
"""

import re
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from pathlib import Path
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo

import pytest
from playwright.sync_api import Locator, Page, ViewportSize, expect

from archiwista.config import AppSettings, ScheduleEntry, StoreConfig
from archiwista.state import StateStore
from tests.e2e.test_jobs_view import session_url, shot
from tests.e2e.test_pasted_command import action_jobs
from tests.fixtures.browser import Served, Tab
from tests.fixtures.local_server import local_paths
from tests.fixtures.permissions import add_people, principal

pytest.importorskip("obserwator")

Serve = Callable[..., Served]

STORE = "imgw"
NIGHT = "imgw-noc"
NIGHT_NAME = "IMGW-PIB: zbiory nocne"
WEEK = "imgw-tydzien"
WEEK_NAME = "IMGW-PIB: co tydzień"
WEEK_LINE = "obserwator store sync --datasets pl.imgw.hydro_daily --years 2024"
WEEKLY = "Sat *-*-* 07:00:00 Europe/Warsaw"
# The columns of the table, in their order.
COLUMNS = (
    "Nazwa",
    "Polecenie",
    "Kiedy",
    "Ostatnie uruchomienie",
    "Następne uruchomienie",
    "Stan",
)
PHONE: ViewportSize = {"width": 390, "height": 844}
SCROLL = "Przesuń tabelę w bok, aby zobaczyć pozostałe kolumny."
# How far the table reaches past its box, the page past the window, and the widths of
# its columns.
TABLE = """(table) => ({
  hidden: table.parentElement.scrollWidth - table.parentElement.clientWidth,
  overflow: document.documentElement.scrollWidth - innerWidth,
  widths: [...table.querySelectorAll("thead th")].map((cell) => cell.offsetWidth),
})"""
# The browser's time zone (``recording_tab`` of tests/e2e/conftest.py).
BROWSER_ZONE = ZoneInfo("Europe/Warsaw")


def serve_schedule(serve: Serve, tmp_path: Path) -> Served:
    """Serve an empty Obserwator raw root offline, with the nightly entry."""
    root = tmp_path / "obserwator"
    root.mkdir()
    store = StoreConfig(id=STORE, name="Dane IMGW", obserwator=root, kind="local")
    night = ScheduleEntry(
        id=NIGHT,
        name=NIGHT_NAME,
        producer="obserwator",
        command="store sync",
        options={"datasets": ["pl.imgw.hydro_daily"], "years": [2025, 2026]},
        when="*-*-* 00:30:00 UTC",
    )
    return serve(
        AppSettings(offline=True, basemaps=(), stores=(store,), schedule=(night,))
    )


def entry_row(page: Page, entry: str) -> Locator:
    """Return the row of an entry in the table of the schedule."""
    return page.get_by_role("table", name="Harmonogram pobrań").locator(
        f'tr[data-entry="{entry}"]'
    )


def cell(row: Locator, column: str) -> Locator:
    """Return the cell of an entry's row in the column ``column``."""
    return row.locator("> td").nth(COLUMNS.index(column))


def next_night() -> str:
    """Return the next 00:30 UTC as the view writes it, in the browser's time."""
    now = datetime.now(UTC)
    night = now.replace(hour=0, minute=30, second=0, microsecond=0)
    if night <= now:
        night += timedelta(days=1)
    return night.astimezone(BROWSER_ZONE).strftime("%Y.%m.%d %H:%M")


def test_schedule_view_lists_an_entry_and_an_administrator_changes_the_schedule(
    serve: Serve, tab: Tab, tmp_path: Path
) -> None:
    """The entry in words; paused, resumed, edited, run offline; one added, removed."""
    # Arrange
    served = serve_schedule(serve, tmp_path)
    page = tab.page
    page.goto(f"{served.base}/?view=jobs#{urlsplit(served.token_url()).fragment}")
    expect(page.get_by_role("heading", name="Zadania w tle")).to_be_visible()

    # Act
    page.get_by_role("tab", name="Harmonogram").click()

    # Assert: the tab in the address, the entry with its words and next run.
    expect(page.get_by_role("tab", name="Harmonogram")).to_have_attribute(
        "aria-selected", "true"
    )
    assert "tab=schedule" in page.url
    night = entry_row(page, NIGHT)
    expect(cell(night, "Nazwa")).to_contain_text(NIGHT_NAME)
    expect(cell(night, "Polecenie")).to_contain_text(
        f"obserwator store sync --root {tmp_path / 'obserwator'}"
    )
    expect(cell(night, "Kiedy")).to_contain_text("codziennie o 00:30 (UTC)")
    expect(cell(night, "Ostatnie uruchomienie")).to_have_text("jeszcze nie")
    expect(cell(night, "Następne uruchomienie")).to_have_text(next_night())
    expect(cell(night, "Stan")).to_have_text("zaplanowany")

    # Act
    night.get_by_role("button", name="Wstrzymaj").click()

    # Assert: paused in the file, no next run.
    expect(cell(night, "Stan")).to_have_text("wstrzymany")
    expect(cell(night, "Następne uruchomienie")).to_have_text("–")
    assert not served.settings().schedule[0].enabled

    # Act
    night.get_by_role("button", name="Wznów").click()

    # Assert
    expect(cell(night, "Stan")).to_have_text("zaplanowany")
    expect(cell(night, "Następne uruchomienie")).to_have_text(next_night())
    before = served.settings().schedule[0]
    assert before.enabled

    # Act: its form, filled in from the entry; „Nadrób pominięte…” turned on.
    night.get_by_role("button", name="Edytuj").click()
    form = page.get_by_role("dialog", name=f"Edycja wpisu „{NIGHT_NAME}”")
    expect(form.get_by_label("Wzór")).to_have_value("daily")
    expect(form.get_by_label("Godzina")).to_have_value("00:30")
    expect(form.get_by_label("Strefa czasowa")).to_have_value("UTC")
    expect(form.get_by_label("years", exact=True)).to_have_value("2025, 2026")
    form.get_by_label("Nadrób pominięte po starcie serwera").check()
    form.get_by_role("button", name="Zapisz").click()

    # Assert: only that changed, the options back as they were.
    expect(page.get_by_text(f"Zapisano wpis „{NIGHT_NAME}”.")).to_be_visible()
    edited = served.settings().schedule[0]
    assert edited.catch_up
    assert (edited.when, edited.options) == (before.when, before.options)

    # Act: offline mode refuses a run now; the refusal shows under the entry.
    night.get_by_role("button", name="Uruchom teraz").click()

    # Assert
    refusal = page.locator(f'tr[data-more="{NIGHT}"]').get_by_role("alert")
    expect(refusal).to_contain_text("Tryb offline jest włączony")

    # Act: a weekly entry from a pasted line, waiting for the nightly one.
    page.get_by_role("button", name="Nowy wpis").click()
    dialog = page.get_by_role("dialog", name="Nowy wpis harmonogramu")
    dialog.get_by_label("Identyfikator").fill("Co tydzień")
    dialog.get_by_label("Nazwa").fill(WEEK_NAME)
    dialog.get_by_label("Wklej polecenie producenta").fill(WEEK_LINE)
    dialog.get_by_role("button", name="Wczytaj").click()
    expect(
        dialog.get_by_text("Wczytano polecenie obserwator · store sync.")
    ).to_be_visible()
    expect(dialog.get_by_label("years", exact=True)).to_have_value("2024")
    dialog.get_by_label("Wzór").select_option("weekly")
    dialog.get_by_label("Dzień tygodnia").select_option("Sat")
    dialog.get_by_label("Godzina").fill("07:00")
    expect(dialog.get_by_label("Wyrażenie OnCalendar")).to_have_value(WEEKLY)
    expect(dialog.locator(".schedule-preview")).to_contain_text(
        "w soboty o 07:00 (czas polski)"
    )
    dialog.get_by_label("Po zakończeniu wpisu").select_option(NIGHT)
    dialog.get_by_role("button", name="Dodaj wpis").click()

    # Assert: the server's refusal of the identifier stands at its field.
    expect(dialog.get_by_label("Identyfikator")).to_have_accessible_description(
        re.compile("identyfikator: małe litery, cyfry")
    )

    # Act
    dialog.get_by_label("Identyfikator").fill(WEEK)
    dialog.get_by_role("button", name="Dodaj wpis").click()

    # Assert: in the table and the file, after the first.
    expect(dialog).to_have_count(0)
    week = entry_row(page, WEEK)
    expect(cell(week, "Kiedy")).to_contain_text("w soboty o 07:00 (czas polski)")
    expect(cell(week, "Kiedy")).to_contain_text(f"po zakończeniu „{NIGHT_NAME}”")
    expect(cell(week, "Stan")).to_have_text("zaplanowany")
    added = served.settings().schedule[1]
    assert (added.id, added.name, added.command, added.when, added.after) == (
        WEEK,
        WEEK_NAME,
        "store sync",
        WEEKLY,
        NIGHT,
    )
    shot(page, "harmonogram")

    # Act
    week.get_by_role("button", name="Usuń").click()
    question = page.get_by_role("dialog", name=f"Usunąć wpis „{WEEK_NAME}”?")
    question.get_by_role("button", name="Usuń wpis").click()

    # Assert: gone from the table and the file; nothing ran or was downloaded.
    expect(week).to_have_count(0)
    expect(page.get_by_text(f"Usunięto wpis „{WEEK_NAME}”.")).to_be_visible()
    assert [entry.id for entry in served.settings().schedule] == [NIGHT]
    assert action_jobs(page) == []
    assert list((tmp_path / "obserwator").rglob("*.zip")) == []
    assert tab.foreign_requests(served.base) == []
    tab.assert_clean()


def test_schedule_view_is_read_only_without_the_role_admin(
    serve: Serve, tab: Tab, tmp_path: Path
) -> None:
    """Igor, without the role ``admin``, sees the entry and nothing to change it."""
    # Arrange
    state = StateStore(local_paths(tmp_path).state_file)
    add_people(state)
    served = serve_schedule(serve, tmp_path)
    url = session_url(served, principal(state, "other"))
    page = tab.page

    # Act
    page.goto(f"{served.base}/?view=jobs&tab=schedule#{urlsplit(url).fragment}")

    # Assert
    night = entry_row(page, NIGHT)
    expect(cell(night, "Kiedy")).to_contain_text("codziennie o 00:30 (UTC)")
    expect(cell(night, "Stan")).to_have_text("zaplanowany")
    expect(
        page.get_by_text("Zmieniać harmonogram może administrator (rola admin).")
    ).to_be_visible()
    expect(page.get_by_role("columnheader", name="Działania")).to_have_count(0)
    expect(night.get_by_role("group")).to_have_count(0)
    expect(page.get_by_role("button", name="Nowy wpis")).to_have_count(0)
    tab.assert_clean()


def test_schedule_table_keeps_its_columns_readable_and_scrolls_on_a_phone(
    serve: Serve, tab: Tab, tmp_path: Path
) -> None:
    """At 390 px every column keeps its width, with a cue to scroll; at 1440 none."""
    # Arrange
    served = serve_schedule(serve, tmp_path)
    page = tab.page
    fragment = urlsplit(served.token_url()).fragment
    table = page.get_by_role("table", name="Harmonogram pobrań")
    page.goto(f"{served.base}/?view=jobs&tab=schedule#{fragment}")
    expect(table).to_be_visible()
    wide = table.evaluate(TABLE)
    expect(page.get_by_text(SCROLL)).to_be_hidden()

    # Act
    page.set_viewport_size(PHONE)

    # Assert
    expect(page.get_by_text(SCROLL)).to_be_visible()
    narrow = table.evaluate(TABLE)
    assert (wide["hidden"], wide["overflow"], narrow["overflow"]) == (0, 0, 0)
    assert narrow["hidden"] > 0
    assert min(narrow["widths"]) >= 136
    assert narrow["widths"][COLUMNS.index("Polecenie")] >= 260
    remove = entry_row(page, NIGHT).get_by_role("button", name="Usuń")
    remove.scroll_into_view_if_needed()
    expect(remove).to_be_in_viewport(ratio=1)
    tab.assert_clean()


def test_an_administrator_reads_what_a_run_now_needs(
    serve: Serve, tab: Tab, tmp_path: Path
) -> None:
    """Ada, ``admin`` without ``store_writer``: both, beside the disabled button."""
    # Arrange
    state = StateStore(local_paths(tmp_path).state_file)
    add_people(state)
    served = serve_schedule(serve, tmp_path)
    url = session_url(served, principal(state, "admin"))
    page = tab.page

    # Act
    page.goto(f"{served.base}/?view=jobs&tab=schedule#{urlsplit(url).fragment}")

    # Assert
    run = entry_row(page, NIGHT).get_by_role("button", name="Uruchom teraz")
    needs = "wymaga roli admin i uprawnienia „zapis do magazynu” (rola store_writer)"
    expect(run).to_be_disabled()
    expect(run).to_have_accessible_description(re.compile(re.escape(needs)))
    expect(page.locator(".jobs-panel > .hint").filter(has_text=needs)).to_contain_text(
        "wyłączonego trybu offline"
    )
    tab.assert_clean()

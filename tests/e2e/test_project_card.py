"""The project card's jobs, exports and activity, in Chromium (A-ADR-049).

A generated Kartograf store served offline with its projects
(``tests/fixtures/make_store.py``), and the stand-in producer's store
``pomiary`` served online (``tests/fixtures/action_source``). „Weryfikuj”
runs offline and marks each pin with what it found, while the check, the
re-pin and the restore are disabled with the offline reason; „Pokaż na
mapie” opens the project's area. On the stand-in's store a project without
sets (groups) cannot be verified, a derived file's pin shows the producer's reason
(D5) and disables its set's jobs, a set with nothing missing cannot be
restored, and the check of a set marks its pins; once the set is opened for
editing („Otwórz do edycji”), „Przepnij” opens its plan window, which checks
the set and shows the newer year, and the re-pin confirmed there names that
check (``plan_job``) and marks the pins; a plan confirmed after its set
changed is refused on the card (``409 plan_mismatch``) and nothing re-pins. The
computer's owner writes an export of a fixture project with „Eksportuj…” and
finds its category folders, ``ATTRIBUTION.txt`` and ``README.txt`` on the disk;
once the project file changes, the list says „projekt zmieniony po eksporcie —
wygeneruj ponownie”
and the export is written again from the form opened on its name. With
„Utwórz też plik ZIP” the export's category folders and ``README.txt`` come
as one ZIP file from „Pobierz ZIP”. A person
the project is shared with sees the exports and „Eksportuj…” disabled with
the reason. „Aktywność” shows the 20 newest entries of the project's
activity, older ones on „Więcej”, never another project's, and a change made
on the card at once; the person it is shared with sees it too. With
``ARCHIWISTA_SCREENSHOTS=<directory>`` the card is kept as ``08-projekt.png``
(the guide's picture).
"""

import hashlib
import itertools
import os
import re
import time
import zipfile
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest
from playwright.sync_api import Locator, Page, Route, expect

from archiwista.areas import area_id
from archiwista.auth import access_key
from archiwista.index import AreaRecord
from archiwista.projects import (
    area_json,
    change_project_file,
    read_project_file,
    write_area_file,
)
from archiwista.security import fragment_url, issue_one_time_token
from archiwista.state import StateStore
from tests.e2e.test_acceptance_v03 import (
    DERIVED,
    FOLDER,
    call,
    card_group,
    jobs_of,
    pin_files,
    pin_of,
    project_card,
    standin_project,
    standin_workers,
    station_line,
)
from tests.e2e.test_map import create_project_area
from tests.e2e.test_projects_view import AREA, card, group, open_projects, served_store
from tests.fixtures.browser import Served, Tab
from tests.fixtures.large_set import sheets
from tests.fixtures.make_store import StoreManifest
from tests.fixtures.permissions import add_people, principal, share

Serve = Callable[..., Served]

PROJECT = "projekt-01"
ATTRIBUTION = "Archiwista synthetic test store\n"
CHANGED = "projekt zmieniony po eksporcie — wygeneruj ponownie"
NO_WRITE = "Eksport zapisuje tylko właściciel projektu albo administrator."
SCREENSHOTS = "ARCHIWISTA_SCREENSHOTS"
LOCAL = "Wodowskaz"
# The members of a pin a generated one takes from a pin of the store.
PIN_MEMBERS = ("producer", "sha256", "pinned_at", "pinned_by")
# How long the page has to ask for what its card shows late.
ANSWERS_S = 30.0
OFFLINE = "Tryb offline: sprawdzanie, przepinanie i przywracanie potrzebują sieci."
NO_GROUPS = "Projekt nie ma zestawów przypiętych wersji."
NO_MISSING = "Zestaw nie ma brakujących wersji."
NOT_REBUILDABLE = (
    "Producent nie odtworzy polecenia niektórych wersji (powód przy wersji): ich"
    " sprawdzanie i przywracanie, a ich zestawów przepięcie, są niedostępne."
)


def exports(page: Page) -> Locator:
    """Return the section „Eksport” of the chosen project's card."""
    panel = page.get_by_role("complementary", name="Projekt")
    return panel.get_by_role("region", name="Eksport")


def activity(page: Page) -> Locator:
    """Return the section „Aktywność” of the chosen project's card."""
    panel = page.get_by_role("complementary", name="Projekt")
    return panel.get_by_role("region", name="Aktywność")


def with_area(store: StoreManifest) -> None:
    """Give the fixture project the area ``AREA`` in its project file.

    The area file lies in the project's area folder: ``obszary/``, the
    fixture project being in 0.5.0's names (no member ``layout``).
    """
    directory = store.base / store.project(PROJECT).path
    geometry: dict[str, object] = {**AREA}
    area = AreaRecord(
        id=area_id(geometry),
        source="drawn",
        geometry=geometry,
        created_at=datetime.now(UTC).replace(microsecond=0),
        name="Raba",
    )
    ref = write_area_file(directory, area, read_project_file(directory).layout)
    change_project_file(directory, lambda data: data.update(area=area_json(ref)))


def test_an_export_is_written_and_written_again_after_a_change(
    serve: Serve, tab: Tab, tmp_path: Path
) -> None:
    """„Eksportuj…” → files on the disk → a changed project → „Wygeneruj ponownie…”."""
    # Arrange
    store, served = served_store(serve, tmp_path)
    project = store.project(PROJECT)
    directory = store.base / project.path
    page = tab.page
    open_projects(page, served, served.token_url(), PROJECT)
    section = exports(page)
    expect(section).to_contain_text("Projekt nie ma eksportów.")

    # Act: every group but the archive.
    section.get_by_role("button", name="Eksportuj…").click()
    form = section.get_by_role("form", name="Nowy eksport")
    form.get_by_label("Nazwa").fill("hydrograf")
    form.get_by_role("checkbox", name="archiwum").uncheck()
    form.get_by_role("button", name="Zapisz eksport").click()

    # Assert: what was written, the list, the files on the disk.
    done = section.locator(".job-summary").first
    expect(done).to_have_text("Zapisano eksport „hydrograf”: wersje 2.")
    expect(form).to_have_count(0)
    listed = section.get_by_role("list", name="Eksporty projektu").get_by_role(
        "listitem"
    )
    expect(listed).to_have_count(1)
    expect(listed).to_contain_text("hydrograf")
    target = directory / "eksport" / "hydrograf"
    expect(listed).to_contain_text(str(target))
    expect(listed).not_to_contain_text(CHANGED)
    assert sorted(path.name for path in target.iterdir()) == [
        "ATTRIBUTION.txt",
        "BDOT",
        "NMT",
        "README.txt",
    ]
    readme = (target / "README.txt").read_text(encoding="utf-8")
    assert readme.endswith(f"\n- {ATTRIBUTION}")
    lines = (target / "ATTRIBUTION.txt").read_text(encoding="utf-8")
    assert lines == ATTRIBUTION

    # Act: the project file changes after the export; the card is read again.
    def describe(data: dict[str, Any]) -> None:
        data["description"] = "Zlewnia Raby"

    change_project_file(directory, describe)
    page.reload()

    # Assert
    item = exports(page).get_by_role("listitem").filter(has_text="hydrograf")
    expect(item).to_contain_text(CHANGED)

    # Act: written again from the form opened on its name, every group.
    item.get_by_role("button", name="Wygeneruj ponownie…").click()
    form = exports(page).get_by_role("form", name="Nowy eksport")
    expect(form.get_by_label("Nazwa")).to_have_value("hydrograf")
    form.get_by_role("button", name="Zapisz eksport").click()

    # Assert
    expect(exports(page).locator(".job-summary").first).to_have_text(
        "Zapisano eksport „hydrograf”: wersje 3."
    )
    expect(item).not_to_contain_text(CHANGED)
    assert len(list((target / "NMT").iterdir())) == 2
    tab.assert_clean()


def test_a_large_set_shows_its_first_versions_and_finds_the_others(
    serve: Serve, tab: Tab, tmp_path: Path
) -> None:
    """450 missing versions: the first rows, „Pokaż więcej”, the search, problems."""

    # Arrange
    def fill(store: StoreManifest) -> None:
        def pins(data: dict[str, Any]) -> None:
            chosen = data["groups"][0]
            chosen["origin"] = {"kind": "local", "selections": []}
            pin = {name: chosen["pins"][0][name] for name in PIN_MEMBERS}
            for name in ("state", "closed_at", "closed_by", "pins_sha256"):
                chosen.pop(name, None)
            chosen["pins"] = [
                {
                    **pin,
                    "version": f"nmt/pl_1992_5m_evrf2007/versions/{sheet}/a.asc",
                    "unit": sheet,
                    "label": f"{sheet}_2024",
                    "size_bytes": 20_000_000,
                }
                for sheet in itertools.islice(sheets(), 450)
            ]

        change_project_file(store.base / store.project(PROJECT).path, pins)

    store, served = served_store(serve, tmp_path, fill)
    name = store.project(PROJECT).groups[0].name
    page = tab.page
    open_projects(page, served, served.token_url(), PROJECT)
    large = group(page, name)
    rows = large.locator(".pc-pin")

    # Assert: the head counts every pin, the list has the first ones.
    expect(large.locator(".pc-group-head")).to_contain_text("450")
    expect(rows).to_have_count(200)
    expect(large).to_contain_text("Pokazano 200 z 450")
    problems = card(page).locator(".issues > li")
    expect(problems).to_have_count(100)

    # Act
    large.get_by_role("button", name="Pokaż więcej").click()
    expect(rows).to_have_count(400)
    large.get_by_role("button", name="Pokaż więcej").click()

    # Assert
    expect(rows).to_have_count(450)
    expect(large.get_by_role("button", name="Pokaż więcej")).to_have_count(0)

    # Act: the last sheet, by its name.
    last = next(itertools.islice(sheets(), 449, None))
    field = large.get_by_role("searchbox", name=f"Szukaj wersji w zestawie {name}")
    field.fill(last)

    # Assert
    expect(rows).to_have_count(1)
    expect(rows).to_contain_text(last)
    field.fill("nie ma")
    expect(large).to_contain_text("Nie ma takiej wersji w zestawie.")

    # Act: how much an export of the set copies.
    section = exports(page)
    section.get_by_role("button", name="Eksportuj…").click()

    # Assert: 450 files of 20 MB, more than the form lets pass without a word.
    form = section.get_by_role("form", name="Nowy eksport")
    expect(form).to_contain_text("na dysku projektu musi być tyle miejsca")
    tab.assert_clean()


def test_an_export_with_a_zip_is_downloaded_from_the_card(
    serve: Serve, tab: Tab, tmp_path: Path
) -> None:
    """„Utwórz też plik ZIP” → category folders and README.txt → „Pobierz ZIP”."""
    # Arrange
    store, served = served_store(serve, tmp_path)
    project = store.project(PROJECT)
    directory = store.base / project.path
    pins = {pin.sha256 for group in project.groups for pin in group.pins}
    page = tab.page
    open_projects(page, served, served.token_url(), PROJECT)
    section = exports(page)
    expect(section).to_contain_text("NMT, BDOT, ORTO")

    # Act: every set, with the ZIP file.
    section.get_by_role("button", name="Eksportuj…").click()
    form = section.get_by_role("form", name="Nowy eksport")
    form.get_by_label("Nazwa").fill("hydro")
    form.get_by_role("checkbox", name="Utwórz też plik ZIP").check()
    form.get_by_role("button", name="Zapisz eksport").click()

    # Assert: the data copied into category folders, README.txt naming the sets.
    expect(section.locator(".job-summary").first).to_have_text(
        f"Zapisano eksport „hydro”: wersje {len(pins)}."
    )
    target = directory / "eksport" / "hydro"
    item = section.get_by_role("listitem").filter(has_text="hydro")
    expect(item).to_contain_text(str(target))
    expect(item).to_contain_text("README.txt")
    folders = sorted(path.name for path in target.iterdir() if path.is_dir())
    assert folders == ["BDOT", "NMT"]
    data = [path for path in target.rglob("*") if path.is_file()]
    copied = {
        hashlib.sha256(path.read_bytes()).hexdigest()
        for path in data
        if path.parent != target
    }
    assert copied == pins
    assert not any(path.stat().st_nlink > 1 for path in data)
    readme = (target / "README.txt").read_text(encoding="utf-8")
    for name in ("teren", "archiwum", "pokrycie"):
        assert name in readme
    assert (directory / "eksport" / "hydro.zip").is_file()

    # Act
    with page.expect_download() as started:
        item.get_by_role("link", name="Pobierz ZIP").click()
    download = started.value
    saved = tmp_path / "hydro.zip"
    download.save_as(saved)

    # Assert: the folder's content, file by file.
    assert download.suggested_filename == f"archiwista_export_{PROJECT}_hydro.zip"
    with zipfile.ZipFile(saved) as archive:
        names = sorted(name for name in archive.namelist() if not name.endswith("/"))
        assert names == sorted(path.relative_to(target).as_posix() for path in data)
        for path in data:
            member = path.relative_to(target).as_posix()
            assert archive.read(member) == path.read_bytes()
    tab.assert_clean()


def test_a_person_who_may_not_change_the_project_sees_its_exports_only(
    serve: Serve, tab: Tab, tmp_path: Path
) -> None:
    """Shared with her: the list, „Eksportuj…” disabled with why, the activity."""
    # Arrange
    store, served = served_store(serve, tmp_path)
    directory = store.base / store.project(PROJECT).path
    state = StateStore(served.paths.state_file)
    add_people(state)
    share(state, access_key(directory), "users")
    old = directory / "eksport" / "stary" / "README.txt"
    old.parent.mkdir(parents=True)
    old.write_text("", encoding="utf-8")
    os.utime(old, (1_600_000_000, 1_600_000_000))  # before the project file
    issued = issue_one_time_token(
        served.paths.index_file, "startup", minted_by=principal(state, "listed")
    )
    page = tab.page

    # Act
    open_projects(page, served, fragment_url(served.base, issued.token), PROJECT)

    # Assert
    section = exports(page)
    button = section.get_by_role("button", name="Eksportuj…")
    expect(button).to_be_disabled()
    expect(button).to_have_accessible_description(NO_WRITE)
    item = section.get_by_role("listitem").filter(has_text="stary")
    expect(item).to_contain_text(CHANGED)
    expect(item.get_by_role("button", name="Wygeneruj ponownie…")).to_have_count(0)
    entries = activity(page).get_by_role("listitem")
    expect(entries.first).to_contain_text("zmiana udostępnienia projektu")
    tab.assert_clean()


def test_the_activity_shows_the_newest_entries_and_a_change_made_on_the_card(
    serve: Serve, tab: Tab, tmp_path: Path
) -> None:
    """20 newest, „Więcej” for the rest, no other project; a set removed shows."""
    # Arrange: 22 job starts of the project (the newest failed), one of another.
    store, served = served_store(serve, tmp_path)
    state = StateStore(served.paths.state_file)
    add_people(state)
    owner = principal(state, "owner")
    pinning = {"kind": "download", "project": PROJECT, "group": "NMT"}
    for number in range(21):
        state.record(owner, "job.start", f"job-{number}", details=pinning)
    state.record(owner, "job.start", "job-21", outcome="failed", details=pinning)
    state.record(
        owner,
        "job.start",
        "job-other",
        details={"kind": "download", "project": "brak-wersji"},
    )
    page = tab.page
    open_projects(page, served, served.token_url(), PROJECT)
    section = activity(page)
    entries = section.get_by_role("list", name="Aktywność projektu").get_by_role(
        "listitem"
    )

    # Assert: the 20 newest, the failed one first.
    expect(entries).to_have_count(20)
    expect(entries.first).to_contain_text(
        "Olga Owczarek uruchomienie zadania, pobranie"
    )
    expect(entries.first).to_contain_text("nieudane")
    expect(entries.nth(1)).not_to_contain_text("nieudane")

    # Act
    section.get_by_role("button", name="Więcej").click()

    # Assert: the other two, and nothing more to read.
    expect(entries).to_have_count(22)
    expect(section.get_by_role("button", name="Więcej")).to_have_count(0)

    # Act: a set removed on the card, after the question.
    panel = page.get_by_role("complementary", name="Projekt")
    panel.get_by_role("button", name="Usuń zestaw archiwum").click()
    question = page.get_by_role("dialog", name="Usuń zestaw")
    question.get_by_role("button", name="Usuń zestaw").click()

    # Assert: the activity read again, the change first.
    expect(entries.first).to_contain_text(
        "właściciel lokalny odpięcie wersji, zestaw „archiwum”"
    )
    expect(entries).to_have_count(20)
    tab.assert_clean()


@pytest.fixture
def standin(monkeypatch: pytest.MonkeyPatch) -> ModuleType:
    """Register the stand-in for the server and its workers."""
    return standin_workers(monkeypatch)


def shot(page: Page, panel: Locator) -> None:
    """Keep the card as ``08-projekt.png`` when ``ARCHIWISTA_SCREENSHOTS`` is set.

    The page grows to show the groups; the local path is covered.
    """
    directory = os.environ.get(SCREENSHOTS)
    if directory:
        Path(directory).mkdir(parents=True, exist_ok=True)
        size = page.viewport_size
        assert size is not None
        page.set_viewport_size({"width": size["width"], "height": 1240})
        page.mouse.move(0, 0)
        panel.locator(".pc-path code").evaluate(
            "(code) => { code.textContent = '~/projekty/raba'; }"
        )
        panel.screenshot(path=str(Path(directory) / "08-projekt.png"))
        page.set_viewport_size(size)


def test_project_card_shows_area_holdings_and_catalog_link(
    serve: Serve, tab: Tab, tmp_path: Path
) -> None:
    """The card shows what the store holds in the area and opens that catalog filter."""
    # Arrange
    store, served = served_store(serve, tmp_path)
    page = tab.page
    open_projects(page, served, served.token_url(), None)
    created = create_project_area(page, store.projects_dir)
    page.goto(f"{served.base}/?view=projects&project={created['project']}")
    area = card(page).locator(".pc-area")
    groups = call(page, "GET", f"/slots?area_id={created['area_id']}&limit=1")
    assert groups["status"] == 200, groups
    assert groups["body"]["groups"]["footprint"] > 0

    # Assert: counts for the whole store, not merely the project's pinned files.
    expect(area.locator(".pc-area-holdings")).to_contain_text(
        f"Pliki w obszarze: {groups['body']['groups']['footprint']}"
    )
    expect(area.locator(".pc-area-holdings")).to_contain_text(
        f"{groups['body']['groups']['country']} plik"
    )
    expect(area.get_by_role("link", name="Pokaż na mapie")).to_have_attribute(
        "title",
        "Otwórz obszar na mapie: stan lokalny, dostępność u źródła i pobieranie",
    )

    # Act: the link opens the same area as a catalog filter.
    area.get_by_role("link", name="Pliki obszaru w Katalogu").click()

    # Assert
    expect(page).to_have_url(re.compile(f"view=catalog.*area_id={created['area_id']}"))
    expect(page.locator(".cat-area .area-card")).to_contain_text(
        "Obszar projektu Kamiennik"
    )
    tab.assert_clean()


def test_verify_runs_offline_and_marks_each_pin_while_network_jobs_say_why(
    serve: Serve, engine_tab: Tab, tmp_path: Path
) -> None:
    """„Weryfikuj” offline finds a changed file; check, re-pin, restore wait.

    In Chromium and Firefox: the card's layout of actions, reasons and marks.
    """
    # Arrange: a pinned file of the plan group changed on the disk; the area is
    # in the project file before the server reads it, as its closed sets keep
    # the area they were closed for (A-ADR-049 erratum 9).
    tab = engine_tab
    store, served = served_store(serve, tmp_path, with_area)
    project = store.project(PROJECT)
    (changed,) = [g for g in project.groups if g.name == "teren"][0].pins[:1]
    total = sum(len(g.pins) for g in project.groups)
    page = tab.page
    open_projects(page, served, served.token_url(), PROJECT)
    (store.root / changed.version).write_bytes(b"inna tre\xc5\x9b\xc4\x87\n")
    chosen = call(page, "GET", f"/projects/{PROJECT}")
    assert chosen["body"]["area"]["state"] == "ok", chosen
    area = chosen["body"]["area"]["area_id"]
    page.goto(f"{served.base}/?view=projects&project={PROJECT}")
    panel = page.get_by_role("complementary", name="Projekt")
    actions = panel.get_by_role("group", name="Działania projektu")

    # Act
    actions.get_by_role("button", name="Weryfikuj").click()

    # Assert: the summary and the mark at the pin; the network jobs say why.
    expect(panel.locator(".job-status")).to_contain_text(
        f"Wersje: {total} — nienaruszona {total - 1}, inna treść w magazynie 1."
    )
    expect(group(page, "teren").locator(".pc-pin").first).to_contain_text(
        "inna treść w magazynie"
    )
    teren = group(page, "teren")
    buttons = [
        actions.get_by_role("button", name="Sprawdź aktualizacje"),
        teren.get_by_role("button", name="Sprawdź aktualizacje zestawu teren"),
        teren.get_by_role("button", name="Przepnij zestaw teren"),
        teren.get_by_role("button", name="Przywróć brakujące wersje zestawu teren"),
    ]
    for button in buttons:
        expect(button).to_be_disabled()
        expect(button).to_have_accessible_description(OFFLINE)
    expect(panel.locator(".pc-why li")).to_have_text([OFFLINE])

    # Act: the project's area on the map.
    panel.locator(".pc-area").get_by_role("link", name="Pokaż na mapie").click()

    # Assert
    expect(page).to_have_url(re.compile(f"view=map.*area_id={area}"))
    tab.assert_clean()


def test_a_late_answer_moves_no_button_from_under_a_press(
    serve: Serve, engine_tab: Tab, tmp_path: Path
) -> None:
    """The numbers of the area and the sets' commands come while a button is pressed.

    The button then stood elsewhere at the release: the browser gave the click to
    what lay between the buttons, and „Weryfikuj” started nothing.
    """
    # Arrange: the card is shown, the two kinds of answers are held.
    page = engine_tab.page
    _, served = served_store(serve, tmp_path, with_area)
    open_projects(page, served, served.token_url(), PROJECT)
    engine_tab.settle()
    held: list[Route] = []
    for late in ("**/api/v1/slots?area_id=*", "**/api/v1/commands/format"):
        page.route(late, lambda route: held.append(route))
    page.goto(f"{served.base}/?view=projects&project={PROJECT}")
    panel = page.get_by_role("complementary", name="Projekt")
    verify = panel.get_by_role("button", name="Weryfikuj")
    sets = panel.locator(".pc-groups .btn")
    expect(verify).to_be_enabled()
    expect(panel.locator(".pc-cmd")).to_have_count(3)
    expect(panel.get_by_text("Projekt nie ma eksportów.")).to_be_visible()
    deadline = time.monotonic() + ANSWERS_S
    while len(held) < 4:  # the area's files and the commands of three sets
        assert time.monotonic() < deadline, held
        page.wait_for_timeout(50)
    before = [verify.bounding_box(), *(button.bounding_box() for button in sets.all())]

    # Act: press, let the answers come, release.
    verify.hover()
    page.mouse.down()
    for route in held:
        route.continue_()
    expect(panel.locator(".pc-area-holdings")).to_contain_text("0 plików z obrysem")
    engine_tab.settle()
    after = [verify.bounding_box(), *(button.bounding_box() for button in sets.all())]
    page.mouse.up()

    # Assert
    expect(panel.locator(".job-status")).to_contain_text("Wersje: 3")
    assert after == before
    engine_tab.assert_clean()


def test_group_jobs_say_why_they_wait_check_and_repin_mark_the_pins(
    serve: Serve, tab: Tab, tmp_path: Path, standin: ModuleType
) -> None:
    """No sets; D5 at a derived pin; nothing missing; check; re-pin via its plan."""
    # Arrange: a station's two years and a derived file in the store.
    page = tab.page
    served, _, project = standin_project(
        serve,
        tmp_path,
        page,
        {
            f"{FOLDER}/2023.csv": station_line("2023.csv", "2023-12-31"),
            f"{FOLDER}/2024.csv": station_line("2024.csv", "2024-06-30"),
            DERIVED: "zlewnia\n",
        },
    )
    panel = project_card(page, served, project)
    verify = panel.get_by_role("button", name="Weryfikuj")
    expect(verify).to_be_disabled()
    expect(verify).to_have_accessible_description(NO_GROUPS)

    # Act: the years and the derived file pinned from the store.
    pin_files(page, project, LOCAL, f"{FOLDER}/2023.csv", f"{FOLDER}/2024.csv")
    pin_files(page, project, "Pochodne", DERIVED)
    panel = project_card(page, served, project)

    # Assert: D5 at the derived pin and its set; no missing version to restore.
    derived = card_group(panel, "Pochodne")
    expect(pin_of(derived, "zlewnia.csv")).to_contain_text("bez polecenia")
    expect(pin_of(derived, "zlewnia.csv")).to_contain_text("derived")
    for name in (
        "Sprawdź aktualizacje zestawu Pochodne",
        "Przepnij zestaw Pochodne",
        "Przywróć brakujące wersje zestawu Pochodne",
    ):
        button = derived.get_by_role("button", name=name)
        expect(button).to_be_disabled()
        expect(button).to_have_accessible_description(NOT_REBUILDABLE)
    local = card_group(panel, LOCAL)
    restore = local.get_by_role(
        "button", name=f"Przywróć brakujące wersje zestawu {LOCAL}"
    )
    expect(restore).to_have_accessible_description(NO_MISSING)

    # Act: the project's check (the local set only).
    panel.get_by_role("group", name="Działania projektu").get_by_role(
        "button", name="Sprawdź aktualizacje"
    ).click()

    # Assert
    status = panel.locator(".job-status")
    expect(status).to_contain_text("Wersje: 2 — aktualna 1, jest nowsza 1.")
    expect(pin_of(local, "2023.csv")).to_contain_text("aktualna")
    expect(pin_of(local, "2024.csv")).to_contain_text("nowsza: 2024-12-31")
    shot(page, panel)

    # Act: the set, closed when pinned, opened for editing; „Przepnij” opens
    # its plan window, which checks the set first.
    local.get_by_role("button", name=f"Otwórz do edycji zestaw {LOCAL}").click()
    page.get_by_role("dialog", name="Otwórz do edycji").get_by_role(
        "button", name="Otwórz do edycji"
    ).click()
    expect(local.locator(".pc-group-head")).to_contain_text("w budowie")
    local.get_by_role("button", name=f"Przepnij zestaw {LOCAL}").click()
    dialog = page.get_by_role("dialog", name=f"Przepiąć zestaw „{LOCAL}”?")

    # Assert: the plan of the window's check: the newer year replaces its pin.
    changes = dialog.get_by_role("list", name="Wersje, które przepięcie zmieni")
    expect(changes.get_by_role("listitem")).to_have_count(1)
    expect(changes).to_contain_text("2024.csv")
    expect(changes).to_contain_text("2024-06-30 → 2024-12-31")

    # Act: confirm the plan.
    dialog.get_by_role("button", name="Przepnij", exact=True).click()

    # Assert: the newer year pinned, the other kept; the re-pin confirmed the
    # window's check, the newer of the project's two.
    expect(dialog).to_have_count(0)
    expect(status).to_contain_text(
        f"Zestaw „{LOCAL}” przepięty: bez zmian 1, nowe 1, odpięte 0."
    )
    expect(pin_of(local, "2024.csv")).to_contain_text("2024-12-31")
    planned, _ = jobs_of(page, "project_check")
    (repin,) = jobs_of(page, "project_repin")
    assert planned["params"]["groups"] == [LOCAL]
    assert repin["params"]["plan_job"] == planned["id"]
    tab.assert_clean()


def test_many_questions_to_the_source_wait_for_a_confirmation(
    serve: Serve, tab: Tab, tmp_path: Path, standin: ModuleType
) -> None:
    """201 calls: the check says how many, „Zapytaj mimo to” asks."""
    # Arrange
    page = tab.page
    stations = [str(150160180 + number) for number in range(201)]
    files = {f"hydro/{station}/2024.csv": f"{station}\n" for station in stations}
    served, _, project = standin_project(serve, tmp_path, page, files)
    pin_files(page, project, LOCAL, *files)
    panel = project_card(page, served, project)
    status = panel.locator(".job-status")
    ask = panel.get_by_role("button", name="Zapytaj mimo to")

    # Act
    panel.get_by_role("button", name="Sprawdź aktualizacje", exact=True).first.click()

    # Assert: nothing was asked; the number and the way on.
    expect(status).to_contain_text(f"Zestaw „{LOCAL}” zapytałby źródło 201 razy")
    (refused,) = jobs_of(page, "project_check")
    assert refused["error"]["details"]["count"] == 201

    # Act
    ask.click()

    # Assert
    expect(status).to_contain_text("Wersje: 201")
    expect(ask).to_have_count(0)
    confirmed = jobs_of(page, "project_check")[0]
    assert confirmed["params"]["many_questions"] is True
    tab.assert_clean()


def test_a_plan_of_a_set_changed_since_its_check_is_refused_on_the_card(
    serve: Serve, tab: Tab, tmp_path: Path, standin: ModuleType
) -> None:
    """A year unpinned behind the plan window: the card shows why; no re-pin runs."""
    # Arrange: an open set of the station's two years, planned in its window.
    page = tab.page
    served, _, project = standin_project(
        serve,
        tmp_path,
        page,
        {
            f"{FOLDER}/2023.csv": station_line("2023.csv", "2023-12-31"),
            f"{FOLDER}/2024.csv": station_line("2024.csv", "2024-06-30"),
        },
    )
    pin_files(page, project, LOCAL, f"{FOLDER}/2023.csv", f"{FOLDER}/2024.csv")
    reopened = call(page, "POST", f"/projects/{project}/groups/{LOCAL}/reopen")
    assert reopened["status"] == 200, reopened
    panel = project_card(page, served, project)
    local = card_group(panel, LOCAL)
    local.get_by_role("button", name=f"Przepnij zestaw {LOCAL}").click()
    dialog = page.get_by_role("dialog", name=f"Przepiąć zestaw „{LOCAL}”?")
    confirm = dialog.get_by_role("button", name="Przepnij", exact=True)
    expect(confirm).to_be_enabled()

    # Act: a year is unpinned elsewhere, then the plan is confirmed.
    unpinned = call(
        page,
        "POST",
        f"/projects/{project}/groups/{LOCAL}/unpin",
        {"pins": [{"producer": "standin", "version": f"{FOLDER}/2023.csv"}]},
    )
    assert unpinned["status"] == 200, unpinned
    confirm.click()

    # Assert: the refusal names the changed set; the card keeps the check's
    # summary (it follows no job the refusal does not name); nothing re-pinned.
    status = panel.locator(".job-status")
    expect(status).to_contain_text(f"Zestaw „{LOCAL}” zmienił się po sprawdzeniu")
    expect(status).to_contain_text("Wersje: 2 — aktualna 1, jest nowsza 1.")
    expect(status).not_to_contain_text("undefined")
    assert jobs_of(page, "project_repin") == []
    tab.assert_clean()

#!/usr/bin/env python3
"""Photograph the Polish guide on a disposable team server with an online base map."""

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import time
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from urllib.parse import parse_qs, urlencode, urlsplit
from zoneinfo import ZoneInfo

from kartograf import SheetParser, init_store
from kartograf.testing import PL_SEGMENT, make_sidecar
from obserwator.testing import build_fixture_store as obserwator_store
from playwright.sync_api import (
    FloatRect,
    Locator,
    Page,
    Response,
    expect,
    sync_playwright,
)

from archiwista.auth import LOCAL_OWNER
from archiwista.config import (
    AppPaths,
    AppSettings,
    ConfigStore,
    ScheduleEntry,
    StoreConfig,
)
from archiwista.state import StateStore
from tests.fixtures import store_files
from tests.fixtures.station_browser import wait_indexed
from tests.fixtures.team_server import add_person, team_site

ROOT = Path(__file__).resolve().parents[1]
GUIDE = ROOT / "src/archiwista/web/guide"
DOCS = ROOT / "docs/screenshots/current"
ACCOUNT = "anna"
PASSWORD = "rower-nad-rzeka-2024"
SHEET = "M-34-64-D-d-2-1"
SHEETS = (SHEET, "M-34-64-D-d-2-2", "M-34-64-D-d-2-3", "M-34-64-D-d-2-4")
PROJECT = "Kraków — dane do analizy"
PROJECT_ID = "krakow-dane-do-analizy"
STATION = "demo/CHMU/0-203-1-900001"
DATASET = "cz.chmu.hydro_daily"
MAP_CENTRE = "19.969,50.061"
MAP_ZOOM = "12.5"
BASEMAP_TILE = re.compile(r"^https://tiles\.openfreemap\.org/planet/.*\.pbf$")


def environment(root: Path) -> dict[str, str]:
    """Keep process settings, stores and scratch under the disposable directory."""
    return {
        **os.environ,
        **{
            f"XDG_{key}_HOME": str(root / key.lower())
            for key in ("CONFIG", "DATA", "STATE", "CACHE")
        },
        "NOGAT_CONFIG": str(root / "nogat.toml"),
        "KARTOGRAF_ROOT": str(root / "kartograf"),
        "OBSERWATOR_RAW_ROOT": str(root / "obserwator-raw"),
        "OBSERWATOR_ROOT": str(root / "obserwator"),
        "OBSERWATOR_STATE_DIR": str(root / "obserwator-state"),
        "TMPDIR": str(root),
    }


def kartograf_example(root: Path) -> None:
    """Write nearby sheets around Kraków using Kartograf's real fixture sidecars."""
    init_store(root)
    saved_at = datetime.now().astimezone().isoformat(timespec="seconds")

    def add(
        segment: str,
        dataset: str,
        relative: Path,
        request: dict[str, str],
        versions: list[tuple[str, bytes]],
    ) -> None:
        base = root / segment
        for label, body in versions:
            meta = make_sidecar(
                dataset, name=relative.name, data=body, request=request, label=label
            )
            meta["downloaded_at"] = saved_at
            version = (
                base
                / "versions"
                / relative.parent
                / f"{label}_{meta['sha256'][:8]}"
                / relative.name
            )
            version.parent.mkdir(parents=True)
            version.write_bytes(body)
            version.with_name(f"{version.name}.meta.json").write_text(
                json.dumps(meta, ensure_ascii=False), encoding="utf-8"
            )
        standard = base / relative
        standard.parent.mkdir(parents=True)
        standard.hardlink_to(version)
        meta["extra"].update(
            link="hardlink", link_target=os.path.relpath(version, standard.parent)
        )
        standard.with_name(f"{standard.name}.meta.json").write_text(
            json.dumps(meta, ensure_ascii=False), encoding="utf-8"
        )

    def bounds(sheet: str) -> tuple[float, float, float, float]:
        box = SheetParser(sheet).get_bbox()
        return (box.min_x, box.min_y, box.max_x, box.max_y)

    for number, sheet in enumerate(SHEETS):
        add(
            PL_SEGMENT,
            "pl.gugik.nmt_1m",
            Path(*sheet.split("-"), f"{sheet}.asc"),
            {"sheet": sheet},
            [
                (label, store_files.asc_grid(bounds(sheet), number * 2 + offset))
                for offset, label in enumerate(("2022-05-10", "2025-06-02"))
            ],
        )
    add(
        "orto/pl_1992",
        "pl.gugik.orto",
        Path(*SHEET.split("-"), f"{SHEET}.tif"),
        {"sheet": SHEET},
        [("2025-06-02", store_files.geotiff(bounds(SHEET), 2180, 0))],
    )
    add(
        "landcover/pl_bdot10k_gpkg",
        "pl.gugik.bdot10k",
        Path("teryt/1261.gpkg"),
        {"teryt": "1261"},
        [("2025-06-02", store_files.geopackage(bounds(SHEETS[-1]), 2180, 0))],
    )


@contextmanager
def server(root: Path) -> Iterator[str]:
    """Build both producers' fixtures and run the actual CLI with isolated paths."""
    env = environment(root)
    Path(env["NOGAT_CONFIG"]).write_text("[nogat]\nlang = 'pl'\n", encoding="utf-8")
    # The fixture builders work without network I/O; no real store is opened.
    project_dir = root / "projects"
    project_dir.mkdir()
    kartograf_example(root / "kartograf")
    obserwator_store(
        root / "obserwator-raw", data_root=root / "obserwator", variant="complete_pl_cz"
    )
    site = team_site(root / "tls")
    store = StoreConfig(
        id="demo",
        name="Kraków — magazyn pokazowy",
        kind="local",
        kartograf=root / "kartograf",
        obserwator=root / "obserwator-raw",
        obserwator_data=root / "obserwator",
    )
    schedule = ScheduleEntry(
        id="noc",
        name="IMGW-PIB: dane dobowe",
        producer="obserwator",
        command="store sync",
        options={"datasets": ["pl.imgw.hydro_daily"], "years": [2024]},
        when="*-*-* 00:30:00 UTC",
        enabled=False,
    )
    settings = site.settings(
        AppSettings(
            basemaps=("openfreemap",),
            stores=(store,),
            project_dirs=(project_dir,),
            scan_interval_local_min=1440,
            schedule=(schedule,),
        )
    )
    paths = AppPaths(
        config_file=Path(env["XDG_CONFIG_HOME"]) / "archiwista/config.toml",
        data_dir=Path(env["XDG_DATA_HOME"]) / "archiwista",
    )
    ConfigStore(paths.config_file).save(settings)
    add_person(paths, ACCOUNT, PASSWORD, name="Anna", roles=["admin", "store_writer"])
    add_person(paths, "jan", "kajak-nad-rzeka-2024", name="Jan")
    add_person(paths, "ewa", "deszcz-nad-rzeka-2024", name="Ewa")
    state = StateStore(paths.state_file)
    state.add_group("hydro", name="Hydrologia", actor=LOCAL_OWNER)
    state.set_members("hydro", ["jan", "ewa"], actor=LOCAL_OWNER)
    log = root / "server.log"
    cli = str(Path(sys.executable).with_name("archiwista"))
    command = [cli, "serve", "--host", "127.0.0.1", "--no-browser"]
    with (
        log.open("wb") as stream,
        subprocess.Popen(
            command, cwd=root, env=env, stdout=stream, stderr=subprocess.STDOUT
        ) as process,
    ):
        try:
            deadline = time.monotonic() + 40
            while '"event":"start"' not in log.read_text(encoding="utf-8"):
                if process.poll() is not None or time.monotonic() > deadline:
                    raise RuntimeError(log.read_text(encoding="utf-8"))
                time.sleep(0.1)
            yield site.origin
        finally:
            process.terminate()
            process.wait(timeout=20)


class Images:
    """Capture stable UI states from the disposable installation."""

    def __init__(self, page: Page, origin: str, root: Path):
        self.page = page
        self.origin = origin
        self.root = root
        self.tiles = 0

        def count_tile(response: Response) -> None:
            if response.ok and BASEMAP_TILE.fullmatch(response.url):
                self.tiles += 1

        page.on("response", count_tile)

    def map_ready(self) -> None:
        """Wait for the map canvas, base-map tiles and the store status to draw."""
        self.page.locator(".maplibregl-canvas").first.wait_for()
        self.page.get_by_role("button", name=re.compile("Podkład mapy")).wait_for()
        expect(self.page.get_by_role("region", name="Stan indeksu")).to_have_count(0)
        if not self.tiles:
            self.page.wait_for_event(
                "response",
                predicate=lambda response: bool(
                    response.ok and BASEMAP_TILE.fullmatch(response.url)
                ),
                timeout=30_000,
            )
        self.page.evaluate(
            "() => new Promise(resolve => requestAnimationFrame("
            "() => requestAnimationFrame(resolve)))"
        )

    def settle(self) -> None:
        """Wait until no tile or station of the map is on its way."""
        busy = self.page.locator(".map-count-busy .spinner")
        expect(busy).to_have_count(0)
        self.page.wait_for_timeout(2_000)

    def button(
        self, name: str | re.Pattern[str], scope: Page | Locator | None = None
    ) -> Locator:
        """Find a named button, optionally within a drawer or dialog."""
        return (scope or self.page).get_by_role("button", name=name, exact=True)

    def click(self, name: str, scope: Page | Locator | None = None) -> None:
        """Press a named button."""
        self.button(name, scope).click()

    def tab(self, name: str, scope: Page | Locator | None = None) -> None:
        """Open a named tab."""
        (scope or self.page).get_by_role("tab", name=name, exact=True).click()

    def view(self, view: str, **params: str) -> None:
        """Open a view using an ordinary bookmark."""
        query = urlencode({"view": view, **params})
        self.tiles = 0
        self.page.goto(f"{self.origin}/?{query}")

    def snap(
        self,
        name: str,
        scope: Page | Locator | None = None,
        *,
        height: int | None = None,
        width: int | None = None,
        top: int = 0,
        clip: FloatRect | None = None,
    ) -> None:
        """Write a WebP from the visible page or a crop of a named panel."""
        directory = DOCS if name.startswith("+") else GUIDE
        path = (directory / name.lstrip("+")).with_suffix(".webp")
        path.parent.mkdir(parents=True, exist_ok=True)
        self.page.mouse.move(1, 1)
        if scope is None:
            raw = self.page.screenshot(clip=clip, animations="disabled", scale="css")
        else:
            raw = scope.screenshot(animations="disabled", scale="css")
        crop = []
        if width is not None or height is not None or top:
            crop = ["-crop", f"{width or 0}x{height or 0}+0+{top}", "+repage"]
        subprocess.run(
            ["convert", "png:-", *crop, "-strip", "-quality", "82", str(path)],
            input=raw,
            check=True,
        )
        print(path.relative_to(ROOT), flush=True)


def project(images: Images) -> None:
    """Create and share an example project, then populate it from a file card."""
    page = images.page
    images.view("projects")
    images.click("Nowy projekt…")
    page.get_by_label("Katalog projektu").fill(str(images.root / "projects/przyklad"))
    page.get_by_label("Nazwa", exact=True).fill(PROJECT)
    page.get_by_label("Opis").fill("Rzeźba terenu i pokrycie w dolinie Wisły.")
    images.click("Załóż projekt")
    images.click("Udostępnij…")
    dialog = page.locator("dialog[open]")
    dialog.get_by_label("wybrane grupy").check()
    dialog.get_by_label("+ grupa").select_option("hydro")
    images.snap("12-sharing", dialog)
    images.click("Zapisz", dialog)

    images.view("catalog", q=SHEET)
    row = page.locator(".cat-row:not(.head)").filter(has_text=f"{SHEET}.asc")
    row.click()
    drawer = page.locator(".file-card")
    images.click("Dodaj do projektu…", drawer)
    dialog.get_by_label("Nazwa nowego zestawu").fill("Analiza 2025")
    images.click("Przypnij", dialog)
    expect(dialog).to_contain_text("przypięte 1")
    page.keyboard.press("Escape")
    images.snap("03-file-card", drawer)
    drawer.locator("summary", has_text="Porównaj z…").click()
    drawer.locator('a[href*="view=compare"]').last.click()
    expect(images.button("Kurtyna")).to_be_visible()
    details = page.locator("main")
    expect(images.button("Eksportuj CSV")).to_be_visible()
    images.map_ready()
    expect(page.locator(".cmp-pane canvas").first).to_be_visible()
    expect(page.locator(".cmp-side .spinner")).to_have_count(0, timeout=60_000)
    # a preview a busy computer did not finish makes no picture of the comparison
    expect(images.button("cieniowanie")).to_be_visible()
    clip = details.bounding_box()
    assert clip is not None
    images.snap("06-comparison", clip=clip)
    with page.expect_download():
        images.click("Eksportuj CSV")
    images.view("projects", project=PROJECT_ID)
    expect(page.get_by_text("Analiza 2025", exact=True)).to_be_visible()
    images.click("Weryfikuj")
    images.click("Eksportuj…")
    export = page.get_by_role("form", name="Nowy eksport")
    export.get_by_label("Nazwa", exact=True).fill("pokaz")
    export.get_by_label("Utwórz też plik ZIP").check()
    images.click("Zapisz eksport", export)
    with page.expect_download():
        page.get_by_role("link", name="Pobierz ZIP").click()
    images.snap("09-project", page.locator("#projects-right"))


def snapshots(images: Images) -> None:
    """Scan a synthetic own file, capture a saved and a changed working file."""
    page = images.page
    data = images.root / "projects/przyklad/data"
    data.mkdir(exist_ok=True)
    file = data / "punkty.geojson"

    def write_point(longitude: float) -> None:
        feature = {
            "type": "Feature",
            "geometry": {"type": "Point", "coordinates": [longitude, 50.07]},
            "properties": {"nazwa": "Punkt pokazowy"},
        }
        file.write_text(
            json.dumps({"type": "FeatureCollection", "features": [feature]}),
            encoding="utf-8",
        )

    write_point(19.95)
    own = page.locator(".own-group")
    images.click("Odśwież", own)
    own.get_by_role("link", name=file.name).click()
    card = page.get_by_role("dialog", name=file.name)
    images.click("Zrób migawkę…", card)
    plan = page.locator("dialog.own-plan")
    plan.get_by_label("Opis migawki").fill("Stan przed zmianą")
    images.click("Zrób migawkę", plan)
    expect(plan.locator(".job-summary")).to_contain_text("zapisana", timeout=45_000)
    images.click("Zamknij", plan)
    expect(card.get_by_text(re.compile("bez zmian od migawki"))).to_be_visible()
    images.snap("+own-snapshot", card)
    write_point(19.96)
    page.keyboard.press("Escape")
    # Scans of the same folder are rate-limited to one a minute. The worker's
    # next scheduled scan would be slower, so take the changed file's shot
    # after another isolated CLI scan of this same fixture.
    cli = str(Path(sys.executable).with_name("archiwista"))
    subprocess.run(
        [cli, "file", "scan", "--project", PROJECT_ID],
        env=environment(images.root),
        cwd=images.root,
        check=True,
        stdout=subprocess.DEVNULL,
    )
    page.reload()
    own.get_by_role("link", name=file.name).click()
    expect(card.get_by_text(re.compile("zmieniony od migawki"))).to_be_visible()
    images.snap("+own-changed", card)
    page.keyboard.press("Escape")


def capture(images: Images) -> None:
    """Walk the main guide journeys, taking pictures in Polish, light theme."""
    page = images.page
    page.goto(images.origin)
    page.get_by_label("Konto").fill(ACCOUNT)
    page.get_by_label("Hasło", exact=True).fill("haslo-do-proby-odmowy")
    images.click("Zaloguj")
    expect(page.get_by_text("Nieprawidłowe konto albo hasło.")).to_be_visible()
    images.snap("10-sign-in", page.locator("form"), top=58)
    page.get_by_label("Hasło", exact=True).fill(PASSWORD)
    images.click("Zaloguj")
    page.get_by_role("navigation", name="Widoki").wait_for()
    wait_indexed(page)
    images.click("Motyw: systemowy")
    images.view("map", center=MAP_CENTRE, zoom=MAP_ZOOM)
    images.map_ready()
    page.get_by_placeholder(re.compile(r"np\. N-34")).fill(SHEET)
    images.click("Wybierz")
    area_files = page.get_by_role("link", name="Pokaż pliki obszaru w Katalogu")
    expect(area_files).to_be_visible()
    images.snap("02-selection", page.get_by_role("region", name="Obszar"))
    source = page.get_by_role("region", name="U źródła")
    images.snap("04-at-source", source)
    area = parse_qs(urlsplit(page.url).query)["area_id"][0]
    images.view("map", area_id=area, center=MAP_CENTRE, zoom=MAP_ZOOM, show="all")
    images.map_ready()
    images.click("Wybór")
    expect(page.locator(".map-count")).to_contain_text("6 obrysów w widoku")
    expect(page.locator(".map-count-busy .spinner")).to_have_count(0)
    images.snap("01-map")

    project(images)
    snapshots(images)
    images.view("store")
    commands = page.get_by_role("region", name="Polecenia producenta")
    expect(commands).to_be_visible()
    images.snap("05-producer-command", commands, height=540)
    images.snap("+store", page.locator("main"))
    images.view("jobs")
    expect(images.button("Dziennik").first).to_be_visible()
    images.snap("07-jobs", page.locator("main"), width=1110, height=610)
    remaining(images)


def remaining(images: Images) -> None:
    """Capture administration, user preferences and station views."""
    page = images.page
    images.view("jobs", tab="schedule")
    expect(page.locator('[data-entry="noc"]')).to_contain_text("wstrzymany")
    images.snap("08-schedule", page.locator("main"), height=320)
    images.view("log")
    expect(images.button("Eksportuj CSV")).to_be_visible()
    today = datetime.now(ZoneInfo("Europe/Warsaw")).date().isoformat()
    page.get_by_label("Od dnia").fill(today)
    page.get_by_label("Do dnia").fill(today)
    log = page.locator(".log-page")
    log.get_by_role("heading", name="Dziennik działań").click()
    last_column = log.get_by_role("columnheader", name="Adres")
    last_column.wait_for()
    frame = log.bounding_box()
    edge = last_column.bounding_box()
    assert frame is not None and edge is not None
    images.snap("13-log", log, width=int(edge["x"] - frame["x"]), top=56, height=475)
    images.button(re.compile(r"^Konto: ")).click()
    images.snap("11-account-menu", page.locator(".account-panel"))
    images.click("Moje ścieżki…")
    dialog = page.get_by_role("dialog", name="Moje ścieżki")
    images.click("Dodaj", dialog)
    dialog.get_by_label("Na serwerze, ścieżka 1").fill("/srv/dane")
    dialog.get_by_label("U mnie, ścieżka 1").fill("Y:\\dane")
    images.click("Zapisz", dialog)
    expect(dialog.get_by_role("status")).to_have_text("Zapisano.")
    images.snap("+own-paths", dialog)
    page.keyboard.press("Escape")

    for view, control in (("accounts", "Nowe konto"), ("groups", "Nowa grupa")):
        images.view(view)
        expect(images.button(control)).to_be_visible()
        images.snap(f"+{view}", page.locator(".admin-page"), height=380)
    images.view("setup")
    expect(page.locator(".wizard")).to_be_visible()
    images.snap("+settings", page.locator("main"))
    images.view("catalog", product="nmt", q=SHEET)
    expect(page.locator(".cat-row:not(.head)").filter(has_text=SHEET)).to_be_visible()
    images.snap("+catalog", page.locator("main"))
    images.click("Oś czasu")
    expect(page.locator(".tl-cell.has").first).to_be_visible()
    images.snap("+file-timeline", page.locator("main"))
    images.view("catalog", product="hydro", dataset=DATASET)
    expect(page.locator(".st-name").first).to_be_visible()
    images.snap("+station-catalog", page.locator("main"))
    images.click("Oś czasu")
    images.snap("+station-timeline", page.locator("main"))
    images.view("catalog", product="hydro", station=STATION, station_tab="meta")
    card = page.get_by_role("dialog")
    expect(card.get_by_role("tab", name="Metadane")).to_be_visible()
    images.snap("+station-card", card)
    images.tab("Wykres", card)
    expect(card.locator(".sch-plot [data-series]").first).to_be_visible()
    images.snap("+station-chart", card)
    images.view(
        "station-compare",
        stations=f"{STATION},demo/CHMU/0-203-1-900002",
        dataset=DATASET,
        variable="H",
    )
    expect(page.get_by_role("searchbox", name="Dodaj stację")).to_be_visible()
    images.snap("+station-compare", page.locator("main"))
    images.view("map", product="hydro", dataset="pl.imgw.hydro_daily")
    images.map_ready()
    images.click("Wybór")
    expect(page.locator(".map-count")).to_contain_text("w widoku")
    images.settle()
    images.snap("+station-map", page.locator(".map-canvas"))
    images.view("map", product="nmt")
    page.get_by_placeholder(re.compile(r"np\. N-34")).fill(SHEET)
    images.click("Wybierz")
    images.click("Wachlarz")
    images.click("Wybór")
    expect(page.get_by_text("podglądy: 1 z 1")).to_have_count(2, timeout=60_000)
    images.snap("+fan", page.locator("main"), top=50, height=610)


def main() -> None:
    """Use Chromium, ImageMagick and a temporary directory on a local disk."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scratch", type=Path, help="where to build the test stores")
    args = parser.parse_args()
    root = (args.scratch or Path("/tmp")) / "dane-pokazowe"
    root.mkdir(mode=0o700)
    try:
        with server(root) as origin, sync_playwright() as playwright:
            browser = playwright.chromium.launch(
                args=[
                    "--enable-unsafe-swiftshader",
                    "--use-gl=angle",
                    "--use-angle=swiftshader",
                    "--lang=pl-PL",
                ],
                env={**os.environ, "LANG": "pl_PL.UTF-8", "LC_ALL": "pl_PL.UTF-8"},
            )
            page = browser.new_page(
                viewport={"width": 1440, "height": 900},
                device_scale_factor=1,
                color_scheme="light",
                locale="pl-PL",
                timezone_id="Europe/Warsaw",
                ignore_https_errors=True,
            )
            page.set_default_timeout(30_000)
            expect.set_options(timeout=15_000)
            capture(Images(page, origin, root))
    finally:
        # Archiwista makes snapshot directories read-only before publishing them.
        for directory, _, _ in os.walk(root / "projects"):
            Path(directory).chmod(0o700)
        shutil.rmtree(root)


if __name__ == "__main__":
    main()

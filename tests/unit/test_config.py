"""Consumer-facing checks for TOML settings, validation, and the settings service."""

import json
import os
import stat
import tomllib
from collections.abc import Iterator
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath

import pytest

from archiwista.basemaps import catalogue_entry
from archiwista.config import (
    AppSettings,
    BasemapConfig,
    ConfigStore,
    Mount,
    SettingsService,
    SettingsValidationError,
    StoreConfig,
    TeamSettings,
    detect_store_kind,
    dump_settings,
    mount_of,
    parse_settings,
    validate_settings,
)
from archiwista.sources import SourceState


@dataclass
class ProbeRegistry:
    """Registry whose probe reports available unless a root is listed.

    ``probed`` records each probed root with its kind (``True``: a data root).
    """

    failing: dict[Path, SourceState] = field(default_factory=dict)
    probed: list[tuple[Path, bool]] = field(default_factory=list)

    def states(self) -> tuple[SourceState, ...]:
        """Report an available Kartograf plugin."""
        return (SourceState(producer="kartograf", status="available"),)

    def probe(self, producer: str, root: Path, *, data: bool = False) -> SourceState:
        """Record the probe and report the configured state."""
        self.probed.append((root, data))
        return self.failing.get(
            root, SourceState(producer=producer, status="available", store=str(root))
        )


def make_store(store_id: str, root: Path | None, **values: object) -> StoreConfig:
    """Build a valid local store with the Kartograf directory ``root`` (or none)."""
    return StoreConfig.model_validate(
        {"id": store_id, "name": store_id.title(), "kartograf": root, **values}
    )


@pytest.fixture
def roots(tmp_path: Path) -> Iterator[tuple[Path, Path]]:
    """Two separate, existing store directories."""
    first = tmp_path / "nas" / "kartograf"
    second = tmp_path / "local" / "kartograf"
    first.mkdir(parents=True)
    second.mkdir(parents=True)
    yield first, second
    for path in (first, second):
        path.chmod(stat.S_IRWXU)


def test_config_store_round_trip_restores_all_settings(
    tmp_path: Path, roots: tuple[Path, Path]
) -> None:
    """Saved settings, including Windows aliases and quotes, load back equal."""
    settings = AppSettings(
        port=8123,
        offline=True,
        scan_threads=3,
        scan_interval_local_min=2,
        scan_interval_share_min=30,
        full_scan_interval_h=6,
        project_dirs=(tmp_path / "projekty",),
        stores=(
            make_store(
                "zespol",
                roots[0],
                name='Zespół "NAS"',
                kind="share",
                path_aliases={
                    str(roots[0].parent) + "/": "Z:\\",
                    "/mnt/b": "\\\\nas\\b",
                },
            ),
            make_store("dom", roots[1], kind="local"),
        ),
        basemaps=("openfreemap", "gugik-ortho"),
        basemap_mirrors={"openfreemap": "https://kafle.example.org/planet"},
        basemap_extra=(
            BasemapConfig(
                id="orto-gminy",
                name='Ortofotomapa "gminy"',
                kind="wms",
                url="https://mapy.geoportal.gov.pl/wss/service/WMS?LAYERS=Raster",
                attribution="© GUGiK",
            ),
        ),
        store_write_for_all=True,
        default_project_visibility="private",
        own_data_dirs={str(tmp_path / "projekty" / "raba"): '/mnt/nas/dane "raba"'},
    )
    store = ConfigStore(tmp_path / "config" / "config.toml")

    store.save(settings)

    assert store.load() == settings


def test_config_store_reads_hand_written_spec_toml(tmp_path: Path) -> None:
    """The SPEC 5.5 store entry is accepted; a missing kind is detected."""
    path = tmp_path / "config.toml"
    path.write_text(
        "offline = true\n"
        "[[stores]]\n"
        'id = "zespol"\n'
        'name = "Zespół"\n'
        'kartograf = "/mnt/nas/kartograf"\n'
        "path_aliases = { \"/mnt/nas/\" = 'Z:\\' }\n",
        encoding="utf-8",
    )

    settings = ConfigStore(path).load()

    store = settings.stores[0]
    assert settings.offline is True
    assert store.kartograf == Path("/mnt/nas/kartograf")
    assert store.path_aliases == {"/mnt/nas/": "Z:\\"}
    assert store.kind == detect_store_kind(Path("/mnt/nas/kartograf"))


def test_config_store_missing_file_gives_specified_defaults(tmp_path: Path) -> None:
    """Without a file Archiwista offers every catalogue base map and v0.1 limits."""
    settings = ConfigStore(tmp_path / "absent.toml").load()

    assert settings.stores == ()
    assert settings.offline is False
    assert settings.scan_threads == 8
    assert settings.scan_interval_s("local") == 5 * 60
    assert settings.scan_interval_s("share") == 15 * 60
    assert settings.full_scan_interval_h == 24
    assert settings.basemaps == ("openfreemap", "gugik-osm", "gugik-ortho")
    assert settings.basemap_mirrors == {}
    assert settings.basemap_extra == ()
    assert settings.store_write_for_all is False
    assert settings.default_project_visibility == "public"
    assert settings.network_jobs_per_person == 2
    assert settings.action_log_retention_days == 365
    assert settings.team.enabled is False


@pytest.mark.usefixtures("polish")
def test_config_store_invalid_toml_reported_in_polish(tmp_path: Path) -> None:
    """A syntax error names the file instead of raising a parser traceback."""
    path = tmp_path / "config.toml"
    path.write_text("port = \n", encoding="utf-8")

    with pytest.raises(SettingsValidationError) as error:
        ConfigStore(path).load()

    assert error.value.problems[0].code == "invalid_toml"
    assert "nie jest poprawnym TOML" in error.value.problems[0].message


@pytest.mark.usefixtures("polish")
def test_config_store_refuses_derived_values_in_the_file(tmp_path: Path) -> None:
    """What ``nogat.toml`` gives is never read from ``config.toml`` (ADR-066)."""
    path = tmp_path / "config.toml"
    path.write_text('[derived]\nproject_dir = "/srv/nogat/projects"\n', "utf-8")

    with pytest.raises(SettingsValidationError) as error:
        ConfigStore(path).load()

    (problem,) = error.value.problems
    assert problem.field == "derived"
    assert "nieznane ustawienie" in problem.message


@pytest.mark.usefixtures("polish")
def test_config_parse_reports_every_invalid_field() -> None:
    """Each bad value is reported with its location and a Polish reason."""
    with pytest.raises(SettingsValidationError) as error:
        parse_settings(
            {
                "port": 80,
                "colour": "red",
                "project_dirs": ["projekty"],
                "default_project_visibility": "users",
                "stores": [
                    {"id": "a", "name": "A", "kartograf": "/a", "kind": "local"},
                    {"id": "a", "name": "B", "kartograf": "/b", "kind": "local"},
                ],
            }
        )

    messages = {problem.field: problem.message for problem in error.value.problems}
    assert "mniejsza niż 1024" in messages["port"]
    assert "nieznane ustawienie" in messages["colour"]
    assert "bezwzględna" in messages["project_dirs[0]"]
    assert "„a” powtarza się" in messages["stores"]
    assert "public, private" in messages["default_project_visibility"]


@pytest.mark.parametrize("hours", [1, 720])
def test_config_full_scan_interval_accepts_bounds(hours: int) -> None:
    """The full control scan may run every hour or every 30 days."""
    assert parse_settings({"full_scan_interval_h": hours}).full_scan_interval_h == hours


@pytest.mark.parametrize("hours", [0, 721])
def test_config_full_scan_interval_rejects_out_of_range(hours: int) -> None:
    """An interval under an hour or over 30 days is refused for its field."""
    with pytest.raises(SettingsValidationError) as error:
        parse_settings({"full_scan_interval_h": hours})

    assert [problem.field for problem in error.value.problems] == [
        "full_scan_interval_h"
    ]


OWN_BASEMAP: dict[str, object] = {
    "id": "gmina",
    "name": "Mapa gminy",
    "url": "https://kafle.gmina.example/{z}/{x}/{y}.png",
    "attribution": "© Gmina",
}
MIRROR = "https://kafle.example.org:8443/osm/{z}/{x}/{y}.png"


def problems_of(data: dict[str, object]) -> dict[str, str]:
    """Return the message of each field ``parse_settings`` refuses in ``data``."""
    with pytest.raises(SettingsValidationError) as error:
        parse_settings(data)
    return {problem.field: problem.message for problem in error.value.problems}


@pytest.mark.usefixtures("polish")
def test_config_basemaps_refuses_an_id_outside_the_catalogue() -> None:
    """An id the catalogue lacks is refused at its place, naming the known ones."""
    problems = problems_of({"basemaps": ["openfreemap", "osm"]})

    assert list(problems) == ["basemaps[1]"]
    assert "„osm”" in problems["basemaps[1]"]
    assert "openfreemap, gugik-osm, gugik-ortho" in problems["basemaps[1]"]


def test_config_basemaps_kept_in_the_catalogue_order_once_each() -> None:
    """Whatever order a file gives, the switcher's is the catalogue's."""
    settings = parse_settings(
        {"basemaps": ["gugik-ortho", "openfreemap", "gugik-ortho"]}
    )

    assert settings.basemaps == ("openfreemap", "gugik-ortho")


@pytest.mark.parametrize(
    ("mirrors", "reason"),
    [
        ({"osm": MIRROR}, "katalog Nogata nie ma podkładu „osm”"),
        ({"gugik-osm": "kafle.example.org/{z}/{x}/{y}.png"}, "http:// albo https://"),
        ({"openfreemap": "https://kafle.example.org/{z}/{x}/{y}.pbf"}, "TileJSON"),
        ({"gugik-osm": "https://kafle.example.org/osm/tile.png"}, "{z}, {x} i {y}"),
    ],
    ids=["unknown_entry", "no_origin", "vector_tiles", "raster_without_tokens"],
)
@pytest.mark.usefixtures("polish")
def test_config_basemap_mirrors_refuse_a_copy_the_page_could_not_draw(
    mirrors: dict[str, str], reason: str
) -> None:
    """A copy is of a catalogue entry, at an http(s) address of the entry's kind."""
    problems = problems_of({"basemap_mirrors": mirrors})

    assert list(problems) == ["basemap_mirrors"]
    assert reason in problems["basemap_mirrors"]


def test_config_basemap_mirrors_accept_a_wms_copy_of_an_entry_not_allowed() -> None:
    """A raster copy may be a WMS template; a copy of an entry not offered is unused."""
    wms = "https://wms.example.org/osm?LAYERS=osm&BBOX={bbox-epsg-3857}"

    settings = parse_settings(
        {"basemaps": ["openfreemap"], "basemap_mirrors": {"gugik-osm": wms}}
    )

    assert settings.basemap_mirrors == {"gugik-osm": wms}
    assert [entry["id"] for entry in settings.basemap_entries()] == ["openfreemap"]
    assert settings.basemap_origins() == ("https://tiles.openfreemap.org",)


@pytest.mark.parametrize(
    ("given", "field", "reason"),
    [
        ({"id": "Gmina"}, "id", "małe litery, cyfry"),
        ({"id": "gugik-osm"}, "id", "„gugik-osm” to podkład z katalogu Nogata"),
        ({"id": "none"}, "id", "„none” to podkład z katalogu Nogata"),
        ({"attribution": None}, "attribution", "brak wymaganej wartości"),
        ({"attribution": "  "}, "attribution", "nie może być pusta"),
    ],
    ids=["pattern", "catalogue_id", "none", "no_attribution", "blank_attribution"],
)
@pytest.mark.usefixtures("polish")
def test_config_basemap_extra_needs_an_own_id_and_a_credit(
    given: dict[str, object], field: str, reason: str
) -> None:
    """An own base map's id is no catalogue id or ``none``; its credit is required."""
    table = {
        key: value
        for key, value in {**OWN_BASEMAP, **given}.items()
        if value is not None
    }

    problems = problems_of({"basemap_extra": [table]})

    assert list(problems) == [f"basemap_extra[0].{field}"]
    assert reason in problems[f"basemap_extra[0].{field}"]


@pytest.mark.parametrize(
    ("kind", "url", "reason"),
    [
        ("xyz", "https://tiles.example/tile.png", "{z}, {x} i {y}"),
        ("vector", "https://tiles.example/{z}/{x}/{y}.pbf", "adres TileJSON"),
        ("wms", "file:///srv/wms", "http:// albo https://"),
    ],
)
@pytest.mark.usefixtures("polish")
def test_config_basemap_url_fits_its_kind(kind: str, url: str, reason: str) -> None:
    """XYZ needs a tile template, a vector basemap its TileJSON; each an origin."""
    problems = problems_of(
        {"basemap_extra": [{**OWN_BASEMAP, "kind": kind, "url": url}]}
    )

    assert reason in problems["basemap_extra[0]"]


@pytest.mark.usefixtures("polish")
def test_config_basemap_extra_ids_are_unique() -> None:
    """Two own base maps with one id would be one choice in the switcher."""
    problems = problems_of(
        {"basemap_extra": [OWN_BASEMAP, {**OWN_BASEMAP, "name": "Druga mapa"}]}
    )

    assert "„gmina” powtarza się" in problems["basemap_extra"]


def test_config_basemap_entries_give_a_copy_its_provider_s_place_then_the_own() -> None:
    """Allowed entries in the catalogue's order, a copy's address in place, own last."""
    # Arrange
    settings = AppSettings(
        basemaps=("gugik-ortho", "openfreemap"),
        basemap_mirrors={"openfreemap": "https://kafle.example.org/planet"},
        basemap_extra=(
            BasemapConfig(
                id="orto-gminy",
                name="Ortofotomapa gminy",
                kind="wms",
                url="https://WMS.Gmina.example:443/wms?LAYERS=Orto&VERSION=1.3.0",
                attribution="© Gmina",
                grayscale=True,
            ),
        ),
    )

    # Act
    entries = settings.basemap_entries()
    offline = settings.model_copy(update={"offline": True})

    # Assert
    copy, ortho, own = entries
    assert [entry["id"] for entry in entries] == [
        "openfreemap",
        "gugik-ortho",
        "orto-gminy",
    ]
    assert (copy["url"], copy["origin"]) == (
        "https://kafle.example.org/planet",
        "https://kafle.example.org",
    )
    assert (copy["label"], copy["kind"], copy["credit"]["text"]) == (
        "OpenFreeMap szary",
        "vector",
        "OpenFreeMap © OpenMapTiles, dane © autorzy OpenStreetMap",
    )
    entry = catalogue_entry("openfreemap")
    assert entry is not None and entry["url"] == "https://tiles.openfreemap.org/planet"
    assert ortho["origin"] == "https://mapy.geoportal.gov.pl"
    assert own["url"].endswith(
        "&CRS=EPSG%3A3857&WIDTH=256&HEIGHT=256&BBOX={bbox-epsg-3857}"
    )
    assert {key: value for key, value in own.items() if key != "url"} == {
        "id": "orto-gminy",
        "label": "Ortofotomapa gminy",
        "kind": "raster",
        "origin": "https://wms.gmina.example",
        "minzoom": None,
        "maxzoom": None,
        "bounds": None,
        "grey": True,
        "default": False,
        "credit": {"text": "© Gmina", "links": []},
        "blocks": None,
    }
    assert offline.basemap_entries() == ()
    assert offline.basemap_origins() == ()


def test_config_basemap_origins_each_once_a_copy_s_in_its_entry_s_place() -> None:
    """A copy replaces only its entry's origin; a provider another entry uses stays."""
    settings = AppSettings(basemap_mirrors={"gugik-osm": MIRROR})

    assert settings.basemap_origins() == (
        "https://tiles.openfreemap.org",
        "https://kafle.example.org:8443",
        "https://mapy.geoportal.gov.pl",
    )


TEAM = {
    "enabled": True,
    "origin": "https://archiwista.example.org",
    "tls_cert": "/etc/archiwista/tls/fullchain.pem",
    "tls_key": "/etc/archiwista/tls/privkey.pem",
    "trusted_proxies": ["127.0.0.1", "192.0.2.0/24"],
    "proxy_user_header": "X-Remote-User",
    "proxy_autocreate": True,
}


def test_config_store_round_trip_keeps_the_team_table(
    tmp_path: Path, roots: tuple[Path, Path]
) -> None:
    """[team] is a table after the scalars and loads back equal, before the stores."""
    settings = AppSettings(
        stores=(make_store("zespol", roots[0]),),
        network_jobs_per_person=3,
        action_log_retention_days=30,
        team=TeamSettings.model_validate(TEAM),
    )
    store = ConfigStore(tmp_path / "config.toml")

    store.save(settings)

    text = store.path.read_text("utf-8")
    assert store.load() == settings
    assert tomllib.loads(text)["team"] == TEAM
    assert text.index("action_log_retention_days =") < text.index("\n[team]\n")
    assert text.index("\n[team]\n") < text.index("\n[[stores]]\n")


def test_config_store_writes_no_team_table_for_local_mode(tmp_path: Path) -> None:
    """The table of the defaults (local mode) is left out of the file."""
    store = ConfigStore(tmp_path / "config.toml")

    store.save(AppSettings(network_jobs_per_person=1))

    assert "team" not in tomllib.loads(store.path.read_text("utf-8"))
    assert store.load() == AppSettings(network_jobs_per_person=1)


def test_config_team_origin_kept_lower_case_without_the_https_port() -> None:
    """An origin compares with a browser's Origin; proxies keep what was written."""
    team = parse_settings(
        {
            "team": {
                "enabled": True,
                "origin": "HTTPS://Archiwista.Example.Org:443",
                "trusted_proxies": [" 192.0.2.7 ", "2001:db8::/120", "203.0.113.0/24"],
            }
        }
    ).team
    other_port = parse_settings({"team": {"origin": "https://[2001:DB8::5]:8443"}}).team

    assert team.origin == "https://archiwista.example.org"
    assert team.trusted_proxies == ("192.0.2.7", "2001:db8::/120", "203.0.113.0/24")
    assert other_port.origin == "https://[2001:db8::5]:8443"


@pytest.mark.parametrize(
    ("team", "field"),
    [
        ({"enabled": True}, "team.origin"),
        ({"origin": "http://archiwista.example.org"}, "team.origin"),
        ({"origin": "https://archiwista.example.org/"}, "team.origin"),
        ({"origin": "https://archiwista.example.org/archiwista"}, "team.origin"),
        ({"origin": "https://kasia@archiwista.example.org"}, "team.origin"),
        ({"origin": "https://archiwista.example.org?a=1"}, "team.origin"),
        ({"origin": "https://archiwista firma"}, "team.origin"),
        ({"origin": "https://archiwista.example.org:0"}, "team.origin"),
        ({"origin": "archiwista.example.org"}, "team.origin"),
        ({"tls_cert": "/etc/tls/cert.pem"}, "team.tls_key"),
        ({"tls_key": "/etc/tls/key.pem"}, "team.tls_key"),
        ({"tls_cert": "cert.pem", "tls_key": "/etc/tls/key.pem"}, "team.tls_cert"),
        ({"trusted_proxies": ["0.0.0.0/0"]}, "team.trusted_proxies[0]"),
        (
            {"trusted_proxies": ["127.0.0.1", "198.51.100.0/16"]},
            "team.trusted_proxies[1]",
        ),
        ({"trusted_proxies": ["192.0.2.0/23"]}, "team.trusted_proxies[0]"),
        ({"trusted_proxies": ["2001:db8::/64"]}, "team.trusted_proxies[0]"),
        ({"trusted_proxies": ["proxy.example.org"]}, "team.trusted_proxies[0]"),
        ({"proxy_user_header": "X-Remote-User"}, "team.proxy_user_header"),
        ({"proxy_autocreate": True}, "team.proxy_autocreate"),
        ({"login": "ldap"}, "team.login"),
    ],
)
def test_config_team_problems_name_their_field(
    team: dict[str, object], field: str
) -> None:
    """Each rule of the table [team] refuses its value at its own field."""
    with pytest.raises(SettingsValidationError) as error:
        parse_settings({"team": team})

    assert [problem.field for problem in error.value.problems] == [field]


@pytest.mark.parametrize(
    "header",
    [
        "Host",
        "cookie",
        "Authorization",
        "ORIGIN",
        "X-Forwarded-User",
        "x-forwarded-for",
        "X-Archiwista-User",
        "X Remote User",
        "X-Remote-User:",
        "",
    ],
)
def test_config_team_refuses_a_header_name_a_proxy_may_not_use(header: str) -> None:
    """The person's header is a token outside the request's and Archiwista's own."""
    team = {"trusted_proxies": ["192.0.2.2"], "proxy_user_header": header}

    with pytest.raises(SettingsValidationError) as error:
        parse_settings({"team": team})

    assert [problem.field for problem in error.value.problems] == [
        "team.proxy_user_header"
    ]


@pytest.mark.parametrize(
    ("key", "value", "accepted"),
    [
        ("network_jobs_per_person", 1, True),
        ("network_jobs_per_person", 10, True),
        ("network_jobs_per_person", 0, False),
        ("network_jobs_per_person", 11, False),
        ("action_log_retention_days", 30, True),
        ("action_log_retention_days", 3650, True),
        ("action_log_retention_days", 29, False),
        ("action_log_retention_days", 3651, False),
    ],
)
def test_config_team_numbers_within_their_bounds(
    key: str, value: int, accepted: bool
) -> None:
    """One to ten network jobs per person; a month to ten years of the action log."""
    if accepted:
        assert getattr(parse_settings({key: value}), key) == value
        return
    with pytest.raises(SettingsValidationError) as error:
        parse_settings({key: value})
    assert [problem.field for problem in error.value.problems] == [key]


def test_config_store_failed_save_keeps_previous_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """An interrupted save leaves the old settings and no temporary file."""
    store = ConfigStore(tmp_path / "config.toml")
    store.save(AppSettings(port=8100))

    def fail_replace(src: object, dst: object) -> None:
        raise OSError("disk full")

    monkeypatch.setattr(os, "replace", fail_replace)
    with pytest.raises(OSError, match="disk full"):
        store.save(AppSettings(port=8200))

    assert store.load().port == 8100
    assert sorted(path.name for path in tmp_path.iterdir()) == ["config.toml"]


def test_config_validate_accepts_several_stores_and_read_only_root(
    roots: tuple[Path, Path],
) -> None:
    """Archiwista only reads, so a read-only store root is valid."""
    roots[0].chmod(stat.S_IRUSR | stat.S_IXUSR)
    registry = ProbeRegistry()
    settings = AppSettings(
        stores=(make_store("a", roots[0]), make_store("b", roots[1]))
    )

    assert validate_settings(settings, registry) == ()
    assert registry.probed == [(root, False) for root in roots]


@pytest.mark.skipif(os.geteuid() == 0, reason="root ignores directory permissions")
def test_config_validate_rejects_unreadable_root(roots: tuple[Path, Path]) -> None:
    """A root the user cannot list is rejected before probing the producer."""
    roots[0].chmod(0)
    registry = ProbeRegistry()

    problems = validate_settings(
        AppSettings(stores=(make_store("a", roots[0]),)), registry
    )

    assert [(p.code, p.field) for p in problems] == [
        ("root_unreadable", "stores[0].kartograf")
    ]
    assert registry.probed == []


@pytest.mark.usefixtures("polish")
def test_config_validate_rejects_missing_root(tmp_path: Path) -> None:
    """A disconnected share is reported, not silently accepted."""
    problems = validate_settings(
        AppSettings(stores=(make_store("a", tmp_path / "absent"),)), ProbeRegistry()
    )

    assert [p.code for p in problems] == ["root_missing"]
    assert "udział nie jest podłączony" in problems[0].message


def test_config_validate_rejects_nested_producer_directories(
    roots: tuple[Path, Path],
) -> None:
    """A store inside another store, or the same directory twice, is rejected.

    Any two of a store's three directories count, Obserwator's data root too.
    """
    inner = roots[0] / "nmt"
    inner.mkdir()
    raw = roots[1].parent / "obserwator"
    (raw / "data").mkdir(parents=True)
    settings = AppSettings(
        stores=(
            make_store("a", roots[0]),
            make_store("b", inner),
            make_store("c", roots[1]),
            make_store("d", roots[1]),
            make_store("e", None, obserwator=raw, obserwator_data=raw / "data"),
            make_store("f", None, obserwator_data=roots[1]),
        )
    )

    problems = validate_settings(settings, ProbeRegistry())

    assert [(p.code, p.field) for p in problems] == [
        ("root_nested", "stores[1].kartograf"),
        ("root_nested", "stores[3].kartograf"),
        ("root_nested", "stores[4].obserwator_data"),
        ("root_nested", "stores[5].obserwator_data"),
    ]


def test_config_validate_reports_incompatible_store(roots: tuple[Path, Path]) -> None:
    """The producer's own reason is shown when the directory is not its store."""
    registry = ProbeRegistry(
        failing={
            roots[0]: SourceState(
                producer="kartograf", status="incompatible", detail="schema x/2"
            )
        }
    )

    problems = validate_settings(
        AppSettings(stores=(make_store("a", roots[0]),)), registry
    )

    assert [p.code for p in problems] == ["source_incompatible"]
    assert "schema x/2" in problems[0].message


def test_config_validate_carries_reason_and_hint_of_a_refused_store(
    roots: tuple[Path, Path],
) -> None:
    """What a producer says about a directory it refuses reaches the problem."""
    refused = SourceState(
        producer="kartograf",
        status="incompatible",
        detail="no marker",
        reason="no_marker",
        hint="run the init command",
    )
    settings = AppSettings(
        stores=(make_store("a", roots[0]), make_store("b", roots[1]))
    )
    registry = ProbeRegistry(failing={roots[0]: refused})

    problems = validate_settings(settings, registry)
    error = SettingsValidationError(problems)

    assert [(p.code, p.field, p.reason, p.hint) for p in problems] == [
        (
            "source_incompatible",
            "stores[0].kartograf",
            "no_marker",
            "run the init command",
        )
    ]
    assert error.details["problems"] == [
        {
            "code": "source_incompatible",
            "field": "stores[0].kartograf",
            "message": problems[0].message,
            "reason": "no_marker",
            "hint": "run the init command",
        }
    ]


def test_config_problem_without_reason_has_only_code_field_and_message(
    roots: tuple[Path, Path],
) -> None:
    """A probe with nothing to add leaves the members of the problem as they were."""
    failing = SourceState(producer="kartograf", status="error", detail="boom")
    registry = ProbeRegistry(failing={roots[0]: failing})

    problems = validate_settings(
        AppSettings(stores=(make_store("a", roots[0]),)), registry
    )

    assert (problems[0].reason, problems[0].hint) == (None, None)
    assert set(SettingsValidationError(problems).details["problems"][0]) == {
        "code",
        "field",
        "message",
    }


def test_config_validate_skips_unchanged_disconnected_store(tmp_path: Path) -> None:
    """Changing offline mode works while an existing share is unplugged."""
    previous = AppSettings(stores=(make_store("a", tmp_path / "unplugged"),))
    changed = previous.model_copy(update={"offline": True})

    assert validate_settings(changed, ProbeRegistry(), previous=previous) == ()


def _mark(directory: Path, marker: str) -> Path:
    """Create ``directory`` holding the marker file of a producer's store."""
    directory.mkdir(parents=True, exist_ok=True)
    (directory / marker).write_text("{}", encoding="utf-8")
    return directory


def test_config_store_keeps_the_directories_it_has_and_loads_old_files(
    tmp_path: Path,
) -> None:
    """Stores of any of their directories round-trip; an old file is unchanged."""
    # Arrange
    old = tmp_path / "old.toml"
    old.write_text(
        "[[stores]]\n"
        'id = "zespol"\n'
        'name = "Zespół"\n'
        'kartograf = "/mnt/nas/kartograf"\n',
        encoding="utf-8",
    )
    settings = AppSettings(
        stores=(
            make_store("kart", tmp_path / "k"),
            make_store("obserwator", None, obserwator=tmp_path / "i"),
            make_store("both", tmp_path / "b", obserwator=tmp_path / "bi"),
            make_store(
                "roots", None, obserwator=tmp_path / "r", obserwator_data=tmp_path / "d"
            ),
            make_store("data", None, obserwator_data=tmp_path / "dd"),
        )
    )
    config = ConfigStore(tmp_path / "config.toml")

    # Act
    loaded = ConfigStore(old).load().stores[0]
    config.save(settings)
    text = config.path.read_text(encoding="utf-8")

    # Assert
    assert config.load() == settings
    assert [store.directory_paths() for store in settings.stores] == [
        {"kartograf": tmp_path / "k"},
        {"obserwator": tmp_path / "i"},
        {"kartograf": tmp_path / "b", "obserwator": tmp_path / "bi"},
        {"obserwator": tmp_path / "r", "obserwator_data": tmp_path / "d"},
        {"obserwator_data": tmp_path / "dd"},
    ]
    assert settings.stores[4].roots() == {}  # no store root a command could write
    assert (
        text.count("kartograf = "),
        text.count("obserwator = "),
        text.count("obserwator_data = "),
    ) == (2, 3, 2)
    assert loaded.obserwator is None and loaded.obserwator_data is None
    assert loaded.directory_paths() == {"kartograf": Path("/mnt/nas/kartograf")}
    again = AppSettings(stores=(loaded,))
    assert "obserwator" not in dump_settings(again)
    assert parse_settings(tomllib.loads(dump_settings(again))) == again


def test_config_store_ignores_a_retired_setting_until_the_next_save(
    tmp_path: Path,
) -> None:
    """An earlier build's ``year_types`` loads as absent and the next save drops it."""
    # Arrange
    config = ConfigStore(tmp_path / "config.toml")
    config.path.write_text(
        'port = 8123\n\n[year_types]\nhydro = "calendar"\nmeteo = "lunar"\n',
        encoding="utf-8",
    )

    # Act
    loaded = config.load()
    named = config.retired()
    config.save(loaded)
    saved = tomllib.loads(config.path.read_text(encoding="utf-8"))

    # Assert
    assert loaded == AppSettings(port=8123)
    assert named == ("year_types",)
    assert "year_types" not in saved and saved["port"] == 8123
    assert config.retired() == ()
    assert config.load() == loaded


# The two base maps an earlier Archiwista built in, as its files wrote them.
OLD_OPENFREEMAP: dict[str, object] = {
    "name": "OpenFreeMap szary",
    "kind": "vector",
    "url": "https://tiles.openfreemap.org/planet",
    "attribution": "OpenFreeMap © OpenMapTiles Data from OpenStreetMap",
    "grayscale": False,
}
OLD_GUGIK_OSM: dict[str, object] = {
    "name": "OSM GUGiK szary (tylko Polska)",
    "kind": "xyz",
    "url": (
        "https://mapy.geoportal.gov.pl/wss/ext/OSM/BaseMap/wmts/osm_3857"
        "/GLOBAL_WEBMERCATOR/{z}/{x}/{y}.png"
    ),
    "attribution": "© autorzy OpenStreetMap, GUGiK",
    "grayscale": True,
}


def old_basemaps_toml(*tables: dict[str, object]) -> str:
    """Return ``basemaps`` as the tables an earlier Archiwista wrote."""
    lines: list[str] = []
    for table in tables:
        lines.extend(("", "[[basemaps]]"))
        lines.extend(
            f"{key} = {json.dumps(value, ensure_ascii=False)}"
            for key, value in table.items()
        )
    return "\n".join(lines) + "\n"


def test_config_store_translates_the_old_built_in_basemaps_until_the_next_save(
    tmp_path: Path,
) -> None:
    """The two old defaults are every catalogue entry now; a save writes the ids."""
    # Arrange
    config = ConfigStore(tmp_path / "config.toml")
    config.path.write_text(
        "port = 8123\n" + old_basemaps_toml(OLD_GUGIK_OSM, OLD_OPENFREEMAP),
        encoding="utf-8",
    )

    # Act
    loaded = config.load()
    named = config.translated()
    config.save(loaded)
    saved = tomllib.loads(config.path.read_text(encoding="utf-8"))

    # Assert
    assert loaded == AppSettings(port=8123)
    assert loaded.basemaps == ("openfreemap", "gugik-osm", "gugik-ortho")
    assert named == ("basemaps",)
    assert saved["basemaps"] == ["openfreemap", "gugik-osm", "gugik-ortho"]
    assert config.translated() == ()
    assert config.load() == loaded


def test_config_parse_translates_old_own_basemaps_into_basemap_extra() -> None:
    """Catalogue addresses become ids, the rest own base maps with ids and credits."""
    # Arrange
    long_name = "Ortofotomapa województwa świętokrzyskiego"
    wms = "https://wms.example.pl/orto?LAYERS=Orto"
    tables = [
        OLD_OPENFREEMAP,
        {"name": "Mapa gminy Łódź", "url": "https://kafle.lodz.pl/{z}/{x}/{y}.png"},
        {
            "name": "openfreemap",
            "kind": "vector",
            "url": "https://kafle.example.org/planet",
            "attribution": "© Firma",
        },
        {**OLD_GUGIK_OSM, "name": "OSM", "attribution": ""},
        {"name": long_name, "kind": "wms", "url": wms},
        {"name": long_name, "kind": "wms", "url": f"{wms}2024"},
    ]

    # Act
    settings = parse_settings({"basemaps": tables})

    # Assert
    assert settings.basemaps == ("openfreemap", "gugik-osm")
    assert [
        (item.id, item.name, item.attribution) for item in settings.basemap_extra
    ] == [
        ("mapa-gminy-lodz", "Mapa gminy Łódź", "Mapa gminy Łódź"),
        ("openfreemap-2", "openfreemap", "© Firma"),
        ("ortofotomapa-wojewodztwa-swietok", long_name, long_name),
        ("ortofotomapa-wojewodztwa-swiet-2", long_name, long_name),
    ]
    assert settings.basemap_extra[2].kind == "wms"
    assert parse_settings(tomllib.loads(dump_settings(settings))) == settings


@pytest.mark.usefixtures("polish")
def test_config_parse_leaves_a_mixed_basemaps_list_to_validation() -> None:
    """Ids and an old table side by side are no earlier form: refused, not guessed."""
    problems = problems_of({"basemaps": ["openfreemap", OLD_GUGIK_OSM]})

    assert list(problems) == ["basemaps[1]"]


@pytest.mark.parametrize(
    "store",
    [{}, {"kartograf": None, "obserwator": None, "obserwator_data": None}],
)
def test_config_store_needs_a_directory_and_detects_its_kind_from_any(
    store: dict[str, None],
) -> None:
    """A store with no directory is refused as a whole; Obserwator's gives the kind."""
    with pytest.raises(SettingsValidationError) as error:
        parse_settings({"stores": [{"id": "a", "name": "A", **store}]})
    share = parse_settings(
        {
            "stores": [
                {"id": "a", "name": "A", "obserwator": "\\\\nas\\dane\\obserwator"},
                {"id": "b", "name": "B", "obserwator_data": "\\\\nas\\dane\\dane"},
            ]
        }
    )

    problem = error.value.problems[0]
    assert (problem.code, problem.field) == ("invalid_value", "stores[0]")
    assert (
        "at least one producer directory: kartograf, obserwator or obserwator_data"
        in problem.message
    )
    assert [store.kind for store in share.stores] == ["share", "share"]


def test_config_validate_checks_each_directory_of_a_store_at_its_own_field(
    tmp_path: Path,
) -> None:
    """Obserwator's two roots are checked like Kartograf's, each by its kind.

    A problem names the directory's field; the data root is probed as one.
    """
    # Arrange
    kartograf = tmp_path / "kartograf"
    kartograf.mkdir()
    both = AppSettings(
        stores=(
            make_store(
                "a",
                kartograf,
                obserwator=tmp_path / "brak",
                obserwator_data=tmp_path / "brak-danych",
            ),
        )
    )
    obserwator = tmp_path / "obserwator"
    obserwator.mkdir()
    data = tmp_path / "dane"
    data.mkdir()
    only = AppSettings(
        stores=(make_store("a", None, obserwator=obserwator, obserwator_data=data),)
    )
    missing_plugin = SourceState(producer="obserwator", status="not_installed")
    probing = ProbeRegistry()
    failing = ProbeRegistry(failing={obserwator: missing_plugin, data: missing_plugin})

    # Act
    missing = validate_settings(both, ProbeRegistry())
    accepted = validate_settings(only, probing)
    refused = validate_settings(only, failing)

    # Assert
    assert [(p.code, p.field) for p in missing] == [
        ("root_missing", "stores[0].obserwator"),
        ("root_missing", "stores[0].obserwator_data"),
    ]
    assert "obserwator" in missing[0].message
    assert "obserwator_data" in missing[1].message
    assert accepted == ()
    assert probing.probed == [(obserwator, False), (data, True)]
    assert [(p.code, p.field) for p in refused] == [
        ("source_not_installed", "stores[0].obserwator"),
        ("source_not_installed", "stores[0].obserwator_data"),
    ]
    assert "obserwator_data" in refused[1].message


def test_config_validate_finds_a_directory_inside_a_store_by_its_marker(
    tmp_path: Path,
) -> None:
    """A marker of any producer's root in an ancestor nests the directory under it."""
    # Arrange
    obserwator_store = _mark(tmp_path / "obserwator", "obserwator-store.json")
    kartograf_store = _mark(tmp_path / "kartograf", "kartograf-store.json")
    data_root = _mark(tmp_path / "dane", "obserwator-data.json")
    inside_data = data_root / "kartograf"
    inside_kartograf = kartograf_store / "nmt" / "obserwator"
    inside_obserwator = obserwator_store / "dane"
    for directory in (inside_data, inside_kartograf, inside_obserwator):
        directory.mkdir(parents=True)
    settings = AppSettings(
        stores=(
            make_store(
                "a",
                inside_data,
                obserwator=inside_kartograf,
                obserwator_data=inside_obserwator,
            ),
        )
    )

    # Act
    problems = validate_settings(settings, ProbeRegistry())

    # Assert
    assert [(p.code, p.field) for p in problems] == [
        ("root_nested", "stores[0].kartograf"),
        ("root_nested", "stores[0].obserwator"),
        ("root_nested", "stores[0].obserwator_data"),
    ]
    assert str(data_root) in problems[0].message
    assert "obserwator-data.json" in problems[0].message
    assert str(kartograf_store) in problems[1].message
    assert "kartograf-store.json" in problems[1].message
    assert str(obserwator_store) in problems[2].message
    assert "obserwator-store.json" in problems[2].message


@pytest.mark.parametrize(
    ("below", "marker", "found"),
    [
        (("segment",), "obserwator-store.json", True),
        (("product", "segment"), "obserwator-data.json", True),
        (("segment",), "koga-store.json", True),
        (("product", "segment", "slot"), "obserwator-store.json", False),
    ],
)
def test_config_validate_looks_two_levels_below_a_directory_for_a_store(
    tmp_path: Path, below: tuple[str, ...], marker: str, found: bool
) -> None:
    """A store or data root down in the tree is found to the bounded depth only."""
    # Arrange
    root = _mark(tmp_path / "kartograf", "kartograf-store.json")
    folder = _mark(root.joinpath(*below), marker)

    # Act
    problems = validate_settings(
        AppSettings(stores=(make_store("a", root),)), ProbeRegistry()
    )

    # Assert
    assert [(p.code, p.field) for p in problems] == (
        [("root_nested", "stores[0].kartograf")] if found else []
    )
    if found:
        assert str(folder) in problems[0].message


def test_config_validate_accepts_stores_beside_each_other_with_their_own_markers(
    tmp_path: Path,
) -> None:
    """A marker in the directory itself, or in a sibling's, nests nothing."""
    kartograf = _mark(tmp_path / "data" / "kartograf", "kartograf-store.json")
    obserwator = _mark(tmp_path / "data" / "obserwator", "obserwator-store.json")
    data = _mark(tmp_path / "data" / "obserwator-dane", "obserwator-data.json")
    store = make_store("a", kartograf, obserwator=obserwator, obserwator_data=data)

    problems = validate_settings(AppSettings(stores=(store,)), ProbeRegistry())

    assert problems == ()


def test_config_validate_judges_by_the_real_path_and_enters_no_link(
    tmp_path: Path,
) -> None:
    """A link into a store nests; a link out of a directory is not followed."""
    # Arrange
    store = _mark(tmp_path / "obserwator", "obserwator-store.json")
    inner = store / "kartograf"
    inner.mkdir()
    shortcut = tmp_path / "shortcut"
    shortcut.symlink_to(inner, target_is_directory=True)
    elsewhere = _mark(tmp_path / "elsewhere", "kartograf-store.json")
    root = tmp_path / "root"
    root.mkdir()
    (root / "link").symlink_to(elsewhere, target_is_directory=True)

    # Act
    linked = validate_settings(
        AppSettings(stores=(make_store("a", shortcut),)), ProbeRegistry()
    )
    entered = validate_settings(
        AppSettings(stores=(make_store("b", root),)), ProbeRegistry()
    )

    # Assert
    assert [(p.code, p.field) for p in linked] == [
        ("root_nested", "stores[0].kartograf")
    ]
    assert entered == ()


def test_config_validate_reads_markers_only_around_new_or_moved_directories(
    tmp_path: Path,
) -> None:
    """Markers are read around new or moved directories only: a share may be gone."""
    # Arrange
    store = _mark(tmp_path / "obserwator", "obserwator-store.json")
    (store / "kartograf").mkdir()
    (store / "other").mkdir()
    saved = AppSettings(stores=(make_store("a", store / "kartograf"),))
    edited = saved.model_copy(update={"offline": True})
    moved = AppSettings(stores=(make_store("a", store / "other"),))

    # Act
    unchanged = validate_settings(edited, ProbeRegistry(), previous=saved)
    first = validate_settings(saved, ProbeRegistry())
    relocated = validate_settings(moved, ProbeRegistry(), previous=saved)

    # Assert
    assert unchanged == ()
    assert [p.code for p in first] == ["root_nested"]
    assert [p.code for p in relocated] == ["root_nested"]


def test_config_store_aliases_translate_between_computers() -> None:
    """Paths from a Windows manifest map to the local mount and back."""
    store = make_store(
        "zespol",
        Path("/mnt/nas/kartograf"),
        kind="share",
        path_aliases={"/mnt/nas/": "Z:\\", "/srv/b": "/Volumes/b"},
    )

    assert store.local_path("z:\\kartograf\\nmt\\a.tif") == Path(
        "/mnt/nas/kartograf/nmt/a.tif"
    )
    assert store.local_path("/Volumes/b/x") == Path("/srv/b/x")
    assert store.local_path("/Volumes/bb/x") == Path("/Volumes/bb/x")
    assert store.foreign_paths(Path("/mnt/nas/kartograf/a.tif")) == (
        "Z:\\kartograf\\a.tif",
    )
    assert store.foreign_paths(Path("/mnt/nasty/a.tif")) == ()


@pytest.mark.parametrize(
    ("path", "field"),
    [
        ("series/hydro/daily/149180020", "obserwator_data"),
        ("stations/hydro", "obserwator_data"),
        (PurePosixPath("analyses/floods/2024"), "obserwator_data"),
        ("archives/imgw/hydro/2024", "obserwator"),
        ("series-old/hydro", "obserwator"),
        ("observations", "obserwator"),
    ],
)
def test_config_store_finds_the_root_an_obserwator_path_lies_in(
    path: str | PurePosixPath, field: str
) -> None:
    """Series, stations and analyses lie in the data root, anything else in the raw."""
    # Arrange
    store = StoreConfig(
        id="a",
        name="A",
        kartograf=Path("/srv/kartograf"),
        obserwator=Path("/srv/raw"),
        obserwator_data=Path("/srv/data"),
        kind="local",
    )
    raw_only = StoreConfig(id="b", name="B", obserwator=Path("/srv/raw"), kind="local")

    # Act
    found = store.root_of("obserwator", path)
    without_data = raw_only.root_of("obserwator", path)

    # Assert
    assert found == store.directory_paths()[field]
    assert without_data == (Path("/srv/raw") if field == "obserwator" else None)
    assert store.root_of("kartograf", path) == Path("/srv/kartograf")


def test_config_store_stands_for_a_producer_by_its_store_root_else_its_data_root() -> (
    None
):
    """A data root alone makes Obserwator one of a store's producers."""
    # Arrange
    both = StoreConfig(
        id="a",
        name="A",
        obserwator=Path("/srv/raw"),
        obserwator_data=Path("/srv/data"),
        kind="local",
    )
    data_only = StoreConfig(
        id="b",
        name="B",
        kartograf=Path("/srv/kartograf"),
        obserwator_data=Path("/srv/data"),
        kind="local",
    )

    # Act
    producers = (both.producers(), data_only.producers())
    roots = (both.producer_root("obserwator"), data_only.producer_root("obserwator"))

    # Assert
    assert producers == (("obserwator",), ("kartograf", "obserwator"))
    assert roots == (Path("/srv/raw"), Path("/srv/data"))
    assert both.producer_root("kartograf") is None


def test_config_detect_store_kind_from_mounts_and_unc(tmp_path: Path) -> None:
    """CIFS/NFS mounts and UNC paths are shares; deeper local mounts are not."""
    mountinfo = tmp_path / "mountinfo"
    mountinfo.write_text(
        "22 1 8:1 / / rw - ext4 /dev/sdb1 rw\n"
        "40 22 0:50 / /mnt/nas rw - cifs //nas/dane rw\n"
        "41 40 8:2 / /mnt/nas/usb rw - ext4 /dev/sdc1 rw\n"
        "42 22 0:51 / /mnt/my\\040nfs rw - nfs4 nas:/x rw\n",
        encoding="utf-8",
    )

    def kind(path: str) -> str:
        return detect_store_kind(Path(path), mountinfo=mountinfo)

    assert kind("/mnt/nas/kartograf") == "share"
    assert kind("/mnt/nas/usb/kartograf") == "local"
    assert kind("/mnt/my nfs/kartograf") == "share"
    assert kind("/home/user/kartograf") == "local"
    assert kind("\\\\nas\\dane\\kartograf") == "share"


def test_config_mount_of_takes_the_longest_mount_point_and_both_option_lists(
    tmp_path: Path,
) -> None:
    """The deepest mount above a path holds it, the later one of a point on top."""
    mountinfo = tmp_path / "mountinfo"
    mountinfo.write_text(
        "22 1 8:1 / / rw,relatime - ext4 /dev/sda1 rw\n"
        "40 22 0:50 / /x-mnt/nas rw,nosuid - cifs //nas/dane rw,vers=3.1.1,posix\n"
        "41 40 8:2 / /x-mnt/nas/usb rw - ext4 /dev/sdc1 rw\n"
        "42 22 0:51 / /x-mnt/my\\040share rw - smb3 //nas/x rw,vers=3.1.1\n"
        "43 22 0:52 / /x-srv rw - autofs systemd-1 rw\n"
        "44 43 0:53 / /x-srv rw - cifs //nas/srv rw,vers=3.0\n"
        "broken line\n",
        encoding="utf-8",
    )

    def mount(path: str) -> Mount | None:
        return mount_of(Path(path), mountinfo=mountinfo)

    assert mount("/x-mnt/nas/kartograf") == Mount(
        Path("/x-mnt/nas"),
        "cifs",
        frozenset({"rw", "nosuid", "vers=3.1.1", "posix"}),
    )
    assert mount("/x-mnt/nas/usb/kartograf") == Mount(
        Path("/x-mnt/nas/usb"), "ext4", frozenset({"rw"})
    )
    assert mount("/x-mnt/my share/a") == Mount(
        Path("/x-mnt/my share"), "smb3", frozenset({"rw", "vers=3.1.1"})
    )
    assert mount("/x-srv/data") == Mount(
        Path("/x-srv"), "cifs", frozenset({"rw", "vers=3.0"})
    )
    assert mount("/x-home/user") == Mount(
        Path("/"), "ext4", frozenset({"rw", "relatime"})
    )
    assert mount_of(Path("/x-home"), mountinfo=tmp_path / "missing") is None


def test_settings_service_saves_and_notifies_subscribers(
    tmp_path: Path, roots: tuple[Path, Path]
) -> None:
    """A saved change reaches every subscriber even if one of them fails."""
    config = ConfigStore(tmp_path / "config.toml")
    service = SettingsService(config, ProbeRegistry())
    seen: list[tuple[bool, bool]] = []

    def broken(previous: AppSettings, current: AppSettings) -> None:
        raise RuntimeError("listener bug")

    service.subscribe(broken)
    unsubscribe = service.subscribe(
        lambda previous, current: seen.append((previous.offline, current.offline))
    )
    new = AppSettings(offline=True, stores=(make_store("a", roots[0]),))

    service.update(new)
    unsubscribe()
    service.update(new.model_copy(update={"offline": False}))

    assert seen == [(False, True)]
    assert config.load().offline is False
    assert service.get().offline is False


def test_settings_service_rejected_change_keeps_file_and_state(tmp_path: Path) -> None:
    """Invalid settings are neither saved, applied, nor announced."""
    config = ConfigStore(tmp_path / "config.toml")
    service = SettingsService(config, ProbeRegistry())
    calls: list[AppSettings] = []
    service.subscribe(lambda previous, current: calls.append(current))

    with pytest.raises(SettingsValidationError):
        service.update(AppSettings(stores=(make_store("a", tmp_path / "absent"),)))

    assert not config.exists()
    assert service.get() == AppSettings()
    assert calls == []


@pytest.mark.usefixtures("polish")
def test_own_data_dir_validation(tmp_path: Path, roots: tuple[Path, Path]) -> None:
    """A data folder in a store, nested with another project's or absent is refused.

    A valid folder passes; one refused already (unchanged since the
    settings in effect) is not checked on the disk again, only its rules.
    """
    # Arrange
    store = make_store("zespol", roots[0])
    valid = tmp_path / "dane" / "raba"
    nested = valid / "wisla"
    inside = roots[0] / "projekty" / "dane"
    for folder in (nested, inside):
        folder.mkdir(parents=True)
    projects = {name: str(tmp_path / "projekty" / name) for name in "abcd"}

    def check(**folders: Path) -> list[tuple[str, str]]:
        settings = AppSettings(
            stores=(store,),
            own_data_dirs={projects[key]: str(path) for key, path in folders.items()},
        )
        return [(p.code, p.field) for p in validate_settings(settings, ProbeRegistry())]

    # Act
    alone = check(a=valid)
    refused = check(a=valid, b=nested, c=inside, d=tmp_path / "brak")
    with pytest.raises(SettingsValidationError) as relative:
        parse_settings({"own_data_dirs": {projects["a"]: "dane/raba"}})

    # Assert
    assert alone == []
    field = "own_data_dirs.{}".format
    assert refused == [
        ("own_data_dir_overlaps_project", field(projects["a"])),
        ("own_data_dir_overlaps_project", field(projects["b"])),
        ("own_data_dir_inside_store", field(projects["c"])),
        ("own_data_dir_missing", field(projects["d"])),
    ]
    assert "bezwzględna" in relative.value.problems[0].message

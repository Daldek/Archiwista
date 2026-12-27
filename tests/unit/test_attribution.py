"""The lines a product carries by the origins of its data (A-ADR-055).

Nogat's DEV §20 fixes the lines byte for byte and their order: the
attribution S, P, PS, PP, M, C, CP, …, CM, H, HP, Y, YP, F, FP, G, Z
(DEV-20.4), then the terms RD, RH, RK, …, RW (DEV-20.7), each line once
whatever order the parts come in. Obserwator's plugin declares them
(``archiwista.providers``), so every test runs with its catalog declared. A
file as published carries S alone; a version whose producer names no origin
carries its sidecar's attribution. G and Z come from a station catalog's
sidecar as the producer wrote them, recognised by their fixed text as Nogat's
kit recognises them, and so does a filled W of PIG-PIB. An older CP, which
named what was done, is CP (ECO-071).
"""

import json
import re
from pathlib import Path

import pytest

from archiwista import attribution, providers
from archiwista.attribution import Attribution
from archiwista.sources import DataOrigin
from archiwista.sources.registry import load_registry
from tests.fixtures.provider_lines import (
    CHMU_PROCESSED,
    CHMU_PROCESSED_OLD,
    CHMU_SOURCE,
    CMEMS_SOURCE,
    CUZK_DMR_PUBLISHED,
    CUZK_RUIAN,
    FMI_PROCESSED,
    FMI_SOURCE,
    GUGIK_NMT_PUBLISHED,
    GUGIK_PRG,
    IMGW_PROCESSED,
    IMGW_SOURCE,
    IMGW_TERMS_HYDRO,
    IMGW_TERMS_PMAXTP,
    IMGW_TERMS_PUBLIC_DATA,
    PIG_NOTICE,
    PIG_PROCESSED,
    PIG_SOURCE,
    PIG_SOURCE_TEMPLATE,
    PIG_TERMS,
    PMAXTP_MONOGRAPH,
    PMAXTP_PROCESSED,
    PMAXTP_SOURCE,
    SMHI_PROCESSED,
    SMHI_SOURCE,
    SYKE_PROCESSED,
    SYKE_SOURCE,
)

GUGIK = "Główny Urząd Geodezji i Kartografii"
PUBLIC_DATA_TERMS = (IMGW_TERMS_PUBLIC_DATA,)
# G of several products, years and days, as DEV §20 joins them.
GUGIK_RANGES = (
    "Źródło: Główny Urząd Geodezji i Kartografii – GUGiK, NMT, BDOT10k (wytworzono"
    " 2020–2025, pozyskano 2026-03-24 – 2026-10-29); dane przetworzone"
)
# Nogat's kit, whose `LINES` quote DEV §20 with `<name>` for each value.
KIT_SOURCES = Path(attribution.__file__).parent / "web" / "nogat" / "nogat-sources.js"


@pytest.fixture(autouse=True)
def declared(tmp_path: Path) -> None:
    """Load Obserwator's plugin, which declares its providers and lines."""
    pytest.importorskip("obserwator")
    load_registry(cache_dir=tmp_path).adapter("obserwator")


@pytest.mark.parametrize(
    ("origin", "lines"),
    [
        ("imgw_file", Attribution((IMGW_SOURCE,), PUBLIC_DATA_TERMS)),
        (
            "imgw_processed",
            Attribution((IMGW_SOURCE, IMGW_PROCESSED), PUBLIC_DATA_TERMS),
        ),
        (
            "imgw_stations",
            Attribution(
                (IMGW_SOURCE, IMGW_PROCESSED),
                (*PUBLIC_DATA_TERMS, IMGW_TERMS_HYDRO),
            ),
        ),
        (
            "pmaxtp_processed",
            Attribution(
                (PMAXTP_SOURCE, PMAXTP_PROCESSED, PMAXTP_MONOGRAPH),
                (IMGW_TERMS_PMAXTP,),
            ),
        ),
        ("chmu_file", Attribution((CHMU_SOURCE,))),
        ("chmu_processed", Attribution((CHMU_SOURCE, CHMU_PROCESSED))),
    ],
)
def test_attribution_of_one_origin_gives_the_lines_its_terms_require(
    origin: DataOrigin, lines: Attribution
) -> None:
    """S alone for a file as published; PS, PP and M for PMAXTP; no terms for ČHMÚ."""
    assert attribution.of([origin]) == lines


def test_attribution_of_many_origins_gives_each_line_once_in_order() -> None:
    """Origins repeated and in any order, one unknown: DEV-20.4, then DEV-20.7."""
    # Act
    lines = attribution.of(
        [
            "chmu_processed",
            "pmaxtp_processed",
            None,
            "imgw_stations",
            "imgw_file",
            "chmu_file",
            "imgw_processed",
            "pmaxtp_processed",
        ]
    )

    # Assert
    assert lines.attribution == (
        IMGW_SOURCE,
        IMGW_PROCESSED,
        PMAXTP_SOURCE,
        PMAXTP_PROCESSED,
        PMAXTP_MONOGRAPH,
        CHMU_SOURCE,
        CHMU_PROCESSED,
    )
    assert lines.terms_notice == (
        IMGW_TERMS_PUBLIC_DATA,
        IMGW_TERMS_HYDRO,
        IMGW_TERMS_PMAXTP,
    )


def test_attribution_merge_puts_a_sidecars_line_after_the_standards() -> None:
    """Each line once; another provider's line follows the standard's lines."""
    # Act
    merged = attribution.merge(
        [
            Attribution((GUGIK,)),
            Attribution((CHMU_SOURCE, CHMU_PROCESSED)),
            Attribution((IMGW_SOURCE,), PUBLIC_DATA_TERMS),
            Attribution((IMGW_SOURCE, IMGW_PROCESSED), PUBLIC_DATA_TERMS),
            Attribution((GUGIK,)),
        ]
    )

    # Assert
    assert merged == Attribution(
        (IMGW_SOURCE, IMGW_PROCESSED, CHMU_SOURCE, CHMU_PROCESSED, GUGIK),
        PUBLIC_DATA_TERMS,
    )


def test_attribution_merge_reads_an_older_cp_as_the_canonical_one() -> None:
    """Whatever its words in parentheses, an older CP merges with CP into one line."""
    # Act
    merged = attribution.merge(
        [
            Attribution((CHMU_SOURCE, CHMU_PROCESSED_OLD)),
            Attribution(
                (
                    CHMU_SOURCE,
                    "Dane ČHMÚ zostały przetworzone (obliczenia hydrologiczne"
                    " programem Hydrolog)",
                    CHMU_PROCESSED,
                )
            ),
            Attribution((f"{CHMU_PROCESSED} i opisane",)),
        ]
    )

    # Assert
    assert merged == Attribution(
        (CHMU_SOURCE, CHMU_PROCESSED, f"{CHMU_PROCESSED} i opisane")
    )


@pytest.mark.parametrize(
    ("origin", "sidecar", "lines"),
    [
        (
            "imgw_processed",
            "Źródłem pochodzenia danych jest IMGW-PIB.",
            Attribution((IMGW_SOURCE, IMGW_PROCESSED), PUBLIC_DATA_TERMS),
        ),
        (
            "chmu_processed",
            f"{CHMU_SOURCE}. {CHMU_PROCESSED}. {CUZK_RUIAN}",
            Attribution((CHMU_SOURCE, CHMU_PROCESSED, CUZK_RUIAN)),
        ),
        (None, f"  {GUGIK} ", Attribution((GUGIK,))),
        (None, " ", Attribution()),
        (None, CHMU_PROCESSED_OLD, Attribution((CHMU_PROCESSED,))),
        (None, None, Attribution()),
    ],
)
def test_attribution_version_takes_the_origins_lines_else_the_sidecars(
    origin: DataOrigin | None, sidecar: str | None, lines: Attribution
) -> None:
    """A sidecar's own text never replaces the standard's lines; its G and Z join."""
    assert attribution.version(origin, sidecar) == lines


def test_the_fixtures_g_z_and_cp_are_the_kits_lines_with_their_values() -> None:
    """The constants the tests compare with are DEV §20's G and Z, filled, and CP."""
    # Arrange
    source = KIT_SOURCES.read_text(encoding="utf-8")
    lines = {
        mark: json.loads(found)
        for mark, found in re.findall(r'^  (G|Z|CP): ("[^"\n]*"),$', source, re.M)
    }

    # Act
    gugik = (
        lines["G"]
        .replace("`<products>`", "PRG")
        .replace("`<period>`", "2026")
        .replace("`<date>`", "2026-11-13")
    )
    cuzk = lines["Z"].replace("`<products>`", "RÚIAN").replace("`<date>`", "2026-11-13")

    # Assert
    assert (gugik, cuzk, lines["CP"]) == (GUGIK_PRG, CUZK_RUIAN, CHMU_PROCESSED)


def test_a_file_as_published_keeps_its_line_beside_those_of_processed_files() -> None:
    """An export of both kinds has GO before G and ZO before Z, all before others."""
    # Arrange
    foreign = "Źródło: inny dostawca"
    sidecars = [foreign, CUZK_RUIAN, CUZK_DMR_PUBLISHED, GUGIK_PRG, GUGIK_NMT_PUBLISHED]

    # Act
    merged = attribution.merge(attribution.version(None, line) for line in sidecars)

    # Assert
    assert merged.attribution == (
        GUGIK_NMT_PUBLISHED,
        GUGIK_PRG,
        CUZK_DMR_PUBLISHED,
        CUZK_RUIAN,
        foreign,
    )


def test_the_fixtures_go_and_zo_are_the_strips_lines_with_their_values() -> None:
    """The strip recognises the lines of files as published that Archiwista carries."""
    # Arrange
    source = KIT_SOURCES.read_text(encoding="utf-8")
    lines = {
        mark: json.loads(found)
        for mark, found in re.findall(r'^  (GO|ZO): ("[^"\n]*"),$', source, re.M)
    }

    # Act
    gugik = (
        lines["GO"]
        .replace("`<products>`", "NMT")
        .replace("`<period>`", "2025")
        .replace("`<date>`", "2026-12-27")
    )
    cuzk = (
        lines["ZO"].replace("`<products>`", "DMR 5G").replace("`<date>`", "2026-12-27")
    )

    # Assert
    assert (gugik, cuzk) == (GUGIK_NMT_PUBLISHED, CUZK_DMR_PUBLISHED)


def test_attribution_filled_finds_g_and_z_whatever_their_values() -> None:
    """Each once, as written, G before Z; the provider's own lines stay out."""
    # Arrange
    text = ". ".join(
        [
            CHMU_SOURCE,
            CUZK_RUIAN,
            IMGW_SOURCE,
            GUGIK_RANGES,
            GUGIK_PRG,
            CUZK_RUIAN,
            GUGIK_PRG.replace("dane przetworzone", "dane"),
        ]
    )

    # Act
    found = attribution.filled(text)

    # Assert
    assert found == Attribution((GUGIK_RANGES, GUGIK_PRG, CUZK_RUIAN))
    assert attribution.filled(". ".join([IMGW_SOURCE, IMGW_PROCESSED])) == Attribution()
    assert attribution.filled(None) == Attribution()


@pytest.mark.parametrize(
    ("provider", "catalog", "positions", "lines"),
    [
        pytest.param(
            "IMGW",
            f"{IMGW_SOURCE}. {GUGIK_PRG}",
            True,
            Attribution(
                (IMGW_SOURCE, IMGW_PROCESSED, GUGIK_PRG),
                (*PUBLIC_DATA_TERMS, IMGW_TERMS_HYDRO),
            ),
            id="imgw-located",
        ),
        pytest.param(
            "IMGW",
            f"{IMGW_SOURCE}. {GUGIK_PRG}",
            False,
            Attribution((IMGW_SOURCE, IMGW_PROCESSED, GUGIK_PRG), PUBLIC_DATA_TERMS),
            id="imgw-reason",
        ),
        pytest.param(
            "CHMU",
            f"{CHMU_SOURCE}. {CHMU_PROCESSED_OLD}. {CUZK_RUIAN}",
            True,
            Attribution((CHMU_SOURCE, CHMU_PROCESSED, CUZK_RUIAN)),
            id="chmu",
        ),
        pytest.param(
            "IMGW",
            IMGW_SOURCE,
            True,
            Attribution(
                (IMGW_SOURCE, IMGW_PROCESSED), (*PUBLIC_DATA_TERMS, IMGW_TERMS_HYDRO)
            ),
            id="catalog-without-borders",
        ),
    ],
)
def test_attribution_station_adds_its_catalogs_g_and_z(
    provider: str, catalog: str, positions: bool, lines: Attribution
) -> None:
    """A place, a position or the reason it has none, carries its catalog's lines."""
    assert attribution.station(provider, catalog, positions=positions) == lines


def test_attribution_merge_puts_g_and_z_after_the_fixed_lines() -> None:
    """S, P, C, CP, then G, then Z, then another provider's line, each once."""
    # Act
    merged = attribution.merge(
        [
            Attribution((CUZK_RUIAN,)),
            Attribution((GUGIK,)),
            Attribution((CHMU_SOURCE, CHMU_PROCESSED, CUZK_RUIAN)),
            Attribution((GUGIK_PRG,)),
            Attribution((IMGW_SOURCE, IMGW_PROCESSED, GUGIK_PRG), PUBLIC_DATA_TERMS),
        ]
    )

    # Assert
    assert merged == Attribution(
        (
            IMGW_SOURCE,
            IMGW_PROCESSED,
            CHMU_SOURCE,
            CHMU_PROCESSED,
            GUGIK_PRG,
            CUZK_RUIAN,
            GUGIK,
        ),
        PUBLIC_DATA_TERMS,
    )


@pytest.mark.parametrize(
    ("provider", "lines"),
    [
        pytest.param("SMHI", Attribution((SMHI_SOURCE, SMHI_PROCESSED)), id="smhi"),
        pytest.param("SYKE", Attribution((SYKE_SOURCE, SYKE_PROCESSED)), id="syke"),
        pytest.param("FMI", Attribution((FMI_SOURCE, FMI_PROCESSED)), id="fmi"),
        pytest.param("CMEMS", Attribution((CMEMS_SOURCE,)), id="cmems"),
        pytest.param(
            "PIG",
            Attribution((PIG_SOURCE_TEMPLATE, PIG_PROCESSED, PIG_NOTICE), (PIG_TERMS,)),
            id="pig",
        ),
    ],
)
def test_attribution_of_a_providers_stations_gives_its_lines(
    provider: str, lines: Attribution
) -> None:
    """Every provider of Obserwator's registry is credited, positions or not."""
    for positions in (True, False):
        origin = attribution.station_origin(provider, positions=positions)
        assert attribution.of([origin]) == lines
    assert attribution.of([attribution.series_origin(provider)]) == lines


def test_attribution_station_takes_pig_pibs_filled_w_from_its_catalog() -> None:
    """The catalog's W with its period and date replaces W with placeholders."""
    # Arrange
    catalog = f"{PIG_SOURCE}. {PIG_PROCESSED}. {GUGIK_PRG}"

    # Act
    lines = attribution.station("PIG", catalog, positions=True)

    # Assert
    assert lines == Attribution(
        (PIG_SOURCE, PIG_PROCESSED, PIG_NOTICE, GUGIK_PRG), (PIG_TERMS,)
    )


def test_attribution_merge_of_every_provider_keeps_the_standards_order() -> None:
    """S, P, C, CP, W, WP, CM, H, HP, Y, YP, F, FP, then G, Z; RD before RW."""
    # Act
    merged = attribution.merge(
        [
            attribution.station("FMI", GUGIK_PRG, positions=True),
            attribution.station("SYKE", None, positions=True),
            attribution.station("SMHI", None, positions=False),
            attribution.station("CMEMS", None, positions=True),
            attribution.station("PIG", PIG_SOURCE, positions=False),
            attribution.station("CHMU", CUZK_RUIAN, positions=True),
            attribution.station("IMGW", None, positions=False),
        ]
    )

    # Assert
    assert merged == Attribution(
        (
            IMGW_SOURCE,
            IMGW_PROCESSED,
            CHMU_SOURCE,
            CHMU_PROCESSED,
            PIG_SOURCE,
            PIG_PROCESSED,
            PIG_NOTICE,
            CMEMS_SOURCE,
            SMHI_SOURCE,
            SMHI_PROCESSED,
            SYKE_SOURCE,
            SYKE_PROCESSED,
            FMI_SOURCE,
            FMI_PROCESSED,
            GUGIK_PRG,
            CUZK_RUIAN,
        ),
        (IMGW_TERMS_PUBLIC_DATA, PIG_TERMS),
    )


@pytest.mark.parametrize(
    ("provider", "name"),
    [("IMGW", "IMGW-PIB"), ("CHMU", "ČHMÚ"), ("SYKE", "Syke"), ("XX", "XX")],
)
def test_providers_name_is_the_registrys_short_name_else_the_id(
    provider: str, name: str
) -> None:
    """A person reads the provider's name; an unknown id is shown as it is."""
    assert providers.name(provider) == name

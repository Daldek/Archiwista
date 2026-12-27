"""Templates and examples of the lines the data providers' terms prescribe.

The lines a product carries are the producer's (Nogat DEV §20, ECO-060,
ECO-065): its plugin declares them from its own registry and attribution
(``archiwista.providers``, A-ADR-055), so Archiwista holds no provider's line.
This area keeps two kinds of text, the same in both languages, as a line
keeps its Polish wording in an English context (DEV §20); the guard test
allows identical texts for this area only. GUGiK's G and ČÚZK's Z (DEV-20.9,
DEV-20.11), and GO and ZO of a file as they publish it (DEV-20.18), are
templates: the products and days are a producer's, so Archiwista never fills
them itself and uses them only to recognise the lines a version carries
(``archiwista.attribution``).
The IMGW-PIB lines S and P and the links RD and RH are the examples the
OpenAPI document shows (``api/models_stations.py``), never a product's lines.
"""

from archiwista.messages import Text

_IMGW = "Instytut Meteorologii i Gospodarki Wodnej – Państwowy Instytut Badawczy"
_IMGW_OF = (
    "Instytutu Meteorologii i Gospodarki Wodnej – Państwowego Instytutu Badawczego"
)


def _same(text: str) -> Text:
    """Return an entry whose two languages are the one prescribed wording."""
    return Text(text, text)


MESSAGES = {
    # G and Z: GUGiK and ČÚZK data, here the state borders against which
    # Obserwator's station catalogs check every position (PRG, RÚIAN).
    # GO and ZO: a file as GUGiK or ČÚZK publishes it (DEV-20.18), a sheet of
    # Kartograf's store.
    "gugik_published": _same(
        "Źródło: Główny Urząd Geodezji i Kartografii – GUGiK, {products}"
        " (wytworzono {period}, pozyskano {date}); pliki w postaci opublikowanej"
        " przez GUGiK, bez zmian"
    ),
    "gugik_source": _same(
        "Źródło: Główny Urząd Geodezji i Kartografii – GUGiK, {products}"
        " (wytworzono {period}, pozyskano {date}); dane przetworzone"
    ),
    "cuzk_published": _same(
        "Źródło: Český úřad zeměměřický a katastrální (ČÚZK), {products}"
        " (pozyskano {date}), licencja CC BY 4.0"
        " (https://creativecommons.org/licenses/by/4.0/); pliki w postaci"
        " opublikowanej przez ČÚZK, bez zmian"
    ),
    "cuzk_source": _same(
        "Źródło: Český úřad zeměměřický a katastrální (ČÚZK), {products}"
        " (pozyskano {date}), licencja CC BY 4.0"
        " (https://creativecommons.org/licenses/by/4.0/); dane przetworzone"
    ),
    # The examples of the API's documentation: S and P of IMGW-PIB's data and
    # the links RD and RH, as Obserwator gives them.
    "example_imgw_source": _same(f"Źródłem pochodzenia danych jest {_IMGW}"),
    "example_imgw_processed": _same(f"Dane {_IMGW_OF} zostały przetworzone"),
    "example_imgw_terms_public_data": _same(
        "Regulamin danych IMGW-PIB: https://danepubliczne.imgw.pl/regulations"
    ),
    "example_imgw_terms_hydro": _same(
        "Regulamin serwisu hydrologicznego IMGW-PIB: https://hydro.imgw.pl/#/regulamin"
    ),
}

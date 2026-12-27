"""The lines of the providers' terms, byte for byte as Nogat's DEV §20 words them.

Tests compare what a product carries with these constants, never with
the producer's declared lines (``archiwista.providers``): a line merges with
the same line of another tool only when equal byte for byte, so a change of
the wording must fail. The names follow the standard's marks:
the IMGW-PIB source (S) and the mark of processing (P); PMAXTP's source, mark
and monograph (PS, PP, M); the ČHMÚ credit (C), its short form on a GUI's
strip only (CK), and the mark of processing of its data (CP), which never says
how (ECO-071), with the form an older product carried; GUGiK's (G) and
ČÚZK's (Z) lines with the products and days a producer fills, here those of
the state borders of PRG and RÚIAN; the terms of each service (RD, RH, RK),
links naming whose terms they are rather than their restatement (DEV §20,
ECO-065, ECO-068). PIG-PIB's W with its placeholders and filled, its WP, its
notice of a provider that is no hydro-meteorological service and its terms
(RW); Copernicus Marine's CM; SMHI's H and HP, Syke's Y and YP, FMI's F and FP
(ECO-104, ECO-109).
"""

IMGW_SOURCE = (
    "Źródłem pochodzenia danych jest Instytut Meteorologii i Gospodarki Wodnej"
    " – Państwowy Instytut Badawczy"
)
IMGW_PROCESSED = (
    "Dane Instytutu Meteorologii i Gospodarki Wodnej – Państwowego Instytutu"
    " Badawczego zostały przetworzone"
)
PMAXTP_SOURCE = (
    "Źródłem pochodzenia danych jest Instytut Meteorologii i Gospodarki Wodnej"
    " – Państwowy Instytut Badawczy, dane pochodzą ze strony"
    " https://klimat.imgw.pl/opady-maksymalne"
)
PMAXTP_PROCESSED = (
    "Dane Instytutu Meteorologii i Gospodarki Wodnej – Państwowego Instytutu"
    " Badawczego pochodzące ze strony https://klimat.imgw.pl/opady-maksymalne"
    " zostały przetworzone"
)
PMAXTP_MONOGRAPH = (
    "„Modele probabilistyczne opadów maksymalnych o określonym czasie trwania i"
    " prawdopodobieństwie przewyższenia – Projekt PMAXTP”, red. Bogdan"
    " Ozga-Zieliński, Instytut Meteorologii i Gospodarki Wodnej – Państwowy"
    " Instytut Badawczy, Warszawa 2022"
)
CHMU_SOURCE = (
    "Źródło danych: Český hydrometeorologický ústav (ČHMÚ), https://opendata.chmi.cz,"
    " licencja CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/)"
)
CHMU_PROCESSED = "Dane ČHMÚ zostały przetworzone"
# CP as an older product wrote it, naming what was done (before ECO-071).
CHMU_PROCESSED_OLD = "Dane ČHMÚ zostały przetworzone (normalizacja i zmiana formatu)"
CHMU_SHORT = "Źródło: ČHMÚ, CC BY 4.0"
IMGW_TERMS_PUBLIC_DATA = (
    "Regulamin danych IMGW-PIB: https://danepubliczne.imgw.pl/regulations"
)
IMGW_TERMS_HYDRO = (
    "Regulamin serwisu hydrologicznego IMGW-PIB: https://hydro.imgw.pl/#/regulamin"
)
IMGW_TERMS_PMAXTP = "Regulamin danych PMAXTP: https://klimat.imgw.pl/opady-maksymalne"
GUGIK_PRG = (
    "Źródło: Główny Urząd Geodezji i Kartografii – GUGiK, PRG (wytworzono 2026,"
    " pozyskano 2026-11-13); dane przetworzone"
)
CUZK_RUIAN = (
    "Źródło: Český úřad zeměměřický a katastrální (ČÚZK), RÚIAN (pozyskano"
    " 2026-11-13), licencja CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/);"
    " dane przetworzone"
)
# GO and ZO: files as GUGiK and ČÚZK publish them (DEV-20.18).
GUGIK_NMT_PUBLISHED = (
    "Źródło: Główny Urząd Geodezji i Kartografii – GUGiK, NMT (wytworzono 2025,"
    " pozyskano 2026-12-27); pliki w postaci opublikowanej przez GUGiK, bez zmian"
)
CUZK_DMR_PUBLISHED = (
    "Źródło: Český úřad zeměměřický a katastrální (ČÚZK), DMR 5G (pozyskano"
    " 2026-12-27), licencja CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/);"
    " pliki w postaci opublikowanej przez ČÚZK, bez zmian"
)
PIG_SOURCE_TEMPLATE = (
    "Źródło danych: Państwowy Instytut Geologiczny – Państwowy Instytut Badawczy"
    " (PIG-PIB), Monitoring Wód Podziemnych państwowej służby geologicznej"
    " (wytworzono <period>, pozyskano <date>), licencja CC BY 4.0"
    " (https://creativecommons.org/licenses/by/4.0/)"
)
PIG_SOURCE = PIG_SOURCE_TEMPLATE.replace("<period>", "2026").replace(
    "<date>", "2026-12-01"
)
PIG_PROCESSED = "Dane PIG-PIB zostały przetworzone"
PIG_NOTICE = (
    "Dane pochodzą z monitoringu wód podziemnych państwowej służby geologicznej"
    " (PIG-PIB), nie od państwowej służby hydrologiczno-meteorologicznej"
)
PIG_TERMS = (
    "Regulamin danych PIG-PIB: https://www.pgi.gov.pl/rejestry-i-bazy-danych"
    "-geologicznych/zasady-korzystania-z-isp.html"
)
CMEMS_SOURCE = (
    "Generated using E.U. Copernicus Marine Service Information;"
    " https://doi.org/10.48670/moi-00032"
)
SMHI_SOURCE = (
    "Źródło danych: Sveriges meteorologiska och hydrologiska institut (SMHI),"
    " https://opendata.smhi.se, licencja CC BY 4.0"
    " (https://creativecommons.org/licenses/by/4.0/)"
)
SMHI_PROCESSED = "Dane SMHI zostały przetworzone"
SYKE_SOURCE = (
    "Źródło danych: Suomen ympäristökeskus (Syke), Hydrologiarajapinta, licencja"
    " CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/)"
)
SYKE_PROCESSED = "Dane Syke zostały przetworzone"
FMI_SOURCE = (
    "Źródło danych: Ilmatieteen laitos (FMI), https://opendata.fmi.fi, licencja"
    " CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/)"
)
FMI_PROCESSED = "Dane FMI zostały przetworzone"

/**
 * Texts of the actions at the source (map/source.js, views/plan.js; docs/SPEC.md
 * 6.3, 6.4, 6.5 h, UC-15): the step „U źródła” of the „Wybór” panel with the
 * rows of a report and their variants and the pasted command, and the „Okno
 * planu” of a download. Coverage labels
 * („pełne · 2 kampanie”) and store badges („pobrane 5/12”) come from the
 * server's dictionary; the words of a plan follow it
 * (archiwista/messages/job.py), so the interface and `archiwista jobs` say the
 * same thing, and those of a run's files are the job's (labels/cards.js).
 */

export const actions = {
  source: {
    title: "U źródła",
    need_area: "Zaznacz obszar, aby sprawdzić, co ma dla niego źródło.",
    no_products: "Żaden zainstalowany producent nie sprawdza dostępności u źródła.",
    product: "Produkt u źródła",
    product_value: "{product} · {producer}",
    store: "Magazyn docelowy",
    store_value: "Magazyn docelowy: {name}",
    check: "Sprawdź u źródła",
    check_title: "Zapytaj źródło, co ma dla obszaru: przez sieć, bez zapisu w magazynie",
    recheck: "Sprawdź ponownie",
    recheck_title: "Zapytaj źródło jeszcze raz, choć raport ma mniej niż 7 dni",
    checked: "Raport z {date}",
    no_report: "Archiwista nie ma jeszcze raportu tego obszaru i produktu: sprawdź u źródła.",
    loading: "Wczytywanie raportu…",
    offline: "Brak sieci — widać tylko magazyn.",
    offline_title: "Tryb offline: Archiwista nie łączy się ze źródłem",
    offline_no_report:
      "Archiwista nie ma raportu źródła dla tego obszaru i produktu, a bez sieci go nie sprawdzi. Co z obszaru jest już w magazynie, pokazuje krok „Stan lokalny”.",
    since_year: "Wydania od roku {year}.",
    all_years: "Wszystkie lata",
    all_years_title: "Zapytaj źródło także o starsze wydania; raport obejmie najwyżej trzy powiaty",
    failed_part: "Nie sprawdzono części „{part}”: {detail}",
    rows: "Lata u źródła",
    no_rows: "Źródło nie ma tego produktu dla obszaru.",
    variants: ["wariant", "warianty", "wariantów"],
    more: "+{count} {word}",
    more_title: "Pokaż pozostałe warianty tego roku",
    less_title: "Ukryj pozostałe warianty tego roku",
    other: "Pozostałe warianty roku {year}",
    no_year: "bez roku",
    size_unknown: "rozmiar nieznany",
    formats: "Formaty",
    default_format: "format domyślny",
    download: "Pobierz…",
    download_title: "Okno planu: co i ile zostanie pobrane do magazynu; nic nie zapisuje się przed potwierdzeniem",
    download_offline: "Pobieranie potrzebuje sieci: tryb offline jest włączony",
    no_commands: "Producent nie podał polecenia, które pobiera ten wariant",
    paste: "Wklej polecenie producenta",
    paste_placeholder:
      "np. kartograf elevation download --product nmt --sheet N-34-130-D-d-2-4 " +
      "albo obserwator store sync --datasets pl.imgw.hydro_daily --years 2024",
    paste_hint:
      "Polecenie jak w wierszu poleceń; Archiwista zapisze do magazynu „{store}” zamiast katalogu z -o albo --root. Najpierw pokaże plan.",
    paste_submit: "Zaplanuj…",
    paste_title: "{producer} · {command}",
    paste_no_producer: "Nie wiadomo, czyje to polecenie: zacznij je od nazwy producenta ({producers}).",
    paste_area: "Obszar polecenia",
    paste_original: "jak w poleceniu",
    paste_current: "obszar z kroku 1: {name}",
    paste_project: "obszar projektu {name}",
    paste_area_hint:
      "Wybrany obszar zastąpi obszar podany w poleceniu: arkusz, prostokąt, " +
      "plik geometrii albo kod TERYT.",
  },
  plan: {
    title: "Pobrać?",
    /** The title once something started. */
    title_started: "Pobieranie",
    area: "obszar {name}",
    area_fact: "Obszar",
    area_geometry: "plik geometrii obszaru",
    area_bbox: "prostokąt obejmujący obszar",
    area_bbox_warning:
      "To polecenie nie przyjmuje pliku geometrii. Prostokąt obejmuje obszar, " +
      "ale producent może wybrać dane spoza niego.",
    area_replaced: "Zastąpiono opcje obszaru z polecenia:",
    format: "Format",
    format_choose: "Wybierz format: żaden format tego wariantu nie jest domyślny, więc nic nie zostało wybrane za Ciebie.",
    format_no_lines: "Producent nie podał polecenia dla tego formatu",
    store: "Magazyn",
    root: "Katalog producenta",
    copy_root: "katalog producenta w magazynie",
    checking: "Sprawdzanie u źródła: {done} z {total} {commands}…",
    /** After „z”: the genitive („z 1 polecenia”, „z 2 poleceń”). */
    commands: ["polecenia", "poleceń", "poleceń"],
    positions: ["pozycja", "pozycje", "pozycji"],
    /** After „Pobierz” and „obejmie”: the accusative („1 pozycję”). */
    positions_accusative: ["pozycję", "pozycje", "pozycji"],
    todo: "Do pobrania: {count}",
    size: "rozmiar {size}",
    size_partial: "rozmiar co najmniej {size}",
    size_unknown: "rozmiar nieznany",
    size_hint: "Producent nie podał rozmiaru wszystkich pozycji do pobrania.",
    status: {
      current: "aktualne",
      newer: "nowsze u źródła",
      missing: "brak w magazynie",
      unverifiable: "nie do sprawdzenia",
      check_failed: "niesprawdzone",
    },
    entries: "Pozycje planu",
    columns: {
      path: "Plik w magazynie",
      status: "Stan",
      local: "W magazynie",
      source: "U źródła",
      size: "Rozmiar",
    },
    no_label: "brak",
    unknown: "nieznany",
    conflicts: "Producent odmówi zapisu: {count} {positions}",
    conflict: {
      nested_store: "w tym miejscu leży inny magazyn",
      not_empty: "miejsce zapisu nie jest puste",
    },
    not_checked: "Pozycje niesprawdzone u źródła: {count}. Pobranie ich nie obejmie.",
    line: "Polecenie producenta",
    copy_line: "polecenie producenta",
    notices: "Komunikaty producenta",
    failed_line: "Polecenie „{line}” nie dało planu.",
    /** A check of several lines that planned none: „Żadne z 3 poleceń…” (`commands`). */
    failed_lines: "Żadne z {count} {commands} nie dało planu.",
    /** One problem of several lines refused before the check: „Dotyczy 109 z 130 poleceń.” */
    refused_lines: "Dotyczy {count} z {total} {commands}.",
    large: "Rozumiem: pobranie obejmie {positions}, {size}.",
    nothing: "Magazyn ma już wszystko, co podało źródło: nie ma czego pobrać.",
    no_write:
      "Pobieranie zapisuje magazyn, a ta sesja nie ma uprawnienia „zapis do magazynu” (rola store_writer). Plan można obejrzeć.",
    submit: "Pobierz {count} {positions}",
    submit_unplanned: "Pobierz",
    cancel: "Anuluj",
    close: "Zamknij",
    close_title:
      "Zamknij okno; pobieranie trwa dalej, a okno wraca przyciskiem „Pokaż okno planu” na liście pod „Pobieranie” na górnym pasku",
    background:
      "Pobieranie trwa w tle: zamknięcie okna go nie przerywa, a mapa i inne widoki działają dalej. Postęp i wynik pokazuje „Pobieranie” na górnym pasku.",
  },
};

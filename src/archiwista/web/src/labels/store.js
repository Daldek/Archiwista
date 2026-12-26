/**
 * Texts of the Store view (views/store.js, docs/SPEC.md UC-07 and UC-13):
 * the state of a store, its source and the index, disk usage per product
 * with each version counted once, the report of versions neither current
 * nor pinned, problems with their fixes and the store's background jobs.
 */

export const store = {
  title: "Magazyn",
  commands: {
    title: "Polecenia producenta",
    // Obserwator's registry: IMGW-PIB's archives are files of the whole
    // country, a year or a month each (`archive_scope` "country").
    intro:
      "Pobieranie i odświeżanie danych producenta, którego dane nie są wybierane obszarem " +
      "(Obserwator: archiwa IMGW-PIB to pliki całego kraju, po roku albo miesiącu). " +
      "Najpierw Archiwista pokaże plan: co i ile zostanie pobrane do tego magazynu.",
    command: "Polecenie",
    command_value: "{producer} · {command}",
    required: "(wymagane)",
    default: "Domyślnie: {value}.",
    choose: "— domyślne —",
    list_placeholder: "np. 2023, 2024 albo 2020-2022",
    submit: "Zaplanuj…",
    plan_title: "{producer} · {command}",
  },
  stores_label: "Magazyny",
  no_store: "Nie skonfigurowano jeszcze żadnego magazynu.",
  unknown: "Nie ma magazynu „{store}” w ustawieniach.",
  settings: "Ustawienia",
  status_line: {
    available: "dostępny",
    unavailable: "niedostępny",
    unknown: "jeszcze nie zeskanowany",
  },
  unavailable_since: "Niedostępny od {at}",
  actions: {
    refresh: "Odśwież",
    refresh_hint: "Szybki skan: nowe wersje i zmienione segmenty. Pliki usunięte ręcznie wykrywa dopiero „Pełny skan”.",
    full_scan: "Pełny skan",
    full_scan_hint:
      "Czyta cały magazyn, także znane katalogi wersji: wykrywa pliki usunięte albo dodane w nich ręcznie.",
    footprints: "Uzupełnij obrysy jednostek",
    footprints_hint: "Pobiera z sieci granice jednostek (TERYT, KU) dla wersji bez obrysu.",
    footprints_offline:
      "Niedostępne w trybie offline: obrysy jednostek pobiera się z sieci. Wyłącz tryb offline w Ustawieniach, aby je uzupełnić.",
    admin_only:
      "Skan magazynu i obrysy jednostek zleca administrator; serwer i tak skanuje magazyn sam według harmonogramu.",
  },
  state: {
    title: "Stan",
    indexed_at: "Ostatnie pełne przejście",
    never: "jeszcze nie",
    counts: "Zawartość indeksu",
    counts_value: "{slots} {slots_word} · {versions} {versions_word}",
    missing_versions: "brak w magazynie: {count}",
    unlocated_versions: "bez położenia: {count}",
    issues: "problemy: {count}",
    last_scan: "Ostatni skan",
    last_scan_none: "jeszcze nie było",
    full_scan_at: "Ostatni pełny skan",
    full_scan_hint:
      "Skan przyrostowy nie czyta ponownie znanych katalogów wersji — plik usunięty albo dodany w nich ręcznie widać dopiero po pełnym skanie, wykonywanym okresowo w tle.",
    full_scan_hint_hours:
      "Skan przyrostowy nie czyta ponownie znanych katalogów wersji — plik usunięty albo dodany w nich ręcznie widać dopiero po pełnym skanie, wykonywanym w tle co {hours} h.",
    last_scan_value: "{at} · {state}",
    duration: "{seconds} s",
    source: "Źródło danych",
    source_value: "{producer} {version}",
    index: "Indeks lokalny",
    index_value: "schemat {schema} · {size} · utworzony {created}",
    actor: "Wykonawca",
  },
  slots: ["plik", "pliki", "plików"],
  usage: {
    title: "Zajętość według produktów",
    hint: "Każda wersja liczona raz: dowiązania (ścieżka standardowa, full_sheet/) i ta sama treść pod inną etykietą nic nie dodają.",
    product: "Produkt",
    versions: "Wersje",
    bytes: "Zajętość",
    unused_versions: "Niebieżące i nieprzypięte",
    unused_bytes: "Ich zajętość",
    total: "Razem",
    unknown_product: "Nierozpoznane segmenty (nieznany produkt)",
    list_title: "Niebieżące i nieprzypięte wersje produktu „{product}” w Katalogu",
    empty: "Indeks nie ma jeszcze wersji z tego magazynu.",
  },
  unused: {
    title: "Niebieżące i nieprzypięte",
    summary:
      "{versions} {versions_word} ani bieżących, ani w full_sheet/, ani przypiętych w widocznych projektach: {bytes}. Po ich usunięciu zwolni się {reclaimable} (treści, których nie ma żadna inna wersja).",
    none: "Każda wersja jest bieżąca, w full_sheet/ albo przypięta w projekcie.",
    note: "Archiwista niczego nie usuwa — raport służy decyzji; usuwa się ręcznie albo poleceniami producenta.",
    catalog: "Pokaż w Katalogu",
  },
  problems: {
    title: "Problemy magazynu",
  },
  projects: {
    title: "Projekty korzystające z magazynu",
    none: "Żaden widoczny projekt nie wskazuje tego magazynu.",
    pins: "przypięte wersje: {count}",
    missing: "brakujące przypięcia: {count}",
    invalid: "błędny plik projektu",
  },
};

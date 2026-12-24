/**
 * Texts of the first-run wizard and of the settings it edits later
 * (setup.js; GET/PUT /api/v1/settings).
 */

export const setup = {
  title_first: "Pierwsze uruchomienie",
  title_edit: "Ustawienia",
  intro_first:
    "Nie ma magazynu domyślnego: Kartograf ani Obserwator nie mają magazynu w katalogach, " +
    "które wskazuje plik nogat.toml. Wskaż magazyn Kartografa albo Obserwatora i — jeśli " +
    "chcesz — katalogi projektów. Archiwista tylko czyta te katalogi: nie zapisuje w nich " +
    "żadnych plików, a indeks i pamięć podręczną trzyma lokalnie na tym komputerze.",
  intro_edit:
    "Zmiana magazynów, katalogów projektów, trybu pracy i pamięci podglądów. Zapis zastępuje wszystkie ustawienia naraz; nowy albo przeniesiony magazyn jest od razu skanowany od nowa.",
  /** For a session that may not save. */
  intro_read:
    "Magazyny, katalogi projektów, tryb pracy i pamięć podglądów, z których korzysta serwer.",
  read_only: "Zmieniać ustawienia może administrator (rola admin).",
  steps_label: "Kroki kreatora",
  step: {
    stores: "Magazyny",
    projects: "Projekty",
    mode: "Tryb pracy",
    save: "Zapis",
  },
  sources_title: "Źródła danych",
  sources_none: "Nie znaleziono żadnej wtyczki źródła danych.",
  store: {
    legend: "Magazyn {number}",
    name: "Nazwa",
    name_hint: "Nazwa dla ludzi, np. „Zespół”.",
    id: "Identyfikator",
    id_hint: "Krótka nazwa w adresach i API: małe litery, cyfry, „-” i „_”, najwyżej 32 znaki.",
    kartograf: "Katalog Kartografa",
    kartograf_hint:
      "Pełna ścieżka katalogu głównego magazynu Kartografa, czyli katalogu z plikiem " +
      "kartograf-store.json i katalogami produktów, np. /mnt/nas/kartograf albo Z:\\kartograf.",
    kind: "Rodzaj",
    kind_auto: "wykryj automatycznie",
    add: "Dodaj magazyn",
    remove: "Usuń magazyn",
    none: "Bez magazynów.",
    name_required: "Wpisz nazwę magazynu.",
    kartograf_required: "Wpisz pełną ścieżkę katalogu Kartografa.",
    obserwator: "Katalog surowy Obserwatora",
    obserwator_hint:
      "Pełna ścieżka katalogu surowego Obserwatora, czyli katalogu z plikiem " +
      "obserwator-store.json, do którego Archiwista pobiera archiwa, np. " +
      "/mnt/nas/obserwator-raw albo Z:\\obserwator-raw. Zostaw puste, jeśli magazyn nie ma " +
      "danych IMGW.",
    obserwator_data: "Katalog danych Obserwatora",
    obserwator_data_hint:
      "Pełna ścieżka katalogu danych Obserwatora, czyli katalogu z plikiem " +
      "obserwator-data.json, w którym są serie, katalogi stacji i analizy budowane przez " +
      "Obserwatora z katalogu surowego. Archiwista tylko go czyta, np. /mnt/nas/obserwator " +
      "albo Z:\\obserwator.",
    directory_required:
      "Wpisz pełną ścieżkę katalogu Kartografa, katalogu surowego Obserwatora albo " +
      "katalogu danych Obserwatora.",
    id_invalid: "Identyfikator: małe litery, cyfry, „-” i „_” (najwyżej 32 znaki), na początku litera albo cyfra.",
    id_duplicate: "Dwa magazyny mają ten sam identyfikator „{id}”.",
  },
  default_store: {
    legend: "Magazyn domyślny z pliku nogat.toml",
    hint:
      "Katalogi, w których Kartograf i Obserwator zapisują domyślnie według pliku " +
      "nogat.toml. Archiwista bierze je przy każdym uruchomieniu i nie zapisuje ich w swoich " +
      "ustawieniach, więc nie da się ich tu zmienić ani usunąć. Aby przenieść magazyn, " +
      "zmień [nogat] data_dir albo katalog programu (np. [kartograf] root) w pliku " +
      "nogat.toml i uruchom Archiwistę ponownie. Kolejne magazyny możesz dodać poniżej; " +
      "żaden nie jest wymagany.",
    origin: {
      default: "w katalogu danych",
      env: "zmienna {name}",
      dotenv: "zmienna {name} w pliku .env",
      file: "{name} w pliku nogat.toml",
    },
  },
  projects: {
    legend: "Katalogi projektów",
    hint:
      "Archiwista szuka w nich projektów: katalogów z plikiem archiwista-project.json, " +
      "który zapisuje sama. Możesz to pominąć i dodać je później.",
    path: "Katalog projektów {number}",
    add: "Dodaj katalog",
    remove: "Usuń katalog",
    none: "Bez katalogów projektów.",
    default: "Katalog domyślny",
    default_hint:
      "Katalog projects w katalogu danych z pliku nogat.toml: Archiwista szuka w nim " +
      "projektów zawsze i nie da się go tu zmienić ani usunąć. Aby go przenieść, zmień " +
      "[nogat] data_dir w pliku nogat.toml i uruchom Archiwistę ponownie. Własne katalogi " +
      "projektów możesz dodać poniżej.",
  },
  mode: {
    legend: "Tryb pracy",
    offline: "Tryb offline",
    offline_hint:
      "Przeglądarka nie wysyła żadnych zapytań poza Archiwistę: bez podkładów mapy online. Zmiana przeładowuje stronę.",
    basemaps:
      "Podkłady kartograficzne z katalogu Nogata, które mapa oferuje " +
      "(tylko poza trybem offline; zmiana przeładowuje stronę):",
    basemaps_own: "Własne podkłady (basemap_extra w config.toml):",
    basemaps_none: "brak",
  },
  previews: {
    legend: "Pamięć podglądów",
    hint:
      "Miniatury, kafle map i lokalne kopie plików Archiwista trzyma na tym komputerze, " +
      "nigdy w magazynie ani na udziale. Ponad limit znikają najdawniej używane — każdy " +
      "podgląd da się odtworzyć z pliku.",
    limit: "Limit pamięci podglądów (GB)",
    limit_hint: "Liczba całkowita od 1 do 10 000 (1 GB = 1024³ bajtów); domyślnie 20.",
    limit_invalid: "Limit pamięci podglądów to liczba całkowita od 1 do 10 000 GB.",
    usage: "Zajęte teraz: {used} z {limit} ({percent}) · {objects} {files} z podglądami",
    usage_label: "Zajętość pamięci podglądów",
    usage_none: "Serwer nie podał zajętości pamięci podglądów.",
  },
  summary: {
    legend: "Podsumowanie",
    stores: "Magazyny:",
    kartograf: "Kartograf:",
    obserwator: "Obserwator (katalog surowy):",
    obserwator_data: "Obserwator (katalog danych):",
    projects: "Katalogi projektów:",
    mode: "Tryb pracy:",
    online: "z podkładami online",
    previews: "Pamięć podglądów:",
    previews_value: "limit {limit} GB",
    offline: "offline",
    kind_auto: "rodzaj wykrywany automatycznie",
  },
  save: "Zapisz i zindeksuj",
  save_edit: "Zapisz ustawienia",
  saving: "Zapisywanie i sprawdzanie katalogów…",
  invalid: "Ustawienia nie zostały zapisane — popraw zaznaczone pola.",
  fix: "Popraw",
  saved: "Zapisano ustawienia.",
  reloading: "Zapisano ustawienia — przeładowanie strony z nową polityką treści…",
  progress_title: "Indeksowanie",
  progress_note:
    "Pełny skan nowego albo przeniesionego magazynu rusza samoczynnie i trwa w tle; postęp " +
    "pokazuje pasek stanu indeksu nad tą stroną. Możesz przejść dalej.",
  scanning: "Trwa skan magazynu „{store}”…",
  indexed: "Magazyn „{store}” zindeksowany: {slots} {files}, {versions} {versions_word}.",
  go_start: "Przejdź do przeglądania",
  edit_again: "Zmień ustawienia",
};

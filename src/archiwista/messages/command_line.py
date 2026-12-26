"""Reading the command line: its help, its refusals and its old names (AGI §3)."""

from archiwista.messages import Text

MESSAGES: dict[str, Text] = {
    # The help.
    "usage": Text("usage: ", "użycie: "),
    "options": Text("options", "opcje"),
    "general": Text("general options", "opcje ogólne"),
    "commands": Text("commands", "polecenia"),
    "examples": Text("examples:", "przykłady:"),
    "required": Text("(required)", "(wymagana)"),
    "options_word": Text("[options]", "[opcje]"),
    "help_help": Text(
        "show this help and exit",
        "pokaż tę pomoc i zakończ",
    ),
    "version_help": Text(
        "show the version of Archiwista and exit",
        "pokaż wersję Archiwisty i zakończ",
    ),
    "json_help": Text(
        "print the result as one JSON document, the model of the API's route, where"
        " the command gives a result",
        "wypisz wynik jako jeden dokument JSON, model trasy API, gdy polecenie daje"
        " wynik",
    ),
    "old_names": Text(
        "old names, still taken (deprecated):",
        "dawne nazwy, jeszcze przyjmowane (deprecated):",
    ),
    "old_names_item": Text(
        "{old}: use {new}; version {version} removes it",
        "{old}: użyj {new}; usunie ją wersja {version}",
    ),
    "bare_value": Text("a value without a flag", "wartość bez flagi"),
    "without": Text("a call without {flag}", "wywołanie bez {flag}"),
    # The groups.
    "group_project": Text(
        "Projects: their area, groups of pinned versions, exports and sharing.",
        "Projekty: ich obszar, zestawy przypiętych wersji, eksporty i udostępnianie.",
    ),
    "group_slot": Text(
        "Files of the stores' catalog: find them and show one with its versions.",
        "Pliki katalogu magazynów: wyszukanie i karta jednego z jego wersjami.",
    ),
    "group_version": Text(
        "Stored versions: show one, compare two, the call that selects one again.",
        "Zapisane wersje: karta jednej, porównanie dwóch, wywołanie wybierające ją"
        " ponownie.",
    ),
    "group_layer": Text(
        "Layers of a product in a store: its years, campaigns and releases.",
        "Warstwy produktu w magazynie: lata, kampanie i wydania.",
    ),
    "group_file": Text(
        "Own data files of the projects: list, show, scan and snapshot them.",
        "Pliki danych własnych projektów: lista, karta, skan i migawka.",
    ),
    "group_preview": Text(
        "Previews of files: show one or prepare many ahead.",
        "Podglądy plików: opis jednego albo przygotowanie wielu z wyprzedzeniem.",
    ),
    "group_index": Text(
        "The local index of the stores.",
        "Lokalny indeks magazynów.",
    ),
    "group_source": Text(
        "Data sources: the producers' plugins.",
        "Źródła danych: wtyczki producentów.",
    ),
    "group_token": Text(
        "Sessions of agents: one-time addresses.",
        "Sesje agentów: jednorazowe adresy.",
    ),
    "group_users": Text(
        "People's accounts, their roles and passwords (administrator only).",
        "Konta osób, ich role i hasła (tylko administrator).",
    ),
    "group_groups": Text(
        "Groups of people, e.g. departments (administrator only).",
        "Grupy osób, np. działy (tylko administrator).",
    ),
    "group_state": Text(
        "Backup of the state database (accounts, passwords, groups, sharing, log).",
        "Kopia zapasowa bazy stanu (konta, hasła, grupy, udostępnienia, dziennik).",
    ),
    "group_commands": Text(
        "Producers' commands: their catalog, a pasted line read into a call, a call"
        " checked without the network, its command line and a call given an area of"
        " Archiwista (--json: the models of /api/v1/commands).",
        "Polecenia producentów: ich katalog, wklejona linia odczytana jako wywołanie,"
        " wywołanie sprawdzone bez sieci, jego linia polecenia i wywołanie z obszarem"
        " Archiwisty (--json: modele /api/v1/commands).",
    ),
    "group_availability": Text(
        "What the source has for an area: the last report and a check at the source"
        " (--json: the AvailabilityInfo model of /api/v1/availability).",
        "Co źródło ma dla obszaru: ostatni raport i sprawdzenie u źródła (--json:"
        " model AvailabilityInfo z /api/v1/availability).",
    ),
    "group_jobs": Text(
        "Background jobs: start a job of a producer's command on a store, list and"
        " show jobs, cancel or retry one, read its plan and its log (--json: the"
        " models of /api/v1/jobs).",
        "Zadania w tle: uruchomienie zadania polecenia producenta na magazynie, lista"
        " i podgląd zadań, anulowanie i ponowienie zadania, odczyt jego planu i"
        " dziennika (--json: modele z /api/v1/jobs).",
    ),
    "group_stations": Text(
        "Stations of the station catalogs: lists, the Timeline, cards, charts,"
        " comparisons and their datasets (--json: the models of /api/v1/stations).",
        "Stacje z katalogów stacji: listy, oś czasu, karty, wykresy, porównania i ich"
        " zbiory danych (--json: modele z /api/v1/stations).",
    ),
    "group_log": Text(
        "The action log: who did what, when and from where (administrators).",
        "Dziennik działań: kto, co, kiedy i skąd zrobił (administratorzy).",
    ),
    "group_schedule": Text(
        "The download schedule: list it, or read the configuration file again.",
        "Harmonogram pobrań: wypisz go albo wczytaj ponownie plik konfiguracji.",
    ),
    # The refusals.
    "unknown_command": Text(
        "Unknown command: {command}",
        "Nieznane polecenie: {command}",
    ),
    "unknown_option": Text(
        "Unknown option {flag} of {command}",
        "Nieznana opcja {flag} polecenia {command}",
    ),
    "missing_value": Text(
        "Option {flag} needs a value",
        "Opcja {flag} wymaga wartości",
    ),
    "takes_no_value": Text(
        "Option {flag} takes no value",
        "Opcja {flag} nie przyjmuje wartości",
    ),
    "repeated_option": Text(
        "Option {flag} takes one value and is given more than once",
        "Opcja {flag} przyjmuje jedną wartość, a podano ją więcej niż raz",
    ),
    "exclusive_options": Text(
        "These options exclude each other: {flags}",
        "Te opcje wykluczają się: {flags}",
    ),
    "missing_option": Text(
        "Missing required options: {flags}",
        "Brak wymaganych opcji: {flags}",
    ),
    "missing_one_of": Text(
        "One of these options is required: {flags}",
        "Wymagana jest jedna z opcji: {flags}",
    ),
    "not_allowed": Text(
        "Option {flag}: {value} is not one of: {allowed}",
        "Opcja {flag}: {value} nie jest jedną z wartości: {allowed}",
    ),
    "not_a_number": Text(
        "Option {flag}: {value} is not a whole number",
        "Opcja {flag}: {value} nie jest liczbą całkowitą",
    ),
    "refused_value": Text(
        "Option {flag}: {detail}",
        "Opcja {flag}: {detail}",
    ),
    "refused_options": Text(
        "These options are missing or wrong: {flags}",
        "Brakujące albo niewłaściwe opcje: {flags}",
    ),
    "invalid_value": Text(
        "Option {flag}: {detail}",
        "Opcja {flag}: niewłaściwa wartość ({detail})",
    ),
    "unexpected_argument": Text(
        "Unexpected value {value}: every value follows the flag of its option",
        "Nieoczekiwana wartość {value}: każda wartość stoi po fladze swojej opcji",
    ),
    "help_hint": Text(
        "{command} --help describes the options.",
        "Opcje opisuje {command} --help.",
    ),
    "did_you_mean": Text(
        "Did you mean: {names}? See {command} --help.",
        "Czy chodziło o: {names}? Zobacz {command} --help.",
    ),
    # The old names of a call.
    "old_name": Text(
        'Warning (deprecated): "{old}" is an old name: use "{new}"; version {version}'
        " removes it.",
        "Ostrzeżenie (deprecated): „{old}” to dawna nazwa: użyj „{new}”; usunie ją"
        " wersja {version}.",
    ),
    "old_values": Text(
        "Warning (deprecated): a value without the flag of its option: use {new};"
        " version {version} takes no such value.",
        "Ostrzeżenie (deprecated): wartość bez flagi swojej opcji: użyj {new};"
        " wersja {version} takiej wartości nie przyjmie.",
    ),
    "old_missing": Text(
        "Warning (deprecated): the call leaves out an option it needs: add {new};"
        " version {version} refuses the call without it.",
        "Ostrzeżenie (deprecated): w wywołaniu brakuje potrzebnej opcji: dodaj {new};"
        " wersja {version} odmówi wywołania bez niej.",
    ),
}

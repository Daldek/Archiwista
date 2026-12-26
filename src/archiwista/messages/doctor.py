"""The report of ``archiwista doctor``."""

from archiwista.messages import Text

MESSAGES = {
    "title": Text(
        "Archiwista — diagnostics",
        "Archiwista — diagnostyka",
    ),
    "level_ok": Text(
        "OK",
        "OK",
    ),
    "level_note": Text(
        "NOTE",
        "INFO",
    ),
    "level_warning": Text(
        "WARNING",
        "UWAGA",
    ),
    "level_error": Text(
        "ERROR",
        "BŁĄD",
    ),
    "fix": Text(
        "Fix: {fix}",
        "Naprawa: {fix}",
    ),
    "summary": Text(
        "Result: errors {errors}, warnings {warnings}.",
        "Wynik: błędy {errors}, ostrzeżenia {warnings}.",
    ),
    "config_ok": Text(
        "Configuration: {path}",
        "Konfiguracja: {path}",
    ),
    "config_absent": Text(
        "Configuration file {path} is missing — Archiwista runs with default settings",
        "Brak pliku konfiguracji {path} — Archiwista działa na ustawieniach domyślnych",
    ),
    "setting_retired": Text(
        (
            "Configuration {path} holds {key}, which Archiwista no longer reads:"
            " it is ignored"
        ),
        (
            "Konfiguracja {path} zawiera {key}, którego Archiwista już nie czyta:"
            " jest pomijane"
        ),
    ),
    "setting_translated": Text(
        (
            "Configuration {path} holds {key} as the tables of Archiwista before"
            " 0.5: they are read as ids of Nogat's base maps and own base maps"
            " (basemap_extra)"
        ),
        (
            "Konfiguracja {path} zawiera {key} jako tabele Archiwisty sprzed 0.5:"
            " są czytane jako identyfikatory podkładów Nogata i własne podkłady"
            " (basemap_extra)"
        ),
    ),
    "no_stores": Text(
        "No store is configured",
        "Nie skonfigurowano żadnego magazynu",
    ),
    "source_available": Text(
        (
            "Plugin {producer}: version {version} (supported {supported}; schemas:"
            " {schemas})"
        ),
        (
            "Wtyczka {producer}: wersja {version} (wspierane {supported}; schematy:"
            " {schemas})"
        ),
    ),
    "source_not_installed": Text(
        "Plugin {producer}: the producer package is not installed",
        "Wtyczka {producer}: pakiet producenta nie jest zainstalowany",
    ),
    "source_incompatible": Text(
        (
            "Plugin {producer}: installed version {version} is incompatible"
            " (supported: {supported}; schemas: {schemas})"
        ),
        (
            "Wtyczka {producer}: zainstalowana wersja {version} jest niezgodna"
            " (wspierane {supported}; schematy: {schemas})"
        ),
    ),
    "source_error": Text(
        "Plugin {producer}: loading error",
        "Wtyczka {producer}: błąd ładowania",
    ),
    "source_unregistered": Text(
        'Plugin {producer} is not registered, but store "{store}" uses it',
        "Wtyczka {producer} nie jest zarejestrowana, a używa jej magazyn „{store}”",
    ),
    "default_root": Text(
        "Plugin {producer}: default store root {path} ({origin}; {state})",
        (
            "Wtyczka {producer}: domyślny katalog główny magazynu {path}"
            " ({origin}; {state})"
        ),
    ),
    "default_root_default": Text(
        "under the data directory",
        "w katalogu danych",
    ),
    "default_root_env": Text(
        "variable {name}",
        "zmienna {name}",
    ),
    "default_root_dotenv": Text(
        "variable {name} in a .env file",
        "zmienna {name} w pliku .env",
    ),
    "default_root_file": Text(
        "{name} of nogat.toml",
        "{name} w pliku nogat.toml",
    ),
    "default_root_absent": Text(
        "does not exist",
        "nie istnieje",
    ),
    "default_root_unmarked": Text(
        "exists, without a store marker",
        "istnieje, bez znacznika magazynu",
    ),
    "default_root_marked": Text(
        "a store with its marker",
        "magazyn ze znacznikiem",
    ),
    "default_data_root": Text(
        "Plugin {producer}: default data root {path} ({origin}; {state})",
        "Wtyczka {producer}: domyślny katalog danych {path} ({origin}; {state})",
    ),
    "default_data_root_absent": Text(
        "does not exist",
        "nie istnieje",
    ),
    "default_data_root_unmarked": Text(
        "exists, without a data root marker",
        "istnieje, bez znacznika katalogu danych",
    ),
    "default_data_root_marked": Text(
        "a data root with its marker",
        "katalog danych ze znacznikiem",
    ),
    "default_store": Text(
        (
            'Default store "{store}": the producers\' default roots above that'
            " exist with their marker (nogat.toml), never written to {path}"
        ),
        (
            "Magazyn domyślny „{store}”: istniejące ze znacznikiem katalogi"
            " domyślne producentów wyżej (nogat.toml), nigdy niezapisywane w {path}"
        ),
    ),
    "default_store_none": Text(
        "No default store: no default root of a producer exists with its marker",
        (
            "Brak magazynu domyślnego: żaden katalog domyślny producenta nie"
            " istnieje ze znacznikiem"
        ),
    ),
    "default_store_own": Text(
        (
            "No default store: {path} names stores of its own; default_store ="
            " true would keep it beside them"
        ),
        (
            "Brak magazynu domyślnego: {path} wymienia własne magazyny;"
            " default_store = true zachowałoby go obok nich"
        ),
    ),
    "default_store_off": Text(
        "No default store: {path} says default_store = false",
        "Brak magazynu domyślnego: {path} ustawia default_store = false",
    ),
    "store_ok": Text(
        'Store "{store}" ({producer}, {kind}): {path}',
        "Magazyn „{store}” ({producer}, {kind}): {path}",
    ),
    "project_dir_ok": Text(
        "Projects directory: {path}",
        "Katalog projektów: {path}",
    ),
    "schedule_ok": Text(
        "Download schedule: entries {count}, paused {paused}",
        "Harmonogram pobrań: wpisów {count}, wstrzymanych {paused}",
    ),
    "schedule_problem": Text(
        "Download schedule, {field}: {problem}",
        "Harmonogram pobrań, {field}: {problem}",
    ),
    "schedule_alert_ok": Text(
        "Alert of the download schedule: {program}",
        "Powiadomienie harmonogramu pobrań: {program}",
    ),
    "schedule_alert_missing": Text(
        "The alert's program of the download schedule is not found: {program}",
        "Nie znaleziono programu powiadomienia harmonogramu pobrań: {program}",
    ),
    "project_dir_nogat": Text(
        "Projects directory: {path} ({name} of nogat.toml)",
        "Katalog projektów: {path} ({name} w pliku nogat.toml)",
    ),
    "project_dir_nogat_absent": Text(
        ("No projects directory from nogat.toml: {path} (under {name}) does not exist"),
        ("Brak katalogu projektów z nogat.toml: {path} (w {name}) nie istnieje"),
    ),
    "project_layout_old": Text(
        (
            "Project {name} ({path}): folders in the names of Archiwista 0.5.0"
            " (obszary/, eksport/, dane/); archiwista project migrate moves them"
            " to the English names"
        ),
        (
            "Projekt {name} ({path}): foldery w nazwach Archiwisty 0.5.0"
            " (obszary/, eksport/, dane/); archiwista project migrate przenosi je"
            " na nazwy angielskie"
        ),
    ),
    "project_layout_new": Text(
        (
            "Project {name} ({path}): folders in the English names (areas/,"
            " exports/, data/), read only by Archiwista 0.5.1 or newer and"
            " Hydrograf 0.8.1 or newer"
        ),
        (
            "Projekt {name} ({path}): foldery w nazwach angielskich (areas/,"
            " exports/, data/), czytają go tylko Archiwista 0.5.1 lub nowsza i"
            " Hydrograf 0.8.1 lub nowszy"
        ),
    ),
    "project_layout_mixed": Text(
        "Project {name} ({path}) has folders under both names: {pairs}",
        "Projekt {name} ({path}) ma foldery pod obiema nazwami: {pairs}",
    ),
    "project_layout_pair": Text(
        "{old} and {new}",
        "{old} i {new}",
    ),
    "project_layout_unreadable": Text(
        "Project {name} ({path}): its folders cannot be read",
        "Projekt {name} ({path}): nie można odczytać jego folderów",
    ),
    "project_id_shared": Text(
        "Project folders with one id, so with one sharing and one history: {paths}",
        "Foldery projektów o jednym id, a więc o wspólnym udostępnieniu"
        " i wspólnej historii: {paths}",
    ),
    "data_dir_ok": Text(
        "Data folder (state database, areas): {path} ({origin})",
        "Folder danych (baza stanu, obszary): {path} ({origin})",
    ),
    "state_dir_ok": Text(
        (
            "State folder (index, job logs, scratch, server logs deleted after 14"
            " days): {path} ({origin})"
        ),
        (
            "Folder stanu (indeks, logi zadań, katalogi robocze, dzienniki serwera"
            " usuwane po 14 dniach): {path} ({origin})"
        ),
    ),
    "caches_ok": Text(
        "Caches (previews, producers' caches): {path} ({origin})",
        "Pamięć podręczna (podglądy, pamięć producentów): {path} ({origin})",
    ),
    "copies_ok": Text(
        (
            "Copies of the state database (daily, kept 30 days): {path} ({origin});"
            " the newest {name}, {age} old"
        ),
        (
            "Kopie bazy stanu (codzienne, przez 30 dni): {path} ({origin});"
            " najnowsza {name}, sprzed {age}"
        ),
    ),
    "copies_none": Text(
        (
            "Copies of the state database (daily, kept 30 days): {path} ({origin});"
            " no copy yet"
        ),
        (
            "Kopie bazy stanu (codzienne, przez 30 dni): {path} ({origin});"
            " jeszcze bez kopii"
        ),
    ),
    "copies_old": Text(
        (
            "The newest copy of the state database, {name}, is {age} old: the server"
            " writes one every day"
        ),
        (
            "Najnowsza kopia bazy stanu, {name}, pochodzi sprzed {age}: serwer"
            " zapisuje ją codziennie"
        ),
    ),
    "copies_missing": Text(
        (
            "No copy of the state database in {path}, though the server has run"
            " since {day}"
        ),
        "Brak kopii bazy stanu w {path}, choć serwer działa od {day}",
    ),
    "copies_unwritable": Text(
        "The folder of the copies of the state database {path} cannot be written",
        "Nie można zapisywać w folderze kopii bazy stanu {path}",
    ),
    "age_hours": Text(
        "{hours} h",
        "{hours} godz.",
    ),
    "age_days": Text(
        "{days} days",
        "{days} dni",
    ),
    "move_pending": Text(
        (
            "Still in the data folder {path}: {items}; the next archiwista command"
            " other than doctor moves them to the state folder and the caches"
        ),
        (
            "Wciąż w folderze danych {path}: {items}; następne polecenie archiwista"
            " inne niż doctor przeniesie je do folderu stanu i pamięci podręcznej"
        ),
    ),
    "state_dir_space": Text(
        (
            "The state folder {path} has {free} free, less than the index ({size}):"
            " a rebuild of the index writes a second copy"
        ),
        (
            "Folder stanu {path} ma {free} wolnego miejsca, mniej niż indeks"
            " ({size}): przebudowa indeksu zapisuje drugą kopię"
        ),
    ),
    "language": Text(
        "Language of the command line for a person: {language} ({origin})",
        "Język wiersza poleceń dla człowieka: {language} ({origin})",
    ),
    "gui": Text(
        "GUIs of the interface's menu „Aplikacje”: {guis} ({origin})",
        "GUI w menu „Aplikacje” interfejsu: {guis} ({origin})",
    ),
    "gui_none": Text(
        (
            "GUIs of the interface's menu „Aplikacje”: none, the menu is not drawn"
            " ({origin})"
        ),
        "GUI w menu „Aplikacje” interfejsu: brak, menu nie jest rysowane ({origin})",
    ),
    "setting_default": Text(
        "built-in default",
        "wartość domyślna",
    ),
    "setting_file": Text(
        "{name} of nogat.toml",
        "{name} w pliku nogat.toml",
    ),
    "setting_option": Text(
        "the option {option}",
        "opcja {option}",
    ),
    "shared_file": Text(
        "Settings of the Nogat tools: {path} ({origin}; {state})",
        "Ustawienia narzędzi Nogat: {path} ({origin}; {state})",
    ),
    "shared_file_platform": Text(
        "the user configuration directory",
        "katalog konfiguracji użytkownika",
    ),
    "shared_file_variable": Text(
        "variable {variable}",
        "zmienna {variable}",
    ),
    "shared_file_read": Text(
        "read",
        "odczytany",
    ),
    "shared_file_absent": Text(
        "does not exist, the built-in defaults apply",
        "nie istnieje, obowiązują wartości domyślne",
    ),
    "data_dir_open": Text(
        (
            "The data folder {path} is accessible to other accounts on this computer"
            " (permissions {mode}): accounts, passwords and areas."
        ),
        (
            "Folder danych {path} jest dostępny dla innych kont tego komputera"
            " (uprawnienia {mode}): konta, hasła i obszary."
        ),
    ),
    "state_dir_open": Text(
        (
            "The state folder {path} is accessible to other accounts on this"
            " computer (permissions {mode}): index and job logs."
        ),
        (
            "Folder stanu {path} jest dostępny dla innych kont tego komputera"
            " (uprawnienia {mode}): indeks i dzienniki zadań."
        ),
    ),
    "data_dir_unwritable": Text(
        "No write permission to the data folder: {path}",
        "Brak prawa zapisu do folderu danych: {path}",
    ),
    "port_ok": Text(
        "Port {port} on 127.0.0.1 is free",
        "Port {port} na 127.0.0.1 jest wolny",
    ),
    "port_busy": Text(
        "Port {port} on 127.0.0.1 is in use (Archiwista may already be running)",
        "Port {port} na 127.0.0.1 jest zajęty (może działać już Archiwista)",
    ),
    "unknown": Text(
        "no data",
        "brak danych",
    ),
    "team_origin": Text(
        "Team mode: people open {origin}",
        "Tryb zespołu: ludzie otwierają {origin}",
    ),
    "team_tls": Text(
        "Team mode: TLS in the server, certificate {cert} and key {key} load as a pair",
        (
            "Tryb zespołu: TLS w serwerze, certyfikat {cert} i klucz {key} wczytują"
            " się jako para"
        ),
    ),
    "team_key_open": Text(
        (
            "The TLS key {path} is accessible to other accounts on this computer"
            " (permissions {mode})"
        ),
        (
            "Klucz TLS {path} jest dostępny dla innych kont tego komputera"
            " (uprawnienia {mode})"
        ),
    ),
    "team_proxies": Text(
        "Team mode: trusted reverse proxies {proxies}",
        "Tryb zespołu: zaufane serwery pośredniczące {proxies}",
    ),
    "team_admins": Text(
        "Team mode: administrators who can sign in: {ids}",
        "Tryb zespołu: administratorzy, którzy mogą się zalogować: {ids}",
    ),
    "state_outdated": Text(
        (
            "The state database {path} is from an older Archiwista: the server's"
            " next start brings it up to date; check the administrators after that"
        ),
        (
            "Baza stanu {path} pochodzi ze starszej Archiwisty: następne"
            " uruchomienie serwera ją uaktualni; potem sprawdź administratorów"
        ),
    ),
    "state_unreadable": Text(
        "Cannot read the state database {path}",
        "Nie można odczytać bazy stanu {path}",
    ),
}

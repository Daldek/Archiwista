"""The download schedule (A-ADR-065): its entries, their checks and the command."""

from archiwista.messages import Text

MESSAGES = {
    "producer_pattern": Text(
        'producer: lower-case letters, digits, "-" and "_", starting with a letter',
        "producent: małe litery, cyfry, „-” i „_”, na początku litera",
    ),
    "option_value": Text(
        (
            'option "{option}": a text, a number, true or false, or a list or table'
            " of them (TOML has no null: leave a default option out)"
        ),
        (
            "opcja „{option}”: tekst, liczba, true lub false albo ich lista lub"
            " tabela (TOML nie zna null: opcję domyślną pomiń)"
        ),
    ),
    "alert_command_invalid": Text(
        "the command cannot be split into words: {detail}",
        "polecenia nie da się podzielić na słowa: {detail}",
    ),
    "after_itself": Text(
        'entry "{entry}" cannot wait for itself (after)',
        "wpis „{entry}” nie może czekać na siebie (after)",
    ),
    "duplicate_id": Text(
        'schedule entry identifier "{value}" is duplicated',
        "identyfikator wpisu harmonogramu „{value}” powtarza się",
    ),
    "after_unknown": Text(
        'entry "{entry}" waits for "{after}", which the schedule does not have',
        "wpis „{entry}” czeka na „{after}”, którego nie ma w harmonogramie",
    ),
    "after_circle": Text(
        "entries wait for each other in a circle: {entries}",
        "wpisy czekają na siebie w kółko: {entries}",
    ),
    "no_store": Text(
        "No configured store has a store root of {producer}: add one or name the store",
        (
            "Żaden skonfigurowany magazyn nie ma katalogu {producer}: dodaj go albo"
            " wskaż magazyn"
        ),
    ),
    "entry_unknown": Text(
        'The schedule has no entry "{entry}".',
        "Harmonogram nie ma wpisu „{entry}”.",
    ),
    "entry_exists": Text(
        'The schedule already has an entry "{entry}": choose another identifier.',
        "Harmonogram ma już wpis „{entry}”: wybierz inny identyfikator.",
    ),
    "id_changed": Text(
        'the identifier of entry "{entry}" stays: to rename it, add a new entry',
        (
            "identyfikator wpisu „{entry}” się nie zmienia: aby go zmienić, dodaj"
            " nowy wpis"
        ),
    ),
    "run_active": Text(
        'A run of entry "{entry}" is still waiting or running (job {job}).',
        "Uruchomienie wpisu „{entry}” jeszcze czeka lub trwa (zadanie {job}).",
    ),
    "help": Text(
        "The download schedule: list it, or read the configuration file again",
        "Harmonogram pobrań: wypisz go albo wczytaj ponownie plik konfiguracji",
    ),
    "list_help": Text(
        "list the entries with their next and last runs",
        "wypisz wpisy z ich następnym i ostatnim uruchomieniem",
    ),
    "reload_help": Text(
        (
            "check the schedule of the configuration file and have the running"
            " server read it again"
        ),
        (
            "sprawdź harmonogram pliku konfiguracji i każ działającemu serwerowi"
            " wczytać go ponownie"
        ),
    ),
    "unreadable": Text(
        "The schedule cannot be read",
        "Nie można odczytać harmonogramu",
    ),
    "reloaded": Text(
        "The server read the schedule again: entries {count}.",
        "Serwer wczytał harmonogram ponownie: wpisów {count}.",
    ),
    "reload_no_server": Text(
        (
            "No running server took the request within {seconds} s: the schedule"
            " is valid and takes effect when the server starts."
        ),
        (
            "Żaden działający serwer nie przyjął prośby w ciągu {seconds} s:"
            " harmonogram jest poprawny i zadziała po uruchomieniu serwera."
        ),
    ),
    "none": Text(
        "The schedule has no entries.",
        "Harmonogram nie ma wpisów.",
    ),
    "next_run": Text("next run: {time}", "następne uruchomienie: {time}"),
    "last_run": Text(
        "last run: {time}, {state} (job {job})",
        "ostatnie uruchomienie: {time}, {state} (zadanie {job})",
    ),
    "state_paused": Text("paused", "wstrzymany"),
    "state_queued": Text("queued", "w kolejce"),
    "state_running": Text("running", "trwa"),
    "state_invalid": Text("invalid", "błędny"),
    "state_waiting": Text("waiting", "czeka"),
    "state_ended": Text("no further runs", "bez dalszych uruchomień"),
    "state_scheduled": Text("scheduled", "zaplanowany"),
}

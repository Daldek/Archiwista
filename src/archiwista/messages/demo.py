"""The demo mode: its settings, why it does not start and what it answers."""

from archiwista.messages import Text

MESSAGES = {
    "value_required": Text(
        "required with enabled = true",
        "wymagane przy enabled = true",
    ),
    "project_unknown": Text(
        "The demo mode cannot show the project {project}: the index does not hold it.",
        "Tryb demo nie może pokazać projektu {project}: nie ma go w indeksie.",
    ),
    "set_unknown": Text(
        "The demo mode cannot show the set {set}: the project {project} has none.",
        "Tryb demo nie może pokazać zestawu {set}: nie ma go projekt {project}.",
    ),
    "set_open": Text(
        "The demo mode shows a closed set; {set} of the project {project} is open.",
        "Tryb demo pokazuje zamknięty zestaw; {set} projektu {project} jest w budowie.",
    ),
    "set_empty": Text(
        (
            "The demo mode has nothing to show: no version of the set {set} of the"
            " project {project} is in a configured store."
        ),
        (
            "Tryb demo nie ma czego pokazać: żadna wersja zestawu {set} projektu"
            " {project} nie leży w skonfigurowanym magazynie."
        ),
    ),
    "hint_scan": Text(
        (
            "Check project and set of the table [demo] in config.toml, and run"
            ' "archiwista index build" first: the demo mode does not scan.'
        ),
        (
            "Sprawdź project i set w tabeli [demo] pliku config.toml i uruchom"
            " najpierw „archiwista index build”: tryb demo nie skanuje."
        ),
    ),
    "hint_set_open": Text(
        "Close the set in its project, then scan the copy again.",
        "Zamknij zestaw w jego projekcie, potem przeskanuj kopię ponownie.",
    ),
    "notice_unusable": Text(
        "The notice of the demo mode cannot be shown: {path}",
        "Nie można pokazać komunikatu trybu demo: {path}",
    ),
    "notice_large": Text(
        "larger than {limit} bytes",
        "większy niż {limit} bajtów",
    ),
    "notice_empty": Text(
        "no text",
        "brak treści",
    ),
    "hint_notice": Text(
        (
            "Name in notice of the table [demo] a UTF-8 text file the server's"
            " account can read."
        ),
        (
            "Podaj w notice w tabeli [demo] plik tekstowy UTF-8, który może czytać"
            " konto serwera."
        ),
    ),
    "started": Text(
        (
            "Archiwista is running in demo mode at:\n  {origin}\nIt listens on"
            " {address} and shows anyone the set {set} of the project {project}."
            " To stop: Ctrl+C."
        ),
        (
            "Archiwista działa w trybie demo pod adresem:\n  {origin}\nNasłuchuje na"
            " {address} i pokazuje każdemu zestaw {set} projektu {project}."
            " Zatrzymanie: Ctrl+C."
        ),
    ),
    "doctor": Text(
        "Demo mode: anyone sees the set {set} of the project {project}, read only",
        "Tryb demo: każdy widzi zestaw {set} projektu {project}, tylko do odczytu",
    ),
    "doctor_notice": Text(
        "Demo mode: every visit opens with the notice of {path}",
        "Tryb demo: każda wizyta zaczyna się od komunikatu z {path}",
    ),
    "read_only": Text(
        "This is a demo: nothing can be changed, sent or downloaded here.",
        (
            "To wersja demonstracyjna: niczego tu nie zmienisz, nie wyślesz ani nie"
            " pobierzesz."
        ),
    ),
    "not_shown": Text(
        "This demo does not show that.",
        "Ta wersja demonstracyjna tego nie pokazuje.",
    ),
    "query": Text(
        "This demo does not take that query.",
        "Ta wersja demonstracyjna nie przyjmuje takiego zapytania.",
    ),
    "busy": Text(
        "The demo is preparing other images; try again in a moment.",
        "Wersja demonstracyjna przygotowuje inne obrazy; spróbuj za chwilę.",
    ),
    "unavailable": Text(
        "The demo cannot show this now.",
        "Wersja demonstracyjna nie może teraz tego pokazać.",
    ),
}

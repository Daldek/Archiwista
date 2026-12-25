"""The local state's move to ``state_dir`` and SQLite on a share (A-ADR-067)."""

from archiwista.messages import Text

MESSAGES = {
    "in_use_process": Text(
        (
            "Archiwista still runs over {path} (process {pid}): its index, job logs"
            " and caches are not moved to {target}"
        ),
        (
            "Archiwista wciąż działa na {path} (proces {pid}): jego indeks, logi"
            " zadań i pamięć podręczna nie są przenoszone do {target}"
        ),
    ),
    "in_use_database": Text(
        (
            "Another process holds the database {path}: the index, job logs and"
            " caches are not moved to {target}"
        ),
        (
            "Inny proces trzyma bazę {path}: indeks, logi zadań i pamięć podręczna"
            " nie są przenoszone do {target}"
        ),
    ),
    "hint_in_use": Text(
        "Stop archiwista serve and every archiwista command, then start again.",
        (
            "Zatrzymaj archiwista serve i każde polecenie archiwista, potem uruchom"
            " je ponownie."
        ),
    ),
    "no_space": Text(
        (
            "{path} has {free} free, less than the {needed} to copy there and 10%"
            " more: nothing is moved"
        ),
        (
            "{path} ma {free} wolnego miejsca, mniej niż {needed} do skopiowania i"
            " 10% zapasu: nic nie jest przenoszone"
        ),
    ),
    "hint_no_space": Text(
        (
            "Free space there, or name folders with room as state_dir and cache_dir"
            " in nogat.toml."
        ),
        (
            "Zwolnij tam miejsce albo wskaż foldery z miejscem jako state_dir i"
            " cache_dir w nogat.toml."
        ),
    ),
    "failed": Text(
        "Moving {path} to {target} failed",
        "Przeniesienie {path} do {target} nie powiodło się",
    ),
    "copy_damaged": Text(
        (
            "The copy {path} did not pass its check (PRAGMA quick_check: {problem}):"
            " the original stays"
        ),
        (
            "Kopia {path} nie przeszła kontroli (PRAGMA quick_check: {problem}):"
            " oryginał zostaje"
        ),
    ),
    "on_share": Text(
        (
            "{path} lies on the share {mount} ({filesystem} without the option"
            " posix), where SQLite cannot write from Linux"
        ),
        (
            "{path} leży na udziale {mount} ({filesystem} bez opcji posix), gdzie"
            " SQLite nie może zapisywać z Linuksa"
        ),
    ),
    "hint_on_share": Text(
        (
            "Run Archiwista on the computer that holds the data, or set"
            " [archiwista] {key} in nogat.toml to a local directory."
        ),
        (
            "Uruchom Archiwistę na komputerze, który przechowuje dane, albo ustaw"
            " [archiwista] {key} w nogat.toml na katalog lokalny."
        ),
    ),
}

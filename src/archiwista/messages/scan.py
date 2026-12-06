"""Scanning stores."""

from archiwista.messages import Text

MESSAGES = {
    "store_empty": Text(
        (
            "Store {path} is empty, but the index contains its files — the share may"
            " be disconnected; the index remains unchanged"
        ),
        (
            "Magazyn {path} jest pusty, a indeks zawiera jego pliki — udział może być"
            " niepodłączony; indeks pozostaje bez zmian"
        ),
    ),
    "footprints_failed": Text(
        (
            "Files without a determined footprint: {count} — will retry at the next"
            " scan. Producer message: {detail}"
        ),
        (
            "Plików bez wyznaczonego obrysu: {count} — ponowna próba przy następnym"
            " skanie. Komunikat producenta: {detail}"
        ),
    ),
    "stations_unreadable": Text(
        (
            "The station catalog of {provider} ({path}) cannot be read; its stations"
            " are not in the index until a scan reads it. Producer message: {detail}"
        ),
        (
            "Nie można odczytać katalogu stacji {provider} ({path}); jego stacji nie"
            " ma w indeksie, dopóki skan go nie odczyta. Komunikat producenta:"
            " {detail}"
        ),
    ),
    "series_unreadable": Text(
        (
            "The series index of {dataset} ({path}) cannot be read; the coverage of"
            " its stations is not in the index until a scan reads it. Producer"
            " message: {detail}"
        ),
        (
            "Nie można odczytać indeksu szeregów {dataset} ({path}); pokrycia jego"
            " stacji nie ma w indeksie, dopóki skan go nie odczyta. Komunikat"
            " producenta: {detail}"
        ),
    ),
    # A series of a unit the index does not know (Nogat ECO-085, A-ADR-059):
    # skipped, never a failure; ``detail`` is the adapter's reason.
    "series_skipped": Text(
        "The coverage of the stations of {dataset} is not indexed ({path}): {detail}",
        "Pokrycia stacji {dataset} nie ma w indeksie ({path}): {detail}",
    ),
    # Slots a directory lists in a tree the path rule places elsewhere, e.g. one a
    # newer producer added to its data root (A-ADR-063): left out, never a failure.
    "unknown_tree": Text(
        (
            "The directory {path} holds the tree {tree}/, which this version of"
            " Archiwista does not read in it; entries left out of the index: {count}"
        ),
        (
            "Katalog {path} zawiera drzewo {tree}/, którego ta wersja Archiwisty w nim"
            " nie czyta; wpisów pominiętych w indeksie: {count}"
        ),
    ),
}

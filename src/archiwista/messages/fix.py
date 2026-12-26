"""How to fix a problem: the lines of the doctor and of store problems."""

from archiwista.messages import Text

MESSAGES = {
    "config": Text(
        "correct the configuration file {path} or delete it and configure again.",
        "popraw plik konfiguracji {path} albo usuń go i skonfiguruj ponownie.",
    ),
    "schedule_entry": Text(
        (
            "change the entry in „Zadania” → „Harmonogram”, or in {path} and then"
            " run archiwista schedule reload."
        ),
        (
            "zmień wpis w „Zadania” → „Harmonogram” albo w {path}, a potem"
            " uruchom archiwista schedule reload."
        ),
    ),
    "schedule_alert": Text(
        (
            "correct command of [schedule_alert] in {path} (a program and its"
            " arguments, no shell), then run archiwista schedule reload."
        ),
        (
            "popraw command w [schedule_alert] w {path} (program z argumentami, bez"
            " powłoki), a potem uruchom archiwista schedule reload."
        ),
    ),
    "shared_settings": Text(
        (
            "correct or delete {path}, or point {variable} at another file; until"
            " then every command but archiwista doctor refuses to run."
        ),
        (
            "popraw albo usuń plik {path} albo wskaż inny zmienną {variable}; do"
            " tego czasu każde polecenie poza archiwista doctor odmawia działania."
        ),
    ),
    "setting_retired": Text(
        (
            "nothing to do: the next change of the settings leaves it out of the"
            " file. The year types of the station views are each person's own"
            " since v0.4: choose them again with „Lata” (PUT /api/v1/preferences)."
        ),
        (
            "nic nie trzeba robić: następna zmiana ustawień usunie je z pliku."
            " Od v0.4 rodzaj lat w widokach stacji wybiera każda osoba dla siebie:"
            " wybierz go ponownie przełącznikiem „Lata” (PUT /api/v1/preferences)."
        ),
    ),
    "setting_translated": Text(
        (
            "nothing to do: the next change of the settings writes the new form."
            " The base maps the map offers are allowed in „Ustawienia”, step"
            " „Tryb pracy”."
        ),
        (
            "nic nie trzeba robić: następna zmiana ustawień zapisze nową postać."
            " Podkłady, które mapa oferuje, zaznacza się w „Ustawienia”, krok"
            " „Tryb pracy”."
        ),
    ),
    "wizard": Text(
        'add a store in the wizard after starting "archiwista serve".',
        "dodaj magazyn w kreatorze po uruchomieniu „archiwista serve”.",
    ),
    "install": Text(
        'install a compatible version: pip install "{requirement}"',
        'zainstaluj zgodną wersję: pip install "{requirement}"',
    ),
    "plugin_error": Text(
        (
            "reinstall the {producer} data source package; if the error recurs, report"
            " it together with the message above."
        ),
        (
            "zainstaluj ponownie pakiet źródła {producer}; jeśli błąd się powtarza,"
            " zgłoś go razem z treścią powyżej."
        ),
    ),
    "reconnect": Text(
        "reconnect the share or correct the store path in the settings.",
        "podłącz udział albo popraw ścieżkę magazynu w ustawieniach.",
    ),
    "not_directory": Text(
        "point to a directory in the settings, not a file.",
        "wskaż w ustawieniach katalog, a nie plik.",
    ),
    "permissions": Text(
        "grant the user running Archiwista read and enter permission on the directory.",
        (
            "nadaj użytkownikowi uruchamiającemu Archiwistę prawo odczytu i wejścia do"
            " katalogu."
        ),
    ),
    "nested": Text(
        "specify producer directories none of which lies inside another.",
        "wskaż katalogi producentów, z których żaden nie leży w drugim.",
    ),
    "source": Text(
        (
            "specify the store root of the producer (the directory that holds its"
            " marker, such as kartograf-store.json) and check that its version is"
            " compatible."
        ),
        (
            "wskaż katalog główny magazynu producenta (ten z jego znacznikiem, na"
            " przykład kartograf-store.json) i sprawdź, czy jego wersja jest"
            " zgodna."
        ),
    ),
    "store_init": Text(
        "run once: kartograf store init --root {path}",
        "uruchom raz: kartograf store init --root {path}",
    ),
    "project_dir": Text(
        "connect the directory or remove it from the settings.",
        "podłącz katalog albo usuń go z ustawień.",
    ),
    "project_locked": Text(
        (
            "If no program is changing the project now, an interrupted change left"
            " the lock: remove the directory {lock} and try again. Archiwista does"
            " not remove it."
        ),
        (
            "Jeśli żaden program nie zmienia teraz projektu, blokadę zostawiła"
            " przerwana zmiana: usuń katalog {lock} i spróbuj ponownie. Archiwista"
            " jej nie usuwa."
        ),
    ),
    "command_not_rebuildable": Text(
        (
            "The version stays pinned as it is; its check, restore and re-pin are"
            " not possible. A plan group from the plan window keeps its calls."
        ),
        (
            "Wersja zostaje przypięta taka, jaka jest; nie da się jej sprawdzić,"
            " przywrócić ani przepiąć. Zestaw z okna planu zachowuje swoje wywołania."
        ),
    ),
    "unsupported_project_schema": Text(
        (
            "A newer Archiwista wrote the project: update Archiwista to read and"
            " change it."
        ),
        (
            "Projekt zapisała nowsza wersja Archiwisty: zaktualizuj Archiwistę, by"
            " go czytać i zmieniać."
        ),
    ),
    "set_closed": Text(
        (
            "Open the group for editing („Otwórz do edycji”), change it, then"
            " close it again („Zamknij zestaw”)."
        ),
        (
            "Otwórz zestaw do edycji („Otwórz do edycji”), zmień go i zamknij"
            " ponownie („Zamknij zestaw”)."
        ),
    ),
    "area_set_closed": Text(
        (
            "To change the area, open each closed group for editing („Otwórz do"
            " edycji”), or make a new project for the other area."
        ),
        (
            "Aby zmienić obszar, otwórz każdy zamknięty zestaw do edycji („Otwórz"
            " do edycji”) albo załóż nowy projekt dla innego obszaru."
        ),
    ),
    "set_pins_not_ok": Text(
        (
            "Verify the group („Weryfikuj”), restore the missing pins („Przywróć"
            " brakujące”) or unpin them, then close it."
        ),
        (
            "Zweryfikuj zestaw („Weryfikuj”), przywróć brakujące przypięcia"
            " („Przywróć brakujące”) albo je odepnij, a potem go zamknij."
        ),
    ),
    "pins_without_calls": Text(
        "Re-pin the group („Przepnij”): it writes the calls of each pin.",
        "Przepnij zestaw („Przepnij”): zapisze polecenia każdego przypięcia.",
    ),
    "project_file_write_failed": Text(
        (
            "Check that the directory {path} can be written and that its disk has"
            " free space, then try again."
        ),
        (
            "Sprawdź, czy do katalogu {path} można pisać i czy jego dysk ma wolne"
            " miejsce, i spróbuj ponownie."
        ),
    ),
    "data_dir": Text(
        "grant write permission to the data folder.",
        "nadaj prawo zapisu do folderu danych.",
    ),
    "state_copies": Text(
        (
            "start archiwista serve and look for the copy's errors in its log, or"
            " write a copy with archiwista state backup."
        ),
        (
            "uruchom archiwista serve i poszukaj błędów kopii w jej dzienniku albo"
            " zapisz kopię poleceniem archiwista state backup."
        ),
    ),
    "copies_unwritable": Text(
        "grant Archiwista's account write permission to {path} or its parent.",
        "nadaj kontu Archiwisty prawo zapisu do {path} albo folderu nad nim.",
    ),
    "state_dir_space": Text(
        "free space there, or name a folder with room as state_dir in nogat.toml.",
        "zwolnij tam miejsce albo wskaż folder z miejscem jako state_dir w nogat.toml.",
    ),
    "data_dir_open": Text(
        (
            'run "archiwista serve" (it restricts the directory to 0700) or: chmod'
            " 700 {path}"
        ),
        "uruchom „archiwista serve” (zamyka katalog do 0700) albo: chmod 700 {path}",
    ),
    "team_key_open": Text(
        "chmod 600 {path} (readable by the account of the server only)",
        "chmod 600 {path} (do odczytu tylko przez konto serwera)",
    ),
    "port": Text(
        "change the port in the settings or stop the program that is using it.",
        "zmień port w ustawieniach albo zatrzymaj program, który go używa.",
    ),
    "missing_sidecar": Text(
        (
            "Download this file again with the {producer} command — the new version"
            " will get a sidecar; delete the leftover file without a sidecar manually"
            " after checking."
        ),
        (
            "Pobierz ten plik ponownie poleceniem {producer} — nowa wersja dostanie"
            " plik metadanych; pozostałość bez niego usuń ręcznie po sprawdzeniu."
        ),
    ),
    "invalid_sidecar": Text(
        (
            "Check the .meta.json file next to the data or download this version again"
            " with the {producer} command."
        ),
        (
            "Sprawdź plik .meta.json obok danych albo pobierz tę wersję ponownie"
            " poleceniem {producer}."
        ),
    ),
    "obserwator_missing_sidecar": Text(
        (
            "Not critical and usually temporary: wait until the download ends. If"
            " it was interrupted, run the same {producer} download again; it"
            " completes the version with its sidecar and nothing needs deleting."
        ),
        (
            "Niekrytyczne i zwykle przejściowe: poczekaj, aż pobieranie się skończy."
            " Jeśli zostało przerwane, powtórz to samo pobieranie poleceniem"
            " {producer}; doda ono brakujący plik metadanych i niczego nie trzeba"
            " usuwać."
        ),
    ),
    "unknown_schema": Text(
        (
            "The file was written in a schema this version of the {producer} package"
            " does not read (probably by a newer version): update the package or"
            " download this data again with the version in use."
        ),
        (
            "Plik zapisano w schemacie, którego ta wersja pakietu {producer} nie"
            " czyta (zapewne przez nowszą wersję): zaktualizuj pakiet albo pobierz"
            " te dane ponownie używaną wersją."
        ),
    ),
    "unknown_segment": Text(
        (
            "This is usually data from a development or newer version of the"
            " {producer} package: update the package or download this data again into a"
            " recognized product."
        ),
        (
            "To zwykle dane z wersji deweloperskiej albo nowszej pakietu"
            " {producer}: zaktualizuj pakiet albo pobierz te dane ponownie do"
            " rozpoznanego produktu."
        ),
    ),
    "legacy_campaigns": Text(
        (
            "Download this data again with the current version of the {producer}"
            " package; delete the old directory manually only after checking."
        ),
        (
            "Pobierz te dane ponownie bieżącą wersją pakietu {producer}; stary katalog"
            " usuń ręcznie dopiero po sprawdzeniu."
        ),
    ),
    "stale_incoming": Text(
        (
            "The {producer} package removes it on the next download into this product;"
            " if no download is in progress, you can delete this directory manually."
        ),
        (
            "Pakiet {producer} usuwa ją przy następnym pobieraniu do tego produktu;"
            " jeśli żadne pobieranie nie trwa, możesz usunąć ten katalog ręcznie."
        ),
    ),
    "link_mismatch": Text(
        (
            "Download the file again with the {producer} command with update, so that"
            " the link points to the correct version."
        ),
        (
            "Pobierz plik ponownie poleceniem {producer} z aktualizacją, aby"
            " dowiązanie wskazywało właściwą wersję."
        ),
    ),
    "orphan_sidecar": Text(
        (
            "Restore the missing version from a backup or download the file again with"
            " the {producer} command."
        ),
        (
            "Przywróć brakującą wersję z kopii albo pobierz plik ponownie poleceniem"
            " {producer}."
        ),
    ),
    "missing_pin": Text(
        (
            "Restore the file from a backup or download it again with the {producer}"
            ' command; project "{project}" keeps the pin.'
        ),
        (
            "Przywróć plik z kopii albo pobierz go ponownie poleceniem {producer};"
            " projekt „{project}” zachowuje przypięcie."
        ),
    ),
    "pin_sha256_mismatch": Text(
        (
            "The store holds other content at the pinned path: restore the pinned"
            ' version from a backup, or pin the new one in project "{project}".'
        ),
        (
            "Magazyn ma pod przypiętą ścieżką inną treść: przywróć przypiętą wersję z"
            " kopii albo przypnij nową w projekcie „{project}”."
        ),
    ),
    "invalid_project_file": Text(
        (
            "Fix archiwista-project.json in the project directory {path} where the"
            " message points, or restore it from a backup; Archiwista does not"
            " change the file until then."
        ),
        (
            "Popraw archiwista-project.json w katalogu projektu {path} w miejscu"
            " wskazanym w komunikacie albo przywróć go z kopii; do tego czasu"
            " Archiwista nie zmienia pliku."
        ),
    ),
    "unknown_store": Text(
        (
            "Add the store in settings (directory {store_dir}) or choose a"
            " configured store for {producer} in the project."
        ),
        (
            "Dodaj magazyn w ustawieniach (katalog {store_dir}) albo wybierz w"
            " projekcie skonfigurowany magazyn dla {producer}."
        ),
    ),
    "unknown_host_store": Text(
        (
            "Name the data directory in nogat.toml ([nogat] data_dir, or the"
            " producer's own root) so that the store of {producer} lies there with"
            " its marker, keep the default store (no [[stores]] in config.toml, or"
            " default_store = true) and start Archiwista again; or choose a"
            " configured store for {producer} in the project."
        ),
        (
            "Wskaż katalog danych w pliku nogat.toml ([nogat] data_dir albo własny"
            " katalog producenta), tak aby był w nim magazyn {producer} ze"
            " znacznikiem, zostaw magazyn domyślny (bez [[stores]] w config.toml"
            " albo z default_store = true) i uruchom Archiwistę ponownie; albo"
            " wybierz w projekcie skonfigurowany magazyn dla {producer}."
        ),
    ),
    "area_missing": Text(
        "Choose the project's area again on the map.",
        "Wybierz obszar projektu ponownie na mapie.",
    ),
    "area_changed": Text(
        (
            "Restore the area file from a backup or choose the project's area again"
            " on the map."
        ),
        (
            "Przywróć plik obszaru z kopii albo wybierz obszar projektu ponownie na"
            " mapie."
        ),
    ),
    "area_invalid": Text(
        ("Choose the project's area again on the map; Archiwista writes a valid file."),
        (
            "Wybierz obszar projektu ponownie na mapie; Archiwista zapisze poprawny"
            " plik."
        ),
    ),
    "other": Text(
        "Check this location with the {producer} package tools.",
        "Sprawdź to miejsce narzędziami pakietu {producer}.",
    ),
    "own_data_dir": Text(
        (
            "point the project to an existing data directory outside the stores, other"
            " projects' directories and the Archiwista data directory, or remove the"
            " own_data_dirs entry (default directory: <project directory>/data, /dane"
            " in a project in 0.5.0's names)."
        ),
        (
            "wskaż projektowi istniejący folder danych poza magazynami, folderami"
            " innych projektów i katalogiem danych Archiwisty albo usuń wpis"
            " own_data_dirs (folder domyślny: <katalog projektu>/data, /dane w"
            " projekcie w nazwach 0.5.0)."
        ),
    ),
    "own_folder_unreadable": Text(
        (
            "Connect the share or grant the user running Archiwista permission to read"
            " and enter the folder."
        ),
        (
            "Podłącz udział albo nadaj użytkownikowi uruchamiającemu Archiwistę prawo"
            " odczytu i wejścia do folderu."
        ),
    ),
    "own_folder_invalid": Text(
        (
            "The project's owner or an administrator points the project to another"
            " data folder, disjoint from the stores, from the folders of other"
            " projects, and from the Archiwista data directory; a folder inside the"
            " project's directory is a real folder, not a symbolic link leading out."
        ),
        (
            "Właściciel projektu albo administrator wskazuje projektowi inny folder"
            " danych, rozłączny z magazynami, z folderami innych projektów i z"
            " katalogiem danych Archiwisty; folder wewnątrz katalogu projektu jest"
            " prawdziwym folderem, nie dowiązaniem symbolicznym prowadzącym na"
            " zewnątrz."
        ),
    ),
    "own_folder_too_large": Text(
        (
            "Move excess files and snapshots out of the data folder, reduce the number"
            " of subdirectories, or split the data between projects."
        ),
        (
            "Przenieś nadmiar plików i migawek poza folder danych, ogranicz liczbę"
            " podkatalogów lub podziel dane między projekty."
        ),
    ),
    "own_file_unreadable": Text(
        (
            "Check the file in a GIS program; if it was just being saved, refresh the"
            " own data after editing is finished."
        ),
        (
            "Sprawdź plik w programie GIS; jeśli był właśnie zapisywany, odśwież dane"
            " własne po zakończeniu edycji."
        ),
    ),
    "invalid_snapshot": Text(
        (
            "Do not change files in the snapshots' directory (.versions/, .wersje/ in"
            " a project in 0.5.0's names); restore the snapshot from a backup —"
            " Archiwista does not repair or delete snapshots."
        ),
        (
            "Nie zmieniaj plików w katalogu migawek (.versions/, .wersje/ w projekcie"
            " w nazwach 0.5.0); przywróć migawkę z kopii zapasowej — Archiwista nie"
            " poprawia ani nie usuwa migawek."
        ),
    ),
    "unknown_snapshot_schema": Text(
        "The snapshot was written by a newer Archiwista — update Archiwista.",
        "Migawkę zapisała nowsza Archiwista — zaktualizuj Archiwistę.",
    ),
    "snapshot_modified": Text(
        "Restore the snapshot from a backup; Archiwista does not modify snapshots.",
        "Przywróć migawkę z kopii zapasowej; Archiwista nie zmienia migawek.",
    ),
    "stale_snapshot_incoming": Text(
        (
            "When no snapshot is in progress, delete this directory manually —"
            " Archiwista does not delete it."
        ),
        (
            "Gdy żadna migawka nie trwa, usuń ten katalog ręcznie — Archiwista go nie"
            " usuwa."
        ),
    ),
    "path_outside_root": Text(
        (
            "Copy the data into the data folder instead of using a link — Archiwista"
            " does not read files from outside the folder."
        ),
        (
            "Skopiuj dane do folderu danych zamiast dowiązania — Archiwista nie czyta"
            " plików spoza folderu."
        ),
    ),
    "migration_conflict": Text(
        (
            "Keep one of the two: move or rename the other by hand (an older"
            " Archiwista may have written it), then run project migrate again."
        ),
        (
            "Zostaw jeden z dwóch: drugi przenieś albo zmień jego nazwę ręcznie"
            " (mogła go zapisać starsza Archiwista), potem uruchom project migrate"
            " ponownie."
        ),
    ),
    "migration_snapshot_running": Text(
        (
            "Wait for the snapshot to end; a leftover of an interrupted snapshot in"
            " {path} is removed by hand while no snapshot runs."
        ),
        (
            "Poczekaj, aż migawka się skończy; pozostałość przerwanej migawki w"
            " {path} usuń ręcznie, gdy żadna migawka nie trwa."
        ),
    ),
    "migration_failed": Text(
        (
            "Check the permissions of the project's folders; what moved stays moved,"
            " and project migrate run again completes the migration."
        ),
        (
            "Sprawdź uprawnienia folderów projektu; to, co przeniesiono, zostaje, a"
            " ponowne project migrate dokończy przeniesienie."
        ),
    ),
    "no_project_dirs": Text(
        "Name the project directories in the settings (project_dirs), then run the"
        " command again.",
        "Podaj katalogi projektów w ustawieniach (project_dirs) i uruchom polecenie"
        " ponownie.",
    ),
    "projects_unreadable": Text(
        "Mount the directory, repair the project file or remove the project"
        " directory from the settings, then run the command again.",
        "Podłącz katalog, napraw plik projektu albo usuń katalog projektów"
        " z ustawień i uruchom polecenie ponownie.",
    ),
    "project_id_shared": Text(
        (
            'Delete the line "id" from archiwista-project.json of the copied'
            " folder: at the next scan it gets an id of its own, with the default"
            " sharing and no history."
        ),
        (
            'Usuń wiersz "id" z archiwista-project.json skopiowanego folderu:'
            " przy następnym skanowaniu dostanie własne id, z domyślnym"
            " udostępnieniem i bez historii."
        ),
    ),
    "project_layout_mixed": Text(
        (
            "Run archiwista project migrate with the project's id: it moves the"
            " entries of the old names into the new ones; --check first lists"
            " them, with any entry under both names, which is kept for a person"
            " to choose."
        ),
        (
            "Uruchom archiwista project migrate z identyfikatorem projektu:"
            " przeniesie wpisy starych nazw do nowych; --check najpierw je"
            " wyliczy, z wpisami pod obiema nazwami, o których decyduje człowiek."
        ),
    ),
}

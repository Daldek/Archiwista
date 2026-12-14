# Plan: Archiwista 0.9.0, local state under `state_dir`, the GUI on Nogat's kit and tokens, `GET /api/v1/server` and `--lang`

Approved: 2026-12-13, the author („Wszystko wg rekomendacji”): the plan, and questions 1 to 10 as recommended. The release of 0.9.0 waits for the author's approval in Nogat's next release round.

Additions approved: 2026-12-14, the author: the local session (T1 to T4; „zgadzam się”, and on the startup token „zostawiamy”), no empty state beside an old one (L8), and the incremental scan interval (I1 to I3), whose default is question 11, still open.

Requirements: the Nogat standard 1.9 (tag `std-1.9`, commit `99dbb61`): [DEV-18.2, DEV-18.7](https://github.com/Daldek/Nogat/blob/std-1.9/standards/DEVELOPMENT_STANDARDS.md) (parts 1 and 4), DEV-15.3, DEV-15.6, DEV-15.17, DEV-15.19, [AGI-6.7, AGI-6.9, AGI-9.2](https://github.com/Daldek/Nogat/blob/std-1.9/standards/AGENT_INTERFACE.md), ECO-093, ECO-103, DEV-17.2, DEV-17.4, REL-1.1. Also the author's decisions of 2026-12-13 on the audit of standard 1.9, whose items 4, 5, 6, 7, 11 and 13 are approved for this plan. Nogat plans: [`2026-12-12-archiwista-on-magazyn.md`](https://github.com/Daldek/Nogat/blob/develop/docs/plans/2026-12-12-archiwista-on-magazyn.md) (M1 to M8), [`2026-12-12-one-place-for-paths.md`](https://github.com/Daldek/Nogat/blob/develop/docs/plans/2026-12-12-one-place-for-paths.md) (S0, SQLite over SMB), [`2026-12-05-map-controls.md`](https://github.com/Daldek/Nogat/blob/develop/docs/plans/2026-12-05-map-controls.md) (step A1) and [`2026-11-01-visual-identity.md`](https://github.com/Daldek/Nogat/blob/develop/docs/plans/2026-11-01-visual-identity.md) (step 5). [PROGRESS](../PROGRESS.md) Next 11. Archiwista's [A-ADR-029](../DECISIONS.md#adr-029-store-write-role-and-project-sharing), [A-ADR-053](../decisions/0053-nogat-toml.md), [A-ADR-054](../decisions/0054-nogat-gui-kit.md), [A-ADR-057](../decisions/0057-nogat-server-logs.md), [A-ADR-061](../decisions/0061-nogat-shared-base-maps.md), [A-ADR-065](../decisions/0065-download-schedule.md) and [A-ADR-066](../decisions/0066-default-store-and-projects-from-nogat-toml.md).

## Goal

One minor release, 0.9.0, removes or narrows six deviations that `CLAUDE.md` records:

1. **Local state under `state_dir`** (DEV-18.2, DEV-18.7). `index.sqlite`, `jobs/` and `work/` move from `<data_dir>/archiwista` to `<state_dir>/archiwista` on a local disk. `state.sqlite` stays under `data_dir`, and the server copies it every day into `<data_dir>/backup/archiwista`. The move happens on the first start, with a rollback, checks in the doctor and the layout on Magazyn.
2. **The GUI on Nogat's kit and tokens.** `<nogat-command-form>` builds the producer's command in „Polecenia producenta” and in the schedule's entry form (DEV-15.17). The map gets a „Podkład mapy” button top-right, `<nogat-map-legend>` bottom-left, and zoom and attribution bottom-right (DEV-15.19). Nogat's `tokens.css` and the dark theme arrive too (DEV-15.3).
3. **`GET /api/v1/server`** answers `nogat-server/1` without a session (AGI-6.7).
4. **A global `--lang`** option on the command line (AGI-9.2).
5. **Additions of 2026-12-14.** A local-mode session survives a restart of the server and has no idle end (T1 to T4). Archiwista never creates an empty state while a previous data folder holds one (L8). Scheduled incremental scans wait long enough for large stores on spinning disks (I1 to I3, question 11).

## Summary for the author (Polish)

1. Archiwista 0.9.0 to jedno wydanie minor z sześcioma zatwierdzonymi punktami audytu standardu 1.9 (4, 5, 6, 7, 11 i 13).
2. Indeks, logi zadań i katalog roboczy przechodzą z `<data_dir>/archiwista` do `<state_dir>/archiwista` na dysku lokalnym. `state.sqlite` zostaje pod `data_dir`.
3. Przenosi je pierwszy start 0.9.0, bez przebudowy indeksu: sesje, historia zadań, obszary i plany zostają. Jeśli stara Archiwista jeszcze działa, start odmawia z jasnym komunikatem.
4. Serwer sam robi codzienną kopię `state.sqlite` do `<data_dir>/backup/archiwista` i trzyma ją 30 dni. Jednostka kopii z instrukcji Magazynu przestaje być potrzebna.
5. Doktor pokazuje każdy katalog razem ze źródłem ustawienia i wykrywa SQLite na udziale SMB z Linuksa. Powrót do 0.8 to przeniesienie dwóch rzeczy z powrotem.
6. Mapa: przycisk „Podkład mapy” w prawym górnym rogu, legenda z zestawu Nogata w lewym dolnym, zoom i atrybucja w prawym dolnym (zrzuty 11, 12, 13 i 19).
7. Wygląd: `tokens.css` Nogata, granatowy akcent zamiast indygo, ciemny motyw z przełącznikiem i znak Archiwisty w górnym pasku (zrzuty 16, 17 i 18).
8. „Polecenia producenta” i formularz harmonogramu dostają `<nogat-command-form>`. Prototyp (zrzuty 14 i 15) pokazał dwie luki: zbiory danych w polu tekstowym i brak `one_of` w katalogu Obserwatora.
9. Dochodzą też `GET /api/v1/server` bez logowania, dla Latarnika i Gońca, oraz globalna opcja `--lang pl|en` w wierszu poleceń.
10. Autor odpowiedział 13.12.2026 na wszystkie 10 pytań zgodnie z rekomendacją: pamięć podręczna przechodzi razem z indeksem, kopia stanu jest wbudowana w serwer, a formularz poleceń wchodzi do 0.9.0 tylko wtedy, gdy zestaw Nogata i Obserwator usuną luki.
11. Dodatki zatwierdzone 14.12.2026. Sesja w trybie lokalnym (bez `[team]`) przetrwa restart serwera i nie wygasa z bezczynności: leży w indeksie pod `state_dir`, zapisana tylko jako skróty SHA-256. Token startowy (jednorazowy, 10 minut), nagłówek CSRF w każdym żądaniu, sprawdzanie `Host` i tylko 127.0.0.1 zostają bez zmian, tryb zespołowy też.
12. Gdy w katalogu danych nie ma `state.sqlite`, a poprzedni katalog (domyślny katalog platformy albo zapisany poprzedni `data_dir`) go ma, serwer i każde polecenie odmawiają. Komunikat podaje obie ścieżki i dokładne polecenie `mv`. Archiwista nigdy nie tworzy wtedy pustego stanu (zdarzenie na Magazynie z 13–14.12.2026).
13. Skan przyrostowy dużego magazynu na dyskach talerzowych trwa długo: na Magazynie 14 minut, a przy domyślnych 5 minutach przerwy dyski były zajęte przez ok. 75 % czasu. Rekomendacja: przerwa co najmniej `scan_interval_local_min` i co najmniej 4 razy czas ostatniego skanu (pytanie 11, otwarte). USAGE opisze ustawienie i jego koszt.

## Facts (2026-12-13, `develop` `2769e37`, Archiwista 0.8.0)

### Where Archiwista keeps its files

`AppPaths.default` (`config.py`) places the files as follows. `<data_dir>`, `<cache_dir>` and `<state_dir>` come from `nogat.toml` (`[archiwista]`, then `[nogat]`). Archiwista's own data folder is `<data_dir>/archiwista`; without the file it is `platformdirs.user_data_path("archiwista")`.

| File or folder | What it holds | Today |
|---|---|---|
| `index.sqlite` | the stores' slots and versions, what the project files say, areas, availability reports, jobs and their events, kept plans, claims, `session_tokens`, the observed states of own files (`index/schema.py`) | `<data_dir>/archiwista` |
| `jobs/` | each job's log, its cancel request, the supervisors' owner locks (`jobs/supervisor.py`) | `<data_dir>/archiwista` |
| `work/` | each process's scratch directory (`sandbox.process_work_dir`) | `<data_dir>/archiwista` |
| `areas/` | copies of uploaded area files, kept 7 days, and the areas' GeoJSON named by kept plans, jobs, project groups and schedule entries (`areas.py`) | `<data_dir>/archiwista` |
| `state.sqlite` | accounts and passwords, groups, roles, project access, the action log, preferences, feedback; it cannot be rebuilt (A-ADR-029) | `<data_dir>/archiwista` |
| `cache/` and `previews/` | the producers' caches (Kartograf's `metadata.db` and `unit_extents.sqlite`) and the preview cache with its accounting database | `<cache_dir>/archiwista` when `nogat.toml` names `cache_dir`, else `<data_dir>/archiwista` |
| `logs/` | the server's `nogat-log/1` records (A-ADR-057) | `<state_dir>/archiwista`, by default `platformdirs.user_state_path("nogat")` |

- DEV-18.2 places caches in `<cache_dir>/<tool>`, with `cache_dir` defaulting to `platformdirs.user_cache_path("nogat")`. Today Archiwista falls back to its data folder instead.
- DEV-18.7 part 1 keeps only data that cannot be rebuilt under `data_dir`, and names Archiwista's index among what lies under `cache_dir` or `state_dir`.
- „Rebuildable” is literal for the store part of the index only. A rebuild also loses the session tokens (everyone signs in again), the job history, the areas and the kept plans. So the move keeps the file (L3) rather than rebuilding it.
- `archiwista state export` writes `archiwista-state/1` without the feedback reports (`state/__init__.py`), while a SQLite copy of the file keeps everything.
- SQLite cannot write over SMB from Linux. The client cannot upgrade a shared byte-range lock to an exclusive one (Nogat S0 of 2026-12-12; DEV-18.7 part 4).

### Magazyn (Nogat plan M1 to M8, the author's runbook)

- Archiwista runs as the author's user unit (127.0.0.1:8090, `MemoryMax=3G`). The unit sets `XDG_CONFIG_HOME`, `XDG_DATA_HOME` and `TMPDIR` under `~/archiwista/`, and sets neither `XDG_STATE_HOME` nor `XDG_CACHE_HOME`. Magazyn's `nogat.toml` holds only `[nogat] data_dir = "/magazyn/data/nogat"`.
- So 0.8.0 on Magazyn keeps everything in the table above but the logs in `/magazyn/data/nogat/archiwista`. That is the ZFS dataset the Samba share `[nogat]` exposes to the private host. The logs go to `~/.local/state/nogat/archiwista/logs`. Nothing writes SQLite over the share there today: Archiwista writes on Magazyn's own disk.
- Two runbook findings, reported to the coordinator on 2026-12-13:
  - When step 5 writes `data_dir` into `nogat.toml`, 0.8.0's data folder moves from `~/archiwista/xdg-data/archiwista` to `/magazyn/data/nogat/archiwista`. That folder holds a new, empty `state.sqlite` unless the old file is copied there.
  - The backup unit of step 9 names the old file. A unit that names a data directory is a deviation of DEV-18.7 part 3.

### The GUI

- The map's legend card holds the kit's switcher `<nogat-basemaps>` under „Podkłady kartograficzne”, and the four entries take most of the card ([01](2026-12-13-archiwista-0.9.0/01-map-current.webp)). Kit 1.5.0, with `<nogat-map-legend>` and `maplibreBasemapControl`, is copied and unused (A-ADR-054 erratum 12). The comparison (`?view=compare`) draws a legend card of its own and has no switcher.
- „Polecenia producenta” (Store view) and the schedule's entry form build their own fields (`OptionField`, `views/store-commands.js`) from `GET /commands`, Archiwista's own model, not the producer's commands-1 entry ([02](2026-12-13-archiwista-0.9.0/02-store-commands-current.webp), [03](2026-12-13-archiwista-0.9.0/03-schedule-form-current.webp)). In the Store view, `.field input` draws each checkbox of a long list as a 34 px box on a line of its own ([02](2026-12-13-archiwista-0.9.0/02-store-commands-current.webp)).
- The producers' public APIs already give one command's commands-1 document: `obserwator.command_schema(name, lang=…)`, and Kartograf's `command_schema(name, form=True)`, which adds `section` and `i18n.pl`.
- `index.html` fixes `data-theme="light"`. `styles.css` defines Archiwista's own palette (accent indigo `#3730a3`).
  - 251 colour literals stand outside variable definitions in 26 files: 65 in `styles.css`, 32 in `map/map.css`, 25 in `fan/fan.css`, 20 in `map/stations.js`, 17 in `map/canvas.js` and others.
  - There are 312 `font-size` values in px.
  - The top bar shows the indigo stack, not the kit mark, which is the favicon since 0.5.1.

### The API and the command line

- No `/api/v1/server`. Without a session, only the token exchange, the sign-ins, `GET /session/methods` and `/api/docs` answer (`security._is_public`).
- `lang` of `nogat.toml` (Polish by default) decides the help, the text of a command and the line before an error document, while `--json` and the error document are English (`cli.py`). No `--lang` exists.

### The local session, the data folder and the incremental scan (2026-12-14)

- **Sessions.** `SessionStore` (`security.py`) keeps every session in memory, so a restart of the server ends them all. It holds the SHA-256 of a session id, but the CSRF token as it is.
  - A local session ends after 24 hours without a request (`SESSION_IDLE_TIMEOUT`).
  - A team session ends after 8 hours without a request and 7 days after its start (`TEAM_IDLE_TIMEOUT`, `TEAM_MAX_AGE`, ADR-046).
  - An agent's session ends 12 hours after its start, in both modes (`AGENT_SESSION_MAX_AGE`).
  - The cookie has no `Max-Age` and ends with the browser session. The interface keeps the CSRF token in its origin's `sessionStorage` and hands it to a new tab over `BroadcastChannel`.
  - The one-time tokens lie in the index's `session_tokens`, as hashes.
  - After a restart in local mode the interface therefore shows „Wymagana sesja” and asks for the address from the terminal (USAGE, „Session”).
- **The data folder** (Magazyn, 2026-12-13 and 14).
  - Archiwista 0.8.0, in team mode, got `[nogat] data_dir` in `nogat.toml`. `AppPaths.default` then took `<data_dir>/archiwista` as its data folder and silently created a new, empty `state.sqlite` there.
  - The old `state.sqlite`, with the only administrator's account, stayed in the former XDG data folder. The server refused to start (`team_no_admin`), and systemd restarted it in a loop.
  - In local mode it would have started with no accounts, shares or action log, and nobody would have noticed.
  - In 0.9.0, L3's move looks for 0.8's files only in today's data folder (`local_state.former_paths`), so it would not see them in the former one either.
- **The incremental scan** (Magazyn, 2026-12-14).
  - An incremental scan of the default store took 14 minutes. The store holds Kartograf's tree, Obserwator's raw root and its data root: about 2.6 million files and 770 thousand directories, on ZFS raidz1 over two HDDs with a 3.1 GiB ARC.
  - The scan made about 190 random 4 KB reads a second across the two disks, which saturates them.
  - The scheduler waits `scan_interval_local_min` (default 5) after a store's scan ends (`plan_scans`). So the disks were busy about 75 % of the time, 14 minutes of every 19. The author set 60.
  - `scan_interval_share_min` defaults to 15, and `own_scan` waits `scan_interval_local_min` too. USAGE names neither setting.

## Pictures

Every picture comes from a real `archiwista serve` of this branch over the e2e fixture data (`tests/fixtures/make_store.py` seed 7, an empty Obserwator raw root, the schedule entry of `tests/e2e/test_schedule_view.py`). Playwright's Chromium took them at 1440 × 900 and 390 × 844, the way the guide's pictures are taken (`ARCHIWISTA_SCREENSHOTS`, A-ADR-048 decision 5). Local paths are replaced by `<katalog-danych>`. The base map is OpenFreeMap's, reached over the network.

Each proposal is a prototype in the same page, not a drawing. In a browser context that bypasses the CSP, probes did three things:
- placed the kit's own elements, already in `web/nogat/`, on the live MapLibre map;
- built `<nogat-command-form>` from Obserwator 3.10.0's real `store sync` entry, with its line written by Archiwista's own `POST /commands/format`;
- injected Nogat's `tokens.css` of `std-1.9` with a mapping of Archiwista's variables.

What the prototypes leave undone (the literal colours, the data colours of the map, MapLibre's buttons) is the work of the steps below.

**Today**

| # | Picture | Shows |
|---|---|---|
| 01 | [map](2026-12-13-archiwista-0.9.0/01-map-current.webp) | the switcher inside the legend card, bottom-left; zoom, extent and scale bottom-right |
| 02 | [„Polecenia producenta”](2026-12-13-archiwista-0.9.0/02-store-commands-current.webp) | Archiwista's own fields; the 34 px checkboxes of `datasets` |
| 03 | [„Nowy wpis harmonogramu”](2026-12-13-archiwista-0.9.0/03-schedule-form-current.webp) | a pasted line read into Archiwista's own fields |
| 04 | [map at 390 px](2026-12-13-archiwista-0.9.0/04-map-phone-current.webp) | the legend folded above the credit |
| 05 | [„Harmonogram”](2026-12-13-archiwista-0.9.0/05-schedule-current.webp) | the light theme of today, indigo accent |

**Proposed (prototypes)**

| # | Picture | Shows |
|---|---|---|
| 11 | [map corners](2026-12-13-archiwista-0.9.0/11-map-proposed.webp) | 1: „Podkład mapy” top-right; 2: `<nogat-map-legend>` bottom-left with the part „Pliki w magazynie”; 3: zoom, extent, scale and the credit bottom-right |
| 12 | [„Podkład mapy” open](2026-12-13-archiwista-0.9.0/12-map-proposed-basemap-dialog.webp) | the modal dialog beside the button, holding today's `<nogat-basemaps>` |
| 13 | [map at 390 px](2026-12-13-archiwista-0.9.0/13-map-phone-proposed.webp) | after the first drag: the legend folded bottom-left, the credit behind „i” |
| 19 | [the dialog at 390 px](2026-12-13-archiwista-0.9.0/19-map-phone-basemap-sheet.webp) | the sheet from the bottom with „Zamknij” |
| 20 | [map at 390 px, first view](2026-12-13-archiwista-0.9.0/20-map-phone-start-credit-over-legend.webp) | finding: the open credit covers the folded legend until the first drag (question 10) |
| 14 | [„Polecenia producenta” on the kit](2026-12-13-archiwista-0.9.0/14-store-commands-proposed.webp) | `<nogat-command-form paths="hidden">` with „Opcje dodatkowe” open, „Zasady”, the line with „Kopiuj”, Archiwista's „Zaplanuj…”; findings: `datasets` is a text field, the line names the producer's default root (G12) |
| 15 | [the schedule's form on the kit](2026-12-13-archiwista-0.9.0/15-schedule-form-proposed.webp), [whole](2026-12-13-archiwista-0.9.0/15b-schedule-form-proposed-whole.webp) | „Producent” and „Polecenie” kept, the kit's form below them, „Kiedy” unchanged |
| 16 | [tokens, light](2026-12-13-archiwista-0.9.0/16-map-tokens-light.webp) | Nogat's off-white and navy, Lato where installed, the kit mark at 24 px and the name in `--tool-archiwista` |
| 17 | [tokens, dark](2026-12-13-archiwista-0.9.0/17-map-tokens-dark.webp) | the dark theme with the base map repainted (`repaintMaplibreBasemap`); MapLibre's zoom buttons are still unreadable (G3) |
| 18 | [„Harmonogram”, dark](2026-12-13-archiwista-0.9.0/18-schedule-tokens-dark.webp) | a table, badges and buttons in the dark theme |

## Decisions

Added on 2026-12-14 with the author's approval: L8, T1 to T4 and I1 to I3. I2's default waits for the author's answer to question 11.

### Local state

| # | Decision |
|---|---|
| L1 | **Where each file lies in 0.9.0.** `index.sqlite`, `jobs/` and `work/` move to `<state_dir>/archiwista` (`logs/` is already there). `state.sqlite` and `areas/` stay in `<data_dir>/archiwista`. The areas are a person's input: their absolute paths stand in `[[schedule]]` entries of `config.toml`, in jobs and in kept plans, so moving them would mean rewriting those. With question 1, `cache/` and `previews/` move to `<cache_dir>/archiwista`, `cache_dir` defaulting to `platformdirs.user_cache_path("nogat")` as DEV-18.2 says. The daily copies of the state go to `<data_dir>/backup/archiwista` (L5). `<state_dir>` defaults to `platformdirs.user_state_path("nogat")`, as for the logs today. |
| L2 | **`AppPaths`.** `state_home`, today the home of the logs only, becomes the home of `index_file`, `jobs_dir` and `work_dir` too; `None` keeps them in `data_dir`, so the paths a test builds never reach the user's directories (as now). `own_dirs` gains the state home. A new `backup_dir` points at the deployment's `data_dir` (`nogat.toml`, else `platformdirs.user_data_path("nogat")`) joined with `backup/archiwista`. Callers that rebuilt the paths from the index's parent follow: `api/dependencies.app_paths` takes the server's `AppPaths` from the app's state; `JobSpec.app_paths` (`jobs/protocol.py`) takes `data_dir` from `areas_dir.parent` and the state home from `index_path.parent`, with no new member of the job protocol; the own-data reader process (`owndata/reader.py`) gets `--state-dir` beside `--data-dir`. |
| L3 | **The move, on the first start.** `archiwista.local_state.move(paths)` runs in `cli._run` for every command but `doctor`, before anything opens the index, so no command can create an empty index in the new place while the old one still lies in the data folder. The steps follow this table. |
| L4 | **`state.sqlite` stays under `data_dir`** (the author's decision 11; DEV-18.7 part 1 keeps there what cannot be rebuilt). On a share where SQLite cannot write, Archiwista refuses to start (L6). |
| L5 | **A daily copy of the state, in the server** (question 2). The server writes `<data_dir>/backup/archiwista/state-YYYY-MM-DD.sqlite` (the name of the runbook's unit) once a day at 04:30 local time, and also at start when the newest copy is more than 24 hours old. It uses SQLite's online backup API, runs `PRAGMA quick_check` on the copy, writes it under a temporary name and renames it, mode `0600` (it holds password hashes). It deletes its own copies older than 30 days, only files of the pattern `state-????-??-??.sqlite`, so `archiwista-state-2026-12-12.sqlite` (the old instance's archived state) is never touched. `archiwista state backup [--output FILE]` writes one copy at once, before an upgrade for instance. A failed copy is a `nogat-log/1` error record and a warning in the doctor, and the server keeps running. `state export` and `state import` (`archiwista-state/1`) stay for moving accounts between installations. |
| L6 | **The doctor and the start** (DEV-18.7 part 4 for Archiwista's own files). `archiwista doctor` prints one line per directory with its source (the `nogat.toml` key, or the default): the data folder, the state folder (index, job logs, scratch, logs), the caches, and the backups with the newest copy and its age. Its checks follow this table. |
| L7 | **Rollback to 0.8.x** (a runbook step, never automatic). Stop the service, move `<state_dir>/archiwista/index.sqlite` and `jobs/` back into `<data_dir>/archiwista/` (`mv`, or `cp` across file systems; a stopped server leaves a consistent file), and start 0.8.x. Caches moved by question 1 may stay: 0.8 reads them where `nogat.toml` names `cache_dir`, and otherwise starts empty caches in the data folder. Nothing else changes in 0.9.0: the state schema (1), the index (version 1), project files and `config.toml` stay as they are. The new copies in `backup/archiwista/` mean nothing to 0.8. Without the move back, 0.8.x builds a new index by a full scan, which signs everyone out and loses job history, areas and kept plans. |
| L8 | **No empty state beside an old one** (added 2026-12-14; the facts of Magazyn above). A check, `archiwista.local_state.require_state(paths)`, runs in `cli._run` before L3's move for every command but `doctor`, `archiwista serve` included, before anything opens or creates a file. When `<data_dir>/state.sqlite` does not exist but a previous data folder holds a `state.sqlite`, Archiwista refuses and creates nothing. Its rules follow the doctor's checks below. |

The steps of the move (L3):

1. Nothing happens when the old folder holds no `index.sqlite`, `jobs/` or `work/`, or when both homes are one directory.
2. The move takes the lock `<state_dir>/archiwista/move.lock` (`flock` on a local disk), so two commands starting together move once.
3. It refuses (`conflict`, reason `local_state_in_use`) while an owner lock of the old `jobs/` is held (a 0.8 server or command runs), or while the old index cannot be switched to `journal_mode=DELETE` (another connection holds it). The hint says to stop `archiwista serve` and every `archiwista` command, then start again. Nothing has moved then.
4. It refuses (`io_error`, reason `no_space`) when the target has less free space than the files to move plus 10 %.
5. The index: on one file system, a rename. Across file systems, SQLite's online backup into `index.sqlite.partial`, `PRAGMA quick_check`, `fsync`, a rename to `index.sqlite`, then the old file is deleted.
   - A `.partial` found at start is deleted, and the move starts again.
   - An old index found beside a moved one (a crash between the rename and the delete) is deleted, with both sizes logged.
6. `jobs/`: logs and cancel requests are moved, and owner locks of dead processes are dropped. `work/`: deleted, as it holds only the scratch of processes that ended.
7. With question 1: `previews/` and `cache/` move to `<cache_dir>/archiwista` the same way, the preview cache's accounting database checked as the index is, and its `.incoming/` scratch dropped.
8. One `nogat-log/1` record names the paths, the sizes and the time taken; a command prints nothing about a move that succeeded.

The index keeps version 1 and is not rebuilt: a signed-in person stays signed in.

The checks of `archiwista doctor` (L6):

| Level | Check |
|---|---|
| error | `state.sqlite`'s folder, the state folder or the cache folder lies on a share where SQLite cannot write: a `cifs` or `smb3` mount without the option `posix`, read from `/proc/self/mountinfo`; Nogat's `scripts/doctor.py` judges a mount the same way. The hint: run Archiwista on the host that holds the data, or set `[archiwista] data_dir` to a local directory. `archiwista serve` refuses to start for the same reason (`io_error`, reason `sqlite_on_share`). |
| note | An index, job logs or caches still lie in `<data_dir>/archiwista`; the next start moves them. |
| warning | The newest copy of the state is more than 2 days old, or missing after a day of the server; the backup folder cannot be written; the state folder has less free space than the index (a rebuild writes a second copy). |
| error | L8: `state.sqlite` is missing from the data folder but lies in a previous one: the refusal's text and hint. |
| note | L8: the previous data folder the local state records, when it is not today's; a `state.sqlite` left there beside the one in use. |

The rules of L8:

1. **Previous data folders**, in this order:
   - the one recorded in `<state_dir>/archiwista/data-dir`: one line with the absolute path, written atomically by every start that finds `<data_dir>/state.sqlite`, and by `archiwista serve` once it has created a new state;
   - the platform default `platformdirs.user_data_path("archiwista")`, the data folder of 0.8 and 0.9 without `[nogat] data_dir` (Magazyn's `~/archiwista/xdg-data/archiwista`).

   A folder equal to today's is skipped.
2. **Only the name `state.sqlite` counts.** An archived copy (`archiwista-state-2026-12-12.sqlite`) and the daily copies (`state-YYYY-MM-DD.sqlite`) do not.
3. **The refusal:** `conflict`, reason `state_elsewhere`, before L3's move and in both modes, so it also comes before `team_no_admin`.
   - The text names both folders. The details are `path` (today's data folder), `found` (the folder that holds the state), `source` (`recorded` or `default`) and `command`.
   - The hint says to stop `archiwista serve` and every `archiwista` command, then to run `command`. That command is one `mkdir -p` and one `mv`, with shell-quoted paths, of exactly those entries of the previous folder that exist: `state.sqlite` with its `-wal` and `-shm` and, from a 0.8 layout, `index.sqlite` with its sidecars, `jobs/`, `previews/` and `cache/`.
   - The next start's L3 then carries the index, the job logs and the caches on into `state_dir` and `cache_dir`. So the session tokens, the job history and the caches stay.
   - `areas/` and `work/` stay where they are: `config.toml`, jobs and kept plans name the areas' files by absolute path (L1), and `work/` is scratch.
   - When today's folder already holds one of those entries, the hint names it and gives no command.
   - The hint also says how to start with an empty state on purpose: rename the old file.
4. **A refusal, not a move of its own.** A move would carry a person's only accounts on the strength of a path guess, such as a test's `nogat.toml` beside the real default folder, or a second deployment under another `XDG_CONFIG_HOME`. It could also carry them into a folder on a share where SQLite cannot write (L6). The refusal costs one command, and the person sees it.
5. **A fresh install** (no `state.sqlite` in any of these folders) starts as today: `archiwista serve` creates the state and writes the record.

### `GET /api/v1/server`

| # | Decision |
|---|---|
| S1 | **The document.** `GET` (and `HEAD`) `/api/v1/server` answers `nogat-server/1` with one entry: `{"schema": "nogat-server/1", "services": [{"tool": "archiwista", "version": "0.9.0", "api": {"1": "/api/v1"}, "capabilities": [...], "gui": "..."}]}`. `version` is the one `/health` reports (`importlib.metadata.version("archiwista")`). `api` is a relative reference (AGI-6.9). `gui` is the `archiwista` entry of `[nogat.gui]` when set, else `/`. `capabilities` use Archiwista's own words, each only when served (question 9): `stores`, `map`, `previews`, `projects`, `jobs`, `schedule` and `commands` (the producers' catalogs, run as jobs), plus `stations` only while the Obserwator plugin is available. No `instance`, `terms`, `attribution` or `terms_notice`. |
| S2 | **No session, in either mode** (`security._is_public`, as `GET /session/methods`). Every other rule of a request still applies: in team mode TLS or a trusted proxy, `Host`, and `Origin`. Latarnik and Goniec read it before a sign-in, and it gives away no data. |
| S3 | **The copy and its checks.** `schemas/nogat/server-1.schema.json` is copied byte for byte from `std-1.9` (last changed in `d18e117`; SHA-256 `6ff125d7af03ee4a943b37f747237d78d67c52f1f54ed8f571f7b8edcce57936`) and recorded in `schemas/nogat/README.md`. A contract test validates the answer against it, and the OpenAPI document lists the route. Archiwista has no command catalog, so AGI-6.7's `/api/v1/commands/list` does not apply (AGI-6.1). |

### `--lang`

| # | Decision |
|---|---|
| C1 | **A global option** `--lang {pl,en}`, accepted before and after the command (`archiwista --lang en doctor`, `archiwista doctor --lang en`), as `--verbose` and `--quiet` are. It wins over `lang` of `nogat.toml` (`[archiwista]`, then `[nogat]`); Polish is the default. `cli.main` reads `--lang` from the arguments before it builds the parser, because the help is rendered in the running language. |
| C2 | **What it changes.** The help, the usage errors, every text a command prints for a person (the doctor's included) and the line before an error document. It does not change `--json` output or the error document (English, AGI-9.2), the API (`Accept-Language`), the interface (Polish), or the texts a job or a scan stores while it runs (Polish; the AGI-6.4 entry of `CLAUDE.md` stays). No `ARCHIWISTA_LANG` variable: the option serves one command, and `nogat.toml` stays the one file of a host (DEV-18.7 part 3). |

### The local session (added 2026-12-14)

| # | Decision |
|---|---|
| T1 | **Kept in the local state.** In local mode (no `[team]`), `SessionStore` keeps its sessions in a new table `sessions` of the index (`<state_dir>/archiwista/index.sqlite`, on a local disk, beside `session_tokens`), so a session survives a restart of the server. The details follow this table. |
| T2 | **No idle end** (the choice: none, as recommended). In local mode a browser session (`local_owner`) has neither an idle timeout nor a longest life, and `SESSION_IDLE_TIMEOUT` goes. The alternative, a cap of 30 days after the last request, is not built. |
| T3 | **Unchanged** (ADR-012 errata 1 and 2): the startup token in the address's fragment, single-use and valid 10 minutes; the header `X-Archiwista-CSRF` in every `/api` request, reads included, its token given only by `POST /session` and kept in `sessionStorage`; the `Host`, `Origin` and `Sec-Fetch-Site` rules; `127.0.0.1` only; the cookie's attributes. |
| T4 | **Team mode unchanged** (ADR-046): sessions in memory, 8 hours without a request, 7 days at most, and a restart signs everyone out. `SessionStore(team=True)` takes no index and writes nothing to `sessions`. A start in team mode empties the table, so no local session outlives a switch to team mode. |

The table and its use (T1):

- **Why the index.** The table is an addition within version 1 (ECO-085, `_ADDITIONS`): the index keeps its number, and 0.8 ignores the table on a rollback (L7). Not `state.sqlite`, for two reasons:
  - it lies under `data_dir`, on Magazyn on the share `[nogat]`, and in its daily copies (L5);
  - its schema changes only by a migration, which 0.8 refuses.
- **A row** holds the SHA-256 of the session id (the key) and of the CSRF token, never either secret. It also holds `principal_id`, `kind`, `label`, `created_at`, `expires_at` (`NULL` for none), `issued_at`, `method`, `generation`, `client`, `user_agent` and `last_seen_at`.
- **Reads and writes.** The server loads the live rows at start and writes through: a new session, an end, and `last_seen_at` at most once a minute. Requests read memory, as now.
- **The CSRF check** compares the SHA-256 of the header with the row's, in constant time. `GET /sessions` marks `current` by the hashes.
- **The end of a session.** A local browser session ends on „Wyloguj” (`DELETE /session`), when it is ended in the session list (`DELETE /sessions/{label}`), when the owner's sessions are revoked, or when the browser drops its cookie at the end of its session (unchanged).
  - Rows of browsers closed since stay until ended in the list, one per startup address opened.
  - An agent's session still ends 12 hours after its start, restart or not, and `archiwista token --revoke-all` still ends them all. Expired rows are deleted at start and whenever a session is created, as the memory store prunes now.
- **An index rebuild** (another version) empties the table: the owner opens the address again, as the tokens already require.
- **What a person sees.** After a restart an open tab goes on, and a new tab takes the token from an open one (`BroadcastChannel`). After the browser is closed, the address from the terminal or from `archiwista token` opens a new session, as now. The port must stay the same (`port`, 8090 by default), since `sessionStorage` belongs to the origin.

### The incremental scan interval (added 2026-12-14)

| # | Decision |
|---|---|
| I1 | **The cost.** An incremental scan lists every known directory. On spinning disks its time therefore grows with the directories, not with what changed. A wait of 5 minutes after a 14-minute scan kept Magazyn's two disks busy about 75 % of the time (Facts). |
| I2 | **The default** (question 11, open; as recommended). The wait after a store's incremental scan is the longer of two: `scan_interval_local_min` (`scan_interval_share_min` on a share), and 4 times that store's last incremental scan; at most 24 hours. The details follow this table. *Alternative:* a plain default of 60 minutes for both settings. |
| I3 | **What a person reads.** The settings' descriptions (`config.py`, `api/models.py`, the OpenAPI document) call the value the shortest wait. USAGE gets a part under „Store” on the scheduled scans, as given after this table. SPEC 4.4's triggers and the scheduler's docstring follow. |

The adaptive wait (I2):

- The settings keep their defaults, 5 and 15 minutes, which become the shortest wait.
- Scans then keep a store's disks busy at most a fifth of the time (a scan of d minutes, then a wait of at least 4d).
  - Magazyn's 14 minutes give 56, so the author's 60 stays the wait there.
  - A small store on an SSD is still scanned every 5 minutes.
- The duration is that of the last succeeded incremental scan, from its job's `started_at` and `finished_at`; `ScanHistory` gains it.
  - A full control scan does not count: it reads more, and `full_scan_interval_h` sets its rhythm.
  - A store with no measured scan waits the setting.
- The factor 4 is a constant, not a setting. `own_scan` keeps `scan_interval_local_min`.

USAGE's part on the scheduled scans (I3) says:

- what an incremental scan reads, and why its time follows the directories;
- Magazyn's measurement, as an example of the cost: 14 minutes, about 190 random reads a second, and the disks busy 75 % of the time with 5 minutes;
- the rule of I2;
- when to raise the value (disks that other work needs, a share over a slow link) and when to lower it;
- that a job of Archiwista and „Odśwież” still scan at once (SPEC 4.4).

### The GUI

The tokens come first, so that the corners and the form are styled once.

| # | Decision |
|---|---|
| G1 | **`tokens.css`** is copied byte for byte from `std-1.9` (`design/tokens.css`, last changed in `f2000f4`, SHA-256 `5dc0a5861f5be8c70fe472fb4217f8901ed5cdb9a0c4b43b86c8d16192a46b4c`) as `web/nogat/tokens.css`. It is listed in `web/nogat/nogat.json` with `from` and `sha256`, the commit named there, since a comment in the file would change its bytes. `index.html` and `guide/index.html` link it before `styles.css`. |
| G2 | **One palette.** Archiwista's own variables take the tokens' names in every stylesheet and module, with no aliases: `--panel` → `--surface`, `--panel-2` → `--surface-2`, `--accent-2` → `--accent` (`--accent-hover` on hover), `--local` → `--info`, `--local-bg` → `--info-bg`, `--radius` → `--radius-lg`, `--mono` → `--font-mono`. The 251 colour literals become tokens, and so do the 312 font sizes (`--text-xs` to `--text-xl`), the radii (`--radius-*`) and the control heights (`--control*`). The map's data colours become Archiwista's own variables, one block of `styles.css` with a light and a dark value each: footprints, grid cells, area, sheets, preview outlines, features, and the stations' shapes and five coverage fills. The map reads them when it builds its style and again when the theme changes. Spacing stays in px on the 4 px grid (question 8). |
| G3 | **The dark theme.** `index.html` loses `data-theme="light"`. `/static/theme-init.js`, first in `<head>` (CSP `'self'`), sets `data-theme` from `localStorage` `theme` before the first paint. A button in the top bar right of „Aplikacje” (DEV-15.4 puts the app menu left of the theme switch) cycles „Motyw: systemowy”, „jasny” and „ciemny”, kept in the browser only (question 7). On a change the map repaints its vector base map (`repaintMaplibreBasemap`) and its data layers. MapLibre's zoom and extent buttons and its scale take the tokens; [17](2026-12-13-archiwista-0.9.0/17-map-tokens-dark.webp) shows them unreadable without that. The charts (Nogat's chart module, A-ADR-060) are checked in both themes. |
| G4 | **The mark.** The top bar shows the kit mark `nogat/marks/archiwista.svg` at 24 px and the name „Archiwista” in `--tool-archiwista`, instead of the indigo stack (DEV-15.3; [16](2026-12-13-archiwista-0.9.0/16-map-tokens-light.webp)). |
| G5 | **The guide** (`/guide`) takes the tokens and the dark theme (the 15 literals of `guide.css`). |
| G6 | **The map's corners** (DEV-15.19, ECO-103, Nogat plan A1). The corner layout is given after this table. `map/legend.js` loses its own card, its fold and `.legend-basemaps`, and `tests/fixtures/basemap_pages.py` follows. |
| G7 | **The comparison** (`?view=compare`): the same corners on its stage, one legend and one control; a choice draws both maps and is kept as the main map's choice is (question 6). |
| G8 | **On a phone** the kit decides: the legend opens folded, the dialog is a sheet ([13](2026-12-13-archiwista-0.9.0/13-map-phone-proposed.webp), [19](2026-12-13-archiwista-0.9.0/19-map-phone-basemap-sheet.webp)). At the first view the open credit covers the folded legend ([20](2026-12-13-archiwista-0.9.0/20-map-phone-start-credit-over-legend.webp)), handled by question 10. |
| G9 | **The producer's entry for the form** (DEV-15.17, ECO-093). `GET /api/v1/commands/schema?producer=…&command=…` answers the producer's `<producer>-commands/1` document of one command, in the request's language. It comes through a new optional capability of the source interface, `CommandSchemaAdapter.command_schema(command, lang)`: Kartograf's adapter calls `command_schema(name, form=True)`, Obserwator's `command_schema(name, lang=…)`. A plugin without it answers `422 unsupported`. A contract test validates the answer against the copied `schemas/nogat/commands-1.schema.json`. |
| G10 | **„Polecenia producenta”.** Archiwista's select „Polecenie” stays (the store's producers may offer more than one command). Under it stands `<nogat-command-form paths="hidden">` of the chosen command: `format` is bound to `POST /commands/format` with the store (G12) and `parse` to `POST /commands/parse`. „Zaplanuj…” stays Archiwista's own button. It reads `form.options`, asks `POST /commands/validate`, puts a refusal under its field (`form.showError(problem)`, `details.option`) and opens the plan window as today. |
| G11 | **The schedule's entry form.** „Producent” and „Polecenie” stay. The paste box, „Wczytaj” and the option fields give way to the kit's form, whose own „Wklej polecenie” uses `parse`. „Edytuj” fills it with `form.options = entry.options`, and the server's refusal of a save stands under its field. |
| G12 | **`POST /commands/format` takes an optional `store`**, as `validate` does. The line then names that store's root, so the form's line is the one the run will use; without it the producer writes its own default root ([14](2026-12-13-archiwista-0.9.0/14-store-commands-proposed.webp) shows the test's stand-in root). The schedule passes the entry's `store`. |
| G13 | **Deleted with the cutover:** `OptionField`, `callOptions`, `listItem` and `shown` of `views/store-commands.js`, the schedule's paste code, and their CSS. `GET /commands` stays: it lists the commands with `store` and `check`. |
| G14 | **Gaps the prototype shows** (question 5). The fixes belong to the producer and to the kit (ECO-093: a new form feature goes into the kit first), not to Archiwista. The list follows this table. |

The map's corners (G6):

- **Top-right:** `maplibreBasemapControl(switcher)` with today's `<nogat-basemaps>`. Local mode keeps the choice in the browser; team mode uses `remember="none"` and the account's preference through `PUT /preferences`, as now. With no entry, offline included, there is no button.
- **Bottom-left:** `maplibreLegendControl` with `<nogat-map-legend storage-key="archiwista/map-legend">` and these parts:
  - `files` („Pliki w magazynie”: footprints, grid cells, a year layer's outlines);
  - `previews` (one per preview on the map, `data-wide` where its legend needs room);
  - `stations` (shapes, the fills of „Kolor punktów” and clusters, Archiwista's SVG symbols as rows);
  - `area` („Obszar”);
  - `sheets` („Siatka godeł”);
  - `offline` (only the note „Tryb offline: bez podkładu i bez zapytań poza Archiwistę.”).
- **Bottom-right:** unchanged (zoom, „Pokaż cały zasięg danych”, scale, the credit).
- **Top-left:** the year buttons stay.

The gaps (G14):

- Obserwator's `store sync` states its exactly-one rule as `alternatives: [["plan"], ["datasets"]]`, not commands-1's command-level `one_of`. With `plan` hidden as a path, `datasets` therefore lands under „Opcje dodatkowe” instead of being required.
- The kit shows a list of more than 8 allowed values as a text field (`CHECKBOXES_MAX`). The 25 datasets become keys to type, where today's form ticks Polish titles; today's titles come from Archiwista's adapter, out of Obserwator's `datasets()`.
- Obserwator's options carry no `section` and no Polish title. The labels are option names, as they are today.

## Steps

L, S and C are independent of each other and of the GUI. G1 comes before G2 and G3. D follows the code, then R, then M. T, L8 and I (added 2026-12-14) are independent of each other and come before R, each with its own documents; I waits for question 11.

| Step | Content | Main files | Check |
|---|---|---|---|
| P0 | On approval: GitHub issues labelled `request` (DEV-17.5): to Obserwator (`store sync`: command `one_of`, the datasets' titles in `i18n.pl`, `section`), and to Nogat (kit: a list of more than 8 allowed values as a checkbox list with a filter and the values' meanings; the phone's open credit over the folded legend) | | the issue numbers in Results |
| L | L1 to L7 | `config.py`, new `local_state.py`, `cli.py`, `api/dependencies.py`, `jobs/protocol.py`, `owndata/reader.py`, `sandbox.py`, `server.py`, `app.py`, `doctor.py`, new `state/backup.py`, `admin.py` (`state backup`), `messages/` | tests below; the move measured on a copy of a real index across file systems |
| S | S1 to S3 | new `api/server.py`, `security.py`, `api/docs.py`, `schemas/nogat/` | tests below |
| C | C1, C2 | `cli.py`, `messages/cli.py` | tests below |
| G1 | G1 to G5: tokens, palette, dark theme, mark, guide | `web/nogat/tokens.css`, `nogat.json`, `index.html`, new `theme-init.js`, `styles.css`, every view's CSS, `map/style.js`, `map/stations.js`, `map/canvas.js`, `map/compare.js`, `shell.js`, `guide/` | tests below |
| G2 | G6 to G8: the map's corners | `map/legend.js`, `map/canvas.js`, `map/compare.js`, `map/map.css`, `views/map.js`, `views/compare.js`, `map/previews.js`, `map/stations.js` | tests below |
| G3 | G9 to G14: the command form, after P0's answers (question 5) | `sources/protocol.py`, both adapters, `services/commands.py`, `api/commands.py`, `api/models_commands.py`, `views/store-commands.js`, `views/schedule.js`, `web/src/api.js` | tests below |
| T | T1 to T4: the local session kept in the index, without an idle end | `security.py`, `index/schema.py` (`sessions`, `_ADDITIONS`), `app.py`, `api/session.py`, `api/sessions.py`, `server.py`; ADR-012 erratum 6 (T1 to T4), SPEC 10.1, USAGE („Session”), AGENT_API, ARCHITECTURE, CHANGELOG | tests below; a real `archiwista serve` restarted under an open tab |
| L8 | L8: no empty state beside an old one, before L3's move | `local_state.py`, `cli.py`, `server.py`, `doctor.py`, `messages/`; A-ADR-067 erratum 1, USAGE („Updating to 0.9.0”, „When something does not work”), CHANGELOG | tests below; Magazyn's case replayed under a temporary `XDG_DATA_HOME` |
| I | I1 to I3, after question 11 | `jobs/scheduler.py`, `jobs/supervisor.py` (`ScanHistory`), `config.py`, `api/models.py`; SPEC 4.4, ARCHITECTURE, USAGE (the setting and its cost), CHANGELOG | tests below |
| D | A-ADR-067, new (local state under `state_dir`, the state's daily copy, the move and its rollback) and A-ADR-068, new (Nogat's visual identity in Archiwista: tokens, data colours, theme switch). Errata: A-ADR-054 (kit 1.5.0's corners and command form in use), A-ADR-061 (the switcher leaves the legend), A-ADR-065 (the schedule's form), A-ADR-034 and A-ADR-024 (the commands-1 document, the new capability), A-ADR-046 (`/server` without a session), A-ADR-053 (`--lang`). Also SPEC (6, 9, 10), ARCHITECTURE, USAGE („Updating to 0.9.0”: the move, rollback, the backup, `--lang`), AGENT_API, `CLAUDE.md` (DEV-15.3, DEV-15.17, DEV-15.19, AGI-6.7, the CLI half of AGI-9.2 and the index half of DEV-18.2 and DEV-18.7 dropped), CHANGELOG, PROGRESS. The guide's 13 pictures are taken again in the new look (`ARCHIWISTA_SCREENSHOTS`), and its slides on the map and the schedule are rewritten. | | review against the code |
| R | `scripts/gate.sh`; merge into `develop`; release 0.9.0 with the author's approval, in Nogat's next release round | | the gate's log, CI on `develop` |
| M | Magazyn: the upgrade (below), with the author | | the doctor, sessions kept, the first daily copy |

## Magazyn after 0.9.0

With the defaults (question 3 may move `state_dir` and `cache_dir` onto the pool):

```text
/magazyn/data/nogat/                  ZFS dataset, Samba share [nogat], the backup's scope
├── kartograf/  obserwator-raw/  obserwator/  projects/
├── archiwista/                       state.sqlite, areas/
└── backup/archiwista/                state-YYYY-MM-DD.sqlite, 30 days (L5)
~/.local/state/nogat/archiwista/      local disk, neither shared nor backed up
├── index.sqlite  jobs/  work/  logs/
~/.cache/nogat/archiwista/            local disk (question 1)
└── previews/  cache/
```

Effects:
- Session tokens leave the share together with the index.
- Nothing of Archiwista's is written over SMB.
- Units and scripts name no directory (DEV-18.7 part 3), so the runbook's backup unit of step 9 is no longer needed.

The upgrade, outside Obserwator's night (01:15 to 06:15) and with no job running:

1. Check the free space where the state and caches will lie: the index is about 2 GB on the old instance, and the preview cache is limited to 20 GB. With question 3 on the pool, create the directories and add `state_dir` and `cache_dir` to Magazyn's `nogat.toml`.
2. Copy the state once by hand (`sqlite3 … ".backup …"` into `backup/archiwista/`), because `archiwista state backup` arrives with 0.9.0 itself.
3. Install 0.9.0 beside 0.8.0 (as `app-073` and its successor were), stop the unit, point it at the new app, and start it. The first start moves the files (L3), and the record names the time it took.
4. Check:
   - `archiwista doctor` reports no note of a pending move and no share error, and names the backup folder;
   - the GUI opens without a new sign-in;
   - the job history is there;
   - after 04:30 the first `state-YYYY-MM-DD.sqlite` exists;
   - the runbook's `archiwista-backup.timer`, if it was enabled, is disabled.
   - `config.toml`'s `scan_interval_local_min = 60`, set by the author on 2026-12-14, stays; with I2 it is the shortest wait.
5. Rollback is L7 with the unit pointed back at 0.8.0.

## Release 0.9.0

- **Version.** 0.9.0, a minor from `develop`, which by then carries `0.9.0.dev0` (the author's decision 3 of 2026-12-13; REL-1.1).
- **People see** a new look: the tokens, the navy accent, the dark theme with its switch and the kit mark. They also see the map's corners (one legend, „Podkład mapy”) and one command editor in „Polecenia producenta” and the schedule.
- **Administrators see** the files moved on the first start, the daily copy of the state, the doctor's new lines and the refusal of SQLite on a share.
- **Agents and clients get** `GET /api/v1/server` without a session (Latarnik, Goniec), `GET /api/v1/commands/schema` and `store` in `POST /commands/format`.
- **On the command line** `--lang`, and `archiwista state backup`.
- **Added on 2026-12-14.**
  - In local mode a session survives a restart of the server and has no idle end. The startup token, the CSRF header, the `Host` check and `127.0.0.1` are as before, and team mode is unchanged (T).
  - A data folder without `state.sqlite` while a previous one holds it is refused by the server and every command, with `conflict` `state_elsewhere` and the command that moves the state. A fresh install still starts with a new state (L8).
  - A store's scheduled incremental scans wait at least 4 times its last scan, if question 11 is answered as recommended. `scan_interval_local_min` and `scan_interval_share_min` become the shortest wait (I).
  - Compatibility: the index gains the table `sessions` within version 1, which 0.8 ignores; local sessions end on a rollback, as they did on every restart. `state_elsewhere` is a new reason of `conflict`.
- **Compatibility.** The API and the command line only gain things. The index keeps version 1 and the state schema keeps 1, and nothing changes in the project file (`archiwista-project/1`), `config.toml` or the job protocol (version 1). The source interface gains an optional capability, which a plugin without it is free to lack. A rollback to 0.8.x is supported (L7).
- **Dependencies.**
  - Kartograf `v0.12.0` and Obserwator `>=3.10.0` as in 0.8.0, unless Obserwator's answer to P0 comes in a release that 0.9.0 then pins (REL-5.6).
  - Kit 1.5.0 as copied, or the kit release that answers P0.
  - `tokens.css` and `server-1` from `std-1.9`; no new Python dependency.
- **Deviations closed** in `CLAUDE.md`: DEV-15.3, DEV-15.17 (unless question 5 moves G3), DEV-15.19, AGI-6.7, the command line's half of AGI-9.2, and the index's half of DEV-18.2 and DEV-18.7.
- **The guide.** All 13 pictures are taken again, because the look changes in each.

## Tests

- **Local state, unit:**
  - `AppPaths` (with and without `state_home`, `backup_dir`, the default `cache_home`);
  - the parsing of `/proc/self/mountinfo` (a `cifs` mount with and without `posix`, `smb3`, nested mounts, a path under the longest prefix);
  - the backup's naming and pruning (only its own pattern; the archived copy kept).
- **Local state, integration:**
  - the move on one file system and across file systems (a rename that fails with `EXDEV`);
  - a session token valid before the move and after it;
  - the job history and logs after the move;
  - the refusal while a supervisor holds an owner lock, and while another connection holds the old index (nothing moved);
  - `no_space`;
  - a `.partial` left by a crash, and an old index beside a moved one;
  - `doctor`'s lines and its share error on a fake mount table;
  - `serve` refusing a state on a share;
  - the daily copy (written, `quick_check` passes, mode `0600`, 30 days kept) and `state backup`.
- **Local state, the real start:** `tests/fixtures/perf_server.py`'s real `archiwista serve` with `XDG_STATE_HOME` keeps the index there.
- **`/server`:**
  - a contract test validates the answer against `server-1`;
  - integration: no session in local or team mode, `HEAD`, `gui` from `[nogat.gui]` and `/` without it, `stations` only with the Obserwator plugin;
  - the OpenAPI entry.
- **`--lang`:** the help, a usage error and a refusal's line in English and in Polish, before and after the command; `--json` and the error document English either way; `--lang` beating `nogat.toml`.
- **Tokens and theme:**
  - contract: `web/nogat/tokens.css` equals its record in `nogat.json` (`test_vendor_integrity`);
  - contract: no colour literal in `web/` outside `nogat/`, `vendor/` and the data-colour block of `styles.css`, and no `font-size` in px outside it;
  - e2e (Chromium), under `color_scheme="dark"`: the tokens' `--bg`, `data-theme` set before the first paint, the switch kept across a reload, the map repainted, the guide dark;
  - the contrast of the data colours against the map's background in both themes.
- **Corners, e2e** (adapting `test_basemap.py`, `test_map.py`, `test_map_previews.py`, `test_stations_map.py`, `test_groundwater_stations.py`, `test_preferences.py`, `test_compare.py`, `test_acceptance_v02.py`):
  - the button top-right opens the dialog, a choice draws the base map (`pixel`), Esc and a click outside close it, and the focus returns;
  - team mode saves the account's preference;
  - offline there is no button and the legend shows the note;
  - the legend bottom-left with its parts, its fold kept under `archiwista/map-legend`;
  - at 390 px the legend is folded, the sheet works, and the legend is reachable at the first view (question 10);
  - the comparison.
- **Command form:**
  - integration: `GET /commands/schema` for both producers in Polish and English, `404` for an unknown command, `422` for a plugin without the capability, the document valid against commands-1; `format` with `store`;
  - e2e (`test_store_commands.py`, `test_schedule_view.py`): a value gives a line through `format`, „Kopiuj”, „Wklej polecenie” through `parse`, a refusal of `validate` under its field, „Zaplanuj…” opening the plan, „Edytuj” filled, a save refused under its field.
- **The local session (T):**
  - integration: a session started by the startup token still answers after the server is restarted on the same index, with its cookie and CSRF header; e2e (Chromium): a real `archiwista serve` stopped and started again under an open tab shows no „Wymagana sesja”;
  - a session last used 30 days and a year before (an injected clock, and a row written so) is still live;
  - an agent's session ends 12 hours after its start, across a restart too, and `token --revoke-all` ends agent sessions across a restart;
  - after a restart: no header gives `403 csrf_rejected`, and so does another session's token; a cross-site `Sec-Fetch-Site` or a foreign `Origin` is refused; „Wyloguj” ends the session; the startup token stays single-use and valid 10 minutes;
  - the table holds neither a session id nor a CSRF token in clear (each row compared with both secrets);
  - team mode: a session ends after 8 hours without a request and 7 days after its start, a restart ends it, nothing is written to `sessions`, and a start in team mode empties the table;
  - an index of version 1 without the table is completed in place (`_ADDITIONS`).
- **No empty state (L8):**
  - the refusal, in Magazyn's case: `nogat.toml` names `data_dir`, and `state.sqlite` lies in `XDG_DATA_HOME/archiwista`. `archiwista serve`, in local and in team mode, and a command that opens the state exit with `conflict` `state_elsewhere`. The text, the hint and the details name both folders and the command. Nothing is created in today's folder or in the state folder. The same with the folder recorded in `data-dir`, and `doctor` shows the error;
  - the move: the hint's command, run as printed (a path with a space included), carries `state.sqlite`, and from a 0.8 layout the index and `jobs/`. The next start keeps the accounts (team mode: the administrator signs in). L3 moves the index into `state_dir`, the session tokens and the job history stay, and `areas/` stays where it was with the scheduled areas still found;
  - a truly fresh install (no `state.sqlite` anywhere) creates the state and the record;
  - an archived `archiwista-state-…sqlite` or a daily copy does not count; today's folder already holding one of the entries gives the hint without a command.
- **The scan interval (I)**, unit tests of `plan_scans`:
  - a 14-minute scan waits 56 minutes with the setting 5, and 60 with the setting 60;
  - a 2-second scan waits 5 minutes;
  - the cap of 24 hours;
  - a full scan's duration is ignored, and a store with no measured scan waits the setting;
  - the share's shortest wait; `own_scan` unchanged.
- **Each step runs** `scripts/gate.sh` (DEV-7.6) with `TMPDIR` on a local disk, the e2e tests with every change of `web/`.

## Risks

- **Magazyn's system disk** may lack room for the index (about 2 GB) and previews (up to 20 GB) under the account's home (question 3).
- **The first start** copies about 2 GB across file systems, which delays the server by tens of seconds; step L measures it on a copy.
- **A forgotten 0.8 process** (a command left running in a terminal) blocks the move. The refusal names the cure.
- **Another account.** A command run under another account (root, for instance) has its own `state_dir` and builds its own index; this is already true of the data folder today.
- **The kit's gaps** (G14) may hold G3 back (question 5).
- **Data colours in the dark theme** need their own contrast checks. The map's literal colours sit in JavaScript (37 in `map/stations.js` and `map/canvas.js`), so they must move to variables before dark is usable.
- **Lato** is not installed on most Linux machines; the system face shows instead (Nogat's visual identity plan accepts this).
- **The share `[nogat]`** exposes `archiwista/state.sqlite` and `backup/archiwista/`, which hold password hashes, to the private host (question 4).
- **Taking the guide's pictures again** costs time; the e2e helpers already take them.
- **A local session without an end** (T2). A copied cookie with its CSRF token stays valid until the session is ended in the list, by „Wyloguj” or by closing the browser. Both secrets live only in the owner's browser on `127.0.0.1`, as before.
- **The refusal of L8** also stops a deliberate new data folder while the old one still holds a state; the hint says how to rename the old file.
- **Longer waits** (I2). Files written outside Archiwista into a large store reach the index later: on Magazyn up to 56 minutes, or the author's 60. A job of Archiwista still starts a scan when it ends, and „Odśwież” scans at once (SPEC 4.4).

## Open questions

Answered by the author on 2026-12-13 („Wszystko wg rekomendacji”): each of the ten as its recommendation says.

Question 11, added on 2026-12-14, is open.

1. **The caches too.** Should `previews/` and `cache/` move to `<cache_dir>/archiwista` (by default `~/.cache/nogat/archiwista`) in the same move? *Recommended:* yes. DEV-18.2 and DEV-18.7 part 1 put caches there, and today they land in the shared data folder on Magazyn. The previews are moved, not rebuilt. *Alternative:* keep today's rule (in the data folder unless `nogat.toml` names `cache_dir`) and record it as a deviation.
2. **The daily copy of the state.** Built into the server (04:30 and at start, 30 days, `archiwista state backup`), or the runbook's systemd unit with `sqlite3`? *Recommended:* built in. DEV-18.7 part 3 forbids a unit to name a data directory, the copy works the same on every host, and the doctor checks it. *Alternative:* the unit, with its path fixed to `/magazyn/data/nogat/archiwista/state.sqlite`.
3. **Magazyn's state and caches.** On the system disk (the defaults under the account's home), or on the ZFS pool outside `/magazyn/data/nogat` (a dataset of their own, neither shared nor backed up, named by `state_dir` and `cache_dir` in Magazyn's `nogat.toml`)? *Recommended:* on the pool, unless the system disk has at least 30 GB free. The author knows Magazyn's disks.
4. **Hiding the state on the share.** Should the share `[nogat]` hide `archiwista/` and `backup/archiwista/` from the private host (Samba `veto files`)? *Recommended:* yes. Nothing on the private host reads them, they hold password hashes, and the session tokens leave the share with 0.9.0 anyway.
5. **The command form's gaps** (G14). *Recommended:* file P0's requests now (Nogat's kit: a filterable checkbox list with meanings; Obserwator: `one_of`, the datasets' titles, `section`). Ship G3 in 0.9.0 only with the kit's checkbox list. Without it, move G3 to 0.10.0 and keep DEV-15.17 recorded. *Alternative:* ship G3 with the text field (a person types `pl.imgw.hydro_daily`).
6. **The comparison.** Should the comparison get the same corners, with one legend and one „Podkład mapy” on its stage, though today it has its own legend and no switcher? *Recommended:* yes (DEV-15.19 binds every map); a choice draws both maps and is kept as the main map's. *Alternative:* the legend only, with no switcher in the comparison.
7. **The theme switch.** A button in the top bar („systemowy”, „jasny”, „ciemny”) kept in the browser only, in team mode too? *Recommended:* yes, as debever.pl and Nogat's design do; the regulamin already names „układ widoków”. *Alternative:* an account preference in team mode (`PUT /preferences`).
8. **Reading DEV-15.3** („no colour, font or size outside its tokens”). „Size” would mean type sizes, radii and control heights, while spacing stays in px on the 4 px grid. The map's data colours would be Archiwista's own variables in one block, light and dark. Lato would not be vendored. *Recommended:* as written. *Alternative:* spacing tokens too (`--space-*`), which means a larger change.
9. **What `/server` says.** *Recommended:* `capabilities` `stores`, `map`, `previews`, `projects`, `jobs`, `schedule`, `commands`, and `stations` with the Obserwator plugin. No `attribution` or `terms_notice`: they would name every provider of the stores to anyone, and the lines belong with the data answers. No `instance` or `terms`, as Archiwista serves no regulamin.
10. **The phone's first view** ([20](2026-12-13-archiwista-0.9.0/20-map-phone-start-credit-over-legend.webp)). *Recommended:* Archiwista's stylesheet keeps the bottom-left corner above the open credit, and the finding goes to Nogat as part of P0, since Obserwator's GUI has the same corners.
11. **The default wait between incremental scans** (I2; open, the author's decision). *Recommended:* adaptive.
    - The wait after a store's incremental scan is the longer of `scan_interval_local_min` (`scan_interval_share_min` on a share; defaults 5 and 15 minutes) and 4 times that store's last incremental scan, at most 24 hours.
    - It fits a small store on an SSD and a large one on HDDs without tuning, and scans keep the disks busy at most a fifth of the time. On Magazyn it gives 56 minutes, under the author's 60.

    *Alternative:* a plain default of 60 minutes for both settings. It is simpler, but a small store shows files written outside Archiwista up to an hour later. A store whose scan takes more than 15 minutes still keeps its disks busy more than a fifth of the time.

## Results

Built on `develop` from the plan's merge `91e28e6` (CI 49128893443 passed) in four topic branches, each merged after the parent agent's review; 0.9.0 is not released, which waits for the author's approval in Nogat's next release round.

- **P0** (DEV-17.5): Nogat [#5](https://github.com/Daldek/Nogat/issues/5) (the kit's command form: a list of more than 8 allowed values as a checkbox list with a filter and the values' meanings), Nogat [#6](https://github.com/Daldek/Nogat/issues/6) (on a phone the open credit covers the folded legend at the map's first view) and Obserwator [#20](https://github.com/Daldek/Obserwator/issues/20) (`one_of`, the datasets' meanings, `section`).
- **S and C** (`feature/server-and-lang`, merged as `24e1777`): `GET /api/v1/server` and `--lang`; develop's CI 49147012438 passed. Its full gate was OOM-killed at 41 % in the agents' 3 GB scope and then passed in parts: tests 3,274 passed, e2e 332 passed.
- **G1** (`feature/tokens-dark-theme`, merged as `a0998f8`): G1 to G5, [A-ADR-068](../decisions/0068-nogat-visual-identity.md); the branch's CI 49141109714 and develop's 49153461587 passed; parts: tests 3,278, e2e 336. The browser keeps the theme under the kit's `nogat-theme`, not the plan's `theme`.
- **L** (`feature/local-state`, merged as `eabf69c`): L1 to L7, [A-ADR-067](../decisions/0067-local-state-under-state-dir.md); the branch's CI 49141107627 passed (Python 3.12: 3,611 passed, coverage 93.73 %), develop's CI 49161661179; parts: tests 3,307, e2e 332. The move measured on a copy of a 1.80 GB index from an SSD to an HDD: 355 to 475 s in a 2 GB cgroup and 398 s in 3 GB, of which the copy took 12 to 14 s and `PRAGMA quick_check` 334 to 384 s.
- **G2** (`feature/map-corners`): G6 to G8 and the guide's 13 pictures taken again, [A-ADR-054](../decisions/0054-nogat-gui-kit.md) erratum 13 and [A-ADR-061](../decisions/0061-nogat-shared-base-maps.md) erratum 2; the branch's CI 49141142899 and 49153667844 passed; parts: lint, mypy, tests 3,278 passed, e2e 337 passed. Two choices of the slice: the legend has a part `own` for „Dane własne”, which the corner list leaves out, and the comparison's controls stand in corners of its stage, over both maps. Question 10 is a lift of the bottom-left corner by an open credit of two lines (54 px).
- Every branch after S and C ran the gate in parts, without coverage, because the full gate was OOM-killed; CI gave each branch the full run with coverage.
- **G3** (G9 to G14, the command form) moves to 0.10.0: neither Nogat #5 nor Obserwator #20 is done, so DEV-15.17 stays in `CLAUDE.md` (question 5).
- **Added on 2026-12-14** (DEV-17.5): Obserwator [#22](https://github.com/Daldek/Obserwator/issues/22) (`config show` walks the whole raw root and data root for `size_bytes`, which took many minutes with the raw root on an SMB share).

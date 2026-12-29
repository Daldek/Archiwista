# Changelog

Notable changes of Archiwista by release. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the version
numbers follow [SemVer](https://semver.org/). Before v1.0 the HTTP API and the
command-line interface may change.

## [0.16.1] - 2026-12-29

Update public servers to this release.

### Fixed

- A job that ends with an unexpected error names only the error's type to those who may read jobs. The error's own text,
  which may hold paths of the server, stays in the job's log.

## [0.16.0] - 2026-12-28

### Added

- **A set holds up to 60,000 versions**, was 10,000: the terrain model of a large river basin at 5 m is some
  25,000 sheets. The project file keeps its limit of 32 MB, about one such set of 60,000 sheets. Archiwista 0.15.0 and
  older cannot read a project with a set above 10,000.
- The card of a project shows the first 200 versions of a set, with „Pokaż więcej” and „Szukaj wersji”, so that a large
  set opens at once.
- API: `GET /projects/{project}?pins=N` lists the first `N` pins of each group and counts the rest in `counts`,
  `GET /projects/{project}/groups/{group}/pins` finds the others, `GET /jobs?brief=true` lists jobs without their rows of
  pins, and `POST /projects/{project}/jobs` takes `{"kind": "export", "name": "…"}`.

### Changed

- **„Eksportuj…” works in the background** and shows how many files it has copied; before, a large export kept the page
  waiting and could end with an error of the connection. The form says how much data it copies.
- **A download of the 5 m terrain model also gives the 787 sheets that GUGiK published only as lists of points.** Archiwista reads
  Kartograf 0.19 (`>=0.19.0,<0.20`), which writes them as ordinary ASC grids beside the others; the plan, the catalog,
  the map and the preview need nothing new. The metadata of such a sheet say that its data are processed and name GUGiK's archive.
- **„Sprawdź aktualizacje” of a large set asks GUGiK about 500 sheets of NMT or NMPT at once**, not one by one: 300
  sheets take 16 seconds, before some 14 minutes. „Przepnij” downloads only the sheets that have a newer version. Other
  data (orthophoto, LAZ, stations) are still asked about one by one; above 200 questions the job stops at once, says how
  many there are and waits for „Zapytaj mimo to” (`many_questions` of `POST /projects/{project}/jobs`, `--many-questions`
  at the terminal).
- A large download shows the first three messages of each kind and folds the others, and folds its list of files when it
  has more than 20.
- **Archiwista pins Obserwator 3.19.0** (`>=3.19.0,<4`): one failed file no longer costs the whole current reading of
  ČHMÚ's water levels; 3.18.0 and older are reported incompatible.
- „Dodaj do projektu…” of a year layer on the map takes a layer of up to 60,000 sheets; above some 5,000 it was refused
  as too large a request.
- Pinning, closing and changing a project with many versions is several times faster. When more than 1,000 versions are
  pinned at once, the mark „bez polecenia” appears only after „Sprawdź aktualizacje”.

## [0.15.0] - 2026-12-27

### Changed

- Archiwista reads Kartograf 0.18 and Obserwator 3.16 and later 3.x
  (`>=0.18.0,<0.19`, `>=3.16.0,<4`) and pins their tags `v0.18.0` and `v3.16.0`, which give what 0.14.0 asks
  of releases later than Kartograf 0.17 and Obserwator 3.15: the Polish names of options and data sets, the sizes in
  a plan and the survey work of a LAZ tile.

### Removed

- **The names `code`, `lon` and `lat` of a station are gone** from the API and from `--json`, as 0.14.0 said:
  read `station_code`, `longitude` and `latitude`.

### Fixed

- **Files as GUGiK and ČÚZK publish them keep their place among the sources.** Kartograf 0.18 writes „pliki w postaci
  opublikowanej przez GUGiK, bez zmian” for a file it only downloaded. The strip of sources shows „Źródło: GUGiK (…)” and
  „Źródło: ČÚZK, CC BY 4.0” for such files too, and `ATTRIBUTION.txt` of an export has that line beside the one of processed files.
- **Buttons and fields stay where they are while a page is still loading.** On a project's card the number of files in
  the project's area and the commands of its sets come after the card, and the buttons below moved down by a line: a
  click made at that moment did nothing, in Firefox and in Chromium. In every release since 0.3.0. The filters of the
  Catalog, the panel „Wybór” of the map, the settings, the schedule and „Dane własne” moved in the same way; they now
  show when all that stands above them is known.
- **Projects and schedules with the former names of Kartograf's options keep working.** Kartograf 0.18 no longer
  knows `bbox_crs`, `min_year`, `max_year`, `min_density` and the other names of its releases before 0.16, and a
  project's saved call with one ended in „nieznana opcja”. Archiwista reads them itself now, for good, those of
  Obserwator too; the project file and the settings are not rewritten. The project card and the schedule show the
  command line of such a call.
- An open „Źródła i warunki” stays open when the lines of other data arrive; it closed.

## [0.14.0] - 2026-12-26

### Added

- **Each file of a version kept as several can be downloaded** ([A-ADR-077](decisions/0077-a-version-of-several-files.md)): the
  catchments of CAMELS-CZ are a Shapefile, whose files are listed under „Pliki zestawu” in the metadata of the
  version. In the API, `members` of the version card and `member` of `GET /stores/{store}/versions/{version}/file`.
- **The step "U źródła" checks the Polish orthophoto and the packages of counties and voivodeships** (BDOT10k with its
  archive, BDOO, 3D buildings and trees) with a Kartograf that reports them: a later one than 0.17, which this release pins and
  which offers NMT, NMPT and LAZ as before. An orthophoto row has its pixel and colour. A row of packages says how many units have one ("częściowe · 3/4 jedn.") and its
  size; the store badge counts the format and the release that are shown. A variant without a download command is shown after those
  that have one.
- **BDOT10k is asked of its current edition and the last three years**, because a report takes at most 100 packages and all the
  releases of four counties are more. "Wszystkie lata", `archiwista availability fetch --all-years` and `all_years` of `POST
  /availability` ask of the older ones too; `since_year` of the answer says from which year a report is.
- **`archiwista availability` and `GET /availability` have `color` and `lod`**, as filters and in the rows; `vertical_crs` is null
  for data without heights, `coverage` has `units` and `of_units`.
- **A station has `station_code`, `longitude` and `latitude`** in the API and in `--json`, the names every
  tool of the ecosystem uses. `code`, `lon` and `lat` stay beside them with the same values, marked
  deprecated, until 0.15.0.
- **„Zadania” and „Dziennik” name a project by its name**, not by its folder. A project in
  `GET /projects` has `id`, the stable id of its file, which is the `target` of the log's entries.
- **The options of a producer's command have Polish names** in the Store view and in the schedule, with an
  Obserwator that gives them (`label` in `GET /commands`); 3.15 shows `datasets` or `years` as before.
- **Kartograf's data sets have Polish names** in the Catalog, on the map and on the cards, with a Kartograf that
  gives them (`name_pl`), later than 0.17. The names change with the first scan after its update.
- **The variables of stations have names, in Polish and in English**: „stan wody”, „największy przepływ, półrocze
  zimowe” instead of `H` and `Q_max@winter` in „Kolor punktów”, the filters and the timeline of the Catalog, on
  the station card, its chart and the comparison. The names are Obserwator's; the key is in the tooltip. In the
  API each variable has `name`. More than six variables are a list to choose from. „Brak danych” names up to three
  variables the station has and counts more of them.
- **A station can be named with its provider**: `--station IMGW:149190310` and
  `/stations/IMGW:149190310`, where the code alone means stations of several providers.
- **A scheduled download that failed is tried once more** an hour later, unless its next time comes sooner.
  The alert command runs when the second try fails too, cannot start or falls away.
- **A gauge's zero and a station's elevation name their height system** where the catalog gives it:
  `gauge_zero_vertical_crs` and `vertical_crs` in the API, and beside the height on the station card.
- The JSON Schema of the project file, `src/archiwista/schemas/archiwista-project-1.schema.json`, is part of
  the package. The format does not change.
- The metadata of files written by the coming releases of Kartograf is read: the provider's lines as
  `attribution` and `terms_notice`, the writer as `producer` and `producer_version`.

### Changed

- **`archiwista version list-pinned` refuses to answer when the settings name no project directory**
  (`data_error`, reason `no_project_dirs`, exit code 7) instead of printing an empty list with exit code 0.
  Its JSON has `listed_at`, the time at which the reading of the projects began.
- **The first scan of each store after the update reads all its files again**, once
  ([A-ADR-076](decisions/0076-a-renamed-key-and-one-reading-again.md)): the index takes the ids of the providers
  and the height systems of the stations. The same happens when Obserwator renames a dataset's key
  (`xx.cmems.latest` to `eu.cmems.latest`). Links, projects and schedules with the old key keep working.
- **The CSV files of the action log and of a comparison have no byte-order mark**: they are plain UTF-8. A
  spreadsheet that shows Polish letters wrongly is told the encoding when it imports the file.
- Archiwista reads Kartograf 0.17 and Obserwator 3.15 and later 3.x
  (`>=0.17.0,<0.18`, `>=3.15.0,<4`) and pins their tags `v0.17.0` and `v3.15.0`, which give the names of the variables and
  the height systems listed under Added.
- **CORINE needs the key file of a CLMS account** (Kartograf 0.17): without it a download ends before any request with
  `forbidden` and the name of the file. The preview, a picture without classes, is chosen by the format PNG; the command of a stored
  preview has it.

### Removed

- **The old names of the command line** (`archiwista project-init`, `search`, a value without its flag,
  `--bbox-crs`, `--since` …), which 0.12.0 and 0.13.0 take with a warning: they are refused as unknown.
  `--bbox` without `--crs`, and `users remove` and `groups remove` without `--yes`, are refused too. The
  table of 0.12.0 names what to write.

### Fixed

- The preview of an own file in a folder that may not be read says so (`unreadable`), not that the file is missing.
- The plan names the sizes Kartograf knows, in „Okno planu” and the API (`size_bytes`): a file of an ATOM feed or a national
  file already with the pinned Kartograf, sheets, LAZ tiles and packages of GUGiK with one later than 0.17. Every size was
  „rozmiar nieznany”.
- **A map of soil contents names the unit of its values** (`g/kg`, `cg/kg`, `pH x 10`…) in the legend, and the `README.txt` of
  an export names it with the divisor to the usual unit (g/kg divided by 10: %) and the number of cells of 0 that are areas
  without data. The unit comes from the sidecar the index already holds: no new scan. Two contents of different units no
  longer share one colour scale in a comparison.
- **The badge „pobrane” finds LAZ tiles.** A tile that names its survey work (Kartograf later than 0.17) counts by it, one
  stored before by the name of its file; the tiles need not be downloaded again. A report kept from before asks for a new
  check („Sprawdź u źródła”) first.

## [0.13.0] - 2026-12-26

### Changed

- **The map opens empty and shows what a person switches on.** „Produkt i filtry” lists the kinds of data
  as switches, with „Pokaż wszystko” above them (`show=all` in the address); a second click switches one
  off. The browser keeps the choice for the next time. A search, a unit code, „Pokaż na mapie” and
  „Pokaż wynik na mapie” of the Catalog show their files by themselves. An old link without a product
  opens the empty map.
- **Every product of Kartograf and Obserwator has one name, in Polish and in English**: in the filters, the
  lists, the cards, on the map, at the source, in „Zadania” and in the `README.txt` of an export. The page
  mixed Polish names, English ones and keys such as `nmt`; the keys are now one click away. The words of a
  soil variant are Polish too („zawartość iłu · 0–5 cm · średnia”). The names of the segments change with
  the first scan after the update. Groundwater stations are „Stacje hydrogeologiczne”.
- The API names products in the language of the request: `name` of `GET /products` (it was Polish always),
  the new `product_name` of a segment and the new `availability_names` of `GET /sources`.
- `GET /availability` answers `204` while the index has no report of the area and the product; it was `404`,
  which it stays for an unknown area or store.
- Kartograf is pinned at `v0.16.3` (0.12.0 pinned `v0.16.0`). A Czech surface model at 0.5 m can be
  downloaded again, a CORINE GeoTIFF with a key of CLMS is no longer refused, and „Sprawdź u źródła” of a large
  area takes seconds, not minutes.

### Fixed

- **On Windows a downloaded file keeps its last byte** (Kartograf 0.16.3). Kartograf 0.8.0 to 0.16.2 cut it off about
  one stored file in 256 (GeoTIFF, LAZ, GeoPackage). **If you download on Windows, look for such files once**: the
  entry [0.16.3 of Kartograf's changelog](https://github.com/Daldek/Kartograf/blob/v0.16.3/docs/CHANGELOG.md#0163---2026-12-26)
  has a script that finds them without changing anything and says how to fetch them again. Nothing to do on Linux
  and macOS.
- **On a phone the page is as wide as the screen for a person signed in too**: the account is its icon in the
  top bar. With a long name the page reached past the screen, and with it the button that closes „Filtry”.
- On a phone the comparison of stations and the chart of a station card are as wide as the screen. The chips of
  the Catalog's active filters name a dataset and its states, not their keys.
- Outlines of files over one another no longer add up to a dark colour that hides the map.
- The mark of Kartograf in the menu „Aplikacje”.
- **A download in Poland and Czechia says when the file of one country is missing**: it ends „zakończone
  częściowo”, names the country and why, and can be repeated. Until Kartograf 0.16.2 it ended as a success with
  a warning.

## [0.12.0] - 2026-12-26

### Changed

- **`NOGAT_LOG_LEVEL` and `log_level` of `nogat.toml` set the level of a command's log**, after
  `--verbose` and `--quiet` and `ARCHIWISTA_LOG_LEVEL`; a value that names no level is refused
  (Nogat AGI-3.18). `interface/cli.json` names the release that removes each old name.
- **Every command of `archiwista` is `<group> <command>` with each value after its flag**
  (Nogat AGI §3, [A-ADR-075](decisions/0075-the-command-line-follows-nogats-convention.md)). The old forms work until 0.14.0: each does what the
  new one does and names it in a warning on standard error, and `--help` lists it. Change scripts
  before 0.14.0:
  | Old | New |
  |---|---|
  | `project-init KATALOG`, `project-pin PROJEKT ZESTAW` and the other `project-…` | `project init --project-dir KATALOG`, `project pin --project PROJEKT --group ZESTAW` |
  | `projects`, `project PROJEKT`, `project-exports`, `project-check`, `share` | `project list`, `project show`, `project list-exports`, `project compare`, `project share` |
  | `search [TEKST]`, `entry MAGAZYN SLOT`, `layers` | `slot find [--query TEKST]`, `slot show --store MAGAZYN --slot SLOT`, `layer list` |
  | `version MAGAZYN WERSJA`, `version-command`, `compare REF REF`, `pinned-versions` | `version show --store MAGAZYN --version-id WERSJA`, `version command`, `version compare --a REF --b REF`, `version list-pinned` |
  | `files`, `file PROJEKT PLIK`, `snapshot`, `own-scan` | `file list`, `file show --project PROJEKT --file-id PLIK`, `file snapshot`, `file scan` |
  | `preview REF`, `preview-warm` | `preview show --ref REF`, `preview build` |
  | `reindex`, `sources`, `token`, `availability check` | `index build`, `source list`, `token create`, `availability fetch` |
  | a value without a flag (`users add ID`, `jobs show ZADANIE`, `stations show KOD`, `state import PLIK`) | `--id`, `--job`, `--station`, `--input-file` … |
  | `--bbox-crs`, `--q`, `--version` | `--crs`, `--query`, `--version-id` |
  | `--from`, `--to` (stations), `--since`, `--until` (log) | `--start`, `--end` |
  | `snapshot … --plan` | `file snapshot … --check` |
  | `--active true`, `--boundary false` | `--active`, `--no-boundary` |
  | `--role admin store_writer`, `--member a b` | `--role admin,store_writer`, or the flag again |
  `--end` of `log list` and `log export` includes its moment. A shortened flag (`--proj`) and an
  option of one value given twice are refused, and every switch has its pair (`--zip`, `--no-zip`).
  `-h`, `-V`, `-v`, `-q`, `--json` and `--lang` stand before or after the command, and
  `archiwista --version` prints the version.
- **An error of the command line names the option, not the parameter of the API**: `details` has the
  shared `reason` (`missing_option`, `wrong_type`, `out_of_range`, `not_allowed` …), the `option` and
  its `flag` (AGI-3.3) in place of `invalid_request` with a JSON Pointer, and the document names its
  `command`. Reasons that change: `confirmation_required` of `project delete` is `missing_option`,
  `backup_missing` of `state import` is `path_missing`, `invalid_log_level` is `not_allowed`, `usage`
  of `layer list` is `missing_option`. The API's answers stay, but a style or a layer that a file
  lacks has the reason `not_allowed`.
- `--bbox` needs `--crs`, and `users remove` and `groups remove` need `--yes`. Until 0.14.0 a call
  without them works as before (EPSG:4326) and warns.
- `archiwista users password` asks only at a terminal; a script without `--stdin` is refused
  (`missing_option`) where it waited.
- **A producer's call that a project file or the schedule keeps works after the producer renames a
  command or an option** (Kartograf `--bbox-crs` to `--crs`, `--min-year` to `--years`; Obserwator
  `--pace-minutes` to `--pace-min`): it is read by the producer's own old names, a file is not rewritten
  for it, and what Archiwista writes (a new call of a set, an entry saved in the interface, a job) and
  the schedule it shows have the names of the installed producer. The source interface gains the optional `RenamedCallAdapter`
  (`current_call`).
- `archiwista doctor` and `archiwista index build` take `--json`: the checks, and the finished scans as the
  `JobList` of the API.
- The copies of Nogat's error registry, `handoff-1`, `record-1` and `server-1` schemas, `nogat_interface.py`, `nogat_logging.py` and the design tokens are those of the standard in preparation (DEV-15.6); `schemas/nogat/README.md` names their commit and is the list Nogat's `sync` writes. A log record written with `exc_info=False` is no longer lost, and `interface/cli.json` lists an inherited option once.
- The code between two releases carries the development version `0.12.0.dev0` (Nogat REL-1.1); it
  called itself the last release, which it is not.
- **Polish texts of the page that a person outside the project understands.** What was a
  „sidecar” or a „slot” is „plik metadanych” and „plik”; the gaps in a station's chart, the
  first run, a comparison without two sides, a set that cannot be closed and a browser without
  WebGL2 are told in short sentences. The rectangle of the Catalog says the order of its four
  numbers. The first run no longer says that Archiwista never writes into the directories: it
  does on a person's command or by the schedule.
- The page writes units as `m³/s` and `°C` everywhere, not in the chart alone, and a small
  file has its size in B or kB everywhere (in the Catalog, on its card and in a project it was
  „0,0 MB”). The layers of a project's own data name the geometry and the types of the fields
  in Polish, as a preview does.
- „Polecenia producenta” of the Store view sets each data set beside its checkbox, as the
  schedule does; the boxes stood in the middle, above the names.
- Archiwista reads Kartograf `>=0.16.0,<0.17` and Obserwator `>=3.14.0,<4`, the releases it is written
  for, and pins their tags `v0.16.0` and `v3.14.0`. An older or a newer one is
  `incompatible`, as before.

### Fixed

- **A scan that reads the series again takes less time**, as the first one after an update does and
  every one after a new day of hourly data. The years of a variable with thousands of gaps were
  counted by walking all its gaps once for each year; now once. On a share the monthly indexes of
  an hourly series are read in parallel (`scan_threads`), as the rest of the store.
- **A stop of the server has a bound**: it waits up to 35 s for the requests under way and then ends them.
  A long download held it for as long as it ran, or until the service manager killed the server. The
  download can be resumed. [USAGE](USAGE.md), "Stopping the server".
- **What Kartograf or Obserwator refuses is said in both languages**: the error document of the command
  line is English, as documented, also where the line for a person is Polish, and the text of a pinned
  version whose call cannot be rebuilt (`command_refusal`, `version command`) follows the language of
  each reader. The index gains the column `version_calls.refusal_pl` in place; a text kept before stays
  as it is until the producer is asked again, which a new version of it causes.
- **The first previews and map tiles come sooner**: a file is given to a render process that is already
  started and has no work, before another one is started, which takes a second or more.
- **The badge „pobrane” of an availability row no longer counts a file in another height system.** A Czech tile stored in Bpv
  counted as the one in EVRF2007, whose heights differ by about 0.13 m. A file whose sidecar names no system still counts.
- The comparison of two versions no longer marks a number as different when only its writing differs, such as the NoData value
  `-9999` and `-9999.0`, or `NaN` in both.
- `HEAD` of the start page and of the user guide (`/`, `/guide`) answers as `GET` does, without the
  page; it answered `405`, also for a link checker that followed `/instrukcja`.
- A link followed while the page was still loading goes where it leads, in Firefox too: the page
  loaded itself again and the person stayed on it.
- A page whose modules do not come within 30 seconds says that it did not start, with
  „Wczytaj ponownie”; it kept its spinner for good. When they come later, the interface starts.
- The log of a job stopped just before or after its work says „Job … interrupted”, not a traceback.
- The command that installs a missing producer (`obserwator`) is right in a development version too: it
  names the commit that is installed, or the checkout; it named the tag of a release that did not exist.

## [0.11.1] - 2026-12-25

A patch with newer Kartograf and Obserwator: Archiwista's own code does not change. Downloads of Polish
orthophoto sheets and of areas in PL-2000 sheets could be wrong or incomplete with 0.11.0 and earlier.

**What to check after the upgrade:**

- **Sheets of the Polish orthophoto,** above all PL-2000 sheets of cities, may be of an older flight than
  the newest one. Kartograf's notes have one command that finds them
  ([0.15.3](https://github.com/Daldek/Kartograf/releases/tag/v0.15.3)).
- **An area in PL-2000 sheets** may lack those near the western border of a zone: run the same download
  again ([0.15.2](https://github.com/Daldek/Kartograf/releases/tag/v0.15.2)).
- **A download may now end with `broken_version`:** the stored file was damaged before, such as one cut
  short by a full disk, and was reported as good. Run Kartograf's command with `--force`
  ([0.15.1](https://github.com/Daldek/Kartograf/releases/tag/v0.15.1)).

### Changed

- **Kartograf is pinned at `v0.15.3`** (it was `v0.15.0`). The range stays `>=0.15.0,<0.16`.
- **Obserwator is pinned at `v3.13.1`** (it was `v3.13.0`). The range stays `>=3.13.0,<4`. It downloads
  station files of ČHMÚ also into a raw root that does not exist yet; the download ended with
  `store_unavailable`.

## [0.11.0] - 2026-12-25

A minor release: an anonymous read-only demo, projects that keep their history when their folder
moves, and new addresses of two things. **Before the upgrade run `archiwista state backup`**: the
first start changes `state.sqlite` and writes an `id` into every project file. Breaking changes:

- The feedback reports and the map tiles of the previews left `/api/v1/` for `/api/`; the former
  addresses answer 404.
- The OpenAPI document names its paths relative to the API's base and a job's parameter `job_id`
  (it was `job`): generate a client again. No address of the API itself changes by this.
- Kartograf 0.15 and Obserwator 3.13 are required.

### Added

- **A demo mode for anyone, without sign-in** ([A-ADR-073](decisions/0073-the-demo-mode.md)): with the table `[demo]` of
  `config.toml` (`enabled`, `project`, `set`) `archiwista serve` shows one closed set of one
  project, read only: „Mapa”, „Katalog”, „Zestaw” and the file card with its preview. There are
  no accounts, downloads, writes, jobs or schedule, and no answer names the store's place, the
  project's description, an account or another set. Off by default; without the table nothing
  changes. [USAGE](USAGE.md), "Demo mode".
- **The demo opens with a notice of the deployment's own** ([A-ADR-074](decisions/0074-the-notice-of-the-demo.md)): `notice` of
  `[demo]`, required, names a Markdown file (headings, lists, quotes, links) that every visit
  shows before the page loads anything else, and „Wersja demonstracyjna” in the top bar shows
  again. HTML in it is shown as text, and a link goes to `http`, `https` or `mailto` only.
- **A project keeps its owner, sharing and history when its folder is moved or renamed**
  ([A-ADR-071](decisions/0071-a-stable-id-of-a-project.md)). The project file has a member `id`, a UUID (still `archiwista-project/1`; an older
  Archiwista and Hydrograf read it as before), and permissions and the action log go by it. A
  new project has one; an existing one gets it when Archiwista first loads it, which adds that
  member only, keeps the file's time and leaves the file as it was beside it as
  `.archiwista-project.before-id.json`. A folder that is read only works as before, by its place.
  `archiwista doctor` names folders that share one `id` (a copy made by hand).
- **`archiwista pinned-versions [--json]`** ([A-ADR-072](decisions/0072-the-pinned-versions-from-the-project-files.md)) lists every data version the projects
  pin, once, by store and dataset, with the projects that pin it: what a copy of a store or a
  removal of old versions must keep beside the producers' current versions. It reads the project
  files and writes nothing; when one project cannot be read it lists none and names it
  (`data_error`, reason `projects_unreadable`).
- An entry of the action log has `target_path`, the directory of the project its `target` names,
  in the API, the export (the last column of the CSV file) and „Dziennik”; the entries of a
  deleted project keep the directory it was deleted from.
- The sign-in page of a team server links to the user guide („Otwórz instrukcję”).
- `tests/contract/test_openapi_contract.py` validates the whole OpenAPI document against OpenAPI 3.1 with `openapi-spec-validator` (a development dependency) and resolves every reference (Nogat AGI-6.6).

### Changed

- **`GET /api/v1/server` gives the API's base relative to the document**: `api` is
  `{"1": "../v1"}` (Nogat AGI-6.7), where `/api/v1` lost the prefix of a proxy or a mount.
  Resolve it against the address of the document; without a prefix it names the same address.
- Pinned at the release tags: Kartograf `v0.15.0` and Obserwator `v3.13.0` (Nogat REL-5.3; they
  were `v0.14.0` and `v3.12.0`). The adapters read `>=0.15.0,<0.16` and `>=3.13.0,<4` (REL-5.6),
  so `archiwista doctor` and `GET /sources` report an older one as incompatible.
- **The state database `state.sqlite` has schema 2.** The first start or command brings it up to
  date and leaves the database as it was as `state-schema-1.sqlite` beside it (mode `0600`; a
  second upgrade after a way back keeps a second copy, named with its time). An older Archiwista
  refuses schema 2; to go back, put that copy in place of `state.sqlite` with the server stopped,
  and before people can reach the server look at the sharing of every project created, moved or
  shared since the upgrade, which the copy does not know: with the default visibility `public` a
  private one is open to every account. The steps are in [USAGE](USAGE.md), "The state database's schema 2".
- The `target` of a new `project.*` entry of the action log is the project's `id`, no longer its
  directory; earlier entries stay as they were, and the filter `target` takes the directory too.
  A copy written with `archiwista state export` carries the projects' `id`s (`project_ids`); one
  written before imports as before.
- **The addresses of the feedback reports moved** out of the API to the page's own routes
  (Nogat DEV-15.22, [A-ADR-069](decisions/0069-the-gui-components-and-the-pages-own-routes.md)): `POST /api/feedback`, `GET /api/admin/feedback`, `PATCH` and
  `DELETE /api/admin/feedback/{id}`. The former ones under `/api/v1/` answer `404`, and the
  OpenAPI document no longer lists them. The page moves with them; a script that reads the
  reports, or a proxy that protects administrators' addresses, takes the new ones.
- **The map tiles of the previews moved** to the page's own routes ([A-ADR-070](decisions/0070-map-tiles-of-the-previews.md)):
  `/api/…/tiles/{z}/{x}/{y}.png` of a store version, an own file, a snapshot and a local layer. The
  former addresses under `/api/v1/` answer `404`, and the OpenAPI document no longer lists them.
  `tiles_url` of a preview and of a layer names the new address, so a client that reads it needs no
  change; the session and the CSRF header guard the tiles as before.
- **The OpenAPI document `/api/v1/openapi.json` is written anew for generated clients** (Nogat
  AGI-6.2, AGI-6.10); no address of the API changes. Its paths are relative to the API's base
  (`/slots`, not `/api/v1/slots`), which `servers` names relative to the document (`../v1`), so
  they hold behind a proxy's prefix too. The path parameter of a job is `job_id` (was `job`) in
  every `/jobs/{job_id}…`. `security` says what the server asks: the session cookie and the
  `X-Archiwista-CSRF` header together (they stood as two alternatives), and nothing (`[]`) for
  the five operations open without a session. A client generated from the document is generated
  again; one that writes `/api/v1/jobs/<id>` itself needs no change.
- On a phone every view keeps its whole name in the navigation: an administrator's further
  views („Ustawienia”, „Konta”, „Grupy”, „Zgłoszenia”, „Dziennik”) open from „Więcej”.
- „Ustawienia” is read-only from the start for a person without the role `admin`: the same
  steps with their values, without „Zapis”, and a note of whose role changes them. The form
  looked editable until the save was refused.
- On a phone the schedule's table keeps readable column widths and shows that it scrolls sideways.
- „Harmonogram” names what „Uruchom teraz” needs (the role `admin`, „zapis do magazynu” and
  offline mode switched off) to an administrator who cannot run an entry.
- Without WebGL2 the map and the comparison give a short reason in Polish and a link to the
  Catalog with the same filters; the library's English message is behind `</>`.
- A Kartograf product with the data of several countries has one name in the map's list, the
  filters and the Catalog, e.g. „Numeryczny model terenu” for `nmt` (`name` of
  `GET /api/v1/products`), whichever country's files a store holds most of. Each dataset keeps its
  own name at its variant.
- The Polish in-app guide covers station charts and comparisons, file comparisons, own
  data and snapshots, settings, and the administration views. It distinguishes team
  members' actions from those of a project owner or administrator. The guide and USAGE
  illustrations show a disposable test installation, with neighbouring map sheets
  around Kraków on OpenFreeMap.
- The examples of the API and of the stored commands name folders under `/srv/data` (Nogat DOC-1.9).
- [USAGE](USAGE.md), "Team server", lists what a reverse proxy in front of Archiwista must do, with and without a sign-in service of its own; the ready-made Caddy and nginx files are removed.
- The components of Nogat's former GUI kit in `src/archiwista/web/nogat/` are Archiwista's own code (A-ADR-069); the command form, which no page loaded, is gone.
- The server's tests run Tuga's conformance suite, a development dependency (`tests/contract/test_tuga_suite.py`).
- The copies of Nogat's error registry, `handoff-1`, `record-1` and `server-1` schemas, `nogat_interface.py`, `nogat_logging.py` and the design tokens are those of standard 1.12 (Nogat `4b96261`, DEV-15.6); `schemas/nogat/README.md` is the list Nogat's `sync` writes. A log record written with `exc_info=False` is no longer lost, and `interface/cli.json` lists an inherited option once.
- Install commands are exact (Nogat REL-5.1): the fix of an Obserwator source that is not installed
  gives the Git address with the release tag of the running version,
  `pip install "archiwista[obserwator] @ git+https://github.com/Daldek/Archiwista@v<version>"`, and
  the README clones the tag of the current release. `tests/contract/test_install_commands.py` reads
  every install command.
- The tests and the mockup's tools import only public names of Kartograf and Obserwator (Nogat AGI-7.1), which `tests/contract/test_imports.py` checks. Some of them come with the producers' releases after Kartograf 0.14.0 and Obserwator 3.12.0.

### Removed

- The unused terms template `nogat-terms*` and the link to a terms page in „Aplikacje” and in
  „Źródła i warunki”, which nothing set ([A-ADR-074](decisions/0074-the-notice-of-the-demo.md)). The providers' lines stay.

### Fixed

- `archiwista doctor` no longer warns of the mode `0440` of a TLS key that systemd gives the
  server as a credential (`LoadCredential=`, a file below `$CREDENTIALS_DIRECTORY`); any other
  key readable by other accounts is still a warning.
- The settings refuse a directory of a store that lies in a store of Koga (`koga-store.json`) or
  holds one, as with the stores of Kartograf and Obserwator (Nogat DEV-19.12).
- The account menu and „Aplikacje” open over a file card, a phone's bottom sheet and the plan
  window; an open project sheet covered their lower items.
- The product filter of the Catalog names a product as the map does; it named a family of
  stations after its largest dataset.
- The OpenAPI document of `POST /api/v1/areas` describes `geometry` by a reference that resolves; it pointed to a definition the document does not hold at that place.

## [0.10.0] - 2026-12-23

### Added

- The interface snapshot `interface/` (Nogat AGI-4.5): the command line `cli.json`, the API `openapi.json`, every route of the app of `archiwista serve` `routes.json`, the error codes `errors.json` and `calls.json`, the calls of Kartograf and Obserwator that Archiwista stores and makes (the producers' command lines its API shows as examples of a set's calls, an action and a schedule entry, Kartograf's availability report and Obserwator's `store sync` with the options Archiwista sets). `catalog.json`, `mcp.json`, `library.json` and `config.json` are absent, each with its reason in `interface/README.md`. `uv run scripts/generate_interface.py` writes it with Nogat's reference module `scripts/nogat_interface.py` (a copy), and `tests/contract/test_interface_snapshot.py` fails while it is stale.

### Changed

- Pinned at the release tags: Kartograf `v0.14.0`, Obserwator `v3.12.0` (Nogat REL-5.3);
  the declared ranges `kartograf>=0.14.0,<0.15`, `obserwator>=3.12.0,<4` (REL-5.6; were
  `>=0.13.0,<0.14` and `>=3.11.1,<4`), so `archiwista doctor` and `GET /sources` report an
  older Kartograf or Obserwator as incompatible (`source_incompatible`).

## [0.9.0] - 2026-12-19

### Added

- **A daily copy of the state database** ([A-ADR-067](decisions/0067-local-state-under-state-dir.md)): `archiwista serve` copies `state.sqlite`
  with SQLite's online backup into `<data_dir>/backup/archiwista/state-YYYY-MM-DD.sqlite` at its
  start when the newest copy is more than 24 hours old and every day at 04:30 local time, checked
  (`PRAGMA quick_check`) and with mode `0600`, and deletes its own copies older than 30 days, only
  names of that form. A failed copy is an error in the server's log, and the server goes on. A
  separate scheduled job that copied the file with `sqlite3` is no longer needed.
- **`archiwista state backup [--output FILE]`** ([A-ADR-067](decisions/0067-local-state-under-state-dir.md)) writes such a copy at once, before an
  upgrade for instance: today's `state-YYYY-MM-DD.sqlite` in the folder of the copies, or
  `FILE`.
- **The doctor's folders and checks** ([A-ADR-067](decisions/0067-local-state-under-state-dir.md)): `archiwista doctor` prints the data folder, the
  state folder, the caches and the folder of the copies, each with the setting that placed it,
  the last with the newest copy and its age. It reports as an error a folder of SQLite files on
  an SMB share where SQLite cannot write from Linux (a `cifs` or `smb3` mount without the option
  `posix`), notes files still waiting in the data folder for the move, and warns when the newest
  copy is more than two days old or missing, when the folder of the copies cannot be written and
  when the state folder has less free space than the index.
- **`GET /api/v1/server`** (Nogat AGI-6.7; [A-ADR-046](decisions/0046-team-sign-in-sessions-and-tls.md) erratum 3): what this server serves,
  as Nogat's `nogat-server/1`, answered without a session in local and team mode (also
  `HEAD`), so Latarnik and Goniec can read it before a sign-in. One service: Archiwista's
  version as `/health` reports it, `api` `{"1": "/api/v1"}`, `gui` Archiwista's entry of
  `[nogat.gui]` (else `/`) and the capabilities it serves (`stores`, `map`, `previews`,
  `projects`, `jobs`, `schedule`, `commands`, and `stations` with the Obserwator plugin). The
  schema is copied byte for byte from `std-1.9` into `schemas/nogat/server-1.schema.json`.
- **`GET /health` for uptime monitors** (Nogat AGI-6.11, standard 1.11): at the server's root,
  also `HEAD`, without a session in local and team mode, `200` with `Cache-Control: no-store`
  and `{"status": "ok", "app": "archiwista", "version": "…"}`. It reads none of the data (no
  index, state database, store or producer), so a monitor sees the server alive while a store
  is unavailable; the access log records it like any request. The interface's polled state
  stays `GET /api/v1/health`, and `GET /api/v1/server` the discovery document.
- **`--lang pl|en`** on the command line (Nogat AGI-9.2; [A-ADR-053](decisions/0053-nogat-toml.md) erratum 2), before or after the
  command (`archiwista --lang en doctor`, `archiwista doctor --lang en`): the help, usage
  errors, a command's text for a person (the doctor's too, which names the option as the
  language's source) and the line before an error document in that language, beating `lang`
  of `nogat.toml`; Polish stays the default. `--json` output and the error document stay
  English.
- **The API page `/api/v1/docs/`** (Nogat AGI-6.12, standard 1.11): the OpenAPI document drawn
  as one page, Nogat's kit page (kit 1.6.0, its `nogat-api-docs.html`, `.js` and `.css` copied
  byte for byte), in local and team mode: the operations by tag with their parameters, request
  bodies, responses and examples, a filter and links to each operation. Its files need no
  session and answer with `Cache-Control: no-cache`, an `ETag` and a CSP naming no other origin;
  the page reads `/api/v1/openapi.json` with the browser's session and calls no operation.
  `/api/v1/docs` leads to it.

### Changed

- **Kartograf is pinned by its tag `v0.13.0` and Obserwator by its tag `v3.11.1`** (were
  commits of their pending releases, REL-5.3), and the ranges the adapters read
  (`SUPPORTED_VERSIONS`, REL-5.6) start at those releases: Kartograf `>=0.13.0,<0.14` (was
  `>=0.12.0,<0.13`) and Obserwator `>=3.11.1,<4` (was `>=3.9.0,<4`), because an Obserwator
  below 3.10.1 fails against IMGW-PIB's hydro-back and one below 3.11.1 spends hours asking FMI
  for the years of stations it does not know. `archiwista doctor` and `GET /sources` report an
  older Kartograf or Obserwator as incompatible (`source_incompatible`).
- The working documents (the progress note, the plans and the measurement and acceptance
  reports) are kept outside the repository and the documentation is neutral (Nogat ECO-116,
  DOC-1.9). The screenshots the guides show moved to `docs/screenshots/`. `schemas/nogat/`
  `handoff-1.schema.json` and `server-1.schema.json` are copied again from Nogat `0eb8fef`
  (standard 1.10), whose descriptions no longer refer to plans; nothing they validate changes.

- **A new look, Nogat's** ([A-ADR-068](decisions/0068-nogat-visual-identity.md), DEV-15.3): the
  interface and the guide take Nogat's `tokens.css` (copied byte for byte from `std-1.9`):
  Nogat's off-white and navy accent instead of indigo, its type sizes, radii and control
  heights, and Lato where installed. The dark theme follows the system; „Motyw” in the top bar,
  right of „Aplikacje”, cycles „Motyw: systemowy”, „jasny” and „ciemny”, kept in this browser
  (`nogat-theme`) and set before the first paint. The maps repaint their base map and data in
  the theme's colours, the area drawn in raspberry; MapLibre's zoom buttons and scale follow the
  theme. The top bar shows Archiwista's mark at 24 px and its name in its tool colour.
- **The map's corners are Nogat's** (DEV-15.19, ECO-103): top right the
  button „Podkład mapy”, whose dialog (a sheet from the bottom on a phone) holds the base
  maps; bottom left the kit's legend `<nogat-map-legend>`, its parts „Pliki w magazynie”,
  the previews on the map, „Dane własne”, „Stacje”, „Obszar”, „Siatka godeł” and offline
  mode's note, its fold kept in the browser (`archiwista/map-legend`); bottom right the zoom
  buttons, „Pokaż cały zasięg danych”, the scale and the credit, as before. The legend no
  longer holds the switcher. Without a base map offered, offline included, there is no
  button. The comparison has the same corners on its stage: one button, whose choice draws
  both maps and is kept as the map's, and one legend. On a phone the folded legend stands
  above the credit open at the map's first view (Nogat issue #6). The guide's 13 pictures are
  taken again in the new look, and its slide „Orientacja” names the map's corners.
- `develop` carries the development version `0.9.0.dev0`. (REL-1.1)
- Archiwista follows Nogat's standard 1.9 (tag `std-1.9`, Nogat `99dbb61`); `CLAUDE.md`
  records each deviation by its requirement ID. The copies of Nogat's schemas are those of the
  tag: `error_registry.json` of the standard numbered 1.9 (`_errors.py` generated again; the
  codes are unchanged), `result-1.schema.json`, `commands-1.schema.json` and the newly copied
  `command-list-1.schema.json` with the optional `computation_version` (CMP-2.9), and
  `handoff-1.schema.json`, whose examples name Hydrolog's fields in English. Archiwista's
  answers and errors do not change.
- **Nogat's kit 1.5.0** (Nogat ECO-103; [A-ADR-054](decisions/0054-nogat-gui-kit.md) erratum 12) is copied whole, byte for byte,
  from the tag `std-1.9` into `src/archiwista/web/nogat/` (was 1.4.2): it adds the map legend
  `<nogat-map-legend>` and the base-map control of `nogat-basemaps.js`, which no page uses
  yet, and the regulamin templates' new blocks. The map and its switcher do not change.
- CI: the dependency audit leaves out the distributions of Statystyk, Meteorolog, Oceanolog,
  Szkarpawa and Koga with the ecosystem's other ones (Nogat's template).
- **The index, the job logs and the scratch lie in `<state_dir>/archiwista`** (by default
  `~/.local/state/nogat/archiwista`) and **the caches in `<cache_dir>/archiwista`** (by default
  `~/.cache/nogat/archiwista`, even without `cache_dir` in `nogat.toml`), on a local disk;
  `<data_dir>/archiwista` keeps only `state.sqlite` and `areas/` ([A-ADR-067](decisions/0067-local-state-under-state-dir.md); Nogat DEV-18.2,
  DEV-18.7). The first start moves `index.sqlite`, `jobs/`, `work/`, `previews/` and `cache/` out of
  the data folder without rebuilding the index, so sessions, the job history, the areas and the
  kept plans stay; it refuses while an Archiwista 0.8 process still runs (`local_state_in_use`)
  or when the target lacks room (`no_space`), with nothing moved. Going back to 0.8.x means
  moving `index.sqlite` and `jobs/` back into `<data_dir>/archiwista` while the server is
  stopped (USAGE, "Updating to 0.9.0").
- **`archiwista serve` refuses SQLite on an SMB share** ([A-ADR-067](decisions/0067-local-state-under-state-dir.md); DEV-18.7 part 4): when the
  folder of `state.sqlite`, the state folder or the caches lie on a `cifs` or `smb3` mount without
  the option `posix`, it does not start (`io_error`, reason `sqlite_on_share`), and the hint names
  the key of `nogat.toml` to set to a local directory.
- **Swagger UI is gone** (Nogat AGI-6.12): the local page `/api/docs` and its vendored Swagger UI
  5.33.3, with the licence files that covered it, are no longer shipped; `/api/docs` answers
  `308` to the API page `/api/v1/docs/`.
- **`GET /api/v1/openapi.json` reads with the session cookie alone** ([A-ADR-046](decisions/0046-team-sign-in-sessions-and-tls.md) erratum 4): it
  no longer needs `X-Archiwista-CSRF`, so the API page reads it; every other request keeps the
  header, a read from another site stays refused, and without a session the answer is still
  `401 session_required` in local and team mode.

### Fixed

- The error document of a usage error is English whatever the person's language: the text of a
  refused value (`--port 0`, a `--options` that is no JSON object) was Polish in it under
  `lang = "pl"`.
- A command that runs a job in the foreground (`archiwista jobs start`, `reindex`, `preview
  --build`, `own-scan`, `snapshot`, `availability check`) tells every notice and progress of
  its job: what the job told before the command began to follow it, such as „The station index
  answered from the cache.”, was lost on a busy computer.
- The two Firefox interface tests expected to crash Firefox 159 under Playwright 1.65.2 no
  longer fail a run in which Firefox does not crash: their expected failure is not strict, a
  crash is still expected and any other error still fails.

## [0.8.3] - 2026-12-17

A patch from the tag `v0.8.2` (REL-2.4) with one fix and the pin Obserwator `v3.10.1`;
Kartograf `v0.12.0` stays pinned.

### Changed

- **Obserwator is pinned by the tag `v3.10.1`** (extra `obserwator`; 0.8.0 to 0.8.2 pinned
  the tag `v3.10.0`, which `uv sync --locked` installs from their `uv.lock`): since
  2026-12-17 IMGW-PIB's hydro-back takes only some values of `hoursInterval` and refuses the
  others with `400`, so with 3.10.0 every download of its operational hydrological data
  (`pl.imgw.hydro_operational`, such as the nightly scheduled one) fails; Obserwator's hotfix
  3.10.1 asks only the values it takes. The range `>=3.9.0,<4` is unchanged.

### Fixed

- **„Dziennik” of a job in „Zadania” follows the job's log while the job waits or runs**
  (`JobLogView` of `web/src/views/jobs.js`): the log was read once, when „Dziennik” opened,
  and stayed as it was then, while the list and „Szczegóły” went on, so a job that worked on
  looked stuck (a healthy job was once cancelled for it); new lines also landed below the
  visible part of the box. The log is now read again every 2 s while the job waits or runs and
  once more when its state changes, so its last lines show too; it opens at its newest line
  and stays there as lines come, unless the person scrolled up. A reading that fails keeps the
  text read before beside its problem.

## [0.8.2] - 2026-12-17

A patch from the tag `v0.8.1` (REL-2.4) with one fix; Kartograf `v0.12.0` and Obserwator
`v3.10.0` stay pinned.

### Fixed

- **A job no longer hangs when a scan holds the index while the job reports its progress**
  (`JobSupervisor` of `jobs/supervisor.py`): the server keeps each event of a job (progress,
  notices) in the index. A scan writing the index for longer than the busy timeout (10 s)
  made that write fail with `database is locked`; the server then stopped reading the job's
  worker and waited for it to end, while the worker went on until its output pipe was full
  and then waited for ever. The job stayed „running” until it was cancelled, and a paced
  download, such as the nightly one of IMGW-PIB's operational data, met such a scan most
  nights. An event refused as busy is now tried again every second, with the server free in
  between, for up to 5 minutes and then left out while the worker's output is read on; the
  end of a job is tried until it is written; and a worker whose output can no longer be
  followed is killed, so its job ends `failed` instead of hanging.

## [0.8.1] - 2026-12-16

A patch from the tag `v0.8.0` (REL-2.4) with two fixes; Kartograf `v0.12.0` and Obserwator
`v3.10.0` stay pinned.

### Fixed

- **The server no longer runs out of file descriptors after enough idle periods**
  (`ThreadReaders` of `index/schema.py`, used by `IndexQueries` and `JobSupervisor`): every
  thread that read the index, the catalog's or the jobs', opened its own read-only connection,
  two descriptors (the index and its WAL), and kept it until the server stopped. The server
  answers requests in a pool of threads that ends a worker idle for 10 s, so each burst of
  requests after an idle period opened new connections: after enough idle periods the server
  reached its limit of open files and answered `500` until it was restarted. A thread's
  connection is now closed when the thread ends, so the connections open never outnumber the
  threads alive.
- **A child with a memory cap can no longer hang at its start** (`limited_argv` of
  `sandbox.py`, used by the render processes, the preview builds, the own-data reader and
  `run_untrusted`): the cap (`RLIMIT_AS`, Linux) was set by Python code run between `fork`
  and `exec` (`preexec_fn`), which can deadlock the child of a process with threads, the
  server's case; such a child waited for ever on a lock held by a thread that no longer
  existed in it. The cap is now set by a short Python program the child runs first, which then
  becomes the child's command, so nothing runs between `fork` and `exec`. A missing program
  still fails at start in the parent.

## [0.8.0] - 2026-12-13

A minor from `develop`, Archiwista's part of Nogat's release set v0.9.0 (candidate-24, verified
by verify-candidate run 49056540145), accepted for merge and release on 2026-12-13.

### Added

- **A download schedule** ([A-ADR-065](decisions/0065-download-schedule.md)): `[[schedule]]`
  tables of `config.toml` (`id`, `name`, `producer`, `command`,
  `options`, `store`, `when` in systemd's `OnCalendar` syntax with a named zone, `after`,
  `catch_up`, `enabled`) run each producer's command as a `download` job of the actor
  `scheduler` at each elapse: a run still going is not started twice, a missed elapse is
  caught up once at the start with `catch_up`, and `after` orders the runs of one elapse.
  `GET /schedule` lists each entry with its command line, `when` in words, its next and last
  run and its state; administrators (`schedule.manage`) add, replace (also pause and resume)
  and remove entries with `POST`, `PUT` and `DELETE /schedule`, checked against the
  producer's catalog, written back to `config.toml` atomically, applied without a restart
  and logged as `schedule.update`; `POST /schedule/{entry}/run` and `…/check` start the
  entry's download or check now; `POST /schedule/when` reads an expression. On the command
  line `archiwista schedule list` and `archiwista schedule reload` (a hand edit of the file
  read by the running server); `archiwista doctor` checks the schedule. `[schedule_alert]
  command` runs with the run's summary as JSON on standard input when a scheduled run fails,
  or ends `partial` twice in a row.
- **„Zadania” has the tab „Harmonogram”** (`?view=jobs&tab=schedule`; the list of jobs is the
  tab „Kolejka i historia”): each entry with its command line, when in words (the expression
  in a tooltip), its last run (followed under the row) and next run, and its state; for an
  administrator „Uruchom teraz”, „Wstrzymaj”/„Wznów”, „Edytuj”, „Sprawdź”, „Usuń” and „Nowy
  wpis”, whose form takes the command from the producer's catalog or a pasted line, offers
  patterns of when with a free field and a preview of the next runs, and sets „Po
  zakończeniu wpisu” and catching up after the server's start.
- The default store and project directory from `nogat.toml` ([A-ADR-066](decisions/0066-default-store-and-projects-from-nogat-toml.md), Nogat DEV-18.7):
  without `[[stores]]` in `config.toml`, Archiwista takes one store, `nogat` („Magazyn
  domyślny”), from the producers' default roots as Kartograf and Obserwator resolve them
  through `nogat.toml` (Kartograf's store root, Obserwator's raw root and data root), each
  only when it exists with its producer's marker, and the project directory
  `<data_dir>/projects` of `nogat.toml` when it exists, before any of `project_dirs`. Both
  are derived at each start of the server or a command and never written to `config.toml`.
  `GET /settings` names them in the read-only `derived` (each path with where it was
  found), and `archiwista doctor` reports the default store, or why there is none, and the
  project directory with the key of `nogat.toml` that gave it. A `[[stores]]` written by
  hand works as before and takes no default store, unless `default_store = true`, which
  Archiwista writes when a store is added beside the default one; `default_store = false`
  turns it off.

### Changed

- `PUT /settings` keeps the default store and project directory of `nogat.toml` in effect
  whether its body gives them back or leaves them out, and never writes them; a store of the
  body may not take the id `nogat` beside the default store (`stores[i].id`). A `derived`
  key in `config.toml` is refused as an unknown setting.
- `default_root` and `default_data_root` of `GET /sources` and `archiwista sources` are no
  longer only an offer: a root that exists with its marker is a directory of the default
  store when the settings take it.
- **A project's store may name no `root`** ([A-ADR-066](decisions/0066-default-store-and-projects-from-nogat-toml.md) decision 6, [A-ADR-049](decisions/0049-projects-in-archiwista.md) erratum 12): within
  `archiwista-project/1` an entry of `stores` without `root` (or with `"root": null`) is this
  computer's store of the producer, the default store's directory of it, which the producer
  resolves from `nogat.toml` (`[kartograf] root`, else `<data_dir>/kartograf`, and so on), so
  a project opens again after its store moved and `nogat.toml` followed it. A `root` the file
  names is read and matched as before. Archiwista writes no `root` for the default store (a
  project's first pin of a producer, `archiwista project-store`,
  `PUT /projects/{project}/stores/{producer}`) and keeps writing it for a store added by hand;
  `stores[].root` of `GET /projects` and `GET /projects/{project}` is null for such an entry,
  and without a default store with a directory of the producer the card's `unknown_store`
  says how this computer gets one. Such a project is an invalid file to Archiwista 0.7.3 or
  older and to Hydrograf until it reads projects without `root` (Hydrograf's branch
  `feature/one-place-for-paths`, its ADR-095, in progress): Hydrograf's release comes before a
  release of Archiwista that writes them.
- **The settings wizard shows the default store and project directory of `nogat.toml`**
  ([A-ADR-066](decisions/0066-default-store-and-projects-from-nogat-toml.md) decision 5): „Magazyn domyślny z pliku nogat.toml” and „Katalog domyślny”, read
  only, each directory with where it was found, instead of asking for a first store; further
  stores and project directories are added by hand, and saving sends only those. The offer
  „Użyj tego katalogu” under an empty field is gone.
- **Obserwator is pinned by the tag `v3.10.0`** (extra `obserwator`; 0.7.3 pinned the tag
  `v3.9.8`, and `develop` the commit `efda7db` of Obserwator's `develop` in Nogat's release set
  candidate-24, its scheduled downloads, O1, while its release 3.10.0 was pending, REL-5.3); its
  range `>=3.9.0,<4` is unchanged.

### Fixed

- **A kept plan of `store sync` stands for every option Obserwator's rule excludes beside a
  plan** (`datasets`, `years`, `last_years`, `months`, `stations`, `start`, `end`,
  `pace_until`, `pace_minutes` and `release`; was `datasets`, `years`, `months` and
  `stations`): a person's download or a schedule entry whose options carry `last_years`
  (Obserwator's O1, [A-ADR-065](decisions/0065-download-schedule.md)) runs its plan instead of being refused (`validation_error`).

## [0.7.3] - 2026-12-11

A patch from the tag `v0.7.2`, Archiwista's part of Nogat's release set v0.8.0 (candidate-23),
accepted on 2026-12-11: the Obserwator pin of the set (REL-6.4), nothing else.

### Changed

- **Obserwator is re-pinned from the tag `v3.9.7` to `v3.9.8`** (extra `obserwator`); its range
  `>=3.9.0,<4` is unchanged. Obserwator 3.9.8 changes only a browser test of its GUI.

## [0.7.2] - 2026-12-11

A patch from the tag `v0.7.1`, Archiwista's part of Nogat's release set v0.8.0 (candidate-22),
accepted on 2026-12-11: the producers' pins of the set (REL-6.4), nothing else.

### Changed

- **Kartograf is re-pinned from the tag `v0.11.0` to `v0.12.0`, and Archiwista reads only
  Kartograf 0.12: `SUPPORTED_VERSIONS` is `>=0.12.0,<0.13`** (was `>=0.11.0,<0.12`; [A-ADR-024](DECISIONS.md#adr-024-data-sources-as-plugins-kartograf-required-imgwtools-optional)
  erratum 11), so a Kartograf 0.11 installed beside Archiwista is reported incompatible by
  `archiwista doctor` and `GET /sources` (`source_incompatible`). Kartograf 0.12.0 adds the group
  `sea` and the state territories of five countries and changes nothing Archiwista calls.
- **Obserwator is re-pinned from the tag `v3.9.0` to `v3.9.7`** (extra `obserwator`); its range
  `>=3.9.0,<4` is unchanged.

## [0.7.1] - 2026-12-08

A patch from `develop`, accepted on 2026-12-08: Archiwista understands the providers
Obserwator 3.9.0 adds, SMHI (Sweden), Syke and FMI (Finland), before Obserwator 3.9.0 is
deployed. Obserwator is pinned by
its tag `v3.9.0`, and the adapter's range is `>=3.9.0,<4` (was `>=3.2.0,<4`): it imports the
attribution API Obserwator made public in 3.9.0.

### Added

- **For plugins, `archiwista.sources.ProviderCatalogAdapter`** ([A-ADR-055](decisions/0055-provider-attribution.md) erratum 6): a
  producer declares its station providers, their names for people and the lines of each origin
  of their data (`ProviderCatalog`, `OriginLines`); the registry hands them to
  `archiwista.providers` as it loads the plugin.

### Changed

- **The providers' lines are Obserwator's** (Nogat DEV §20, ECO-109): every product of the data
  of every provider Obserwator has carries the lines Obserwator gives them, from its own
  registry and attribution, instead of Archiwista's table of IMGW-PIB, PMAXTP and ČHMÚ. The
  data of PIG-PIB (W, WP, its notice and its terms), CAMELS-PL (S, P, L, LP, RD), Copernicus
  Marine (CM), SMHI (H, HP), Syke (Y, YP) and FMI (F, FP) carried no line in a station view and
  now carry theirs; a station catalog's filled W of PIG-PIB, like its G and Z, replaces the line
  with placeholders. The lines of IMGW-PIB, PMAXTP and ČHMÚ stay byte for byte the same, but a
  version of an IMGW-PIB dataset of hydro.imgw.pl (the sub-daily series, the station details,
  the operational data) carries RH as Obserwator gives it. For plugins, `DataOrigin` is a name
  the producer declares, no longer a closed set.
- **Providers are named by Obserwator's registry**: `IMGW-PIB`, `ČHMÚ`, `SMHI`, `Syke`, `FMI`,
  `PIG-PIB`, `Copernicus Marine` in the command line's text and the scan's notices; the API's
  documentation and `archiwista stations --provider`'s help name a provider by its id in
  Obserwator's registry instead of „IMGW or CHMU”.
- **The export folder of Obserwator's data is its provider's id**: `IMGW` for IMGW-PIB's data
  and PMAXTP as before, `CHMU` for ČHMÚ's (`IMGW` before), `SMHI`, `SYKE`, `FMI`, `CMEMS`, ….

### Fixed

- **The datasets of `store sync` keep their choices with Obserwator 3.9.0**, whose command
  description lists them in the option's `items` alone, without their titles: Archiwista reads
  the keys there and names each by its dataset's title in Obserwator's registry, so „Okno
  planu” offers every dataset, SMHI's, Syke's and FMI's included.

## [0.7.0] - 2026-12-07

Changes since 0.6.0: release 0.7.0, a minor from `develop` (REL-2.1), merge and release
accepted on 2026-12-06: the map
opens on the whole extent of the data, and a file of one administrative unit is drawn as its
unit ([A-ADR-064](decisions/0064-map-extent-and-unit-outlines.md)). Kartograf is pinned at `v0.11.0` and Obserwator at `v3.7.0`. On a copy of
a test server's index the first start completed the index in 0.52 s and the next full scan
took 923 s and outlined all 56 BDOT10k counties from the store's PRG package.

### Added

- **„Pokaż cały zasięg danych”** ([A-ADR-064](decisions/0064-map-extent-and-unit-outlines.md) decision 5): a button of the map right above the
  zoom buttons frames everything the filters match, the file footprints, the stations and the
  project's own files, at any time; Poland and Czechia when nothing matches.
- **`extent` in `GET /map/footprints` and `GET /map/stations`** (decision 1):
  `[min_lon, min_lat, max_lon, max_lat]` of everything counted in `total`, whole where it
  reaches out of the view, `null` without any; asked with the world as `bbox`, `limit=1` and
  `grid_columns=1` it is the box of everything the filters match. For plugins,
  `archiwista.sources.Footprint` gains `outline_pending` (default `False`).

### Changed

- **A file of one administrative unit is drawn as its unit, not as a rectangle** (decisions 6
  to 8; Kartograf's ADR-065): a BDOT10k GeoPackage of a county, another package of a TERYT
  unit (a county or a voivodeship) or a ČÚZK file of a cadastral territory (KU) is outlined by
  the boundary of its unit, which Kartograf reads from the store's PRG or RUIAN country
  package (`boundaries/pl_prg_shp/country/pl.zip`, `boundaries/cz_ruian_shp/country/cz.zip`)
  without the network, or which „Uzupełnij obrysy jednostek” fetches. The map draws it
  simplified within about 50 m; the area filter, the local coverage („lokalnie N% obszaru”)
  and the file card use it within 10 m, so a unit file no longer counts for an area that only
  its rectangle's corner reaches. Its location's source is `unit`. Until the boundary is known
  the file keeps its rectangle, and every full scan and „Uzupełnij obrysy jednostek” ask
  again.
- **Breaking: Kartograf is re-pinned from the tag `v0.10.1` to `v0.11.0`, and Archiwista reads
  only Kartograf 0.11: `SUPPORTED_VERSIONS` is `>=0.11.0,<0.12`** (was `>=0.10.0,<0.11`;
  [A-ADR-024](DECISIONS.md#adr-024-data-sources-as-plugins-kartograf-required-imgwtools-optional) erratum 9), so a Kartograf 0.10 installed beside Archiwista is reported
  incompatible by `archiwista doctor` and `GET /sources` (`source_incompatible`). The local
  memory of units is `unit_extents.sqlite` (`UnitExtentCache`), with each unit's boundary;
  the `unit_bboxes.sqlite` of 0.6.0 and older is deleted when the Kartograf source starts.
- **The map's framing asks for `extent`** (decision 2) instead of downloading every outline of
  the world, and frames the stations too.
- **Only a person's move writes the map's position into the address** (decisions 3 and 4):
  the map's own framings (the data, the area, the version previewed, „Pokaż cały zasięg
  danych”) write no `center` and `zoom` and remove any, and a resize of the map (a panel
  folded, the window) writes none, so opening `/` no longer becomes `/?center=…&zoom=…`.
- **Obserwator (extra `obserwator`) is re-pinned from the tag `v3.5.1` to `v3.7.0`** (REL-6.4;
  [A-ADR-024](DECISIONS.md#adr-024-data-sources-as-plugins-kartograf-required-imgwtools-optional) erratum 10, [A-ADR-063](decisions/0063-obserwator-catchments-and-profiles.md) erratum 1). It lists its data root's `profiles/`, so the
  scan lists Copernicus Marine's profiles as versions of a slot per dataset and month instead
  of the store's problem `unknown_entry` (`profiles`), and Copernicus Marine's archives, series
  and station catalog as versions; these have no data origin in Archiwista, so an export of
  one carries no provider's line. Its range stays `>=3.2.0,<4`, which admits it.
- **Migration:** `uv sync --locked --all-extras` installs Kartograf `v0.11.0` and Obserwator
  `v3.7.0`. The first start completes the index in place (`versions.outline_pending`,
  `version_shapes.display`) and marks every footprint taken from a file's header or its unit's
  envelope; the next full scan (the scheduler's, daily by default, „Pełny skan” or
  `archiwista reindex`) gives such files their units' boundaries from the store's packages,
  and „Uzupełnij obrysy jednostek” fetches the boundaries of units the store's packages lack
  ([USAGE](USAGE.md#updating-to-070-unit-outlines-and-kartograf-011), "Updating to 0.7.0").

### Fixed

- **The map opens on the data, also from an old bookmark** (decision 4). An address holding
  nothing but a position (`/?center=16.59447,52.53980&zoom=12.19`, say),
  opened anew from a bookmark, the browser's history or a typed address, froze the map on that
  view, a patch of about 0.44° × 0.1°, whatever the data; it now frames the whole extent of
  the data and drops the position at once. A reload, Back and Forward and a link that names a
  product, filters, an area, a preview or a station keep the position.
- **Above 5,000 footprints the map framed the grid cells holding the footprints' centres**,
  not the footprints, and left the stations out; it frames the whole extent of both.

## [0.6.0] - 2026-12-06

Changes since 0.5.1: release 0.6.0, a minor from `develop` (REL-2.1), accepted on 2026-12-06
(Nogat ECO-085): Archiwista
reads the trees `catchments/` and `profiles/` of Obserwator's data root, and a tree it does not
place no longer fails a scan ([A-ADR-063](decisions/0063-obserwator-catchments-and-profiles.md)). Obserwator stays at `v3.5.1` and Kartograf at
`v0.10.1`. Deploy it before Obserwator 3.7.0 writes `profiles/` into a shared store.

### Added

- **Copernicus Marine's profiles in the data root's `profiles/`** (Obserwator's ADR-047, its
  branch `feature/cmems`; [A-ADR-063](decisions/0063-obserwator-catchments-and-profiles.md) decision 3): with an Obserwator that lists them, each
  profile dataset and month is a slot (`profiles/versions/<slug>/<YYYY-MM>`, key
  `profiles:<dataset>:<YYYY-MM>`, the dataset its segment) whose versions are listed, its
  current version the one Obserwator names in the data root, like the months of an hourly
  series; no coverage and no station are read from them. The Obserwator installed with
  Archiwista (3.5.1) does not know the tree: it reports `profiles/` as the store's problem
  `unknown_entry`, and the scan completes.
- **The scan's warning `unknown_tree`** ([A-ADR-063](decisions/0063-obserwator-catchments-and-profiles.md) decision 4, Nogat ECO-085): a slot that a
  store's directory lists in a tree Archiwista places in the other directory, such as a tree
  a later Obserwator adds to its data root, is left out of the index and never asked about,
  and the scan goes on. Its job gives one warning per directory and tree („Katalog … zawiera
  drzewo …/, którego ta wersja Archiwisty w nim nie czyta; wpisów pominiętych w indeksie:
  …”), at every scan until Archiwista knows the tree; a scheduled scan whose only notices are
  such warnings is still forgotten after 48 hours as a routine one. What Obserwator itself
  reports as a directory it does not know (`unknown_entry`) stays a problem of the store.

### Fixed

- **A store whose Obserwator data root holds `catchments/` is scanned again** ([A-ADR-063](decisions/0063-obserwator-catchments-and-profiles.md)
  decision 2). Obserwator 3.4.0 and newer build the CAMELS-PL catchments of IMGW-PIB's gauges
  there (its ADR-037); Archiwista 0.5.0 and 0.5.1 took that tree for one of the raw root,
  asked the raw root for the catchments' current version and abandoned every scan of the
  store when Obserwator refused it (`store_unavailable`, the marker of a raw root). The
  catchments are one slot of the data root (`catchments/versions/imgw_catchments`, key
  `catchments:pl.imgw.catchments`; its segment `pl.imgw.catchments` is no dataset of the
  registry and keeps its key as its name); nothing in a version is read.

## [0.5.1] - 2026-12-03

Changes since 0.5.0: release 0.5.1, a patch from the tag `v0.5.0` (REL-2.4), Archiwista's part
of Nogat's release set v0.7.1 (candidate-20, accepted on 2026-12-03), with Kartograf
`v0.10.1`, Obserwator `v3.5.1` and Nogat's kit 1.4.2. It brings English names in the
addresses and in the folders Archiwista writes (decided 2026-12-02, Nogat ECO-101, DEV-2.6),
and the start page's social preview tags and the kit mark as the favicon (decided the same
day, Nogat DEV-15.18, ECO-102, DEV-15.3).

**Before migrating a project, or creating one, read the first entry of „Changed”:** a project
in the new folder names cannot be read by Archiwista 0.5.0 or older nor by Hydrograf 0.8.0 or
older. Upgrade every Archiwista that reads a project folder, and Hydrograf to 0.8.1, first.

### Added

- **`archiwista project-migrate PROJEKT [--check] [--json]`** and its route `POST
  /api/v1/projects/{project}/migration` (`{"check": true}` to plan only; the answer
  `ProjectMigration`; [A-ADR-062](decisions/0062-english-project-folders.md) decision 5): moves a project written by 0.5.0
  or older to the English folder names, for its owner or an administrator (`project.write`),
  offline, logged as `project.migrate`.
  - **The plan** (`--check`, DEV-19.10) names each folder (`snapshots` in the data folder,
    the default `data`, `exports`, `areas`) under its old and new path with its action:
    `rename`, `move_entries` (both names are there: the old folder gives up its entries one by
    one and goes), `unchanged` or `conflict`; the snapshot documents renamed to
    `snapshot.json`; and the project file's changes (`area.path`, the number of the calls'
    area options, `layout`). It writes nothing and succeeds also when it lists a conflict.
  - **The run** renames, under the project's lock, the snapshot documents, `.wersje/`,
    `dane/`, `eksport/` and `obszary/`, each a rename on the same file system that never
    replaces anything, then writes the project file last with `area.path` and the calls'
    area options below `areas/` and `layout: "en"`, keeping its modification time, so the
    exports' „changed since” holds. The schema stays `archiwista-project/1`; every file keeps
    its bytes, an export its content (its `README.txt` names its folders) and a snapshot its
    ref, so pins, previews and links stay. A data folder set in `own_data_dirs` keeps its
    name; only its `.wersje/` and documents move (to keep `dane/`, set it there first). The
    card is indexed again at once and a scan of the data folder starts (`scan_job`; the
    command follows it).
  - **Refused, nothing moved,** for a project file Archiwista cannot read, while a job of the
    project waits or runs (a snapshot or a scan of its data folder too, `409 conflict`), a
    snapshot is being made (`409`, `snapshot_running`), another change holds the lock
    (`project_locked`), or an entry stands under both names (an area file, an export with its
    ZIP, a snapshot) or the default data folder does (`409`, `migration_conflict`, both paths
    in `details.paths`, every pair in `details.conflicts`): keep one of the two and run the
    command again. A run stopped midway leaves a project 0.5.1 reads; running it again
    completes it, and a finished project is `unchanged`.
- **`archiwista doctor` names each project's layout** ([A-ADR-062](decisions/0062-english-project-folders.md) decision 6): in the old
  names, which `project-migrate` moves; in the new names, migrated or new, which only
  Archiwista 0.5.1 or newer and Hydrograf 0.8.1 or newer read; and, as a warning, mixed
  (an interrupted migration, a folder moved by hand, or folders an older Archiwista wrote into
  a migrated project), with both paths.
- **The project's `layout`** in `GET /projects` and `GET /projects/{project}` (`en` or `pl`),
  so the interface and the API's descriptions name the project's own folders: a project not
  yet migrated still reads `obszary/` and `eksport/` in its dialogs. The index keeps it, and
  the folder of each snapshot, within its version 1 (a project indexed before is read again
  once).
- **The start page carries the social preview tags of Nogat standard 1.7** (DEV-15.18, ECO-102;
  [A-ADR-054](decisions/0054-nogat-gui-kit.md) erratum 11), so a link to a public Archiwista on LinkedIn shows its card: a
  `description`, `og:type` `website`, `og:site_name` and `og:title` „Archiwista”,
  `og:description` (the image's English tagline „Browse and manage Kartograf and Obserwator
  data stores”) and `twitter:card` `summary_large_image`. With Archiwista's own absolute
  address in `[nogat.gui]` of `nogat.toml` the server adds `og:url` (that address with the
  request's query) and `og:image` (`static/nogat/og-image.png` under it, `image/png`,
  1200 × 630, with its alt); without it, or with a path on this host, it leaves both out. The
  request's `Host` is never used; the guide carries no tag. The image is a copy of Nogat's
  `design/social/archiwista/og-image.png` at `develop` `843f8dc`, recorded with the copied
  marks in the new `src/archiwista/web/nogat/nogat.json`.

### Changed

- **A project's folders are English, within `archiwista-project/1`** (Nogat ECO-101 and its
  bounded exception to ECO-085, DEV-2.6; [A-ADR-062](decisions/0062-english-project-folders.md), [A-ADR-049](decisions/0049-projects-in-archiwista.md) erratum 11):
  `obszary/` → `areas/`, `eksport/` → `exports/` (with `exports/<name>.zip`), the default data
  folder `dane/` → `data/`, `<data folder>/.wersje/` → `.versions/` and a snapshot's
  `migawka.json` → `snapshot.json`; `area.path` and the plan groups' calls name
  `areas/<id>.geojson`. The project file's new optional member `layout: "en"` marks a project
  in these names (any other value is `invalid_project_file`, rule `layout`).
  - **A new project** is written in the new names with `layout`. **A project written by 0.5.0
    or older** keeps working unchanged and is written in its old names until a person runs
    `project-migrate`, so it does not become mixed.
  - **Both names are read:** the area by the path the file records, below `areas/` or
    `obszary/` (a missing one is looked for under the other); the exports under `exports/`
    and `eksport/` and the snapshots under `.versions/` and `.wersje/`, listed together, a
    name under both once, from the project's own folder; the default data folder is the one of
    the project's names when it exists, else the other. A new snapshot's label is free under
    both folders. Deleting a project removes its exports and area files under both names.
  - **Incompatible with older readers:** a project in the new names, migrated or new, cannot
    be read by Archiwista 0.5.0 or older nor by Hydrograf 0.8.0 or older, and they do not
    refuse it cleanly, since the schema is still `/1`: with an area its file is
    `invalid_project_file` (`/area/path`, rule `area_path`; Hydrograf's `project_file_invalid`)
    and its sets and pins are not shown; without one its exports, data folder and snapshots
    are missed and what an older Archiwista writes lands under the old names beside them. Its
    data stay intact. So Hydrograf 0.8.1 comes first, every Archiwista that reads a project
    folder is 0.5.1 before a project there is migrated, and no older Archiwista runs against
    a migrated project.
  - **Rolling back to 0.5.0 or 0.4.4:** stop 0.5.1 and put back the project files backed up
    before the migration in place of the migrated ones, or undo it by hand in each project in
    the new names, a new one too: rename `areas/` → `obszary/`, `exports/` → `eksport/`,
    `data/` → `dane/` (a data folder of `own_data_dirs` kept its name), `<data
    folder>/.versions/` → `.wersje/` and each snapshot's `snapshot.json` → `migawka.json`
    (`chmod u+w` on the snapshot's `0555` directory for the rename, `chmod u-w` after); in
    `archiwista-project.json` set `area.path` and every plan group's call option
    `areas/<id>.geojson` back to `obszary/<id>.geojson`, and remove the member `layout`.
    Only then start the older version.
- **The texts that name a project's folders** (the interface's dialogs of a project's area,
  export and deletion, the CLI's help and messages, the API's descriptions) name the
  project's own ones, by its `layout`; their Polish wording is otherwise unchanged.
- **An export's category folders are English** (Nogat DEV-2.6; [A-ADR-049](decisions/0049-projects-in-archiwista.md) erratum
  10): a new export puts Kartograf's products into `OBLIQUE_ORTO`, `INTENSITY`, `CONTOURS`,
  `BOUNDARIES`, `ADDRESSES`, `PRG_SPECIAL`, `GEOMORPHOLOGY`, `CADASTRE`, `BUILDINGS`,
  `MESH_3D`, `TREES`, `NAMES`, `WORLD_NAMES`, `MAPS`, `GEODETIC_CONTROL` and `GEOID` (were
  `ORTO_SKOSNE`, `INTENSYWNOSC`, `WARSTWICE`, `GRANICE`, `ADRESY`, `PRG_SPECJALNE`,
  `GEOMORFOLOGIA`, `EWIDENCJA`, `BUDYNKI`, `SIATKA_3D`, `DRZEWA`, `NAZWY`, `NAZWY_SWIAT`,
  `MAPY`, `OSNOWA`, `GEOIDA`), and a category without a name into `DATA` (was `DANE`); the
  proper names (`NMT`, `ORTO`, `BDOT`, `ZABAGED`, `RCN`, `IMGW`…) stay. Exports written before
  keep their folders, as their `README.txt` names them; writing an export of the same name
  again replaces it with the new folders.
- **The user guide is at `/guide`** (Nogat DEV-2.6; [A-ADR-048](decisions/0048-the-user-guide.md) erratum 2): „Instrukcja” in
  the top bar opens `/guide`, and the old address `/instrukcja` answers `308 Permanent
  Redirect` with the relative `Location: guide` (a query string kept), for good, so links and
  bookmarks keep working and the address bar shows the new one. It needs no session, as the
  guide. The guide's twelve pictures under `/static/guide/` have English names
  (`01-map.webp` … `12-log.webp`); its text is unchanged.
- **Nogat's kit 1.4.2** (Nogat ECO-101; [A-ADR-054](decisions/0054-nogat-gui-kit.md) erratum 10) is copied whole, byte for byte,
  from Nogat `d18e117` into `src/archiwista/web/nogat/` (was 1.4.1): the strip's line of the
  terms has the class `nogat-sources-terms` (was `nogat-sources-regulamin`) and the kit's
  comments name a GUI's terms `terms.html`. Archiwista serves no regulamin, so nothing it
  shows changes.
- **The favicon is Archiwista's kit mark** (Nogat DEV-15.3; [A-ADR-054](decisions/0054-nogat-gui-kit.md) erratum 11): the
  interface and the guide link `/static/nogat/marks/archiwista.svg`, byte for byte Nogat's
  `design/marks/archiwista.svg`, instead of Archiwista's own indigo stack, whose file
  `/static/favicon.svg` is deleted (`404`; no page linked it any more, so no alias).
- **Kartograf is re-pinned from the tag `v0.10.0` to `v0.10.1` and Obserwator (extra
  `obserwator`) from `v3.5.0` to `v3.5.1`,** the tags of Nogat's release set candidate-20
  (REL-5.1, REL-6.4; [A-ADR-024](DECISIONS.md#adr-024-data-sources-as-plugins-kartograf-required-imgwtools-optional) erratum 8). Both patches change their GUIs only, so the ranges
  stay `>=0.10.0,<0.11` and `>=3.2.0,<4`, which admit them. **Migration:** `uv sync --locked
  --all-extras` installs them.

## [0.5.0] - 2026-12-01

Changes since 0.4.4: release 0.5.0, Archiwista's part of Nogat's release set v0.7.0
(candidate-19, accepted on 2026-12-01): Nogat's kit 1.4.1 with its shared base
maps ([A-ADR-061](decisions/0061-nogat-shared-base-maps.md)) and its chart module ([A-ADR-060](decisions/0060-charts-are-nogats-kit-chart-module.md)), Kartograf `v0.10.0` and Obserwator `v3.5.0`.

### Added

- **The base maps of Nogat's shared catalogue** (kit 1.4.1's `nogat-basemaps.json`, Nogat
  DEV-15.15, ECO-089; [A-ADR-061](decisions/0061-nogat-shared-base-maps.md)): „OpenFreeMap szary” (the default), „OSM GUGiK szary (tylko
  Polska)” and, new, „Ortofotomapa GUGiK”, GUGiK's two in Poland's box, never the default.
  - **The switcher** of the map's legend card, Nogat's `<nogat-basemaps>` under „Podkłady
    kartograficzne”, replaces the select „Podkład”: radios („Podkład kartograficzny”) for
    the catalogue's entries in its order, then the deployment's own base maps, „bez
    podkładu” last, the arrow keys moving between them. Outside team mode the browser
    remembers the choice (`localStorage` `nogat-basemap`); in team mode the account's
    preference `basemap` does, as before. A choice no longer offered opens the map on
    „OpenFreeMap szary”, or on „bez podkładu” when that is not offered either.
  - **Each base map's credit** stands in the map's corner, the catalogue's in Polish
    („OpenFreeMap © OpenMapTiles, dane © autorzy OpenStreetMap”, „© autorzy OpenStreetMap,
    GUGiK”, „Ortofotomapa © GUGiK”, linked) or an own base map's `attribution`; up to 860 px
    wide it shows when the map opens and folds behind „i” at the first drag („Pokaż lub
    ukryj źródło podkładu”, was „Pokaż albo ukryj atrybucję”).
  - The comparison of versions draws, under both sides, the base map the map view opens on,
    through the kit, and folds its credit as the map does, up to 860 px only (before at any
    width).
- **Settings `basemap_mirrors` and `basemap_extra`** ([A-ADR-061](decisions/0061-nogat-shared-base-maps.md)). `basemap_mirrors` serves a
  catalogue entry from the deployment's own copy, drawn as the entry, its origin in the CSP
  in the provider's place: a TileJSON for `openfreemap`, a tile template or a WMS with
  `{bbox-epsg-3857}` for GUGiK's. `basemap_extra` holds the deployment's own base maps
  (tables with `id`, `name`, `kind` `xyz`, `wms` or `vector`, `url`, the required
  `attribution` and `grayscale`), offered after the catalogue's. `GET /settings` gives any
  session the read-only `basemap_entries`, what the map offers in the catalogue's shape
  (none in offline mode), which `PUT /settings` ignores and the action log leaves out. The
  step „Tryb pracy” of the settings ticks the catalogue's entries to offer, each with its
  credit, and lists the own base maps as „name (attribution)”.

### Changed

- **Kartograf is re-pinned from the tag `v0.9.0` to `v0.10.0`, and Archiwista reads only
  Kartograf 0.10: the adapter's `SUPPORTED_VERSIONS` is `>=0.10.0,<0.11` (was `>=0.9.0,<0.10`),
  so a Kartograf 0.9 installed beside Archiwista is reported incompatible by `archiwista
  doctor` and `GET /sources` (`source_incompatible`).** Obserwator (extra `obserwator`) is
  re-pinned from the tag `v3.3.2` to `v3.5.0`; its range stays `>=3.2.0,<4` (REL-5.6, REL-6.4;
  [A-ADR-024](DECISIONS.md#adr-024-data-sources-as-plugins-kartograf-required-imgwtools-optional) erratum 7). A version Kartograf 0.10.0 stores carries in its sidecar the provider
  line G, SG or Z (GUGiK, ISRIC SoilGrids, ČÚZK) or CAMELS-PL's full citation, which
  Archiwista shows as the version's attribution; versions stored before keep their text.
  **Migration:** `uv sync --locked --all-extras` installs them.
- **The charts are Nogat's kit chart module** (`nogat-chart.js`, Nogat DEV-15.16, ECO-090;
  [A-ADR-060](decisions/0060-charts-are-nogats-kit-chart-module.md)): the station card's „Wykres” and the comparison of stations draw with it
  instead of Archiwista's own SVG (`ChartPlot` and `TimeAxis` go), with the same gestures as
  every GUI of the ecosystem.
  - **The wheel alone no longer zooms**: it scrolls the page. Ctrl with the wheel (or a
    trackpad's pinch) zooms around the cursor, Shift with a drag or the middle button pans,
    a drag still selects a range; on a phone one finger scrolls the page and reads the
    values (the plot's `touch-action: none` goes), two fingers pinch and pan.
  - **`0`** (was `Home`), a double click or **„Cały zakres”** (was „Cały okres”) shows the
    whole; `+` and `−` zoom, the arrows read the values and move the range a quarter on past
    its edge, `Home` and `End` go to the first and last value. Under a zoomed chart a bar
    gives „−”, „+”, „Cały zakres” and the range shown; before a zoom a lone „+”.
  - The range stays in the address (`from`, `to`) and is asked at the plot's width; the
    comparison's panels share it, the time axis's labels under the last panel. A zoom in
    stops at four values of the chart (was three days).
  - The readout (pointer and keys) gives a point's days and each line's and band's value
    („Q śr.: 2,5 m³/s”, „Q min.–maks.: 1,5–3,5 m³/s”); a line under the chart gives what it
    cannot: a gap or an unknown value, the provider's extremes with their dates, an annual
    extreme's days, half-year and incompleteness. A legend names each variable's colour.
  - Dates stay `RRRR.MM.DD`; the chart takes the kit's light colours until Archiwista adopts
    Nogat's `tokens.css`.
- **Nogat's kit 1.4.1** ([A-ADR-054](decisions/0054-nogat-gui-kit.md) erratum 9) is copied whole, byte for byte, from Nogat
  `1fc158e` into `src/archiwista/web/nogat/` (was 1.4.0): the kit's base maps keep one whose
  first tile fails while its others load, where 1.4.0 dropped it. `error_registry.json` is
  that of the standard numbered 1.5 (`_errors.py` generated again; the codes are unchanged).
- **`basemaps` holds the ids of Nogat's catalogue** (`openfreemap`, `gugik-osm`,
  `gugik-ortho`; [A-ADR-061](decisions/0061-nogat-shared-base-maps.md)), in the catalogue's order, every entry when unset, `[]` none; an
  unknown id stops `archiwista serve`, and `PUT /settings` answers it with `400`
  (`invalid_settings`). In `GET`/`PUT /settings` `basemaps` is a list of ids, and the own
  base maps are `basemap_extra`, each with an `id` and an `attribution`.
- **The CSP names exactly the origins of the base maps the map offers**: the allowed entries
  (a copy's in its entry's place) and the own base maps, each once, never a scheme source,
  none in offline mode; with every entry `https://tiles.openfreemap.org` and
  `https://mapy.geoportal.gov.pl`. A saved change of `offline`, `basemaps`,
  `basemap_mirrors` or `basemap_extra` reloads the page.
- **The preference `basemap` is an id** of a base map the map offers (an allowed catalogue
  entry or an own base map, offline or not), `""` for „bez podkładu”, `null` for the
  default; `PUT /preferences` answers any other value with `400 validation_error`, reason
  `unknown_basemap`, `details.basemaps` the ids, unless it is the value already kept. Only
  the map of team mode reads it.
- **A base map that does not answer** (its TileJSON or its first tiles) leaves the map,
  whose data stay on the plain background: the legend marks it „Podkład nie odpowiada”, the
  map says „Podkład nie odpowiada — sprawdź połączenie albo wybierz inny podkład w legendzie
  mapy.” (was „… albo adres podkładu w ustawieniach.”), and nothing switches by itself;
  choosing it again asks for it again.
- **A `basemaps` of tables, as an earlier Archiwista wrote it, is read translated**
  ([A-ADR-061](decisions/0061-nogat-shared-base-maps.md)). **Migration:** nothing to do by hand. A list of exactly the two base maps
  Archiwista built in (every file the wizard saved holds it) becomes unset: every catalogue
  entry, the orthophoto included. Otherwise a table whose kind and address are a catalogue
  entry's becomes its id, and every other table an own base map in `basemap_extra`, its `id`
  made from its name (lower-case ASCII words joined by `-`, at most 32 characters, unique,
  never a catalogue id or `none`: „Mapa gminy Łódź” → `mapa-gminy-lodz`, a table named
  `openfreemap` → `openfreemap-2`) and its `attribution` its name when it had none; so the
  two built-ins beside own tables give `basemaps = ["openfreemap", "gugik-osm"]`, without
  the orthophoto, and own tables alone `basemaps = []`. A list that mixes tables and ids is
  not translated: it is an invalid setting. `archiwista doctor` warns while the file holds
  the old form, and the next save of the settings („Ustawienia” or `PUT /api/v1/settings`)
  writes the new one. A preference `basemap` naming „OpenFreeMap szary” or „OSM GUGiK szary
  (tylko Polska)” reads as `openfreemap` or `gugik-osm`; another old name opens the map on
  its default. Outside team mode the browser keeps the choice now, so a choice the
  computer's owner made before is not used: the map opens on „OpenFreeMap szary” until a new
  choice. A script sends `basemaps` as ids and its own base maps as `basemap_extra` (tables
  in `basemaps` of `PUT /settings` are refused, `400`, `invalid_request`), and the
  preference `basemap` as an id ([USAGE](USAGE.md#updating-to-050-nogats-shared-base-maps), "Updating to 0.5.0").

### Removed

- Archiwista's own grey vector style with the page's TileJSON check and WMS template
  (`map/style.js`), and `DEFAULT_BASEMAPS` (`config.py`): the kit draws every base map, in
  its grey style with Polish names in the packaged glyphs, and its catalogue names the
  default ([A-ADR-061](decisions/0061-nogat-shared-base-maps.md)). The select „Podkład” goes with them.

## [0.4.4] - 2026-11-29

Changes since 0.4.3, a patch from the tag `v0.4.3` (REL-2.4) for Nogat's round of
2026-11-29: Nogat's kit 1.4.0 and its schemas, and the chart's readout box on a narrow
chart. Kartograf stays `v0.9.0` and Obserwator `v3.3.2`.

### Changed

- **Nogat's kit 1.4.0** (Nogat ECO-099; [A-ADR-054](decisions/0054-nogat-gui-kit.md) erratum 8) is copied whole, byte for byte,
  from Nogat `3d68439` into `src/archiwista/web/nogat/` (was 1.1.0).
  - The strip of the providers' lines knows PIG-PIB's line W (Nogat ECO-092): a PIG-PIB
    version shown with its sidecar's attribution puts „Źródło: PIG-PIB, CC BY 4.0” in the
    strip, the full line staying in the dialog „Źródła i warunki”, where before the whole
    line was in the dialog only.
  - The regulamin templates are version 1.1 with the blocks of CAMELS-PL, E-OBS and PIG-PIB;
    Archiwista fills and links no regulamin, so nothing else changes.
  - The kit's base maps, chart module (its readout over every series, no value of a line
    between a point and a gap) and command form (with its fix of 2026-11-28) are copied
    with it; no page of Archiwista loads them.
- The copies of Nogat's schemas are those of `920603b`: `error_registry.json` of the standard
  numbered 1.4, whose codes name the reasons of a server's jobs and of a provider's
  credentials (`_errors.py` generated again; the codes are unchanged), and
  `commands-1.schema.json` with a command's route on its server and the form fields of its
  options. Archiwista's answers and errors do not change.
- CI: the workflows use setup-uv v10.4.0, and the dependency audit leaves out Latarnik's
  distributions with the ecosystem's other ones (Nogat's templates; ECO-097's non-blocking
  Windows jobs do not apply, Archiwista's CI runs Linux only).

### Fixed

- **The chart's readout box stays inside a narrow chart** (`views/station-chart.js`; Nogat
  ECO-099): it took its side by the half of the chart the cursor was in, so on a phone or in
  a narrow card a box wider than the space on that side ran past the chart's left or right
  edge. It now takes its side by its measured width, as the kit's chart does: right of the
  cursor where it fits before the plot's right edge, else left of it, never past the chart's
  left edge, so a box narrower than the chart stays inside it. The readout already reached
  every series at every point (a chart's variables and a comparison's panels share one grid
  of points), so it is otherwise unchanged.

## [0.4.3] - 2026-11-28

Changes since 0.4.2, a patch from the tag `v0.4.2` (REL-2.4) for Nogat's release set
candidate-17: Obserwator 3.3.1 by tag.

### Changed

- **Obserwator (extra `obserwator`) is re-pinned from the tag `v3.3.0` to `v3.3.1`** (REL-5.1,
  REL-6.4); its range stays `>=3.2.0,<4`, which admits it (REL-5.6; [A-ADR-024](DECISIONS.md#adr-024-data-sources-as-plugins-kartograf-required-imgwtools-optional) erratum 5).
  Kartograf stays `v0.9.0`. **Migration:** `uv sync --locked --all-extras` installs it.

## [0.4.2] - 2026-11-25

Changes since 0.4.1, a patch from the tag `v0.4.1` (REL-2.4) for Nogat's release set
candidate-16: Obserwator 3.3.0 by tag and two contract tests that held Obserwator 3.2's
registry.

### Changed

- **Obserwator (extra `obserwator`) is re-pinned from the tag `v3.2.1` to `v3.3.0`** (REL-5.1);
  its range stays `>=3.2.0,<4`, which admits it (REL-5.6; [A-ADR-024](DECISIONS.md#adr-024-data-sources-as-plugins-kartograf-required-imgwtools-optional) erratum 4). Kartograf stays
  `v0.9.0`. Every version of PIG-PIB's groundwater (`pl.pig.*`) and of Gdańskie Wody
  (`pl.gdanskiewody.*`, off in Obserwator by default) is listed as Obserwator lists it, as a
  known dataset of Poland with its current version, and PIG-PIB's catalog is its provider's.
  Archiwista knows the terms of neither: a version of theirs shown or copied as it is carries
  the attribution of its sidecar, and the station products of a PIG-PIB station only the G and
  Z of its catalog (PIG-PIB's own lines come later). **Migration:** `uv sync --locked
  --all-extras` installs it.

### Fixed

- **Two contract tests of the Obserwator adapter take Obserwator's registry as it is**
  (`tests/contract/test_obserwator.py`, `tests/contract/test_obserwator_stations.py`): a dataset
  without a kind is its own family named by its slug (PMAXTP and, in 3.3.0, Gdańskie Wody's
  station list and month files), and every provider of the registry names its own catalog slot.
  Against Obserwator 3.3.0 three cases failed while the adapter was right.

## [0.4.1] - 2026-11-25

Changes since 0.4.0: the producers of Nogat's release round of 2026-11-25 by tag.

### Changed

- **Kartograf is re-pinned from the tag `v0.8.2` to `v0.9.0`, and Archiwista reads only
  Kartograf 0.9: the adapter's `SUPPORTED_VERSIONS` is `>=0.9.0,<0.10` (was `>=0.8.0,<0.9`), so a
  Kartograf 0.8 installed beside Archiwista is reported incompatible by `archiwista doctor`
  and `GET /sources` (`source_incompatible`).** Obserwator (extra `obserwator`) is re-pinned
  from the tag `v3.2.0` to `v3.2.1`; its range stays `>=3.2.0,<4` (REL-5.6; [A-ADR-024](DECISIONS.md#adr-024-data-sources-as-plugins-kartograf-required-imgwtools-optional)
  erratum 3). **Migration:** `uv sync --locked --all-extras` installs them.

## [0.4.0] - 2026-11-23

Changes since 0.3.3: release 0.4.0, Archiwista's part of Obserwator 3.2.0 (Nogat
ECO-084, ECO-085; [A-ADR-059](decisions/0059-obserwator-3.2.0.md)). It reads the additions within version 1 of Obserwator's
formats: the tiers and captures of operational data (its ADR-030), the hourly series kept
as one version per month (ADR-031) and ČHMÚ's groundwater (ADR-032). Kartograf stays
`v0.8.2`, and Nogat's standard stays 1.1. The index stays at schema version 1 and is
completed in place. Deploy 0.4.0 before Obserwator 3.2.0 writes captures or hourly series
to shared roots, and run `archiwista reindex --store <store>` once for a store Obserwator
3.2.0 wrote to first ([USAGE](USAGE.md#updating-to-040-obserwator-320), "Updating to 0.4.0").

### Added

- **A version shows its tier and publication state (Nogat ECO-084; Obserwator ADR-030 D6;
  [A-ADR-059](decisions/0059-obserwator-3.2.0.md)).** `Version` of the API (the rows of `GET /slots`, `versions` of the file
  card `GET /stores/{store}/slots/{slot}`, `version` of `GET /stores/{store}/versions/{version}`)
  has `tier` (`telemetry` or `operational`: data that are not the provider's verified
  archive) and `publication` (`public` or `private`: the state of the version's source when
  it was written), each as its sidecar records it; `null` is a sidecar that records none,
  verified and public data, and every Kartograf version. `archiwista entry` and `version`
  print them after a version (`, telemetry: operational data, unverified`, `, operational
  data, unverified`, `, private`, `, public`; in Polish `, telemetria: dane operacyjne,
  niezweryfikowane`, `, dane operacyjne, niezweryfikowane`, `, prywatna`, `, publiczna`).
  In the „Katalog” file list, on the file card's version axis and under the chosen
  version's title a version has a badge „telemetria: dane operacyjne, niezweryfikowane” or
  „dane operacyjne, niezweryfikowane” and, when its sidecar records one, „publiczne” or
  „prywatne”; verified data without a recorded state show nothing. Downloads do not
  change: a signed-in person may download a private version (Obserwator ADR-030 D5).
- **Groundwater stations of ČHMÚ (Obserwator ADR-032).** The station kind `groundwater`, an
  observation bore or a spring: `kind` `groundwater` and the new `groundwater_kind` (`bore`,
  `spring`, else `null`) on the items of `GET /stations`, `GET /stations/timeline`,
  `GET /stations/{code}` and the points of `GET /map/stations`, and `?kind=groundwater`;
  `archiwista stations` prints `groundwater (bore)`. The product „Stacje wód podziemnych”
  on the map and in the „Katalog” draws them as a diamond (brown in the legend and the
  lists), named „stacja wód podziemnych: otwór obserwacyjny” or „…: źródło” in tooltips,
  lists, the Timeline and the station card; the Katalog's „Rodzaj stacji” has „stacje wód
  podziemnych”, and a groundwater product has no type chips. The location sources
  `cz.chmu.groundwater_now` („bieżące metadane ČHMÚ, wody podziemne”),
  `cz.chmu.groundwater_stations` („wykaz obiektów ČHMÚ, wody podziemne”) and
  `pl.imgw.meteo_details` (the station page of IMGW-PIB's hydrological service, meteo
  stations) are named, and the variables `H_asl` [m] („rzędna zwierciadła wody”) and
  `spring_yield` [l/s] („wydajność źródła”) are named on the card and in tooltips.
  Groundwater data take the year type remembered for meteo data (the hint reads „…
  zapamiętywany dla danych meteorologicznych i wód podziemnych”).
- **Weekly and hourly series are indexed with their coverage ([A-ADR-059](decisions/0059-obserwator-3.2.0.md)).** A series of
  weeks (ČHMÚ's `cz.chmu.groundwater_weekly`) counts calendar weeks, Monday to Sunday, and
  a week belongs to the year of its Monday; a series of hours (`pl.imgw.hydro_subdaily`,
  `cz.chmu.hydro_subdaily`) counts UTC hours. `time_unit` of the station and dataset answers
  is `day`, `week`, `month`, `half_year` or `hour`. Of an hourly series a variable's
  `first` and `last` and a gap's `from` and `to` are UTC times `YYYY-MM-DDTHH:MM:SSZ` (the
  start of the hour), and a label writes a gap `2026.09.15 06:00–11:00 UTC`; a weekly gap
  runs from the Monday of its first week to the Sunday of its last. The station card, the
  Timeline and the comparison count such a series in weeks or hours and give hours in UTC
  („wartości RRRR.MM.DD GG:MM UTC–…”).
- **A series kept as one version per month is one series (Obserwator ADR-031).** The
  monthly slots `series:<key>:<YYYY-MM>` of an hourly dataset are joined into one series of
  the dataset: its known periods, values and gaps run across the months, `series_version`
  is the latest month's version and `file` the station's file of the latest month that has
  it, and the new `months` (`YYYY-MM`, in order; empty for a series of one version) of
  `StationSeriesItem` and `StationDatasetItem` lists them. The station card's „Pochodzenie”
  has a row „Miesiące szeregu”. When any month's version changes, a scan reads every month
  again.
- **A series of a unit Archiwista does not know is skipped, never a failure (Nogat
  ECO-085).** Its versions stay listed with their tier and publication; the coverage of its
  stations is not read, the scan records its slots (the index table `skipped_series`) and
  gives one warning notice `series_skipped` per dataset, again only when the version of one
  of its slots changes or on a full scan.

### Changed

- **Obserwator (extra `obserwator`) is 3.2.0 (tag `v3.2.0`, was `v3.1.0`), and Archiwista
  reads only it: the adapter's `SUPPORTED_VERSIONS` is `>=3.2.0,<4` (was `>=3.1.0,<4`), so
  an Obserwator 3.1 installed beside Archiwista is reported incompatible by `archiwista
  doctor` and `GET /sources` (`source_incompatible`).** Kartograf stays `v0.8.2`.
  **Migration:** `uv sync --locked --all-extras` installs it ([USAGE](USAGE.md#updating-to-040-obserwator-320), "Updating to 0.4.0").
- **The first start completes the index in place.** The index stays at schema version 1:
  `versions.tier`, `versions.publication`, `stations.groundwater_kind`, the table
  `skipped_series` and the column `series_catalogs.months` are additions within version 1,
  and `series_catalogs` is rebuilt in place with its rows for the units `week` and `hour`.
  Nothing is emptied (the job history stays) and no full scan is needed; versions of
  Obserwator 3.2.0 that an older Archiwista indexed get their tier and publication from one
  `archiwista reindex --store <store>` ([USAGE](USAGE.md#updating-to-040-obserwator-320), "Updating to 0.4.0").
- **No chart of an hourly or weekly series.** The station card's chart offers daily,
  monthly and annual series only, also when the address names an hourly or weekly one;
  `GET /stations/{code}/series` with `dataset` of such a series and `GET /stations/compare`
  of one answer `400` with `details.reason` `no_chart` (`details.unit` `hour` or `week`),
  which the comparison shows. Obserwator's interface draws the hourly chart.
- A version of a month of an hourly series has the data year of its month
  (`request.month` of its sidecar). A series whose unit Archiwista does not know is refused
  by the adapter as `unsupported` (reason `series_unit`) before its file is read, no longer
  as a producer error (`series_unreadable`).

## [0.3.3] - 2026-11-22

Changes since 0.3.2: release 0.3.3, a patch for Nogat's release round of 2026-11-21. It
adapts Archiwista to Obserwator 3.1.0 and to Nogat's standard 1.1 (the providers'
identifiers, a fix of 0.3.3; the names
of the files it hands to a person; the strip folded on a phone; Nogat's kit 1.1.0) and fixes
a page error in Firefox.

### Changed

- **ČHMÚ's identifiers are its national acronym without diacritics (Nogat ECO-082;
  Obserwator 3.1.0), a fix of 0.3.3.** The
  provider `CHMI` is `CHMU` (in the API's `provider`, the filters
  `?provider=`/`--provider`, a station's reference `<store>/CHMU/<code>`), its dataset
  keys `cz.chmi.*` are `cz.chmu.*` (catalog slot `catalog:cz.chmu.stations`) and the store
  directories follow (`series/versions/chmu_*`, `stations/versions/chmu_stations`,
  `analyses/versions/cz.chmu`). A station's `location.source` (`location_source`) is the
  key of the dataset its position came from: `api_hydro` is `pl.imgw.hydro_now`,
  `api_meteo` `pl.imgw.meteo_now`, `chmi_hydro_now` and `chmi_hydro_meta3`
  `cz.chmu.hydro_now`, `chmi_hydro_stations` `cz.chmu.hydro_stations`, `chmi_meteo_now`
  `cz.chmu.meteo_now` and `chmi_meteo_stations` `cz.chmu.meteo_stations`; `static` and
  `user` stay, and the „Katalog” labels them as before. The plugin interface's
  `DataOrigin` values `chmi_file` and `chmi_processed` are `chmu_file` and
  `chmu_processed` ([A-ADR-055](decisions/0055-provider-attribution.md) erratum 5). Obserwator's CSVs end with `attribution` and
  `terms_notice` alone, which Archiwista did not read. **Migration:** the old names are
  not read or translated. The raw root stays: Obserwator 3.1.0 reads its archives' older
  sidecars under the new key and provider (their raw `dataset` stays as written). Build a
  new Obserwator data root with Obserwator 3.1.0 from the raw root (`obserwator series
  build --root NEW --raw-root RAW --dataset <key>` for each dataset, `obserwator store
  catalog --root NEW --raw-root RAW --provider IMGW` and `--provider CHMU`, `obserwator
  analyses build --root NEW`), set it as the store's `obserwator_data` („Katalog danych
  Obserwatora”), then rebuild the index with `archiwista reindex --store <store>`; pin a
  project's ČHMÚ series and catalog versions of the old data root again from the new one
  ([A-ADR-032](decisions/0032-imgwtools-source.md) erratum 3; [USAGE](USAGE.md#updating-to-033-obserwator-310), "Updating to 0.3.3").
- **IMGW-PIB's provider id is `IMGW` (Nogat ECO-082 as extended on 2026-11-21, DEV-2.5;
  Obserwator 3.1.0), a fix of 0.3.3.** The provider `IMGW-PIB` is `IMGW` in the API's
  `provider`, the filters `?provider=`/`--provider`, a station's reference
  `<store>/IMGW/<code>` and the index; a hand-off's `provenance.series.source` is `imgw`.
  Its slugs start with its acronym as ČHMÚ's do: the series
  directories `series/versions/hydro_daily`, `meteo_precip_daily`… are
  `series/versions/imgw_hydro_daily`, `imgw_meteo_precip_daily`… and its station catalog
  moves from `stations/versions` itself to `stations/versions/imgw_stations`, beside
  `chmu_stations`; PMAXTP, grouped by its slug for want of a family, is the product
  `imgw_pmaxtp` (was `pmaxtp`; the catalog filter `product`). The keys `pl.imgw.*` and the
  licence id `IMGW-PIB` stay. Text for a person keeps the institute's acronym: the
  interface (a station's badge, its card, the lists, the comparison, the timeline, the
  chart's annual note, a dataset's chip) and the command line's text name the providers
  „IMGW-PIB” and „ČHMÚ” by their ids, where they showed the id before; the attribution
  lines are unchanged ([A-ADR-032](decisions/0032-imgwtools-source.md) erratum 4).
  **Migration:** as for ČHMÚ above: `IMGW-PIB` is not read or translated, the index is
  rebuilt from a data root Obserwator 3.1.0 built (it reads the raw root's stored sidecars
  with the provider `IMGW-PIB` as `IMGW`), a script that passes `--provider IMGW-PIB`
  passes `IMGW`, and a project's IMGW-PIB series and catalog versions of the old data root
  are pinned again from the new one.
- **Obserwator (extra `obserwator`) is 3.1.0 (tag `v3.1.0`, was `v3.0.1`), and Archiwista
  reads only it: the adapter's `SUPPORTED_VERSIONS` is `>=3.1.0,<4` (was `>=3.0.0,<4`),
  so an Obserwator 3.0 installed beside Archiwista is reported incompatible by `archiwista
  doctor` and `GET /sources` (`source_incompatible`), as its data use the old names above.**
  **Migration:** `uv sync --locked --all-extras` installs it. Kartograf stays `v0.8.2`.
- With Obserwator 3.1.0 a series version may hold chosen stations and years only
  (`subset` of `series.json`, Obserwator ADR-026). Archiwista reads it as any version:
  on the coverage labels, the timeline and the card the years not chosen are „nieznany”,
  not gaps; a station not chosen has no series of the dataset, as a station without
  series (on the map a point without coverage colour); a hand-off spans the version's
  values. ČHMÚ's `cz.chmu.meteo_daily` has six files per station (`snow/…-SCE.csv`,
  `snow/…-SNO.csv` beside the four before) and the variables `snow_cover` and
  `fresh_snow` [cm], which the coverage and the card list as they list IMGW-PIB's. The
  `formula_versions` and `derived` of Obserwator's analyses exports are not read by
  Archiwista, which lists stored analyses as versions only.
- **Files Archiwista names for a person follow Nogat's one pattern
  `<tool>_<content>_<qualifiers>.<extension>` (DEV-19.21, ECO-083).** The comparison's
  „Eksportuj CSV” saves
  `archiwista_comparison_<a>_<b>.csv`, the sides' titles by the kit's `nameSlug`
  (`archiwista_comparison_nmt-2020_nmt-2024.csv`, was `porownanie-NMT_2020-NMT_2024.csv`);
  the action log's export (`GET /log/export`, „Eksportuj CSV”/„Eksportuj JSON Lines”) is
  `archiwista_log_2026-11-21_143022Z.jsonl` (was `archiwista-log-20261121T143022Z.jsonl`);
  an export's ZIP (`GET /projects/{project}/exports/{name}/zip`, „Pobierz ZIP”) is sent as
  `archiwista_export_<project>_<name>.zip` (`archiwista_export_raba_raba-2024.zip`), while
  the file in `eksport/` keeps the name the person gave; the hand-off is the kit's
  (below). `project-export`'s folders and ZIP, a stored file sent as it is and a CLI
  `--output` keep their names.
- **Nogat's kit 1.1.0** (Nogat ECO-081; [A-ADR-054](decisions/0054-nogat-gui-kit.md) errata 5 to 7) is copied whole, byte for
  byte, from Nogat `4d755ee` into `src/archiwista/web/nogat/` (was 1.0.0).
  - On a phone (up to 860 px) the strip of the providers' lines of a view or a card is one
    line, its lines cut with an ellipsis, followed by „więcej”, which unfolds them in place
    („zwiń” folds them again), and „Źródła i warunki”; wider screens are unchanged (Nogat
    ECO-080, DEV-20.5).
  - „Plik przekazania” of the station card saves the hand-off as
    `archiwista_handoff_<subject>.json`, the subject in lower-case ASCII with `-` between
    its words (`archiwista_handoff_nowy-sacz-q-maksima-roczne.json`), no longer
    `<subject>.handoff.json` (Nogat ECO-083, DEV-19.21); Hydrolog opens it as before. The
    texts that named the file follow (the button's title, `stations handoff --help`).
  - The regulamin templates `nogat-terms.md` and `.html` name ČHMÚ's block `chmu` instead of
    `chmi` (ECO-082), and the kit holds the operators' draft regulamin
    `nogat-terms-operator.md` (ECO-079). Archiwista fills and links no regulamin, so nothing
    else changes.
- The copies of Nogat's schemas follow the standard 1.1: `error_registry.json` is that of
  the standard numbered 1.1 (`_errors.py` generated again; the codes are unchanged), and
  `handoff-1.schema.json` is Nogat's of `263e83c`, whose first example records Hydrolog
  0.9.0's result; the schema
  itself is unchanged.

### Fixed

- **Leaving a page in Firefox while it loads raises no error of the page** (CI of `develop`
  `9e9e365`, 2026-11-21; `web/src/api.js`, `downloads.js`, `search.js`, `feedback.js`,
  `shell.js`): Firefox stops the loads of a page being left before `pagehide` and still
  runs the page's handlers. An answer whose body it stopped rejected with `AbortError`,
  which the readers of the shell (the downloads, the count of running jobs) took for a
  fault of the page; now a body that does not come whole is the network's problem, as a
  request without an answer is, in Chromium too (whose readers got a `TypeError`). The
  stylesheets of the downloads, the search and „Zgłoś uwagę”, which the shell adds after
  it is shown, and the modules of a card leave the part unstyled or the card unshown when
  they do not load, instead of an uncaught „Stylesheet not loaded”.

## [0.3.2] - 2026-11-20

Changes since 0.3.1, to be released as 0.3.2: defect fixes only.

### Fixed

- **A line pasted before the list of producers loads is no longer refused** (found by
  Nogat's `verify-candidate` of candidate-7 on Linux; `web/src/map/source.js`): „Zaplanuj…”
  of „Wklej polecenie producenta” decided whose the line was from the producers of
  `GET /api/v1/sources`, and before that answer came the list was empty, so a line pasted
  at once was refused with „Nie wiadomo, czyje to polecenie: zacznij je od nazwy
  producenta ().”. The button now waits, disabled, until the list is loaded; when the
  list cannot be loaded the step's producer still decides, as before.
- **A hand-off to Hydrolog spans the variable's values, not decades of `null` before
  them (found by the scenario test of 2026-11-15; `services/station_handoff.py`).** Without
  `from` and `to`, `GET /api/v1/stations/{code}/handoff` (`archiwista stations handoff`,
  „Do Hydrologa”) took the chart's default range, the known span of the variable's label,
  which covers every year the store's archives know for the station: Q of a gauge
  measured since 1970-11-01 began on 1950-11-01 with 7,305 `null` days, and its
  annual maxima had 20 empty years 1951–1970 not named in `left_out`. A daily hand-off now
  runs from the variable's first value to its last, and an annual one from the first to the
  last year with a maximum; the gaps between stay `null`, and a range asked is kept as
  before (a bound asked beyond the values ends the default one there).
- **„Projekty” shows the providers' lines of the data its projects pin (found by the scenario
  test of 2026-11-15/16; [A-ADR-055](decisions/0055-provider-attribution.md), Nogat DEV-20.5).** The list and the card of „Projekty”
  showed the sets and their pinned versions without the strip of sources and „Źródła i
  warunki” that every other view with data has, and neither `GET /projects` nor
  `GET /projects/{project}` carried the lines. Both answers now have `attribution` and
  `terms_notice`: the card those of every version its pins name that the index knows (the
  lines of the data's origin; for Kartograf the sidecar's attribution, as in the project's
  `ATTRIBUTION.txt`), the list those of the listed projects merged, each line once; both
  empty without such data. The view shows them in its one strip at the foot of the list,
  nothing without lines, and `archiwista projects` and `archiwista project` end their text
  with them.
- **The guide says how to mount an encrypted SMB share that holds a store (found by the
  scenario test of 2026-11-15/16).** A download into a test store on an SMB 3 share,
  while another one ran, failed one BDOT10k call with „Failed to extract or save the
  BDOT10k package (0203.gpkg): [Errno 12] Cannot allocate memory”. The page cache, which
  counts against a service's `MemoryMax`, was not the cause; the kernel reclaims it. The
  share is mounted with `seal` and the CIFS client's default `rsize` and `wsize` of 4 MiB,
  so the kernel encrypts each request in one contiguous buffer of 64 KiB, and on the busy
  test computer, its memory fragmented, it refused one (`page allocation failure: order:4`
  in `crypt_message`): `close()` of the file Kartograf copied into the store failed. [USAGE](USAGE.md)
  ("Team server", "When something does not work") now mounts such a
  share with `rsize=1048576,wsize=1048576`, whose buffer of 16 KiB the kernel does not
  refuse. Archiwista itself is unchanged.
- **A snapshot test no longer depends on where `TMPDIR` lies, and an interface test shows
  a project readable by its folder's group (found by the scenario test of
  2026-11-15/16).** `test_published_files_read_only` expected the snapshot's working
  directory `0700`, but its data folder took its mode from the tests' temporary directory,
  and below a set-group-ID directory the system made that directory `2700`; the data folder
  is now made `0750`. The other test the finding named,
  `test_a_project_the_server_writes_is_readable_by_its_folders_group`, had failed through
  the umask (fixed in 0.3.1), not the set-group-ID bit; its project folder now has
  another group of the account than its own when there is one, so the test checks that the
  entries keep the folder's group, not the account's. A new interface test creates a project
  with an area in the form and changes it under `umask 077` in a `2750` folder of a group,
  and finds `0640` files and `2750` directories of that group, which another account of the
  group (Hydrograf's bootstrap) reads. Archiwista itself is unchanged.
- **An interface test of the year buttons no longer fails under load (the gate of
  2026-11-15).** `test_year_buttons_select_layer_and_tiles`
  opened the map with an area and no position and took the count of every outline once the
  address had stood still for 0.6 s. The map frames the area only when both the map and the
  area's answer are there, so when that answer came late the count taken was the home view's
  („16 obrysów w widoku”) and the one after the year was cleared the framed area's („11
  obrysów w widoku”). The test now waits until the address's centre lies in the area before
  it takes the count. The interface is unchanged.
- **The interface starts when one of its files could not be fetched (the gate of
  2026-11-10; `web/src/boot.js`).** The interface is about
  forty ES modules that the browser fetches at once over six connections, and Chromium
  cancels the requests still waiting when the computer's network changes
  (`net::ERR_NETWORK_CHANGED`: a VPN, another Wi-Fi network, a container started on the
  computer). One module missing left the page on its spinner for good; in that gate the
  sign-in page of `test_a_temporary_password_is_changed_before_the_shell_opens[chromium]`
  never appeared. The page now loads once more by itself; when that load fails too it says
  „Nie udało się wczytać Archiwisty.” with the button „Wczytaj ponownie”, and it never
  reloads in a loop.

### Changed

- Kartograf is re-pinned from `v0.8.1` to `v0.8.2`, its patch in Nogat's release set
  candidate-10 (`pyproject.toml`, `uv.lock`): the USDA texture classes on the lines clay =
  20 % and clay = 27 % follow the Soil Survey Manual, so an HSG raster that a job computes
  now gives C instead of B on those cells (Kartograf CHANGELOG `[0.8.2]`). HSG versions a
  store already holds are reused for the same inputs; Kartograf's CHANGELOG says how to
  compute them again. The supported range is unchanged.

## [0.3.1] - 2026-11-18

Changes since 0.3.0, to be released as 0.3.1: defect fixes only.

### Fixed

- **A test of the project's permissions no longer depends on the umask (found by Nogat's
  integration run of candidate-5).** `test_a_project_the_server_writes_is_readable_by_its_folders_group`
  set `umask 077` only after its installation was made, so under the umask 022 of a systemd
  unit the index got `0644` and the test failed; the installation is now made under
  `umask 077`, as `archiwista serve` makes it. Archiwista itself is unchanged.
- **Two tests of the render pool no longer fail under load (found by Nogat's integration run
  of candidate-5).** `test_unreadable_cached_as_code_and_timeout_not_cached` and
  `test_retry_passes_over_cached_verdict_and_remembered_timeout` gave every probe a 1 s limit,
  which also covered the start of a render process, so on a loaded machine a probe that should
  answer timed out (`PreviewTimeoutError`). Only the requests meant to time out have the 1 s
  limit now; the others keep the operation's own. The pool is unchanged.
- **Two Firefox interface tests are known failures under Playwright 1.65.2 (found by Nogat's
  integration run of candidate-5).** With Playwright 1.65.2 and its Firefox 159,
  `test_an_incomplete_year_is_a_hollow_dot_whose_tooltip_names_the_missing_half[firefox]` and
  `test_legend_counter_and_chips_stand_beside_the_map[firefox]` crashed the page's content
  process. The cause lies in the browser and its driver, not in the page: Playwright 1.65 names
  an element by its `aria-labelledby` through `ariaLabelledByElements`, and Firefox 159 crashes
  when it names such an element in its own world and then in the page's. Under Playwright 1.65.2
  the two cases are now a strict expected failure with the reason „Firefox 159 / Playwright
  1.65.2 content-process crash”; with the Playwright 1.64.0 of the lock they run and
  pass, and in Chromium they run as before. The interface is unchanged.
- **`archiwista jobs list`, `show`, `log` and `plan` answer while a scan writes the index
  (found by the scenario test of 2026-11-15/16).** The command's job supervisor pruned old
  jobs, wrote the configured stores and recovered jobs at its start, all writes of the index,
  so while a scan of another process held the index's write lock past the busy timeout (10 s)
  the read ended with exit 8 `store_unavailable`, „Nie można uruchomić zadania: database is
  locked”. That upkeep is now left for its next turn while the index is busy (the scheduler
  prunes and recovers, and the stores follow the settings before a job starts), and a reading
  command that cannot open the jobs says „Nie można odczytać zadań” instead of „Nie można
  uruchomić zadania”.
- **A closed set keeps the project's area (found by the scenario test of 2026-11-15/16;
  [A-ADR-049](decisions/0049-projects-in-archiwista.md) erratum 9).** `PUT /projects/{project}/area` and `archiwista project-area` changed
  or cleared the area of a project holding a closed set and answered `200`, while the set kept
  its digest (`digest_state: ok`), so Hydrograf would bootstrap the closed set over the new
  area. Another area or none is now refused while the project holds a closed set: `409
  conflict`, reason `set_closed`, the set in `details.group`, and nothing is written; the same
  area again is accepted. To change the area, open each closed set for editing („Otwórz do
  edycji”) first.

### Changed

- Kartograf is re-pinned from `v0.8.0` to `723d430f` and Obserwator (extra `obserwator`)
  from `v3.0.0` to `f3b42e0`, their commits of 0.8.1 and 3.0.1 in Nogat's release set
  candidate-7 (`pyproject.toml`, `uv.lock`); the release commit replaces them with the tags.
  The supported ranges are unchanged.

## [0.3.0] - 2026-11-16

The first tagged release, a member of the first joint release of the Nogat ecosystem
(Nogat release set candidate-6). One release holds v0.3 "Actions", v0.4 "Team", the
projects in Archiwista's own file ([A-ADR-049](decisions/0049-projects-in-archiwista.md)) and the built part of v0.5 "IMGW
stations"; an entry marked "v0.4"
belongs to "Team". It needs Kartograf 0.8.0 and, for the extra `obserwator`, Obserwator
3.0.0.

Known limitations, deferred to the next release:

- Changing the area of a project with a closed set is accepted and leaves the set's digest
  `ok`.
- An export is one synchronous request (about 3.5 minutes for 2.8 GB) and the interface
  shows neither its size nor its progress.
- A download that ends `partial` pins nothing, also when the producer's source fails during
  it or another job of the team takes positions.
- An area's `countries` come from its bounding box; `archiwista jobs list` during a
  scan ends with `store_unavailable`; `archiwista doctor` checks the port on
  `127.0.0.1` only.
- The daily station hand-off to Hydrolog begins at 1950-11-01 instead of the variable's
  known range.
- A set has no route of its own, `GET /projects/{project}/groups/{group}`.
- „Projekty” has no strip of the data's sources, and an export's `README.txt` and
  `ATTRIBUTION.txt` cannot be opened from the interface.
- 30 frames per second or more on the map with 5,000 footprints stays unverified without
  a hardware GPU; the archive badge of the stations is not built.

### Added

- Nogat's server logs (Nogat DEV-12.4 to DEV-12.9, ECO-066; [A-ADR-057](decisions/0057-nogat-server-logs.md)): `archiwista serve`
  keeps an access, an application and a lifecycle log as JSON Lines of `nogat-log/1` in
  `<state_dir>/archiwista/logs/<kind>-YYYY-MM-DD.jsonl` (UTC dates) and deletes each file
  14 days after its date, at the start and at every midnight UTC. `state_dir` is a new key
  of `nogat.toml` (`[archiwista]` before `[nogat]`; default the user state directory of
  `nogat`, `~/.local/state/nogat` on Linux), which `archiwista doctor` reports. The access
  log has one record per request, the refusals of the security checks included (`method`,
  `path` with its query, the values of tokens, keys, search texts and names dropped,
  `status`, `bytes`, `duration_ms`, `agent` the class of the client, a random `request_id`
  the client never gets); the interface's files and the map tiles answered below 400 are
  left out, and no log holds an IP address, a cookie or the User-Agent. The application log
  has the warnings and errors of the server and of its job and render processes (a job's
  own log is unchanged). Standard error, and so a service's journal, gets only the
  lifecycle records (`start` with the origin alone, never the startup token;
  `stop`; `prune`) and the errors reduced to their type, whatever `--verbose`, `--quiet`
  or `ARCHIWISTA_LOG_LEVEL` say. Nogat's reference module is copied byte for byte into
  `src/archiwista/nogat_logging.py` and its schema into
  `schemas/nogat/record-1.schema.json`, both from Nogat `f370afe`; the README gives the
  `jq` command that reads the logs.

- Obserwator's data root beside its raw root in a store ([A-ADR-056](decisions/0056-obserwator-raw-and-data-roots.md); Obserwator's
  ADR-017): the new store field
  `obserwator_data` (`config.toml`, `GET`/`PUT /settings` `StoreSettings.obserwator_data`,
  „Katalog danych Obserwatora” in the wizard and „Ustawienia”) names the directory of
  `obserwator-data.json` with the series, station catalogs and analyses Obserwator builds
  offline; Archiwista only reads it. Each directory is probed by its kind, and a root of
  the other kind is refused with the new reason `wrong_root`. One scan reads both
  directories, and every path stays relative to the root of its first part (`series/`,
  `stations/`, `analyses/` in the data root), so indexed paths and project pins are the
  ones of the single store before, with no index rebuild. The items of `GET /sources` gain
  `default_data_root` (Obserwator's `store_root(kind="data")`), which the wizard offers
  under the empty data-root field and `archiwista doctor` prints; source plugins may
  answer the new optional capability `DataRootAdapter` (`probe_data`,
  `default_data_root`; in `archiwista.sources`). The guide ([USAGE](USAGE.md)) has the steps for an
  administrator.

- The lines of the state borders a station catalog was checked against (Nogat DEV-20.9,
  DEV-20.11, ECO-068; [A-ADR-055](decisions/0055-provider-attribution.md) erratum 3): where a station's place (a position or the
  reason it has none) comes from Obserwator's catalog, its GUGiK line „Źródło: Główny
  Urząd Geodezji i Kartografii – GUGiK, PRG (wytworzono …, pozyskano …); dane
  przetworzone” and its ČÚZK line for RÚIAN are carried as the catalog writes them, with
  the catalog's products and days: in `attribution` of `GET /stations`,
  `/stations/timeline`, `/stations/compare`, `/stations/{code}`, `/map/stations`, the
  catalog version's card, `/slots`, the exports' `ATTRIBUTION.txt` and README.txt, and in
  the strip, which shows them short („Źródło: GUGiK (PRG)”, „Źródło: ČÚZK, CC BY 4.0”).

- The lines the data providers' terms require, with every product of their data
  ([A-ADR-055](decisions/0055-provider-attribution.md); Nogat ECO-060, DEV §20): the source of IMGW-PIB's data and, once processed,
  the mark of processing, with the hydrological service hydro.imgw.pl named where station
  positions are shown; PMAXTP's source, mark and monograph; ČHMÚ's credit with CC BY 4.0
  and what was done; then the IMGW-PIB terms of use and the addresses of the terms that
  apply. They are quoted byte for byte in Polish whatever the language, in the standard's
  order and each once, and chosen by the data's provider and form, not taken from the
  sidecars, so stores of older Obserwator versions get them too. The interface shows them
  visibly in a block „Źródło danych i warunki” under the station chart, on the station
  card below its tabs, under the Katalog's station list, the map, the station comparison,
  the Katalog page and the version comparison, and on the file card above its tabs; the
  station card, the station comparison and the file card copy them with „Kopiuj
  atrybucję”, and the comparison's CSV gains the trailing columns `attribution` and
  `terms_notice`. The answers of `GET /stations`, `/stations/datasets`,
  `/stations/timeline`, `/stations/compare`, `/stations/{code}`,
  `/stations/{code}/coverage`, `/map/stations`, `/slots` and `/compare` gain the arrays
  `attribution` and `terms_notice` (empty without such data), and the text output of
  their commands ends with „Źródła danych i warunki korzystania:” and the lines. The
  station hand-off to Hydrolog (`nogat-handoff/1`) carries both arrays, each left out when
  empty. An export folder has `ATTRIBUTION.txt` at its root (also in its ZIP), and the
  user guide a slide „Źródła danych i warunki”. Source plugins may answer the new
  optional capability `DataOriginAdapter.data_origin` (`DataOrigin` in
  `archiwista.sources`); the Obserwator plugin does.

- The source interface's `EntryMeta` carries the core every Nogat sidecar has (DEV-19.16):
  `provider` (the organisation that publishes the data), `written_by` (the package that
  wrote the file) and `producer_version`, each `None` when the producer does not know it.

- „Aplikacje” in the top bar ([A-ADR-054](decisions/0054-nogat-gui-kit.md); Nogat ECO-058, DEV-15.4): Nogat's menu of
  the ecosystem's GUIs, the
  same in each of them, lists the GUIs the deployment names in the table `gui` of
  `nogat.toml` (`[nogat.gui]`, e.g. `hydrolog = "http://127.0.0.1:8070/"`; an address
  absolute or a path on this host) with their marks, Archiwista marked „Ta aplikacja”,
  and opens each in a tab of its own (`nogat-<name>`). Without another GUI in the file
  there is no menu: there are no built-in addresses. `archiwista serve` reads the table
  at its start and `GET /session` answers it as `gui` (`{}` without it); `archiwista
  doctor` names it and its table, and a `gui` that is not a table of addresses stops
  every other command as the other keys of the file do. Nogat's GUI kit 0.1.0 (the menu,
  the hand-off module, the marks) is copied byte for byte into
  `src/archiwista/web/nogat/`, checked against its own `nogat-kit.json`.

- Archiwista reads `nogat.toml`, the settings file the Nogat tools share ([A-ADR-053](decisions/0053-nogat-toml.md);
  decided 2026-11-09): the path in `NOGAT_CONFIG`, else
  `~/.config/nogat/nogat.toml`, each key from `[archiwista]` before `[nogat]`. A value
  comes from the first of: Archiwista's own setting, `nogat.toml`, the built-in default.
  `data_dir` puts the index, the state database, `jobs/`, `areas/` and `work/` in
  `<data_dir>/archiwista/`, as every tool keeps its data in `<data_dir>/<tool>`;
  `cache_dir` puts `cache/` and `previews/` in `<cache_dir>/archiwista/`, and no project's
  data folder may overlap them; `lang` (`pl` or `en`) is the language of the text for a
  person on the command line (help, a command's output, the line before an error
  document), Polish by default, while `--json` stays English and the API follows
  `Accept-Language`. `config.toml` stays in `~/.config/archiwista/`, and the
  `NOGAT_<KEY>` variables are not read. Without the file, or without these keys, nothing
  moves. A file Archiwista cannot use (not TOML, a table that is not one, a relative
  directory, a `lang` other than `pl` or `en`, a file `NOGAT_CONFIG` names that does not
  exist) stops every command but `archiwista doctor` with `validation_error` (reason
  `shared_settings`); `archiwista doctor` names the file and where the data directory,
  the caches and the language come from.

- A station's series handed to Hydrolog ([A-ADR-052](decisions/0052-station-series-to-hydrolog.md)): „Do Hydrologa”
  under the chart of the
  station card chooses the data („wartości dobowe” of a series of days, or „maksima
  roczne (pełne lata hydrologiczne)”) and the variable, whatever chart is shown, and its
  „Kopiuj do Hydrologa” and „Plik przekazania” write Nogat's
  `nogat-handoff/1` around Hydrolog's `hydrolog-series/1`, which Hydrolog's „Statystyka
  przepływów” opens with „Wczytaj z Archiwisty”: every day of the variable's daily
  series (over the chart's range when the chart shows that series; `null` without a
  value), or the annual maxima of
  complete hydrological years, the years missing a half left out and named beside the
  buttons and in `provenance.series.left_out`. `GET /stations/{code}/handoff` and
  `archiwista stations handoff KOD --variable Q [--resolution annual]` write the same
  document; a monthly series is refused (`no_daily_series`). The schemas are copied
  unchanged into `schemas/nogat/handoff-1.schema.json` and
  `schemas/hydrolog/hydrolog-series-1.schema.json`.

- Charts of monthly series and of annual extremes on the station card ([A-ADR-051](decisions/0051-monthly-and-annual-charts.md)):
  a series of months
  (`pl.imgw.hydro_monthly`) is drawn per quantity, H, Q or T, the monthly mean as the line
  inside the band from the monthly minimum to the maximum, as IMGW-PIB publishes them;
  „Roczne (z charakterystyk półrocznych)” draws, per hydrological year, the annual maximum
  (solid) and minimum (dashed) Archiwista finds in the half-year characteristics, the
  greater of the winter and summer maxima and the lesser of their minima, with their days,
  half and occurrences in the tooltip; a year with one half only is a hollow point
  „niepełny rok: brak półrocza zimowego/letniego”. A station with half-year
  characteristics only opens on the annual chart instead of „Stacja nie ma szeregu…”.
  `GET /stations/{code}/series?resolution=annual` and `archiwista stations series KOD
  --resolution annual` give the same values, marked `derived: "annual_extremes"`; the
  station card's answer names its charts (`charts`). The source interface gains
  `SeriesValuesAdapter.statistics_of`, `SeriesValues.occurrences` and `Statistic`.

- Obserwator's commands ([A-ADR-050](decisions/0050-obserwator-commands.md)):
  IMGW-PIB and ČHMÚ data are fetched and refreshed from Archiwista as Kartograf's are.
  The Obserwator source offers the commands that write its store, `store sync` (the
  archives of datasets and years, then their series), `store catalog` (a provider's
  station catalog) and `series build`, with Obserwator's Polish texts, in `GET
  /commands`, `archiwista commands list|parse|validate|format`, the plan window, a line
  pasted in the map's step „U źródła” (it ignores the area it was only offered: the
  archives are files of the whole country) and the new section „Polecenia producenta”
  of the Store view, a form of those commands that opens the plan window. A `check`
  job plans a run (`obserwator-plan/1`: each archive with its size, the series), a
  `download` job runs the plan with progress and can be cancelled, a source changed
  since the plan fails its position as `stale_plan`, and the index reads the
  Obserwator directory again when the job ends, so the stations and series are there.
  A project's IMGW pins are checked, re-pinned and restored ("Sprawdź aktualizacje",
  "Przepnij", "Przywróć brakujące"). A pasted Obserwator line given an area chosen in
  the field is refused with `no_area_option`; `POST /availability` refuses Obserwator
  (`no_availability`).
- "Zgłoś uwagę" (Hydrograf's feedback): a button of the top bar opens a window where
  anyone signed in describes a fault or an idea (up to 5,000 characters, with a
  counter), may leave a name or an e-mail address (up to 200) and attaches the
  diagnostics unless they uncheck them: the interface's last 50 events (each API call
  with its status, duration and, for a refusal, its `code` and `details.reason`; script
  errors), the view with its parameters and the environment, at most 100,000
  characters, never a request's body, a token or a file's content; "Pokaż co zostanie
  wysłane" shows exactly what is sent. The report is kept in the state database
  (schema version 5, table `feedback`) with the account that sent it, none for the
  owner of a local installation. Administrators read the reports newest first in the
  new view "Zgłoszenia" (unread count, "nowe" badges, the whole report with its
  diagnostics, "Oznacz przeczytane"/"Oznacz nieprzeczytane", "Usuń" after a
  confirmation). API: `POST /api/v1/feedback` (any session, `201 {id, status}`),
  `GET /api/v1/admin/feedback?limit&offset` (`{items, total, unread_count}`),
  `PATCH /api/v1/admin/feedback/{id}` (`{is_read}`, answers the report) and
  `DELETE /api/v1/admin/feedback/{id}` (`204`), the last three for the role `admin`
  (`feedback.manage`; others `403 permission_denied`, logged), `404` (reason
  `feedback_not_found`) for an unknown report. `archiwista state export` does not
  hold the reports: back up `state.sqlite` with SQLite's `.backup` to keep them.
- Sets in the making ([A-ADR-049](decisions/0049-projects-in-archiwista.md) erratum 6): a project's set is open, "w budowie",
  while it is built from several plan windows and hand-picked versions of one
  producer, and closed once complete. "Zamknij zestaw" freezes it and writes
  `closed_at`, `closed_by` and `pins_sha256`, the SHA-256 of the lines
  `<producer>\t<version>\t<sha256>\n` of its pins sorted by producer and version
  (`archiwista.projects.document.pins_digest`), so a reader (Hydrograf) can tell the
  set has not changed; it is refused while a job writes into the set, for an empty
  set and for a pin that is not `ok` at the last scan. A closed set takes no pin,
  unpin, removed call or re-pin (`409 set_closed`) until "Otwórz do edycji" opens it
  again; a set from before is closed. The project's card shows the state ("w
  budowie", or closed with the date, who closed it and the digest's first 12
  characters), "Nowy zestaw w budowie…", "Usuń polecenie" at a call and a warning
  when the digest no longer matches the pins; the plan window adds a download to a
  set in the making ("Zestaw w budowie") or keeps a new set open ("Zostaw w
  budowie"), and the pin dialog's "Zestaw w budowie" lists the open sets. New sets
  of "Dodaj do projektu…" and of the plan window are written closed at once unless
  kept open. The project file gains the group members `state`, `closed_at`,
  `closed_by` and `pins_sha256`, `selections` of a plan origin and a pin's `calls`
  (within `archiwista-project/1`; an older Archiwista keeps them); the API gains
  `POST /projects/{project}/groups/{group}/close` and `…/reopen`, `DELETE
  /projects/{project}/groups/{group}/calls/{call}`, `open` of `POST
  /projects/{project}/groups`, `pin.add` and `pin.open` of `POST /jobs`, the
  refusals `set_closed`, `set_open`, `set_producer`, `set_empty`, `set_job_active`,
  `set_pins_not_ok`, `pins_without_calls` and `too_many_calls` (`group_origin_plan`
  goes: hand pins go into a set in the making of either origin), and the log
  `project.set_close` and `project.set_open`; the command line gains `archiwista
  project-draft`, `project-pin --add | --open`, `project-uncall`, `project-close`,
  `project-reopen` and `jobs start download … --pin-add | --pin-open`. The index
  is rebuilt once (`SCHEMA_VERSION` 17: the sets' states and digests, the pins'
  calls).
- A producer's call runs on an area of Archiwista, for example a project's
  ([A-ADR-049](decisions/0049-projects-in-archiwista.md) erratum 5): `POST /commands/area` and `archiwista commands area PRODUCENT
  POLECENIE [--options JSON] --area-id OBSZAR` take a call and an area of `/areas`
  (drawn, uploaded, or a project's `area.area_id`) and answer the call with the area in
  place of the options that named one (a sheet, a box, a geometry file, a TERYT
  code…), its line without a store root, the area, `way` and `replaced`. The area goes
  as the command's geometry file, Archiwista's `<data-dir>/areas/<id>.geojson`, which
  `POST /commands/validate` and the jobs accept, so the producer selects by the polygon
  (`way` `geometry`); a command without a geometry option would get the box that
  encloses the area in its first country's CRS (`way` `bbox`: data outside it may be
  selected). A country the command needs and the call does not give is the area's. A
  command that takes no area is `422 unsupported` (`no_area_option`), a producer that
  takes no area of Archiwista too (`no_area_commands`). The source interface gains the
  optional capability `AreaCommandAdapter` (`with_area`; `AreaCommand`, `AreaWay`), which
  Kartograf's adapter has; the hint of a refused file path (`path_outside_root`) points
  to it.
- The web interface offers a project's area wherever an area is chosen ([A-ADR-049](decisions/0049-projects-in-archiwista.md)
  erratum 5): "Obszar projektu" in the map's step 1 (the projects the session sees whose
  area file is in order; the area's card names the project, and the local state, the
  check at the source and the downloads work on it), the same choice in the Katalog's
  area filter, and "Obszar polecenia" under "Wklej polecenie producenta" ("jak w
  poleceniu", the area of step 1 or another project's area), which runs the pasted line
  on that area through `POST /commands/area`. The plan window gains an "Obszar" row
  naming the area, how the command takes it (a geometry file, or a box with a warning
  that the producer may select beyond it) and its project, notes the options the area
  replaced, and starts "Dodaj do projektu" at that project when the session may change
  it. A project's card gains "Pliki obszaru w Katalogu" and a line counting the store's
  files in the area ("Pliki w obszarze: …").
- A project's export unpacks a version stored as a ZIP that holds exactly one raster
  ([A-ADR-049](decisions/0049-projects-in-archiwista.md) erratum 4; GUGiK's NMT of 2020, `pl.gugik.nmt_xyz_5m`: one XYZ grid per
  sheet; also one ASC or GeoTIFF; the rule of previews, `formats.raster_member`): the
  raster lands in its category folder under the member's own name, its bytes
  unchanged, and `README.txt` gives its size and SHA-256 and "rozpakowany z <ZIP>, suma
  SHA-256 pliku ZIP: …"; two such names in a folder get their labels as any other, and
  `eksport/<name>.zip` holds the unpacked file. A ZIP of several files or of no raster
  is copied as it is ("ZIP skopiowany bez zmian"). An XYZ file's block of `README.txt`
  says it holds no coordinate system and what to set in QGIS (the version's CRS,
  EPSG:2180, and its height system, PL-EVRF2007-NH for the NMT) and that points
  missing from the grid are nodata.
- "Usuń projekt…" on a project's card, `DELETE /projects/{project}` and `archiwista
  project-delete PROJEKT --yes` remove a project from Archiwista, never data
  ([A-ADR-049](decisions/0049-projects-in-archiwista.md) erratum 2): under the project's lock only `archiwista-project.json`, the
  area files of `obszary/` and `eksport/` go, `dane/` with `.wersje/` and every
  other file stay, and the directory goes only when it is then empty; the project's
  access entry and index rows go, no store is touched. The owner or an administrator
  may; refused while a job of the project waits or runs (`409 conflict` with
  `details.job`) and for a project file Archiwista cannot read; logged as
  `project.delete` with what stayed (`kept`). The card's dialog names what goes and
  what stays and waits for the project's name typed; the command needs `--yes`
  (`validation_error`, reason `confirmation_required`).
- The Katalog names each row's variant (decided 2026-10-31): a store keeps
  each variant of a product in its own directory with its own current version, so one
  sheet can be several rows under "bieżące". A chip before the product's name, the file
  card's header ("Wariant") and the map's variants of a product say it in plain words,
  one name everywhere: resolution and height system, e.g. "1 m · EVRF2007", "5 m ·
  EVRF2007", "1 m · Kronsztadt 86" (the fan, the timeline and the set's details use the
  same words, no longer "1m · PL-1992 · PL-EVRF2007-NH"). The filter "Wariant" keeps one
  variant: the new parameter `segment` of `GET /slots` (`archiwista search --segment`,
  the `query` of a pin request); the segments of `GET /products` carry `resolution` and
  `crs`, and a row's version carries `resolution`. Under "Wersje" a hint: "bieżąca =
  najnowsza w swoim wariancie (rozdzielczość, układ wysokości)".
- A project's groups are called "zestawy" (sets) in the Polish interface, the CLI's
  Polish texts (`ZESTAW` in the usage of `project-pin`, `project-unpin`,
  `project-verify`, `project-check`, `project-repin`, `project-restore` and `jobs start
  download --pin-group`) and the problems: a set is the complete input data of a project
  for one purpose, best named by it ("2024", "2014"), as the pin dialog's and the plan
  window's hints suggest; "Usuń zestaw", "Przepnij zestaw …", "Nowy zestaw". The API,
  the JSON members (`groups`) and `archiwista-project/1` keep their names. The card's
  section of exports is "Eksport": "Eksportuj…" says in one line that the export copies
  the sets' data into the folders `NMT`, `BDOT`, `ORTO`… of `eksport/<nazwa>/` with
  `README.txt`, offers "Utwórz też plik ZIP", and an export with a ZIP file has "Pobierz
  ZIP" in the list (`GET /projects/{project}/exports/{name}/zip`).
- The command of a stored version ([A-ADR-049](decisions/0049-projects-in-archiwista.md) decision 10):
  `archiwista version-command MAGAZYN WERSJA` and `GET
  /stores/{store}/versions/{version}/command` answer the producer's call that selects
  the version again (`producer`, `command`, `options` without the store root) and its
  command line with the store's directory (`line`, `null` for a producer without
  commands). The producer rebuilds it from the version's metadata, offline (Kartograf's
  `command_for_file`, KB-6; Obserwator's `command_for_version`, IMGW-21); where it cannot,
  the answer is `422 unsupported` with the reason `command_not_rebuildable`, the
  producer's text and a hint (a derived file, for example). The local index keeps each
  answer for the installed version of the producer (table `version_calls`), so the
  producer is asked once. A pin of a project's card carries `command` (`rebuildable`,
  `not_rebuildable` with the producer's text in `command_refusal`, or `unknown` until
  the producer is asked). The source interface gains `VersionCommandAdapter`
  (`command_for_version(version, *, root)`) and `ActionAdapter.run(..., upgrade=)`, the
  update mode a re-pin runs in.
- The jobs over a project's groups ([A-ADR-049](decisions/0049-projects-in-archiwista.md) decisions 11 and 12):
  `archiwista project-verify PROJEKT [ZESTAW …]`, `project-check`, `project-repin PROJEKT
  ZESTAW` and `project-restore`, and `POST /projects/{project}/jobs` (`kind` `verify`,
  `check`, `repin` or `restore`, `groups` left out for every group), start the job kinds
  `project_verify` (the pinned files hashed in the store, offline: `ok`, `corrupt`,
  `missing`, `content_match` when another version of the slot holds the same content,
  `no_store`), `project_check` (the pins compared with the source by slot and SHA-256:
  `current`, `newer`, `missing`, `removed`, `unverifiable`, `check_failed`,
  `not_checkable`, and the positions without a pin), `project_repin` (one group's calls
  in the producer's update mode; its pins replaced only after a whole success, an
  unchanged pin keeping its time and author) and `project_restore` (the missing pins'
  calls in the default mode: `restored`, `content_match`, `not_restored`,
  `not_restorable`; the project file never written). A local pin's call is the
  producer's command of its version; a version whose command cannot be rebuilt is
  `not_checkable` or `not_restorable` with the producer's text, and its group cannot be
  re-pinned (`422 command_not_rebuildable`). Verifying and checking need to see the
  project; re-pinning and restoring need `project.write` and `store.write`, asked again
  on a retry. One job of a project runs at a time. Pinning what the store holds now
  keeps each version's command in the index at once.
- Pinning versions into a project's groups ([A-ADR-049](decisions/0049-projects-in-archiwista.md)): `archiwista project-pin`,
  `project-unpin`, the routes `POST /projects/{project}/groups`, `…/pins`, `…/unpin` and
  `DELETE …/groups/{group}`, and `jobs start download … --pin PROJEKT --pin-group ZESTAW`
  (`POST /jobs` `pin`), which pins what a successful download leaves. In the web:
  "Dodaj do projektu…" in the catalog, the map's coverage and the file card, "Odepnij"
  and "Usuń grupę" on the project's card, and the plan window's option "Dodaj do
  projektu" with the pin's outcome in the download's result.

- A project's exports ([A-ADR-049](decisions/0049-projects-in-archiwista.md) decision 13 and its erratum 1): "Eksportuj…" on the
  project's card, `archiwista project-export PROJEKT NAZWA [--group ZESTAW …] [--zip]`
  and `POST /projects/{project}/exports` (`{name, groups?, zip?}`) write
  `eksport/<name>/` in the project directory, a complete set of input data to hand over
  (to QGIS, a model, a colleague) with a flat layout: one folder per category (`NMT`,
  `NMPT`, `LAZ`, `ORTO`, `BDOT`, `HSG`, `CORINE`, `SOILGRIDS`, `WARSTWICE`…, `IMGW`)
  holding a copy of each pinned version of every set or of the chosen ones under its
  original name and format (never a link into the store), with the companion files the
  store holds beside it (`.prj`, `.tfw`, `.aux.xml`, the parts of a Shapefile; never a
  `*.meta.json`); the same sheet of two sets gets each version's label before the
  extension (`M-33-44-A-d-2-2_2025-06-13.asc`). `README.txt` (Polish) describes every
  file (product, year and label, coordinate and height systems, size, SHA-256, the
  sets that pin it) and ends with "Źródła danych", each attribution the licences
  require once. With `zip` the same tree is also `eksport/<name>.zip`, downloaded with
  `GET /projects/{project}/exports/{name}/zip`, a link of the interface like a file
  download (without `X-Archiwista-CSRF`). An export of an existing name is
  replaced whole, its ZIP too; a failed one leaves the old export. Pins whose store is
  not configured or whose version is not present are left out and counted. Writing
  needs the owner or an administrator and is logged as `project.export`. The card's
  list, `archiwista project-exports PROJEKT` and `GET /projects/{project}/exports` say
  whether an export has a ZIP and when the project changed after it ("projekt
  zmieniony po eksporcie — wygeneruj ponownie"). The source interface gains
  `ExportFolderAdapter` (`export_folder(product, dataset_key)`), the category folder of
  a producer's versions. The QGIS project stays v1.1.

- A project's activity ([A-ADR-049](decisions/0049-projects-in-archiwista.md) decision 14): "Aktywność" at the end of the
  project's card, `archiwista project-activity PROJEKT [--limit N] [--cursor ID]` and
  `GET /projects/{project}/activity` (`ProjectActivity`) show what was done to the
  project and its jobs from the action log, newest first: who created, changed,
  shared, pinned, unpinned and exported it, and the jobs started, retried or cancelled
  for it, done or failed; the card the 20 newest and "Więcej" the older ones. For
  whoever sees the project, with the account's name and without the client address or
  the session. The state database moves to schema version 4 (the action log indexed by
  target and by a job's project), migrated on start. The log's action names in the
  web gain "przypięcie wersji" and "odpięcie wersji".

- The project card's jobs ([SPEC 6.5](SPEC.md#65-views-sketches) g, [A-ADR-049](decisions/0049-projects-in-archiwista.md) decisions 11 and 12):
  "Weryfikuj" and "Sprawdź aktualizacje" of the project and "Sprawdź aktualizacje",
  "Przepnij" and "Przywróć brakujące" of each group start the project's jobs and
  follow them on the card; when one ends the card is read again and each pin is
  marked with what the job found until the next job, its summary under the actions.
  The project's check names the groups that can be checked. Each action that cannot
  be used now is disabled, and the card lists each reason once (changing the project,
  a producer's store that matches no configured one, writing the stores, a producer
  without commands, a version whose command the producer cannot rebuild, offline mode,
  a running job of the project, nothing missing in a group); a pin whose command
  cannot be rebuilt shows "bez polecenia" with the producer's text. A plan group's
  calls are the producer's command lines (`POST /commands/format`), the first three
  and "i N więcej"; a local group lists its selections in words. On the map,
  "Ustaw jako obszar projektu…" under the chosen area writes it into a project the
  session may change. The guide's slide on projects and its picture describe the
  new card.

- The user guide ([A-ADR-048](decisions/0048-the-user-guide.md)): "Instrukcja" in the top bar, its icon alone on a phone,
  opens `/instrukcja` in a new tab, a short guide in Polish of twelve slides with
  pictures of this interface: the window and its views, an area and what the store
  holds, the Catalog and the file card, the availability at the source and the plan
  window, downloads in the background and "Zadania", projects, a team server
  (sign-in, account menu, sharing, "Dziennik") and how to report a problem. The slides
  fit a computer's window at 16:9, become one column on a phone and print one a page
  (13.333 × 7.5 in). Like the interface page, the guide and its pictures need no
  session in either mode, so a team server shows it before a sign-in; every other
  rule of a request and the CSP stay as they are.

- The v0.4 acceptance was prepared: a three-person browser scenario, a role and route
  permission matrix, an OWASP ASVS evidence checklist and a procedure for a run on
  separate computers with an SMB store. That run on separate computers had not yet taken
  place, and the materials alone do not accept the release.

- Team mode, its settings and where the server listens (v0.4, [ADR-046](decisions/0046-team-sign-in-sessions-and-tls.md)): the table
  `[team]` of `config.toml` (`enabled`, `origin`, `tls_cert`, `tls_key`,
  `trusted_proxies`, `proxy_user_header`, `proxy_autocreate`) is read when the server
  starts; `GET /settings` does not show it and `PUT /settings` writes it back as it
  was. Two settings of a team that an administrator changes: `network_jobs_per_person`
  (2, from 1 to 10) and `action_log_retention_days` (365, from 30 to 3,650).
  `archiwista serve --host ADDRESS` listens beyond `127.0.0.1` only in team mode, with
  TLS in the server or behind trusted reverse proxies on a specific address; otherwise
  it ends with exit 2, `validation_error` and the reason `host_refused`,
  `tls_required`, `tls_unusable` (files that do not load as a pair, or an encrypted
  key), `proxy_bind_wildcard` or `proxy_bind_not_loopback`, with a hint, before
  anything is created or bound. In team mode it issues no startup token, opens no
  browser and prints the team's address. `archiwista doctor` reports team mode: the
  address, the certificate and key loaded as a pair, a key that other accounts may
  read, the trusted proxies. In team mode every request comes over TLS: with
  `tls_cert` and `tls_key` the server itself serves HTTPS (TLS 1.2 or newer), and
  behind a reverse proxy only a peer of `trusted_proxies` may connect (`403
  forbidden`, `proxy_required`) and its last `X-Forwarded-Proto` must be `https`
  (`403 tls_required`). `Host` and a present `Origin` must be the team's origin,
  every answer carries `Strict-Transport-Security: max-age=31536000`, the session
  cookie is `__Host-archiwista_session` with `Secure`, and `/api/docs` is not
  served. The client address (logs, limits, sessions) is the peer, or behind trusted
  proxies the right-most `X-Forwarded-For` address that is no trusted proxy. Local
  mode is unchanged. [USAGE](USAGE.md#team-server) "Team server" shows Caddy and nginx configurations.
- The action log (v0.4, [ADR-047](decisions/0047-team-shared-work.md)) replaces the permission log in the state database
  (state schema 3; the migration keeps every entry, with the outcome `ok`): each entry
  also records the client address, the outcome (`ok`, `denied` or `failed`) and
  details, and a trigger refuses to change an entry. The state database gains a table
  of password hashes, the time before which an account's sessions end, and the
  preferences of each person.
- Passwords of accounts for team mode (v0.4, [ADR-046](decisions/0046-team-sign-in-sessions-and-tls.md)). `archiwista users password ID
  [--temporary] [--stdin]` sets one at the server's terminal (typed twice without
  echo, or one line of standard input), and `POST /users/{user_id}/password` lets an
  administrator give a person a temporary password that the server generates and
  answers once (valid 72 hours, `Cache-Control: no-store`). A password has 12 to
  1,024 characters after NFKC, of any composition, and may not be the account's
  identifier or name or one of the 3,000 most common passwords of 12 characters or
  more (`password_policy` with `details.rule`; the list is derived from SecLists, MIT,
  and ships with its licence and manifest). It is kept as an Argon2id hash
  (`argon2-cffi`, a new dependency; at most two hashes are computed at once), setting
  one ends the account's sessions and logs `user.password_reset`, and `GET /users`
  and `archiwista users list` show each account's password as `none`, `set`,
  `temporary` (with its end) or `expired`, never a hash. `archiwista users disable
  ID` and `users enable ID` switch an account off and on. In team mode the last
  administrator who can sign in cannot be disabled, removed or deprived of the role
  (`409 conflict`, `last_admin`), and `archiwista serve` does not start team mode
  without an enabled administrator who can sign in, with a password that has not
  expired or through the proxy of `proxy_user_header` (exit 2, `team_no_admin`, the
  hint names `archiwista users add ID --role admin` and `archiwista users password
  ID`); `archiwista doctor` names those administrators, reading the state database
  without creating or upgrading it.
- Sessions of team mode (v0.4, [ADR-046](decisions/0046-team-sign-in-sessions-and-tls.md)): a session ends after 8 hours without
  requests and 7 days after its start at the latest (local mode keeps a day without
  requests; an agent's session ends 12 hours after its start in both modes). Setting
  a password or ending an account's sessions also ends the sessions of one-time tokens
  issued before, even when they are exchanged later, and a new session ends the one
  whose cookie the request carried. In team mode `POST /session/tokens` and
  `archiwista token` give addresses of the team's origin.
- Signing in to team mode (v0.4, [ADR-046](decisions/0046-team-sign-in-sessions-and-tls.md)): `GET /session/methods` tells how a session
  starts; `POST /session/login` signs in with an account and its password (an
  unknown account, a wrong password, a disabled account and one without a password
  all answer `401 login_failed` after one password verification; a correct temporary
  password past its end `401 password_expired`; `409 local_mode` in local mode) and
  ends the session whose cookie the request carried. After five failures of an
  account (from any address) or of an address (for any account) each attempt waits,
  1 s doubling up to 15 minutes (`429 rate_limited`, `login_blocked`, `Retry-After`),
  and is refused without verifying a password. A session of a temporary password may
  only read itself, change the password and sign out (`403 password_change_required`).
  `PUT /session/password` changes the person's password (`wrong_password`, the rules
  of `password_policy`), ends every session of the account and its agents' and
  answers a new session. `GET /sessions` lists a person's sessions (`?user=` for an
  administrator) and `DELETE /sessions/{label}` ends one; `DELETE
  /users/{user_id}/sessions` and `archiwista users end-sessions ID` end all of an
  account's, also those of a running server. `GET /session` also tells the name,
  groups, how the session started, `password_change_required` and `team`. `archiwista
  token --user ID` issues an agent's token for an account (required in team mode).
  Sign-ins, failures, signing out, password changes, ended sessions and tokens are in
  the action log. `429` problems of the API carry `details.retry_after_s`. [AGENT_API](AGENT_API.md)
  section 2 shows a script's sign-in and an agent's token on a team server, and [USAGE](USAGE.md#team-server)
  "Team server" signing in, sessions and the wait.
- Signing in through the company's reverse proxy (v0.4, [ADR-046](decisions/0046-team-sign-in-sessions-and-tls.md)): with
  `proxy_user_header`, `POST /session/proxy` signs in as the enabled account that a
  trusted proxy names in that header (trimmed and lower-cased; no password and no
  wait), and `GET /session/methods` answers `proxy: true` for a request that came
  through such a proxy. `proxy_autocreate` creates a missing account without roles
  (`user.add` without an actor). Anything else is `401 login_failed`, logged with the
  reason `unknown_proxy_user` or `disabled`. Every later request of such a session
  must come from a trusted proxy naming the same person, else the session ends. The
  header from any other address is ignored and logged (`session.proxy_header_ignored`,
  once an hour per address). [USAGE](USAGE.md#team-server) "Team server" shows Caddy (`forward_auth`,
  `header_up`) and nginx (`auth_request`, `proxy_set_header`).
- The sign-in page of a team server (v0.4, [ADR-046](decisions/0046-team-sign-in-sessions-and-tls.md)): without a session the interface
  asks `GET /session/methods` and, in team mode, shows "Logowanie" instead of the
  local session screen: the account and the password ("Pokaż" shows it; the fields
  carry `autocomplete` for password managers and allow pasting), one message for
  every refused account, the wait after failures counted down from
  `details.retry_after_s`, and "Zaloguj kontem firmowym" when a trusted proxy names
  the person. A temporary password opens "Zmień hasło tymczasowe" before the shell
  (the refusals at their fields: `wrong_password`, `password_policy`, a repeated
  password that differs), and a session that ends leads back to the sign-in.
- The account menu of a team server (v0.4, [ADR-046](decisions/0046-team-sign-in-sessions-and-tls.md)): the person's name in the top bar
  opens the name, the roles and groups of now (the session read again), "Zmień
  hasło…" (left out for a sign-in through the proxy), "Sesje…" (`GET /sessions`:
  each session of the account and its agents with the browser, the address and its
  start or end; "Zakończ" and "Zakończ pozostałe sesje"), "Token dla agenta…" (`POST
  /session/tokens`; the address shown once, with "Kopiuj") and "Wyloguj". Local mode
  keeps the session chip. A request refused because a new session replaced its token
  meanwhile (a password change, a sign-in in another tab) no longer ends the page's
  session.
- "Konta" (accounts) for administrators (v0.4, [ADR-046](decisions/0046-team-sign-in-sessions-and-tls.md)), at the bottom of the
  navigation of a session with the role `admin` only: every account with its roles,
  groups, password state and its end, and state; "Nowe konto" (`POST /users`) opens
  the new account's card, which offers the temporary password first (`POST
  /users/{user_id}/password`, shown once with its end and a copy button). The card
  saves the roles, ends the sessions (`DELETE /users/{user_id}/sessions`), disables
  and enables the account and removes it after a confirmation; `409 last_admin` shows
  at its control. In local mode the passwords and sessions are left out.
- "Grupy" (groups) for administrators (v0.4, [ADR-046](decisions/0046-team-sign-in-sessions-and-tls.md)), beside "Konta": every group
  with its name and members (`GET /groups`, named after `GET /users`); "Nowa grupa"
  (`POST /groups`: the identifier, the name and the members), "Członkowie…" (`PUT
  /groups/{group_id}/members`, a checkbox for every account) and "Usuń…" (`DELETE
  /groups/{group_id}` after a confirmation that its members stop seeing the projects
  shared only with it); a refusal shows in the window that asked.
- Projects of every person (v0.4, [ADR-039](decisions/0039-project-changes.md) erratum 3, [A-ADR-029](DECISIONS.md#adr-029-store-write-role-and-project-sharing) erratum 2): any
  signed-in person or their agent creates a project where none is yet (`POST
  /projects`, `archiwista project-init`) and the account owns it, at the visibility of
  `default_project_visibility`; the action log records `project.create` with the
  producer and the owner (the computer's owner leaves a project without one). A
  directory with an access entry, an indexed project or a manifest of any producer,
  scanned or not, is a project already: adding a manifest to it needs its owner or an
  administrator. The owner sets the project's data folder too (`PUT
  /projects/{project}/data-dir`), as an absolute subfolder of the project's directory
  after resolving links (`400 validation_error` with the problem
  `own_data_dir_outside_project` otherwise), an administrator anywhere the folder
  rules allow; a change is logged as `project.data_dir`. A person, with their agents,
  has one scan of a data folder waiting or running (`429 rate_limited`,
  `scan_running`) and a folder is asked for once a minute (`scan_too_soon`), both with
  `Retry-After`, a retry too; a waiting scan of the folder is joined, and the
  computer's owner is not limited. `GET /directory` (any session) lists the enabled
  accounts and the groups, with their ids and names, to share a project with.
- The sharing screen of a project (v0.4, [SPEC 6.5](SPEC.md#65-views-sketches) r, [A-ADR-029](DECISIONS.md#adr-029-store-write-role-and-project-sharing) erratum 2):
  "Udostępnij…" on the project card, for its owner and administrators (others see it
  disabled with the reason), opens "Udostępnianie": the owner with "Przekaż…" (give the
  project to another account), who sees it ("wszyscy", "wybrane osoby" and "wybrane
  grupy" with the people and groups of `GET /directory`, "tylko właściciel") and the
  project's data folder (an empty field brings back `dane/`; it was "Zmień folder
  danych…" of "Dane własne", an administrator's). "Zapisz" sends only what changed
  (`PUT /projects/{project}/access`, then `PUT /projects/{project}/data-dir`), shows a
  refusal at its field, and "Dane własne" follows the scan of a new folder. "Nowy
  projekt…" is every person's. Without the role `admin` the Store view's "Odśwież",
  "Pełny skan" and "Uzupełnij obrysy jednostek" and the file card's "Potwierdź bieżącą
  wersję" are disabled with the reason.
- The shared queue (v0.4, [ADR-047](decisions/0047-team-shared-work.md)): a download with a plan claims the positions it
  downloads when it starts, and a download of another person (or another job) that
  planned some of them leaves them to that job: its result lists them as `taken`
  (`path`, `unit`, `job`, `actor`), a notice `taken_by_job` names the job and the
  person ("Pozycje do pobrania (2) pobiera już marek w zadaniu …"), a call all of whose
  positions are taken is skipped (`taken`), and the job ends `partial`, so "Ponów"
  fetches what the other job failed. Claims end with their job. A download without a
  plan of a call a running download runs waits in the queue (notice
  `waiting_for_job`) and then finds the files in the store. The index is rebuilt
  (`SCHEMA_VERSION` 14: `job_claims`), the job protocol is `PROTOCOL_VERSION` 11, and
  a plugin that offers its commands (`ActionAdapter`) also narrows a plan
  (`narrow(plan, paths)`).
- Limits per person in the queue (v0.4, [ADR-047](decisions/0047-team-shared-work.md)): a person, with the jobs of their
  agents, runs at most `network_jobs_per_person` network jobs at once (2 by default;
  the scheduler is no person); further ones wait in the queue and none is refused.
  When a network place frees, the oldest waiting job of the person with the fewest
  running network jobs takes it, and a change of the setting takes effect at once.
  The server's limit of two network jobs stays.
- The view "Zadania" (v0.4, [ADR-047](decisions/0047-team-shared-work.md); sketch f of [SPEC 6.5](SPEC.md#65-views-sketches)): the queue and history of
  everyone's background jobs, newest first, with the filters "Wszystkie", "Trwa",
  "Błędy" and "Moje" kept in the address. Each job shows its state, kind and what it
  works on, who started it ("Ty", a person, "… (agent)", "harmonogram"), its progress
  ("3 z 7") or when it ended, why it failed and the positions another download
  fetched for it ("2 pozycje pobiera olga (zadanie …)", also in the list "Pobrania w
  tle"); "Anuluj" for whoever started it and administrators, "Ponów" for a job that
  did not succeed, also one "przerwane" by a restart (disabled with the reason for a
  download without "zapis do magazynu", and for a store's scan, unit outlines or link
  check and the scan of every project's data folder without the role `admin`, as the
  server refuses their retry), "Szczegóły" (its events) and "Dziennik" (the
  end of its log). A job of a project the session does not see shows its kind, "bez
  dostępu", who and its progress only. The list is read every 2 s while a job waits
  or runs, else every 15 s, only while the page is visible, up to the 200 newest
  jobs; the navigation shows the number of running jobs next to "Zadania".
- File download over HTTP (v0.4, [ADR-047](decisions/0047-team-shared-work.md)): `GET /stores/{store}/versions/{version}/file`,
  `GET /projects/{project}/files/{file_id}/file` and `GET
  …/files/{file_id}/snapshots/{label}/file` (also `HEAD`) send the file of a version,
  of an own file and of a snapshot, one file of a set by `?member=` (the new `members`
  of the file card and of each snapshot). Only a file the index knows and the session
  sees, inside its root; streamed with `Range` (`206`), as an attachment with its name
  and the type of its format, `Cache-Control: private, no-store`, never inline (a PDF
  neither). A person streams at most two files at once (`429 rate_limited`,
  `too_many_downloads`, `Retry-After: 10`), and a download from its first byte is
  logged (`file.download` with `size_bytes`). A working file changed since its scan is
  `409 own_file_changed`, one its scan could not read and a snapshot that is not valid
  `409 file_unreadable`, a file gone from the disk `404 missing_file`. An own file and
  a snapshot come only from a data folder that the rules of its scan let be read now:
  one that leads out of its project's directory (a symbolic link put in its place) or
  lies in a store is `409 own_folder_invalid`, and another folder than the one the
  last scan read `409 own_file_changed`. A link of the
  interface passes without `X-Archiwista-CSRF` (`Sec-Fetch-Site` `same-origin` or
  `none`); every other request keeps the header.
- "Pobierz plik" (v0.4, [ADR-047](decisions/0047-team-shared-work.md)): next to a version's title in the file card it saves
  the version's file, in the card of an own file the working file or the snapshot
  chosen on its timeline, and "Pliki zestawu" in the metadata saves each file of a
  Shapefile or a MapInfo TAB by its name: the browser's download of a plain link,
  nothing opens in the browser. It is disabled with the reason while the store is
  unavailable, for a version gone from the store, a working file missing from the disk
  and a snapshot that is not valid. The fix of a document without a preview (PDF, TXT)
  points to it.
- The action log records more (v0.4, [A-ADR-047](decisions/0047-team-shared-work.md)): who started, retried or cancelled a
  job (`job.start`, `job.retry` with `retry_of`, `job.cancel`; the job's kind, store
  and project; a request that joined an active job has `joined`; never the
  scheduler's jobs), changed the settings (`settings.update` with the settings that
  changed, before and after), added or removed a project's task (`project.task_add`,
  `project.task_remove` with `producer` and `task`) and was refused a request
  (`permission.denied`, outcome `denied`, with the refused `action` and the `route`;
  at most one entry per person and action a minute). Jobs started at the command line
  are logged as the local owner's. Every hour, the first time at the server's start,
  entries older than `action_log_retention_days` are deleted and the deletion is
  logged (`log.prune` with `before` and `count`).
- Reading and exporting the action log (v0.4, [A-ADR-047](decisions/0047-team-shared-work.md)), for administrators only
  (`log.read`; a refusal is logged): `GET /log` and `archiwista log list` give a page
  newest first with `total` and `next_cursor`, filtered by `actor`, `action` (a name
  or a group's prefix such as `session.`), `outcome`, `target`, `since` and `until`
  (ISO 8601 with a zone); `GET /log/export` and `archiwista log export` stream every
  entry they select as JSON Lines or CSV (UTF-8 with a BOM; a cell that could start a
  formula begins with `'`), the command to standard output or to `--output` (mode
  `0600`). An export is logged first (`log.export` with its filters, format and
  count) and holds the entries before it.
- The view "Dziennik" (v0.4, [A-ADR-047](decisions/0047-team-shared-work.md); sketch s of [SPEC 6.5](SPEC.md#65-views-sketches)), at the bottom of the
  navigation of administrators only (`ViewRoute.admin`; anyone else who opens it gets
  the `403` of `GET /log`): the action log 50 entries a page, newest first, with when,
  who, the action, its target, the outcome and the client's address; the filters
  "Kto", "Działanie" (a group of actions), "Wynik" and the days "Od dnia" and "Do
  dnia" kept in the address; "Dalej" and "Wstecz"; a row opens the state before and
  after, the details, the session and the kind of actor; "Eksportuj CSV" and
  "Eksportuj JSON Lines" save the entries the filters select as a file.
- Preferences and path aliases of each person (v0.4, [ADR-047](decisions/0047-team-shared-work.md) decision 6 and erratum 1):
  `GET /api/v1/preferences` and `PUT /api/v1/preferences` (any session, its own; an
  agent's are its account's, the computer owner's in local mode) hold `year_types`,
  `basemap` (a configured name, `""` for none, `null` for the first configured one;
  another name is `400 unknown_basemap`) and `path_aliases` (at most 20 pairs of an
  absolute prefix on the server and the same place on the person's computer, each
  at most 400 characters). Every copy path (`CopyPath`: file and version cards,
  station cards, own files, folders and snapshots) gains `personal`, the path through
  the person's first alias that holds it (`null` without one); an alias only changes
  the paths shown and copied, never the paths the routes take. A change is not logged.
- "Moje ścieżki…" in the account menu of a team server (v0.4, [ADR-047](decisions/0047-team-shared-work.md) decision 6;
  sketch o of [SPEC 6.5](SPEC.md#65-views-sketches)): the person's path aliases, a prefix on the server ("Na
  serwerze") with the same place on their computer ("U mnie"), at most 20, saved with
  "Zapisz" (`PUT /api/v1/preferences`; the server's refusal is shown). The file card,
  the station card, an own file with its snapshot plan and a project's data folder
  then show the person's path first and copy it; the server's path follows under "Na
  serwerze", the store's aliases as before.
- The comparison of stations: "Porównaj z…" in the toolbar of the station card's chart,
  or up to five rows of the Catalog's station list chosen with their button or `P` and
  then "Porównaj", opens one variable of 2 to 5 stations as panels stacked over one
  time axis (`view=station-compare` with `stations`, `dataset`, `variable`, `from`,
  `to`). Every panel has the same range and interval, so a selection, the wheel or the
  keys in one panel zoom all of them (`Home` or "Cały okres" gives the whole period
  back); a station without the series or the variable keeps its panel with "brak
  danych". Below the panels: the facts of each station as on its card (years with a
  value, label, longest gap, full years, location) and each provider's formula.
  "Zmienna" switches the variable and "Dodaj stację" finds another station of the
  dataset by name, river or code; a sixth station cannot be added. The card keeps the
  chart's range when it opens the comparison. ([ADR-045](decisions/0045-station-views.md) decision 13)

- `GET /api/v1/stations/compare` and `archiwista stations compare --station … --station …
  --dataset … --variable …`: one variable of 2 to 5 stations (each
  `<store>/<provider>/<code>`) of one dataset over one range, for display only. The
  range is `from`–`to`, by default every known day of the variable at those stations,
  and every station gets the same interval: its chart is the one `GET
  /stations/{code}/series` gives over that range, its `coverage` the variable's label
  and facts as on its card (in `year_type`), with its location, series version and
  IMGW formula. A station without the series or the variable keeps its place with
  `null` ("brak danych"); no station with the variable is `400 unknown_variable`.
  ([ADR-045](decisions/0045-station-views.md) decision 12)

- The chart of the station card, its default tab "Wykres": one or two variables of a
  station's series ("Druga zmienna" on the right axis for another unit), over the
  whole period their labels count (the known days) simplified to the least, mean and
  greatest value of intervals when it has more days than the plot has pixels (with
  the note "wykres uproszczony: … z N dni"), each day's value once a drag selection,
  the wheel or the keys `+`, `-` and the arrows narrow the range (`from`, `to` in the
  address; `Home` or "Cały okres" gives the whole period back). A gap breaks the line
  and is a grey band, never interpolated: the bands are the gaps the coverage label
  counts in the card's year type, so "luki 92%" shows its band. Published extremes
  are dots and an accumulated sum a diamond, each with its date. ([ADR-045](decisions/0045-station-views.md) and its
  erratum 1)

- The station card: a click on a station's point on the map, a row of the Catalog's
  list (Enter) or a station's name on its Timeline (`K`) opens it over the view
  (`station=<store>/<provider>/<code>` in the address). It names the station's type,
  river with its hydrographic code, code, provider and state, has the switch "Lata"
  of the Catalog (it renumbers the labels and goes into the address), the location
  with its source, catalog date and uncertainty or why there is none, "Strona stacji
  IMGW" for a water gauge, "Pokaż na mapie", "Kopiuj ścieżkę pliku", the coverage of
  each variable with its full years and longest gap, the tabs "Metadane",
  "Pochodzenie" and "Szczegóły techniczne", and the IMGW formula with "Kopiuj
  atrybucję". `GET /api/v1/stations/{code}` gains `paths`: each series file on this
  computer and as mounted on others. Enter on a row of the station list opens the
  card; `M` shows the station on the map. ([ADR-045](decisions/0045-station-views.md))

- `GET /api/v1/stations/{code}/series` and `archiwista stations series CODE --variable …`:
  one or two variables of a station's series as a chart, for display only. Up to
  `max_points` units (2,000 at most) each unit's value; a longer range gives the least,
  mean and greatest value of each interval of `interval` units, `null` without a value
  (never interpolated). `gaps` are the gaps each variable's label counts in
  `year_type` (as on the card; named in the answer) cut at the range's ends and
  `markers` the accumulated sums and the extremes IMGW published with their dates; the
  answer names the series version, the station's file with its SHA-256 and the IMGW
  formula. `dataset` chooses the series (by default the one with every variable),
  `from` and `to` the range (by default the variables' known span, so a label's
  longest gap lies in it), `version` must be the current one (`409` otherwise).
  ([ADR-045](decisions/0045-station-views.md) and its erratum 1)

- Plugins: the optional capability `SeriesValuesAdapter` (`archiwista.sources`) reads a
  station's values of a series version for a chart (`read_values`, one `SeriesValues` a
  unit: a missing unit `None`, accumulated sums flagged, the dates of half-year
  extremes) and names, from the producer's registry, the dataset of the half-year
  characteristics and the characteristics that hold a variable's extremes
  (`characteristics_dataset`, `extremes_of`). The Obserwator adapter reads with
  `obserwator.read_series`. ([ADR-045](decisions/0045-station-views.md))

- "Oś czasu" of the stations in the Catalog, beside "Lista" ([ADR-045](decisions/0045-station-views.md)): the
  stations of one dataset with the filters of the list, a row per station with the
  years of one variable ("Wiersz stacji", the map's "Kolor punktów") that expands into
  a row per variable. A year is green when every unit has a value, lighter the fewer
  units have one, a grey hollow box without a value and a grey dashed outline when not
  every unit is known; the headers name the numbering ("r.h. 2024
  (2023.11.01–2024.10.31)", "2024 (kalendarzowy)") and the tooltip gives the year's
  units, the label and the longest gap. Arrows, Home and End move by year and row;
  Enter or Space expands a station.
- `GET /api/v1/stations/timeline` and `archiwista stations timeline --dataset …`: a
  page of the stations of one dataset, each with its series year by year as `GET
  /stations/{code}/coverage` gives it (every year of the range with its units, the
  known ones and those with a value, and its cell), with the filters, order and cursor
  of `GET /stations`; `variable` keeps the stations with a value of each variable and
  only their rows. For a person the command draws a line of year cells per variable
  with its label. A page of 200 water gauges with H, Q and T over 75 years is answered
  within 300 ms (p95). ([ADR-045](decisions/0045-station-views.md))
- The Catalog lists the stations of an Obserwator product ([ADR-045](decisions/0045-station-views.md)): a row
  per station with a line per variable of its series (the symbol with the fill of its
  coverage, the label and the full years), the code, the river with its hydrographic
  code and the location's source, along rivers or by name ("Wzdłuż rzek", "Nazwa") and
  page by page as the list scrolls. "Bez położenia" is the last group with the reason
  of each station and no way to the map; it starts folded when more than 50 stations
  have a position and open when the map's counter leads to it. The filter panel has
  the fields of `GET /stations` (dataset, kind or meteo types, river code with "z
  dopływami", active, variable, coverage chips with the least full years, range of the
  labels) and "Lata: hydrologiczne / kalendarzowe", which writes `year_type` to the
  address and remembers the choice for the family in the person's preferences.
  "Ukryte przez filtry pokrycia: N" counts what the coverage chips hide. Enter or a
  click shows a located station on the map.
- `GET /api/v1/stations` and `archiwista stations list` take `q` and `sort` ([ADR-045](decisions/0045-station-views.md)).
  `q` finds a station whose name or river contains the text, whatever the case
  of the letters (`łódź` finds `Łódź`), or whose code begins with it; no character is a
  wildcard. `sort=river`, now the default, lists the stations along rivers (by the
  river's hydrographic code, so a tributary follows its river, then by the station's
  place on the provider's list, then by name); `sort=name` keeps the order by name, the
  only one until now. A cursor belongs to its search and order.
- The year type is remembered for hydro and for meteo data (P15, [ADR-045](decisions/0045-station-views.md)):
  `year_types` of each person's preferences (`GET /api/v1/preferences`; hydro
  hydrological, meteo calendar by default), changed by `PUT /api/v1/preferences`. The
  station routes and `archiwista stations` (as the computer's owner) number the years
  of a view without `year_type` as remembered for its family; a list of both families,
  without a dataset or a station type, takes the type remembered for hydro data (until
  now each family kept its own default there). A `year_type` in the request wins and
  changes nothing; half-year characteristics stay in hydrological years.
- Stations on the map ([ADR-045](decisions/0045-station-views.md)). A product of Obserwator shows its stations in
  place of outlines: the shape says the station type (a triangle for a water gauge, a
  square for a climatological or synoptic station, a circle for a precipitation post),
  the colour and fill the coverage of the "Kolor punktów" variable (green solid, orange
  solid, orange half, grey hollow, grey dashed), and the legend names each. Stations far
  apart at a low zoom form a neutral cluster with its count that zooms in on a click;
  stations at one position spread around it until the next click or `Esc`; above 5,000
  stations the view is a grid. The tooltip gives the name, type, river and the label of
  every variable. The panel has the dataset and station type chips and "Uwzględnij
  stacje na granicy obszaru"; the counter "N bez położenia" opens the Catalog with the
  stations without a position. A browser that cannot draw the map (no WebGL2) still
  shows the counters of the view.
- `GET /api/v1/stations/datasets` and `archiwista stations datasets [--store …]`: the
  datasets with station series in the index, each with the producer's name of its
  segment, provider, family, time unit, default year type, the years of its labels by
  default, the label of its current series version and its variables (key, unit,
  half-year period). `GET /stations`, `GET /map/stations` and `archiwista stations list`
  take the repeatable `meteo_kind` (`synoptic`, `climate`, `precipitation`), and the
  counts follow it. ([ADR-045](decisions/0045-station-views.md))
- Downloads run in the background ([ADR-043](decisions/0043-downloads-in-the-background.md)). The plan window is modal only while it
  plans and asks to confirm; once a download starts it floats in a corner and "Zwiń"
  (minimise), "Zamknij" (close) and `Esc` hide or close it without cancelling
  anything, so the map and the other views stay usable. "Pobieranie 2/6 · 45%" in the
  top bar follows the session's downloads (`download`, `project_download`,
  `project_repin`) across views and page reloads (`GET /jobs` for its queued and
  running ones) and opens "Pobrania w tle": each download's progress, notices and files
  or failure, "Anuluj pobieranie" (`POST /jobs/{job}/cancel`, the only way to stop
  one), "Pokaż okno planu" and "Usuń z listy". A toast tells each end, after which the
  map and the step "U źródła" read the store again; the index banner no longer repeats
  a download the top bar shows.
- `scripts/gate.sh` runs ruff format, ruff check, mypy, one pytest call with the
  coverage floor of 80% and the commit check (`scripts/check-commits.sh`: Conventional
  Commits, no AI attribution, author) before every commit; `.editorconfig`,
  `.gitattributes` (LF endings, vendored libraries byte for byte) and `.env.example`.
  (DEV-7.6, DEV-14.1, DEV-4.5)
- GitHub Actions: `.github/workflows/ci.yml` runs the gate on Linux with Python 3.12
  (required) and the newest Python (reported) after installing Chromium, and audits the
  locked PyPI dependencies with `pip-audit` (informative); `live.yml` runs the `live`
  tests weekly; Dependabot updates the pinned actions. Nothing has run yet.
  (DEV-7.7, DEV-10.3, DEV-13.6)
- `SECURITY.md` (private vulnerability reporting, scope); `CONTRIBUTING.md` describes
  `uv sync --locked`, the gate, the [CLA](CLA.md) and where to report security issues, and
  the pull request template is `.github/PULL_REQUEST_TEMPLATE.md` with the gate
  and CLA checkboxes. (DEV-13.7, DEV-16.2, DEV-16.4)
- `--verbose` (debug) and `--quiet` (errors only) on every command, before or after its
  name, and the variable `ARCHIWISTA_LOG_LEVEL` (`debug`, `info`, `warning`, `error`;
  default `warning`): the log goes to standard error through one handler, the server
  and the job and render processes follow the level, and a variable that names no level
  is a `validation_error`. Uvicorn's start-up lines show only with `--verbose` or
  `ARCHIWISTA_LOG_LEVEL=info`. (DEV-12.2)
- The first-run wizard offers the directory Kartograf and Obserwator each use when a call
  names no store (`KARTOGRAF_ROOT` or `OBSERWATOR_ROOT`, `[kartograf] root` or
  `[obserwator] root` of `nogat.toml`, else `<data_dir>/kartograf` or
  `<data_dir>/obserwator`, DEV-19.2) under the
  empty field of that producer, with the button "Użyj tego katalogu", when it exists and
  holds `kartograf-store.json` or `obserwator-store.json`. It is only offered: nothing is entered or saved
  until the person clicks and saves, and Archiwista never uses that directory for a call.
  `GET /sources` and `archiwista sources` report it as `default_root` (`path`, `source`
  `default`, `env`, `dotenv` (Obserwator reads `.env`) or `file`, `name`, `exists`, `marked`, `message`; `null` for a source
  without one); `/health` leaves it out (it is polled; the report is on demand). Kartograf
  and Obserwator give the root with `store_root()`, which reads no store. `archiwista doctor` prints the root, the layer of the settings that gave it
  and whether it exists and is a store. (DEV-19.2, [ADR-033](decisions/0033-offer-the-default-root-in-the-wizard.md))
- The Obserwator source behind the extra `archiwista[obserwator]`: one plugin,
  `obserwator`, reads a store root of Obserwator for both of its providers, IMGW-PIB and
  ČHMÚ (archives, series and station catalogs as versions, the producer's own problems,
  the observation register of a slot as history), judges the marker
  `obserwator-store.json` and says why it refuses a directory (`no_marker` with
  `obserwator store init --root <path>`, `unsupported_marker`,
  `foreign_store`, `not_a_store`). A marker without `created_by` is accepted, as the
  producer accepts it. An incremental scan reads no sidecar of a version the index knows
  (`skip_versions` of `iter_store`), and a file card shows the package and the version
  that wrote the sidecar. `GET /sources` and `archiwista doctor` list the source; without
  the extra it is `not_installed` with `pip install "archiwista[obserwator]"` as the fix,
  and Kartograf is unaffected. A store takes an Obserwator directory beside or instead of its
  Kartograf one (the next entry). `uv sync --locked --all-extras` installs the extra; CI
  also runs the suite without it. (ADR 0032, DEV-19.12, DEV-19.13)
- A store can name an Obserwator directory, `obserwator` in the settings (`GET` and `PUT
  /settings`, `config.toml`), beside the Kartograf one or instead of it: one of the two
  is required, and a settings file with only `kartograf` loads and saves as before. The
  wizard and the settings offer the field "Katalog Obserwatora" while the source
  `obserwator` is
  available or the store already has such a directory (a saved directory is never dropped
  by a form that cannot offer it). A scan skips the directory of a source that is not
  available, with the notice `source_skipped`, and keeps its entry in the settings: the
  Kartograf directory of the same store is still scanned and probed, and a store whose
  every source is unavailable starts no scan; the notice does not keep a routine scan
  from being forgotten. Files of an Obserwator directory are indexed as versions of their
  slots (the entry on the index of Obserwator slots below). ([SPEC 5.5](SPEC.md#55-configuration-and-startup), 5.8)
- A producer directory that lies inside a store of any producer, or holds one, is refused
  as `root_nested` at its own field: an ancestor of the directory holds `kartograf-store.json`
  or `obserwator-store.json`, or a directory up to two levels below it does (no link is
  followed; the producer's own writer looks at the whole tree). Only a new or a moved
  directory is looked around, so an unplugged share does not block other edits. (DEV-19.14)
- The index of an Obserwator directory keeps what Obserwator calls things (`SCHEMA_VERSION` 7:
  an existing index is rebuilt when it is opened and filled by the next full scan, as
  with every schema change). The segment of an archive, a series or a station catalog
  is its dataset, named in Polish from the producer's registry (`Dane hydrologiczne
  dobowe`, `Katalog stacji ČHMÚ`) with the country of its provider and, as its product,
  the family the producer declares for it (`hydro`, `meteo`, `pmaxtp`; `stations` for a
  catalog), so the store view and the Map group the datasets instead of listing them as
  unrecognised segments; a slot keeps the producer's own key
  (`archive:pl.imgw.hydro_daily:2024/codz_2024.zip`) and is named by its file (a catalog
  by its key); a version keeps its provider (`IMGW-PIB`, `CHMI`).
  The observation register of an archive (a source republished the same content under a
  new signal) is kept as the history of its slot (`IndexQueries.observations`) and is
  neither a version, a current version nor part of any count; a record the producer no
  longer lists is forgotten. A producer that lists no segments can describe the ones
  its entries name (`SegmentDescriptionAdapter`). ([SPEC 4.3](SPEC.md#43-local-index), ADR 0032)
- The index knows the current version of an Obserwator slot, which no link names: at the end
  of a scan Obserwator is asked (`current_version`; the capability `CurrentVersionAdapter`)
  for the slots the scan touched (a version written, back or gone, a problem found or
  resolved) and for those a scan that did not finish left without one; a scan that
  changed nothing asks for none. A slot with a damaged version (an invalid sidecar,
  another schema, a size that differs) has no current version and no older one stands in
  its place: it is `unreadable` with its problem. The catalog and the card show the
  current version and the clean-up report counts only the versions before it as unused.
  A version directory without its sidecar (`missing_sidecar`, a download in progress or an
  interrupted one) is no version and is explained as a non-critical, usually temporary
  problem; a sidecar of another schema (`unknown_schema`) has its own text. ([SPEC 4.4](SPEC.md#44-build-and-refresh),
  4.8.1, ADR 0032)
- A scan of one segment (`segment` of `POST /stores/{store}/scan`) goes only to the data
  source that owns the segment in the index (`IndexQueries.segment_producers`), so a
  Kartograf segment is never offered to the Obserwator directory of the same store; a name
  the index does not know goes to the sources that scan by segment, as it did before.
  Obserwator reads only its whole directory (its dataset is a label), so a job that names a segment
  it owns fails as `unsupported` before anything is scanned. ([SPEC 4.4](SPEC.md#44-build-and-refresh), ADR 0032)
- The index keeps the stations of each provider's current station catalog
  (`SCHEMA_VERSION` 10: an existing index is rebuilt when it is opened and filled by the
  next full scan): after a scan of the whole store the catalog of IMGW-PIB and the one of
  ČHMÚ are read (`read_catalog`; the capability `StationCatalogAdapter`) when their
  current version is not the one the stations came from, and a full scan reads them
  again. Every station is kept, one without a location with the catalog's reason
  (`none`, `zero`, `outside_country`) and no point; a located one is a point of the
  R*Tree `station_points`. A station is its store, provider and code as text, so the
  codes of the two providers never collide, and a new catalog version replaces the
  provider's stations at once. A catalog Obserwator refuses leaves its provider without
  stations and the scan says so (notice `stations_unreadable`). ([SPEC 4.3](SPEC.md#43-local-index), 4.4, 4.8.1,
  ADR 0032)
- The index keeps the coverage of each dataset's current series of stations
  (`SCHEMA_VERSION` 11: an existing index is rebuilt when it is opened and filled by the
  next full scan): after a scan of the whole store the `series.json` listing of each
  dataset (`read_series_index`; the capability `SeriesIndexAdapter`) is read when its
  current version is not the one the coverage came from, and a full scan reads every
  listing again; no Parquet file is read. Every variable of every station keeps its
  first and last date with a value, its gaps, its accumulated sums and the station's
  own known periods (ČHMÚ), and each of its years is counted in hydrological and
  calendar years (half-year characteristics: hydrological only) from the gap lists:
  its units, the known ones and those with a value, so a year without a station file
  is unknown, never a gap. A listing Obserwator refuses leaves its dataset without
  coverage and the scan says so (notice `series_unreadable`). ([SPEC 4.3](SPEC.md#43-local-index), 4.4, 4.8.4,
  ADR 0032)
- The coverage labels of [SPEC 4.8.4](SPEC.md#484-coverage-and-series-labels) come from the index alone, never from a series file:
  `IndexQueries.station_coverage` gives each variable of a station's series its label
  in a range of years (by default from the dataset's first year to the last published
  one) and a year type (by default hydrological for hydro and calendar for meteo;
  half-year characteristics stay hydrological): "ciągły · 1951–2025", "luki 3% · najdł.
  1981.06.02–1982.12.31" (the share rounded up, "<1%" never "0%"), "częściowy · od 1972
  · luki 12%", "brak danych (tylko H)" and "nieznane", with "· nieznane: 2011–2025" (at
  most two ranges, else "· nieznane: 136 lat"), and the row details: full years, the
  runs of gaps and those over 30 days, the units with a value and the accumulated sums.
  The text is written in the language of the request from the catalog `series.*`.
  (SPEC 4.8.4, [A-ADR-021](DECISIONS.md#adr-021-coverage-labels-of-imgw-series), ADR 0032)
- The stations over HTTP, from the index alone: `GET /stations` pages the stations of
  both providers by name with the filters of [SPEC 9.2](SPEC.md#92-resources) (`store`, `provider`, `kind`,
  `active`, `river_code` with `river_scope`, `dataset` (the dataset key), `variable`,
  `coverage` such as `Q:continuous` and `min_complete_years` such as `Q:30`, both
  repeatable and needing `dataset`, `years`, `year_type`, `location`, `limit`,
  `cursor`), in an area (`area_id`, or `bbox` with `bbox_crs`) with the stations on its
  boundary, those closer to it than their location uncertainty
  (`location.on_boundary`; `boundary=false` leaves them out). Each station has its
  location and each series with its version, file, SHA-256, licence and the formula
  IMGW requires, each variable labelled (P16); `counts` has `located`, `boundary`,
  `unlocated` (after the attribute and coverage filters, never placed in an area, [SPEC](SPEC.md)
  4.3 point 3) and `hidden` (the stations a coverage filter hid, which it labels before
  the page is cut). `GET /stations/{code}` is the station's card, `GET
  /stations/{code}/coverage` each variable year by year in R (`full`, `fraction`,
  `none`, `unknown`: the Timeline) and `GET /map/stations` the located stations of a
  map view, with each variable's state and label when `dataset` is given, or their
  grid above `limit`. A code that several stations share (two stores or providers) is
  `400` (`ambiguous_station`, `details.stations`) until `store` and `provider` name
  one. All four answer `503 missing_dependency` (`source_unavailable`) while Obserwator
  is not available, even when the index holds stations. The archive badge and the
  input archives of the card are not built yet. (SPEC 9.2, 6.7, 6.8, ADR 0032
  decision 13)
- `archiwista stations list` and `archiwista stations show KOD`: the stations and the
  card of one from the command line, with every parameter of `GET /stations` and `GET
  /stations/{code}` as an option of the same name (a repeatable parameter a repeatable
  option: `--coverage Q:continuous --coverage Q:gaps`). With `--json` they print the
  routes' answers, a refusal the routes' problem as the `archiwista-error/1` document
  (exit 6 without Obserwator); without it, Polish lines for a person: each station with
  the label of every variable of its series and the counters of the whole result, or
  the card with its facts, location, series and licence. ([AGENT_API](AGENT_API.md), ADR 0032
  decision 13)
- The projects of Obserwator: the project directories are searched for
  `imgw-project.json` beside `kartograf-project.json` after a scan of a store with an
  Obserwator directory, and a directory with both manifests is one project with the tasks
  of both, each with its producer; its pins name versions of the Obserwator index (state,
  slot, label), and `GET /projects/{project}/status` and `archiwista project-status` give
  Obserwator's check of its manifest (`not_downloaded`, `ok`, `corrupt`, `missing`)
  beside Kartograf's. An invalid manifest of one producer shows that producer's
  message and hides nothing of the other's, and a task name used in both manifests is
  the project problem `duplicate_task`. The Projects view and the store's projects show
  each manifest's store and state, and on a card of two manifests "Manifest
  producenta" chooses the manifest its actions act on. Obserwator has no project
  actions yet: an action on its manifest is refused (`422`, `no_project_actions`;
  v0.5). ([SPEC 4.7](SPEC.md#47-projects), ADR 0032 decision 14)
- The producers' commands as data, for people and agents ([ADR-034](decisions/0034-producer-commands-as-data.md)): `GET /commands` and
  `archiwista commands list` list the commands of every producer whose plugin offers
  them (Kartograf's catalog of `list_commands` and `command_schema`; `producer` keeps
  one) with their options (JSON type, whether required, the allowed values and their
  meanings, the default, bounds, the group of mutually exclusive options and the path
  role of a file path), what a run does (`read_only`, `writes`, `network`, `check`,
  `store`) and example lines, the summary and the description in the language of the
  request. `POST /commands/parse` (`commands parse PRODUCER LINE`) reads a pasted
  command line into a call (`options`, and `run`: the store root and the flags beside
  them), `POST /commands/validate` (`commands validate PRODUCER COMMAND --options JSON
  [--store ID]`) checks a call without the network, a command on a store with the
  directory of a configured store and never with the producer's default root, and `POST
  /commands/format` (`commands format …`) writes the producer's canonical line of a
  call, which parses back into the same call. The producer's refusal keeps its own text
  and hint, with the option in `details.option` (`400 validation_error`,
  `kartograf_error`); Archiwista refuses an option that is a file path (`403
  path_outside_root`), a command outside the catalog (`unknown_command`) and a command
  on a store without its store (`store_required`, `store_without_producer`; `404` for an
  unknown store). A producer whose plugin is missing refuses only its own commands
  (`503 source_unavailable`), one without commands answers `422 unsupported`
  (`no_commands`). Nothing of this uses the network or writes. ([SPEC 9.2](SPEC.md#92-resources), [SPEC 12](SPEC.md#12-requirements-for-kartograf-and-obserwator)
  KB-1 to KB-4, ADR-034)
- The availability at the source, as a background job ([ADR-035](decisions/0035-availability-at-the-source.md)): the job `availability`
  asks the producer what the source has for a kept area and a product (Kartograf's
  `check_availability` for NMT, NMPT and LAZ in PL and CZ: years, variants, the sheets
  and campaigns a download takes, the land in full sheets) and keeps the report in the
  index as the area's last one (`SCHEMA_VERSION` 8: an existing index is rebuilt when it
  is opened and filled by the next full scan). It needs the network: offline mode refuses
  it before a job exists (`409 conflict`, `offline_mode`). A check of the same area,
  producer and product joins an active one, except that a forced check (asking the source
  again) never waits for an unforced one. Kartograf's metadata cache is Archiwista's own,
  `metadata.db` in `cache/kartograf/` of the data directory, never Kartograf's default;
  the area goes to Kartograf as the envelope of its polygon in EPSG:2180 (EPSG:5514 for
  an area only in CZ), with the country `pl`, `cz` or `auto`. The producer's notices
  become the job's. ([SPEC 5.6](SPEC.md#56-background-jobs), 6.3, ADR-035)
- The availability at the source over HTTP and the command line ([ADR-035](decisions/0035-availability-at-the-source.md)): `POST
  /availability` (`{area_id, product, producer?, force?}`; `archiwista availability check
  AREA --product PRODUCT [--producer ID] [--force]`) answers a kept report younger than
  seven days at once (`200`, the model `AvailabilityInfo`: the area, `checked_at`, the
  job that asked and the producer's report), else starts the `availability` job (`202`
  with `Location: /api/v1/jobs/{job}`; the command runs it in the foreground and then
  prints the report it kept); `force` asks the source even with a fresh report. Offline
  mode refuses a check that needs the source (`409 conflict`, `offline_mode`; exit 4) and
  records nothing, while a fresh report still answers. `GET /availability`
  (`archiwista availability show …`) returns the last report of an area and a product
  without the network, `404` without one. An unknown area is `404`, a producer whose
  plugin is missing `503`, a product the producer does not check `422 unsupported`
  (`no_availability`, the products it checks in `details.allowed`). ([SPEC 6.3](SPEC.md#63-main-flow-area--product--availability), 9.2,
  ADR-035)
- The rows of an availability report ([SPEC 6.3](SPEC.md#63-main-flow-area--product--availability), 6.4, [ADR-010](DECISIONS.md#adr-010-year-coverage-labels-and-the-store-badge), [ADR-017](DECISIONS.md#adr-017-grouped-variants-without-file-format)): every
  `AvailabilityInfo` of `GET` and `POST /availability` and of `archiwista availability`
  has `rows`, one per year of each country, with the coverage label of its best variant
  as text in the language of the request ("pełne", "pełne · 2 kampanie", "częściowe ·
  58% · 1 ark. niepełny", "brak danych", with the Polish plural forms) and as structure
  (`coverage`), `other_variants` and the `variants` ranked complete, larger full share,
  fewer campaigns, finer resolution, the report's order; the formats of one set are one
  variant with its default format (ASC, then TIFF) and its size. `store` (`--store`)
  adds the store badge ("pobrane", "pobrane 5/12", "niepobrane") from the index;
  `horizontal`, `resolution` and `vertical_crs` (`--horizontal`, `--resolution`,
  `--vertical-crs`) fix those dimensions, and a year without such a variant is "brak
  danych". The command's text prints a line per year. A store that is not configured is
  `404`. The badge does not tell height systems apart (Kartograf names no store segment
  of a combination; a request in the plan).
- The plan of a download, as a background job ([ADR-036](decisions/0036-the-plan-of-a-run.md)): the job `check` asks the
  producer what a run of a command of its catalog would do in a configured store
  (Kartograf's `check_command` with `root=` the store's directory, never its default
  root, and Archiwista's metadata cache): each position with its status (`current`,
  `newer`, `missing`, `unverifiable`, `check_failed`), the labels of the local and of the
  available version, its path below the store root and its size when the producer tells
  it, else `null`, never 0 (Kartograf tells none yet, KC-3). The plan is kept in the index
  with its job (`SCHEMA_VERSION` 9: an existing index is rebuilt when it is opened), and
  the job's result has the counts, the size of the positions to download with
  `size_complete`, the producer's command line of the run (`kartograf … --root …`) and the
  store. It needs the network: offline mode refuses it before a job exists (`409
  conflict`, `offline_mode`). ([SPEC 5.6](SPEC.md#56-background-jobs), 6.5, 12.2 KB-5, ADR-036)
- A job may end `partial`: it did part of its work, and its `result` names what failed (a
  plan some of whose positions the source could not tell about: `result.failed`). It is a
  final state with a result and no error; a command following such a job exits 10. A plan
  with none of its positions checked fails the job (`source_unavailable`, reason
  `check_failed`). A client that lists the final states of a job must add `partial`.
  (ERR §1, [ADR-036](decisions/0036-the-plan-of-a-run.md))
- `POST /jobs` starts a job of a command of a producer's catalog on a configured store,
  kind `check` for now (the plan of a run, `202` with the job), and `GET /jobs/{job}/plan`
  returns the plan a `check` job kept (`ActionPlanInfo`: the counts, `todo`, the size or
  `null`, the producer's command line and each position), from the index without the
  network. Before a job exists the request is refused as the job's worker would refuse
  it: a store that is not configured (`404`), a command outside the catalog (`400`,
  `unknown_command`), one on no store or without a check (`422`, `no_store`,
  `no_check`), an option that is a file path (`403`), the producer's refusal of the
  options (`400`, its text) and offline mode (`409`); the job keeps the options as the
  producer read them. `archiwista jobs start check PRODUCENT POLECENIE --store ID
  [--options JSON]` runs the job in the foreground and prints it as it ended (exit 0, 10
  for `partial`), `archiwista jobs plan ZADANIE` prints the plan; `--json` gives the
  route's model. ([SPEC 9.2](SPEC.md#92-resources), [ADR-036](decisions/0036-the-plan-of-a-run.md))
- A producer plugin that offers its commands (`ActionAdapter`) also runs them in a store:
  `run(command, options, *, root, plan, on_progress, on_notice)` returns the
  producer-neutral `ActionResult` (`files[]` below the store root with `path`,
  `version_path`, `unit`, `size_bytes`, `sha256`, `label` and `status` `new`,
  `unchanged` or `relabeled`; `items[]` with the code and reason of each unit that
  failed), and `scope(path)` names the segment and the unit a scan reads a file's slot
  by. The Kartograf adapter calls `run_command` with `root=` the store's directory,
  Archiwista's metadata cache and, for the plan of a check, `update="upgrade", plan=…`;
  a plain file (`written`, `replaced`) or one outside the store is `data_error`, reason
  `broken_contract`. ([SPEC 12.2](SPEC.md#122-kb--command-catalog-and-generic-invocation) KB-5, [ADR-037](decisions/0037-the-run-of-a-command.md))
- The download, as a background job ([ADR-037](decisions/0037-the-run-of-a-command.md)): the job `download` runs a command of a
  producer's catalog in a configured store (Kartograf's `run_command` with `root=` the
  store's directory), with `plan_job` the plan a `check` job kept (`update="upgrade"`: only
  its positions to download; one whose source changed since is a failed item,
  `conflict`, `stale_plan`). Its progress events carry the producer's `unit`, `status`
  and `message`, its notices are the producer's, and its result keeps `files[]` and
  `items[]` with the counts of `new`, `unchanged` and `relabeled` files. When it ends the
  index shows the new versions without a scan (the slots of its files are read again);
  cancelled or stopped, it reads the slots of the units it named again first. A run with
  failed units ends `partial`, one with none done fails (reason `run_failed`). A download
  of the call an active download of the store runs starts with the warning notice
  `overlapping_job`. Offline mode refuses it before a job exists. ([SPEC 5.6](SPEC.md#56-background-jobs), 12.2 KB-5,
  ADR-037)
- `POST /jobs` starts a download too (`"kind": "download"`, optionally `"plan_job"`: the
  `check` job whose kept plan the run runs), and `archiwista jobs start download PRODUCENT
  POLECENIE --store ID [--options JSON] [--plan ZADANIE]` runs it in the foreground and
  prints the files by status and the units that failed. A download writes the store, so
  it needs the role `store_writer` or the setting `store_write_for_all`: without them a
  session or an agent token (which has the roles of the person who issued it) gets `403`
  (`permission_denied`) and no job is recorded; a plan needs no such permission. A
  `plan_job` the session does not see, or one that kept no plan, is `404`; one of another
  store, command or options is `409` (`plan_mismatch`). ([SPEC 9.2](SPEC.md#92-resources), 10.2, [SPEC 13](SPEC.md#13-roadmap-v01--v10-mvp--v1x) v0.3
  criterion 7, [ADR-037](decisions/0037-the-run-of-a-command.md))
- Every combination of an availability report has `commands`, the producer's own command
  lines that download it (Kartograf's `download_hint`, without the program name and the
  store), and every variant of a row names them by format (`commands`): `POST
  /commands/parse` reads a line into the call that `POST /jobs` plans and runs, so the
  interface needs no knowledge of a producer's flags. A report kept before reads with no
  commands. `GET /sources` and `archiwista sources --json` list for each producer the
  products whose availability at the source it checks (`availability`). ([SPEC 6.3](SPEC.md#63-main-flow-area--product--availability),
  [ADR-035](decisions/0035-availability-at-the-source.md))
- `POST` and `GET /session` say whether the session may write the stores now
  (`store_write`: the role `store_writer` or the setting `store_write_for_all`, read at
  each request like `roles`): the permission `POST /jobs` asks of a download, known to a
  client before it asks. ([SPEC 9.2](SPEC.md#92-resources), 10.2)
- The map's panel "Wybór" has a fourth step, "U źródła": a product whose availability a
  producer checks (`GET /sources`) and the target store, the area's last report with its
  date (`GET /availability`), "Sprawdź u źródła" and "Sprawdź ponownie" (the
  `availability` job, followed live), and a row per year with its coverage label, its best
  variant (sheet system, resolution, height system, formats, size or "rozmiar nieznany"),
  the store badge and the chip "+N wariantów" that lists the others. "Pobierz…" of a
  variant opens the plan window: each of its lines in the chosen format is read by `POST
  /commands/parse` and planned by a `check` job (no format is chosen for a variant without
  a default one), and the window shows the positions by status, what a run downloads with
  its size ("co najmniej …" when the producer tells only some sizes, "rozmiar nieznany"
  when none, never 0), each position, the positions the producer would refuse to write,
  the store with the producer's directory and each command line to copy. "Pobierz N
  pozycji" starts one `download` per plan (`plan_job`), asks to confirm first above 5 GB
  or 500 positions, and shows the progress, the files by status and the failed units; a
  session without `store_write` sees it disabled with the reason, and offline mode keeps
  the report and disables both actions; without a kept report, offline, the step says it
  cannot ask the source and points to "Stan lokalny", which shows what of the area the
  store holds ("lokalnie 76% obszaru"). A job that ended `partial` shows its summary
  too. ([SPEC 6.3](SPEC.md#63-main-flow-area--product--availability), 6.4, 6.5 h, 10.3, UC-02)
- Job controls ([ADR-038](decisions/0038-job-controls.md)): `POST /jobs/{job}/cancel` cancels a job that waits (at once,
  without a worker) or runs (it ends `cancelled` when its worker has stopped, within the
  stop timeout of 30 s) and answers `202` with the job as it is then; only whoever started
  the job or an administrator may (`403 permission_denied` otherwise, the new permission
  `job.cancel`), and a job that has ended is `409` (`job_finished`). A job another process
  supervises (a server's job cancelled at the terminal, or a terminal's job from the
  interface) is stopped by that process: a request file `<jobs>/<id>.cancel` that each
  supervisor carries out within half a second. `POST /jobs/{job}/retry` starts a job that
  ended `partial`, `failed`, `interrupted` or `cancelled` again as a new job of the session
  with its kind, store and parameters (`202`); one that succeeded or has not ended is `409`
  (`job_succeeded`, `job_active`), and what the kind needs is asked again (a download:
  `store.write`; a snapshot: `project.write`). `GET /jobs/{job}/log` returns the end of the
  job's log (`JobLog`: the last MiB, `truncated`, `size_bytes`); a job without a log is
  `404`, a `preview` job that also builds files of projects the session does not see
  `403`. A job the session does not see is `404` for all three. `archiwista jobs list`
  (the filters of `GET /jobs`), `jobs show`, `jobs cancel`, `jobs retry` (in the
  foreground, as `jobs start`) and `jobs log` give the routes' models with `--json`.
  ([SPEC 5.6](SPEC.md#56-background-jobs), 9.2)
- Projects created and changed through their producer ([ADR-039](decisions/0039-project-changes.md)): `POST /projects`
  (`producer`, `path`, `store`) has the producer write a new project's manifest in a
  project directory of the settings or at most four levels below one, where the next scan
  finds it (`400 project_not_discoverable` in a hidden directory, a store or deeper; `403
  path_outside_root` outside), naming the store's directory of the producer (relative to
  the project directory when the store has path aliases, never the producer's default
  root); the store is configured (`404`), has a directory of the producer (`400
  store_without_producer`) and can be read now (`503 store_unavailable`). Any person
  or their agent creates a new project and owns it (v0.4, above). `POST
  /projects/{project}/tasks` adds a task (a command of the producer's catalog with its
  options, checked without the network: the producer's refusal keeps its text and
  `details.option`, an option that is a file path is `403`) and `DELETE
  /projects/{project}/tasks/{name}` removes one with its pins (its files stay in the
  store), for the project's owner or an administrator (`404` for a project the session
  does not see, `403 permission_denied` for one it may not change). Each answers the
  project's card as the index holds it right after the change (`201` with `Location` for
  a new project); a producer that changes no projects is `422 unsupported`
  (`no_project_actions`). `archiwista project-init PRODUCER DIR --store STORE`,
  `project-add PROJECT NAME COMMAND [--options JSON] [--producer PRODUCER]`,
  `project-remove PROJECT NAME` and `project-status PROJECT` give the routes' models with
  `--json`. ([SPEC 4.7](SPEC.md#47-projects), 9.2)
- A lock of a project's manifest that stays past the producer's wait (Kartograf's
  `.kartograf-project.lock`, left by a change that was interrupted while it wrote) is
  named: creating a project and adding or removing a task answer `409 conflict` with the
  reason `project_locked`, the lock's path in `details.lock`, the producer's own text and
  the instruction to remove the directory when no program is changing the project.
  Archiwista never removes it. ([SPEC 5.6](SPEC.md#56-background-jobs), 14; [ADR-040](decisions/0040-project-jobs.md))
- The jobs of a project ([ADR-040](decisions/0040-project-jobs.md)): `POST /projects/{project}/jobs` (`kind` `download`,
  `repin`, `check` or `verify`; optionally `tasks`, every task when left out, exactly one
  for a repin) answers `202` with the job and `Location`. `download` has the producer
  download and pin the tasks not downloaded yet and restore missing pinned versions in
  the configured store the manifest names, `repin` pins one task anew to the source's
  newer versions, `check` compares the pins with the source without effects and
  `verify` checks the pinned files in the store without the network. A download and a
  repin need the project's owner or an administrator and the permission to write the
  stores (`403 permission_denied`, no job); a check and a verification need only to see
  the project, and a project the session does not see is `404`. Refused before a job
  exists: a manifest that names no configured store (`409`, `unknown_store`), a producer
  that runs no project jobs (`422 unsupported`, `no_project_actions`), a second job of
  the project (`409 conflict` naming it) and offline mode for all but `verify` (`409
  offline_mode`). A retry of a project's download or repin asks both permissions again.
  `archiwista project-download PROJECT [TASK ...]`, `project-repin PROJECT TASK`,
  `project-check PROJECT [TASK ...]` and `project-verify PROJECT [TASK ...]` run the job
  in the foreground and print the route's `JobDetail` with `--json` (exit `0`, `10`
  partial, `11` failed, `130`); the interface names the four kinds of jobs. ([SPEC 4.7](SPEC.md#47-projects),
  5.6, 9.2, [SPEC 13](SPEC.md#13-roadmap-v01--v10-mvp--v1x) v0.3 criterion 7)
- The job `preview_warm` prepares the first look at current versions ahead ([ADR-041](decisions/0041-preview-warm-up.md)):
  the preview pane's thumbnail and the map's tiles at the file's smallest zoom, of the
  versions its filters select (`store`, `product`, `segment`, `project` with its own
  data, `area_id`), in a render process of its own at the lowest CPU priority, within
  the room the preview cache has without evicting previews used in the last week; when
  the room runs out it stops with `stopped: cache_full`, the number of files `skipped`
  and a warning, and ends `partial` (also when a file failed). It never builds a local
  COG (`needs_build` counts the files waiting for one), uses no network and reads the
  stores only; a second warm-up finds the work ready without reading the store. `GET
  /jobs` and `archiwista jobs show` show it; the job protocol is version 9. ([SPEC 5.6](SPEC.md#56-background-jobs),
  5.7, [SPEC 13](SPEC.md#13-roadmap-v01--v10-mvp--v1x) v0.3 criterion 8)
- A warm-up of previews on request ([ADR-041](decisions/0041-preview-warm-up.md)): `POST /previews/warm` (optional `store`,
  `product`, `segment`, `project`, `area_id`; no body: every store's current versions)
  answers `202` with the `preview_warm` job and `Location`, and `archiwista preview-warm
  [--store] [--product] [--segment] [--project] [--area-id]` runs it in the foreground
  and prints the route's `JobDetail` with `--json` (exit `0`, `10` partial, `11`,
  `130`). Any session may warm; a store that is not configured, a project the session
  does not see and an area the index does not keep are `404` before a job. A project's
  own data is warmed only with `project`, and that job is shown only to those who see
  the project. The setting `preview_warm_after_scan` (off by default) has the scheduler
  warm the versions a store's scan has just indexed, once per scan. ([SPEC 5.7](SPEC.md#57-previews), 9.2,
  [SPEC 13](SPEC.md#13-roadmap-v01--v10-mvp--v1x) v0.3 criterion 8)
- Each project of `GET /projects`, of a store's `GET /stores/{store}` and the card of
  `GET /projects/{project}` say whether the session may change the project now
  (`project_write`: its owner or an administrator, read at each request like `roles`):
  the permission adding and removing tasks and a project's download and repin ask, known
  to a client before it asks; `archiwista projects` and `project` print it with
  `--json`. ([SPEC 9.2](SPEC.md#92-resources), 10.2)
- "U źródła" takes a pasted producer's command ("Wklej polecenie producenta", with or
  without an area; UC-15): the producer is the line's first word when it names an
  installed producer, else the step's; the producer reads the line and checks it without
  the network against the target store, and its text for a mistake shows at the field.
  "Zaplanuj…" opens the plan window for the line (no format to choose), which writes to
  the target store instead of the line's `-o` or `--root`. The plan window offers
  "Dodaj jako zadanie projektu": a project of the producer in that store that the session
  may change and the task's name; it adds the command as the project's task through the
  producer (offline too; a name the producer refuses shows at the name field) and, with
  something to download and the permission to write the stores, starts the project's
  download of the new task, which downloads and pins it ("Dodaj zadanie i pobierz N
  pozycji"). The option is disabled with the reason for a variant of several commands, a
  store without a project of the producer and a session that may change none. A project's
  job in a window shows its tasks by outcome or its files by state, and a failed job its
  instruction (the producer's lock). ([SPEC 6.5](SPEC.md#65-views-sketches) h, 10.3, UC-15; [ADR-042](decisions/0042-actions-in-the-interface.md))
- The Projects view acts on projects through their producer ([SPEC 6.5](SPEC.md#65-views-sketches) g, UC-06): the list
  has a column "Producent" and "Nowy projekt…" (the producer, a store with its directory
  and the project's directory in a project directory of the settings, `POST /projects`; a
  refusal of the directory or the store shows at its field). The card
  offers "Weryfikuj", "Sprawdź aktualizacje" and "Pobierz" for the project's tasks and
  "Przepnij" at each task (`POST /projects/{project}/jobs`), followed to their end with the
  tasks by outcome or the files by state, the card and "Stan teraz" read again; a job of
  the project that runs already is followed instead. "+ Zadanie" adds a pasted producer's
  command as a task (`POST /commands/parse`, then `POST /projects/{project}/tasks`; the
  producer's text at the line, or at the name for a refused name) and "Usuń" removes a
  task after a question. An action the session may not do is disabled and the card lists
  why: not the project's owner or an administrator (`project_write`), no configured store
  in the manifest, no permission to write the stores (`store_write`), offline mode for a
  check, a download and a repin, a job of the project running. A lock of the manifest that
  an interrupted change left shows with the instruction naming it. The card's line that
  Archiwista only shows a project is gone. (SPEC 6.5 g, 10.2, UC-06; [ADR-042](decisions/0042-actions-in-the-interface.md))
- The acceptance of v0.3 "Actions" ([SPEC 13](SPEC.md#13-roadmap-v01--v10-mvp--v1x)): `tests/e2e/test_acceptance_v03.py` walks
  UC-01 with the stand-in producer and UC-06 over Kartograf's fixture project without the
  network and asserts criteria 3, 4, 5 and 7 on the whole path;
  `tests/integration/test_live_actions.py` (marker `live`, opted in by
  `ARCHIWISTA_LIVE_ACTIONS=1`, run by hand) downloads one NMT sheet through
  Archiwista and through Kartograf's command line and compares the versions, SHA-256,
  sidecars and pins (criterion 1), cancels a project's download after its first sheet
  (criterion 2) and walks UC-01 and UC-06 against GUGiK (criterion 6). Criterion 8 was
  measured: the first thumbnail of a warmed version p95 4.1 ms on a local disk. [USAGE](USAGE.md)
  and [AGENT_API](AGENT_API.md) describe 0.3. (SPEC 13 v0.3)

### Changed

- Kartograf is re-pinned from `e14bc78c` to `7a1eb119` and Obserwator (extra `obserwator`)
  from `f4f6a8d` to `11eedea`, their commits in Nogat's release set candidate-6
  (`pyproject.toml`, `uv.lock`). Both changed only their documentation between the two
  sets; the supported ranges are unchanged.

- Kartograf is re-pinned from `c9afdd3f` to `e14bc78c`, its commit in Nogat's release set
  candidate-5 once Kartograf became a member of the first joint release (`pyproject.toml`,
  `uv.lock`). Kartograf changed only its documentation and a docstring between the
  two; the supported range is unchanged.

- Obserwator is re-pinned from `3816b3c` to `f4f6a8d`, its commit in Nogat's release set
  candidate-5, the first joint release (`pyproject.toml`, `uv.lock`); Kartograf stays at
  `c9afdd3f`. Obserwator changed only its documentation between the two; the supported
  ranges are unchanged and both builds keep their versions.

- Obserwator moves to `3816b3c` of its `develop` (`pyproject.toml`, `uv.lock`), with the
  daily synoptic data `pl.imgw.meteo_synop_daily` in its store (Obserwator ADR-022) and
  the download-only `pl.imgw.meteo_synop_terms`, `pl.imgw.warnings_hydro_archive`,
  `pl.imgw.warnings_meteo_archive` and `pl.imgw.actinometric` (Obserwator ADR-023; not
  indexed). A meteo station of the current synop series, `synop` in Obserwator's station
  catalog, is indexed as `synoptic`, so the map shows it as „stacja synoptyczna” and
  `meteo_kind=synoptic` finds it ([SPEC 4.8](SPEC.md#48-imgw-data-datasets-stations-series)).

- ČHMÚ's processing line no longer says how the data were processed (Nogat ECO-071,
  DEV-20.3, DEV-20.4; [A-ADR-055](decisions/0055-provider-attribution.md) erratum 4): every answer, view, command output, hand-off,
  CSV and export with processed ČHMÚ data carries „Dane ČHMÚ zostały przetworzone” once,
  instead of „… (normalizacja i zmiana formatu)” or „… (normalizacja i zmiana formatu,
  zestawienia i wykresy)”. A line „Dane ČHMÚ zostały przetworzone (…)” of an older product,
  whatever its words in parentheses, is read as that line and merges with it. The lines are
  chosen when they are read, so no store or index needs a rebuild (an export written
  before keeps its `ATTRIBUTION.txt`). Nogat's GUI kit 0.7.1 of `f5e9697` is copied whole
  into `src/archiwista/web/nogat/` ([A-ADR-054](decisions/0054-nogat-gui-kit.md) erratum 4): its strip reads an older ČHMÚ
  line as the new one, and its regulamin template stays version 1.0, corrected in place.

- Documentation audited against the code of 2026-11-14: README, `CLAUDE.md`'s maps,
  [SPEC](SPEC.md), [ARCHITECTURE](ARCHITECTURE.md), [USAGE](USAGE.md), [AGENT_API](AGENT_API.md), [PRD](PRD.md) and [SCOPE](SCOPE.md) state what the code does (the Nogat
  standard 1.0, the routes, models, commands, exit codes, job kinds, index and state
  schemas and the views as they are); the progress note holds only its status, next steps
  and open questions (Nogat DOC-6.1); ADRs whose facts changed have errata dated 2026-11-14, and the
  decisions accepted by the merge of 2026-11-03 say so in the index.

- **Breaking:** every format is version 1 until the first release (Nogat REL-1.4,
  ECO-072; nothing is released yet). `archiwista state export` writes `archiwista-state/1`
  again, the document that was `archiwista-state/2`; `archiwista state import` reads it, a
  copy written as `/2` and one of before v0.4. The local index is rebuilt (schema 1) when
  it is opened and filled by the next full scan; `GET /health` reports
  `index.schema_version` 1. The state database has one schema version, 1: a database
  numbered 5, the same tables, is renumbered when it is opened and keeps everything, while
  one written by an Archiwista older than 2026-11-04 (schema 2 to 4) no longer opens
  (export it with that Archiwista and import the copy into an empty database). The
  protocol between the server and its job workers is 1.

- The info texts of the interface follow Nogat DEV-15.14 (ECO-069): titles, hints and notes
  are impersonal, address the user only in an instruction and name no program, file format,
  internal symbol or development status. The offline note at the source reads „Brak sieci —
  widać tylko magazyn.”, the annual chart's note „roczne maksimum i minimum wyznaczone z
  charakterystyk półrocznych IMGW-PIB”, and a producer without commands „nie udostępnia
  poleceń” without „jeszcze”; the hint of „Zakres lat etykiet” names the range instead of
  the symbol R, and a local coverage without a percentage says that the share of the area
  is computed only in the planar systems of PL and CZ. The hint of the rectangle, the
  wizard's indexing note, the preview texts and the hint of „Pamięć podglądów” no longer
  name the producer's transformation, the server's scheduler or „(COG)”; the titles of
  „Moje” in „Zadania” and of a job without access, the hint of the company sign-in, the
  texts of a set in the making and the introduction of „Polecenia producenta” no longer
  address the user.
- Kartograf is re-pinned from `d0990c89` to `c9afdd3f` and Obserwator from `0591b82` to
  `0394af7`, the commits of Nogat's release set candidate-4 (`pyproject.toml`, `uv.lock`;
  the supported ranges are unchanged, both builds keep their versions). Kartograf changes
  its internals and CI only. Obserwator's `store sync` also downloads hydro.imgw.pl's
  station details (`pl.imgw.hydro_details`, its ADR-021) into the raw root, and the
  IMGW-PIB station catalog it builds from them gives a hydrological station's „Rok
  założenia”, „Zero wodowskazu” and „Kilometr rzeki”, with hydro.imgw.pl's line among the
  catalog's lines; a catalog without them leaves the three empty.
- **Breaking:** Obserwator is re-pinned from `f9f4ee79` to `0591b82`, which keeps a store
  in two roots (its ADR-015 and ADR-017; [A-ADR-056](decisions/0056-obserwator-raw-and-data-roots.md)). Archiwista runs only Obserwator's
  `store sync`, into the raw root: `series build` and `store catalog` leave
  `GET /commands`, „Polecenia producenta” and the plan window, and Obserwator builds the
  series and station catalogs itself, offline. A project's pins of series and station
  catalogs are `not_checkable` (the call of such a version is refused as
  `command_not_rebuildable`); pins of archives are checked, re-pinned and restored as
  before. The field `obserwator` keeps its meaning (the directory of
  `obserwator-store.json`, now called the raw root, „Katalog surowy Obserwatora”); the
  default root offered under it is Obserwator's default raw root (`OBSERWATOR_RAW_ROOT`,
  else `<data_dir>/obserwator-raw`). A store Obserwator wrote before its ADR-017 is read as
  a raw root: its `series/` and `stations/` are `unknown_entry` problems and its stations
  and series are not shown until it is split (Obserwator's `docs/USAGE.md` "Splitting a
  store") and `obserwator_data` is set; entered as `obserwator_data` it is refused
  (`wrong_root`). The `stores.roots` JSON of the index is keyed by settings field.
- **Breaking (`archiwista serve`):** the option `--access-log` is removed with Uvicorn's
  access log and its `token=` redaction: the server always writes its own access log
  (Added, [A-ADR-057](decisions/0057-nogat-server-logs.md)). Drop the option from a command line or a service unit; the logs are
  in `<state_dir>/archiwista/logs/`. The one-time address
  (`http://127.0.0.1:<port>/#token=…`), and in team mode the origin, goes to standard
  output only when it is a terminal: run by a service manager, whose journal keeps
  standard output, the server prints nothing there; the browser it opens, or an address
  from `archiwista token`, starts a session.
- „Zgłoszenia” is Nogat's kit view `<nogat-admin-feedback>` (kit 0.7.0, Nogat DEV-15.13,
  ECO-067; [A-ADR-054](decisions/0054-nogat-gui-kit.md) erratum 3) with Archiwista's sign-in and roles: „Nieprzeczytane: N z
  M”, „Tylko nieprzeczytane”, „Oznacz jako przeczytane” and back, „Usuń” after a
  confirmation, each report's context folded under „Kontekst”. **Breaking (API):** a
  report of `GET /admin/feedback` and `PATCH /admin/feedback/{id}` is `{id, created_at,
  message, context, is_read}`, its `user_id`, `contact`, `page_url`, `user_agent` and
  `diagnostics` now inside `context`; `DELETE /admin/feedback/{id}` answers `200
  {"status": "deleted"}` instead of `204`; every answer under `/api/v1/admin/` carries
  `Cache-Control: no-store`. Nogat's GUI kit 0.7.0 of `229ade3` is copied whole into
  `src/archiwista/web/nogat/`.

- The providers' terms are linked, no longer restated ([A-ADR-055](decisions/0055-provider-attribution.md) erratum 2; Nogat ECO-065):
  the line „Dane pochodzą z serwisu hydrologicznego IMGW-PIB https://hydro.imgw.pl” and the
  summary of the IMGW-PIB terms of use („Dane IMGW-PIB można wykorzystywać
  nieodpłatnie…”) are gone from every answer, view, command output, hand-off, CSV and
  export, and the terms lines name whose terms they link: „Regulamin danych IMGW-PIB:
  https://danepubliczne.imgw.pl/regulations”, „Regulamin serwisu hydrologicznego IMGW-PIB:
  https://hydro.imgw.pl/#/regulamin” (with station positions) and „Regulamin danych
  PMAXTP: https://klimat.imgw.pl/opady-maksymalne”. An IMGW-PIB file as published carries
  its source and „Regulamin danych IMGW-PIB”; processed data the mark of processing too;
  stations with positions the hydrological service's terms too; PMAXTP its source, mark
  and monograph with „Regulamin danych PMAXTP”; ČHMÚ's lines are unchanged. The lines are
  chosen when they are read, so no store or index needs a rebuild (an export written
  before keeps its `ATTRIBUTION.txt`). The guide's card „Warunki IMGW-PIB” no longer quotes
  the summary. Nogat's GUI kit 0.6.0 of `b46eb5b` is copied whole into
  `src/archiwista/web/nogat/`, and `schemas/nogat/handoff-1.schema.json` is Nogat's of
  `b46eb5b` ([A-ADR-054](decisions/0054-nogat-gui-kit.md) erratum 2, [A-ADR-052](decisions/0052-station-series-to-hydrolog.md) erratum 3).
- The data providers' lines take less room on screen ([A-ADR-055](decisions/0055-provider-attribution.md) erratum 1; Nogat DEV-20.5,
  ECO-064): each view and card has one compact strip, Nogat's `<nogat-sources>`, in place
  of the blocks „Źródło danych i warunki”. It shows only the source, the mark of
  processing (and PMAXTP's) and „Źródło: ČHMÚ, CC BY 4.0” with „ČHMÚ” and „CC BY 4.0”
  as links, each once, then „Źródła i warunki”, which opens „Źródła danych i warunki
  korzystania” with every line and the terms, and there „Kopiuj atrybucję”; `Esc` closes
  that window only. The strip stands under the map, under the Katalog's lists of files
  and of stations (above the keys, with the lines of the map beside them), under the
  version comparison's maps and the station comparison's facts, and at the foot of the
  station card (with its chart's lines; the chart has no block of its own) and of the
  file card. Measured in Chromium, the lines of text they take at 1440×900 / 390×844:
  map 7 → 2 / 19 → 5, the station card with its chart 23 → 3 / 28 → 4, the file card
  9 → 2 / 11 → 3. The answers, the command line, the hand-off, the exports and the CSV
  keep every line in full. Nogat's GUI kit is copied whole into
  `src/archiwista/web/nogat/` (0.6.0, above), with `nogat-sources.js` and `.css` and the
  regulamin files `nogat-terms.*` ([A-ADR-054](decisions/0054-nogat-gui-kit.md) erratum 1).
- **Breaking:** `attribution` of `GET /stations/{code}/series` (`StationChart`) and of
  `GET /stores/{store}/versions/{version}` (`VersionCard`) is an array of lines, no longer
  the sidecar's string, and both answers gain `terms_notice` ([A-ADR-055](decisions/0055-provider-attribution.md), DEV-20.6): the
  lines of the data's origin (an IMGW-PIB archive as published gives its source alone, a
  series the source and the mark of processing, a station catalog the hydrological
  service too), and for a producer that names no origin (Kartograf) the sidecar's
  attribution as its one line. The station card's section „Licencja i atrybucja” is
  replaced by „Źródło danych i warunki”, the lines „Licencja …:” of the command line by
  the block „Źródła danych i warunki korzystania:”, and the export README's section
  „Źródła danych” by „Źródła danych i warunki korzystania” with the terms after the
  lines ([A-ADR-045](decisions/0045-station-views.md) erratum 3, [A-ADR-049](decisions/0049-projects-in-archiwista.md) erratum 7).
- The copy of Nogat's `handoff-1.schema.json` is Nogat's of `develop` `55a2d4b`, which
  allows `attribution` and `terms_notice` ([A-ADR-052](decisions/0052-station-series-to-hydrolog.md) erratum 2).
- „Do Hydrologa” of the station card hands off through Nogat's kit ([A-ADR-052](decisions/0052-station-series-to-hydrolog.md) erratum 1,
  [A-ADR-054](decisions/0054-nogat-gui-kit.md)), as Hydrograf and Hydrolog do: „Plik przekazania” saves
  `<subject>.handoff.json` with `\/:*?"<>|` and control characters as `-`, runs of white
  space as one space and the ends trimmed, in 2-space JSON with a final newline (the
  document is the same; `archiwista stations handoff` prints it as before); the notes
  are the kit's („Skopiowano przekazanie do schowka.”, „Zapisano plik „…”.”), and with
  Hydrolog in the menu „Aplikacje” the note links „Otwórz Hydrologa”.
- The copies of Nogat's `handoff-1.schema.json` (with `node_provenance`) and
  `error_registry.json` (the standard numbered 1.0; `_errors.STANDARD_VERSION` `"1.0"`,
  the codes unchanged) are Nogat's of `7786271`.
- Kartograf is re-pinned from `9deaa314` to `d0990c89` and Obserwator from `1ee5457` to
  `f9f4ee79`, the commits of Nogat's release set candidate-2 (Nogat `587c909`;
  `pyproject.toml`, `uv.lock`; the supported ranges are unchanged, both builds keep their
  versions). Kartograf's catalog, which the producer commands follow, offers `soil hsg
  --depth-rule least-permeable` (`--depth` is no longer required) and `hydro download
  --product pgw`, and Kartograf refuses NMT and NMPT sheets of different cell sizes
  (`ResolutionMismatchError`, a data error); a store's PGW data (Kartograf ADR-059:
  `hydro/pl_pgw_gdb` for the whole-country archive, `hydro/pl_pgw` for an area
  GeoPackage) are known segments of the index, `unrecognized` with the previous pin, so
  their versions can be searched and pinned in a project's set; Obserwator changes
  wording only.
- A re-pin and a restore of a project's set confirm the plan of the set's check ([ADR-042](decisions/0042-actions-in-the-interface.md)
  erratum 2, option H; decided 2026-11-09): `POST
  /projects/{project}/jobs` takes `plan_job` with `repin` and `restore` (`archiwista
  project-repin` and `project-restore` take `--plan JOB`), the `project_check` job whose
  plan was confirmed. A check the session does not see, or without its plan (waiting,
  running, failed), is `404`; one of another kind, project or set, or of a set whose pins
  changed since, is `409 conflict` (`plan_mismatch`, the job in `details.job`); a
  `plan_job` with `verify` or `check` is `400`. The job keeps it in `params.plan_job`
  (`null` without it) and still asks the source again, so it fetches what the source has
  then. A `project_check`'s pin rows name the pinned `sha256`. The project card's
  „Przepnij” and „Przywróć brakujące” open the set's plan window, which runs that check,
  shows the set's plan and starts the job only when it is confirmed.

- A Kartograf store without its marker `kartograf-store.json` names the command that
  marks it in its status text too, so the banner and the Store view say „… nie ma pliku
  kartograf-store.json — zaznacz magazyn poleceniem: kartograf store init --root
  <path>”, as the job error's hint, the settings problem and `archiwista doctor` did;
  an Obserwator store without its marker already did so.
- The map's products of IMGW-PIB data are its stations: the family `hydro`, which holds
  daily, monthly and half-year data and the station list, is „Stacje hydrologiczne”
  (it was named after its biggest dataset, „Dane hydrologiczne dobowe”), `meteo` is
  „Stacje meteorologiczne”, and the station catalog („Katalog stacji IMGW-PIB”), which
  holds the stations of both, is no longer a product of the map (it stays in the
  Catalog). A producer names a product through the new optional capability
  `ProductNameAdapter`; `GET /products` gives it as `name`.
- „Wszystkie produkty” on the map draws the store's stations of every kind beside the
  outlines of its files, without a coverage colour (it drew Kartograf's outlines only).
- A station's tooltip on the map names it only: name, type and river, code and provider;
  the labels of its variables, which covered the map, are on its card.

- The Obserwator pin is Obserwator `1ee5457` (release set candidate-1, its results, errors
  and catalog after the Nogat standard 1.0). The supported range is `>=3.0.0.dev0,<4`, as
  that build is `3.0.0.dev0`; the adapter reads the store marker's schema from
  `StoreInfo.store_schema` and a refusal of the producer keeps its hint (`hint` of the
  error document beside its unchanged message).
- The Obserwator pin and the README links use the renamed repository
  `github.com/Daldek/Obserwator` (was `Daldek/IMGWTools`); the commit is unchanged.
- **Breaking:** IMGWTools is called Obserwator (Nogat ECO-057, Obserwator's ADR-009), and
  every name Archiwista derives from the tool follows; nothing else changes. The source
  is pinned to Obserwator `651d4d73` (`pyproject.toml`, `uv.lock`; the supported range
  is unchanged) and installed with the extra `archiwista[obserwator]` (was
  `archiwista[imgw]`). The plugin and producer is `obserwator` (was `imgw`) in `GET
  /sources`, `archiwista doctor`, `GET /commands`, the index and a project's stores, sets
  and pins; its adapter is `archiwista.adapter.obserwator`. A store names its directory
  `obserwator` in `config.toml` and in `GET`/`PUT /settings` (was `imgw`; the wizard's
  field is "Katalog Obserwatora"), and a refusal of the producer has the reason
  `obserwator_error` with `details.obserwator` (was `imgwtools_error`,
  `details.imgwtools`). The adapter reads the marker `obserwator-store.json`
  (`obserwator-store/1`), the sidecars `obserwator-meta/1` and the series index
  `obserwator-series/1`, names `obserwator store init --root <path>` as the fix of a
  store without a marker, and the wizard offers the root of `OBSERWATOR_ROOT`,
  `[obserwator] root` of `nogat.toml` or `<data_dir>/obserwator`. IMGW-PIB, the dataset
  keys `pl.imgw.*`, the requirement ids IMGW-1 to IMGW-21 and the export folder `IMGW`
  keep their names. No alias and no conversion (ECO-056): rename `imgw` to `obserwator`
  in the stores of `config.toml` (the old key is refused), download the data again into
  an Obserwator store (Obserwator reads no store marked `imgw-store.json`), and rename
  `"producer": "imgw"` to `"obserwator"` in a project file a development build wrote (a
  closed set's `pins_sha256` then no longer matches its pins). The local index is
  rebuilt (schema 18) when it is opened and filled by the next full scan.
- Kartograf is re-pinned to `9deaa314`, the head of its `develop` (`pyproject.toml`,
  `uv.lock`; the supported range is unchanged): it knows the store of Obserwator by the
  marker `obserwator-store.json`, so a Kartograf directory that holds it, or a directory
  with that marker alone, is `foreign_store` (Nogat ECO-057).
- Kartograf is re-pinned to `eab8612d` (`pyproject.toml`, `uv.lock`; the supported range is
  unchanged): `--geometry` selects the sheets each feature's geometry meets, not its
  envelope's, and reads GeoJSON (Kartograf ADR-058; [A-ADR-035](decisions/0035-availability-at-the-source.md) erratum 2).
- The plan window of a download has one "Zamknij" instead of "Zwiń" and "Zamknij" (decided
  2026-10-31). Once a download started, "Zamknij" and `Esc` only
  hide the window, while the download runs and after it ended: "Pokaż okno planu" in
  the list under the top bar's "Pobieranie" and a toast's "Pokaż wynik" show it again
  with its progress or result until the download is removed from the list. The old
  "Zamknij" let the window go for good.
- Projects are to become Archiwista's own ([A-ADR-049](decisions/0049-projects-in-archiwista.md); decided 2026-10-31,
  ECO-054): a project directory will hold `archiwista-project.json`
  (`archiwista-project/1`), written only by Archiwista under its lock
  `.archiwista-project.lock`, with a name, a description, an area in `obszary/`, the store of
  each producer and groups of pinned versions; versions the store holds will be pinned
  without the network from "Stan lokalny", the Catalog and the file card ("Dodaj do
  projektu…"), and the plan window's "Dodaj jako zadanie projektu" becomes "Dodaj do
  projektu"; the project jobs become verify, check, re-pin and restore; the card gets the
  project's activity from the action log, and exports of the pinned data (the QGIS
  export stays v1.1). Kartograf and Obserwator remove their project
  manifests (`kartograf-project.json`, `imgw-project.json`), which Archiwista will no longer
  read or migrate. [SPEC](SPEC.md) (4.7, 8.4, 9.2, 13 "Projects"), [SCOPE](SCOPE.md) and [PRD](PRD.md) describe it, [A-ADR-039](decisions/0039-project-changes.md)
  and [A-ADR-040](decisions/0040-project-jobs.md) are superseded; it is built in phases and released together with v0.3
  and v0.4.

- **Breaking:** the producers are re-pinned to their commits without projects
  ([A-ADR-049](decisions/0049-projects-in-archiwista.md)): Kartograf `dbcfe5bb` and IMGWTools (now Obserwator) `8cd6844c`
  (`pyproject.toml`, `uv.lock`;
  the supported ranges are unchanged); their project manifests and functions are gone.
  The source interface `archiwista.sources` no longer has `ProjectActionAdapter` and the
  project types `PinnedVersion`, `ProjectTaskRun`, `ProjectRun`, `ProjectFileState`,
  `ProjectFileStatus`, `PROJECT_FILE_STATUSES`, `ProjectCheck`, `TaskOutcome` and
  `TASK_OUTCOMES`: a plugin implements `VersionCommandAdapter` instead. The local index
  is rebuilt (schema 16) by the next scan.

- **Breaking:** projects are Archiwista's own file ([A-ADR-049](decisions/0049-projects-in-archiwista.md)): a project is a
  directory holding `archiwista-project.json`, and the producers' manifests
  (`kartograf-project.json`, `imgw-project.json`) are no longer read; a directory with only
  such a manifest is no project. `archiwista project-init KATALOG [--name NAZWA]
  [--description TEKST] [--area-id OBSZAR]` / `POST /projects` (`{"path", "name"?,
  "description"?, "area_id"?}`) write the file (no `producer` and `store` any more: a store
  of a producer is named with `archiwista project-store PROJEKT PRODUCENT --store MAGAZYN` /
  `PUT /projects/{project}/stores/{producer}`); new are `archiwista project-edit` / `PATCH
  /projects/{project}` (name, description) and `archiwista project-area` / `PUT
  /projects/{project}/area` (an area written into `obszary/`, or cleared). Removed: the
  tasks (`project-add`, `project-remove`, `POST`/`DELETE /projects/{project}/tasks`), the
  producers' status (`project-status`, `GET /projects/{project}/status`) and the project
  jobs (`project-download`, `project-repin`, `project-check`, `project-verify`, `POST
  /projects/{project}/jobs`, the job kinds `project_*`). A project and its card carry
  `description`, `state` and `problem` (an invalid file or one of a newer format stays
  listed), `stores`, `area` (its state: `ok`, `missing`, `changed`, `invalid`) and `groups`
  of pinned versions with their pins, instead of `manifests`, `tasks` and `producers`; a
  pin of a slot names its `group` instead of `task`, as does a problem. A change takes the
  lock `.archiwista-project.lock` (`409 project_locked` after 5 s), refuses an invalid or
  newer file (`409 invalid_project_file`, `unsupported_project_schema`), and a directory
  that cannot be written is `500 io_error` (`project_file_write_failed`). The action log
  has `project.update`, `project.area` and `project.store` instead of `project.task_add`
  and `project.task_remove`, and `project.create` names the project's `name` instead of
  the producer. The local index is rebuilt (schema 15): its project files are read again
  by the next scan. `archiwista doctor` no longer names `kartograf-project/1`.

- **Breaking:** the Projects view follows the project file ([A-ADR-049](decisions/0049-projects-in-archiwista.md)): the list
  shows each project's description, the store of each producer, its groups, pinned and
  missing versions, and an invalid or newer file with the reason; "Nowy projekt…" asks
  the directory, a name, a description and an optional area file (copied into the
  project's `obszary/`); the card shows the directory, the stores, the area and its
  state, who created the project, its problems and its groups of pinned versions with
  their origin (a plan's commands, or where the versions were chosen) and the state of
  each pin; "Zmień…" changes the name, the description, the area and the store of a
  producer. Gone until the project's jobs come back: "Stan teraz", "Weryfikuj",
  "Sprawdź aktualizacje", "Pobierz", "Przepnij", "+ Zadanie", "Usuń" and the producer
  selector of a project, and the plan window's "Dodaj jako zadanie projektu". The file
  card says "Przypięta w: {project} ({group})"; the Store view lists a project with its
  pinned and missing versions.

- Pinning what the store holds ([A-ADR-049](decisions/0049-projects-in-archiwista.md) decisions 7 and 8): `archiwista
  project-pin PROJEKT ZESTAW (--version MAGAZYN:WERSJA … | --query JSON) [--from …]
  [--add]` / `POST /projects/{project}/groups` and `…/groups/{group}/pins` pin named
  versions, older ones too, or the versions of a catalog query into a local group,
  offline from the index (`PinOutcome`: pinned, already pinned, skipped with
  `missing` or `no_sha256`); `archiwista project-unpin PROJEKT ZESTAW [--pin
  PRODUCENT:WERSJA …]` / `POST …/groups/{group}/unpin` and `DELETE
  …/groups/{group}` remove pins or a group. The first pin of a producer names the
  project's store; refused are more than 10,000 versions (`too_many_pins`), a taken
  or invalid group name, a group of the plan window, a version of another store
  (`other_store`) and a project store matching no configured one (`unknown_store`).
  The action log has `project.pin` and `project.unpin`.

- A download pins what it leaves into a new project group ([A-ADR-049](decisions/0049-projects-in-archiwista.md) decision
  9): `POST /jobs` with `"pin": {"project", "group"}` / `archiwista jobs start
  download … --pin PROJEKT --pin-group ZESTAW` needs `project.write` of the project
  too and is refused before a job as a new group is (a taken or invalid name,
  `other_store`, `unknown_store`); a retry asks the same. When the job succeeds, its
  worker writes the group after the rescan, origin `plan` with the job's producer and
  calls: every file of the run and, for each call with a kept plan, the current
  version the store holds at each other position. `result.pin` tells what was pinned
  and what was not (`not_in_store`); a job that ends `partial` pins nothing
  (`job_partial`), and a write that fails ends the job `partial`. The job belongs to
  the project in `GET /jobs?project=`, and `job.start` in the log names the project
  and the group.

- **Breaking:** the year types are each person's preference (v0.4, [ADR-047](decisions/0047-team-shared-work.md) erratum 1):
  `year_types` left `GET` and `PUT /api/v1/settings`, and `PUT
  /api/v1/settings/year-types` is removed; use `PUT /api/v1/preferences`. A
  `year_types` table in `config.toml` is ignored, left out of the file at the next
  change of the settings, and `archiwista doctor` names it as a warning until then.
- The basemap chosen in the map's legend is the person's preference (v0.4, [ADR-047](decisions/0047-team-shared-work.md)
  decision 6): it comes back in every browser the person signs in from, and the
  browser's `localStorage` no longer keeps it. The map asks for no basemap before the
  choice is read.
- **Breaking:** scans of a store, unit outlines and link checks (`POST
  /stores/{store}/scan`, `/footprints`, `/link-check`, and their retry) and a retry of
  the scan of every project's data folder need the role `admin` (the new action
  `store.scan`; `403 permission_denied` otherwise); the scheduler scans on its own.
  (v0.4, [A-ADR-029](DECISIONS.md#adr-029-store-write-role-and-project-sharing) erratum 2)
- `GET /jobs` lists every job of the queue (v0.4, [ADR-047](decisions/0047-team-shared-work.md) decision 3): a job only of
  projects the session does not see, left out before, is listed with `hidden: true`
  (a new field of `JobDetail`), its kind, store, who, state, times and progress
  counts, and empty `params`, `session`, `result` and `error`; its own address, its
  events and its log still answer `404`.
- **Breaking:** `archiwista state export` writes `archiwista-state/2`: the password
  hashes (`passwords`), the preferences (`preferences`) and the action log (`actions`,
  instead of `permission_log`), and each account's `sessions_revoked_at`. The copy is
  a secret: the file gets mode `0600`. `archiwista state import` reads `/2` and still
  `/1`, whose log entries become `ok` entries of the action log. ([ADR-047](decisions/0047-team-shared-work.md))
- A page of stations with the labels of their series is read faster: the
  years of the page come from the index as plain rows, and a label goes over a
  variable's years once. `GET /api/v1/stations?dataset=…&limit=200` over 200 water gauges
  with H, Q and T of 75 years went from about 255 ms to about 200 ms (median) on the
  development machine. `archiwista stations list --help` no longer says the list is by
  name only.
- Kartograf is pinned at `a4b92916`, and the adapter uses what it asked for:
  the probe of a store is Kartograf's `store_state(root)`, not a copy of its judgement by file
  name (`adapter/kartograf/marker.py` is gone; [ADR-031](decisions/0031-judge-the-store-marker-in-the-adapter.md) erratum 1): the reasons keep their names,
  the parent of a store is now `foreign_store` (Kartograf's `nested_store`) and a directory with
  other files `not_a_store`, a refused marker or nested store carries Kartograf's own text, and
  an unreadable marker is `error`; a task is added with `run_command("project add", …)`, which
  converts a box itself ([ADR-039](decisions/0039-project-changes.md) erratum 2); a lock that stays is recognised by Kartograf's reason
  `project_locked` and the path it gives, no longer by the directory beside the manifest
  ([ADR-040](decisions/0040-project-jobs.md) erratum 2).
- **Breaking:** a project is its directory, with the manifest of one producer or of
  both (ADR 0032 decision 14). `GET /projects` items and the card `GET
  /projects/{project}` (and `archiwista projects`, `project … --json`) lose
  `producer`, `store`, `status`, `problem` and `scanned_at`: they are in `manifests`,
  one entry per producer's manifest (`producer`, `store`, `status`, `problem`,
  `scanned_at`), Kartograf's first; every task and pin has `producer`. `GET
  /projects/{project}/status` (`archiwista project-status`) answers `{"project",
  "manifests": [{"producer", "status", "checked_at", "stale", "stale_reason",
  "tasks"}]}`. A change of a task and a project's job act on one manifest: the
  `producer` of `POST /projects/{project}/tasks` and `POST /projects/{project}/jobs`,
  `?producer=` of `DELETE /projects/{project}/tasks/{name}` and `--producer` of
  `project-add`, `project-remove`, `project-download`, `project-repin`,
  `project-check` and `project-verify` name it, else it is the project's only one; a
  project of two manifests refuses a request without it (`400`, `producer_required`),
  and `other_producer` names a producer without a manifest in the project. The
  index keeps one project per directory with its manifests (`SCHEMA_VERSION` 13: an
  existing index is rebuilt when it is opened and filled by the next full scan).
- **Breaking:** a `check` or `download` job takes `calls` (1 to 1000 `{"command",
  "options"}` of one producer) instead of `command` and `options`, so all the lines of a
  report's row, or of a pasted list, are one check and one download ([ADR-044](decisions/0044-one-job-per-row.md)): `POST /jobs`,
  `archiwista jobs start RODZAJ PRODUCENT --store ID --call JSON [--call JSON …]`.
  `GET /jobs/{job}/plan` returns the totals and the plan of each call; a refused call is
  named by `details.call`; `plan_job` must have the same calls in the same order (`409
  plan_mismatch`); a call whose check failed is skipped by the download (`not_planned`).
  The plan window starts one check and one download per row, and the top bar shows one
  entry per row. `SCHEMA_VERSION` 12 (the index is rebuilt), `PROTOCOL_VERSION` 10. A row
  of 32 stand-in lines plans in 0.66 s instead of 11.55 s.
- A job worker starts lighter: `archiwista.jobs` loads its names on first use and the
  preview runners import their modules when they run, so a worker imports 51 Archiwista
  modules instead of 83 (0.365 s instead of 0.530 s) ([ADR-044](decisions/0044-one-job-per-row.md), option C).
- The plan of a row of an availability report ("Pobierz…") right after the report asks GUGiK
  nothing: the adapter's `check` opens Archiwista's metadata cache with
  `refresh_ttl_seconds=PLAN_REFRESH_TTL_S` (one hour), and Kartograf `082cd9b0` (ADR-056)
  plans NMT, NMPT and LAZ hints from the index answers the report cached; a report older than
  the hour, the CZ part and every run still ask the source. Kartograf's recorded Kraków
  report: 288 requests for the checks of its 34 hints before, none after, the same positions.
  ([ADR-036](decisions/0036-the-plan-of-a-run.md) erratum 1)
- `GET /map/sheets` items carry `zone`: the PL-2000 zone (5-8) of the powiats the sheet lies
  over, `null` in PL-1992; the `geometry` of a PL-2000 sheet that a zone boundary cuts is its
  part inside its zone (a `Polygon` or `MultiPolygon`). The adapter's `sheet_grid` takes
  Kartograf's `find_sheet_outlines` (Kartograf pinned at `c93f1efc`), and `SheetGrid` holds
  the `zones` and the `extents` of the whole sheets; a view is sized by the extent of the
  sheet at its centre, not by its outline.
- The problems of a store, the problems of a file card and the pins of a project name the
  producer they belong to in their fix instructions, not the first producer of the store.
- **Breaking:** errors follow the Nogat error registry. Every problem of the HTTP API has
  the registry's `code` (`validation_error`, `not_found`, `conflict`, `forbidden`,
  `unauthorized`, `missing_dependency`, `store_unavailable`, `data_error`,
  `unsupported`, ...), its HTTP status and the members `type` (the registry page and
  `#<code>`), `title`, `detail` and `hint`,
  `instance`, `details` and `errors[]` with JSON Pointers. The old codes are
  `details.reason` (`session_required`, `csrf_rejected`, `preview_busy`,
  `area_too_large`, ...); the extra members moved into `details` (`job`, `source`,
  `problems`, `layers`, `kartograf`, `preview_reason`, `blocked_by`); the answers `422`
  and `413` are `400`, and `invalid_host` is `403`. The command line prints nothing on
  standard output for an error, ends standard error with the `archiwista-error/1`
  document and exits with the registry's code (2 invalid input, 3 not found, 4
  conflict, 8 store unavailable, 12 forbidden, ...) instead of `1`; a job that does not
  succeed exits `11` (failed) or `130` (cancelled or interrupted), `reindex` of several
  stores `10` when only some were scanned, and `archiwista doctor` `10` or `11` when
  checks fail. The interface sends `Accept-Language: pl` and reads the new members.
  The registry and the Nogat JSON schemas are vendored in `schemas/nogat/`;
  `scripts/generate_errors.py` generates `archiwista._errors`, which a contract test
  compares with the generator's output. [`docs/AGENT_API.md`](AGENT_API.md) is English and lists the
  codes. (ERR-1 to ERR-6, AGI-6.3, DEV-11.1)
- **Breaking:** the `error` of a job (`GET /jobs/{id}`, `GET /jobs`, the final `state`
  event of the SSE stream) has a code of the error registry, like a problem, and the
  members `detail`, `hint` and `details`. The old job code is `details.reason`
  (`worker_crashed`, `interrupted`, `offline_mode`, `snapshot_blocked`,
  `kartograf_error`, ...): `store_unavailable` stays, a missing or incompatible plugin
  and `own_reader_failed` are `missing_dependency`, `offline_mode`, `snapshot_blocked`,
  `inconsistent_copy` and `target_exists` are `conflict`, `<package>_error`,
  `checksum_mismatch` and `integrity_failed` are `data_error`, `path_outside_root` is
  `forbidden`, `worker_crashed` and `protocol_error` are `internal_error`,
  `interrupted` is `cancelled`; `not_found`, `unsupported` and `cancelled` are as they
  were. The cause of a blocked snapshot is `details.blocked_by`, the member `reason` is
  gone, and a job error of a missing plugin carries `details.source` and a `hint` as the
  problem of a request does. Jobs recorded by 0.2.0 are read with the new codes on
  every read and are not rewritten; the history needs no migration. The command
  line and the interface show the reason where they showed the code. (ERR-1)
- **Breaking:** the texts of errors and answers follow `Accept-Language` (before, `detail`
  and `hint` were Polish always, and `title` alone followed the header). `title`,
  `detail`, `hint`, the texts inside `details`, the `message` of `errors[]` that
  Archiwista's own checks make, and the texts of the answers (the `reason` of a preview,
  the `error` of a job) are English, and Polish when the header prefers Polish; another
  language, a malformed header and no header give English. Every JSON answer under
  `/api/v1`, every problem and every event stream has `Content-Language` and `Vary:
  Accept-Language`. The interface sends `Accept-Language: pl`, so its texts stay Polish.
  The `error` of a job keeps the key and values of its `detail` and `hint`, and renders
  them in the language of the request whenever it is read, in the final `state` event
  too. The command line prints text for a person (the help, the diagnostics, the line
  before an error document) in Polish, and its `--json` answers and the `message` and
  `hint` of the `archiwista-error/1` document in English; the log is English. What is
  written when it happens stays Polish: the `detail` of a store that is not available,
  and the `message` of the notices of a job (deviation AGI-6.4 of `CLAUDE.md`).
  (AGI-6.4, AGI-9.2)
- All documents are English ([`docs/CLA.md`](CLA.md), a legal text, excepted); the Polish
  interface labels stay in quotes with the English meaning beside them. The README follows
  the order of DOC-2.1 for an app, the progress note has the three sections of the
  standard, `docs/DEVELOPMENT_STANDARDS.md` is gone (the project rules are in `CLAUDE.md`),
  [ADR-030](decisions/0030-adopt-the-nogat-standard-2-1.md) is the first decision in
  `docs/decisions/` and `docs/IMGWTOOLS_REQUIREMENTS.md` is removed (Obserwator 3.0.0 meets
  it; [SPEC 12.7](SPEC.md#127-imgw--requirements-for-obserwator) keeps the identifiers). (DEV-2.1, DEV-1.3, DEV-17.4, ECO-005, DOC-2.1,
  DOC-3.1, DOC-6.1, DOC-8.2)
- **Breaking for developers:** the environment is managed by uv. `uv sync --locked`
  replaces the pip installation from `requirements.lock`, which is removed;
  `uv.lock` pins every package with SHA-256 sums at the versions of the 0.2.0
  lock. Development tools are the `dev` dependency group, and the extra `dev` is
  gone. (DEV-6.2, DEV-6.3, DEV-6.5)
- Kartograf is pinned by commit in `pyproject.toml` instead of being installed editable
  from a sibling checkout: `d11f6219`, the head of its branch `feature/data-output` (the
  data-output convention, ADR-054; the commit is on GitHub). The release pull request
  replaces the commit with the tag. The range of Kartograf versions the adapter reads is
  `SUPPORTED_VERSIONS` in `archiwista.adapter.kartograf`, `>=0.8.0.dev0,<0.9` while the
  commit is pinned, because PEP 440 sorts the development version `0.8.0.dev0` below
  `0.8.0`; the release pull request narrows it to `>=0.8.0,<0.9`. The install command in
  the repair texts is now the pin. (REL-5.3, REL-5.6)
- **Breaking:** the store root of Kartograf is `root` (the data-output convention, DEV §19,
  ECO-051). Archiwista reads the store with the pinned head, whose read API takes `root`
  and whose project manifest `kartograf-project.json` names the store of a project with
  the key `root`: a manifest written by an earlier Kartograf, with `output_dir`, is listed
  as an invalid project with Kartograf's message until Kartograf writes it again. The
  source states `kartograf-store/1` among the schemas it reads. (ECO-051)
- **Breaking:** a Kartograf directory needs its marker, `kartograf-store.json` (DEV-19.12,
  DEV-19.13; [ADR-031](decisions/0031-judge-the-store-marker-in-the-adapter.md)). A directory that has the layout of a store (a file below a known
  segment) and no marker is refused: the store is `unavailable`, a scan job fails with
  `store_unavailable`, reason `no_marker` and the hint `run once: kartograf store init
  --root <path>`, `PUT /settings` answers `400` with the same reason and hint at
  `stores[n].kartograf`, and `archiwista doctor` prints the command as the fix. Archiwista
  never writes the marker: run the command once for each store an earlier Kartograf wrote.
  It verifies the layout first and refuses a store with stray entries (`invalid_layout`, the
  list is in `details.problems`), which you move out. A marker of another schema, or one
  that is not JSON, is `unsupported_marker`; the root of an Obserwator store
  (`obserwator-store.json`)
  is `foreign_store`; a directory whose segments are none of Kartograf's, such as the
  parent of a store, is `not_a_store` and its message asks for the directory that holds
  `kartograf-store.json` instead of the `--output` directory. An empty directory and one
  with known segments and no file stay available: the first download of Kartograf into them
  writes the marker. The generated stores of the tests are marked through
  `kartograf.init_store`. (DEV-19.13)
- The texts for people call the Kartograf directory the store root, the directory that holds
  `kartograf-store.json` and the product directories (usually `data`), and no longer "its
  `--output` directory": the hint of the wizard (its example, `/mnt/nas/kartograf`, no longer
  ends in `/data`), the description of the `kartograf` setting in the OpenAPI document, the
  README, [USAGE](USAGE.md) and the [SPEC](SPEC.md). The SPEC also has the names of the data-output convention:
  the argument and manifest key `root`, `set_project_root`, the envelope `kartograf-result/1`
  of `run_command` (it has no `cancel` yet), and for Obserwator `OBSERWATOR_REFERENCE_DIR`, the
  statuses `new` and `unchanged` and the marker fields `tool`, `created_at` and
  `producer_version`. (ECO-051)
- The tests find the repository from the test file, never through the installed package,
  so they run against an installed wheel; the generated stores of the tests call the
  directory that holds `data/`, `projects/` and `other-data/` `base`. (REL-2.5)
- `develop` carries the development version `0.3.0.dev0`. (REL-1.1)
- **Breaking for developers:** the package moved from `archiwista/` to
  `src/archiwista/`; import paths and package data are unchanged, and `uv sync
  --locked` reinstalls the editable package. (ECO-011, DEV-5.1)
- Kartograf ships `py.typed`, so mypy checks the calls to it; the code and tests
  that its types rejected are corrected and the `ignore_missing_imports`
  override is gone.
- The interface tests that depend on the browser engine (the panel scrolled by the wheel,
  an upgraded interface reaching the next visit) run in Chromium and in Firefox; install
  both once with `uv run playwright install chromium firefox`.

### Fixed

- A project is readable by the group of its folder ([A-ADR-058](decisions/0058-project-files-take-the-folders-permissions.md); found by the scenario test).
  `umask 077`, which keeps the local data private, also made the project file,
  `obszary/*.geojson`, `eksport/` and its ZIPs `0600` files in `0700` directories whatever
  the service's `UMask`, so Hydrograf's bootstrap, another account of the folder's group,
  refused the project (`project_file_unreadable`) until someone ran `chmod -R g+rX` after
  every change. What Archiwista writes in a project's directory now gets the permissions
  of its folder: each file its read and write bits, each directory it makes all of them
  (`0640` and `2750` in a set-group-ID `2750` folder; `0600` and `0700` in a `0700` one),
  at every write, `os.replace` of the project file included. A desktop project folder made
  under umask `022` (`0755`) therefore holds `0644` files: keep it `0700` to keep the
  projects private. Files written before keep their mode until written again. The local
  data, the state export and the TLS key keep `0700`/`0600`.

- `archiwista serve` stopped by SIGTERM, as a service manager such as systemd stops it,
  stops as at Ctrl+C: it ends the scan scheduler, the jobs and the render processes,
  writes the lifecycle record `stop` and exits with status 0. Before, Uvicorn raised the
  signal again after its shutdown and the process ended at once, without `stop` (Nogat
  DEV-12.4) and with its running jobs left for the next start to mark interrupted.

- While a scan wrote the index for longer than its 10 s busy timeout, the planning of
  scheduled scans failed with `database is locked`, an error record in the application
  log and on standard error, minute after minute: it took the index's write lock to
  look for jobs whose supervisor was gone. It now reads them first and takes the lock
  only when such a job is there.

- „Aktywność” of the project card is read again with every change made on the card: a
  change in the same second as the project's last read („Usuń zestaw” at once after the
  card opened, say) left the old entries in the list until the card was opened again.

- „Kopiuj do Hydrologa” of the station card copies on a plain-HTTP address of the
  network too ([A-ADR-054](decisions/0054-nogat-gui-kit.md)): where the browser has no Clipboard API, or refuses it, the
  hand-off's text appears selected in a field under the buttons, with „Przeglądarka nie
  pozwoliła skopiować: tekst przekazania jest zaznaczony, naciśnij Ctrl+C.”; before, the
  button failed without a word.

- The map shows the stations of a station catalog downloaded without series (ČHMÚ's
  `store catalogs`, say): „Zbiór danych” of hydro or meteo stations labels the points,
  and a station without a series of it is drawn with „brak danych” instead of left out;
  `GET /map/stations` with `dataset` alone keeps it (with `variable`, `coverage` or
  `min_complete_years`, only the stations with its series, as before).

- The map no longer twitches when the pointer enters or leaves a station: the map's
  layer clips what overflows it (a tooltip near its edge could reach the scrolling view
  and bring a scrollbar that resized the map), and the tooltip has no backdrop blur over
  the WebGL canvas.

- A notice a producer repeats, e.g. Obserwator's licence text after every archive it
  publishes (79 times in one `store sync` of 26 years), is listed once in the download,
  job and plan views: each distinct notice (the same level, code and message) in the
  order of its first occurrence, as Obserwator's own CLI and API list them. The job's
  events (`GET /jobs/{job}/events`) and its log keep every notice.
- A version stored as a ZIP that holds exactly one raster GDAL reads (GUGiK's NMT of
  2020, `pl.gugik.nmt_xyz_5m`: one XYZ grid per sheet; also one ASC or GeoTIFF) had no
  preview, only the list of its members, and the Wachlarz and the Katalog called it
  "ZIP". The archive renderer now previews it as that raster, read through `/vsizip/`
  without unpacking (`archiwista.formats.open_raster(..., member=)`, the member's name
  checked first): thumbnails, map tiles, the fan's layers and the local COG, styled as
  an NMT ASC, with the CRS of the version's metadata for a grid without one; the
  renderer's cache version rises (`archive` 3), so archives are probed again. Its
  format is "XYZ (ZIP)" in the fan's and the Katalog's badges and in the preview's
  facts (`PreviewInfo.format`, new; `kind` is `raster`) once the archive was probed.
  A ZIP of several files or of no raster keeps the list of members
  (`archive_members_only`, now "ZIP archive of more files than one raster"); an XYZ of
  points that are no grid has no preview (`unsupported_format`).
- A raster whose rows run from the south (an XYZ grid sorted by rising Y, as GUGiK
  writes them) had its thumbnail upside down; it is drawn north up.
- On an iPhone held upright the bottom navigation ran past the right edge of the screen
  after signing in to a team server until the phone was turned sideways and back: iOS
  (WebKit, so Safari and Firefox alike) zoomed in on the 13 px sign-in fields and kept
  the zoom in the app, which opens in the same page. On a phone or a touch screen every
  field (sign-in, search, the panels' fields and lists) now has 16 px text, which iOS
  does not zoom in on; a computer's fields are unchanged and zooming by hand stays
  allowed.
- The plan window of a set with a line per sheet (Kartograf gives one when the grid of
  the area holds sheets without data, as at sea around the island of Wolin: about 116) sent
  every line's `POST /commands/parse` at once: over HTTP/2 (a team server behind a
  proxy) the server's limit of 100 requests at once (`LIMIT_CONCURRENCY`) answered most
  of them with a bare `503`, and the window said "Błąd żądania — Serwer odpowiedział
  kodem 503 bez opisu problemu." once per line and planned only the others. The window
  now reads four lines at a time whatever their number (`requestEach` of
  `web/src/api.js`; 130 lines: 131 requests in flight before, 5 now), a bare `503` says
  "Serwer chwilowo niedostępny" with "Spróbuj ponownie za chwilę" (reason
  `server_busy`), and a problem of several lines shows once with their number
  ("Dotyczy 65 z 130 poleceń.").
- A polygon area reached Kartograf as its bounding box, so the report's command lines carried
  `--bbox` and a plan or download selected sheets outside the polygon. Archiwista now writes the
  area as GeoJSON in WGS84 (RFC 7946, `<data-dir>/areas/<id>.geojson`, the same bytes as a
  project's area file) and passes it as Kartograf's geometry, which selects by its shape;
  command lines accept only such a file as a path, and pinned plan calls name the project's
  `obszary/<id>.geojson` (its area file, else a copy) ([A-ADR-035](decisions/0035-availability-at-the-source.md) erratum 2, [A-ADR-049](decisions/0049-projects-in-archiwista.md)
  erratum 3).
- The Katalog cut the text of its rows with an ellipsis: in "Produkt i wariant" a DTM's
  name ("Digital Terrain Model 1 m (ASC grid) · PL-1992 · EVRF2007") ended right after
  the variant, and long sheet codes, file names and version labels were cut as well. A
  row's text now wraps in its column and the row grows, at every width (the list still
  draws only the rows near the view: it measures the drawn rows).
- "Dodaj do projektu…" of "Stan lokalny" pinned the current versions whatever the
  filters said, so with "Wersje: wszystkie" and an older year ("Lata danych: 2019") it
  found none and "Przypnij" stayed disabled; and a year chosen on the map (the years on
  the map or the Wachlarz) changed only the picture, so the current versions were pinned
  while the map showed 2019. It now pins what the map shows: the chosen year's versions
  of its variant ("Warstwa mapy „…”: rok 2019 · …"), else the versions of the filters.
  The window names the choice and counts versions ("4 wersje"), in the Catalog too. For
  the year layer `POST /projects/{project}/groups` and `…/groups/{group}/pins` accept
  `from` `local_state` with `versions`; its selection in `archiwista-project.json` has
  no `query` (required for `catalog` only).
- Pinning versions of two producers of one store in one request (a local group, [A-ADR-049](decisions/0049-projects-in-archiwista.md)
  decision 1) wrote the first producer's directory as the second one's `stores[]` root,
  so the project's Obserwator pins showed `unknown` and a later Obserwator pin was
  refused with
  `409 unknown_store`. Each producer's entry now names its own directory of the store.
- A re-pin of a plan group dropped each pin whose file the run reported without a
  `version_path` (counted as `dropped`). Such a file is now pinned as its slot's current
  version after the rescan, as the pins of a download are; when the index has none the
  pin of that slot stays.
- `POST /projects/{project}/exports` (and `archiwista project-export --group`) answered
  `404 not_found` for a group named in another case; its group names are now compared
  case-folded, as everywhere else.
- A project file whose pin version or area path begins with a Windows drive (`C:/x`,
  `C:x`) was read as valid, so on Windows a job could read a file outside the store; such
  a file is now invalid (`invalid_project_file`, rule `version` or `area_path`), as an
  indexed path is.
- The store badge of an availability row ("pobrane", "pobrane 5/12") said "niepobrane"
  for sheets the store held: the report names a combination's campaigns by their survey
  work numbers (Kartograf's `nr_zglosz`), while the index compared them with the
  campaign id of a version's sidecar, the number of the downloaded file
  (`2022-05-10_83233`). A version now counts by its survey work (`survey_work_id` of
  the sidecar, already in the index, so no rebuild is needed). A LAZ tile's sidecar
  names no survey work, so a LAZ combination still shows "niepobrane" until Kartograf
  records it.
- Opening Archiwista from another site showed only "Żądanie wysłane z innej strony
  zostało odrzucone." (`403 csrf_rejected`): behind Cloudflare Access the redirect back
  after signing in at `<team>.cloudflareaccess.com`, and every link to Archiwista
  clicked in an e-mail web client or a chat, since a read was accepted only with
  `Sec-Fetch-Site` `same-origin` or `none`. A `GET` or `HEAD` from another site now
  passes when it is a top-level navigation (`Sec-Fetch-Mode: navigate` and
  `Sec-Fetch-Dest: document` or none) to a path outside `/api/` (the Fetch Metadata
  resource isolation policy); the interface it opens then reads `same-origin`. A frame,
  a subresource, every `/api/*` read (a file link included) and every state change from
  another site are still refused.
- On macOS every request on a kept-alive connection waited about 40 ms for the client's
  delayed acknowledgement: the server relied on asyncio to turn Nagle's algorithm off,
  which it does only on an accepted socket that reports `IPPROTO_TCP`, and one accepted
  on macOS reports `0`. Each connection now sets `TCP_NODELAY` itself, also under TLS in
  the server (team mode).
- After a server upgrade a browser could keep showing the previous interface (the map
  panel without its fourth step "U źródła", so the panel seemed not to scroll down to
  it): the page and the `/static/…` files had only `ETag` and `Last-Modified`, so the
  browser reused its ES modules by heuristic freshness without asking, for days and even
  after a forced reload (Ctrl+Shift+R), which asks again only for the modules of the
  page's start, not for those a view imports later. They now carry `Cache-Control:
  no-cache`: the browser revalidates each file before reuse, a view's modules included,
  and an unchanged one is answered `304`. API responses keep their caching. A browser
  that holds the files of a version before this fix keeps them until their heuristic
  freshness ends (up to a week in Firefox): clear its cached web content once (Firefox:
  Settings → Privacy & Security → Cookies and Site Data → Clear Data… → Cached Web
  Content; Chrome: Delete browsing data → Cached images and files).
- A browser without WebGL2 (such as headless Firefox) showed an empty map and an
  uncaught error: MapLibre throws while it creates the map, past the handler of a failed
  load. The map view and the comparison now say "Mapa nie działa w tej przeglądarce: …"
  with MapLibre's reason.
- A job refused in offline mode said that unit footprints need the network, whatever
  the job was (a check, a download, a project's job); it says that the job needs the
  network.
- The PL-2000 sheet grid ("Siatka godeł") of a view across a zone boundary drew two whole
  grids over each other: Kartograf took the zones as longitude strips and gave every zone's
  sheets over the whole view (19.3-19.7 E x 51.95-52.05 N at 1:2000: 228 + 228 sheets, 862
  pairs of sheets of different zones overlapping). A zone is now the area of its powiats
  (§ 22 of the regulation on the national spatial reference system, Dz.U. 2012 poz. 1247;
  Kartograf ADR-055), and each zone's sheets are drawn only inside it (the same view: 214
  zone-6 and 29 zone-7 sheets, none overlapping).
- A job worker that was interrupted ends itself `STOP_TIMEOUT_S` (30 s) after its first
  interrupt, with the stacks of its threads in the job log, wherever it waits (the
  watchdog of `faulthandler` runs in C). Before, only the supervisor's killer ended a
  worker that did not stop, so one whose supervisor was gone could stay for good: under
  `--cov` an interrupt that lands in coverage's tracer at the wrong moment leaves the
  tracer's lock held, and the worker waits for it in its exit handler.
- Processes that open a new index, state database, preview cache or unit cache of the
  Kartograf adapter at the same moment all open it (the server, the job workers, the
  build processes and the command line share them). SQLite refused the switch of
  `index.sqlite`, `state.sqlite`, `cache.sqlite` or `unit_bboxes.sqlite` to WAL with
  "database is locked" at once, without the busy timeout, in a process that read the
  file's header while another one wrote it, and that process ended at its start; now
  it tries again for up to the busy timeout.
- Archiwista declares `affine>=3,<4`. The previews transform with the `@` operator of
  affine 3; rasterio also admits affine 2, where `@` raises `TypeError`, so in an
  environment that resolved affine 2 every preview was unreadable (Hydrograf caps
  affine below 3, and the environment of the ecosystem's integration run held both).
  A resolver now refuses such an environment.
- The OpenAPI document keeps the `422` problems a route documents itself (`unsupported`
  and `calculation_error` of the preview routes, `unsupported` of `/commands`): only
  FastAPI's own `422` of invalid request data becomes the `400` the API answers.
- At 390 px the bottom navigation of an administrator (nine views since "Zadania" and
  "Dziennik" joined it) was 11 px wider than the screen, so the whole page scrolled
  sideways. The views now share the width equally, with 10 px labels, and a label that
  does not fit is shortened with "…" (in Chromium "Magazyn", "Ustawienia" and
  "Dziennik"); its link keeps the whole name for screen readers.
- On a computer's window shorter than the navigation rail (an administrator's nine
  views need about 490 px below the top bar), the lower views ("Ustawienia", "Konta",
  "Grupy", "Dziennik") lay below the window: the rail had no scrolling of its own, so
  only the whole page could scroll, top bar and view included. The rail now scrolls
  by itself (wheel, touch, `Tab`), without a scrollbar that would narrow its items;
  the page stays in place.
- `Esc` pressed right after opening a station card, file card or own-data card (before
  the card had appeared, e.g. on a busy computer) was lost: the card then opened and its
  address stayed. `Esc` now closes the top card of the address as it is when the key
  comes.
- The English refusal for a missing "write to store" permission quoted the Polish name
  of the permission ("zapis do magazynu"); it now names it in English like the other
  refusals.
- On macOS no file preview, preview build or own-data reading worked: every process
  reading untrusted files was started with an address-space limit (`RLIMIT_AS`), which
  macOS refuses for any value, so the process failed before it ran. The memory limit
  is now set on Linux only; on macOS such a process keeps the inherited limit until the
  macOS port (v1.0, DEV-7.7).
- A render or build process that could not be started (as on macOS before the fix
  above) made a preview request answer `500 internal_error` and a `preview` or
  `preview_warm` job end as `internal_error`. Both now end with `503
  missing_dependency`, reason `renderer_not_started`, with a hint that the cause is in
  the server's log; nothing is remembered about the file, so it previews once a process
  starts. The own-data reader that could not be started for that reason ends with
  `own_reader_failed`, like one that cannot be run at all.
- A render process that crashed without answering (killed by a signal other than the
  system's out-of-memory kill, or ended with an exit status) left its file kept in the
  preview cache as `unreadable` ("The file cannot be read"), so the file never showed
  again, even after the cause was gone, until `previews/` was deleted. A crash is no
  longer the file's verdict: that request answers `unreadable` with the process's
  signal or exit status in `detail`, nothing is kept or remembered, and the next request
  renders the file again. `POST …/preview` (and `archiwista preview REF --build`) now
  reads again a file whose cached answer is `unreadable` or `unsupported_format`, or
  whose probe failed in the last 10 minutes, and replaces the verdict; in the preview
  pane "Sprawdź ponownie" (check again) of a file that cannot be read does that.

### Security

- `opentelemetry-api` 1.45.2 in `uv.lock` (CVE-2026-126360 in 1.45.1).
- Security refusals now reach the action log (review of v0.4): `request.refused` records
  Host, CSRF, TLS, proxy, session and temporary-password request-rule refusals,
  and paths outside their allowed root. Rejected tokens and missing or refused
  proxy identities record `session.login_failed`. Entries are limited to one
  per actor/client, action and reason per minute; credentials and raw request
  paths, query strings and headers are not stored.
- A project's data folder that lies inside the project's directory (the default
  `dane/` and every folder its owner sets) is checked again at every scan and before
  a snapshot: when a symbolic link now leads it out of the project, nothing in it is
  read and the folder is `invalid` (problem `own_folder_invalid`, its files leave the
  index). Before, a scan followed such a link anywhere the server could read. `PUT
  /projects/{project}/data-dir` saves the folder as its real path, so a link it was
  given through cannot move it later; only an administrator's folder elsewhere lies
  outside the project. ([A-ADR-029](DECISIONS.md#adr-029-store-write-role-and-project-sharing) erratum 2)
- The previews of an own file and of its snapshots are read only from a data folder
  that the rules of its scan let be read now, as its download is: before, a data folder
  replaced by a symbolic link out of its project after its scan was read through the
  link until the next scan, by its description, thumbnail, tiles, features, members
  and build (`ObjectResolver` checks the folder for every use, the preview cache's
  answers too). Such a file is `409 own_folder_invalid` on every preview route, its
  card has no preview and its layers are `unavailable`; the `preview` and
  `preview_warm` jobs, which check the folder again when they reach the file, fail it
  alone with the code `own_folder_invalid`. A missing folder is `missing_file`, an
  unreadable one `unreadable`, and a project whose data folder is another one than its
  scan read `own_file_changed`.
- A downloaded file is the file that was checked: the answer opens it once, at its
  real path inside its store or data folder and without following a symbolic link
  anywhere on that path, and sends that open file (`HEAD` its size). Before, the
  answer opened the file again by its path after the check, so a file replaced by a
  link right after the check was sent from wherever the link led, e.g. the server's
  state database (review of v0.4). A link put in place since is `403
  path_outside_root`. The render processes of previews check every file of a
  preview the same way before and after each operation: a link put in place since
  is `missing_file`, and nothing is rendered from where it leads.
- Sign-ins sent at once wait like sign-ins one after another: an attempt is admitted
  under the lock of the counts before its password is verified, and one that could
  not start if the attempts under way all failed is `429 login_blocked` with
  `Retry-After: 1`. Before, the wait was checked before the verification and counted
  after it, so 20 or 40 wrong passwords sent together were all verified (review of
  v0.4); now at most five are before the first wait, then one at a time. The
  same holds for the current password of `PUT /session/password`.
- A temporary password cannot become the password that stays: `PUT
  /session/password` refuses a new password equal to the current one, ignoring case
  (`400 password_policy`, `details.rule` `same_as_current`, shown at the new password's
  field), before any hash. Before, a person signed in with a temporary password could
  "change" it to the same value and keep it, though the administrator who issued it
  still knew it (review of v0.4; ASVS 6.4.1).
- A team server opens no session from a one-time token of the computer's owner
  (`local`): a startup token left from a run in local mode, or an agent's token
  `archiwista token` issued without `--user`, is `401 session_required`. Before, such
  a token opened a session with the owner's roles, administrator included, though a
  team has no local owner (review of v0.4; [ADR-046](decisions/0046-team-sign-in-sessions-and-tls.md) decision 3).
- Every file download that sends the file's first byte is logged (`file.download`):
  the answer decides it as it decides what to send, so a `Range` from byte 0 however
  written (`bytes=00-`, `bytes=1-,0-0`, `bytes=-SIZE`), an `If-Range` that no longer
  matches and more than 100 ranges, which send the whole file, are logged too.
  Before, only a `Range` written `bytes=0-…` counted, so the others streamed the whole
  file unlogged (review of v0.4; [ADR-047](decisions/0047-team-shared-work.md) decision 5).
- A sign-in with a password whose hash has other parameters than the server's (e.g.
  weaker ones from an earlier argon2-cffi) replaces that hash by one of the current
  parameters; only the hash changes: the password stays temporary with its end, no
  session ends, and a password set meanwhile is not overwritten. Before, the hash was
  kept, though [ADR-046](decisions/0046-team-sign-in-sessions-and-tls.md) decision 4 and [SPEC 10.2](SPEC.md#102-team-mode-and-permissions-model-from-v01-login-from-v04-extensions-from-v11-and-v12) promise the replacement (review of
  v0.4).
- In team mode the last administrator who can sign in (enabled, with a password that
  has not expired, or any enabled one when the proxy names people) cannot be
  disabled, removed or lose the role (`409 last_admin`). Before, any other enabled
  administrator counted, one without a password too, so the only one who could sign
  in could be disabled and nobody could administer the team from the network until
  the next start refused with `team_no_admin` (review of v0.4; [ADR-046](decisions/0046-team-sign-in-sessions-and-tls.md) erratum 2).
- TLS in the server sets its own floor: TLS 1.2 or newer, and in TLS 1.2 only ciphers
  with ECDHE and AEAD (`security.tls_context`, given to Uvicorn through
  `ssl_context_factory`; the start's check of the files loads the same context).
  Before, the versions and ciphers were the defaults of Python and Uvicorn: TLS 1.2
  accepted CBC ciphers, and an older Uvicorn within the allowed range widened them to
  every TLS 1.0 cipher (review of v0.4; ASVS 12.1.1). Uvicorn's lower bound is
  now 0.54.
- An answer that goes on after its request ends with its session: a job's event
  stream (`GET /jobs/{job}/events`) about a second after the session ended (a
  sign-out, its expiry, the person, an administrator or a password change ending it,
  a revocation of agent sessions) or its account was disabled or removed, and a file
  download (`…/file`) by closing the connection before the file's end. Before, both
  went on to their end (review of v0.4; ASVS 7.4.1, 7.4.2). An event stream also
  ends once its session no longer sees the job.
- A team server makes the stand-in hash of an unknown account as it starts, so the
  first sign-in with a name that has no password costs one verification, as every
  other failed sign-in does. Before, that first sign-in after each start also made
  the hash, so its time told that the name had no password (review of v0.4;
  [ADR-046](decisions/0046-team-sign-in-sessions-and-tls.md) decision 5).

## [0.2.0] - 2026-10-20

Release "Previews".

Known limitations:

- 30 frames per second or more on the map with 5,000 footprints stays
  unverified without a hardware GPU on the reference computer.
- IMGW data is not yet available in Archiwista (planned for v0.5).
- Georeferencing of a rotated JPEG with a world file and differences between
  objects of two snapshots are not part of v0.2.

### Added

- Previews of rasters, vectors, point clouds and ZIP archives; for unsupported
  files the reason and what to do. Thumbnails, tiles and simplified objects
  are built in isolated processes, and the content-addressed cache with an LRU
  limit is kept locally.
- "Fan" (Wachlarz) and "Timeline" (Oś czasu) of local years and campaigns, the
  preview of a whole year from sheets, metadata comparison and the curtain of
  two layers (also cross-fade and side by side).
- Own project data: folder index, files and layers on the map, detection of
  changes since a snapshot, a plan and atomic snapshots of whole files in
  `.wersje/`. Writing a snapshot needs `project.write`; the producer's store
  stays read-only. Jobs that contain project data are visible only to people
  who can access the project.
- API for previews, comparison, layers, own data, plans and snapshots; CLI
  commands `preview`, `compare`, `layers`, `files`, `file`, `snapshot` and
  `own-scan`; the `project` filter in the catalog and in jobs.

### Changed

- WGS84 footprints are polygons instead of rectangular envelopes; map queries
  limit the cost of returning footprints. The index `SCHEMA_VERSION` is 6,
  which **rebuilds the index and runs a full scan on the first start** after
  the update (also on a share that can be disconnected); the permissions
  database stays.
- The default basemap is OpenFreeMap vector tiles in a grey style with Polish
  names of places and waters (exonyms too: Praga, Drezno, Lwów). The second
  option is the GUGiK OSM BaseMap (Poland only); BKG is removed. Old
  configurations keep their own `[[basemaps]]`; to get the new basemaps,
  remove those entries from `config.toml`.
- Test data has footprints inside Poland and Czechia (`34c42ce`).

### Fixed

- Faster map footprints (`5610065`). Security and reliability review
  (`d2d3402`, `f445633`, `48ff701`, `f582d86`, `cde1349`, `ec83b7c`,
  `416dd4f`): isolation of reading and rendering, checks of paths,
  permissions and file changes, consistency of snapshots, limits of the scan
  and error messages that do not reveal other people's data. The state of a
  preview build does not reveal the job of an invisible project; the limits of
  the own-data scan do not mark unvisited files as missing.

## [0.1.0] - 2026-10-19

Release "Browser": the first release, a local browser of the Kartograf store,
read-only. It needs Kartograf 0.8.0 with the public store read API (KA-1 to
KA-6, [`docs/SPEC.md` 12.1](SPEC.md#121-ka--store-reading)), at that time from the branch
`feat/archiwista-store-api` of the Kartograf repository (installation:
`README.md`).

Known limitations:

- Local mode only: one person on `127.0.0.1`, no sign-in (team: v0.4).
- No downloads, previews, comparisons, availability checks at the source and
  project changes; they come in v0.2 and v0.3.
- The Kartograf store read API is not yet in a tagged Kartograf release: it
  needs the branch `feat/archiwista-store-api`.
- The smoothness of a map with 5,000 footprints (30 frames per second or more,
  a v0.2 criterion) is not measured on a computer with a GPU; without a GPU
  (software WebGL) it is 8 to 9 frames per second.
- Checked on Linux (Debian 13, Python 3.13); Windows and installation with
  `pipx` or `uv tool` come in v1.0.

### Added

- **Server and first run.** `archiwista serve` on `127.0.0.1` (port 8090 by
  default) prints and opens a one-time session address; the first-run wizard
  asks for Kartograf stores, project folders and offline mode; the "Settings"
  view has the same form.
- **Local index** (SQLite, rebuildable): full and incremental scan of the
  store, refresh of the slots of the selected area, scheduled scans (local
  disk every 5 minutes, share every 15 minutes) and a full control scan every
  24 hours (`full_scan_interval_h`). On a network share the scan reads parts
  of segments in `scan_threads` threads, and the incremental scan does not
  list known version folders. A disconnected share does not clear the index:
  results are marked "from the index of <time>", and the status bar says so.
- **Map:** file footprints and a density grid (more than 5,000 footprints in
  view), an area as a rectangle, polygon, map view, sheet code (typed or
  clicked in the PL-1992 and PL-2000 sheet grids) or a file (GeoJSON,
  GeoPackage, ZIP with a Shapefile); product choice and filters; the local
  state of an area ("83% of the area local") computed in the flat national
  coordinate systems (EPSG:2180, EPSG:5514); the default grey basemap is BKG
  TopPlusOpen.
- **Catalog:** search by sheet code, TERYT, KU, file name, version label,
  request number and the beginning of a SHA-256 (`Ctrl+K` or `/` from every
  view); filters kept in the page address; cursor pagination; location groups
  with counters and a group "without location"; entries of every registered
  source plugin next to the Kartograf entries.
- **File card:** a timeline of all versions with the current one and the full
  sheet (`full_sheet/`), data year told apart from download date, metadata in
  plain words next to the technical values, the licence with copying of the
  attribution, version paths and the standard path to copy (also under other
  drive letters), pins in projects, files of the same producer request, the
  raw sidecar and confirmation of the current version by content.
- **Projects** (preview): `kartograf-project.json` manifests from project
  folders, tasks with the producer's commands, pinned and missing versions,
  the current state from the producer (without network).
- **Store:** state and data source, last scan and last full scan, the
  buttons "Refresh", "Full scan" and "Complete unit footprints", usage by
  product (each version counted once), a report of non-current and unpinned
  versions (nothing is deleted), problems with a repair description, projects
  that use the store.
- **Background jobs** in separate worker processes: scan, unit footprints
  (TERYT, KU: from the network), confirmation of the current version;
  progress through SSE with resuming after `Last-Event-ID`; for a busy store
  `409 conflict` with the running job.
- **HTTP API `/api/v1`:** state (`/health`, `/sources`, `/stores`), catalog
  (`/slots`, `/products`), slot and version cards with the sidecar, request
  files (`/requests/{parent_request}`), map (`/map/footprints`,
  `/map/sheets`), areas and local coverage (`/areas`, `/local-coverage`),
  projects, settings, jobs; RFC 9457 errors with a stable `code` and a Polish
  `detail`; an OpenAPI document with examples and the local `/api/docs`.
- **Command line:** `doctor`, `status`, `sources`, `search`, `entry`,
  `version`, `projects`, `project` with `--json` in the schema of the API
  response, `reindex`, `token` for an agent session.
- **Permissions** ([A-ADR-029](DECISIONS.md#adr-029-store-write-role-and-project-sharing)): a local state database (accounts, groups,
  shares, change log), the roles `admin` and `store_writer`, the project
  visibility `public` / `users` / `group` / `private` in the services, the API
  and the CLI; the commands `users`, `groups`, `share`, `state export` /
  `state import` and their HTTP routes.
- **Source plugins** ([A-ADR-024](DECISIONS.md#adr-024-data-sources-as-plugins-kartograf-required-imgwtools-optional)): adapters from the `archiwista.sources` entry
  points, the Kartograf adapter, source states; a missing or incompatible
  producer version is `503 source_unavailable` / `source_incompatible` with a
  repair description, not a server failure.
- Documentation: [`docs/USAGE.md`](USAGE.md) (views) and [`docs/AGENT_API.md`](AGENT_API.md) (scripts and AI
  agents).
- Performance: the targets of [SPEC 4.5](SPEC.md#45-performance) are met on a synthetic store of 50,000
  slots through a real `archiwista serve` (SSD: measured on the release code;
  SMB 3: the third measurement run). First full scan 48.3 s on SSD and 225.6 s on the share;
  incremental scan 12.4 s and 74.7 s; view refresh (p95) 408 ms and 1.83 s;
  list, search and card at most 143 ms (p95, threshold 200 ms), footprints
  198 ms (threshold 300 ms); peak server RSS 168 to 179 MiB with a 256 MB
  index.

### Security

- The server refuses to start outside `127.0.0.1`, accepts only the `Host`
  header `127.0.0.1:<port>` or `localhost:<port>` and has no CORS.
- A one-time token in the address fragment (start 10 minutes, agent 5
  minutes; only its SHA-256 in the index); the browser gets the address
  through a private `0600` file, not through the command line.
- The session is an `HttpOnly`, `SameSite=Strict` cookie and a CSRF token in
  the `X-Archiwista-CSRF` header in every `/api` request, reads included;
  rules for `Origin` and `Sec-Fetch-Site`; `DELETE /api/v1/session` ends the
  session.
- Roles and groups are read on every request: taking a role away works at
  once, and a disabled or deleted account ends its sessions; an agent session
  lasts 12 hours at most, and `archiwista token --revoke-all` ends all of them.
- Request body limits (4 KiB token exchange, 1 MiB others, 50 MB area file);
  area files are read in a process with a time limit and without fetching
  coordinate systems from the network.
- Files are opened only under paths from the index in the store roots; a
  project manifest that points outside the project folders is not read.
- CSP computed from the settings, `Referrer-Policy: no-referrer`,
  `X-Content-Type-Options: nosniff`; the interface libraries ship with the
  package (no CDN) with SHA-256 sums checked in tests; `requirements.lock`
  with SHA-256 sums.
- Private local data: a `0700` folder and `umask 077`; `archiwista doctor`
  warns about access by other accounts.

# User guide: Archiwista 0.16.1

Archiwista shows a Kartograf store, and the files and stations of an Obserwator
store, on a map, in a catalog and in file cards, with previews, the Fan, the
Timeline and comparison; projects have a folder of own data and snapshots. It
acts through the producer: it asks the source what it has for an area, plans and
runs a download into a configured store and creates and changes projects, all as
background jobs where they take time, and it prepares the first look at current
versions ahead. Archiwista writes no file
of a store itself: the producer writes it, and only for a person with the
permission "zapis do magazynu"; snapshots are made only on the command of an
authorised person, in the project folder. The interface text is Polish; the
Polish label of a control is given in quotes where this guide first names it.
Installation: [`README.md`](../README.md); running, upgrading and the command line: "Install
and run" and "Capabilities" below; scripts and agents: [`AGENT_API.md`](AGENT_API.md).

## When to use

- Find out what a store holds: search by sheet code, unit (TERYT, KU), product, years, campaign or area, on a map or in a catalog.
- Check what is on the disk and how fresh it is: file cards with the sidecar metadata, the state of each store, a local index that is rebuilt on demand.
- Download what is missing through Kartograf and Obserwator: ask the source what it has for an area and confirm the producer's plan, or let the server download at set times („Zadania” → „Harmonogram”); the producer writes the files into the store.
- Look at a file and compare its versions without opening a GIS: previews of rasters, vectors, point clouds and archives, the "Fan" (Wachlarz) of years of one place, the "Timeline" (Oś czasu) and a before/after "curtain".
- Keep the data of a project: the versions it pins in sets, checked at the source and downloaded again when missing, and its own files with their snapshots beside them; scripts or AI agents read it through the same API.

## When not to use

| Need | Use instead |
|---|---|
| GIS analysis, processing or editing data | QGIS; Archiwista is not an editor |
| Building Obserwator's series, station catalogs and analyses from its archives | [Obserwator](https://github.com/Daldek/Obserwator) (`store catalog`, `series build`, `analyses build`); Archiwista only reads its data root |
| Hydrological calculations, statistics of series | [Hydrolog](https://github.com/Daldek/Hydrolog) and [Statystyk](https://github.com/Daldek/Statystyk) |
| Current IMGW or ČHMÚ data (states, warnings) | the services of the institutes; Archiwista shows archives and series from the store |
| Deleting versions from a store | no producer command deletes them; Archiwista lists the candidates („Niebieżące i nieprzypięte”, "Store" below) and deletes nothing |

## Install and run

[`README.md`](../README.md), "Installation", gives the steps from a clean computer; run them
as the user who will run Archiwista.

Requirements: Linux (checked on Debian 13), Git (`sudo apt install git` on Debian) and
[uv](https://docs.astral.sh/uv/), which takes Python 3.12 or newer from the system or
downloads it; no other system package is needed. For the 0.16.1 release,
`uv sync --locked --all-extras` installs Kartograf `v0.19.0` (`>=0.19.0,<0.20`)
and Obserwator `v3.19.0` (`>=3.19.0,<4`). Obserwator is included by the optional
extra `obserwator`; without it, Archiwista still reads Kartograf stores.

`archiwista doctor` checks the settings file, `nogat.toml` (below), the producer plugins
(version and schemas, for Kartograf `kartograf-meta/1` and `kartograf-store/1`) and their
default roots, the default store (or why there is none), every store and project directory,
the schedule, Archiwista's own folders (write access, access of other accounts, SQLite on an
SMB share, files waiting for the move of 0.9.0, the newest copy of the state database), team
mode (`[team]`) and the free port, and names where the data folder, the state folder, the
caches, the copies of the state database, the language of the command line and the GUIs of the
menu „Aplikacje” come from. Each
line is one check, and every problem has a line telling how to fix it, for example the
command that installs a missing package; before the first start, the missing settings file
and store are only warnings.

In local mode the server listens on `127.0.0.1` only (port 8090 by default; `--port N`
changes it for one run and `--port 0` picks a free one). It opens a one-time address
`http://127.0.0.1:8090/#token=…` (valid for 10 minutes, works once) in the browser and, on a
terminal, prints it; `--no-browser` only prints it. Started without a terminal (by a service
manager such as systemd, whose journal keeps standard output) it prints nothing:
`archiwista token create` issues an address. On the first run without a default store ("Start"
below) a wizard asks for the Kartograf store root (the directory that holds
`kartograf-store.json` and the product directories, usually called `data/`) and, with the
Obserwator plugin installed, Obserwator's raw root and data root ([A-ADR-056](decisions/0056-obserwator-raw-and-data-roots.md)), optionally the
project directories, the offline mode with the base maps the map offers and the limit of the
preview cache; after saving, the server indexes the store in the background and a bar above
the views shows the progress. `Ctrl+C` stops the server ("Stopping the server" below). A browser session ends after 24
hours without use and with the server; `archiwista token create` issues the one-time address of an
agent's session (valid for 5 minutes). The views are described below; "Instrukcja" in the
top bar opens a short guide in Polish with pictures, `/guide` of the running server (the old
`/instrukcja` leads there), which needs no session.

The first start after an update that changes the schema of the local index
(`SCHEMA_VERSION = 1`; 0.2.0 has 6, so the first start of 0.3.0 rebuilds it) runs a full
scan: with a disconnected store, wait with the update or connect the store before the scan.
An addition within version 1 (0.4.0's, 0.7.0's, 0.14.0's) is made in place on the first start and
keeps everything the index holds. After the update to 0.14.0 the next scan of each store reads all
its files once, so it takes as long as a full scan.

**Upgrading to 0.16.1.** Install the release with `uv sync --locked --all-extras`; nothing else changes after
0.16.0. From 0.15.0 or older read the next paragraphs first.

**Upgrading to 0.16.0.** Install the release with `uv sync --locked --all-extras`, which brings
Kartograf 0.19.0 and Obserwator 3.19.0; older ones are reported incompatible. A project with a set above
10,000 versions can no longer be read by 0.15.0 or older. From 0.14.0 or older read the next paragraphs first.

**Upgrading to 0.15.0.** Install the release with `uv sync --locked --all-extras`, which brings
Kartograf 0.18.0 and Obserwator 3.16.0; older ones are reported incompatible. A script that reads `code`, `lon`
or `lat` of a station reads `station_code`, `longitude` and `latitude` instead. Projects and schedules need no
change. From 0.13.0 or older read the next paragraphs first.

**Upgrading to 0.14.0.** Install the release with `uv sync --locked --all-extras`, which brings
Kartograf 0.17.0 and Obserwator 3.15.0; older ones are reported incompatible. Scripts that still call
`archiwista` by the names from before 0.12.0 stop: they are refused as unknown. The first scan reads every file
once. From 0.12.0 or older read the next paragraphs first.

**Upgrading to 0.13.0.** Install the release with `uv sync --locked --all-extras`, which brings
Kartograf 0.16.3. The map opens empty: choose what it shows. If you downloaded on Windows, look
once for files that lost their last byte; [CHANGELOG.md](CHANGELOG.md) says how. From 0.11.1 or
older read the next paragraph first.

**Upgrading to 0.12.0.** Install the release with `uv sync --locked --all-extras`, which brings
Kartograf 0.16.0 and Obserwator 3.14.0; older ones are reported incompatible. The commands of
`archiwista` have new names; the old ones work until 0.14.0 and warn
([CHANGELOG.md](CHANGELOG.md)).

**Upgrading to 0.11.1.** Install the release with `uv sync --locked --all-extras`. Sheets of the
Polish orthophoto downloaded before may be of an older flight, and an area in PL-2000 sheets may lack
some: [CHANGELOG.md](CHANGELOG.md) names what to check. From 0.10.0 or older read the next
paragraph first.

**Upgrading to 0.11.0.** Run `archiwista state backup` first: the first start brings
`state.sqlite` to schema 2 and gives every project file an `id`. Then install the release with
`uv sync --locked --all-extras`, which brings Kartograf 0.15.0 and Obserwator 3.13.0; older ones
are reported incompatible. A script that reads feedback reports or map tiles takes their new
addresses under `/api/` ([CHANGELOG.md](CHANGELOG.md)).

**Upgrading to 0.10.0.** Install the release with `uv sync --locked --all-extras`.
It installs Kartograf 0.14.0 and Obserwator 3.12.0. An older installation that still
puts the index and caches beside the data should follow "Updating to 0.9.0" below.

**Upgrading to 0.8.0: the download schedule and one place for paths.** „Zadania” has the tab
„Harmonogram”, the downloads the server starts by itself, kept as the tables `[[schedule]]`
of `config.toml` ([A-ADR-065](decisions/0065-download-schedule.md)); Obserwator 3.10.0 leaves the downloads of its night, evening
and weekly timers to such entries. The project directory `<data_dir>/projects` and, without
`[[stores]]`, a default store come from `nogat.toml`, and a project's store may name no
`root` ([A-ADR-066](decisions/0066-default-store-and-projects-from-nogat-toml.md)). `uv sync --locked --all-extras` installs Kartograf `v0.12.0` and
Obserwator `v3.10.0`. Steps: "Updating to 0.8.0" below.

**Upgrading to 0.7.0: unit outlines and Kartograf 0.11.** A file of one administrative unit,
such as a BDOT10k GeoPackage of a county, is drawn as its unit's boundary instead of a
rectangle, and the map opens on the whole extent of the data, also from an old bookmark
holding nothing but a position, with the button „Pokaż cały zasięg danych” above the zoom
buttons ([A-ADR-064](decisions/0064-map-extent-and-unit-outlines.md)). Kartograf 0.11 is required: `uv sync --locked --all-extras` installs
`v0.11.0`, and a Kartograf 0.10 is reported incompatible. The first start marks the
footprints taken from a file's header or its unit's envelope; the next full scan (daily by
default, „Pełny skan” or `archiwista index build`) gives them their units' boundaries from the
store's PRG or RUIAN package, and „Uzupełnij obrysy jednostek” fetches the rest. Steps:
"Updating to 0.7.0" below.

**Upgrading to 0.5.0: Nogat's shared base maps.** The map's base maps are the entries of
Nogat's catalogue ([A-ADR-061](decisions/0061-nogat-shared-base-maps.md)): „OpenFreeMap szary”, „OSM GUGiK szary (tylko Polska)” and,
new, „Ortofotomapa GUGiK”, chosen in the legend's „Podkłady kartograficzne”; a deployment's
own base maps are `[[basemap_extra]]` tables with an `id` and a required `attribution`, and
`basemap_mirrors` serves an entry from the deployment's copy. A `config.toml` that holds
`basemaps` as tables is read translated, `archiwista doctor` names it, and the next save of
the settings writes `basemaps` as ids; scripts send `basemaps` and the preference `basemap`
as ids. Steps: "Updating to 0.5.0" below; changes:
[CHANGELOG.md](https://github.com/Daldek/Archiwista/blob/main/docs/CHANGELOG.md).

**Upgrading to 0.4.0 with Obserwator 3.2.0.** Obserwator 3.2 is required (an Obserwator 3.1
beside Archiwista is reported incompatible), and the first start completes the index in
place. A version shows its tier („telemetria: dane operacyjne, niezweryfikowane”, „dane
operacyjne, niezweryfikowane”) and its publication state („publiczne”, „prywatne”); ČHMÚ's
groundwater stations appear, and weekly and hourly series with their coverage but without a
chart. Deploy it on a shared store before Obserwator 3.2.0 writes captures or hourly series
there; for a store Obserwator 3.2.0 wrote to first, run `archiwista index build --store <store>`
once. Steps: "Updating to 0.4.0" below; changes:
[CHANGELOG.md](https://github.com/Daldek/Archiwista/blob/main/docs/CHANGELOG.md).

**Upgrading to 0.3.3 with Obserwator 3.1.0.** The providers' identifiers are their national
acronyms without diacritics or legal suffix (Nogat ECO-082): IMGW-PIB's provider is `IMGW`
(in `provider`, `--provider`/`?provider=` and a station's reference `<store>/IMGW/<code>`;
its keys `pl.imgw.*` are unchanged, its directories are `series/versions/imgw_*` and
`stations/versions/imgw_stations`, and the interface and the command line's text still name
it „IMGW-PIB”); for ČHMÚ the provider `CHMU`, the dataset keys `cz.chmu.*` and the store
directories `series/versions/chmu_*`, `stations/versions/chmu_stations`,
`analyses/versions/cz.chmu`; a station's `location_source` is the key of the dataset its
position came from (`pl.imgw.hydro_now`, `cz.chmu.meteo_stations`…, or `static`, `user`).
Archiwista reads only the new names and translates nothing, so a data root built by
Obserwator 3.0 shows no stations or series. The raw root stays as it is (Obserwator 3.1.0
reads its archives' older sidecars under the new names). After
`uv sync --locked --all-extras`: build a new data root `<new-data-root>` from the raw root
`<raw-root>` with Obserwator 3.1.0 (its CHANGELOG, 3.1.0):
`obserwator series build --root <new-data-root> --raw-root <raw-root> --dataset <key>` for
each dataset of the series,
`obserwator store catalog --root <new-data-root> --raw-root <raw-root> --provider IMGW` and
`--provider CHMU`, then `obserwator analyses build --root <new-data-root>`; set it as the
store's `obserwator_data` („Katalog danych Obserwatora” in „Ustawienia”, or `obserwator_data`
of the store's `[[stores]]` in `config.toml` while the server is stopped); then rebuild the
index from it with `archiwista index build --store <store>`. A project's pins of IMGW-PIB and
ČHMÚ series and station catalog versions of the old data root are pinned again from the new
one (its archive pins stay valid).

## Start

1. `archiwista serve` opens the browser at a one-time address with a token
   (valid for 10 minutes). If the browser does not open, copy the address from
   the terminal; started without one (by a service manager) the server prints
   nothing, and `archiwista token create` issues an address.
2. Without any store, the wizard "Pierwsze uruchomienie" (first run) opens. With the
   default store of `nogat.toml` (below) Archiwista opens as usual, and the same steps are
   its settings ("Ustawienia"). The wizard has four steps:
   - **Stores** ("Magazyny"): a name for people, a short identifier (used in
     addresses and in the API), the full path of the Kartograf store root (the
     directory that holds `kartograf-store.json` and the product directories,
     usually called `data/`) and the kind: local disk or network share (detected
     by default). A store needs the Kartograf store root, a directory of Obserwator
     or both. Obserwator keeps its store in two directories (its ADR-017): the raw root
     (the directory with `obserwator-store.json`, field „Katalog surowy Obserwatora”),
     into which Archiwista downloads the archives, and the data root (the directory with
     `obserwator-data.json`, field „Katalog danych Obserwatora”) with the series, station
     catalogs and analyses Obserwator builds from them, which Archiwista only reads (see
     "Obserwator's raw root and data root" below). The Obserwator fields are offered while
     the Obserwator source is installed (`uv sync --locked --all-extras`) or the
     store already has such a directory; a directory inside another store, or a root of
     the other kind, is refused. A store written by an earlier
     version of its producer has no marker: the wizard then shows the command to
     run once, `kartograf store init --root <path>`, `obserwator store init --root
     <path>` or `obserwator store init --kind data --root <path>`. There can be several
     stores.
     Without `[[stores]]` in `config.toml`, Archiwista takes a default store, `nogat`
     („Magazyn domyślny”), made of the directories Kartograf and Obserwator themselves use
     when a call names no store, each that exists and holds the marker of its kind ([ADR-066](decisions/0066-default-store-and-projects-from-nogat-toml.md)):
     `KARTOGRAF_ROOT`, `[kartograf] root` of `nogat.toml`, else `<data_dir>/kartograf`;
     Obserwator's raw root `OBSERWATOR_RAW_ROOT`, `[obserwator] raw_root`, else
     `<data_dir>/obserwator-raw`; and its data root `OBSERWATOR_ROOT`, `[obserwator] root`,
     else `<data_dir>/obserwator`. The step shows it read-only under „Magazyn domyślny z
     pliku nogat.toml”: its name, its identifier and each directory with where it was
     found („w katalogu danych”, „zmienna KARTOGRAF_ROOT”, „zmienna KARTOGRAF_ROOT w
     pliku .env” or „[kartograf] w pliku nogat.toml”). It is derived each time Archiwista
     starts and never written to `config.toml`, so it cannot be changed or removed here: to
     move it, change `[nogat] data_dir` or the producer's `root` in `nogat.toml` and
     restart Archiwista. With it no first store is asked for: further stores are added by
     hand below it ("Dodaj magazyn"), none required, and Archiwista keeps the default store
     beside them (it writes `default_store = true`). Without it the step asks for a first
     store.
   - **Projects** ("Projekty"): directories in which Archiwista finds its project
     files (`archiwista-project.json`); they can be added later. `<data_dir>/projects`
     of `nogat.toml`, when it exists, is always one of them, shown read-only as „Katalog
     domyślny” with „[nogat] data_dir w pliku nogat.toml”; it moves with `[nogat]
     data_dir`.
   - **Mode** ("Tryb pracy"): offline mode means the browser sends no request
     outside Archiwista, so the map has no base map; the base maps of Nogat's catalogue
     that the map offers are ticked there ("The base maps of the map" below).
   - **Save** ("Zapis"): a summary, the default store and project directory included, and
     "Zapisz i zindeksuj" (save and index; "Zapisz ustawienia" in the settings). The
     default store and project directory are not sent with the settings: the server
     keeps them.
3. The first full scan runs in the background, and the status bar above the
   views shows its progress. After that the scheduler scans: incrementally
   every 5 minutes (local disk) or 15 minutes (share), and in full once a day.

![The store form in Settings, also used at first run](screenshots/current/settings.webp)

### Obserwator's raw root and data root

Since Obserwator `0591b82` (its ADR-017; [A-ADR-056](decisions/0056-obserwator-raw-and-data-roots.md)) a store's Obserwator data lie in two
directories, and a store names each in a field of its own:

| Field (Settings label) | Directory | Who writes it |
|---|---|---|
| `obserwator` („Katalog surowy Obserwatora”) | the raw root: `obserwator-store.json`, `archives/`, `pmaxtp/` | Obserwator's `store sync`, which Archiwista runs from „Polecenia producenta”, the map's step „U źródła” and the project card |
| `obserwator_data` („Katalog danych Obserwatora”) | the data root: `obserwator-data.json`, `series/`, `stations/`, `analyses/`, `catchments/`, `profiles/` | Obserwator alone, offline; Archiwista only reads it |

Either field may be empty, but a store keeps at least one directory. A store with only the
data root shows its stations and series; a download into it is refused, since it has no
raw root. Set the fields in "Ustawienia" (or `PUT /api/v1/settings`), or in the
`[[stores]]` table of `config.toml` while the server is stopped:

```toml
[[stores]]
id = "zespol"
name = "Zespół"
kartograf = "/mnt/nas/kartograf"
obserwator = "/mnt/nas/obserwator-raw"     # raw root: obserwator-store.json
obserwator_data = "/mnt/nas/obserwator"    # data root: obserwator-data.json
kind = "share"
```

Archiwista reads both directories as one source, `obserwator`, in one scan. A file's path
in Archiwista (the Katalog, the file card, a project's pins) is relative to the root its
first part names: `series/`, `stations/`, `analyses/`, `catchments/` and `profiles/` in the
data root, the rest in the raw root. These are the paths the single Obserwator store had, so
pins made before stay valid. The CAMELS-PL catchments (`catchments/`) are one slot, and the
profiles of Copernicus Marine (`profiles/`) a slot per dataset and month whose versions are
listed but never read; the Obserwator installed with Archiwista 0.7.0 (3.7.0) lists them, and
the one installed with 0.6.0 (3.5.1) does not know `profiles/` and reports it as the store's
problem `unknown_entry` ([A-ADR-063](decisions/0063-obserwator-catchments-and-profiles.md)). When a
directory lists files in a tree that Archiwista does not place there, for example one a
newer Obserwator added to its data root, the scan leaves them out of the index, goes on and
says so in the job's notices with the warning `unknown_tree` (the directory, the tree and
the number of entries left out), at every scan until Archiwista knows the tree.
Archiwista no longer offers `series build` or `store catalog`: Obserwator builds the
data root itself, for example

```sh
obserwator store catalog --root /mnt/nas/obserwator --raw-root /mnt/nas/obserwator-raw
obserwator series build --root /mnt/nas/obserwator --raw-root /mnt/nas/obserwator-raw \
  --dataset pl.imgw.hydro_daily
```

and the next scan (or „Odśwież” in the Store view) shows the new versions. A project's
pins of series and station catalogs are „bez sprawdzenia” (`not_checkable`) in its
check: no download rebuilds them; pins of archives are checked, re-pinned and restored
as before.

**A store of the single Obserwator directory** (written before Obserwator's ADR-017;
administrator, once):

1. Install Archiwista with `uv sync --locked --all-extras` and restart
   `archiwista serve`. Nothing is renamed: `obserwator` keeps naming the directory of
   `obserwator-store.json`, now called the raw root.
2. Run `archiwista doctor`. It names each directory by its field (`obserwator`,
   `obserwator_data`) and the default data root Obserwator would use beside its default
   raw root.
3. If `obserwator` is a raw root already (or empty), add `obserwator_data` once Obserwator
   has a data root, and save. Nothing else changes.
4. If `obserwator` is a store written before Obserwator's ADR-017 (it holds `series/` and
   `stations/` beside `archives/`), Archiwista now reads it as a raw root: the Store view
   lists its `series/` and `stations/` as problems `unknown_entry`, and the stations and
   series disappear from the map and the Katalog until the store is split. Entered as
   `obserwator_data` it is refused with the reason `wrong_root`. Split it once, as
   Obserwator's `docs/USAGE.md` "Splitting a store" says: with no job writing the store,
   copy it with hard links into two new directories and mark each:

   ```sh
   mkdir RAW DATA
   cp -al OLD/archives OLD/pmaxtp RAW/            # name only the trees OLD has
   cp -al OLD/series OLD/stations OLD/analyses DATA/
   obserwator store init --root RAW
   obserwator store init --kind data --root DATA
   obserwator store scan --root RAW --kind problem    # lists nothing
   obserwator store scan --root DATA --kind problem   # lists nothing
   ```

   RAW and DATA must lie on the file system of OLD (hard links) and outside every other
   store. Then set `obserwator` to RAW and `obserwator_data` to DATA and save: the store
   is scanned anew, and the pins keep their paths. A project file names the Obserwator
   directory it was written with, and matches a store with that path as either root: to
   keep projects matching without a change, move OLD aside first and make the old path
   one of the two roots (Obserwator does so for its default: `mv <data_dir>/obserwator
   <data_dir>/obserwator-old`, then DATA is `<data_dir>/obserwator`); otherwise choose
   the store again under „Zmień…” → „Magazyn: obserwator” of each project's card. Remove
   OLD only after the scan shows the stations and series again.

### The base maps of the map

The map's base maps are those of Nogat's shared catalogue, the same in every GUI of the
ecosystem with a map (the kit's `nogat-basemaps.json`, [A-ADR-061](decisions/0061-nogat-shared-base-maps.md)), and those a deployment
adds itself. An administrator chooses them in "Ustawienia", step „Tryb pracy”: under
„Podkłady kartograficzne z katalogu Nogata, które mapa oferuje (tylko poza trybem offline;
zmiana przeładowuje stronę):” a checkbox per entry, with its credit, and under „Własne
podkłady (basemap_extra w config.toml):” the own ones by name with their credits (read only);
or with `PUT /api/v1/settings`, or in `config.toml` while the server is stopped:

| Setting | Value |
|---|---|
| `basemaps` | the ids of the catalogue's entries the map offers: `openfreemap` („OpenFreeMap szary”, the default), `gugik-osm` („OSM GUGiK szary (tylko Polska)”) and `gugik-ortho` („Ortofotomapa GUGiK”), shown in this order whatever the order given; every entry when the key is missing, `[]` none. An id the catalogue does not have stops the server at its start |
| `basemap_mirrors` | the deployment's own copy of an entry: the entry's id and the copy's `http(s)` address, a TileJSON for `openfreemap`, a tile template with `{z}`, `{x}` and `{y}` (or a WMS address with `{bbox-epsg-3857}`) for GUGiK's. The map shows the entry, with its label, drawing and credit, from the copy alone; a copy of an entry not in `basemaps` is kept and unused |
| `basemap_extra` | the deployment's own base maps, offered after the catalogue's, a table each: `id` (lower-case letters, digits, `-` and `_`, at most 32 characters, not a catalogue id and not `none`), `name` (its label), `kind` (`xyz`: a tile template with `{z}`, `{x}` and `{y}`; `wms`: the service's address, asked for tiles of 256 px in EPSG:3857; `vector`: a TileJSON of the OpenMapTiles schema, drawn in the kit's grey style, its tiles on the TileJSON's own server), `url`, `attribution` (the credit the map shows; required) and `grayscale` (raster tiles in grey) |

```toml
basemaps = ["openfreemap", "gugik-osm"]    # no orthophoto
basemap_mirrors = { openfreemap = "https://kafle.example.org/planet" }

[[basemap_extra]]
id = "gmina"
name = "Mapa gminy"
kind = "xyz"
url = "https://kafle.example.org/gmina/{z}/{x}/{y}.png"
attribution = "© Gmina Przykładowa"
grayscale = false
```

`basemaps` and `basemap_mirrors` stand at the top of the file, before its first table
(`[team]`, `[[stores]]`). The browser asks each base map's server, or its copy, itself, never
through Archiwista, and the page allows exactly those servers (its CSP: with every entry
`https://tiles.openfreemap.org` and `https://mapy.geoportal.gov.pl`); offline mode offers no
base map and allows none. A saved change of these settings or of offline mode reloads the
page. A file Archiwista saved names the base maps it offers, so one that a later version of
the catalogue adds appears once it is ticked in „Tryb pracy”.

### Updating to 0.9.0 (local state under `state_dir`)

Archiwista 0.9.0 keeps in its data folder `<data_dir>/archiwista` only what cannot be rebuilt:
the state database `state.sqlite` and the areas' files `areas/`. The index `index.sqlite`, the
job logs `jobs/` and the processes' scratch `work/` lie in `<state_dir>/archiwista` (by default
`~/.local/state/nogat/archiwista`) beside the server's logs, and the caches `previews/` and
`cache/` in `<cache_dir>/archiwista` (by default `~/.cache/nogat/archiwista`), both on a local
disk ([A-ADR-067](decisions/0067-local-state-under-state-dir.md); "Deploy" below). As administrator:

1. Check the free space where the state folder and the caches will lie: room for the index
   (as large as `index.sqlite` is now) and the previews (up to `preview_cache_limit_gb`, 20 GB
   by default). To put them elsewhere, name `state_dir` and `cache_dir` in `nogat.toml`. Copy
   the state database once by hand, as 0.8 has no `archiwista state backup`:
   `sqlite3 <data-dir>/state.sqlite ".backup '<backup-dir>/state.sqlite'"` (the copy holds the
   password hashes: keep it secret).
2. Stop `archiwista serve` and every `archiwista` command, install 0.9.0 with
   `uv sync --locked --all-extras` on the `v0.9.0` tag, and start the server. The first
   `archiwista` command other than `archiwista doctor` moves the files out of the data folder:
   a rename on one file system, or across file systems a checked copy (the index and the
   preview cache's database through SQLite's backup, then `PRAGMA quick_check`) after which
   the old files are deleted; `work/` is deleted, as it holds only the scratch of ended
   processes. The index is not rebuilt: whoever is signed in stays signed in, and the job
   history, the areas and the kept plans stay. The command prints nothing about the move; one
   record `archiwista.local_state` in the server's application log names the paths, the sizes and
   the seconds it took. A copy across file systems takes minutes for a large index: moving an
   index of 1.8 GB from an SSD to an HDD took 6 to 8 minutes, almost all of it checking the
   copy, and the command itself a few seconds more.
   - While an Archiwista 0.8 process still works over the data folder, or another process
     holds the index, the command refuses and nothing moves: „Archiwista wciąż działa na …
     (proces …): jej indeks, logi zadań i pamięć podręczna nie są przenoszone do …” (or „Inny
     proces trzyma bazę …”), `conflict` with the reason `local_state_in_use` and the hint
     „Zatrzymaj archiwista serve i każde polecenie archiwista, potem uruchom je ponownie.”
     A command left running in another terminal counts too.
   - When a target on another file system has less free space than the files to copy there
     and 10 % more, it refuses with `io_error`, reason `no_space` („… ma … wolnego miejsca,
     mniej niż … do skopiowania i 10% zapasu: nic nie jest przenoszone”): free space there,
     or name folders with room as `state_dir` and `cache_dir` in `nogat.toml`.
   - A move that a full disk or a crash interrupts is completed by the next start.
3. Check with `archiwista doctor`. It prints a line for each folder with the setting that
   placed it: „Folder danych (baza stanu, obszary)”, „Folder stanu (indeks, logi zadań, katalogi
   robocze, dzienniki serwera usuwane po 14 dniach)”, „Pamięć podręczna (podglądy, pamięć
   producentów)” and „Kopie bazy stanu (codzienne, przez 30 dni)” with the newest copy and its
   age. Before the move it notes „Wciąż w folderze danych …: index.sqlite, jobs/, …; następne
   polecenie archiwista inne niż doctor przeniesie je do folderu stanu i pamięci podręcznej”
   (`[INFO]`). It warns when the newest copy is more than two days old, when there is none
   though the server ran on an earlier day, when the folder of the copies cannot be written,
   and when the state folder has less free space than the index (a rebuild writes a second
   copy).
4. The server copies the state database by itself ("Team server", "Backup of accounts and the
   log" below): at its start, when the newest copy is more than 24 hours old, and every day at
   04:30, into `<data_dir>/backup/archiwista/state-YYYY-MM-DD.sqlite`, kept 30 days.
   `archiwista state backup` writes one at once. A systemd unit that copied `state.sqlite` with
   `sqlite3` is no longer needed: disable it.
5. `archiwista serve` now refuses to start when the state database's folder, the state folder
   or the caches lie on an SMB share where SQLite cannot write from Linux (a `cifs` or `smb3`
   mount without the option `posix`), and `archiwista doctor` reports it as an error: „… leży
   na udziale … (… bez opcji posix), gdzie SQLite nie może zapisywać z Linuksa”, `io_error` with
   the reason `sqlite_on_share` and the hint „Uruchom Archiwistę na komputerze, który
   przechowuje dane, albo ustaw [archiwista] data_dir w nogat.toml na katalog lokalny.” (or
   `state_dir`, `cache_dir`, whichever folder it is).

**Going back to 0.8.x.** Stop the server; move `<state_dir>/archiwista/index.sqlite` and
`<state_dir>/archiwista/jobs/` back into `<data_dir>/archiwista/` (`mv`, or `cp` across file
systems: a stopped server leaves a consistent file); start 0.8.x. The caches may stay: 0.8 reads
them where `nogat.toml` names `cache_dir`, and otherwise starts empty caches in the data folder.
The copies in `<data_dir>/backup/archiwista/` mean nothing to 0.8. Without moving the index
back, 0.8 builds a new one by a full scan, which signs everyone out and loses the job history,
the areas and the kept plans.

### Updating to 0.8.0 (download schedule and shared data paths)

Archiwista 0.8.0 runs downloads by itself from a schedule ([A-ADR-065](decisions/0065-download-schedule.md)) and takes a default
store and project directory from `nogat.toml` ([A-ADR-066](decisions/0066-default-store-and-projects-from-nogat-toml.md)). As administrator:

1. On the `v0.8.0` tag, install it with `uv sync --locked --all-extras`, which installs
   Kartograf `v0.12.0` and, with the extra `obserwator`, Obserwator `v3.10.0`, and restart
   `archiwista serve`. `archiwista doctor` now also checks the schedule, and reports the
   default store, or why there is none, and the project directory with the key of
   `nogat.toml` that gave it.
2. Obserwator 3.10.0 hands the downloads of its night, evening and weekly timers
   (`obserwator-night`, `obserwator-evening`, `obserwator-weekly`) to Archiwista: each is one
   `store sync` call, for an entry of „Harmonogram” ("Schedule" below). Obserwator's
   `docs/USAGE.md`, "Timers", lists the calls and how often each is due (Archiwista adds the
   raw root as `--root`), and its "From 3.9.8 or earlier" says how to catch up each harvest
   once from its old stamp, for example as a download from „Polecenia producenta” in
   „Magazyn”. Disable the old timers first. Then add the entries in „Zadania” →
   „Harmonogram”, or as `[[schedule]]` tables of `config.toml` followed by
   `archiwista schedule reload`.
3. Archiwista takes the project directory `<data_dir>/projects` of `nogat.toml` whenever it
   exists and, without `[[stores]]` in `config.toml`, the default store `nogat` („Magazyn
   domyślny”) of the directories Kartograf and Obserwator use by default, each only when it
   exists with its producer's marker ("Start" above). „Ustawienia” shows them read-only
   under „Magazyn domyślny z pliku nogat.toml” and „Katalog domyślny”, each directory with
   where it was found. Both are derived at each start and never written to `config.toml`: to
   move them, change `nogat.toml` and restart. A file with stores of its own works as before
   and takes the default store beside them only with `default_store = true`, which
   Archiwista writes when a store is added beside the default one (`default_store = false`
   turns it off).
4. A project's store that is the default one is written without its `root` ("Projects and
   own data" below); such a project cannot be read by Archiwista 0.7.3 or older, nor by
   Hydrograf until Hydrograf reads projects without `root`.

### Updating to 0.7.0 (unit outlines and Kartograf 0.11)

Archiwista 0.7.0 draws a file of one administrative unit, such as a BDOT10k GeoPackage of a
county, by its unit's boundary, which Kartograf 0.11 gives ([A-ADR-064](decisions/0064-map-extent-and-unit-outlines.md)), and reads only
Kartograf 0.11 (`>=0.11.0,<0.12`). As administrator:

1. On the `v0.7.0` tag, install it with `uv sync --locked --all-extras`, which
   installs Kartograf `v0.11.0` and, with the extra `obserwator`, Obserwator
   `v3.7.0`; a Kartograf 0.10 left beside it is
   reported `incompatible` by `archiwista doctor`. With Obserwator 3.7.0 the scan lists the
   data root's `profiles/` instead of reporting it as a problem `unknown_entry`.
2. Start it as before. The first start completes the index in place (nothing is rebuilt or
   lost) and marks every footprint taken from a file's header or its unit's envelope as
   waiting for its unit's boundary; the local memory of units starts again
   (`unit_extents.sqlite` replaces `unit_bboxes.sqlite`, which is deleted).
3. The next full scan outlines those files without the network from the store's own PRG
   package (`boundaries/pl_prg_shp/country/pl.zip`) or RUIAN package
   (`boundaries/cz_ruian_shp/country/cz.zip`): the scheduler's, once a day by default, or
   „Pełny skan” in „Magazyn”, or `archiwista index build --store <store>`. Until then a county is
   drawn as a rectangle, as before.
4. For units the store's packages do not hold, „Uzupełnij obrysy jednostek” in „Magazyn”
   asks PRG or RUIAN over the network, once per unit.

An address the browser remembers with nothing but a map position (`?center=…&zoom=…`) now
opens on the whole extent of the data, once, and loses the position.

### Updating to 0.5.0 (Nogat's shared base maps)

Archiwista 0.5.0 takes its base maps from Nogat's catalogue (above), adds „Ortofotomapa
GUGiK” and keeps a deployment's own base maps as `basemap_extra` ([A-ADR-061](decisions/0061-nogat-shared-base-maps.md)). Nothing has to
be done by hand: a `config.toml` of an earlier version, whose `basemaps` is a list of tables
(`[[basemaps]]`), is read translated, and the next save of the settings writes the new form.
As administrator:

1. Install it with `uv sync --locked --all-extras` and start it as before.
2. `archiwista doctor` warns while the file holds the old form („Konfiguracja … zawiera
   basemaps jako tabele Archiwisty sprzed 0.5: …”); its fix says that the next change of the
   settings writes the new form.
3. Check in "Ustawienia", step „Tryb pracy”, what the translation gave. It is literal:
   - exactly the two base maps Archiwista built in, „OpenFreeMap szary” and „OSM GUGiK szary
     (tylko Polska)” (the list the wizard saved in every file), become every entry of the
     catalogue, „Ortofotomapa GUGiK” included;
   - otherwise a table with the kind and address of a catalogue entry (OpenFreeMap's TileJSON
     `https://tiles.openfreemap.org/planet`, GUGiK's OSM tiles) becomes that entry's id in
     `basemaps`, and every other table an own base map in `basemap_extra`: its `id` made from
     its name (lower-case ASCII words joined by `-`, at most 32 characters, `-2`, `-3`… where
     taken, never a catalogue id or `none`: „Mapa gminy Łódź” becomes `mapa-gminy-lodz`, a
     table named „openfreemap” `openfreemap-2`), its `attribution` its name when it had none.
     So the two built-ins with own tables give `basemaps = ["openfreemap", "gugik-osm"]` and
     the own ones, without the orthophoto, and own tables alone give `basemaps = []`;
   - a list that mixes tables and ids is not translated: the server does not start, naming
     the setting, until the file is corrected.
4. Tick the base maps to offer and save: the file then holds `basemaps = [...]`,
   `basemap_mirrors = {}` and a `[[basemap_extra]]` table per own base map, and the doctor's
   warning goes. Give an own base map whose `attribution` became its name the credit its
   provider asks for (`config.toml` while the server is stopped, or `PUT /api/v1/settings`).
5. The choice of a base map: on a team server a person's preference that named „OpenFreeMap
   szary” or „OSM GUGiK szary (tylko Polska)” is read as that entry, and one that named
   another base map (an own one, by its name) opens the map on the default until the person
   chooses again. On a computer of your own the browser keeps the choice now, so the map opens
   on „OpenFreeMap szary” until you choose again.

A script reads and writes `basemaps` as ids, `basemap_mirrors` and `basemap_extra`, and the
preference `basemap` as an id ([`AGENT_API.md`](AGENT_API.md)); see the [CHANGELOG](CHANGELOG.md) of 0.5.0.

### Updating to 0.4.0 (Obserwator 3.2.0)

Obserwator 3.2.0 adds to its formats, within version 1 (Nogat ECO-085), the tier and
publication state of a version, captures of operational data, hourly series kept as one
version per month and ČHMÚ's groundwater; Archiwista 0.4.0 reads them ([A-ADR-059](decisions/0059-obserwator-3.2.0.md)) and needs
Obserwator 3.2 (`archiwista doctor` reports an Obserwator 3.1 incompatible). As
administrator:

1. Install Archiwista 0.4.0 with `uv sync --locked --all-extras` (Obserwator 3.2.0, tag
   `v3.2.0`).
2. Deploy it before Obserwator 3.2.0 writes captures or hourly series to the shared roots
   (ECO-085: the readers first). 0.3.3 cannot read them: it skips the month slots of an
   hourly series and reports a weekly series unreadable.
3. Start it. On its first start 0.4.0 completes the existing index in place, in one
   transaction: it adds `versions.tier`, `versions.publication`,
   `stations.groundwater_kind` and the table `skipped_series`, and rebuilds the table
   `series_catalogs` in place, keeping its rows, for the units `week` and `hour` and its
   new column `months`. Everything the index holds stays, the job history included, and
   no full scan is needed.
4. If Obserwator 3.2.0 wrote to a store before 0.4.0 indexed it, run `archiwista index build
   --store <store>` once, so that the tier and publication of those versions are read: a
   full scan reads every sidecar again (about 1,645 s for one store on a test server).
5. Run Archiwista with the same `state_dir` as Obserwator's timers (the same account, or
   the same `state_dir` in `[nogat]` of `nogat.toml`). Obserwator, called by Archiwista's
   downloads, keeps the answers of some sources (`pl.imgw.hydro_now`, for instance) in its
   spool `<state_dir>/obserwator/captures/`, as the `state_dir` it sees in Archiwista's
   process says; the night's `store sync` of Obserwator's timers seals that spool into
   capture versions, and a spool under another `state_dir` is sealed by nothing. Since 0.8.0
   with Obserwator 3.10.0 the night's downloads are entries of Archiwista's schedule, run in
   its own process ("Updating to 0.8.0" above).

Downloads do not change: a version of a private source („prywatne”) is downloaded by any
signed-in person, as Obserwator's ADR-030 D5 allows Archiwista's signed-in users. What
Nogat's ECO-084 leaves to a later minor release is a public view without sign-in, which
would honour `private`. A script reads `tier`, `publication`, `groundwater_kind`, `months`
and the UTC hours of an hourly series ([`AGENT_API.md`](AGENT_API.md)); see the [CHANGELOG](CHANGELOG.md)
of 0.4.0.

### Updating to 0.3.3 (Obserwator 3.1.0)

Obserwator 3.1.0 names the providers by their national acronyms (Nogat ECO-082), and
Archiwista 0.3.3 reads only those names: the provider `IMGW` (was `IMGW-PIB`) with its
series in `series/versions/imgw_*` and its station catalog in
`stations/versions/imgw_stations`, the provider `CHMU` (was `CHMI`) with the keys
`cz.chmu.*` and the directories `chmu_*`, and a station's `location_source` the key of the
dataset its position came from. The interface still names them „IMGW-PIB” and „ČHMÚ”. A data
root built by Obserwator 3.0 shows no stations or series; nothing is translated. As
administrator:

1. Install Archiwista 0.3.3 with `uv sync --locked --all-extras` (Obserwator 3.1.0).
2. Keep the raw root as it is: Obserwator 3.1.0 reads its older sidecars under the new names.
   Build a new data root from it with Obserwator 3.1.0 (its CHANGELOG, 3.1.0), with no job
   writing the store:

   ```sh
   obserwator store init --kind data --root NEW
   obserwator series build --root NEW --raw-root RAW --dataset pl.imgw.hydro_daily  # each dataset
   obserwator store catalog --root NEW --raw-root RAW --provider IMGW
   obserwator store catalog --root NEW --raw-root RAW --provider CHMU
   obserwator analyses build --root NEW
   ```

3. Set NEW as the store's `obserwator_data` („Katalog danych Obserwatora” in „Ustawienia”,
   or in `config.toml` while the server is stopped) and rebuild the index from it:
   `archiwista index build --store <store>` (or „Odśwież” in the Store view).
4. In each project with IMGW-PIB or ČHMÚ series or station catalog versions of the old data
   root, pin those versions again from the new one; pins of archives stay valid.

A script passes `--provider IMGW` or `--provider CHMU` (`?provider=`) and reads the new
values; see the [CHANGELOG](CHANGELOG.md) of 0.3.3.

## The window

- **Views** on the left: Map ("Mapa", the start view), Catalog ("Katalog"),
  Projects ("Projekty"), Jobs ("Zadania", with the number of running jobs),
  Store ("Magazyn") and, at the bottom, Settings ("Ustawienia"), the same form
  as the wizard, and for an administrator Accounts ("Konta"), Groups ("Grupy";
  see "Team server"), the reports ("Zgłoszenia"; see "Feedback") and the action
  log ("Dziennik"). Team members can open Settings but only administrators can save.
  Saving replaces all settings at once; a new or moved store is scanned from scratch.
- **Top bar:** Archiwista's mark and name, the stores with a state dot, "Szukaj"
  (search; `Ctrl+K` or `/` in every view), "Zgłoś uwagę" (feedback, below),
  "Instrukcja" (the guide), "Aplikacje" (the ecosystem's other GUIs, below), „Motyw”
  (the theme, below) and the current session (on a team server the account menu).
- **The theme:** the interface and the guide wear Nogat's colours and type
  (its `tokens.css`) and follow the system's light or dark theme. „Motyw”, the icon
  right of „Aplikacje”, goes from „Motyw: systemowy” to „Motyw: jasny”, „Motyw:
  ciemny” and back; the choice stays in this browser only, on a team server too, and
  the next page opens in it. The maps repaint their base map and their data in the
  theme's colours ([A-ADR-068](decisions/0068-nogat-visual-identity.md)).
- **The menu „Aplikacje”** lists the GUIs of the Nogat ecosystem this deployment
  names in the table `gui` of `nogat.toml` ("Deploy" below; for example Hydrolog and
  Hydrograf), each with its mark and what it does, Archiwista marked „Ta
  aplikacja”; an entry opens its GUI in a tab named after it, which a later click
  takes again (unless one of the two pages forbids it, as Hydrolog's does: then a
  new tab). Without another GUI in the file there is no menu. It is Nogat's, the
  same in every GUI of the ecosystem ([A-ADR-054](decisions/0054-nogat-gui-kit.md)). Archiwista's own absolute address
  in that table also gives a shared link to the start page its preview card (on
  LinkedIn, for example): the page's `og:url` and `og:image` name it ("Deploy" below;
  Nogat DEV-15.18, A-ADR-054 erratum 11); without it the card has no picture.
- **On a phone** the navigation is a bar at the bottom of the screen. An administrator's
  further views ("Ustawienia", "Konta", "Grupy", "Zgłoszenia" and "Dziennik") open from
  "Więcej" at its end. The schedule's table keeps its columns readable and scrolls sideways.
- **"Ustawienia"** changes for an administrator only. Anyone else reads the same steps, their
  fields read-only and without "Zapis"; the page says so at its top.
- **A browser without WebGL2** cannot draw the map: the map says so, with the browser's own
  message under `</>` and "Otwórz dane w Katalogu", the Catalog with the same filters and area.
- **The guide:** "Instrukcja" (its icon alone on a phone) opens a short guide in
  Polish at `/guide` in a new tab, with pictures of the interface. It covers the
  views, the data's sources and terms, team work and how to report a problem. It needs
  no session: on a team server, "Otwórz instrukcję" of the sign-in page opens it too. The guide
  uses one column on a phone and prints one slide per page. Its old address `/instrukcja`
  leads there.
- **The index status bar** under the top bar reports a scan in progress, a
  failed scan and an unavailable store (for example a disconnected share); the
  views then show the state of the index with its time, which does not prove
  that the files are gone.
- **The `</>` icon** next to a name for people shows the technical value:
  segment, dataset key, EPSG code, identifier.
- **Panels** are widened by dragging their edge (or with the arrow keys; a
  double click restores the default width) and can be collapsed.
- **The page address** keeps the view, the filters and the open file card, so
  it can be bookmarked or sent. It keeps the map's position only once you moved the map
  yourself; an address that holds nothing but a position, opened anew from a bookmark or
  the browser's history, opens on the whole extent of the data instead ("Map"). To keep a
  place, make it an area („Widok mapy”).

## Map

![OpenFreeMap in Kraków with neighbouring sheets and the selected area](../src/archiwista/web/guide/01-map.webp)

The panel "Wybór" (selection) leads through four steps:

1. **Area:** "Prostokąt" (rectangle: drag on the map), "Wielokąt" (polygon:
   click the vertices; finish by clicking the first point, with a double click
   or `Enter`; `Backspace` undoes, `Esc` cancels), "Widok mapy" (the current
   map view), a sheet code typed or clicked in the "Siatka godeł" (sheet grid:
   PL-1992, PL-2000, the chosen scale) and "Plik…" (file): GeoJSON,
   GeoPackage or a ZIP with one Shapefile; of a file with several layers you
   choose one. "Obszar projektu" (a project's area) offers the area of every
   project you see whose area file is in order: chosen, it is the area of the
   next steps and its card names the project ("Obszar projektu Kamiennik"), so
   the local state, the check at the source and the downloads work on it.
2. **Product and filters:** what the map shows. It opens empty: a click on a product
   of the list (with the number of slots and versions) switches its outlines or stations
   on, a second click off, and "Pokaż wszystko" (show everything) switches on all of the
   store. The browser keeps the choice for the next time. Each dataset of a product has
   its own name under "Warianty (segmenty)". The filters (store, country, data years,
   unit code, versions, file state, text) narrow it; a unit code or a text shows the
   files it finds without a product. Active filters show above the map.
3. **Local state:** how much of the area the current versions of the product
   cover in the store, for example "lokalnie 30% obszaru" (30% of the area is
   local), with km² and the number of versions, separately for every country.
   "Odśwież" (refresh) reads the slots of the area from the store again;
   "Pokaż pliki obszaru w Katalogu" (show the files of the area in the
   Catalog) opens the list. "Dodaj do projektu…" of a product pins what the
   map shows of it in the area: with a year chosen on the map (the years on
   the map or the Wachlarz), that year's versions of its variant ("Warstwa
   mapy „…”: rok 2019 · …"); else the versions of the filters, the current
   ones by default, or with "Wersje: wszystkie" and "Lata danych: 2019"
   every version of 2019. The window names the choice and counts its versions.
4. **At the source** ("U źródła"): a product whose
   availability a producer checks and the target store ("Magazyn docelowy").
   "Sprawdź u źródła" asks the source (a background job); a report younger
   than seven days is shown with its date, and "Sprawdź ponownie" asks again.
   With a Kartograf newer than 0.15 the products also include the Polish
   orthophoto and the packages of counties and voivodeships (BDOT10k, BDOO, 3D
   buildings and trees); a row of packages counts units ("częściowe · 3/4 jedn.").
   A report asks about at most 100 packages. BDOT10k is therefore asked of its
   current edition and the last three years, which is enough for at least twelve
   counties; "Wszystkie lata" (`--all-years`) asks of the older releases too, for at
   most three counties. A larger area is refused with the reason.
   A row is a year: its coverage label ("pełne", "częściowe · 58% · 1 ark.
   niepełny"), its best variant with the formats, the size (or "rozmiar
   nieznany") and the store badge ("niepobrane", "pobrane 5/12"); "+1 wariant"
   lists the other variants. "Pobierz…" opens the plan window ("Pobrać?"):
   the producer's plan of the chosen format with the positions by status
   ("aktualne", "nowsze u źródła", "brak w magazynie", "nie do sprawdzenia"),
   what will be downloaded and its size ("co najmniej …" when the producer
   tells only some sizes), the store, the area ("Obszar", with the project whose
   area it is) and the producer's command line to copy.
   A set can have a line per sheet (sheets of the grid without data, as at sea);
   the window reads them a few at a time, and a problem of several lines shows
   once with their number ("Dotyczy 65 z 130 poleceń."). "Serwer chwilowo
   niedostępny" (a `503` without a description) means the server had too many
   requests at once: try again in a moment.
   The line names the area's GeoJSON that Archiwista keeps
   (`--geometry <data-dir>/areas/<area id>.geojson`): the producer reads the
   polygon itself and selects the sheets it meets, not its bounding box.
   Nothing is written before "Pobierz N pozycji"; above 5 GB or 500 positions
   it asks for a confirmation. The window then shows the progress, the files
   by status and the units that failed. Without the permission "zapis do
   magazynu" the plan is shown and the download is disabled with the reason;
   offline mode keeps the last report and disables both actions; without a
   report it points to step 3, which shows how much of the area the store
   already covers.

   A download runs in the background. Once it starts, the window no longer
   holds the page: it floats in a corner, and "Zamknij" (close) or `Esc`
   hides it without stopping the download; the map and the other views stay
   usable. "Pobieranie 2/6 · 45%" in the top bar
   sums the downloads started together (those that ended of all, and how far
   their units got), also after a change of the view or a reload of the page
   and for a download of the session started elsewhere (another tab). It opens
   "Pobrania w tle" (downloads in the
   background): each download's progress, its files when done or why it
   failed, "Anuluj pobieranie" (the only way to stop one; what is already
   downloaded stays), "Pokaż okno planu" (its closed window again, with its
   progress or result, until the page reloads), and "Usuń z listy" once it
   ended, which also lets its window go. Each end shows a toast ("Pobrano: …", "Pobieranie
   nie powiodło się: …") with "Pokaż wynik", and the map and the step read the
   store again.

   "Wklej polecenie producenta" (paste a producer's command), with or without
   an area, takes a command line as the producer's command line interface
   reads it, e.g. `kartograf elevation download --product nmt … -o ./dane`:
   the producer reads and checks it without the network against the target
   store, and its text for a mistake shows at the field. "Zaplanuj…" opens the
   same plan window for that line, which writes to the target store instead of
   the line's `-o` or `--root`. A line naming a file is refused, unless the
   file is an area's GeoJSON Archiwista wrote (as the lines of a report do).
   "Obszar polecenia" (the command's area) chooses the area the line runs on:
   "jak w poleceniu" (as the line says), "obszar z kroku 1: …" (the area of
   step 1, chosen by default once there is one) or "obszar projektu …" of
   another project. A chosen area replaces the line's own (a sheet, a box, a
   geometry file or a TERYT code) before the check: the line gets the area's
   GeoJSON, so a line without an area, e.g. `kartograf landcover download
   --product bdot10k`, downloads BDOT10k, orthophotos or land cover for a
   project's area, which "U źródła" does not offer. A command that takes no area
   is refused at that field. The plan window then names the area ("Obszar": its
   name, "plik geometrii obszaru", the project) and the options it replaced;
   "prostokąt obejmujący obszar" with a warning would mean that the command took
   only the box around the area. "Dodaj do projektu" starts at the area's project
   when you may change it.

The map opens on the whole extent of what the filters match: the file footprints, the
stations and the project's own files together (without data yet, on Poland and Czechia; it
frames the data once the first scan ends). An area or a version previewed is framed
instead. A position goes into the address only when you move the map yourself, and a
reload, Back and Forward keep it, as does a link that names a product, filters, an area, a
preview or a station beside it. An address with nothing but a position (`?center=…&zoom=…`,
a bookmark or an entry of the browser's history), opened anew, opens on the whole extent and
drops the position, so an old bookmark cannot hide the data; a place to keep is an area
(„Widok mapy”). „Pokaż cały zasięg danych”, the button right above the zoom buttons, frames
everything the filters match at any time.

File footprints are visible at once; with more than 5,000 footprints in view
the map shows a density grid, and clicking a cell zooms in. Clicking a
footprint opens the file card (when several files lie in one place, their list
comes first). Files without a footprint do not reach the map: the counter
"… bez obrysu" (without footprint) leads to them in the Catalog.

The map's corners are those of every map of Nogat's tools: top left the year buttons, top
right the button „Podkład mapy”, bottom left the legend, bottom right the zoom buttons,
„Pokaż cały zasięg danych”, the scale and the base map's credit. The legend („Legenda”) says
what each colour and symbol means, in parts under their headings: the previews on the map
(„Podgląd pliku”, „Warstwa …”), a project's „Dane własne”, „Pliki w magazynie” (the outlines
or the density grid), „Stacje”, „Obszar” and „Siatka godeł”; its heading folds it, and the
browser remembers the fold. On a screen up to 860 px wide it opens folded and stands above
the credit, which shows when the map opens.

„Podkład mapy” opens the list of base maps beside it (on a phone a sheet from the bottom,
closed by „Zamknij”; Esc or a click outside closes it too). It chooses the base map under the
data, among those the administrator
offers ("The base maps of the map" above): „OpenFreeMap szary” (the default: vector tiles from
OpenStreetMap data, names in Polish also abroad: Praga, Drezno, Lwów), „OSM GUGiK szary
(tylko Polska)” and „Ortofotomapa GUGiK” (Poland only, empty outside it; GUGiK's services
are often unstable, so neither is the default), the deployment's own base maps, and „bez
podkładu” (no base map) last. Each base map's credit stands in the map's lower right corner;
on a screen up to 860 px wide it shows when the map opens and folds behind „i” at the first
drag, and „i” („Pokaż lub ukryj źródło podkładu”) shows it again. On a computer of your own
the browser remembers the choice; on a team server your account does, on every computer you
sign in from (your preferences, "Team server"). A base map no longer offered gives way to
„OpenFreeMap szary”, or to „bez podkładu” where that is not offered either. A base map whose
server does not answer leaves the map, whose data stay on a plain background: the list
says „Podkład nie odpowiada” beside it and the map „Podkład nie odpowiada — sprawdź
połączenie albo wybierz inny podkład przyciskiem „Podkład mapy”.”; nothing switches by
itself, and choosing it again asks for it again. On a team server „Nie udało się zapamiętać
wyboru podkładu.” means that the base map is shown but your account did not keep the choice.
In offline mode there is no button, and the legend says „Tryb offline: bez podkładu i bez
zapytań poza Archiwistę.”. The comparison of versions has the same corners: one „Podkład
mapy”, whose choice shows under both sides and is remembered as the map's, and one legend.
Without a mouse the arrow keys pan the map, plus and minus zoom.

Sheet footprints are WGS84 polygons, not rectangular envelopes. A file of one administrative
unit, such as a BDOT10k GeoPackage of a county, another package of a TERYT unit or a ČÚZK
file of a cadastral territory (KU), is drawn as the boundary of its unit (from 0.7.0,
[A-ADR-064](decisions/0064-map-extent-and-unit-outlines.md)), which Kartograf reads from the store's PRG or RUIAN package or, with „Uzupełnij
obrysy jednostek”, from the network; until it has the boundary the file is drawn as its
rectangle. The map draws the boundary simplified to about 50 m; the area filter, "Stan
lokalny" and the file card use it within 10 m. The preview of
a file appears on the map after its tiles are prepared; larger rasters may
need the button "Zbuduj podgląd" (build the preview). Tiles, thumbnails and
the preview of a whole year are kept in the local content-addressed memory
(limit 20 GB, the least recently used go first). Every file has a preview or a
reason, in Polish, why it has none, with an instruction on what to do. A file
that "cannot be read" is remembered as such; "Sprawdź ponownie" (check again) in
its preview reads it again.

Previews read GeoTIFF, ASCII Grid (ASC), XYZ grids, JPEG and PNG, GeoPackage,
Shapefile, GeoJSON, FlatGeobuf, MapInfo TAB and LAS/LAZ. A ZIP that holds exactly
one raster file (GUGiK's NMT of 2020 as an XYZ grid in a ZIP, also one ASC or
GeoTIFF) is previewed as that raster, read inside the archive without unpacking it:
the same hillshade and colour ramp as an ASC sheet, the coordinate system from the
version's metadata when the grid has none. The file card's preview, the Wachlarz and
the Katalog name its format „XYZ (ZIP)” once Archiwista has read the archive (before
that „ZIP”). An XYZ of points that are no regular grid has no preview („unsupported
format”); a ZIP of several files or of no raster shows the list of its files.

The first look at a file on an HDD or a share is slow; it can be prepared
ahead: `archiwista preview build` (filters `--store`,
`--product`, `--segment`, `--project`, `--area-id`; `--json`) or `POST
/api/v1/previews/warm` renders, in the background at the lowest priority,
the preview pane's thumbnail and the map's tiles at the smallest zoom of the
current versions, into the same memory. It never evicts a preview used in the
last week: when the room runs out it stops and says how many versions it
skipped. A project's own data is prepared only with `--project`, for those who
see the project. The administrator's setting `preview_warm_after_scan` (`PUT
/api/v1/settings` or `config.toml`; off by default) starts such a job for the
versions a scan has just indexed.

## Catalog

![File Catalog filtered to a sheet code](screenshots/current/catalog.webp)

- **Search** (`Ctrl+K` or `/`): every word must match the beginning of a sheet
  code, TERYT, KU, file name, product, version label, request number or
  campaign, without Polish diacritics. 8 to 64 hexadecimal characters are the
  beginning of a SHA-256 sum.
- **Filters:** store, product, "Wariant" (variant: resolution and height
  system, e.g. "1 m · EVRF2007", "5 m · EVRF2007", "1 m · Kronsztadt 86"; the
  `segment` of `GET /slots`), country, data year (from to: the
  year of the flight or release, never the year of download), unit (exact
  code), versions (current, all, full sheets `full_sheet/`, pinned in
  projects, non-current and unpinned), state, and an area or a rectangle in
  the chosen coordinate system. `Ctrl+K` from the map carries its filters and
  area over; without an area, "Obszar projektu" chooses a project's area (it
  replaces a typed rectangle), and the area's card names the project.
- **Variants:** the store keeps each variant of a product (a resolution and a
  height system) in its own directory with its own current version, so one
  sheet can be several rows under "bieżące", one per variant: "bieżąca =
  najnowsza w swoim wariancie" (current = the newest in its variant), as the
  hint under "Wersje" says. Each row, and the header of the file card, names
  its variant; the map's "Produkt i filtry" uses the same names.
- **Location:** "Wszystkie" (all), "Z położeniem" (with location), "Bez
  obrysu" (without footprint); the counters cover the whole result. Files
  without a footprint are only here; the reason is in the column
  "Położenie" (location).
- The list loads further pages while you scroll. Keyboard: `↑` `↓` choose,
  `Enter` opens the file card, `M` shows it on the map.
- "Pokaż wynik na mapie" (show the result on the map) opens the map with the
  same filters, and "Zapytanie API" (API query) gives the same query as an API
  address.
- **The strip of sources** under the list, above the footer with the keys: the lines
  the terms of the rows' providers require (for example an archive file of IMGW-PIB), of
  every page read and of the map beside the list, each once ([A-ADR-055](decisions/0055-provider-attribution.md)). It shows the
  short lines (the source, the mark of processing, „Źródło: ČHMÚ, CC BY 4.0”) and
  „Źródła i warunki”, which opens „Źródła danych i warunki korzystania” with every
  line and the terms, and there „Kopiuj atrybucję” (every line, one a line; `Esc`
  closes only this window). Nothing when no row's producer names its data's origin.
- **Unverified and private data** (0.4.0, Obserwator 3.2.0): a version of data that are
  not the provider's verified archive has in its row the badge „telemetria: dane
  operacyjne, niezweryfikowane” (IMGW-PIB's telemetry) or „dane operacyjne,
  niezweryfikowane” (Obserwator's captures of current data, ČHMÚ's recent data, the
  hourly series), and „publiczne” or „prywatne” when its sidecar records the state of its
  source; the verified archive shows neither. A private version is downloaded as any
  other by a signed-in person.

## File card

![Raster file card with two versions and metadata](../src/archiwista/web/guide/03-file-card.webp)

- **Version timeline:** the newest on top; "bieżąca" (current) is the one the
  standard path points to, "pełny arkusz" (full sheet) the `full_sheet/` link,
  "brak w magazynie od …" (missing from the store since …) a version whose
  file is gone.
- **Version:** year and date of the data, label (campaign, release or download
  date), request, full sheet, resolution, horizontal and vertical systems,
  nodata, size, SHA-256, download date and the location with the source of the
  footprint. The tier and publication badges of the Catalog's rows stand on the
  timeline beside each version and under the chosen version's title.
- **The strip of sources** at the card's foot, under every tab: the lines the terms of
  the chosen version's provider require ([A-ADR-055](decisions/0055-provider-attribution.md); for a producer that names no origin
  of its data, the attribution of its sidecar, e.g. GUGiK's, which only the window that
  „Źródła i warunki” opens shows); „Kopiuj atrybucję” in that window copies them all, one a
  line. The licence the sidecar gives is under „Metadane”.
- **Paths:** the version path always points to the same content, which is the
  one to use in projects and analyses; the standard path is a link to the
  current version and points to other content once a newer one is downloaded.
  "Na innym komputerze" (on another computer) gives the same path under another
  drive letter or mount (the store setting `path_aliases`). With the person's own
  paths ("Moje ścieżki…", v0.4) the path as their computer has it comes first and
  the copy button gives it; the server's path follows under "Na serwerze".
- **"Pobierz plik"** (download the file, v0.4) next to the version's title
  saves the version's file on this computer under its name; nothing opens in
  the browser, a PDF neither. It is disabled, with the reason, while the store
  is unavailable or when the version is gone from it. One person downloads at
  most two files at once: the browser reports a third as failed; download it
  again when one has ended.
- **"Przypięta w:"** (pinned in): the projects that pinned this version.
- **"Pliki tego samego zapytania"** (files of the same request): files
  downloaded by one producer request, for example both sides of the PL/CZ
  border.
- **Sidecar:** the producer's raw metadata, unchanged, ready to copy.
- **"Potwierdź bieżącą wersję"** (confirm the current version) checks by
  content (SHA-256 of the whole file) which version the standard path holds;
  on a share it can take a while. It is an administrator's, like a store's scan:
  others see it disabled with the reason.

`Esc` or "×" closes the card.

## Projects and own data

A project is a directory holding Archiwista's own file `archiwista-project.json`
([A-ADR-049](decisions/0049-projects-in-archiwista.md)): its name and description, an area, the store of each producer whose
versions it pins and its sets of pinned data ("zestawy"; *groups* in the API and the
project file). A set is the complete input data for one purpose, best named by it: "2024"
with the NMT, BDOT10k and orthophotos of 2024, and "2014" in the same project with those
of 2014; the comparison itself is done outside, for example in QGIS, from an export.
Archiwista finds projects in the project directories of the settings by that file only;
the producers' manifests (`kartograf-project.json`, `imgw-project.json`) are not read,
and a directory holding only one of them is no project.

Since 0.8.0 an entry of `stores` in `archiwista-project.json` may name no `root` (or
`"root": null`; [A-ADR-066](decisions/0066-default-store-and-projects-from-nogat-toml.md) decision 6): it is this computer's store of the producer, the
default store's directory of it, which the producer resolves from `nogat.toml`
(`[kartograf] root`, else `<data_dir>/kartograf`, and so on), so a project opens again after
its store moved and `nogat.toml` followed it. A `root` the file names is read and matched as
before. Archiwista writes no `root` for the default store (a project's first pin of a
producer, „Zmień…” on the card, `archiwista project store`) and keeps writing it for a store
added by hand. Without a default store with a directory of the producer, the card's
`unknown_store` says how this computer gets one. Such a project is an invalid file to
Archiwista 0.7.3 or older and to Hydrograf until Hydrograf reads projects without `root`.

**A project keeps its sharing and its history when its folder is moved** ([A-ADR-071](decisions/0071-a-stable-id-of-a-project.md)).
The project file has a member `id`, a UUID, and they go by it: move or rename the folder
within the project directories, and after the next scan the project is there with its owner,
its sharing, its activity and its address. (A data folder set on the sharing screen is a
setting of the old place: set it again.) A project of an older Archiwista gets its `id` when
this one first loads it. That is the one change Archiwista makes in a project without a
command: only the member is added, the file keeps its time, and the file as it was stays
beside it as `.archiwista-project.before-id.json`, which you may delete. To undo it, put that
file back; the next scan then gives a new `id`, and the sharing kept under the former one no
longer applies. In a folder Archiwista may not write, the project works as before and its
sharing goes by its place. **A folder copied by hand** has the `id` of its original, so both
share one sharing and one history, and `archiwista doctor` names them: delete the line `"id"`
from the copy's `archiwista-project.json`, and the next scan makes it a project of its own,
with the default sharing and no history. An older Archiwista and Hydrograf read a file with
`id` as before.

- **The project's card** ("Projekty", a project chosen in the list): its directory to
  copy, the store of each producer, its area ("Pokaż na mapie" opens it on the map, for
  its local state, the check at the source and downloads; "Pliki obszaru w Katalogu"
  lists the store's files in it; a line counts them, "Pliki w obszarze: 120 plików z
  obrysem w obszarze · 3 pliki dla całego kraju", whatever the project pins; on the map,
  "Ustaw jako obszar projektu…" under the chosen area writes it into a project the
  session may change), who created it and its problems. "Zmień…" changes the name,
  the description, the area and a producer's store, "Udostępnij…" who sees it (both the
  owner's or an administrator's). "Weryfikuj" and "Sprawdź aktualizacje" run the
  project's jobs (below). Each set shows its state — "w budowie" on a set in the
  making, "zamknięty" with the date, who closed it and the first 12 characters of its
  digest on a closed one (the whole digest in the tooltip, to copy) — and where its
  versions came from — a plan set's command lines (the first three, the others on "i N
  więcej"), a set chosen in the store, its selections in words — with "Sprawdź
  aktualizacje", "Przepnij", "Przywróć brakujące" and "Usuń zestaw", and each pin its
  state in the store ("w magazynie", "brak w magazynie", another content), whether it
  is the slot's current version, "bez polecenia" with the producer's reason when the
  producer cannot rebuild the command that selects it (for example a derived `soil hsg`
  file: its check and restore, and its set's re-pin, are not possible), and "Odepnij"
  (a set in the making only). An action that cannot be used now is disabled, and the
  card lists each reason once: changing the project (the owner or an administrator), a
  producer's store that matches no configured one, the right to write the stores, a
  producer without commands, a version without a command,
  offline mode, a job of the project already running, a closed set, and a set with
  nothing missing. One job of a project runs at a time; the card follows
  it and, when it ends, reads the project again and marks each pin with what the job
  found ("nienaruszona", "jest nowsza" with "nowsza: <label>", "przywrócona", …) until
  the next job.
  A set's "Przepnij" and "Przywróć brakujące" start nothing at once ([ADR-042](decisions/0042-actions-in-the-interface.md) erratum
  2): each opens a window ("Przepiąć zestaw „…”?", "Przywrócić brakujące wersje zestawu
  „…”?") that runs the set's check ("Sprawdzanie zestawu u źródła…") and shows the
  set's plan: its versions by what the check found, the versions a re-pin changes
  ("Wersje, które przepięcie zmieni", the pinned label → the source's) and the new
  positions it pins, the missing versions a restore downloads again, the versions that
  could not be checked, and each command line to copy. Its "Przepnij" or "Przywróć
  brakujące" starts the job with that check as its plan; a check that failed offers
  nothing to confirm, and a set changed after its check is refused on the card
  ("Zestaw „…” zmienił się po sprawdzeniu…": check it again). The job still asks the
  source again, so it fetches what the source has then. "Anuluj" closes the window and
  leaves the check running as the card's job.
  A check asks GUGiK about up to 500 sheets of NMT or NMPT at once. Other data are asked about one version at a time:
  above 200 the job stops, says how many questions it needs, and "Zapytaj mimo to" starts it.
  Of a set of more than 200 versions the card shows the first 200, how many there are,
  "Pokaż więcej" and "Szukaj wersji", which finds a sheet by its name or label.
  Below come the exports, the own data and the activity.
- **The strip of sources** at the foot of the list: the lines the terms of the providers
  of the data the listed projects and the chosen one pin require ([A-ADR-055](decisions/0055-provider-attribution.md); for
  Kartograf's data the attribution of its sidecar, which only the window that „Źródła i
  warunki” opens shows), each once, as the project's `ATTRIBUTION.txt` gives them; „Kopiuj
  atrybucję” in that window copies them all, one a line. Nothing when no project pins such
  data.
- **Sets in the making** ([A-ADR-049](decisions/0049-projects-in-archiwista.md) erratum 6; the owner or an administrator): a set is
  built from several plan windows and hand-picked versions while it is open ("w
  budowie"), and closed when it is complete; a closed set is frozen, so a program that
  reads only closed sets (Hydrograf) can rely on it. "Nowy zestaw w budowie…" on the
  card makes an empty one; the plan window's "Dodaj do projektu" adds a download to one
  ("Zestaw w budowie") or keeps a new set open ("Zostaw w budowie"); the pin dialog's
  "Zestaw w budowie" lists the project's open sets only (a closed set is opened on its
  card first). A set in the making holds one producer's data; a version added by hand
  to a set of plan calls carries the badge "ręcznie". "Usuń polecenie" at a call
  removes it with the pins only that call pinned (the question lists them; the files
  stay in the store); "Odepnij" removes a pin. "Zamknij
  zestaw" freezes the set and records the digest of its pins (`pins_sha256`, the
  SHA-256 of one line `<producer>\t<version>\t<sha256>` per pin, sorted); it is
  disabled, with the reason, while a job writes into the set, while a pin is missing,
  has another SHA-256 or lies in an unknown store at the last scan ("Weryfikuj" first
  is worth it), and for an empty set. A closed set takes no pin, "Odepnij", "Usuń
  polecenie" or "Przepnij" (disabled with the reason); "Otwórz do edycji" opens it again
  after a question warning that programs reading only closed sets refuse it until it
  is closed again, and closing it again records a new digest. Sets made before are
  closed. A warning "Skrót zestawu nie zgadza się z przypięciami: plik zmieniono poza
  Archiwistą. Otwórz zestaw do edycji i zamknij go ponownie." means the project file
  was changed outside Archiwista after the set was closed. At the terminal: `archiwista
  project draft --project PROJEKT --group ZESTAW` (an empty set in the making), `project pin … --open` (a
  new set left open) and `--add` (into a set in the making), `project uncall --project PROJEKT
  --group ZESTAW --call N` (`N` from 0, in the order of the set's calls), `project close --project PROJEKT
  --group ZESTAW` and `project reopen --project PROJEKT --group ZESTAW`, and `jobs start --kind download … --pin PROJEKT
  --pin-group ZESTAW --pin-open` or `--pin-add`; each refusal names its reason.

![The project's card after a check and a re-pin](../src/archiwista/web/guide/09-project.webp)

- **Creating and editing a project** (any person creates one where none is; the owner
  or an administrator changes it): `archiwista project init --project-dir KATALOG [--name NAZWA]
  [--description TEKST] [--area-id OBSZAR]` writes `archiwista-project.json` in a
  directory of a project directory of the settings (at most four levels down, made when
  missing; the area into `areas/`); `project edit --project PROJEKT --name … --description …`
  renames or describes it, `project area --project PROJEKT --area-id OBSZAR` (or `--clear`) sets
  its area (refused while a set of the project is closed: a closed set keeps the area it
  was closed for), and `project store --project PROJEKT --producer PRODUCENT --store MAGAZYN` names the configured
  store of a producer's pins, written relative to the project directory when the store
  has path aliases, so the project works on every computer that mounts both. Each prints
  the project's card; the HTTP routes are in [AGENT_API.md](AGENT_API.md). A change waits
  5 s for another one (the lock `.archiwista-project.lock`) and is then refused naming
  the lock and its owner; a file broken by hand or of a newer Archiwista is listed with
  its problem and not changed.
- **Exports** ("Eksport" on the project's card; the owner or an administrator writes
  one): "Eksportuj…" asks a name (letters, digits, `.`, `_` and `-`), the sets and
  "Utwórz też plik ZIP", says how much it copies, and writes `exports/<name>/` in the
  project directory in the background, as a job of the project; it is a flat
  folder to hand over: one folder per kind of data (`NMT`, `NMPT`, `LAZ`, `ORTO`,
  `BDOT`, `HSG`, `CORINE`, `SOILGRIDS`, `CONTOURS`, `IMGW`, …) holding a copy of each
  pinned version's data in its original format and under its original name, with the
  files its format needs beside it (every part of a Shapefile, `.prj`, `.tfw`, …), and
  `README.txt`, which describes each file — its folder and name, product, year or label,
  coordinate systems, size, SHA-256 and the set it came from — and ends with „Źródła
  danych i warunki korzystania”: the lines the terms of the data's providers require,
  each once, then the links to the terms ([A-ADR-055](decisions/0055-provider-attribution.md)); `ATTRIBUTION.txt` beside it holds the same
  lines, one a line, to carry on with the data. The files are copies, never links
  into the store, so opening them in QGIS changes no version. A version stored as a
  ZIP that holds exactly one raster
  file (GUGiK's NMT of 2020: one XYZ grid per sheet; also one ASC or GeoTIFF) is
  unpacked: the raster lands in the folder under its own name, its bytes unchanged,
  and `README.txt` names the ZIP it came from with the SHA-256 of both. A ZIP of
  several files or of no raster is copied as it is, and `README.txt` says so. An XYZ
  file holds no coordinate system: `README.txt` says what to set in QGIS (EPSG:2180,
  heights in the version's system, PL-EVRF2007-NH for the NMT) and that points
  missing from the grid are nodata. The same file name from two sets gets the
  version's label before its extension (`M-33-44-A-d-2-2_2025-06-13.asc`). With the
  ZIP, `exports/<name>.zip` holds the same content (the unpacked rasters too), and
  "Pobierz ZIP" at the export
  downloads it as `archiwista_export_<project>_<name>.zip` (Nogat DEV-19.21; the file in
  `exports/` keeps its name). A pin whose store is not configured or whose version is not in the
  store is left out and counted. The list of the project's exports says "projekt
  zmieniony po eksporcie — wygeneruj ponownie" once the project file changes after an
  export; "Wygeneruj ponownie…" opens the form on its name, and writing it again
  replaces the folder and the ZIP whole. Archiwista never removes an export. At the
  terminal: `archiwista project export --project PROJEKT --name NAZWA [--group ZESTAW …] [--zip]` and
  `project list-exports --project PROJEKT`. The QGIS project of [SPEC 8.4](SPEC.md#84-mode-3-the-exports-of-a-project-category-folders-and-readmetxt-qgis-from-v11) comes with v1.1.
- **Activity** ("Aktywność" at the end of the project's card; whoever sees the project):
  what was done to the project and its jobs, from the action log, newest first — who
  created, changed, shared, pinned, unpinned and exported it, and which jobs were
  started, retried or cancelled for it (a download pinning into it among them), a
  failure marked "nieudane". The card shows the 20 newest entries and "Więcej" the
  older ones; a change made on the card appears at once. The client address and the
  session stay in "Dziennik" for administrators. At the terminal: `archiwista
  project activity --project PROJEKT [--limit N] [--cursor ID]`.
- **Deleting a project** ("Usuń projekt…" on the card; the owner or an
  administrator): removes the project from Archiwista, never data. The dialog names
  what goes — the project file `archiwista-project.json` (its sets and pins), the
  area files in `areas/` and the exports in `exports/` — and what stays: the own
  data in `data/` with its versions in `.versions/`, every other file of the directory
  (e.g. an old `kartograf-project.json`) and the pinned versions in the store, which
  is not touched. Its button waits for the project's name typed. The directory goes
  only when nothing is left in it; the sharing goes too, and the project's activity
  stays in "Dziennik". While a job of the project waits or runs the deletion is
  refused, naming the job. At the terminal: `archiwista project delete --project PROJEKT --yes`
  (without `--yes` it removes nothing).
- **The folder names of a project** ([A-ADR-062](decisions/0062-english-project-folders.md)): a project made by Archiwista 0.5.1 or
  newer keeps its area in `areas/`, its exports in `exports/`, its own data in `data/`
  and their snapshots in `.versions/` with `snapshot.json`, and its file says so with
  `"layout": "en"`. A project made by 0.5.0 or older keeps its Polish names (`obszary/`,
  `eksport/`, `dane/`, `.wersje/` with `migawka.json`): it works as before, Archiwista
  writes into it in those names, and its dialogs name them. Both names are read, so an
  export or a snapshot that an older Archiwista wrote into a moved project is listed too.
  `archiwista project migrate --project PROJEKT --check` shows what moving it would do — each
  folder renamed, or its entries moved one by one into a folder of the new name that
  exists already, the snapshot documents renamed, `area.path` and the calls' area files
  in the project file — and writes nothing; `archiwista project migrate --project PROJEKT` (the
  owner or an administrator) moves it: each folder is renamed in place, nothing is
  copied, the project file is written last and keeps its time, so the exports are not
  „projekt zmieniony po eksporcie”, and the data folder is scanned again. A data folder set on
  the sharing screen keeps its name (to keep `dane/`, set it there first). It is refused,
  nothing moved, while a job of the project waits or runs, a snapshot is being made, or
  one entry (an area file, an export, a snapshot) or the data folder stands under both
  names: keep one of the two and run it again. A move stopped midway is finished by
  running it again. **Before moving a project,** upgrade to Archiwista 0.5.1 every
  Archiwista that reads its folder, and Hydrograf to 0.8.1: Archiwista 0.5.0 or older and
  Hydrograf 0.8.0 or older cannot read a project in the English names, a new one included. The
  [CHANGELOG](CHANGELOG.md) gives the way back by hand. `archiwista doctor` names each project's names:
  the old ones, the new ones, or, as a warning, both mixed.
- **What the projects pin, for a copy of a store** ([A-ADR-072](decisions/0072-the-pinned-versions-from-the-project-files.md)): `archiwista version list-pinned`
  lists every version any project pins, once, by store and dataset, with the names of the
  projects; `--json` gives `listed_at`, the time (UTC) at which the reading began, `projects`, how
  many were read, and `items`, each with `store`, `root`
  (the producer's directory on this computer), `producer`, `dataset`, `version` (the version's
  directory relative to `root`), `file`, `sha256`, `size_bytes` and `projects`. A copy that keeps
  only the current and the pinned versions takes the directories of both lists, e.g. of
  Obserwator's data root:

  ```sh
  set -e -o pipefail
  obserwator store versions --json > current.json
  archiwista version list-pinned --json > pinned.json
  jq -r --arg root /srv/data/obserwator \
    '.items[] | select(.producer == "obserwator" and .root == $root) | .version' pinned.json
  ```

  It reads the project files as they are now and writes nothing. A project or a project
  directory that cannot be read refuses the whole list, exit code 7, and is named, because a
  shorter list would lose versions from the copy: stop there. So does an installation whose settings
  name no project directory. A version whose store is not in
  the settings has `store` and `root` `null`.
- **Pinning what the store holds** (the owner or an administrator): `archiwista
  project pin --project PROJEKT --group ZESTAW --version-id MAGAZYN:WERSJA` pins a version, an older one
  too, into a new set of the project, closed at once (`--open` leaves it in the
  making), and `--query '{"store": "zespol", "product": "nmt"}'` the versions of a
  catalog query (every page; at most 60,000); `--add` pins into a set in the making.
  Nothing is downloaded: the SHA-256, the size, the unit and the label come from the
  index, a version not in the store or without a SHA-256 is skipped with the reason,
  and the first pin of a producer names the project's store. `project unpin --project PROJEKT
  --group ZESTAW --pin PRODUCENT:WERSJA` removes a pin of a set in the making, and without
  `--pin` the whole set; the files stay in the store. A download pins what it leaves
  too: `archiwista jobs start --kind download … --plan ZADANIE --pin PROJEKT --pin-group
  ZESTAW` writes, when the job succeeds, a new closed set of the plan window with the
  files it fetched and the versions the store holds at the plan's other positions
  (`--pin-open` leaves it in the making; `--pin-add` adds the calls and their files to
  the set in the making `ZESTAW`); a job that ends `partial` pins nothing, and a taken
  name, a closed set, another producer or another store is refused before the download
  starts. In the web: "Dodaj do projektu…" on the catalog's result, a coverage row of
  the map and a version on the file card pins the chosen versions (those the filters,
  or the year chosen on the map, show; the window counts them) into a new set of a
  project the session may change ("Nowy zestaw", for example "2024") or adds them to a
  set in the making ("Zestaw w budowie"); on the project's card "Odepnij" removes a pin
  and "Usuń zestaw" a set, each asked first. The plan window's option "Dodaj do
  projektu" names the project and a new set ("Nowy zestaw", with "Zostaw w budowie" to
  keep it open) or a set in the making ("Zestaw w budowie"); the download's result in
  the top bar then says what was pinned and what was not.
- **The jobs of a project** (the card's buttons; at the terminal):
  `archiwista project verify --project PROJEKT [--group ZESTAW …]` hashes each pinned file in its
  store without the network (`ok`, `corrupt`, `missing`, `content_match` when another
  version of the slot holds the same content, `no_store`); `project compare --project PROJEKT
  [--group ZESTAW …]` asks the source and compares each pin by its slot (`current`, `newer`,
  `missing`, `removed`, `unverifiable`, `check_failed`, `not_checkable` for a version
  whose command the producer cannot rebuild), listing positions without a pin;
  `project repin --project PROJEKT --group ZESTAW` downloads the source's newer versions of one set in
  the making (a closed set is opened first) with its calls as written, `year` and every
  other option kept, and pins them only when every call succeeded (an unchanged pin
  keeps its time and author); `project restore --project PROJEKT [--group ZESTAW …]` downloads the
  missing pinned versions again (`restored`, `content_match`, `not_restored`,
  `not_restorable`) and never changes the file. No set named is every set. With
  `--plan ZADANIE` a re-pin or a restore confirms the plan of a `project compare` of its
  sets, as the card's plan window does: it is refused when that check has no plan or
  checked other sets, or when a set changed since (`plan_mismatch`: check again), and
  the job still asks the source again. Anyone who sees the project verifies and checks
  it; a re-pin and a restore need the owner or an administrator and the right to write
  the stores. One job of a project runs at a time; each follows the job in the
  foreground and exits `0`, `10` (partial), `11` or `130`.

![Project card with a pinned version, an export and the own-data section](../src/archiwista/web/guide/09-project.webp)

- **The list** of projects shows each project's name and description, the store of
  each producer whose versions it pins ("żaden magazyn z ustawień" when the file names
  a directory that no configured store has), its groups (and how many are in the
  making), the pinned and the missing versions and when its file was read. A file
  broken by hand, or of a newer Archiwista, is listed with the reason and not used.
  Hidden projects are not visible.
  "Nowy projekt…" takes the project's directory in a project directory of the settings
  (made when missing), a name (empty: the directory's), a description and, optionally,
  an area file (GeoJSON, GeoPackage or a zipped Shapefile, kept as an area and copied
  into the project's `areas/`); Archiwista writes `archiwista-project.json`, and the
  person who created the project owns it. A directory outside the project directories
  is refused at its field.
- **The project card** shows the project's directory (to copy), the store of each
  producer, its area with the state of the area file ("Pokaż na mapie", "Pliki obszaru
  w Katalogu" and the count of the store's files in the area when it is in order; the
  map, the Katalog's area filter and "Obszar polecenia" offer such an area too), who
  created it and when, its problems with how to fix them, and its groups of
  pinned versions in the file's order: each with its state ("w budowie" or closed) and
  where its versions came from (a plan of a producer, with its commands to copy, or the
  store, with where they were chosen) and its versions with their state ("w magazynie",
  "brak w magazynie", "inna treść niż przypięta") leading to their file cards.
  "Zmień…" changes the name, the description, the area (a new file, or none) and the
  store of a producer's pins; "Udostępnij…" (share) opens the project's sharing screen
  (see "Projects in a team" below). Both are the project owner's or an administrator's:
  for anyone else they are disabled and the card says why.

- **The data folder** is `<project folder>/data/` by default (`dane/` in a project not
  yet moved to the English names); the project's owner or an administrator can point
  to another folder on the sharing screen ("Folder danych własnych"; an empty field
  brings back the default one). Its scan only reads files. A folder inside the project
  folder, the default one too, that a symbolic link
  leads out of the project is not read: the card names the problem. Own data is
  on the map and in the project card, outside the `/slots` catalog of the store.
- **Working file and snapshots:** the card gives metadata, a preview and the
  history; "zmieniony od migawki z …" (changed since the snapshot of …) means the
  content differs from the last saved version. First look at the plan of the
  snapshot (estimated size and any obstacle), then "Zrób migawkę" (make a
  snapshot). The permission `project.write` belongs to the owner of the
  project or an administrator; viewing a project is not enough. A consistent
  GeoPackage snapshot holds the committed changes even when an editor is open.
  The same content twice does not duplicate a version. Snapshots lie in
  `<data folder>/.versions/` (`.wersje/` in a project not yet moved), each with
  `snapshot.json` in the open format `archiwista-snapshot/1`;
  Archiwista does not delete them.
- **"Pobierz plik"** in the card of an own file saves the version chosen on
  its timeline, the working file or a snapshot, under its name; "Pliki
  zestawu" (the files of the set) in its metadata saves each file of a
  Shapefile or a MapInfo TAB by its name. Whoever sees the project may
  download its files; a file missing from the disk and a snapshot that is not
  valid cannot be downloaded, and the action says why.

![Own file with a saved snapshot on its timeline](screenshots/current/own-snapshot.webp)
![Working file marked as changed since the last snapshot](screenshots/current/own-changed.webp)

## Fan, Timeline and Comparison

![Fan with the local layers for two years](screenshots/current/fan.webp)

After you choose an area and a product, open the "Wachlarz" (Fan): the cards
of successive years or campaigns hold the preview of the local sheets, the
newest on top. The chosen layer shows in full and on the map. For own data the
Fan shows the working file and its snapshots. The "Oś czasu" (Timeline) shows
the years with data and their local coverage of the area; the choice of a year
is shared by the map, the Fan and the page address. A missing year does not
mean the producer has no such product, only that this layer is not local.

![File Catalog timeline of local terrain-model versions](screenshots/current/file-timeline.webp)

"Porównaj" (compare) sets the metadata of two versions, own files or
snapshots side by side (object differences are not computed). You can view two
previews with the curtain, by cross-fading or side by side; this is a visual
comparison and changes no data. The strip of sources under the maps gives the lines
the terms of both versions' providers require (every line in „Źródła i warunki”),
and „Eksportuj CSV” puts them in full in the table's last two columns, `attribution`
and `terms_notice`, a line a cell from the first row down; the file is
`archiwista_comparison_<a>_<b>.csv`, the sides' titles in lower-case ASCII with `-`
between their words (`NMT · 2020` as `nmt-2020`, Nogat DEV-19.21).

![Curtain comparison of two terrain-model versions and their metadata](../src/archiwista/web/guide/06-comparison.webp)

## Store

![Store status, scan controls and usage by product](screenshots/current/store.webp)

- **State:** available, unavailable (since when) or not yet scanned; local disk
  or share; the last full pass, the content of the index, the last scan with
  its executor, the last full scan, the version of each data source and the local
  index.
- **Buttons:** "Odśwież" (refresh) is an incremental scan (changes only);
  "Pełny skan" (full scan) covers the whole store, also files removed or added
  by hand in known version folders, and gives a file of one unit drawn as a rectangle its
  unit's boundary from the store's PRG or RUIAN package; "Uzupełnij obrysy jednostek"
  (complete unit footprints) fetches the TERYT and KU boundaries the store does not hold from
  the network, for files without a footprint and for those still drawn as a rectangle
  (unavailable in offline mode). The progress of the job shows in this view
  and in the status bar. The three are an administrator's: others see them
  disabled with the reason, and the server scans by itself on its schedule.
- **Usage by product:** every version counted once, without links and repeated
  content.
- **Non-current and unpinned:** versions that are neither current, nor in
  `full_sheet/`, nor pinned in projects, and how much space removing them would
  free. Archiwista deletes nothing; the report serves a decision.
- **"Polecenia producenta"** (producer's commands): the commands that write the
  store of a producer whose data no area chooses (Obserwator's `store sync`: the
  IMGW-PIB archives are files of the whole country) with their options. With
  Obserwator 3.10.0, `store sync` offers `last_years` (`--last-years`: this year and
  the years before it, this many in all) in place of `years`, so that a call made
  again, such as an entry of „Harmonogram”, names no year that goes stale.
  "Zaplanuj…" checks the call against this store and opens the plan window, as on the
  map. When a plan is kept, the run passes that plan instead of `last_years` and the
  other selection options the producer excludes beside a plan.
- **Store problems** with a repair description (and the file card when they
  concern a file), and the **projects** that use the store.

![Producer command selection for Obserwator archives](../src/archiwista/web/guide/05-producer-command.webp)

## Jobs

![Job queue with scans, previews, project verification and a snapshot](../src/archiwista/web/guide/07-jobs.webp)

"Zadania" (jobs) has two tabs, and the address keeps the one open (`tab`). "Kolejka i
historia" (queue and history) lists the background jobs of the server, newest first:
scans, plans and downloads, the jobs of projects, previews. In a team it lists everyone's
jobs, and the number next to "Zadania" in the navigation counts the running ones.
"Harmonogram" (schedule, below) lists the downloads the server starts by itself.

- **Filters** "Wszystkie" (all), "Trwa" (waiting or running), "Błędy" (failed,
  partial or interrupted) and "Moje" (yours, also those of your agents); the
  address keeps the filter.
- **A row:** the state, the kind and what the job works on (the producer's
  command and the store, the project), who started it ("Ty" for you, a person's
  name, "… (agent)", "harmonogram" for the scheduler), the progress "3 z 7" while
  it waits or runs, else when it ended, why it failed, and the positions another
  download fetched for it ("2 pozycje pobiera olga (zadanie …)": none is
  downloaded twice).
- **"Anuluj"** (cancel) stops a waiting or running job; whoever started it and
  administrators have it. What is done stays.
- **"Ponów"** (retry) runs a job that did not succeed again, as a new job of your
  session with the same parameters, also one "przerwane" (interrupted) when the
  server stopped. Retrying a download, or a project's download or repin, needs
  "zapis do magazynu" (the role `store_writer`), and retrying a store's scan, its
  unit outlines, a link check or the scan of every project's data folder needs an
  administrator; without it the button is disabled with the reason. The scan of
  one project's data folder anyone who sees the project retries, within the
  limits of a person's scans.
- **"Szczegóły"** (details) follows the job: its progress, the notices of its
  producer (for example the positions another person's download fetches) and its
  summary or failure. **"Dziennik"** (log) shows the end of its log, the standard
  error of its worker (in English).
- **A job of a project you do not see** shows only its kind with "bez dostępu"
  (no access), who started it and its progress, and nothing opens.
- The list is read again every 2 seconds while a job waits or runs, else every 15
  seconds, and only while the page is visible. "Pokaż starsze" (show older)
  extends it to at most the 200 newest jobs; older ones are listed by
  `archiwista jobs list` and `GET /api/v1/jobs`.

### Schedule ("Harmonogram")

![A paused download schedule entry with the administrator's actions](../src/archiwista/web/guide/08-schedule.webp)

The tab "Harmonogram" (`/?view=jobs&tab=schedule`) shows the download schedule: the
downloads the server starts by itself at set times, each as a download job of the
scheduler ("harmonogram" in the list of jobs). The schedule lives in one place, the tables
`[[schedule]]` of the server's `config.toml` ([A-ADR-065](decisions/0065-download-schedule.md)): the tab reads them, and a change
made in it writes the file back at once, applied without a restart and recorded in the
action log (`schedule.update`). Obserwator 3.10.0's regular downloads are such entries, one
`store sync` call each, which its `docs/USAGE.md`, "Timers", lists ("Updating to 0.8.0"
above).

- **A row:** the entry's name (its id one click away), the producer's command line (and
  the store when the entry names one), when it runs in words, such as "codziennie o 00:30
  (UTC)" (the `OnCalendar` expression one click away and in the tooltip; "po zakończeniu
  „…”" when it waits for another entry's run), its last run with the time and the state of
  its job ("ręcznie: …" for a run a person started; "Szczegóły" follows that job), its next
  run in your computer's time and its state: "zaplanowany" (scheduled), "wstrzymany"
  (paused), "w kolejce" or "trwa" (a run waits or runs), "czeka" (due, waiting for the
  entry it runs after), "błędny" (a run would be refused now; the reason and its fix stand
  under it) or "bez dalszych uruchomień" (no further runs). A run the scheduler could not
  start (offline mode, a store that is gone) is named under the state until a run starts.
- A run of the schedule that failed is made once more an hour later, unless the entry's next
  time comes sooner. The alert command runs after the second failure, not after the first;
  when the second try cannot start, or the entry is paused, removed or given another time
  meanwhile, it runs then.
- The tab says when an alert command is configured (`[schedule_alert]`), and is read
  again as the queue is: every 2 seconds while a run waits or runs, else every 15 seconds.
- **Changing the schedule is an administrator's** (the role `admin`, permission
  `schedule.manage`); anyone else sees the table only. "Nowy wpis" (new entry) opens the
  form, and each row has "Uruchom teraz" (run now: the entry's run as your download job,
  so it needs both the role `admin` and "zapis do magazynu", the role `store_writer`; the
  tab says so to an administrator who lacks the second or while offline mode is on; the
  scheduler starts none beside it), "Wstrzymaj"
  and "Wznów" (pause, resume: the entry stays in the file with `enabled = false`),
  "Edytuj" (edit), "Sprawdź" (a plan of what a run would download now, asked of the source
  without downloading anything; it is no run of the entry) and "Usuń" (remove, after a
  question; the entry's runs stay in the list of jobs). The job started, or the refusal
  (offline mode, a run of the entry still waiting or running), shows under the entry.
- **The form** of an entry: its id (fixed once the entry exists) and name; the producer
  and one of its commands that work on a store and have a plan, with the command's options
  as fields, or a line pasted into "Wklej polecenie producenta" and read by "Wczytaj"; the
  store ("domyślny": the first store with a directory of the producer); when, as a pattern
  ("Codziennie o …", "Co tydzień w … o …", "Co miesiąc dnia … o …", "Co godzinę o minucie
  …") with "czas polski" (Europe/Warsaw) or UTC, which writes the `OnCalendar` expression,
  or any expression typed ("Własne wyrażenie"), previewed in words with its next three
  runs; "Po zakończeniu wpisu" (wait until another entry's run ends), "Nadrób pominięte po
  starcie serwera" (`catch_up`: after a time missed while the server was down, run once at
  its start) and "Włączony" (enabled). The server checks an entry against the producer's
  catalog without the network, as a job would; a refusal shows at its field, and nothing
  is written.
- **By hand:** an administrator of the computer may edit the tables `[[schedule]]` of
  `config.toml` directly; `archiwista schedule reload` checks the file's schedule and has
  the running server read it again, and `archiwista schedule list` prints the entries with
  their next and last runs.

## Action log

![Action log filtered to one day, with project changes by the test administrator](../src/archiwista/web/guide/13-log.webp)

The action log (v0.4) records who did what, when and from where: changes of
accounts, groups, sharing and settings, the jobs people start, cancel or retry,
file downloads, refused requests, the deletion of entries older than
`action_log_retention_days` (365 days by default) and the exports of the log. Only
administrators read it, in "Dziennik" (action log) at the bottom of their
navigation; anyone else who opens it gets the refusal, which the log records.

Request-rule refusals appear as "odmowa żądania" (`request.refused`, filter
"Reguły żądań"); their details name the reason. Rejected tokens and proxy
sign-ins appear as failed sign-ins. Repeated refusals of the same reason
are recorded at most once per person (or unauthenticated client address) and
action per minute. A request with no session cookie is not itself an audit
event. Passwords, tokens, cookies and raw request addresses are not recorded.

- **The table** shows 50 entries a page, newest first: when, who (an account,
  "… (agent)", "harmonogram" for the scheduler, "niezalogowany" before a
  sign-in), the action, what it was about, the outcome and the client's address
  ("terminal" for the owner's commands). "Dalej" (next) and "Wstecz" (back) page
  through it; the line under the table counts the entries the filters select and
  says after how many days entries are deleted.
- **Filters** "Kto" (an account; Enter applies it), "Działanie" (a group of
  actions, such as "Odmowy" for the refusals), "Wynik" (outcome) and the days
  "Od dnia" and "Do dnia" (both included); the page address keeps them.
- **A row** opens the state before and after the change, its details, the
  session, the kind of actor and the address.
- **"Eksportuj CSV"** and **"Eksportuj JSON Lines"** save every entry the filters
  select as a file, as `log export` writes it, named
  `archiwista_log_<UTC date>_<time>Z.<format>` (`archiwista_log_2026-11-21_143022Z.csv`).

At the terminal the owner of the installation reads and exports it:

```sh
archiwista log list --action permission. --start 2026-10-01T00:00:00+02:00
archiwista log export --format csv --actor marek.lis --output dziennik.csv
```

`log list` prints the newest entries (50, `--limit` up to 200; the next page is
`--cursor`) with how many the filters select. `log export` writes every entry the
filters select as JSON Lines or CSV for a spreadsheet, to standard output or to
`--output`, a file only you can read; a cell that a spreadsheet could take for a
formula begins with `'`. The filters: `--actor` (an account, `local` for the owner,
`-` before a sign-in), `--action` (a name such as `job.start`, or a group such as
`session.`), `--outcome` (`ok`, `denied`, `failed`), `--target`, and `--start`
and `--end`, both included, with a time zone. An export is itself an entry of the log.

## IMGW stations

A product of Obserwator chosen on the map („Stacje hydrologiczne”, „Stacje
meteorologiczne” or, from 0.4.0, „Stacje hydrogeologiczne”) shows its stations in place of
outlines. The shape of a point is the
station type: a triangle for a water gauge, a square for a climatological or synoptic
station, a circle for a precipitation post, a diamond for a groundwater station of ČHMÚ
(„stacja hydrogeologiczna: otwór obserwacyjny” or „…: źródło”; brown in the legend and the
lists). Its colour and fill are the coverage of
the variable chosen in "Kolor punktów" in the bar (green solid "ciągły", orange solid
"luki", orange half "częściowy", grey hollow "brak danych", grey dashed "nieznane");
the legend names each, and the tooltip of a point gives the label of every variable.
The panel chooses the dataset ("Zbiór danych"), whose coverage colours the points (a
station without a series of it, from a catalog downloaded alone for instance, is "brak
danych"), the types of meteo stations and
whether the stations on an area's boundary count. Stations far apart at a low zoom
form a neutral cluster with their count, which zooms in on a click; stations at one
position spread around it until the next click or `Esc`. "N bez położenia" in the bar
opens the Catalog with the stations that have no position; a click on a point opens
the station card (below). While stations are drawn, the strip of sources under the map
gives the lines the terms of their providers require ([A-ADR-055](decisions/0055-provider-attribution.md)): for IMGW-PIB its
source and the mark of processing, for ČHMÚ „Źródło: ČHMÚ, CC BY 4.0”; „Źródła i
warunki” opens every line (ČHMÚ's full credit with what was done) and the links to
the terms (for IMGW-PIB „Regulamin danych IMGW-PIB”, and for the positions „Regulamin
serwisu hydrologicznego IMGW-PIB”). With the Catalog beside the map, its lines join
the Catalog's strip.

![Hydrological stations in Poland and Czechia with their coverage legend on OpenFreeMap](screenshots/current/station-map.webp)

In the Catalog such a product lists its stations instead of files: a row per station
with a line per variable of its series (the symbol with the fill of its coverage, the
label and the full years), the code and provider, the river with its hydrographic code,
and the location: its source, or why the station has none. The stations with a
position come first; "Bez położenia" is the last group, folded when more than 50
stations have a position, open when the map's counter leads there, and its rows never
lead to the map. "Wzdłuż rzek" (the default) and "Nazwa" order the list, and the search
field finds a part of a name or river or the start of a code. The filter panel adds
the dataset, the station kind or meteo types, the river code with "z dopływami", active
or historical stations, a variable, the coverage chips of each variable with its least
full years, the range of the labels and "Lata: hydrologiczne / kalendarzowe": the
choice goes into the address and is remembered for hydro or meteo data in the
person's preferences. "Ukryte przez filtry pokrycia: N" above the list counts the
stations the coverage chips hide. Enter or a click opens a station's card; M or the
row's map button shows a station with a position on the map; the arrows, Home and End
move through the rows, and Enter on "Bez położenia" folds it. The strip of sources
under the list gives the lines of the stations of every page read, as under
the map.

![Hydrological stations in the Catalog, with series coverage and filters](screenshots/current/station-catalog.webp)

"Oś czasu" beside "Lista" shows the same stations, with the same filters, as years:
the stations of one dataset (the one chosen in the panel, else the product's first),
a row per station with the years of one variable ("Wiersz stacji", the same choice as
"Kolor punktów" on the map), which Enter, Space or a click beside its name expands into
a row per variable; a click on the name, or K, opens the station's card. A year is
green when every unit of it has a value, a lighter green the fewer units have one, a
grey hollow box when its known units have none and a grey dashed outline when not
every unit of it is known (not a gap); the legend names each. The column headers say
the numbering of the years ("r.h. 2024 (2023.11.01–2024.10.31)" or "2024
(kalendarzowy)", the switch "Lata" in the panel), and the tooltip of a year gives its
units, the known ones and those with a value, the variable's label and its longest
gap. The arrows move by year and row, Home and End to the ends of a row.

![Station coverage timeline with columns for hydrological years](screenshots/current/station-timeline.webp)

The station card opens over the view (`station=<store>/<provider>/<code>` in the
address; `Esc` closes it): the station's type, river with its hydrographic code and
code, its provider and state, the switch "Lata" (as in the Catalog's panel: it
renumbers the labels and goes into the address), the location with its source, the
catalog's date and the uncertainty, or why it has none, and for a water gauge of
IMGW-PIB "Strona stacji IMGW", a link to its page on hydro.imgw.pl. "Pokaż na mapie"
opens the map on a station with a position and "Kopiuj ścieżkę pliku" copies the path
of its series file (the person's own first, as on the file card). "Pokrycie" gives
each variable of each series with its label, full years and longest gap; the tabs
"Wykres" (the default), "Metadane" (the catalog's facts), "Pochodzenie" (each series
version with the station's file, its SHA-256 and the series index, and the catalog
version) and "Szczegóły techniczne" (the API's answer) follow. At the card's foot,
outside its scrolling part, the strip of sources gives the lines the terms of the
station's provider require, with those of the chart; „Źródła i warunki” opens every
line and the links to the terms (for a position of IMGW-PIB the hydrological
service's terms too), with „Kopiuj atrybucję”.

![Station card with location, coverage and metadata](screenshots/current/station-card.webp)

Weekly and hourly series (0.4.0, Obserwator 3.2.0): ČHMÚ's weekly groundwater readings
and the hourly series of IMGW-PIB and ČHMÚ (`pl.imgw.hydro_subdaily`,
`cz.chmu.hydro_subdaily`) have their coverage on the card, in the Catalog and in the
Timeline, counted in weeks (Monday to Sunday; a week belongs to the year of its Monday) or
in UTC hours. An hourly series gives its first and last values as „wartości RRRR.MM.DD
GG:MM UTC–…” and its gaps in UTC hours („2026.09.15 06:00–11:00 UTC”); its label is
„nieznane” while its months do not fill a year, as for any series whose years are not
wholly known. Obserwator keeps such a series as one version per month, and Archiwista
joins the months into one series: „Pochodzenie” names the months in the row „Miesiące
szeregu” and gives the file and the series index of the latest month. Groundwater
stations show „rzędna zwierciadła wody” [m] and „wydajność źródła” [l/s] (`H_asl`,
`spring_yield`), and their years follow the year type remembered for meteorological data.
Neither kind of series has a chart in Archiwista: „Wykres” draws the station's daily,
monthly and annual series, also when the address names an hourly or weekly one, and the
comparison of such a series shows the server's refusal (Obserwator's interface draws the
hourly chart).

"Wykres" draws one variable of the station's series, or two with "Druga zmienna" (a
second unit gets the right axis). It opens on the whole period the variable's label
counts (its known days): one longer than the plot has pixels is simplified to the
least, mean and greatest value of each interval (a band under the mean line; the
note says "wykres uproszczony: min./śr./maks. z N dni"). The chart is Nogat's chart of
every GUI of the ecosystem ([A-ADR-060](decisions/0060-charts-are-nogats-kit-chart-module.md)): drag over the plot to select days, hold Ctrl and
turn the wheel (or pinch a trackpad) to zoom around the cursor, hold Shift and drag (or
drag with the middle button) to move; the wheel alone scrolls the page. Focused, `+` and
`−` zoom, the arrows read the values and move the range a quarter on past its edge, `Home`
and `End` go to the first and last value. On a phone one finger scrolls the page and reads
the values, two fingers zoom and move. Under a zoomed chart "−", "+", "Cały zakres" and
the range shown; before a zoom a lone "+". A range of no more days than the plot has
pixels shows each day's value, and the range goes into the address (`from`, `to`); `0`, a
double click or "Cały zakres" shows the whole period again. A gap breaks the line and
is a grey band: the bands are the gaps the label counts in the card's year type, so
"luki 92%" shows its 92%; a day without a value outside them (not known, or outside
the label's years) has no band.
Dots are the extremes the provider published and a diamond an accumulated sum; the
readout under the pointer gives the days and each value, and the line under the chart
what it cannot: a gap, the provider's extremes of those days with their dates, an annual
extreme's days and half-year. The lines of the series' provider join the card's strip of
sources.

![Daily water-level chart on a station card](screenshots/current/station-chart.webp)

"Porównaj z…" in the chart's toolbar opens the comparison of stations with this station
and the chart's variable and range. In the Catalog's list of stations the button at the
end of a row, or `P` on a row, chooses up to five stations; "Porównaj" compares them.
Each station is a panel, one above another, the dates under the last one, all with the
same range and interval: a range chosen in any panel (a selection, Ctrl with the wheel,
the keys) shows in all, and `0` or "Cały zakres" shows the whole period again. A panel
zooms only into days that hold four of its own values. A station without the series or the
variable keeps its panel with "brak danych". "Zmienna" switches the variable, "Dodaj
stację" finds another station with a series of the dataset by name, river or code (five
at most), and the table below gives each station's facts as on its card, followed by
the strip of sources, with „Kopiuj atrybucję” in the window that „Źródła i warunki” opens.

![Water-level charts of two stations on a common time axis](screenshots/current/station-compare.webp)

The command line and the API (`GET /api/v1/stations`) show the stations and the
coverage of their series from the index while Obserwator is installed:

```sh
archiwista stations list --dataset pl.imgw.hydro_daily --coverage Q:continuous --min-complete-years Q:30
archiwista stations list --area-id OBSZAR --no-boundary
archiwista stations list --location none
archiwista stations list --query raba --sort name
archiwista stations show --station 149190310 --years 1951-2025
archiwista stations timeline --dataset pl.imgw.hydro_daily --river-code 2138 --river-scope tributaries
archiwista stations series --station 149190310 --variable Q --start 1981-01-01 --end 1983-12-31
archiwista stations compare --station zespol/IMGW/149190310 --station zespol/IMGW/149200090 --dataset pl.imgw.hydro_daily --variable Q
archiwista stations datasets
archiwista stations handoff --station 149190310 --variable Q --resolution annual > archiwista_handoff_raba.json
```

`stations list` prints each station with the label of every variable of its series
("Q: luki 3% · najdł. 1981.06.02–1982.12.31"; a station has no single label) and the
counters of the whole result: with a location (and of them on the area's boundary,
closer to it than the uncertainty of their location), without one (counted after the
filters, never placed in an area) and hidden by a coverage filter. Its options are
the parameters of `GET /api/v1/stations` (`archiwista stations list --help`):
`--coverage` and `--min-complete-years` need `--dataset`, `--years` and `--year-type`
set the range and the numbering of the labels, and the next page is `--cursor`.
`stations show` is the card of a station: its facts, its location with the source and
the uncertainty, and each series with its file and every variable labelled. A code
that two stores or providers share needs `--store` and `--provider`. `stations
datasets` names the datasets with station
series: each with the producer's name, provider and family, the version of its series,
the years of its labels by default and its variables with their units (`--dataset`
and `--variable` take them). `--meteo-kind` (repeatable: `synoptic`, `climate`,
`precipitation`) keeps the meteo stations of those kinds. The list goes along rivers
(the river's hydrographic code, so a tributary follows its river, then the station's
place on the provider's list, then the name); `--sort name` orders it by name. `--query`
finds a station whose name or river contains the text, whatever the case of the
letters, or whose code begins with it. `stations timeline` is the Timeline of a page
of the stations of one dataset (`--dataset` is required, the other options are those
of `stations list`): under each station a line per variable with a character for
each year of the range (`█` a value in every unit, `▒` with gaps, `·` without a
value, `?` not known) and its label. `stations series` is the chart of one or two
variables of a station's series (`--variable`, once or twice; `--dataset` when more
than one series has them): the range with its days, each unit's value up to
`--max-points` units (2000 by default) or else the least, mean and greatest value
of intervals ("uproszczony, min./śr./maks. z 14 dni"), each variable's points with a
value, the gaps its label counts in `--year-type` and its markers (an accumulated
sum, an extreme IMGW published). A series of months gives per variable the month's
minimum, mean and maximum as published. `stations series --station KOD --resolution annual`
prints a line a hydrological year with the annual maximum and minimum Archiwista
finds in the half-year characteristics (the greater of the winter and summer
maxima, the lesser of their minima), their days, half and occurrences, and
„niepełny rok: brak półrocza …” when one half has no value. `stations handoff --station KOD
--variable Q` writes the variable's daily values, and with `--resolution annual` its
annual maxima of complete hydrological years, as a hand-off to Hydrolog
(`nogat-handoff/1`, [A-ADR-052](decisions/0052-station-series-to-hydrolog.md)); without `--start` and `--end` it runs from the first
value to the last (the first and last year with a maximum), not over the years of the
archive before them. The same document comes from „Do Hydrologa” under the
chart of the station card (choose „Dane” and „Zmienna”, then „Kopiuj do Hydrologa” or
„Plik przekazania”, which saves `archiwista_handoff_<subject>.json`, the subject in
lower-case ASCII with `-` between its words, Nogat DEV-19.21), and Hydrolog's
„Statystyka przepływów” opens it with „Wczytaj z Archiwisty”. Where the browser
cannot copy (an address `http://` on the network, not `127.0.0.1`, or a refusal) the
text appears selected in a field under the buttons: press Ctrl+C, then „Wklej ze
schowka” in Hydrolog. With Hydrolog in the menu „Aplikacje” the note links „Otwórz
Hydrologa”. The buttons, the file and the copy are those of every GUI of the
ecosystem (Nogat's kit, [A-ADR-054](decisions/0054-nogat-gui-kit.md)). `stations compare` compares one variable of 2 to 5
stations (`--station MAGAZYN/DOSTAWCA/KOD`, repeated) in one dataset over one range
(by default every known day of the variable at those stations): the range once, then
each station with the variable's label and full years and its chart as `stations
series` writes it, or "brak danych" for a station without it;
`--json` gives the points. Without Obserwator each refuses with the repair command
`pip install "archiwista[obserwator] @ git+https://github.com/Daldek/Archiwista@v<version>"`,
the tag of the running version. The text of `stations list`, `timeline`,
`show`, `series`, `compare` and `datasets`, and of `archiwista slot find`, `version show`,
`version compare`, `project list` and `project show`, ends with „Źródła danych i warunki korzystania:”
and the lines the terms of the data's providers require; `--json` gives them as `attribution` and
`terms_notice`, and the hand-off carries them too.

## Session

In local mode (a team server: below) Archiwista works only on this computer
(`127.0.0.1`) and shows nothing without a session. The session expires after
24 hours without use and ends when the server stops; the screen "Wymagana
sesja" (session required) then appears. A new session is opened by the address
`archiwista serve` printed on its terminal or a new address from `archiwista token create`. Another
browser tab gets its session from an open Archiwista tab.

## Team server

Team mode (v0.4, [ADR-046](decisions/0046-team-sign-in-sessions-and-tls.md)) lets the people of a local network use one Archiwista.
It is an explicit setting, the table `[team]` of `config.toml`, which the server
reads when it starts: edit it while the server is stopped ("Ustawienia" neither
shows nor changes it) and check it with `archiwista doctor`.

```toml
[team]
enabled = true
origin = "https://archiwista.example.org"       # the address people open: https, host, port
tls_cert = "/etc/archiwista/tls/fullchain.pem"  # TLS in Archiwista: both files or neither
tls_key = "/etc/archiwista/tls/privkey.pem"
# trusted_proxies = ["127.0.0.1"]               # or behind a reverse proxy with TLS
```

Every request comes over TLS and every answer carries
`Strict-Transport-Security: max-age=31536000`; `Host` must be the host of
`origin` and the session cookie is `__Host-archiwista_session` (`Secure`).
`archiwista serve` prints `origin` on a terminal (its
lifecycle record `start` on standard error names it anyway) and issues no
startup address. It refuses to start (exit 2) when team mode is off and `--host`
is not `127.0.0.1` (`host_refused`), without TLS files and trusted proxies
(`tls_required`), with files that do not load as a pair or an encrypted key
(`tls_unusable`), behind proxies on `0.0.0.0` or `::`
(`proxy_bind_wildcard`) or, when every proxy is on this computer, on an address
that is not a loopback one (`proxy_bind_not_loopback`), and without an enabled
administrator who can sign in (`team_no_admin`: one with a password that has not
expired, or any enabled one when `proxy_user_header` is set; see "The first
administrator and passwords" below). `archiwista doctor` names the administrators
who can sign in.

**TLS in Archiwista.** Give the certificate chain (PEM: of the company's
authority, or a public one for a name the computers resolve) and its private key
without a passphrase, readable by the server's account only (`chmod 600`; a
credential of systemd, `LoadCredential=`, keeps the mode systemd gives it), then
for example `archiwista serve --host 0.0.0.0 --port 8443` with `origin =
"https://archiwista.example.org:8443"`. The server speaks TLS 1.2 or newer, and in
TLS 1.2 only ciphers with ECDHE and AEAD (AES-GCM, ChaCha20-Poly1305), which
every current browser offers.

**Behind a reverse proxy.** The proxy ends TLS and passes the requests to
Archiwista over plain HTTP. `trusted_proxies` names the proxy's addresses
(addresses, or networks of at most 256 addresses) and `--host` the address the
proxy connects to, `127.0.0.1` when it runs on the same computer. The proxy keeps
`Host` (Archiwista never reads `X-Forwarded-Host`) and sets `X-Forwarded-For`
and `X-Forwarded-Proto`; Archiwista believes them only from a trusted proxy,
takes the person's address from the right-most `X-Forwarded-For` address that is
no trusted proxy, and answers a request from any other address with `403
proxy_required`.

What the proxy must do:

- pass `Host` as the browser sent it, with its port;
- set `X-Forwarded-For` to the address it was asked from and `X-Forwarded-Proto` to
  `https`, in place of what the client sent;
- take request bodies of 60 MB (area files have up to 50 MB);
- pass every answer on at once, without buffering: job events are Server-Sent Events;
- keep no log of its own that names the clients (Nogat DEV-12.8).

**A share for stores and projects.** Mount the SMB 3 share on the server with the Linux
CIFS client; when the share is encrypted (the option `seal`, or a share that requires
encryption), also give `rsize=1048576,wsize=1048576`, for example the options
`vers=3.1.1,seal,rsize=1048576,wsize=1048576` beside your others. At the client's default
of 4 MiB the kernel encrypts each request in one contiguous buffer of 64 KiB, which it
cannot always find when the server is busy and its memory fragmented: it then refuses the
write, `close()` of the file fails with `[Errno 12] Cannot allocate memory`, and so does
the producer's call (the kernel log shows `page allocation failure: order:4` in
`crypt_message`; seen on Linux 6.12, and later kernels allocate the same way). At 1 MiB
the buffer is 16 KiB, for which the kernel reclaims memory instead of refusing. The error
does not come from a memory limit of the server's unit: under systemd's `MemoryMax` the
page cache of the files the server and its jobs write and read keeps the unit at the
limit, and the kernel reclaims it as they need memory. Keep the unit's `TMPDIR` on a
local disk, not a tmpfs: Kartograf unpacks a BDOT10k package there before it copies the
result into the store, and a tmpfs keeps its files in the unit's memory, which the kernel
cannot reclaim, only swap out.

**The first administrator and passwords.** The first administrator is created at the
server's terminal, never on a page of the network: `archiwista users add --id anna.nowak --name
"Anna Nowak" --role admin`, then `archiwista users password --id anna.nowak` (typed twice
and not shown; `--stdin` reads one line, for a script). A password has 12 to 1,024
characters of any kind; it may not be the account's identifier or name, nor one of
the 3,000 most common passwords, and nothing forces a periodic change. An
administrator gives a person a temporary password: the server generates one, shows
it once and keeps only its hash (`POST /api/v1/users/{id}/password`), or `archiwista
users password --id ID --temporary` takes a typed one. It is valid 72 hours and is changed
at the first sign-in, to another password: a change never keeps the current one.
Setting a password ends every session of the account.
`archiwista users list` shows each account's password as `none`, `set`, `temporary`
(with its end) or `expired`. `archiwista users disable --id ID` switches an account off
(it acts nowhere and its sessions end) and `users enable --id ID` on again. The last
administrator who can sign in (enabled, with a password that has not expired, or
through the proxy of `proxy_user_header`) cannot be disabled, removed or lose the
role (`last_admin`): give another such account the role `admin` first.

**Accounts in the browser.** An administrator manages the accounts in "Konta"
(accounts), at the bottom of the navigation, which nobody else sees (its routes answer
`403`). The list shows each account's roles, groups, password (`brak`, `ustawione`,
`tymczasowe` with its end, or expired) and state. "Nowe konto" creates an account and
opens its card, where "Ustaw hasło tymczasowe" shows the generated password once, with
its end and the copy button; give it to the person, who changes it at the first
sign-in. The card also saves the roles (they count from the person's next request),
"Zakończ sesje" ends every session of the account and its agents, "Wyłącz" and "Włącz"
switch it off and on, and "Usuń…" removes it after a confirmation. A refusal, such as
that of the last administrator, shows at its control.

![Accounts with roles, password status and account controls](screenshots/current/accounts.webp)

**Groups in the browser.** "Grupy" (groups), beside "Konta" and for administrators only,
lists each group with its name and members. "Nowa grupa" takes the group's identifier,
name and members; "Członkowie…" checks and unchecks the accounts of a group, which
count from each person's next request; "Usuń…" removes a group after saying that its
members stop seeing the projects shared only with it. A project is shared with a
group on its sharing screen.

![Groups view with member counts and group controls](screenshots/current/groups.webp)

**Projects in a team.** Every person, or their agent, creates projects in the project
directories of the settings where no project is yet, and owns them; a new project
starts at the visibility of the setting `default_project_visibility`. A directory
that already holds a project — shared before, scanned or only just made by a
producer's program — is changed by its owner or an administrator only, so nobody takes
over a colleague's project. "Udostępnij…" on the project card opens "Udostępnianie"
(sharing) for the owner and administrators; others see it disabled with the reason. It
shows the owner, with "Przekaż…" to give the project to another account; who sees the
project: "wszyscy" (everyone), "wybrane osoby" (chosen people, added with "+ osoba"),
"wybrane grupy" (chosen groups, added with "+ grupa") or "tylko właściciel" (the owner
only), while administrators see every project; and the project's data folder.
"Zapisz" saves only what changed, and a refusal shows at its field. The owner may give
the project another data folder only inside the project's directory (a link pointing
out of it counts as outside); an administrator may choose one elsewhere, away from the
stores and the folders of other projects. Anyone who sees a project may scan its data
folder ("Odśwież"), one scan of theirs at a time and each folder once a minute,
otherwise the answer says when to ask again; scanning a store, outlining its units and
checking its links are an administrator's, and the server scans by itself on its
schedule.

![Sharing the example project with a selected group](../src/archiwista/web/guide/12-sharing.webp)

**The sign-in page.** In the browser a team server opens "Logowanie" (sign-in): the
account ("Konto") and its password ("Hasło"; "Pokaż" shows what was typed), which the
browser's password manager can fill. Every refused account gets the same message,
"Nieprawidłowe konto albo hasło.", and during the wait after failures the page counts
it down. When the company's proxy names the person, "Zaloguj kontem firmowym" signs in
without a password. A temporary password opens "Zmień hasło tymczasowe" before
anything else: the current password and the new one twice, or "Wyloguj". "Otwórz instrukcję" opens the user guide in a new tab. When a
session ends elsewhere (a password change, an administrator, a restart of the server),
the page's next request leads back to the sign-in.

![Sign-in form after an incorrect password](../src/archiwista/web/guide/10-sign-in.webp)

**The account menu.** On a team server the person's name at the right of the top bar
opens the account menu: the name and account, the roles and groups of now, "Zmień
hasło…" (not for a sign-in through the company's proxy, whose password is changed
there), "Sesje…" (every session of the account and its agents, with the browser, the
address and the start; "Zakończ" ends one at once, "Zakończ pozostałe sesje" all but
this one), "Token dla agenta…" ("Wystaw adres" shows the one-time address of an
agent's session once, with "Kopiuj"; it acts with the person's roles), "Moje
ścieżki…" and "Wyloguj".

![Account menu with session, password, agent and path actions](../src/archiwista/web/guide/11-account-menu.webp)

**Own paths and preferences.** "Moje ścieżki…" keeps the person's path aliases, at
most 20: a prefix on the server ("Na serwerze", absolute, e.g. `/mnt/nas/`) and the
same place on their computer ("U mnie", e.g. `Y:\`). They change only the paths shown
and copied: the file card, the station card, an own file with its snapshot plan and
a project's data folder show the path through the first alias that holds it, the copy
button gives it, and the server's path follows under "Na serwerze". The server reads
files by its own paths, and no field takes a path through an alias. The aliases, the
base map chosen with the map's „Podkład mapy” and the remembered year types are each person's
preferences (`GET` and `PUT /api/v1/preferences`), the same in every browser the person
signs in from; in local mode they are the computer owner's, but there the browser keeps the
base map ([A-ADR-061](decisions/0061-nogat-shared-base-maps.md)). A card already open shows the new paths when it is opened again.

![Own paths dialog with an alias for the current computer](screenshots/current/own-paths.webp)

**Signing in and sessions.** A person signs in with the account's identifier and
password (`POST /api/v1/session/login`; for a script see [AGENT_API](AGENT_API.md)). A temporary
password must be changed before anything else (`PUT /api/v1/session/password`), and
changing a password ends the account's other sessions and those of its agents. A
session ends after 8 hours without a request, 7 days after the sign-in at the
latest, at sign-out, when an administrator ends it and when the server restarts.
After five failed sign-ins of one account, or from one computer, each further
attempt waits 1 second, then 2, 4 and so on up to 15 minutes, for that account from
every computer and for that computer with every account; a success clears it.
Anyone can make an account wait this way, at most 15 minutes at a time, and the
action log names the address of every failure. A person lists their sessions and
ends any of them (`GET /api/v1/sessions`, `DELETE /api/v1/sessions/{label}`); an
administrator ends all of an account's, also on a running server, with `archiwista
users end-sessions --id ID`. An agent acts for one account with its roles: the person
issues its one-time address (`POST /api/v1/session/tokens`), or the administrator
does at the server's terminal with `archiwista token create --user ID`, which team mode
requires; the address is one of `origin`.

**Signing in through the company's proxy.** A reverse proxy that already signs people
in (single sign-on, Active Directory through Kerberos or LDAP) can name the person in a
header: `proxy_user_header = "X-Remote-User"` next to `trusted_proxies`. A request
from a trusted proxy carrying it signs in as the enabled account of that id, without a
password and without the wait (`POST /api/v1/session/proxy`); with `proxy_autocreate =
true` a missing account is created without roles. Every later request of that session
must come from a trusted proxy naming the same person, or the session ends. Archiwista
ignores the header from any other address and logs it, once an hour per address. The
proxy must ask its sign-in service about every request and set the header itself from
that answer, replacing whatever the client sent, `/api/` and the start page alike.

A proxy on the server's own computer (`trusted_proxies = ["127.0.0.1"]`) makes every
program and account of that computer able to name anyone: run Archiwista on a computer
of its own, or use TLS in Archiwista without `proxy_user_header`.

**Backup of accounts and the log.** `archiwista state export --output FILE` copies the
state database — accounts with their password hashes, groups, sharing, preferences
and the action log — as `archiwista-state/1`. The file gets mode `0600` and must stay
as secret as the passwords themselves. `archiwista state import --input-file FILE` restores such a
copy into an empty state database only; a copy written as `archiwista-state/2`
(before every format went back to version 1, Nogat REL-1.4) or before v0.4 (with the
permission log) imports too. A state database written by an Archiwista older than
2026-11-04 (schema 2 to 4, 0.1.0 and 0.2.0 included) no longer opens: export it with
that Archiwista and import the copy into an empty database.

**Daily copy of the state database** ([A-ADR-067](decisions/0067-local-state-under-state-dir.md)). `archiwista serve` copies the whole file
`state.sqlite`, the feedback reports included, with SQLite's online backup at its start when
the newest copy is more than 24 hours old, and every day at 04:30 local time, into
`<data_dir>/backup/archiwista/state-YYYY-MM-DD.sqlite` (without `data_dir` in `nogat.toml`,
`~/.local/share/nogat/backup/archiwista/`). Each copy is checked (`PRAGMA quick_check`), has
mode `0600` and is as secret as the passwords. The server deletes its own copies older than
30 days, only names of the form `state-YYYY-MM-DD.sqlite`; other files in that folder stay. A
copy that fails is an error in the server's log, and the server tries again the next day.
`archiwista state backup` writes a copy at once, for example before an upgrade: today's
`state-YYYY-MM-DD.sqlite` in that folder, or the file `--output FILE`; it says „Zapisano kopię
bazy stanu: … (tryb 0600). Zawiera skróty haseł: trzymaj ją w tajemnicy.” Restoring is putting
a copy back in place of `state.sqlite` while the server is stopped.

**The state database's schema 2.** The first command or start of this Archiwista that opens the
state database gives it schema 2, in which sharing goes by a project's `id`; the database as it
was stays beside it as `state-schema-1.sqlite` (mode `0600`, as secret as the database). An older
Archiwista refuses a database of schema 2. To go back to one:

1. Stop the server.
2. Remove `state.sqlite` with its `-wal` and `-shm` files, and copy `state-schema-1.sqlite` in its
   place (of several such copies the one of the last upgrade: a further one has its UTC time in
   its name, as `state-schema-1-20270108T101500Z.sqlite`). The index stays.
3. Install the older version and, before people can reach the server, look at the sharing of each
   project created, moved, renamed or shared since the upgrade (`archiwista project share --project <project>`). The
   older version knows a project by its directory and the copy knows nothing of that time: a
   project it has no entry for follows `default_project_visibility`, so with `public` a private
   one is open to every account until you share it again.

What was shared or logged since the upgrade is lost. Returning to this Archiwista brings the copy
up to date again, and at the next start of the server or the next scan the projects find their
sharing by their `id`; until then `archiwista project share` does not show it.

## Demo mode

The demo mode ([A-ADR-073](decisions/0073-the-demo-mode.md)) shows one closed set of one project to anyone who opens the
address: no sign-in, read only. Run it on a copy: a store with the files the set pins and the
project's folder, in an installation of its own (`XDG_CONFIG_HOME`, `XDG_DATA_HOME`,
`XDG_STATE_HOME` and `XDG_CACHE_HOME` of its own). It is the table `[demo]` of `config.toml`,
beside `[team]` when the demo stands behind a reverse proxy; the server reads both when it starts.

```toml
project_dirs = ["/srv/demo/projects"]

[demo]
enabled = true
project = "raba"      # the project's key, as `archiwista project list` lists it
set = "2026-1"        # the name of its closed set
notice = "/srv/demo/notice.md"   # the text every visit opens with

[team]
enabled = true
origin = "https://demo.example.org"
trusted_proxies = ["127.0.0.1"]

[[stores]]
id = "demo"
name = "Demo"
kartograf = "/srv/demo/kartograf"
```

**The notice.** Every visit opens with your text: who runs the demo and how to reach you, what
becomes of the visitor's address, where the data come from. Archiwista has no text of its own
for it and does not start without one ([A-ADR-074](decisions/0074-the-notice-of-the-demo.md)). The file is UTF-8 Markdown of at most
64 KiB: headings (`#`), lists (`-`), quotes (`>`), paragraphs and links (`[text](https://…)`,
`<https://…>`, `<name@example.org>`); anything else, HTML too, shows as it is written. A changed
file shows at the next visit. The map asks its base map's provider for tiles only after the
visitor goes on ("Przejdź do demo"); "Wersja demonstracyjna" in the top bar shows the notice again.

Prepare the copy before the first start and after each change of it: the demo itself scans
nothing and builds no map preview.

```bash
archiwista index build
archiwista preview build --project raba
archiwista slot find --project raba --versions pinned --limit 200 --json \
  | jq -r '.items[].version.ref' \
  | while read -r ref; do archiwista preview show --ref "$ref" --build; done
archiwista doctor     # names the set anyone will see
archiwista serve
```

What a visitor has: "Mapa" (map) with the outlines, the project's area and its layers, "Katalog"
(catalog), "Zestaw" (the set and its files) and the file card with the metadata and the preview.
Files of Obserwator are shown as files, without stations and charts. What is not there: accounts,
downloads, jobs, the schedule, settings, the action log, own data, comparisons and feedback; their
addresses answer `404`, a write `403`. No answer names the project's description, its folder, the
store's path, an account or another set, so the names a visitor does see are yours to choose: the
store's `id` and `name`, the project's folder name and name, and the set's name.

The start is refused (exit 2) for a project or a set the index does not hold
(`demo_project_unknown`, `demo_set_unknown`), a set still open (`demo_set_open`) and one with no
file in a store (`demo_set_empty`), and (exit 9) without a readable notice
(`demo_notice_unusable`). Previews not made before are rendered one at a time, at most
600 in 10 minutes for all visitors; past that an image answers `429` until there is room again.

## Feedback ("Zgłoś uwagę")

**Sending.** "Zgłoś uwagę" in the top bar (on a phone its speech-bubble icon) opens a
window for anyone signed in, in both modes: "Opis problemu lub sugestii" (up to 5,000
characters, the counter below it), "Imię lub e-mail (opcjonalnie)" (up to 200) and
"Dołącz dane diagnostyczne (ostatnie akcje w aplikacji, błędy, parametry zapytań)",
checked. The diagnostics are the interface's last 50 events — each API call with its
method, address, status, duration and, for a refusal, the problem's `code` and
`details.reason` (Archiwista's server gives no request id), and each script error —,
the view with its parameters and the environment (browser, language, window size,
address without its fragment, Archiwista's version, the mode), at most 100,000
characters; never a request's body, a password, a token or a file's content. "Pokaż, co
zostanie wysłane" shows exactly what is sent, taken when the window opened. "Wyślij"
says "Dziękujemy! Zgłoszenie zostało zapisane." and closes the window two seconds
later; "Anuluj" and `Esc` close it without sending.

**Where reports live.** In the state database `<data-dir>/state.sqlite` (table
`feedback`), with the time, the account that sent it (an
agent's: its person's; none for the owner of a local installation), the page's
address and the browser's `User-Agent`. They stay until an administrator deletes
them.

**Reading them.** An administrator (in local mode the owner) opens "Zgłoszenia" at
the bottom of the navigation: the reports newest first, 50 a page ("Poprzednia
strona", "Następna strona"), with "Nieprzeczytane: N z M", "Tylko nieprzeczytane"
and "nowe" at each unread one. Each report shows its number, time and text, and its
context folded under "Kontekst": the account, the contact, the page, the browser and
the attached diagnostics. "Oznacz jako przeczytane" and "Oznacz jako nieprzeczytane"
change it, and "Usuń" deletes it after the question "Usunąć zgłoszenie #N?". The page's
own routes, outside `/api/v1` and its OpenAPI document, are
`GET /api/admin/feedback?limit=50&offset=0` (`{items, total, unread_count}`, each report `{id, created_at, message, context, is_read}`), `PATCH
/api/admin/feedback/{id}` (`{"is_read": true}`, answering the report) and `DELETE
/api/admin/feedback/{id}` (answering `{"status": "deleted"}`); without a server,
`sqlite3 <data-dir>/state.sqlite "SELECT id, created_at, user_id, message FROM
feedback ORDER BY id DESC"` lists them.

**Backing them up.** `archiwista state export` does not hold the reports. The server's
daily copy of the whole state database holds them, and `archiwista state backup` writes one
at once, safe while the server runs ("Team server", "Daily copy of the state database"
above). The copy holds the password hashes too: keep it as secret as the export (mode
`0600`). Restoring is putting the copy back in place while the server is stopped.

## When something does not work

- `archiwista doctor` checks the installation, the source plugins, the
  stores and the port, and gives a repair for every problem. It also names
  `nogat.toml`, the settings file the Nogat tools share, and where the data
  folder, the state folder (the index, job logs, scratch and the server's logs),
  the caches, the copies of the state database, the language of the command line and
  the GUIs of the menu „Aplikacje” come from (`data_dir`, `cache_dir`,
  `state_dir`, `lang` and `gui` of the file, else the defaults; "Deploy" below,
  [A-ADR-053](decisions/0053-nogat-toml.md), [A-ADR-054](decisions/0054-nogat-gui-kit.md), [A-ADR-057](decisions/0057-nogat-server-logs.md), [A-ADR-067](decisions/0067-local-state-under-state-dir.md)). It reports as an error a folder of
  SQLite files on an SMB share where SQLite cannot write, which `archiwista serve`
  refuses too, and warns when the daily copy of the state database stopped
  ("Updating to 0.9.0" above). A file Archiwista cannot use stops every
  other command until it is corrected. It names each project of the project
  directories by its folder names ([A-ADR-062](decisions/0062-english-project-folders.md)): the old ones, which `archiwista
  project migrate` moves; the new ones, which only Archiwista 0.5.1 or newer and
  Hydrograf 0.8.1 or newer read; or, as a warning, mixed, with both paths.
- **The server's logs** ([A-ADR-057](decisions/0057-nogat-server-logs.md)): `<state_dir>/archiwista/logs/`, by default
  `~/.local/state/nogat/archiwista/logs/`, keeps for 14 days the access,
  application and lifecycle records of `archiwista serve` and the warnings and
  errors of its job and render processes; the `jq` command under "Deploy" below
  reads them. A job's own log is its „Dziennik”.
- **Store unavailable** (for example a disconnected share): the views show the
  state of the index, the status bar gives its time; after reconnecting, the
  next scan completes the changes without rebuilding the index.
- **A download's call fails with `[Errno 12] Cannot allocate memory`** in a store on an
  encrypted SMB share, for example `Failed to extract or save the BDOT10k package
  (0203.gpkg): [Errno 12] Cannot allocate memory`: the kernel had no buffer to encrypt
  the write. Mount the share as "A share for stores and projects" under "Team server"
  says. Kartograf removed its unfinished file, so the store keeps no broken one, and
  "Ponów" on the job runs it again.
- **Data source unavailable** (Kartograf missing or an unsupported version):
  the status bar gives the repair command, and `archiwista doctor` prints the
  same.

## What Archiwista does not do

- It checks availability at the source only through Kartograf, in the step "U
  źródła" of the map; it downloads from that step, from „Polecenia producenta” of
  the Store view (Obserwator) and from the project card; and an area
  is not chosen by the name of an administrative unit.
- It does not build a local COG ahead: the warm-up prepares the thumbnail of
  such a file only, and its map preview is built at the first view.
- It indexes the files of an Obserwator store (archives, series, station
  catalogs), and shows its stations on the map, in the Catalog, in the station
  card with its chart, in the comparison of stations and through `archiwista
  stations` and the API, but runs no Obserwator command except `store sync`:
  Obserwator builds its data root itself ([A-ADR-056](decisions/0056-obserwator-raw-and-data-roots.md)).
- It does not show object differences between snapshots.

## Deploy

Archiwista runs for one person on one computer by default: the server listens on `127.0.0.1` only and every `/api` request needs the session that the one-time address starts. A server for a team on a local network (sign-in, roles, project sharing; [A-ADR-013](DECISIONS.md#adr-013-team-mode-as-a-single-server-on-the-local-network)) is v0.4 "Team", in release 0.3.0: the table `[team]` of `config.toml` ("Team server" above); Windows comes with v1.0. The server is a foreground process (`archiwista serve`); the previews of files are rendered by isolated processes, not by the server.

Archiwista itself writes nothing in a store: from v0.3 a download goes through the producer's API, which writes it, on the command of a person allowed to (`store.write`). The local index and the preview cache live in the user's account. Its own writes, on the command of a person allowed to change the project (`project.write`), are in a project directory only: the project file `archiwista-project.json` with its area in `areas/` (`project init`, `project edit`, `project area`, `project store`; [A-ADR-049](decisions/0049-projects-in-archiwista.md)), its exports in `exports/<name>/` and `exports/<name>.zip`: copies of the pinned files with `README.txt` (`project export`), and a snapshot in the data folder of a project (`<project directory>/data/.versions/` by default). A project written by Archiwista 0.5.0 or older keeps its Polish folder names (`obszary/`, `eksport/`, `dane/`, `.wersje/` with `migawka.json`), which Archiwista reads and writes in it until `project migrate` moves it to the English ones ([A-ADR-062](decisions/0062-english-project-folders.md)); a project in the English names cannot be read by Archiwista 0.5.0 or older nor by Hydrograf 0.8.0 or older. The data folder is indexed read-only. `archiwista doctor` prints the local paths below.

| What | Where | Rebuildable |
|---|---|---|
| settings `config.toml` | `~/.config/archiwista/` | the wizard or the "Ustawienia" (Settings) view |
| index `index.sqlite`: the stores' contents, projects, own files, areas, job history, kept plans, the sessions' token hashes | `~/.local/state/nogat/archiwista/`, or `<state_dir>/archiwista/` | yes: `archiwista index build`, which signs everyone out and loses the job history, the areas and the kept plans |
| state database `state.sqlite`: accounts and their password hashes, groups, project sharing, preferences, the action log, the feedback reports | `~/.local/share/archiwista/`, or `<data_dir>/archiwista/` | **no**: the server's daily copy (below), `archiwista state backup` at once; `archiwista state export` (a secret, mode `0600`, without the feedback reports) and `state import` move accounts between installations |
| `state-YYYY-MM-DD.sqlite`: the daily copies of the state database, 30 days (a secret: they hold the password hashes) | `~/.local/share/nogat/backup/archiwista/`, or `<data_dir>/backup/archiwista/` | the copies themselves |
| `cache/`: the producer plugins' caches, e.g. unit boundaries (TERYT, KU) and Kartograf's metadata of availability checks | `~/.cache/nogat/archiwista/`, or `<cache_dir>/archiwista/` | yes, from the network |
| `jobs/`: logs of background jobs (90 days, 1 GB at most) | `~/.local/state/nogat/archiwista/`, or `<state_dir>/archiwista/` | not needed for work |
| `work/`: scratch directories of the processes that read files | `~/.local/state/nogat/archiwista/`, or `<state_dir>/archiwista/` | yes, deleted when the process ends |
| `logs/`: the server's logs (below), one file per kind and UTC day, deleted 14 days after its date | `~/.local/state/nogat/archiwista/`, or `<state_dir>/archiwista/` | not needed for work |
| `areas/`: copies of the area files that were loaded | `~/.local/share/archiwista/`, or `<data_dir>/archiwista/` | load the file again |
| `previews/`: thumbnails, tiles, local COGs and the LRU account `cache.sqlite` | `~/.cache/nogat/archiwista/`, or `<cache_dir>/archiwista/` | yes, a content-addressed cache, 20 GB by default |
| `<data folder>/.versions/`: consistent snapshots with `snapshot.json` (`.wersje/` with `migawka.json` in a project not yet migrated) | the project directory the user chose | **no**: copy with the project |

**`nogat.toml`.** Archiwista reads six keys of the settings file the Nogat tools share (the path in `NOGAT_CONFIG`, else `~/.config/nogat/nogat.toml`; [A-ADR-053](decisions/0053-nogat-toml.md), [A-ADR-054](decisions/0054-nogat-gui-kit.md)), each from the table `[archiwista]` before `[nogat]`. A value comes from the first of: Archiwista's own setting, `nogat.toml`, the built-in default (the directories of the table above, Polish, no menu).

| Key | What it changes |
|---|---|
| `data_dir` | the state database and `areas/` lie in `<data_dir>/archiwista/`, as each tool keeps its data in `<data_dir>/<tool>`, and the daily copies of the state database in `<data_dir>/backup/archiwista/`; the producers' default roots come from the same file (`<data_dir>/kartograf`, `<data_dir>/obserwator-raw` and `<data_dir>/obserwator`, unless the producer's own setting names another), and so do the default store they make without `[[stores]]` and the project directory `<data_dir>/projects` ("Start" above), which the wizard shows read-only |
| `cache_dir` | `cache/` and `previews/` lie in `<cache_dir>/archiwista/`; by default the user cache directory of `nogat`, `~/.cache/nogat`; no project's data folder may overlap them |
| `state_dir` | the index, `jobs/`, `work/` and the server's logs lie in `<state_dir>/archiwista/`; by default the user state directory of `nogat`, `~/.local/state/nogat`; no project's data folder may overlap it |
| `lang` | `pl` or `en`: the text for a person on the command line (help, a command's output, the line before an error document) unless a command's `--lang` says otherwise; `--json` output stays English and the API follows each request's `Accept-Language` |
| `log_level` | `debug`, `info`, `warning` or `error`: the level of a command's log on standard error, after `--verbose` and `--quiet`, `ARCHIWISTA_LOG_LEVEL` and `NOGAT_LOG_LEVEL` |
| `gui` | the table of the ecosystem's GUIs of this deployment, their registry names with their addresses, e.g. `[nogat.gui]` with `hydrolog = "https://hydrolog.example.org/"` and `archiwista = "http://127.0.0.1:8090/"` (absolute, or a path on this host): the top bar's menu „Aplikacje” (Nogat's kit) lists them and opens each in its own tab, and „Do Hydrologa” of the station card links „Otwórz Hydrologa” after a copy; without another GUI there is no menu. With Archiwista's own absolute address the start page's Open Graph tags name `og:url` (that address with the request's query) and `og:image` (`static/nogat/og-image.png` under it), which are left out without it or with a path on this host (Nogat DEV-15.18). `archiwista serve` reads it at its start |

A path is absolute after `~` is expanded. The `NOGAT_<KEY>` variables are not read, apart from `NOGAT_LOG_LEVEL`: the data directory holds the state database, which cannot be rebuilt. Without the file the data folder stays the user data directory of `archiwista`. A file Archiwista cannot use (not TOML, a key with a value that is not valid, a `gui` that is not a table of addresses, a file `NOGAT_CONFIG` names that does not exist) stops every command but `archiwista doctor`, which reports it. Setting `data_dir` later starts Archiwista on an empty data folder: move `state.sqlite` and `areas/` of the old one there first, while the server is stopped. Archiwista's SQLite files must lie on a disk of the computer that runs it: `archiwista serve` refuses to start when the folder of `state.sqlite`, the state folder or the caches lie on an SMB share without the mount option `posix` (`io_error`, reason `sqlite_on_share`; "Updating to 0.9.0" above).

The data folder, the state folder and the folder of the copies have mode `0700`, and the `archiwista` commands run with `umask 077`: other accounts of the computer cannot read the index, the state database or its copies. What Archiwista writes in a project's directory (the project file, `areas/`, `exports/`) gets the permissions of its folder instead ([A-ADR-058](decisions/0058-project-files-take-the-folders-permissions.md)): in a `2750` folder of a group, `0640` files the group reads, as Hydrograf's bootstrap does; keep the folder `0700` to keep the projects private.

**Logs** (Nogat DEV-12.4 to DEV-12.9, [A-ADR-057](https://github.com/Daldek/Archiwista/blob/main/docs/decisions/0057-nogat-server-logs.md)). `archiwista serve` keeps three logs as JSON Lines of `nogat-log/1` (`schemas/nogat/record-1.schema.json`) in `<state_dir>/archiwista/logs/`, `~/.local/state/nogat/archiwista/logs/` by default, one file per kind and UTC day (`access-YYYY-MM-DD.jsonl`, `app-…`, `lifecycle-…`), and deletes each file 14 days after its date, at the start and at every midnight UTC. The access log has one record per request, the refusals of the security checks included: `method`, `path` with its query (the values of tokens, keys, search texts and names dropped), `status`, `bytes`, `duration_ms`, `agent` (`browser`, `bot`, `script` or `none`, never the User-Agent itself) and a random `request_id` that the client never gets; the interface's files (`/static/…`) and the map tiles answered below 400 are left out. No log holds an IP address or a cookie. The application log has the warnings and errors of the server and of its job and render processes (a job's own log stays in „Dziennik” of the job); the lifecycle log has the start (the origin, the listening address, the mode and whether the server serves TLS, never a token), the stop and the deletions. Standard error, and so the journal of a service, gets only the lifecycle records and the errors reduced to their type, whatever `--verbose`, `--quiet` or `ARCHIWISTA_LOG_LEVEL` say. The command that reads them, oldest first, without the routine requests (`<state_dir>` is `~/.local/state/nogat` unless `nogat.toml` names another):

```sh
jq -cs 'sort_by(.time)[] | select(.kind != "access" or .status >= 500)' <state_dir>/archiwista/logs/*.jsonl
```

**Stopping the server.** At `Ctrl+C` or SIGTERM (`systemctl stop`) the server takes no new
connection and waits up to 35 s for the requests under way; then it ends them. A download of a file
that is still running is cut, and the browser or `curl -C -` resumes it once the server runs again.
After that the running jobs get up to 30 s to stop; they end as „przerwane” and can be started again.
Keep `TimeoutStopSec` of a systemd unit at its default of 90 s: a server killed earlier leaves the
jobs without their end, which the next start repairs.

**Uptime** (Nogat AGI-6.11, standard 1.11). A monitor checks `GET` or `HEAD /health` at the
server's root (`http://127.0.0.1:8090/health`, on a team server the team's address with
`/health`): `200` with `{"status": "ok", "app": "archiwista", "version": "…"}` and
`Cache-Control: no-store`, without a session, read from none of the data, so it answers while a
store is unavailable. The interface's state of the index and the stores stays `GET
/api/v1/health`, behind the session; `GET /api/v1/server` stays the discovery document.

**API page** (Nogat AGI-6.12, standard 1.11). `/api/v1/docs/` of a running server
(`http://127.0.0.1:8090/api/v1/docs/`, on a team server the team's address with
`/api/v1/docs/`) shows its OpenAPI document as a page: the operations by tag, each with its
parameters, request body, responses and examples. The page itself needs no session; it reads
`/api/v1/openapi.json` with the browser's session, so open it in the browser where Archiwista
is open (in team mode: signed in), else it shows the server's refusal („serwer odpowiedział
401”). The former address `/api/docs` leads to it.

## Capabilities

The commands of the table take `--json`; the `state` commands give no result and print the same
with it.

A call is `archiwista <group> <command>` with every value after the flag of its option:

- `--help`, `--version`, `--json`, `--lang`, `--verbose` and `--quiet` stand before or after the
  command. A flag is written in full; `-h`, `-V`, `-v` and `-q` are the short ones.
- A list takes commas, its flag again, or both: `--role admin,store_writer`. Names of a project's sets,
  versions and pins may hold a comma, so each has its own flag: `--group model --group rzeki`. An
  option of one value given twice is refused.
- What is on or off is `--active` or `--no-active`.
- A box names its reference system: `--bbox 19,49,20,50 --crs EPSG:4326`.
- What removes a project, an account or a group needs `--yes`; nothing asks. `users password` asks for
  the password at a terminal, and a script gives it on standard input with `--stdin`.

`archiwista commands list` lists the commands of the producers, Kartograf and Obserwator, that Archiwista runs
and schedules, not its own: those are in `archiwista --help` and `interface/cli.json`.

| Task | CLI | HTTP (`/api/v1`) |
|---|---|---|
| State of the server, sources, index and stores | `archiwista status` | `GET /health` |
| Producer plugins and their state | `archiwista source list` | `GET /sources` |
| Search the catalog | `archiwista slot find [--query QUERY] [options]` | `GET /slots` |
| Card of a file and of one version | `archiwista slot show --store STORE --slot SLOT`, `archiwista version show --store STORE --version-id VERSION` | `GET /stores/{store}/slots/{slot}`, `GET /stores/{store}/versions/{version}` |
| Projects: the list, a card; a new project, its name and description, its area, the store of a producer | `archiwista project list`, `project show --project PROJECT`, `project init --project-dir DIR [--name NAME] [--description TEXT] [--area-id AREA]`, `project edit --project PROJECT [--name NAME] [--description TEXT]`, `project area --project PROJECT (--area-id AREA \| --clear)`, `project store --project PROJECT --producer PRODUCER --store STORE` | `GET /projects`, `GET /projects/{project}`, `POST /projects`, `PATCH /projects/{project}`, `PUT …/area`, `PUT …/stores/{producer}` |
| A project's exports: copies of its pinned files in category folders (`NMT/`, `BDOT/`, `ORTO/`…) with `README.txt` in `exports/NAME/`, optionally a ZIP, and their list | `archiwista project export --project PROJECT --name NAME [--group SET …] [--zip]`, `project list-exports --project PROJECT` | `POST /projects/{project}/exports`, `GET /projects/{project}/exports`, `GET /projects/{project}/exports/{name}/zip` |
| A project's activity: its changes and its jobs from the action log, newest first | `archiwista project activity --project PROJECT [--limit N] [--cursor ID]` | `GET /projects/{project}/activity` |
| Remove a project from Archiwista, never its data: its file, area files and exports go; the data folder, its snapshots and any other file stay, and so do the pinned versions in the store | `archiwista project delete --project PROJECT --yes` | `DELETE /projects/{project}` |
| Move a project written by 0.5.0 or older to the English folder names (`areas/`, `exports/`, `data/`, `.versions/`, `snapshot.json`, the marker `layout`), or only plan it; `archiwista doctor` names each project's layout | `archiwista project migrate --project PROJECT [--check]` | `POST /projects/{project}/migration` |
| Pin versions the store holds into a project's group, remove pins or a group, close or reopen a group in the making | `archiwista project pin --project PROJECT --group GROUP (--version-id STORE:PATH … \| --query JSON) [--from SOURCE] [--add \| --open]`, `project unpin --project PROJECT --group GROUP [--pin PRODUCER:PATH …]`, `project close --project PROJECT --group GROUP`, `project reopen --project PROJECT --group GROUP` | `POST /projects/{project}/groups`, `POST …/groups/{group}/pins`, `POST …/groups/{group}/unpin`, `DELETE …/groups/{group}`, `POST …/groups/{group}/close`, `POST …/groups/{group}/reopen` |
| Every data version the projects pin, once, by store and dataset, read from the project files | `archiwista version list-pinned` | – |
| Jobs over a project's groups: hash the pinned files, compare the pins with the source, pin a group anew to the newer versions, download the missing pins again; a re-pin and a restore may confirm the plan of the group's check | `archiwista project verify --project PROJECT [--group GROUP …]`, `project compare --project PROJECT [--group GROUP …]`, `project repin --project PROJECT --group GROUP [--plan JOB]`, `project restore --project PROJECT [--group GROUP …] [--plan JOB]` | `POST /projects/{project}/jobs` (`plan_job`) |
| Preview of a file or a version, optionally as PNG | `archiwista preview show --ref REF [--build] [--output FILE.png]` | `GET` and `POST …/preview`, `GET …/preview.png` |
| Prepare the first look at current versions ahead (thumbnail, map overview) in the preview cache | `archiwista preview build [--store STORE] [--product PRODUCT] [--segment SEGMENT] [--project PROJECT] [--area-id AREA]` | `POST /previews/warm` |
| Compare the metadata of two objects | `archiwista version compare --a REF --b REF` | `GET /compare?a=REF&b=REF` |
| Years and campaigns of a local layer | `archiwista layer list --store ID --product NAME [--area-id ID]` | `GET /local-layers` |
| Own data of a project: files, scan, snapshots | `archiwista file list --project PROJECT`, `file show --project PROJECT --file-id FILE`, `file scan`, `file snapshot --project PROJECT --file-id FILE [--check \| --note TEXT]` | `GET /projects/{project}/files`, `POST /projects/{project}/scan`, `POST …/snapshots` |
| Producers' commands: the catalog, a pasted line read into a call, a check without the network, the line of a call, the call that selects a stored version again | `archiwista commands list`, `commands parse --producer PRODUCER --line LINE`, `commands validate --producer PRODUCER --command COMMAND`, `commands format --producer PRODUCER --command COMMAND`, `archiwista version command --store STORE --version-id VERSION` | `GET /commands`, `POST /commands/parse`, `/commands/validate`, `/commands/format`, `GET /stores/{store}/versions/{version}/command` |
| What the source has for a kept area and a product: the last report with a row per year (coverage label, ranked variants, store badge), a check at the source | `archiwista availability show --area-id AREA --product PRODUCT [--store STORE]`, `availability fetch --area-id AREA --product PRODUCT [--force]` | `GET /availability`, `POST /availability` (a report younger than seven days, else a background job) |
| Rebuild the index | `archiwista index build [--store STORE]` (a full scan in the foreground) | `POST /stores/{store}/scan` (a background job) |
| One-time session address, for example for an agent | `archiwista token create [--json] [--revoke-all]` | `POST /session/tokens` |
| Accounts, groups, project sharing, state backup | `archiwista users`, `groups`, `project share`, `state export`, `state import` and `state backup [--output FILE]` (a copy of the state database at once, as the server's daily one) | `/users`, `/groups`, `/projects/{project}/access`; the backup: none |
| Feedback ("Zgłoś uwagę" in the top bar): send a report; administrators read, mark and delete them in the view "Zgłoszenia" (or with `sqlite3 state.sqlite "SELECT id, created_at, user_id, message FROM feedback ORDER BY id DESC"`) | none | the page's own routes: `POST /api/feedback`, `GET /api/admin/feedback`, `PATCH`/`DELETE /api/admin/feedback/{id}` |

The read commands work without a running server: they use the local index and the services that the HTTP routes use. Building a preview, preparing previews ahead, scanning own data, making a snapshot and checking the availability at the source run as jobs in worker processes, in the foreground in the CLI and in the background in the server. The log goes to standard error, never to standard output; `--verbose` (debug) or `--quiet` (errors only), before or after the command name, sets its level, and without them the variable `ARCHIWISTA_LOG_LEVEL` (`debug`, `info`, `warning`, `error`; default `warning`) does. `archiwista serve` follows that level until it serves; then it keeps its own logs (above), whatever the level.

`--lang pl` or `--lang en`, before or after the command name (`archiwista --lang en doctor`, `archiwista doctor --lang en`), sets the language of what one command prints for a person: the help, a usage error, the command's text (the doctor's included) and the line before an error document. It beats `lang` of `nogat.toml`; without either the text is Polish. `--json` output and the error document stay English, and the texts a job or a scan stores while it runs stay Polish.

## For AI agents

The guide for scripts and agents is [AGENT_API.md](https://github.com/Daldek/Archiwista/blob/main/docs/AGENT_API.md): the HTTP session, filters, paging, background jobs and errors. The full schema is `/api/v1/openapi.json` of a running server (it needs a session) and the page for a person `/api/v1/docs/` shows it. With `--json` a command prints only JSON of the schema of the API answer on standard output. There is no MCP server.

Archiwista never writes to a store itself: a download goes through the producer's API and needs `store.write`; its only own writes outside its index and cache are the project file (`archiwista-project.json`, its area), its exports and snapshots, which need `project.write`, and `archiwista file snapshot --project PROJECT --file-id FILE --check` shows what a snapshot would do without writing. Always pass `--json`, and decide on `code` and `details.reason` of an error, never on its text.

## Related tools

| Tool | Relation |
|---|---|
| [Kartograf](https://github.com/Daldek/Kartograf) | writes the stores that Archiwista reads; the only importer of it is the adapter in `src/archiwista/adapter/kartograf/` |
| [Obserwator](https://github.com/Daldek/Obserwator) | writes the IMGW-PIB and ČHMÚ archives, series and station catalogs; an optional plugin (`archiwista[obserwator]`), imported only by the adapter in `src/archiwista/adapter/obserwator/` |
| [Nogat](https://github.com/Daldek/Nogat) | the ecosystem: the standard 1.9 (tag `std-1.9`) that this repository follows, with the deviations in `CLAUDE.md`, and the error registry |
| QGIS | analysis and editing of the files that Archiwista shows; the QGIS plugin is in the Kartograf repository |

## Errors and exit codes

Errors use the shared [Nogat error registry](https://github.com/Daldek/Nogat/blob/main/standards/ERROR_REGISTRY.md): an HTTP problem (`application/problem+json`) or, on the command line, nothing on standard output and the document `archiwista-error/1` as the last line of standard error. The most common codes:

| Code | Exit | Meaning and what to do |
|---|---|---|
| `validation_error` | 2 | invalid input: see `errors`, on the command line `details` with `reason`, `option` and `flag` |
| `not_found` | 3 | an unknown store, slot or project, a project you may not see, or an input file that does not exist |
| `conflict` | 4 | a job that writes this index already runs: follow it instead of retrying |
| `missing_dependency` | 6 | a producer plugin is missing or has an unsupported version: run the command in `hint` |
| `store_unavailable` | 8 | the store cannot be read (an unmounted share): connect it, then `archiwista index build`; or the producer refuses the directory (for Kartograf: no `kartograf-store.json`, `reason` `no_marker`): run the command in `hint` once |
| `forbidden` | 12 | the session or the role does not allow it |

A job that does not succeed exits `10` (partial), `11` (failed) or `130` (cancelled or interrupted), and `archiwista doctor` exits `10` or `11` when checks fail: these are outcomes, not errors, and print no error document. The texts of errors are English, and Polish for the request header `Accept-Language: pl`; the command line prints its text for people in Polish, or in English with `--lang en` or `lang = "en"` of `nogat.toml`.

## Data and licensing

Archiwista holds no data of its own besides the project files it writes on a person's command (`archiwista-project/1`, an open JSON format): it shows what the producers wrote, with the metadata of each file's sidecar (`kartograf-meta/1`, `obserwator-meta/1`), which carries the licence of the data. The data sources and their terms are those of Kartograf and Obserwator. Every view, answer, command output, hand-off and export with data of IMGW-PIB or ČHMÚ carries the lines their terms require, verbatim, with the links to the IMGW-PIB terms that apply (`attribution` and `terms_notice`; `ATTRIBUTION.txt` in an export; [A-ADR-055](decisions/0055-provider-attribution.md), Nogat DEV §20, ECO-065). The map's base maps are Nogat's shared catalogue ([A-ADR-061](decisions/0061-nogat-shared-base-maps.md)): OpenFreeMap's vector tiles of OpenStreetMap data by default, GUGiK's OSM base map and orthophoto (Poland only) to choose, and those a deployment adds, each with its credit in the map's corner; in offline mode there is none, and the jobs that need the network are refused. The code is under the MIT licence. Third-party files in the package keep their own licences beside them: the interface's libraries (`src/archiwista/web/vendor/`) and the list of common passwords of the password policy (`src/archiwista/auth/common-passwords.txt`, derived from SecLists by Daniel Miessler, MIT, `common-passwords.LICENSE`; its source, commit and rule are in `common-passwords.json`).

## Releases

Release **0.16.1** pins Kartograf `v0.19.0` and Obserwator `v3.19.0` and keeps the text of an unexpected error in the
job's log. Release **0.16.0** pinned the same, raised a set to 60,000 versions and exported a
project in the background. Release **0.15.0** pinned Kartograf `v0.18.0` and Obserwator `v3.16.0`, had Polish names of options and data sets, and kept
the buttons in place while a page loads. Release **0.14.0** pinned Kartograf `v0.17.0` and Obserwator `v3.15.0`, named the variables of the stations and
took the old command names no more. Release **0.13.0** pinned Kartograf `v0.16.3` and Obserwator `v3.14.0`,
opened the map empty and gave every product one name. Release **0.12.0** pinned Kartograf `v0.16.0` and Obserwator `v3.14.0` and
brought the command line of Nogat's convention. Release **0.11.1** pinned Kartograf `v0.15.3` and Obserwator `v3.13.1` and
changed nothing else.
Release **0.11.0** pinned Kartograf `v0.15.0` and Obserwator `v3.13.0` and added the demo
mode, a stable id of a project and the list of the pinned versions. Release **0.10.0** pins Kartograf `v0.14.0` and Obserwator `v3.12.0` and adds the
[interface snapshot](../interface/README.md). Release **0.9.0** moved the index and
cache to local state directories, added daily state backups, and introduced the theme
switch and the new map corners. See [CHANGELOG.md](CHANGELOG.md).

Release **0.8.0** (tag `v0.8.0`), a minor from `develop`, Archiwista's part of Nogat's release set v0.9.0 (candidate-24), with Obserwator 3.10.0 (tag `v3.10.0`) and Kartograf 0.12.0 (tag `v0.12.0`): the download schedule ([A-ADR-065](decisions/0065-download-schedule.md)), the default store and project directory of `nogat.toml` and a project's store without `root` ([A-ADR-066](decisions/0066-default-store-and-projects-from-nogat-toml.md); [CHANGELOG.md](https://github.com/Daldek/Archiwista/blob/main/docs/CHANGELOG.md)).

Release **0.7.3** (tag `v0.7.3`), a patch from `v0.7.2`, Archiwista's part of Nogat's release set v0.8.0 (candidate-23), with Obserwator 3.9.8 (tag `v3.9.8`) and Kartograf 0.12.0 (tag `v0.12.0`) as in 0.7.2: the Obserwator pin only ([A-ADR-024](DECISIONS.md#adr-024-data-sources-as-plugins-kartograf-required-imgwtools-optional) erratum 12; [CHANGELOG.md](https://github.com/Daldek/Archiwista/blob/main/docs/CHANGELOG.md)).

Release **0.7.2** (tag `v0.7.2`), a patch from `v0.7.1`, Archiwista's part of Nogat's release set v0.8.0 (candidate-22), with Kartograf 0.12.0 (tag `v0.12.0`) and Obserwator 3.9.7 (tag `v3.9.7`): the pins only; Archiwista reads Kartograf 0.12 (`>=0.12.0,<0.13`), so a Kartograf 0.11 beside it is reported incompatible ([A-ADR-024](DECISIONS.md#adr-024-data-sources-as-plugins-kartograf-required-imgwtools-optional) erratum 11; [CHANGELOG.md](https://github.com/Daldek/Archiwista/blob/main/docs/CHANGELOG.md)). Release **0.7.1** (tag `v0.7.1`), a patch from `develop` with Obserwator 3.9.0 (tag `v3.9.0`): every provider's attribution lines and name from Obserwator's registry (SMHI, Syke, FMI).

Release **0.7.0** (tag `v0.7.0`), a minor from `develop`, with Kartograf 0.11.0 (tag `v0.11.0`) and Obserwator 3.7.0 (tag `v3.7.0`): the map opens on the whole extent of the data, also from an old bookmark holding nothing but a position, with the button „Pokaż cały zasięg danych” above the zoom buttons; a file of one administrative unit (a BDOT10k county, a TERYT unit, a ČÚZK cadastral territory) is drawn as its unit's boundary from the store's PRG or RUIAN package, after the next full scan; `extent` in `GET /map/footprints` and `GET /map/stations`; the index completed in place; and the data root's `profiles/` listed ([A-ADR-064](decisions/0064-map-extent-and-unit-outlines.md), [A-ADR-063](decisions/0063-obserwator-catchments-and-profiles.md) erratum 1; [CHANGELOG.md](https://github.com/Daldek/Archiwista/blob/main/docs/CHANGELOG.md)).

Release **0.6.0** (tag `v0.6.0`), a minor from `develop`, with Kartograf 0.10.1 (tag `v0.10.1`) and Obserwator 3.5.1 (tag `v3.5.1`) as in 0.5.1: Obserwator's data root is read with its trees `catchments/` (a store holding them was no longer scanned by 0.5.0 and 0.5.1) and `profiles/` (Copernicus Marine's profiles, listed as versions per dataset and month once Archiwista's Obserwator lists them), and a tree Archiwista does not place is left out of a scan with the warning `unknown_tree` instead of failing it ([A-ADR-063](decisions/0063-obserwator-catchments-and-profiles.md); [CHANGELOG.md](https://github.com/Daldek/Archiwista/blob/main/docs/CHANGELOG.md)).

Release **0.5.1** (tag `v0.5.1`), a patch from `v0.5.0`, Archiwista's part of Nogat's release set v0.7.1 (candidate-20), with Kartograf 0.10.1 (tag `v0.10.1`) and Obserwator 3.5.1 (tag `v3.5.1`) and Nogat's kit 1.4.2: a project's folders in English within `archiwista-project/1` (`areas/`, `exports/`, `data/`, `.versions/`) with the marker `layout` and `archiwista project migrate` for a project of the old names ([A-ADR-062](decisions/0062-english-project-folders.md)), the guide at `/guide`, the start page's social preview tags and the kit mark as the favicon. A project in the new names cannot be read by Archiwista 0.5.0 or older nor by Hydrograf 0.8.0 or older ([CHANGELOG.md](https://github.com/Daldek/Archiwista/blob/main/docs/CHANGELOG.md)).

Release **0.5.0** (tag `v0.5.0`), Archiwista's part of Nogat's release set v0.7.0 (candidate-19), with Kartograf 0.10.0 (tag `v0.10.0`) and Obserwator 3.5.0 (tag `v3.5.0`) and Nogat's kit 1.4.1: the map's base maps from Nogat's shared catalogue with the orthophoto, own copies and own base maps ([A-ADR-061](decisions/0061-nogat-shared-base-maps.md)), and the station charts drawn by the kit's chart module with the ecosystem's gestures ([A-ADR-060](decisions/0060-charts-are-nogats-kit-chart-module.md)).

Release **0.4.0** (tag `v0.4.0`), with Obserwator 3.2.0 (tag `v3.2.0`; Nogat ECO-084, ECO-085) and Kartograf 0.8.2 (tag `v0.8.2`), following Nogat's standard 1.1: a version's tier and publication state, ČHMÚ's groundwater stations and the weekly and hourly series with their coverage, the index completed in place at schema version 1 ([A-ADR-059](decisions/0059-obserwator-3.2.0.md)).

Release **0.3.3** (tag `v0.3.3`), with Nogat's release round of 2026-11-21: Obserwator 3.1.0 with the providers' identifiers `IMGW` and `CHMU`, the providers' strip folded to one line on a phone, Nogat's kit 1.1.0, the files Archiwista names as `archiwista_<content>_<qualifiers>.<extension>` and a fix of page errors in Firefox; 0.3.1 and 0.3.2 fixed defects ([CHANGELOG.md](https://github.com/Daldek/Archiwista/blob/main/docs/CHANGELOG.md)). Release **0.3.0** (the first tag, `v0.3.0`; a member of the first joint release of the Nogat ecosystem): v0.3 "Actions" (availability at the source, downloads through the producer's API), v0.4 "Team", projects in Archiwista's own file ([A-ADR-049](decisions/0049-projects-in-archiwista.md)) and the Obserwator source with the station views of v0.5 "IMGW stations", as one release. Before it, 0.2.0 "Previews" (2026-10-20): the local index, the map and the catalog of a Kartograf store, file previews, the Fan and the Timeline, comparison with the curtain, and own data of a project with snapshots. Next: the rest of v0.5, v0.6 "PL + CZ"; the MVP is v1.0 ([SCOPE.md](https://github.com/Daldek/Archiwista/blob/main/docs/SCOPE.md)). The API may change until v1.0.

## Documentation

| Document | Content |
|---|---|
| [CHANGELOG.md](https://github.com/Daldek/Archiwista/blob/main/docs/CHANGELOG.md) | changes by release |
| [USAGE.md](https://github.com/Daldek/Archiwista/blob/main/docs/USAGE.md) | the user guide: the views, projects and own data, jobs and the download schedule, the action log, stations, the team server |
| [AGENT_API.md](https://github.com/Daldek/Archiwista/blob/main/docs/AGENT_API.md) | the HTTP API and the CLI with `--json` for scripts and AI agents |
| [PRD.md](https://github.com/Daldek/Archiwista/blob/main/docs/PRD.md) | product requirements: problem, users, requirements, success measures, open decisions |
| [SCOPE.md](https://github.com/Daldek/Archiwista/blob/main/docs/SCOPE.md) | scope: the MVP, what is out of it, stages with gates, dependencies on the producers, risks |
| [SPEC.md](https://github.com/Daldek/Archiwista/blob/main/docs/SPEC.md) | the detailed specification: use cases, data model and index, architecture, interface, API, security, requirements for the producers, roadmap with acceptance criteria |
| [ARCHITECTURE.md](https://github.com/Daldek/Archiwista/blob/main/docs/ARCHITECTURE.md) | the architecture of the code; the format of the store is in Kartograf's `docs/ARCHITECTURE.md` |
| [DECISIONS.md](https://github.com/Daldek/Archiwista/blob/main/docs/DECISIONS.md) | decisions (ADR) |
| [mockup/](https://github.com/Daldek/Archiwista/tree/main/mockup) | a clickable mockup of the interface (`mockup/README.md` tells how to run it) |

Archiwista replaces subproject 5 of the Kartograf roadmap ("web GUI"); the QGIS plugin (subproject 4) stays in the Kartograf repository.

## Development

Read [CLAUDE.md](https://github.com/Daldek/Archiwista/blob/main/CLAUDE.md) first, then [CONTRIBUTING.md](https://github.com/Daldek/Archiwista/blob/main/CONTRIBUTING.md) (it also holds the contributor licence agreement). The gate runs ruff, mypy, pytest with coverage and the commit check; contributors run it as `GATE_CHECK_AUTHOR=0 scripts/gate.sh`:

```bash
uv run playwright install chromium firefox  # once; only the interface tests need them
scripts/gate.sh    # ruff format, ruff check, mypy, pytest with coverage, the commit check
```

The gate (DEV-7.6) runs from a git working directory and applies `uv sync --locked --all-extras`. By default `pytest` leaves out the tests marked `live`, `perf` and `smb` (real stores, the store of 50,000 slots, an SMB 3 share), runs the interface tests in Chromium (those that depend on the engine also in Firefox) and requires 80% coverage.

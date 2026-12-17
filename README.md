# Archiwista: a local web application for browsing spatial-data stores

Archiwista is a local web application for browsing the spatial-data stores that Kartograf writes (and the IMGW-PIB and ČHMÚ archives that Obserwator writes): catalog, map, file previews, version comparison, and project folders with snapshots of own data. It has a web interface, an HTTP API and a command line, and never writes to a store.

## When to use

- Find out what a store holds: search by sheet code, unit (TERYT, KU), product, years, campaign or area, on a map or in a catalog.
- Check what is on the disk and how fresh it is: file cards with the sidecar metadata, the state of each store, a local index that is rebuilt on demand.
- Look at a file without opening a GIS: previews of rasters, vectors, point clouds and archives, the "Fan" (Wachlarz) of years of one place, the "Timeline" (Oś czasu) and a before/after "curtain".
- Keep the data of a project (own files and their snapshots) beside the producer's data, and let scripts or AI agents read it through the same API.

## When not to use

| Need | Use instead |
|---|---|
| Download or process data | [Kartograf](https://github.com/Daldek/Kartograf) (Polish and Czech spatial data) or [Obserwator](https://github.com/Daldek/Obserwator) (IMGW data); Archiwista only calls their public API |
| GIS analysis, editing data | QGIS; Archiwista is not an editor |
| Hydrological calculations, statistics of series | [Hydrolog](https://github.com/Daldek/Hydrolog) and [Retman](https://github.com/Daldek/Retman) |
| Current IMGW or ČHMÚ data (states, warnings) | the services of the institutes; Archiwista shows archives and series from the store |
| Deleting versions from a store | Kartograf; Archiwista reports candidates only |

## Run

Requirements: Linux (checked on Debian 13), Python 3.12 or newer and [uv](https://docs.astral.sh/uv/). Archiwista 0.8.3 needs Kartograf 0.12 (`>=0.12.0,<0.13`; 0.7.0 and 0.7.1 need Kartograf 0.11, 0.5.0 to 0.6.0 Kartograf 0.10) with its public read API of the store (KA-1 to KA-6), the boundaries of units in its footprints (`UnitExtent`, A-ADR-064) and its commands, and, for the optional extra `obserwator`, Obserwator 3.9 or newer (`>=3.9.0,<4`; 0.4.0 to 0.7.0 read 3.2 to 3.8, 0.3.3 needs Obserwator 3.1). `pyproject.toml` pins them by their tags `v0.12.0` and `v3.10.1`, and `uv.lock` pins every package with its SHA-256 sum.

```bash
uv sync --locked                      # the environment in .venv, from uv.lock
uv run playwright install chromium firefox  # once; only the interface tests need them
uv run archiwista doctor              # checks the installation
uv run archiwista serve               # starts the server and opens the browser
```

`archiwista doctor` checks the settings file, `nogat.toml` (below), the producer plugins (version and schemas, for Kartograf `kartograf-meta/1` and `kartograf-store/1`) and their default roots, every store and project directory, the local data directory (write access, access of other accounts), team mode (`[team]`) and the free port, and names where the data directory, the caches, the server's logs, the language of the command line and the GUIs of the menu „Aplikacje” come from. Every problem has a line telling how to fix it, for example the command that installs a missing package.

The server listens on `127.0.0.1` only (port 8090, the setting `port`; `--port N` changes it for one run, `--port 0` picks a free one). It opens a one-time address `http://127.0.0.1:8090/#token=…` (valid for 10 minutes, works once) in the browser and, on a terminal, prints it; `--no-browser` only prints it. Started without a terminal (by a service manager such as systemd, whose journal keeps standard output) it prints nothing: `archiwista token` issues an address. On the first run a wizard asks for the Kartograf store root (the directory that holds `kartograf-store.json` and the product directories, usually called `data/`) and, with the Obserwator plugin installed, Obserwator's raw root and data root (A-ADR-056), optionally the project directories, the offline mode with the base maps the map offers and the limit of the preview cache; after saving, the server indexes the store in the background and a bar above the views shows the progress. `Ctrl+C` stops the server. A browser session ends after 24 hours without use and with the server; `archiwista token` issues the one-time address of an agent's session (valid for 5 minutes). The views are described in [USAGE.md](https://github.com/Daldek/Archiwista/blob/main/docs/USAGE.md); "Instrukcja" in the top bar opens a short guide in Polish with pictures, `/guide` of the running server (the old `/instrukcja` leads there), which needs no session.

The first start after an update that changes the schema of the local index (`SCHEMA_VERSION = 1`; 0.2.0 has 6, so the first start of 0.3.0 rebuilds it) runs a full scan: with a disconnected store, wait with the update or connect the store before the scan. An addition within version 1 (0.4.0's, 0.7.0's) is made in place on the first start, keeping everything the index holds, and needs no scan.

**Upgrading to 0.7.0: unit outlines and Kartograf 0.11.** A file of one administrative unit, such as a BDOT10k GeoPackage of a county, is drawn as its unit's boundary instead of a rectangle, and the map opens on the whole extent of the data, also from an old bookmark holding nothing but a position, with the button „Pokaż cały zasięg danych” above the zoom buttons (A-ADR-064). Kartograf 0.11 is required: `uv sync --locked --all-extras` installs `v0.11.0`, and a Kartograf 0.10 is reported incompatible. The first start marks the footprints taken from a file's header or its unit's envelope; the next full scan (daily by default, „Pełny skan” or `archiwista reindex`) gives them their units' boundaries from the store's PRG or RUIAN package, and „Uzupełnij obrysy jednostek” fetches the rest. Steps: [USAGE.md](https://github.com/Daldek/Archiwista/blob/main/docs/USAGE.md), "Updating to 0.7.0".

**Upgrading to 0.5.0: Nogat's shared base maps.** The map's base maps are the entries of Nogat's catalogue (A-ADR-061): „OpenFreeMap szary”, „OSM GUGiK szary (tylko Polska)” and, new, „Ortofotomapa GUGiK”, chosen in the legend's „Podkłady kartograficzne”; a deployment's own base maps are `[[basemap_extra]]` tables with an `id` and a required `attribution`, and `basemap_mirrors` serves an entry from the deployment's copy. A `config.toml` that holds `basemaps` as tables is read translated, `archiwista doctor` names it, and the next save of the settings writes `basemaps` as ids; scripts send `basemaps` and the preference `basemap` as ids. Steps: [USAGE.md](https://github.com/Daldek/Archiwista/blob/main/docs/USAGE.md), "Updating to 0.5.0"; changes: [CHANGELOG.md](https://github.com/Daldek/Archiwista/blob/main/docs/CHANGELOG.md).

**Upgrading to 0.4.0 with Obserwator 3.2.0.** Obserwator 3.2 is required (an Obserwator 3.1 beside Archiwista is reported incompatible), and the first start completes the index in place. A version shows its tier („telemetria: dane operacyjne, niezweryfikowane”, „dane operacyjne, niezweryfikowane”) and its publication state („publiczne”, „prywatne”); ČHMÚ's groundwater stations appear, and weekly and hourly series with their coverage but without a chart. Deploy it on a shared store before Obserwator 3.2.0 writes captures or hourly series there; for a store Obserwator 3.2.0 wrote to first, run `archiwista reindex --store <store>` once. Steps: [USAGE.md](https://github.com/Daldek/Archiwista/blob/main/docs/USAGE.md), "Updating to 0.4.0"; changes: [CHANGELOG.md](https://github.com/Daldek/Archiwista/blob/main/docs/CHANGELOG.md).

**Upgrading to 0.3.3 with Obserwator 3.1.0.** The providers' identifiers are their national acronyms without diacritics or legal suffix (Nogat ECO-082): IMGW-PIB's provider is `IMGW` (in `provider`, `--provider`/`?provider=` and a station's reference `<store>/IMGW/<code>`; its keys `pl.imgw.*` are unchanged, its directories are `series/versions/imgw_*` and `stations/versions/imgw_stations`, and the interface and the command line's text still name it „IMGW-PIB”); for ČHMÚ the provider `CHMU`, the dataset keys `cz.chmu.*` and the store directories `series/versions/chmu_*`, `stations/versions/chmu_stations`, `analyses/versions/cz.chmu`; a station's `location_source` is the key of the dataset its position came from (`pl.imgw.hydro_now`, `cz.chmu.meteo_stations`…, or `static`, `user`). Archiwista reads only the new names and translates nothing, so a data root built by Obserwator 3.0 shows no stations or series. The raw root stays as it is (Obserwator 3.1.0 reads its archives' older sidecars under the new names). After `uv sync --locked --all-extras`: build a new data root `<new-data-root>` from the raw root `<raw-root>` with Obserwator 3.1.0 (its CHANGELOG, 3.1.0): `obserwator series build --root <new-data-root> --raw-root <raw-root> --dataset <key>` for each dataset of the series, `obserwator store catalog --root <new-data-root> --raw-root <raw-root> --provider IMGW` and `--provider CHMU`, then `obserwator analyses build --root <new-data-root>`; set it as the store's `obserwator_data` („Katalog danych Obserwatora” in „Ustawienia”, or `obserwator_data` of the store's `[[stores]]` in `config.toml` while the server is stopped); then rebuild the index from it with `archiwista reindex --store <store>`. A project's pins of IMGW-PIB and ČHMÚ series and station catalog versions of the old data root are pinned again from the new one (its archive pins stay valid).

## Deploy

Archiwista runs for one person on one computer by default: the server listens on `127.0.0.1` only and every `/api` request needs the session that the one-time address starts. A server for a team on a local network (sign-in, roles, project sharing; A-ADR-013) is v0.4 "Team", in release 0.3.0: the table `[team]` of `config.toml` ([USAGE.md](https://github.com/Daldek/Archiwista/blob/main/docs/USAGE.md), "Team server"); Windows comes with v1.0. The server is a foreground process (`archiwista serve`); the previews of files are rendered by isolated processes, not by the server.

Archiwista itself writes nothing in a store: from v0.3 a download goes through the producer's API, which writes it, on the command of a person allowed to (`store.write`). The local index and the preview cache live in the user's account. Its own writes, on the command of a person allowed to change the project (`project.write`), are in a project directory only: the project file `archiwista-project.json` with its area in `areas/` (`project-init`, `project-edit`, `project-area`, `project-store`; A-ADR-049), its exports in `exports/<name>/` and `exports/<name>.zip`: copies of the pinned files with `README.txt` (`project-export`), and a snapshot in the data folder of a project (`<project directory>/data/.versions/` by default). A project written by Archiwista 0.5.0 or older keeps its Polish folder names (`obszary/`, `eksport/`, `dane/`, `.wersje/` with `migawka.json`), which Archiwista reads and writes in it until `project-migrate` moves it to the English ones (A-ADR-062); a project in the English names cannot be read by Archiwista 0.5.0 or older nor by Hydrograf 0.8.0 or older. The data folder is indexed read-only. `archiwista doctor` prints the local paths below.

| What | Where | Rebuildable |
|---|---|---|
| settings `config.toml` | `~/.config/archiwista/` | the wizard or the "Ustawienia" (Settings) view |
| index `index.sqlite` | `~/.local/share/archiwista/` | yes: `archiwista reindex` |
| state database `state.sqlite`: accounts and their password hashes, groups, project sharing, preferences, the action log, the feedback reports | `~/.local/share/archiwista/` | **no**: back up with `archiwista state export` (a secret, mode `0600`), restore with `state import`; the feedback reports are not in that export: copy the file with `sqlite3 ~/.local/share/archiwista/state.sqlite ".backup '<backup-dir>/state.sqlite'"` (a secret too: it holds the password hashes) |
| `cache/`: the producer plugins' caches, e.g. unit boundaries (TERYT, KU) and Kartograf's metadata of availability checks | `~/.local/share/archiwista/`, or `<cache_dir>/archiwista/` | yes, from the network |
| `jobs/`: logs of background jobs (90 days, 1 GB at most) | `~/.local/share/archiwista/` | not needed for work |
| `logs/`: the server's logs (below), one file per kind and UTC day, deleted 14 days after its date | `~/.local/state/nogat/archiwista/`, or `<state_dir>/archiwista/` | not needed for work |
| `areas/`: copies of the area files that were loaded | `~/.local/share/archiwista/` | load the file again |
| `previews/`: thumbnails, tiles, local COGs and the LRU account `cache.sqlite` | `~/.local/share/archiwista/`, or `<cache_dir>/archiwista/` | yes, a content-addressed cache, 20 GB by default |
| `<data folder>/.versions/`: consistent snapshots with `snapshot.json` (`.wersje/` with `migawka.json` in a project not yet migrated) | the project directory the user chose | **no**: copy with the project |

**`nogat.toml`.** Archiwista reads five keys of the settings file the Nogat tools share (the path in `NOGAT_CONFIG`, else `~/.config/nogat/nogat.toml`; A-ADR-053, A-ADR-054), each from the table `[archiwista]` before `[nogat]`. A value comes from the first of: Archiwista's own setting, `nogat.toml`, the built-in default (the directories of the table above, Polish, no menu).

| Key | What it changes |
|---|---|
| `data_dir` | the data of the table above (all but `config.toml`) lie in `<data_dir>/archiwista/`, as each tool keeps its data in `<data_dir>/<tool>`; the producers' default store roots `<data_dir>/kartograf` and `<data_dir>/obserwator`, which the wizard offers, come from the same file |
| `cache_dir` | `cache/` and `previews/` lie in `<cache_dir>/archiwista/`; no project's data folder may overlap them |
| `state_dir` | the server's logs lie in `<state_dir>/archiwista/logs/`; by default the user state directory of `nogat`, `~/.local/state/nogat` |
| `lang` | `pl` or `en`: the text for a person on the command line (help, a command's output, the line before an error document); `--json` output stays English and the API follows each request's `Accept-Language` |
| `gui` | the table of the ecosystem's GUIs of this deployment, their registry names with their addresses, e.g. `[nogat.gui]` with `hydrolog = "http://127.0.0.1:8070/"` and `archiwista = "http://127.0.0.1:8090/"` (absolute, or a path on this host): the top bar's menu „Aplikacje” (Nogat's kit) lists them and opens each in its own tab, and „Do Hydrologa” of the station card links „Otwórz Hydrologa” after a copy; without another GUI there is no menu. With Archiwista's own absolute address the start page's Open Graph tags name `og:url` (that address with the request's query) and `og:image` (`static/nogat/og-image.png` under it), which are left out without it or with a path on this host (Nogat DEV-15.18). `archiwista serve` reads it at its start |

A path is absolute after `~` is expanded. The `NOGAT_<KEY>` variables are not read: the data directory holds the state database, which cannot be rebuilt. Without the file nothing moves. A file Archiwista cannot use (not TOML, a key with a value that is not valid, a `gui` that is not a table of addresses, a file `NOGAT_CONFIG` names that does not exist) stops every command but `archiwista doctor`, which reports it. Setting `data_dir` later starts Archiwista on an empty directory: move the files of the old one there first, while the server is stopped.

The local data directory has mode `0700` and the `archiwista` commands run with `umask 077`: other accounts of the computer cannot read the index or the state database. What Archiwista writes in a project's directory (the project file, `areas/`, `exports/`) gets the permissions of its folder instead (A-ADR-058): in a `2750` folder of a group, `0640` files the group reads, as Hydrograf's bootstrap does; keep the folder `0700` to keep the projects private.

**Logs** (Nogat DEV-12.4 to DEV-12.9, [A-ADR-057](https://github.com/Daldek/Archiwista/blob/main/docs/decisions/0057-nogat-server-logs.md)). `archiwista serve` keeps three logs as JSON Lines of `nogat-log/1` (`schemas/nogat/record-1.schema.json`) in `<state_dir>/archiwista/logs/`, `~/.local/state/nogat/archiwista/logs/` by default, one file per kind and UTC day (`access-YYYY-MM-DD.jsonl`, `app-…`, `lifecycle-…`), and deletes each file 14 days after its date, at the start and at every midnight UTC. The access log has one record per request, the refusals of the security checks included: `method`, `path` with its query (the values of tokens, keys, search texts and names dropped), `status`, `bytes`, `duration_ms`, `agent` (`browser`, `bot`, `script` or `none`, never the User-Agent itself) and a random `request_id` that the client never gets; the interface's files (`/static/…`) and the map tiles answered below 400 are left out. No log holds an IP address or a cookie. The application log has the warnings and errors of the server and of its job and render processes (a job's own log stays in „Dziennik” of the job); the lifecycle log has the start (the origin, the listening address, the mode and whether the server serves TLS, never a token), the stop and the deletions. Standard error, and so the journal of a service, gets only the lifecycle records and the errors reduced to their type, whatever `--verbose`, `--quiet` or `ARCHIWISTA_LOG_LEVEL` say. The command that reads them, oldest first, without the routine requests (`<state_dir>` is `~/.local/state/nogat` unless `nogat.toml` names another):

```sh
jq -cs 'sort_by(.time)[] | select(.kind != "access" or .status >= 500)' <state_dir>/archiwista/logs/*.jsonl
```

## Capabilities

| Task | CLI (`--json`) | HTTP (`/api/v1`) |
|---|---|---|
| State of the server, sources, index and stores | `archiwista status` | `GET /health` |
| Producer plugins and their state | `archiwista sources` | `GET /sources` |
| Search the catalog | `archiwista search [QUERY] [options]` | `GET /slots` |
| Card of a file and of one version | `archiwista entry STORE SLOT`, `archiwista version STORE VERSION` | `GET /stores/{store}/slots/{slot}`, `GET /stores/{store}/versions/{version}` |
| Projects: the list, a card; a new project, its name and description, its area, the store of a producer | `archiwista projects`, `project PROJECT`, `project-init DIR [--name NAME] [--description TEXT] [--area-id AREA]`, `project-edit PROJECT [--name NAME] [--description TEXT]`, `project-area PROJECT (--area-id AREA \| --clear)`, `project-store PROJECT PRODUCER --store STORE` | `GET /projects`, `GET /projects/{project}`, `POST /projects`, `PATCH /projects/{project}`, `PUT …/area`, `PUT …/stores/{producer}` |
| A project's exports: copies of its pinned files in category folders (`NMT/`, `BDOT/`, `ORTO/`…) with `README.txt` in `exports/NAME/`, optionally a ZIP, and their list | `archiwista project-export PROJECT NAME [--group SET …] [--zip]`, `project-exports PROJECT` | `POST /projects/{project}/exports`, `GET /projects/{project}/exports`, `GET /projects/{project}/exports/{name}/zip` |
| A project's activity: its changes and its jobs from the action log, newest first | `archiwista project-activity PROJECT [--limit N] [--cursor ID]` | `GET /projects/{project}/activity` |
| Remove a project from Archiwista, never its data: its file, area files and exports go; the data folder, its snapshots and any other file stay, and so do the pinned versions in the store | `archiwista project-delete PROJECT --yes` | `DELETE /projects/{project}` |
| Move a project written by 0.5.0 or older to the English folder names (`areas/`, `exports/`, `data/`, `.versions/`, `snapshot.json`, the marker `layout`), or only plan it; `archiwista doctor` names each project's layout | `archiwista project-migrate PROJECT [--check]` | `POST /projects/{project}/migration` |
| Pin versions the store holds into a project's group, remove pins or a group, close or reopen a group in the making | `archiwista project-pin PROJECT GROUP (--version STORE:PATH … \| --query JSON) [--from SOURCE] [--add \| --open]`, `project-unpin PROJECT GROUP [--pin PRODUCER:PATH …]`, `project-close PROJECT GROUP`, `project-reopen PROJECT GROUP` | `POST /projects/{project}/groups`, `POST …/groups/{group}/pins`, `POST …/groups/{group}/unpin`, `DELETE …/groups/{group}`, `POST …/groups/{group}/close`, `POST …/groups/{group}/reopen` |
| Jobs over a project's groups: hash the pinned files, compare the pins with the source, pin a group anew to the newer versions, download the missing pins again; a re-pin and a restore may confirm the plan of the group's check | `archiwista project-verify PROJECT [GROUP …]`, `project-check PROJECT [GROUP …]`, `project-repin PROJECT GROUP [--plan JOB]`, `project-restore PROJECT [GROUP …] [--plan JOB]` | `POST /projects/{project}/jobs` (`plan_job`) |
| Preview of a file or a version, optionally as PNG | `archiwista preview REF [--build] [--output FILE.png]` | `GET` and `POST …/preview`, `GET …/preview.png` |
| Prepare the first look at current versions ahead (thumbnail, map overview) in the preview cache | `archiwista preview-warm [--store STORE] [--product PRODUCT] [--segment SEGMENT] [--project PROJECT] [--area-id AREA]` | `POST /previews/warm` |
| Compare the metadata of two objects | `archiwista compare REF REF` | `GET /compare?a=REF&b=REF` |
| Years and campaigns of a local layer | `archiwista layers --store ID --product NAME [--area-id ID]` | `GET /local-layers` |
| Own data of a project: files, scan, snapshots | `archiwista files`, `file`, `own-scan`, `snapshot PROJECT FILE [--plan \| --note TEXT]` | `GET /projects/{project}/files`, `POST /projects/{project}/scan`, `POST …/snapshots` |
| Producers' commands: the catalog, a pasted line read into a call, a check without the network, the line of a call, the call that selects a stored version again | `archiwista commands list`, `parse PRODUCER LINE`, `validate PRODUCER COMMAND`, `format PRODUCER COMMAND`, `archiwista version-command STORE VERSION` | `GET /commands`, `POST /commands/parse`, `/commands/validate`, `/commands/format`, `GET /stores/{store}/versions/{version}/command` |
| What the source has for a kept area and a product: the last report with a row per year (coverage label, ranked variants, store badge), a check at the source | `archiwista availability show AREA --product PRODUCT [--store STORE]`, `availability check AREA --product PRODUCT [--force]` | `GET /availability`, `POST /availability` (a report younger than seven days, else a background job) |
| Rebuild the index | `archiwista reindex [--store STORE]` (a full scan in the foreground) | `POST /stores/{store}/scan` (a background job) |
| One-time session address, for example for an agent | `archiwista token [--json \| --revoke-all]` | `POST /session/tokens` |
| Accounts, groups, project sharing, state backup | `archiwista users`, `groups`, `share`, `state export` and `state import` | `/users`, `/groups`, `/projects/{project}/access`; the backup: none |
| Feedback ("Zgłoś uwagę" in the top bar): send a report; administrators read, mark and delete them in the view "Zgłoszenia" (or with `sqlite3 state.sqlite "SELECT id, created_at, user_id, message FROM feedback ORDER BY id DESC"`) | none | `POST /feedback`, `GET /admin/feedback`, `PATCH`/`DELETE /admin/feedback/{id}` |

The read commands work without a running server: they use the local index and the services that the HTTP routes use. Building a preview, preparing previews ahead, scanning own data, making a snapshot and checking the availability at the source run as jobs in worker processes, in the foreground in the CLI and in the background in the server. The log goes to standard error, never to standard output; `--verbose` (debug) or `--quiet` (errors only), before or after the command name, sets its level, and without them the variable `ARCHIWISTA_LOG_LEVEL` (`debug`, `info`, `warning`, `error`; default `warning`) does. `archiwista serve` follows that level until it serves; then it keeps its own logs (above), whatever the level.

## For AI agents

The guide for scripts and agents is [AGENT_API.md](https://github.com/Daldek/Archiwista/blob/main/docs/AGENT_API.md): the HTTP session, filters, paging, background jobs and errors. The full schema is `/api/v1/openapi.json` of a running server (it needs a session) and the interactive documentation is `/api/docs` (in local mode). With `--json` a command prints only JSON of the schema of the API answer on standard output. There is no MCP server.

Archiwista never writes to a store itself: a download goes through the producer's API and needs `store.write`; its only own writes outside its index and cache are the project file (`archiwista-project.json`, its area), its exports and snapshots, which need `project.write`, and `archiwista snapshot PROJECT FILE --plan` shows what a snapshot would do without writing. Always pass `--json`, and decide on `code` and `details.reason` of an error, never on its text.

## Related tools

| Tool | Relation |
|---|---|
| [Kartograf](https://github.com/Daldek/Kartograf) | writes the stores that Archiwista reads; the only importer of it is the adapter in `src/archiwista/adapter/kartograf/` |
| [Obserwator](https://github.com/Daldek/Obserwator) | writes the IMGW-PIB and ČHMÚ archives, series and station catalogs; an optional plugin (`archiwista[obserwator]`), imported only by the adapter in `src/archiwista/adapter/obserwator/` |
| [Nogat](https://github.com/Daldek/Nogat) | the ecosystem: the standard 1.1 that this repository follows and the error registry |
| QGIS | analysis and editing of the files that Archiwista shows; the QGIS plugin is in the Kartograf repository |

## Errors and exit codes

Errors use the shared [Nogat error registry](https://github.com/Daldek/Nogat/blob/main/standards/ERROR_REGISTRY.md): an HTTP problem (`application/problem+json`) or, on the command line, nothing on standard output and the document `archiwista-error/1` as the last line of standard error. The most common codes:

| Code | Exit | Meaning and what to do |
|---|---|---|
| `validation_error` | 2 | invalid input: see `errors`; a wrong use of the command line is the same |
| `not_found` | 3 | an unknown store, slot or project, or a project you may not see |
| `conflict` | 4 | a job that writes this index already runs: follow it instead of retrying |
| `missing_dependency` | 6 | a producer plugin is missing or has an unsupported version: run the command in `hint` |
| `store_unavailable` | 8 | the store cannot be read (an unmounted share): connect it, then `archiwista reindex`; or the producer refuses the directory (for Kartograf: no `kartograf-store.json`, `reason` `no_marker`): run the command in `hint` once |
| `forbidden` | 12 | the session or the role does not allow it |

A job that does not succeed exits `10` (partial), `11` (failed) or `130` (cancelled or interrupted), and `archiwista doctor` exits `10` or `11` when checks fail: these are outcomes, not errors, and print no error document. The texts of errors are English, and Polish for the request header `Accept-Language: pl`; the command line prints its text for people in Polish, or in English with `lang = "en"` of `nogat.toml`.

## Data and licensing

Archiwista holds no data of its own besides the project files it writes on a person's command (`archiwista-project/1`, an open JSON format): it shows what the producers wrote, with the metadata of each file's sidecar (`kartograf-meta/1`, `obserwator-meta/1`), which carries the licence of the data. The data sources and their terms are those of Kartograf and Obserwator. Every view, answer, command output, hand-off and export with data of IMGW-PIB or ČHMÚ carries the lines their terms require, verbatim, with the links to the IMGW-PIB terms that apply (`attribution` and `terms_notice`; `ATTRIBUTION.txt` in an export; A-ADR-055, Nogat DEV §20, ECO-065). The map's base maps are Nogat's shared catalogue (A-ADR-061): OpenFreeMap's vector tiles of OpenStreetMap data by default, GUGiK's OSM base map and orthophoto (Poland only) to choose, and those a deployment adds, each with its credit in the map's corner; in offline mode there is none, and the jobs that need the network are refused. The code is under the MIT licence. Third-party files in the package keep their own licences beside them: the interface's libraries (`src/archiwista/web/vendor/`), Swagger UI (`src/archiwista/api/swagger/`), and the list of common passwords of the password policy (`src/archiwista/auth/common-passwords.txt`, derived from SecLists by Daniel Miessler, MIT, `common-passwords.LICENSE`; its source, commit and rule are in `common-passwords.json`).

## Documentation

| Document | Content |
|---|---|
| [CHANGELOG.md](https://github.com/Daldek/Archiwista/blob/main/docs/CHANGELOG.md) | changes by release |
| [USAGE.md](https://github.com/Daldek/Archiwista/blob/main/docs/USAGE.md) | the user guide of 0.7.0: the views, projects and own data, jobs, the action log, IMGW and ČHMÚ stations, the team server |
| [AGENT_API.md](https://github.com/Daldek/Archiwista/blob/main/docs/AGENT_API.md) | the HTTP API and the CLI with `--json` for scripts and AI agents |
| [PRD.md](https://github.com/Daldek/Archiwista/blob/main/docs/PRD.md) | product requirements: problem, users, requirements, success measures, open decisions |
| [SCOPE.md](https://github.com/Daldek/Archiwista/blob/main/docs/SCOPE.md) | scope: the MVP, what is out of it, stages with gates, dependencies on the producers, risks |
| [SPEC.md](https://github.com/Daldek/Archiwista/blob/main/docs/SPEC.md) | the detailed specification: use cases, data model and index, architecture, interface, API, security, requirements for the producers, roadmap with acceptance criteria |
| [ARCHITECTURE.md](https://github.com/Daldek/Archiwista/blob/main/docs/ARCHITECTURE.md) | the architecture of the code; the format of the store is in Kartograf's `docs/ARCHITECTURE.md` |
| [DECISIONS.md](https://github.com/Daldek/Archiwista/blob/main/docs/DECISIONS.md) | decisions (ADR) |
| [docs/plans/](https://github.com/Daldek/Archiwista/tree/main/docs/plans) | the plans: v0.1 and v0.2 executed, the later ones built in `develop`; contracts between steps, steps with acceptance, the gate |
| [docs/reports/](https://github.com/Daldek/Archiwista/tree/main/docs/reports) | measurements and acceptance of v0.1 to v0.3, the LAN runbook and the security checklist of v0.4 |
| [PROGRESS.md](https://github.com/Daldek/Archiwista/blob/main/docs/PROGRESS.md) | the current state and open matters |
| [mockup/](https://github.com/Daldek/Archiwista/tree/main/mockup) | a clickable mockup of the interface (`mockup/README.md` tells how to run it) |

Archiwista replaces subproject 5 of the Kartograf roadmap ("web GUI"); the QGIS plugin (subproject 4) stays in the Kartograf repository.

## Development

Read [CLAUDE.md](https://github.com/Daldek/Archiwista/blob/main/CLAUDE.md) first, then [CONTRIBUTING.md](https://github.com/Daldek/Archiwista/blob/main/CONTRIBUTING.md) (it also holds the contributor licence agreement). The gate runs ruff, mypy, pytest with coverage and the commit check; contributors run it as `GATE_CHECK_AUTHOR=0 scripts/gate.sh`:

```bash
scripts/gate.sh    # ruff format, ruff check, mypy, pytest with coverage, the commit check
```

The gate (DEV-7.6) runs from a git working directory and applies `uv sync --locked --all-extras`. By default `pytest` leaves out the tests marked `live`, `perf` and `smb` (real stores, the store of 50,000 slots, an SMB 3 share), runs the interface tests in Chromium (those that depend on the engine also in Firefox) and requires 80% coverage. The measurements and their method are in the reports of [v0.1](https://github.com/Daldek/Archiwista/blob/main/docs/reports/v0.1-measurements.md), [v0.2](https://github.com/Daldek/Archiwista/blob/main/docs/reports/v0.2-measurements.md) and [v0.3](https://github.com/Daldek/Archiwista/blob/main/docs/reports/v0.3-measurements.md).

## Status, licence, author

Release **0.8.3** (tag `v0.8.3`), a patch from `v0.8.2`, with Obserwator 3.10.1 (tag `v3.10.1`; was 3.10.0) and Kartograf 0.12.0 (tag `v0.12.0`) as in 0.8.2: „Dziennik” of a job in „Zadania” follows the job's log while the job waits or runs, and Obserwator's hotfix 3.10.1 asks IMGW-PIB's hydro-back only what it takes since 2026-12-17 ([CHANGELOG.md](https://github.com/Daldek/Archiwista/blob/main/docs/CHANGELOG.md)).

Release **0.8.2** (tag `v0.8.2`), a patch from `v0.8.1`, with Obserwator 3.10.0 (tag `v3.10.0`) and Kartograf 0.12.0 (tag `v0.12.0`) as in 0.8.1: a job no longer hangs when a scan holds the local index while the job reports its progress ([CHANGELOG.md](https://github.com/Daldek/Archiwista/blob/main/docs/CHANGELOG.md)).

Release **0.8.1** (tag `v0.8.1`), a patch from `v0.8.0`, with Obserwator 3.10.0 (tag `v3.10.0`) and Kartograf 0.12.0 (tag `v0.12.0`) as in 0.8.0: a thread's connection to the local index is closed when the thread ends, so the server no longer runs out of file descriptors after enough idle periods ([CHANGELOG.md](https://github.com/Daldek/Archiwista/blob/main/docs/CHANGELOG.md)).

Release **0.8.0** (tag `v0.8.0`), a minor from `develop`, Archiwista's part of Nogat's release set v0.9.0 (candidate-24), with Obserwator 3.10.0 (tag `v3.10.0`) and Kartograf 0.12.0 (tag `v0.12.0`): the download schedule (A-ADR-065), the default store and project directory of `nogat.toml` and a project's store without `root` (A-ADR-066; [CHANGELOG.md](https://github.com/Daldek/Archiwista/blob/main/docs/CHANGELOG.md)).

Release **0.7.3** (tag `v0.7.3`), a patch from `v0.7.2`, Archiwista's part of Nogat's release set v0.8.0 (candidate-23), with Obserwator 3.9.8 (tag `v3.9.8`) and Kartograf 0.12.0 (tag `v0.12.0`) as in 0.7.2: the Obserwator pin only (A-ADR-024 erratum 12; [CHANGELOG.md](https://github.com/Daldek/Archiwista/blob/main/docs/CHANGELOG.md)).

Release **0.7.2** (tag `v0.7.2`), a patch from `v0.7.1`, Archiwista's part of Nogat's release set v0.8.0 (candidate-22), with Kartograf 0.12.0 (tag `v0.12.0`) and Obserwator 3.9.7 (tag `v3.9.7`): the pins only; Archiwista reads Kartograf 0.12 (`>=0.12.0,<0.13`), so a Kartograf 0.11 beside it is reported incompatible (A-ADR-024 erratum 11; [CHANGELOG.md](https://github.com/Daldek/Archiwista/blob/main/docs/CHANGELOG.md)). Release **0.7.1** (tag `v0.7.1`), a patch from `develop` with Obserwator 3.9.0 (tag `v3.9.0`): every provider's attribution lines and name from Obserwator's registry (SMHI, Syke, FMI).

Release **0.7.0** (tag `v0.7.0`), a minor from `develop`, with Kartograf 0.11.0 (tag `v0.11.0`) and Obserwator 3.7.0 (tag `v3.7.0`): the map opens on the whole extent of the data, also from an old bookmark holding nothing but a position, with the button „Pokaż cały zasięg danych” above the zoom buttons; a file of one administrative unit (a BDOT10k county, a TERYT unit, a ČÚZK cadastral territory) is drawn as its unit's boundary from the store's PRG or RUIAN package, after the next full scan; `extent` in `GET /map/footprints` and `GET /map/stations`; the index completed in place; and the data root's `profiles/` listed (A-ADR-064, A-ADR-063 erratum 1; [CHANGELOG.md](https://github.com/Daldek/Archiwista/blob/main/docs/CHANGELOG.md)).

Release **0.6.0** (tag `v0.6.0`), a minor from `develop`, with Kartograf 0.10.1 (tag `v0.10.1`) and Obserwator 3.5.1 (tag `v3.5.1`) as in 0.5.1: Obserwator's data root is read with its trees `catchments/` (a store holding them was no longer scanned by 0.5.0 and 0.5.1) and `profiles/` (Copernicus Marine's profiles, listed as versions per dataset and month once Archiwista's Obserwator lists them), and a tree Archiwista does not place is left out of a scan with the warning `unknown_tree` instead of failing it (A-ADR-063; [CHANGELOG.md](https://github.com/Daldek/Archiwista/blob/main/docs/CHANGELOG.md)).

Release **0.5.1** (tag `v0.5.1`), a patch from `v0.5.0`, Archiwista's part of Nogat's release set v0.7.1 (candidate-20), with Kartograf 0.10.1 (tag `v0.10.1`) and Obserwator 3.5.1 (tag `v3.5.1`) and Nogat's kit 1.4.2: a project's folders in English within `archiwista-project/1` (`areas/`, `exports/`, `data/`, `.versions/`) with the marker `layout` and `archiwista project-migrate` for a project of the old names (A-ADR-062), the guide at `/guide`, the start page's social preview tags and the kit mark as the favicon. A project in the new names cannot be read by Archiwista 0.5.0 or older nor by Hydrograf 0.8.0 or older ([CHANGELOG.md](https://github.com/Daldek/Archiwista/blob/main/docs/CHANGELOG.md)).

Release **0.5.0** (tag `v0.5.0`), Archiwista's part of Nogat's release set v0.7.0 (candidate-19), with Kartograf 0.10.0 (tag `v0.10.0`) and Obserwator 3.5.0 (tag `v3.5.0`) and Nogat's kit 1.4.1: the map's base maps from Nogat's shared catalogue with the orthophoto, own copies and own base maps (A-ADR-061), and the station charts drawn by the kit's chart module with the ecosystem's gestures (A-ADR-060).

Release **0.4.0** (tag `v0.4.0`), with Obserwator 3.2.0 (tag `v3.2.0`; Nogat ECO-084, ECO-085) and Kartograf 0.8.2 (tag `v0.8.2`), following Nogat's standard 1.1: a version's tier and publication state, ČHMÚ's groundwater stations and the weekly and hourly series with their coverage, the index completed in place at schema version 1 (A-ADR-059).

Release **0.3.3** (tag `v0.3.3`), with Nogat's release round of 2026-11-21: Obserwator 3.1.0 with the providers' identifiers `IMGW` and `CHMU`, the providers' strip folded to one line on a phone, Nogat's kit 1.1.0, the files Archiwista names as `archiwista_<content>_<qualifiers>.<extension>` and a fix of page errors in Firefox; 0.3.1 and 0.3.2 fixed defects ([CHANGELOG.md](https://github.com/Daldek/Archiwista/blob/main/docs/CHANGELOG.md)). Release **0.3.0** (the first tag, `v0.3.0`; a member of the first joint release of the Nogat ecosystem): v0.3 "Actions" (availability at the source, downloads through the producer's API), v0.4 "Team", projects in Archiwista's own file (A-ADR-049) and the Obserwator source with the station views of v0.5 "IMGW stations", as one release. Before it, 0.2.0 "Previews" (2026-10-20): the local index, the map and the catalog of a Kartograf store, file previews, the Fan and the Timeline, comparison with the curtain, and own data of a project with snapshots. Next: the rest of v0.5, v0.6 "PL + CZ"; the MVP is v1.0 ([SCOPE.md](https://github.com/Daldek/Archiwista/blob/main/docs/SCOPE.md)). The API may change until v1.0.

MIT licence: [LICENSE](https://github.com/Daldek/Archiwista/blob/main/LICENSE).

Author: [Piotr de Bever](https://www.linkedin.com/in/piotr-de-bever/).

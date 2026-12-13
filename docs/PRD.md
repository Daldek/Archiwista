# PRD: Archiwista

2026-10-17 · @Piotr

**Status:** draft for approval · **Licence:** MIT · **Scope and stages:**
[`SCOPE.md`](SCOPE.md) · **Details:** [`SPEC.md`](SPEC.md) · **Decisions:**
[`DECISIONS.md`](DECISIONS.md)

This document says **what** Archiwista does, **for whom** and **why**. It does
not describe technology: the architecture was settled in stage 0 (user decision
2026-10-18; [SPEC 5](SPEC.md#5-architecture), [A-ADR-004](DECISIONS.md#adr-004-python-server-with-fastapi) to 008, 013, 015, 028). Where they disagree on
scope and priorities, the PRD and [SCOPE](SCOPE.md) take precedence over the [SPEC](SPEC.md). The
interface is Polish; the names of views and controls are given in English with
the Polish label on first use.

## Goal and problem

Archiwista is a web application for working with a data store: the spatial
data that Kartograf writes and the IMGW-PIB measurement data that Obserwator
writes. It shows what is in the store, checks what is available and current at
the source, and acts (downloads, updates and pins data in projects) without
knowing the CLI or the directory layout.

The problem: the Kartograf store grows quickly (tens of thousands of files,
several versions of the same sheet, many projects that pin different versions,
PL and CZ data in different systems, a local disk or a network share). Simple
questions today need the CLI, the rules of the `data/` directories and reading
JSON files:

- "What do I have in the store for this catchment, and from which year?"
- "From which year does the source have a complete set of sheets for this
  area?"
- "Is there a newer flight than the one a project uses?"
- "Which files did project X use, and are they untouched?"
- "Which gauges in this catchment have continuous daily discharge since 1951?"
- "Has IMGW published a new year or corrected an old one?"

The character of the product: a **store manager**, not a GIS program or a
calculation program. Archiwista orders data to be downloaded and updated, but
has no mechanism of its own to download or process it: every action on data is
done by the public API of the producer (Kartograf or Obserwator), and the source
of truth is the files in the store (sidecars) and, for projects, the project file
that Archiwista writes in the project directory ([A-ADR-049](decisions/0049-projects-in-archiwista.md)).

The code is open (MIT). Archiwista replaces subproject 5 of the Kartograf
roadmap ("web GUI").

## Users and their needs

| User | Stage | Key question | Needs |
| --- | --- | --- | --- |
| A hydrologist preparing data for a model (knows QGIS, rarely the CLI) | MVP | What is available for my catchment, and from which year? | area on the map → availability with coverage labels → download; gauges in the catchment with the coverage of series |
| A GIS specialist (knows Kartograf and the CLI) | MVP | Which versions do I have, are there newer ones, how do they differ? | a review of versions and campaigns, freshness, previews, PL/CZ border data |
| A project team (several people, a shared store on an SMB share) | MVP | Who downloaded what, and which projects use which data? | one server on the local network, sign-in and roles, a shared queue without double downloads, an action log |
| A developer of Hydrograf, Hydrolog, Retman | MVP | Where is the immutable version of this file or series? | version paths for scripts, store state, projects |
| A user preparing data for QGIS and calculations | after the MVP | How do I load this in one move, or order it in a sentence? | a QGIS set, a natural-language assistant, mosaics, comparisons |

A shared need: **human names and a clear plan**: "NMT 1 m · PL-1992 ·
EVRF2007", not `nmt/pl_1992_1m_evrf2007`; before every action: what, how many
files, how many are already local, how much data, where to.

## Product description

The main flow: **map → area → product → result**. The user selects an area
(rectangle, polygon, geometry file, sheet code, TERYT, KU, country), chooses a
product and at once sees the state of the store (no network), and in the
background a check at the source: years (campaigns, releases) with coverage
labels ("full", "full · 2 campaigns", "partial · 58%", "no data") and the store
badge ("downloaded 5/12"). From a year row: "Download…" → the plan window → a
background job with progress and cancellation.

The MVP views: "Map" (footprints, stations, area selection), "Fan" (Wachlarz:
the years of a result as thumbnails, each shown whole), "Catalog" (list and
search, also data without location), "File card" and "Station card",
"Projects", "Store" (usage and problems), "Jobs", "Settings". Vocabulary and
sketches: [SPEC 2](SPEC.md#2-glossary) and 6, the mockup `mockup/`.

**What Archiwista is not** ([SPEC 1.3](SPEC.md#13-boundaries-what-archiwista-is-not)): a GIS program (analyses belong to
QGIS); its own mechanism for downloading or processing (it orders them from the
producers); a tool for deleting data from the store; a hydrological analysis
program (Hydrolog, Retman); a source of current IMGW data (states, warnings);
a data editor or a history system of single objects; a replacement for the
Kartograf QGIS plugin.

## Views by kind of data

Views are made from unit footprints (the extent of a file from the producer),
the availability report from the source and the state of the store; previews
come only from data in the store or from source services that have a time
dimension. Years that are not downloaded and have no such service have, in the
"Fan", only footprints in the coverage colours. The mockup shows the same
current picture from the GUGiK WMS for every year; that is a simplification of
the mockup, not a property of the data.

| Kind of data | Unit and footprint | "Map" | "Fan" (layer = year, campaign, release) | Coverage and changes |
| --- | --- | --- | --- | --- |
| Rasters from sheets (NMT, NMPT, LAZ, orthophoto) | sheet (code), CZ tile | sheets in the coverage and campaign colours | footprints + a preview of downloaded sheets; for the orthophoto also years not downloaded, from the GUGiK WMS with a time dimension (1995 to 2025) | year labels (6.4); changes: metadata comparison and the curtain (v0.2), difference model (v1.3) |
| Unit products (BDOT10k, BDOO, 3D models, CORINE) | administrative unit (county, TERYT), boundaries from PRG | units of the area: package present / missing / in the store | unit footprints + a render of chosen layers from downloaded packages, clipped to the area | release labels (KD-4, v0.3); changes: a difference of releases by feature class (vector comparison at the producer, later) |
| National files and area results (PRG, ZABAGED, RUIAN…) | the country or the area of the task | extent | one "current" entry or versions by date | versions by download or release date |
| IMGW stations (also ČHMÚ from v0.6) | station point; without location: the "Catalog" | points in the coverage colours of the chosen variable, with a provider badge | none (the data describes time, not area): the "Timeline" stations × years | coverage labels of series ([A-ADR-021](DECISIONS.md#adr-021-coverage-labels-of-imgw-series)) |
| Own project data (for example a sewer network) and the general kind (any raster or vector file) | extent from the file | extent and preview in the view, together with the project data | snapshots as layers | no remote source: no availability labels; "changed since the snapshot of …"; metadata comparison of snapshots |

## Functional requirements

The stage in brackets is the version from [`SCOPE.md`](SCOPE.md). Details of
each requirement: the [SPEC](SPEC.md) section named.

**F1. Stores and index** ([SPEC 4](SPEC.md#4-data-model-and-index))

- F1.1 Configuration of several stores (for example local and team); a store is a Kartograf directory and/or Obserwator's raw root and data root ([A-ADR-056](decisions/0056-obserwator-raw-and-data-roots.md)). (v0.1)
- F1.2 A local index of the store built from sidecars through the producers' APIs, and of the projects built from their project files (`archiwista-project.json`); full and incremental scan, view refresh before the answer. The index is a cache: it can be deleted and rebuilt. (v0.1; project files: projects)
- F1.3 The index state is always visible ("Index from 14:02, scan in progress: 63%"); the interface never waits for a scan. (v0.1)
- F1.4 Work on an SMB share, also mounted read-only; a disconnected share means a banner and an unchanged index, and after reconnecting a refresh without a rebuild. (v0.1)
- F1.5 Data sources as add-ons: without Obserwator the application works in full for Kartograf data, and the Obserwator source is explicitly "unavailable" ([A-ADR-024](DECISIONS.md#adr-024-data-sources-as-plugins-kartograf-required-imgwtools-optional)). (v0.1)
- F1.6 One place for paths: without stores in its own settings Archiwista takes one default store from the producers' directories under `nogat.toml`'s data directory, and its project directory `<data_dir>/projects`; a project may name its store without a path, meaning this computer's store, so it opens again after the storage moved ([A-ADR-066](decisions/0066-default-store-and-projects-from-nogat-toml.md), Nogat DEV-18.7, [SPEC 5.5](SPEC.md#55-configuration-and-startup)). (release 0.8.0)

**F2. Map and area** ([SPEC 5.4](SPEC.md#54-map-basemaps-and-tiles), 6.3)

- F2.1 A map with the footprints of versions in the store and a basemap (grey OSM, offline mode). (v0.1)
- F2.2 Area selection: rectangle, polygon, sheet code, TERYT, KU, geometry file; by the name of a municipality or county. (v0.1; names: v0.3)
- F2.3 The state of the store for an area and product without a network ("83% of the area local"). (v0.1)

**F3. Catalog and search** ([SPEC 6.6](SPEC.md#66-search-and-filters), 6.8)

- F3.1 The "Catalog": a list with filters (product, data year, variant, project, state) and a group of data without location. (v0.1)
- F3.2 Search by identifier with recognition of the kind: sheet code, TERYT, request number, the beginning of a SHA-256 sum, IMGW station code. (v0.1; stations: v0.5)

**F4. File card and versions** ([SPEC 3](SPEC.md#3-use-cases) UC-04, 6.5)

- F4.1 The version timeline of a slot: current, full, labels (campaign, release), which projects pin which version. (v0.1)
- F4.2 Metadata in plain words and the raw value one click away; the licence with "Copy attribution"; copying the version path. (v0.1)

**F5. Previews** ([SPEC 5.7](SPEC.md#57-previews), 8.5 levels 1 and 2)

- F5.1 A preview of every file type in the store or the reason it has none; the same file is not computed twice; a limit of the preview memory. (v0.2)
- F5.2 The "Fan" and the "Timeline" of local data years; metadata comparison of two versions and the curtain on the map. (v0.2)
- F5.3 Pre-building of thumbnails and a low-zoom overview (without all tiles) of current versions in a background job: after an index refresh for new versions when an administrator turns it on (off by default), or on request with a product/segment, project and area filter through the CLI or API; low priority against interactive previews, cancellation, a memory limit that does not evict recently used previews, a read of the store without a network and with project visibility kept. (v0.3; user decision 2026-10-19)

**F6. Availability and coverage labels** ([SPEC 6.4](SPEC.md#64-coverage-labels), [A-ADR-010](DECISIONS.md#adr-010-year-coverage-labels-and-the-store-badge), 017)

- F6.1 A check at the source for an area and product (PL and CZ elevation) in the background; the last report with its date is available without a network. (v0.3)
- F6.2 Year coverage labels and the store badge; a variant is product, year, system, resolution, vertical datum, request (formats as badges). (v0.3)
- F6.3 Coverage of releases of unit products (BDOT10k and its archive, BDOO, 3D models, CORINE): which units of the area have a package in a given release (KD-4; user decision 2026-10-18). (v0.3)
- F6.4 Years of PL images (orthophoto, true orthophoto, intensity) with the completeness of sheets from the index (KD-3; user decision 2026-10-18). (v0.3)

**F7. Actions** ([SPEC 3](SPEC.md#3-use-cases) UC-01, UC-05, UC-15; 5.6)

- F7.1 The "plan window" before every action with a network or a write: what, how many files, how many local, size, where to, a CLI command to copy. (v0.3)
- F7.2 Download from a form and from a pasted `kartograf …` command. (v0.3)
- F7.3 Background jobs: progress, producer messages unchanged, cancellation without partial versions; a server restart means "interrupted", and a retry does not download finished units. (v0.3)
- F7.4 A freshness check of a segment, an area or a project, and "Download newer" by the same plan. (v0.3)
- F7.5 A download schedule: entries of the producers' commands run as background downloads at set times (systemd's calendar syntax with a time zone), one after another where an entry waits for another, a missed time caught up once at the start, and a command alerting when a run fails; administrators edit the entries in the „Harmonogram” (Schedule) tab of „Zadania” (Jobs) or in the configuration file ([A-ADR-065](decisions/0065-download-schedule.md), [SPEC 4.3](SPEC.md#43-local-index), 9.2). (release 0.8.0)

**F8. Projects** ([SPEC 4.7](SPEC.md#47-projects), UC-06, UC-07)

- F8.1 A project of Archiwista ([A-ADR-049](decisions/0049-projects-in-archiwista.md); the producers keep none): a file in the project directory with a name, a description, an area and groups of pinned versions; the project card with the area on the map, groups and pins with their state, and the usage index ("Pinned in: Raba (NMT 2023)"). (v0.1 for the usage index; the rest: projects)
- F8.2 Pinning what the store holds, without the network, from "Stan lokalny", the "Catalog" and the file card (any version, older ones too), and pinning new data from the plan window ("Add to project"). (projects)
- F8.3 Project jobs: verification of sums without the network, update check, re-pinning and restoring missing versions through the producers' commands; a version whose command the producer cannot rebuild is pinned, and its check and restore are disabled with the reason. (projects)
- F8.4 A project's activity from the action log, and its exports in `exports/<name>/` (optionally a ZIP): copies of the pinned files in category folders with `README.txt`. (projects)

**F9. Store health** ([SPEC](SPEC.md) UC-13)

- F9.1 Usage by product (each version counted once) and problems with an explanation and a repair command; the reports "unused by any project" and "non-current versions", with nothing deleted. (v0.1)

**F10. Team mode** ([SPEC 10.2](SPEC.md#102-team-mode-and-permissions-model-from-v01-login-from-v04-extensions-from-v11-and-v12), UC-14)

- F10.1 One server on the local network, sign-in (local accounts or a reverse proxy), account management and a project sharing screen in the interface, groups managed in Archiwista (groups from LDAP/AD deferred, [A-ADR-046](decisions/0046-team-sign-in-sessions-and-tls.md)), on the permissions model F16. (v0.4)
- F10.2 A shared job queue without double downloads, a history and action log, limits per person, file download over HTTP, path aliases per client. (v0.4)

**F11. IMGW data** ([SPEC 4.8](SPEC.md#48-imgw-data-datasets-stations-series), 6.7, UC-16, UC-17, UC-19)

- F11.1 Stations on the map, in the "Catalog" (also without location, with a river and hydrographic code filter) and in the "summary". (v0.5)
- F11.2 Coverage labels of series for each variable separately, in hydrological and calendar years with a switch; all stations, also with gaps. (v0.5)
- F11.3 The "Station card" with a chart (gaps as breaks, no interpolation) of daily and monthly series and of the annual maximum and minimum found in the half-year characteristics, versions and IMGW formulas; station comparison. No other statistical calculations ([A-ADR-051](decisions/0051-monthly-and-annual-charts.md)). (v0.5)
- F11.4 Freshness of archives (a new publication, a new year) and their synchronisation as Obserwator background jobs with the plan window and an `obserwator …` command; Obserwator builds the series offline ([A-ADR-056](decisions/0056-obserwator-raw-and-data-roots.md)). (v0.5)
- F11.5 IMGW archive and series versions pinned in projects (projects); the check, re-pin and restore of archive versions through the Obserwator actions (series pins are `not_checkable`, [A-ADR-056](decisions/0056-obserwator-raw-and-data-roots.md)). (v0.5)

**F15. Own data and snapshots** ([SPEC 4.7.1](SPEC.md#471-own-data-and-snapshots-v02-a-adr-027), [A-ADR-027](DECISIONS.md#adr-027-own-data-in-the-project-directory-and-archiwista-snapshots))

- F15.1 A folder of own data assigned to a project (by default `<project folder>/data/`, another can be set); raster and vector files indexed read-only: extent, system, layers, number of objects, attribute schema, preview. (v0.2)
- F15.2 "Make a snapshot": Archiwista copies the file into `<data folder>/.versions/` as an immutable version with a SHA-256 sum and a description (`snapshot.json`); growth only, atomic write, a consistent copy of a file in use (for example a GeoPackage open in QGIS), the same content makes no new snapshot. (v0.2)
- F15.3 Snapshots as versions: the version timeline, the "Fan", the curtain, metadata comparison (object count, extent, schema). (v0.2)
- F15.4 Detection of a file change since the last snapshot and a hint "make a snapshot"; a history of observed states in the index (without content). (v0.2)

**F16. Permissions and project sharing** ([SPEC 10.2](SPEC.md#102-team-mode-and-permissions-model-from-v01-login-from-v04-extensions-from-v11-and-v12), [A-ADR-029](DECISIONS.md#adr-029-store-write-role-and-project-sharing))

- F16.1 Archiwista enforces permissions only on its own surface (interface, API, CLI, agent tokens, preview memory); the security of the server and the share and access to the file system are the responsibility of the server administrator. (v0.1)
- F16.2 Roles: "administrator" (`admin`; the administrator of the Archiwista system: settings, stores, accounts, groups, permissions), "store write" (`store_writer`) and an ordinary "user"; the setting `store_write_for_all` gives write to everyone. In local mode the owner has `admin` and `store_writer`. (v0.1)
- F16.3 Project visibility: public, chosen people, a chosen group (for example a department), private; the project owner; an administrator sees all. The list of projects, "Pinned in:", search and previews of own data respect visibility; permission changes go to the log. (v0.1)
- F16.4 Accounts, groups, memberships, roles and project visibility in a separate local state database with a backup (`archiwista state export`, restore with `archiwista state import`); an index rebuild does not touch it. Administration through the API and the CLI. (v0.1)
- F16.5 A write to the central store only through the producers' APIs and only with the "store write" permission. (v0.3)
- F16.6 Sign-in, account management and the sharing screen in the interface; every signed-in person creates projects and owns them ([A-ADR-039](decisions/0039-project-changes.md) erratum 3); groups from LDAP/AD deferred (F10.1). (v0.4)

**F17. The PL + CZ border** ([SPEC 4.8.6](SPEC.md#486-čhmú-stations-cz-from-v06), 8.3, UC-09, UC-20; [A-ADR-025](DECISIONS.md#adr-025-mvp-scope-and-release-order) erratum 3)

- F17.1 PL and CZ files of one task grouped (`parent_request`) on the map and in the "Catalog"; a check of systems, vertical datum, resolution and dates with a hint for the missing download. (v0.6)
- F17.2 "Combine › PL + CZ": a merged NMT surface on a common grid with a rule and a seam report, computed by Kartograf (KF) with a plan, in the background, with a `kartograf …` command; the result as a derived product in the store, pinned in a project like any version. (v0.6)
- F17.3 ČHMÚ stations (daily hydro and meteo) through Obserwator in the F11 views: map, "Catalog", "summary" with the coverage of each variable, "Station card" with a chart and CC BY 4.0 attribution, comparison with IMGW stations, freshness and synchronisation of chosen stations, ČHMÚ versions pinned in projects. (v0.6)

**After the MVP** (details: [SCOPE](SCOPE.md#out-of-the-mvp), "Out of the MVP")

- F12 The QGIS export of a project: `.qgz`, VRT wrappers and a description of the export, also IMGW and ČHMÚ data and a PL + CZ export without merging ([SPEC 8.4](SPEC.md#84-mode-3-the-exports-of-a-project-category-folders-and-readmetxt-qgis-from-v11); the copies and `README.txt` are F8.4). (v1.1)
- F13 The assistant (an LLM agent): plans data preparation, executes only after "Approve and run"; off by default ([SPEC 7](SPEC.md#7-assistant-chat-agent)). (v1.2)
- F14 Combining: mosaic, version comparison with a difference model; the processing is done in Kartograf ([SPEC 8](SPEC.md#8-merging-data)). (v1.3)

## Non-functional requirements

**N1. Simplicity (the overriding principle)**

- N1.1 Every technical value has a human name, and every human name gives access to the technical value.
- N1.2 No silent changes: nothing is downloaded, re-pinned or overwritten without an explicit human decision.
- N1.3 Producer messages are shown unchanged; every action can be repeated from the CLI (a command to copy).
- N1.4 The interface is Polish; dates are `RRRR.MM.DD` in the interface and ISO in the API and in files ([A-ADR-016](DECISIONS.md#adr-016-date-format-in-the-interface-and-the-map-basemap)).

**N2. Data integrity**

- N2.1 A read-only store: Archiwista writes nothing in the producers' directories; a write goes only through the Kartograf and Obserwator APIs.
- N2.2 Parity with the CLI: an action through Archiwista and the same CLI command give the same versions and `sha256`, and a group pinned from the action names exactly those versions.
- N2.3 Archiwista's state (index, previews, job history) is only local, under `state_dir` and `cache_dir`, and rebuildable; accounts, groups and project visibility are in a separate state database under `data_dir` with an export and a daily copy, because they cannot be rebuilt from disk; no SQLite file is written over a network share, and nothing in the store ([A-ADR-067](decisions/0067-local-state-under-state-dir.md)).
- N2.4 Knowledge of the store format lives only at the producers ([A-ADR-014](DECISIONS.md#adr-014-knowledge-of-the-store-format-only-in-kartograf)): a missing function is a requirement for the producer ([SPEC 12](SPEC.md#12-requirements-for-kartograf-and-obserwator)).
- N2.5 Apart from the index Archiwista writes only on the user's command and only in the project directory (the project file, snapshots of own data, area files, exports), in an open format readable without Archiwista.

**N3. Performance** (reference store: 50,000 slots, 80,000 versions, 30 projects; [SPEC 4.5](SPEC.md#45-performance))

- N3.1 The first full scan 10 minutes or less on SMB, 2 minutes or less on a local disk; an incremental scan without changes 3 minutes or less / 20 seconds or less.
- N3.2 View refresh (area + product) 5 s or less / 1 s or less; list, search, file card p95 200 ms or less; footprints in view p95 300 ms or less.
- N3.3 IMGW data: the station layer and the coverage table p95 300 ms or less; a chart of a full daily series p95 500 ms or less (SMB).
- N3.4 Server memory 500 MB or less without previews; the index 500 MB or less.

**N4. Work without a network and on an SMB share**

- N4.1 Browsing the store works without the internet ("No network, showing only the store"); the basemap in offline mode.
- N4.2 Correctness on SMB without byte-range locks and without stable inodes.

**N5. Security** ([SPEC 10](SPEC.md#10-security))

- N5.1 Local mode: the server only on `127.0.0.1`, protection against CSRF and DNS rebinding, access only for the person who started the server; refusal to start outside `127.0.0.1` without team mode.
- N5.2 Team mode: sign-in, roles, TLS outside `127.0.0.1`, an action log; from v0.1 every service and query checks the permissions of the `Principal` (F16).
- N5.3 Files are read only in the roots of the configured stores and projects; untrusted input (geometry files, IMGW archives) is no risk for the server.
- N5.4 Secrets only on the server side; dependencies with pinned versions and a vulnerability audit in the release gate.

**N6. Platforms and installation**

- N6.1 Linux and Windows from v1.0; macOS without a guarantee.
- N6.2 Installation with one command; the Obserwator add-on is optional; the team server is easy to deploy on a local network.
- N6.3 Digital accessibility: WCAG 2.1 AA (an audit before v1.0); desktop and ultrawide monitors first.

**N7. Code and licences**

- N7.1 Open code under the MIT licence; contributions with a [CLA](CLA.md) ([A-ADR-026](DECISIONS.md#adr-026-mit-license-and-contributions-with-a-cla), [`CONTRIBUTING.md`](../CONTRIBUTING.md)).
- N7.2 Dependencies with licences compatible with MIT; a dependency with a copyleft licence needs a decision (ADR) before it is added.
- N7.3 Compliance with the data terms: GUGiK and ČÚZK (CC BY 4.0) attributions in the file card; the lines of IMGW-PIB, PMAXTP and ČHMÚ and the links to the IMGW-PIB terms with their data in every view, API answer, CLI text, export and hand-off (Nogat DEV §20, ECO-065, [A-ADR-055](decisions/0055-provider-attribution.md)); OSM (ODbL) for the basemap.

**N8. Extensibility**

- N8.1 A new source of an existing producer (for example data from Germany in Kartograf) appears in Archiwista without changes in its code: names, variants, commands and footprints come from the producer's API. Missing elements (availability report, footprints, transformations for new systems) are requirements for the producer.
- N8.2 A new producer is a new plugin (adapter) without changes in the layers above ([A-ADR-024](DECISIONS.md#adr-024-data-sources-as-plugins-kartograf-required-imgwtools-optional)).
- N8.3 Every kind of data without a dedicated view gets a general view: extent, metadata, versions and preview; a missing remote source does not break the views (no availability labels instead of an error).

## Assumptions and limits

| Assumption | Effect | How it is communicated |
| --- | --- | --- |
| The producers deliver the required APIs (Kartograf KA to KH, Obserwator IMGW-1 to 21, IMGW-14 withdrawn) | Archiwista releases wait for the producers' releases | requirements in [SPEC 12](SPEC.md#12-requirements-for-kartograf-and-obserwator); the "needs" column in [SCOPE](SCOPE.md) |
| Obserwator's store comes with its 3.0.0 (tag `v3.0.0`, released with Archiwista 0.3.0 in the first joint release of the ecosystem; before it IMGWTools 2.1.1, Beta) | IMGW data (v0.5), and so the MVP, depends on Obserwator | requirements agreed early; the Obserwator source is an add-on |
| KF (merged PL + CZ surface) is not yet in the public Kartograf API; ČHMÚ stations are in Obserwator's development version, not yet released | v0.6, and so the MVP, depends on both releases | requirements KF ([SPEC 12.5](SPEC.md#125-ke-kf-kg--merging-section-8)) and IMGW-15 to IMGW-19 ([SPEC 12.7](SPEC.md#127-imgw--requirements-for-obserwator)) reported early; the risk in [SCOPE](SCOPE.md) and [SPEC 14](SPEC.md#14-risks) |
| IMGW publication lag (10 to 19 months), republished archives | an incomplete last year, changed data | published years and publication dates in the interface; new versions instead of overwriting |
| Some IMGW stations have no location | stations outside the map | the "Catalog" with the group "without location" and a counter on the map; a location is never guessed |
| SMB semantics (attribute cache, inodes) | the index may be briefly stale | view refresh before the answer, a visible index state |
| Archiwista deletes nothing | the store only grows | a report of deletion candidates with usage (a human decides, deleting is possibly in Kartograf) |
| An online basemap reveals the area of interest | project confidentiality | offline mode; in a team the administrator decides |
| Snapshots lie in the project directory and only grow | the project disk usage grows | the size in the snapshot plan; snapshot usage in the project view; deleting only by hand outside Archiwista |
| Snapshots are a third implementation of versions (next to Kartograf and Obserwator) | divergent guarantees | the simplest contract: growth only, no links, atomic write, interruption tests ([A-ADR-027](DECISIONS.md#adr-027-own-data-in-the-project-directory-and-archiwista-snapshots)) |

## Success measures

MVP success criteria (v1.0):

- [ ] The MVP scenarios ([SPEC 3](SPEC.md#3-use-cases): UC-01 to UC-07, UC-09, UC-13 to UC-17, UC-19, UC-20) pass live and are described in a report.
- [ ] The index of a sample store agrees with the producers' read API (the same versions, links and problems).
- [ ] Parity with the CLI for downloads, projects, PL + CZ merging and the synchronisation of IMGW and ČHMÚ (the same versions and `sha256`).
- [ ] The N3 performance targets are met on a real SMB share.
- [ ] Cancellation and restart during jobs leave no partial versions.
- [ ] A team of three on a shared store: no unit is downloaded twice; the roles are checked by tests.
- [ ] Installation on Linux and Windows; a WCAG 2.1 AA audit and a security review without critical remarks.
- [ ] (proposal, to be approved) A person who knows QGIS and not the CLI completes UC-01 without instructions (a test with a user; the coverage labels understood without explanation).

## Open decisions

| Decision | Options / working value | When to decide |
| --- | --- | --- |
| Coverage labels and their look | working ones from [SPEC 6.4](SPEC.md#64-coverage-labels) ([A-ADR-010](DECISIONS.md#adr-010-year-coverage-labels-and-the-store-badge); mockup M2) | before v0.3 |
| The IMGW data format | `obserwator-meta/1`, Parquet, GeoJSON ([A-ADR-020](DECISIONS.md#adr-020-imgw-data-format-own-sidecar-parquet-geojson)) | decided by IMGWTools' ADR-001, today Obserwator's (A-ADR-020 erratum 2) |
| Merge results as derived Kartograf products | yes, on the HSG model ([A-ADR-009](DECISIONS.md#adr-009-data-merging-processing-in-kartograf-packaging-in-archiwista); [SPEC 15](SPEC.md#15-open-questions-with-recommendations) P2, P3) | before v0.6 |
| The reference computer for the performance targets | set: the machine of [`plans/2026-10-18-plan-v0.1.md`](plans/2026-10-18-plan-v0.1.md), decision 1 | decided before v0.1 |
| The ČHMÚ station adapter | one Obserwator adapter while ČHMÚ is a provider inside the Obserwator package; a separate adapter (plugin) only if Obserwator releases ČHMÚ as a separate package; the rename of IMGWTools to Obserwator (ECO-057) renamed the import and the extra ([SPEC 4.8.6](SPEC.md#486-čhmú-stations-cz-from-v06), [A-ADR-024](DECISIONS.md#adr-024-data-sources-as-plugins-kartograf-required-imgwtools-optional)) | at the Obserwator release with ČHMÚ stations, before v0.6 |

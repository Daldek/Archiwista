# Archiwista — specification

**Date:** 2026-10-17
**Status:** living specification of release 0.16.1 and the changes after it: v0.1 and v0.2 released; v0.3, v0.4 and the projects in release 0.3.0, with the defect fixes of 0.3.1 to 0.3.3, Obserwator 3.1.0 in 0.3.3 and Obserwator 3.2.0 in 0.4.0 ([A-ADR-059](decisions/0059-obserwator-3.2.0.md)); the later versions in development or planned (section 13); product requirements: [`docs/PRD.md`](PRD.md), scope and release priorities: [`docs/SCOPE.md`](SCOPE.md) (they take precedence on scope and priorities); details in this spec; decisions:
[`docs/DECISIONS.md`](DECISIONS.md); interface mockup: the `mockup/` directory
(section 16)
**Dependency:** Kartograf 0.15 (tag `v0.15.3` in release 0.11.1) — public API
(`kartograf/__init__.py`, `__all__`) and on-disk formats: sidecar
`kartograf-meta/1`, the `data/` layout with a version store (`versions/`),
update plan `kartograf-plan/1`, availability report
`kartograf-availability/1`, the command of a stored file (KB-6); from v0.6 also KF (merged
PL + CZ surface, 12.5); from v0.5 Obserwator (IMGW data) —
a release with requirements IMGW-1..IMGW-13 and IMGW-21 (section 12.7; met since 3.0.0, and
release 0.3.3 read 3.1.0, tag `v3.1.0`; release 0.4.0 read 3.2.0, tag `v3.2.0`, 4.8.7; release 0.11.1 pins 3.13.1, tag `v3.13.1`): a raw root `obserwator-store/1` and a data root `obserwator-data/1` (Obserwator's
ADR-017, [A-ADR-056](decisions/0056-obserwator-raw-and-data-roots.md)), sidecar `obserwator-meta/1`, series `obserwator-series/1` (12.8), and from
v0.6 a release with ČHMÚ stations (IMGW-15..IMGW-19). Projects are Archiwista's own
file `archiwista-project/1` (4.7, [A-ADR-049](decisions/0049-projects-in-archiwista.md)); the producers' project manifests
`kartograf-project/1` and `imgw-project/1` are no longer read
**Source documents (Kartograf repository):** `docs/ARCHITECTURE.md` 1
and 3.1-3.5, `docs/USAGE.md`, `docs/SCOPE.md` 3.3 (roadmap, overlay rules),
`docs/DECISIONS.md` ADR-022, ADR-024, ADR-027, ADR-036, ADR-037, ADR-039 to
ADR-044
**Source documents (Obserwator and IMGW):** `README.md`,
`docs/ARCHITECTURE.md`, IMGW format descriptions in `data/desc/`,
`src/imgwtools/core/url_builder.py` and `src/imgwtools/stations.py`
of the Obserwator repository (release 2.1.1, then named IMGWTools); IMGW-PIB terms of use
(https://danepubliczne.imgw.pl/regulations) and API description
(https://danepubliczne.imgw.pl/apiinfo); measurements of the IMGW servers
from 2026-10-17 (4.8); ČHMÚ data: ADR-003 of the Obserwator repository and the ČHMÚ
open data (https://opendata.chmi.cz, 4.8.6)

Document conventions: names from Kartograf (functions, sidecar fields, directories)
are written in `kodzie`; interface texts in quotes "…"; real
data paths are replaced by `<data-dir>`. References "ARCH", "USAGE",
"SCOPE" and "ADR-0xx" without a qualifier refer to Kartograf's documents; Archiwista's
decisions take the form "A-ADR-0xx" ([`docs/DECISIONS.md`](DECISIONS.md) in this repository).
Requirements for producers are "KA-1"…"KH-2" (Kartograf) and "IMGW-1"…
"IMGW-21" (Obserwator, 12.7); `plik:linia` references to other repositories
start with their name (e.g. `IMGWTools/src/imgwtools/stations.py:349`; `IMGWTools/` is the
Obserwator repository at release 2.1.1, before the renaming of ECO-057).

**Table of contents:** 1. Purpose and users · 2. Glossary · 3. Use
cases · 4. Data model and index · 5. Architecture · 6. Interface ·
7. Assistant · 8. Merging data · 9. HTTP API · 10. Security ·
11. Testing and verification · 12. Requirements for Kartograf and Obserwator ·
13. Roadmap · 14. Risks · 15. Open questions · 16. Mockup

---

## 1. Purpose and users

### 1.1 Problem

Kartograf writes data to an organized store, but the store grows quickly:
tens of thousands of files, several versions of the same sheet (flights,
releases), many projects pinning different versions, PL and CZ data
in different coordinate systems, on a local disk or a network share.
Simple questions today require knowing the CLI, the `data/` directory rules and reading
JSON files:

- "What do I have in the store for this catchment and from which year?"
- "From which year does the source have a complete set of sheets for this area?"
- "Is there a newer flight than the one the project uses?"
- "Which files did project X use and are they intact?"
- "How do I load all of this into QGIS in one go?"
- "How does the 2019 flight differ from 2025 on this sheet?"

IMGW-PIB measurement data (water levels, flows, precipitation, temperature) has
a similar problem in a different form: national archives in hundreds of ZIP files
with varying encoding, published with a delay and refreshed, stations
with a location in only some of the sources, and Obserwator currently stores them flat,
without versions or checksums:

- "Which gauging stations in this catchment have continuous daily flows since 1951?"
- "Has IMGW published a new annual volume or corrected an old one?"

### 1.2 Purpose

Archiwista is a data store manager in the browser: for Kartograf's spatial data
and for IMGW-PIB measurement data written by Obserwator
(two producers, [A-ADR-019](DECISIONS.md#adr-019-two-store-producers-kartograf-and-imgwtools)). It allows you to:

1. **See** — browse and search the archive, a map with footprints
   and previews, versions, provenance, licenses, projects; IMGW stations
   with series and their coverage over time.
2. **Check** — data availability for a selected area locally
   (store) and at the source (GUGiK, CUZK, IMGW), version currency, integrity
   of pinned files.
3. **Act** — download, update and pin data in projects;
   each action is run in the background by the producer's public API (Kartograf
   or Obserwator), with progress, messages and cancellation.
4. **Prepare for combining** — sheet mosaic, PL + CZ combination,
   a set for a QGIS project, version comparison (section 8).
5. **Commission in natural language** — the assistant (an LLM agent) plans
   data preparation and runs it only after the user's
   confirmation (section 7).

**The overriding principle (as in Kartograf): layout, interface and API simple,
understandable and convenient for people.** In practice:

- human names instead of directories ("NMT 1 m · PL-1992 · EVRF2007" instead of
  `nmt/pl_1992_1m_evrf2007`), and the raw value is always one click away;
- every action involving the network or writing first shows a plan (what, how many
  files, how many are already local, how much data, where to), and after execution —
  what happened;
- no silent changes: nothing is downloaded, repinned or overwritten
  without an explicit human decision;
- producers' messages (`Info:`, `Warning:` and Kartograf errors,
  Obserwator messages) are shown unaltered — the same text as in the CLI;
- every action can be repeated from the command line: Archiwista shows the
  corresponding `kartograf …` or `obserwator …` command to copy.

### 1.3 Boundaries (what Archiwista is not)

- **It is not a GIS program.** Previews serve to recognize data, not
  to analyze it; analyses are done in QGIS (Archiwista prepares a set
  for that, section 8.4).
- **It has no download or processing mechanism of its own.** Archiwista commissions
  downloading and updating data from the store's producers: Kartograf
  (spatial data) and Obserwator (IMGW data; [A-ADR-019](DECISIONS.md#adr-019-two-store-producers-kartograf-and-imgwtools)). Overlays call
  only the libraries' public API and have no
  download or processing logic of their own (SCOPE 3.3). A missing producer function
  is a requirement for the producer (section 12), not a workaround
  in Archiwista.
- **It does not delete data from the store** (Kartograf deletes nothing; section 15,
  P4).
- **It writes no SQLite file over a network share.** The index, the job logs, the scratch
  and the previews lie on a local disk under `state_dir` and `cache_dir` and can be rebuilt
  (4.3, [A-ADR-067](decisions/0067-local-state-under-state-dir.md)); the source of truth is
  the sidecars (SCOPE 3.3) and, for projects, the project file `archiwista-project.json`
  (4.7, [A-ADR-049](decisions/0049-projects-in-archiwista.md)). Accounts, groups, roles and project visibility
  do not derive from files, so they live in a separate state database
  (4.3, [A-ADR-029](DECISIONS.md#adr-029-store-write-role-and-project-sharing)) under `data_dir`, on a disk of the computer that runs Archiwista, copied
  every day; `archiwista serve` refuses to start when it would lie on an SMB share where SQLite
  cannot write. Rebuilding the index does not touch it. The exception is user data
  that Archiwista writes on the user's command in the project directory (the project
  file, area files, exports, snapshots of own data — 4.7, 4.7.1, 4.7.2, [A-ADR-027](DECISIONS.md#adr-027-own-data-in-the-project-directory-and-archiwista-snapshots), A-ADR-049, [A-ADR-062](decisions/0062-english-project-folders.md)):
  this is not Archiwista's state, but files in an open format, readable without it.
- **It is not a data editor or a system for the history of objects.** It
  versions own data with snapshots of whole files (4.7.1); editing and the history of changes
  to individual objects are out of scope.
- **It does not replace the QGIS plugin** (subproject 4 of Kartograf's roadmap). It replaces
  subproject 5 ("web GUI") and is a separate project ([A-ADR-001](DECISIONS.md#adr-001-separate-project-kartograf-as-a-dependency)).
- **It is not a hydrological analysis program.** It shows facts about IMGW
  series (coverage, gaps, values and extremes published by IMGW), but
  does not compute characteristic flows, frequency analyses or statistics;
  Hydrolog and Retman do that, and Archiwista prepares data for them
  (decided 2026-10-17; section 15, P17). For display only, it finds the
  annual maximum and minimum of a hydrological year in the half-year
  characteristics IMGW publishes (the greater of the winter and summer maxima, the
  lesser of their minima); it computes no other statistic (decided
  2026-11-05, [A-ADR-051](decisions/0051-monthly-and-annual-charts.md)).
- **It does not show current IMGW data** (water levels, warnings) — only
  archives and series from the store (decided 2026-10-17).

---

### 1.4 Users and operating modes

| Persona | Who they are | What they need from Archiwista |
|---|---|---|
| **Ola, hydrologist** | Prepares data for a catchment model; knows QGIS, rarely uses the CLI | area on the map → what is available and from which year → download → set for QGIS; gauging stations in the catchment with continuous daily flows and series for Hydrolog |
| **Marek, GIS specialist** | Knows Kartograf and the CLI | review of versions and campaigns, mosaics, flight comparisons, currency checks, data from the PL/CZ border area |
| **Project team (later)** | A few people, a shared store on an SMB share | which projects use which data, who downloaded it and when, what can be updated — without downloading the same thing twice |
| **Hydrograf/Hydrolog developer** | Uses Kartograf as a library | checking the contents of the store, paths of immutable versions (including IMGW series) for scripts |

Operating modes:

- **Local (from v0.1, default):** one person, server on `127.0.0.1`,
  no login; the store is on a local disk or on an SMB share.
- **Team (v0.4):** one Archiwista server on the local network
  with login and roles, a shared store on an SMB share without byte-range
  locks ([A-ADR-013](DECISIONS.md#adr-013-team-mode-as-a-single-server-on-the-local-network); section 15, P1). From v0.1 the architecture does not assume that the
  browser and the server see the same file system (section 5.1), and the
  permissions model and project visibility work from v0.1 (10.2, [A-ADR-029](DECISIONS.md#adr-029-store-write-role-and-project-sharing)).

## 2. Glossary

One vocabulary across the documentation, the interface and the API. Kartograf's terms
keep their meaning.

| Term | Meaning | Source |
|---|---|---|
| **Store** | A set of producer directories named in Archiwista's configuration: a **Kartograf directory**, the store root of Kartograf (the directory that holds `kartograf-store.json` and the product directories, segments and versions; usually called `data/`) and/or the **Obserwator directories**: its **raw root** (`obserwator-store.json`, `obserwator-store/1`: the archives `store sync` downloads, settings field `obserwator`) and its **data root** (`obserwator-data.json`, `obserwator-data/1`: the series, station catalogs and analyses Obserwator builds offline, settings field `obserwator_data`, read only); none lies inside another. Archiwista handles several stores (e.g. local and team) | ARCH 3.3; [A-ADR-019](DECISIONS.md#adr-019-two-store-producers-kartograf-and-imgwtools); [A-ADR-056](decisions/0056-obserwator-raw-and-data-roots.md) |
| **Producer** | A library that is the only one to write its store directory and owns its format: Kartograf (spatial data) or Obserwator (IMGW data) | [A-ADR-019](DECISIONS.md#adr-019-two-store-producers-kartograf-and-imgwtools) |
| **Source interface** | (Archiwista) the common interface of producer adapters: scan, metadata, extent, commands, plan, execution; the Kartograf adapter and the Obserwator adapter are the only places that import their libraries | section 5.3 |
| **Product** | A kind of data selected with `--product` in a command group (DEM, orthophotomap, BDOT10k, PRG boundaries…); a top-level directory of the store | ARCH 3.3 rule 10 |
| **Source (dataset)** | A Kartograf descriptor; for IMGW data, an Obserwator dataset. The **dataset key** `<country>.<provider>.<dataset>[_<variant>]` = the `dataset` field of the sidecar, e.g. `pl.gugik.nmt_1m`, `pl.imgw.hydro_daily`; for Archiwista an opaque identifier (not split into parts), unchanged after the producer's release (4.2.1). The provider is given by the `provider` field, not by the middle part of the key | ARCH 3.1; sections 4.2.1, 4.8 |
| **Segment** | The directory `<product>/<country>_<tokens>`: one content variant (CRS, resolution, height system, format, vintage, level…), e.g. `nmt/pl_1992_1m_evrf2007` | ARCH 3.3 rules 1, 8-10 |
| **Unit** | The area of one file: sheet code, tile, TERYT, KU, country code or a `<coords>` cutout | `UnitFile.unit`, `PlanItem.unit` |
| **Slot (file location)** | Segment + unit hierarchy + file name, i.e. "this file" regardless of version, e.g. `nmt/pl_1992_1m_evrf2007` + `N-34/130/D/d/2/4` + `N-34-130-D-d-2-4.asc` | `PlanItem` (`segment`, `hierarchy`, `name`) |
| **Version** | The immutable content of a slot: `<segment>/versions/<hierarchy>/<label>_<sha8>/<file>` with a version sidecar; version identity = SHA-256 of the content | ADR-036 |
| **Version label** | A readable name of the version: campaign `<date>_<id>` (e.g. `2025-04-26_82710`), release (`2.0`, `2024`, `2024_2025-02-06`) or download date; where it comes from is given by `extra.version.label_source` | ARCH 3.3 rule 6 |
| **Current version** | The version the standard path `<segment>/<hierarchy>/<file>` points to (a hard link to the newest local version); `full_sheet/` points to the newest full flight | ARCH 3.3 rules 6-7 |
| **Sidecar** | `<file>.meta.json` (`kartograf-meta/1`): provenance, CRS, `nodata`, job, license, `sha256`. The version sidecar is immutable; the sidecar of the standard path is a copy with the link target (`extra.link_target`). In the Obserwator directory, `obserwator-meta/1` (12.8) | ARCH 3.2 |
| **Campaign (flight, survey)** | A GUGiK measurement of a sheet: the currency date and the work submission number; campaign year = data year | ADR-028, ADR-030 |
| **Release** | A version of a source publication without a campaign: the BDOT10k vintage, SoilGrids `2.0`, the entry date of the CUZK ATOM feed | ADR-036 D29, ADR-042 |
| **Full / partial sheet** | The index record `TAK`/`NIE` (`czy_ark_wypelniony`, in the sidecar `extra.source.full_sheet`): whether the sheet is completely filled with content | ARCH 3.2 |
| **Kartograf job (area)** | One call for an area; its files, also on both sides of the PL/CZ border, are linked by a common `extra.parent_request` | ARCH 3.4 |
| **Project** | (Archiwista) A directory with `archiwista-project.json` (`archiwista-project/1`), written only by Archiwista: name, description, area (a geometry file in `areas/`), the store of each of its producers and groups of pins; its access is in the state database ([A-ADR-029](DECISIONS.md#adr-029-store-write-role-and-project-sharing)), its own data in `data/` (4.7.1), its exports in `exports/` (8.4); a project written by 0.5.0 or older keeps `obszary/`, `dane/` and `eksport/` until `project migrate` (4.7.2, [A-ADR-062](decisions/0062-english-project-folders.md)). Kartograf and Obserwator keep no projects (ECO-054) | section 4.7, [A-ADR-049](decisions/0049-projects-in-archiwista.md) |
| **Pin group** | (Archiwista) a named list of pins of a project, shown to people as a "zestaw" (set): the complete input data for one purpose, named by it (e.g. "2024"), with its origin: `plan` (the producer's calls that the plan window downloaded them with) or `local` (the selection in the store that chose them: "Stan lokalny", the "Katalog" (Catalog), a "Karta pliku" (File card)); and its state: `open`, a set in the making ("w budowie") whose content changes, or `closed`, a frozen set with the digest of its pins (`pins_sha256`) | section 4.7, [A-ADR-049](decisions/0049-projects-in-archiwista.md) (erratum 6) |
| **Project job** | (Archiwista) a background job over the groups of a project: `project_verify` (the pinned files hashed, no network), `project_check` (the pins against the source), `project_repin` (one group anew, to the source's newer versions), `project_restore` (missing pinned versions downloaded again) | sections 4.7, 5.6, [A-ADR-049](decisions/0049-projects-in-archiwista.md) |
| **Pin** | (Archiwista) an entry of a pin group: the version a project uses — producer, the version's path relative to the store (never a standard path), `sha256` (and `content_sha256` when the sidecar has one), size, unit, label, who pinned it and when; any number of projects pin the same version | section 4.7, [A-ADR-049](decisions/0049-projects-in-archiwista.md) |
| **Availability** | What the source has for an area: years, variants, sheet completeness; the `check_availability` report (`kartograf-availability/1`) | ADR-041 |
| **Variant** | (Archiwista) a set of product files sharing: year, horizontal CRS, resolution, height system and submission/campaign; file formats (e.g. `ASC`, `ASCII-NMT`) are its badges, not the key; one card in the interface | section 6.4, [A-ADR-017](DECISIONS.md#adr-017-grouped-variants-without-file-format) |
| **Currency** | Whether the local or pinned version is the newest at the source: a `check_*` plan (`kartograf-plan/1`; statuses `current`, `newer`, `missing`, `unverifiable`, `check_failed`) | ADR-036 |
| **Area** | The user's selection: rectangle, polygon, geometry file, sheet code, TERYT, KU or country | — |
| **Year coverage** | (Archiwista) a coverage label of a year or release for an area: "pełne" (full), "pełne · 2 kampanie" (full, 2 campaigns), "częściowe · 58%" (partial, 58%), "brak danych" (no data), plus a separate store-state badge: "pobrane" (downloaded), "pobrane 5/12" (downloaded 5/12), "niepobrane" (not downloaded) | section 6.4 |
| **Set** | (Archiwista) "Zestaw" in the Polish interface: a group of a project, a named complete set of pinned data for one purpose (e.g. "2024": NMT, BDOT10k and orthophoto of 2024); `groups` in the code, the API and the project file; "w budowie" (in the making) while open, frozen once closed ("Zamknij zestaw") | section 8.4, [A-ADR-049](decisions/0049-projects-in-archiwista.md) |
| **Derived product** | (proposal for Kartograf) the result of merging, saved in the store as a version with a sidecar and a list of inputs (`extra.source_files[]`, the HSG pattern); in Obserwator's data root, the series of a dataset (Obserwator) | sections 8.1, 4.8 |
| **IMGW dataset** | A kind of IMGW-PIB archives with a common format, e.g. daily hydro, daily precipitation; the publication unit is a period (year or month) for the whole country | section 4.8 |
| **IMGW archive** | A file published by IMGW-PIB (e.g. `codz_2024.zip`), saved in Obserwator's raw root 1:1 as an immutable version with a sidecar (`sha256`, `ETag`, `Last-Modified`); slot = the file path on the IMGW server | section 4.8.1, IMGW-4 |
| **Station** | An IMGW-PIB measuring point (provider identifier `IMGW`, display name "IMGW-PIB"): a water gauge (hydro) or a meteorological station (climatological, precipitation); identifier: a 9-digit code, e.g. `149190310`. From v0.6 also a ČHMÚ station (CZ; provider identifier `CHMU`, display name "ČHMÚ") with a WIGOS identifier; station identity = provider + identifier | sections 4.8.1, 4.8.6 |
| **Unpublished** | (ČHMÚ stations) a station file for a given year or an element that the source does not publish; in the Obserwator plan `unverifiable` with `error` `"nieopublikowany"`, in flat download `not_published`. Information, not a problem: unlike `missing` (file published, absent locally) | section 4.8.6, IMGW-16 |
| **Station catalog** | A versioned list of stations with location, its source and uncertainty (Obserwator, GeoJSON) | section 4.8.1, IMGW-9 |
| **Series** | The values of the variables of one station from one IMGW dataset over consecutive days (months, half-years): a station Parquet file in a version of the **dataset series**, a snapshot of all stations of the dataset built by Obserwator from specific archive versions | section 4.8.1, IMGW-7 |
| **Variable** | A quantity of a series: H is water level [cm], Q is discharge [m³/s], T is water temperature [°C], P is precipitation [mm], Tmax, Tmin, Tśr (Tmean) are air temperature [°C] | section 4.8 |
| **Hydrological year** | From 1 XI of the previous year to 31 X (e.g. h.y. 2024 = 2023.11.01–2024.10.31); it numbers IMGW hydro archives and characteristics, while meteo archives are numbered by calendar year; in the interface both kinds of years are available for hydro and meteo data (a switch) | sections 4.8.2, 6.7 |
| **Series coverage** | (Archiwista) a label of one quantity (variable) of a station over a range of years, separate for each quantity, never one per station (P16): "ciągły · 1951–2025" (continuous · 1951–2025), "luki 3% · najdł. …" (gaps 3% · longest …), "częściowy · od 1972" (partial · from 1972), "brak danych" (no data), "nieznane" (unknown), plus an archive badge in the store ("pobrane 60/75 lat", downloaded 60/75 years) | section 4.8.4, [A-ADR-021](DECISIONS.md#adr-021-coverage-labels-of-imgw-series) |
| **Location (geometry)** | (Archiwista) the spatial reference of an index object: version footprint, station point, country extent, or **no location** with a reason (e.g. a station without coordinates, a file with no recognized extent). Objects without a location are not on the map; the "Katalog" (Catalog) shows them | sections 4.3, 6.8, [A-ADR-022](DECISIONS.md#adr-022-data-without-location-catalog-instead-of-the-map) |
| **the Fan ("Wachlarz")** | (Archiwista) a view of the year layers (campaigns, releases) of a result: thumbnails of the area arranged on an arc like a stack of files in the macOS dock, each in full, the selected one enlarged; it replaced the "Stos" (Stack) (decided 2026-10-17) | sections 5.4, 6.5 c, [A-ADR-018](DECISIONS.md#adr-018-interface-patterns-after-the-mockup-chat-stack-previews) |
| **Index** | (Archiwista) a local SQLite database describing stores and projects; a cache, not the source of truth | section 4 |
| **Own data** | (Archiwista) the user's raster and vector files (e.g. a sewer network) in the project's data folder, by default `<project directory>/data/` (`dane/` in a project not yet migrated, 4.7.2); they belong to no producer, Archiwista reads them and makes snapshots of them | section 4.7.1, [A-ADR-027](DECISIONS.md#adr-027-own-data-in-the-project-directory-and-archiwista-snapshots) |
| **Snapshot** | (Archiwista) an immutable copy of an own-data file with a SHA-256 sum and a `snapshot.json` description (`migawka.json` in a project not yet migrated), saved by Archiwista at the user's command in `<data folder>/.versions/` (`.wersje/`); append-only | section 4.7.1, [A-ADR-027](DECISIONS.md#adr-027-own-data-in-the-project-directory-and-archiwista-snapshots) |
| **Background job** | (Archiwista) a long operation (scan, check, download, merge, export) in a separate process, with progress and cancellation; the "Zadania" (Jobs) view | section 5.6 |
| **Proposal** | (Archiwista) a plan of actions prepared by the assistant; it becomes background jobs only after the user's confirmation | section 7 |

"Task" without a qualifier does not appear in the interface: "Zadania" (Jobs) are background jobs of Archiwista, and a project has no tasks since [A-ADR-049](decisions/0049-projects-in-archiwista.md), only pin groups. Where sections 7 (assistant, v1.2) and 8 (merging, v1.3) still speak of a "project job" in the sense of a producer's task, they mean a pin group of origin `plan`; they are revised with those versions.

## 3. Use cases

Each case: who and in what situation, the course in the interface, what happens underneath (Kartograf calls) and how to tell it succeeded.
The sample area "Kraków" is the bbox `561000,239000,573000,249000`
(EPSG:2180, 120 km²), the same one the mockup uses (section 16).

### UC-01. Area → product → availability → download (main flow)

**Ola** is preparing a DEM for a catchment and does not know which year has a complete set of sheets.

1. In the "Mapa" (Map) view she selects an area: she draws a rectangle or polygon, enters a sheet code or TERYT, or loads `zlewnia.gpkg`.
2. From the product list she picks "NMT" (DEM) (group "Wysokości" (Elevations)) and in the variant chips sets "układ arkuszy: PL-1992" (sheet layout: PL-1992), because she wants files in EPSG:2180.
3. Archiwista immediately shows the state of the store (from the index, no network), and in the background starts a check at the source: `check_availability(product="nmt",
   country="pl", geometry=…)`, the area being Archiwista's GeoJSON of it (6.3 point 1).
4. The result appears as year layers on the map and in the "Zestawienie" (Summary) panel: 2023 "pełne · 2 kampanie" (complete · 2 campaigns) with a badge "pobrane 5/12" (downloaded 5/12), 2022 "częściowe ·
   58%" (partial · 58%), and next to 2019 a note "1 ark. niepełny" (1 sheet incomplete) (definitions: section 6.4). Ola
   switches the panel to "Oś czasu" (the Timeline) and the view to "Wachlarz" (the Fan) to see
   all years at once, each in full.
5. At the year 2023 she clicks "Pobierz…" (Download…). The plan window (`check_data(…, year=2023)`)
   says: 12 sheets, 5 already in the store, 7 to download, approx. 265 MB, written to
   the "Zespół" (Team) store; it shows the command `kartograf elevation download …`
   and the option "Dodaj do projektu" (Add to project: a project and the name of a new
   group, for example "NMT 2023"; [A-ADR-049](decisions/0049-projects-in-archiwista.md)).
6. After confirmation a background job starts (`download_data(…)`). The sheets
   on the map change color as they are downloaded; Kartograf's messages
   appear in the job.

**Success:** the year badge changes to "pobrane" (downloaded), the new versions are
in the catalog, and the store is byte-for-byte the same as after the same command
from the CLI.

### UC-02. "What do I already have?" without a network

**Marek** is in the field without internet. He selects an area and chooses "Pokaż
wszystko" (Show everything). Archiwista shows only the store (index): files intersecting the
area, grouped by product and data year, with local coverage of the
area. The check at the source is disabled with the message "Brak sieci —
widać tylko magazyn"; if this area was checked earlier, the
last report is shown with its date.
From v0.5 the IMGW stations of the area are also shown, with coverage labels from local
series (4.8.4).

**Success:** a response within a second, without a single network request.

### UC-03. Search by identifier

Marek pastes into the search field the sheet code `N-34-130-D-d-2-4`, the TERYT `1465`,
the submission number `GK-FOTO.6201.11.2025`, the beginning of a checksum `fdd30535` or
the IMGW station code `149190310`. Archiwista recognizes the type of identifier
and shows the matching slots of all products and stations; filters narrow
the result (section 6.6).

### UC-04. File card and version history

Ola opens the sheet `N-34-130-D-d-2-4`. The "Karta pliku" (File card) shows the version
timeline (flights 2019, 2023, 2025), which version is current, which is full
(`full_sheet/`), which projects pin which version, metadata in
plain language ("laser scanning, mean height error 0.06 m, full sheet"),
the license, the lines its provider's terms require in a strip at the card's foot, whose dialog has a "Kopiuj atrybucję" (Copy attribution) button (4.8.5), a preview and the actions: "Kopiuj
ścieżkę wersji" (Copy version path), "Polecenie Kartografa" (Kartograf command: the
command that selects this version, KB-6), "Sprawdź aktualność" (Check for updates), "Porównaj
z…" (Compare with…), "Dodaj do projektu…" (Add to project: the version chosen on the
timeline, an older one too, into a group of a project; [A-ADR-049](decisions/0049-projects-in-archiwista.md)).

### UC-05. Is there newer data?

Marek selects a segment in the area or a whole project and clicks "Sprawdź
aktualność" (Check for updates). A background job calls `check_*` (for a project, the check
of its groups, `project_check`: [A-ADR-049](decisions/0049-projects-in-archiwista.md))
and shows the plan in plain language: "aktualne" (up to date), "nowsza: 2025-04-26_82710" (newer: 2025-04-26_82710), "nie da
się sprawdzić bez pobrania" (cannot be checked without downloading), "błąd sprawdzenia: …" (check error: …). The "Pobierz
nowsze" (Download newer) button executes the same plan (`update="upgrade"`, `plan=…`), and items
that changed in the meantime are reported by Kartograf as outdated; a project's group is
moved to newer data by "Przepnij" (Re-pin, UC-06).

### UC-06. Project: pins, verification, update

Ola opens the project "Raba" ([A-ADR-049](decisions/0049-projects-in-archiwista.md)): its area on the map, the description and groups
of pinned versions, each group with its origin — "NMT 2023", downloaded through the plan
window (UC-01) with the "Dodaj do projektu" option, shows its Kartograf commands; "Stan
lokalny 2019", pinned from what the store already held ("Stan lokalny" of the map), shows
the selection that chose it; "Archiwa hydro", IMGW archives pinned from the "Katalog". Each
pin has its state from the index ("w magazynie", "brak w magazynie", "inna treść niż przypięta (SHA-256)").
"Weryfikuj" (Verify) computes SHA-256 checksums in the background, without the network
(`project_verify`); "Sprawdź aktualizacje" (Check for updates) compares the pins with the
source through the producer's check of each group's calls, or of the command of each pinned
version (`project_check`); "Przepnij" (Re-pin) moves one group to newer data
(`project_repin`: the calls in the update mode, the group's pins replaced after the whole run
succeeded); "Przywróć brakujące" (Restore missing) downloads missing pinned versions again on
a colleague's computer (`project_restore`: kept when the same `sha256`, or for ČHMÚ the same
content, returns); both open the group's plan window first, the group's check with what the
job would change, and start once Ola confirms it ([ADR-042](decisions/0042-actions-in-the-interface.md) erratum 2). A version whose
command the producer cannot rebuild (e.g. `soil hsg`) is pinned and verified, and its check
and restore are disabled with the producer's reason. The
card lists the project's activity from the action log ("Kasia: przypięcie zestawu „NMT 2023”,
wczoraj 14:02").
When the work is done, "Usuń projekt…" (Delete project) removes the project from
Archiwista: the dialog names what goes (the project file, the area files of `areas/`, the
exports of `exports/`) and what stays (`data/` with its snapshots, any other file, the pinned
versions in the store), and its button waits for the project's name typed; the directory goes
only when nothing is left in it, and the project's activity stays in the action log
(A-ADR-049 erratum 2).

### UC-07. Which projects use this file?

Before cleaning up the store, the team lead filters the versions "niebieżące i
nieprzypięte" (non-current and unpinned), and sees their size and the list.
On the file card "Przypięta w: Raba (NMT 2023), Wisła-2026 (dem)" (Pinned in: project (group)) is shown.
Archiwista deletes nothing; the report serves the decision (section 15, P4).

### UC-08. Sheet mosaic (from v1.3)

Marek needs a 0.5 m DEM from 2023 for an area as a single layer.
From the year row he chooses "Łączenie › Mozaika" (Merge › Mosaic): a VRT (immediately, without copying
data) or a GeoTIFF on a common grid clipped to the area. The plan shows
the inputs (specific versions), the grid and the size of the result. The result goes to
the store as a derived product with a sidecar (section 8.2).

### UC-09. PL + CZ border area (from v0.6; QGIS set from v1.1)

Marek models the Olza catchment. The area crosses the border; availability shows
PL years and current CZ models. The download runs as one Kartograf job
(`country="auto"`, `cutout=True`, a common `horizontal_crs`, height system
`pl=EVRF2007,cz=EVRF2007`); PL and CZ files are grouped by
`extra.parent_request`, and the consistency check suggests a missing download.
"Łączenie › PL + CZ" (Merge › PL + CZ) computes in Kartograf a single surface on a common
grid with a seam report (section 8.3); from v1.1 both layers can also be
exported without merging to a QGIS set. ČHMÚ gauges on the Czech
part of the catchment are shown next to IMGW stations (UC-20).

### UC-10. Project exports (category folders, `README.txt`, a ZIP; QGIS from v1.1)

Ola's project holds the sets "2024" and "2014" (NMT, BDOT10k and orthophoto of each year).
She chooses "Eksportuj…" (Export), names the export "raba-model" and asks for a ZIP. In the
project directory `exports/raba-model/` is created with the folders `NMT/`, `BDOT/` and
`ORTO/` holding copies of the pinned files in their original formats (the sheet of both years
named with each version's label), `README.txt` (every file with its year, systems, size,
SHA-256 and set, and the lines the providers' terms require) and `ATTRIBUTION.txt` (those lines alone), and `exports/raba-model.zip` with
the same content, which she sends to a colleague who compares the years in QGIS. From v1.1 the
export also holds a `.qgz` file that QGIS opens without asking about coordinate systems
(section 8.4).

### UC-11. Flight comparison (difference model from v1.3)

Marek compares the 2019 and 2025 flights of one sheet: a table of metadata differences,
the curtain on the map, and, once the function is added to Kartograf, a height
difference model with statistics ("mean change −0.04 m; 2.1 ha of changes > 0.5 m")
(section 8.5).

### UC-12. Assistant (from v1.2)

Ola writes: "Przygotuj NMT 1 m i ortofotomapę dla zaznaczonego obszaru
z najnowszego roku z pełnym pokryciem i dodaj do projektu Raba" (Prepare a 1 m DEM and an orthophoto for the selected area
from the latest year with full coverage and add them to the Raba project). The assistant
reads the selection, checks availability (read-only), picks the year
and presents a proposal: two Kartograf commands, 24 sheets, 9 already
local, approx. 1.2 GB, two new pin groups of the project; the proposal's sheets are
highlighted on the map. Only "Zatwierdź i uruchom" (Approve and run) starts the background
jobs; after they finish the assistant summarizes the result (section 7).

### UC-13. Store health

Marek opens "Magazyn › Stan" (Store › State): usage by product (each version counted
once), and next to it problems with an explanation and a repair command: unrecognized
segments (e.g. names from the development version 0.8.0-dev), files without a
sidecar, `kampanie/` directories from 0.7.x, leftovers of `versions/.incoming/`
older than 24 h, link sidecars pointing to a missing version, project pins
without a file in the store; in the Obserwator catalog: leftovers of
`.incoming/`, a directory in an unsupported contract version and series
outdated relative to the archives.

### UC-14. Team (from v0.4)

Kasia logs in to the team's Archiwista. She sees the history ("Marek pobrał NMT
2025 dla Raby, wczoraj 14:02" (Marek downloaded the 2025 DEM for Raba, yesterday 14:02)) and the shared job queue, so she does not download
the same thing a second time. As a regular "użytkownik" (user) she browses the store, sees
public projects, her own and those shared with her personally or with her department, and creates
sets; downloading to the store can be done by a person with the "zapis do magazynu" (store write) permission
(section 10.2, [A-ADR-029](DECISIONS.md#adr-029-store-write-role-and-project-sharing)).

### UC-15. Pasted Kartograf command

Marek pastes `kartograf elevation download --product nmt --sheet … -o
./data`. Archiwista recognizes the command (Kartograf's own parser,
`parse_command`), fills in the form, replaces `-o` with the selected
store, shows the plan and starts a background job. With "Obszar polecenia" he
runs it on the area of step 1 or a project's area instead of the line's sheet
(`POST /commands/area`, [A-ADR-049](decisions/0049-projects-in-archiwista.md) erratum 5): Kasia pastes `kartograf landcover
download --product bdot10k`, chooses the area of the project "Kamiennik", and the
plan names that area and its project.

### UC-16. Stations in a catchment and series coverage (from v0.5)

**Ola** is calculating flows for the Raba catchment and is looking for gauging stations with long
series.

1. She loads the catchment boundary from Hydrograf (`zlewnia.gpkg`, EPSG:2180) as the
   area.
2. She selects the product "Stacje hydrologiczne" (Hydrological stations), its "Zbiór danych" (Dataset) of daily levels and flows
   and the variable by which the map colours the points ("Kolor punktów": "Q"); the labels of all
   variables (H, Q, T) are shown separately.
3. The map shows the area's gauging stations as points; a station close to the boundary has
   a badge "na granicy obszaru" (on the area boundary). Stations without a location are not on the map:
   the counter "2 stacje bez położenia" (2 stations without a location) leads to the "Katalog" (Catalog) view (6.8), where
   they are selected by river or hydrographic code (P13, P19).
   The "Zestawienie" (Summary) has a row per station with a separate coverage label for H,
   Q and T in hydrological years (by default for hydro, with a switch to
   calendar years — 4.8.4, 6.7), and the check at the source gives the published years (yearbook
   2025: publication 2026.08.31).
4. Without archives in the store the labels read "nieznane" (unknown); "Pobierz
   archiwa…" (Download archives…) opens the "Okno planu" (Plan window) with the `obserwator …` command, and after the download
   Obserwator builds the dataset series offline in its data root and the labels appear ([A-ADR-056](decisions/0056-obserwator-raw-and-data-roots.md)).
5. The list covers all stations of the area, including those with gaps and without Q data
   — each with a label (P14). Ola narrows it with explicit filters: "≥ 30 lat
   pełnych" (≥ 30 full years) or "rzeka: Raba z dopływami" (river: Raba with tributaries) (hydrographic code `2138…`,
   P19).
6. "Dodaj do projektu…" (Add to project…) pins the versions the store holds for the selection
   (the dataset's series version and its archives) in a pin group of the project, with the
   selection (stations as a list of codes, variable, years and their kind) recorded in the group
   ([A-ADR-049](decisions/0049-projects-in-archiwista.md); the station views offer it with the Obserwator actions of v0.5). The data
   themselves are fetched and refreshed by Obserwator's `store sync`, from „Polecenia
   producenta” of the Store view or a line pasted in the map's step „U źródła”, through
   the same plan window ([A-ADR-050](decisions/0050-obserwator-commands.md)); the series and the station catalog are built by
   Obserwator itself ([A-ADR-056](decisions/0056-obserwator-raw-and-data-roots.md)).

**Success:** labels consistent with a manual calculation from the archives, and Obserwator's
raw root byte-identical to the one produced by the same `obserwator` command from the CLI.

### UC-17. Station card and comparison (from v0.5)

Ola opens the station "Stróża": the station card has metadata (code, river and its
hydrographic code, location with source and uncertainty), coverage of H, Q and T,
a chart of daily Q (gaps as breaks with a grey band, annual maxima published by
IMGW as points), versions of series and archives, and the lines the IMGW-PIB terms require (4.8.5)
in a strip at the card's foot, whose dialog has "Kopiuj atrybucję" (Copy attribution). "Porównaj z…" (Compare with…) adds Q from Gdów and Proszówki as
panels stacked under that of Stróża on a common time axis, with a table of facts (6.7, M11).
Archiwista does not compute statistics (1.3).

### UC-18. Daily flows for a catchment via the assistant (from v1.2)

Ola writes: "Przygotuj przepływy dobowe dla stacji w tej zlewni" (Prepare daily flows for the stations in this catchment). The assistant
finds the stations, checks coverage and published years, plans the
archive synchronisation and the series, and adds to the proposal an IMGW project
job, a set with CSV for Hydrolog, and warnings (station since 1972, gaps, only
H, publication delay, purpose of use of IMGW data); it does not
skip stations with gaps (P14). After "Zatwierdź i uruchom" (Approve and run) the Obserwator background jobs start.
Calculations, e.g. characteristic flows, are done by Hydrolog or Retman
(decided 2026-10-17; 7.11; section 15, P17).

### UC-19. New IMGW publication (from v0.5)

Marek clicks "Sprawdź aktualność" (Check for updates) next to the daily hydro archives. Obserwator
sends `HEAD` requests and compares `ETag` and `Last-Modified` with the versions
in the store: "nowsza publikacja: mies_2024.zip" (newer publication: mies_2024.zip), "nowy rocznik u źródła:
2025" (new yearbook at the source: 2025). "Pobierz nowsze" (Download newer) saves new archive versions (the old ones stay)
and a new version of the dataset series. Sets pointing to older series are
marked "nieaktualny — wygeneruj ponownie" (outdated — regenerate).

### UC-20. ČHMÚ stations in a border catchment (from v0.6)

Ola is calculating flows for the Olza catchment, whose upper part lies in Czechia.
After loading the catchment boundary the map shows IMGW and ČHMÚ gauging stations (a
provider badge at the point); the "Zestawienie" (Summary) has coverage labels for H, Q and T of both
providers under the same rules (4.8.4, 4.8.6). "Sprawdź aktualność"
and "Pobierz archiwa…" for ČHMÚ stations go through Obserwator with the "Okno planu" (Plan window)
and the `obserwator …` command; the plan covers only the stations of the area, because ČHMÚ
publishes archives per station. The ČHMÚ "Karta stacji" (Station card) gives ČHMÚ's CC BY 4.0 attribution
and what was done with the data (4.8.6), and "Dodaj do projektu…" (Add to project…) saves stations of both providers in one
IMGW project — one job per dataset, so separately for IMGW stations
and ČHMÚ stations (IMGW-19).

**Success:** labels consistent with a manual calculation from the ČHMÚ archives, and Obserwator's
raw root byte-identical to the one produced by the same `obserwator` command from the CLI.

## 4. Data model and index

### 4.1 What we read from disk (sources of truth)

Archiwista has no data of its own about the store apart from the cache.
Everything it shows comes from the producers' files — Kartograf's and Obserwator's — and,
for projects, from the project file that Archiwista itself writes (4.7):

| File | Where | Mutability | How we read it |
|---|---|---|---|
| Version sidecar | `<segment>/versions/<hierarchy>/<label>_<sha8>/<file>.meta.json` | immutable (ADR-036) | once, when the version directory is first seen |
| Version data file | next to the version sidecar | immutable | during indexing only `stat` (size); content only on demand (preview, verification) |
| Sidecar of the standard path and `full_sheet/` | `<segment>/<hierarchy>/<file>.meta.json`, `<segment>/full_sheet/…` | mutable (link repointed to a newer version) | on change of size or modification time; the link target only from `extra.link_target` |
| Project file | `<project directory>/archiwista-project.json` (`archiwista-project/1`, [A-ADR-049](decisions/0049-projects-in-archiwista.md)) | mutable, written only by Archiwista under its lock `.archiwista-project.lock` | on change of modification time or size, by Archiwista's own reader; its JSON Schema is `src/archiwista/schemas/archiwista-project-1.schema.json`; the producers' manifests `kartograf-project.json` and `imgw-project.json` are not read |
| Update plan | a `kartograf-plan/1` file saved with `--plan` | one-off | on demand (import of a plan from the CLI) |
| Obserwator raw root marker | `<raw root>/obserwator-store.json` (`schema`, `tool`, `created_at`, `producer_version`, `created_by`) | changes only with the contract version | at every scan: recognition of the raw root and of the `obserwator-store/1` version (IMGW-13) |
| Obserwator data root marker | `<data root>/obserwator-data.json` (`obserwator-data/1`, the same fields) | changes only with the contract version | at every scan: recognition of the data root (Obserwator's ADR-017, [A-ADR-056](decisions/0056-obserwator-raw-and-data-roots.md)); a root of the other kind is refused with the reason `wrong_root` |
| Obserwator version sidecar (archive, station catalog, dataset series, analyses) | `<raw root>/archives/versions/…/<file>.meta.json`, `<data root>/{stations,series,analyses}/versions/…/<file>.meta.json` (`obserwator-meta/1`) | immutable | once, through `read_meta` (IMGW-10) |
| Dataset series listing | `<data root>/series/versions/<dataset>/<label>_<sha8>/series.json` | immutable | once per version: station coverage into the index (IMGW-8) |
| ZIP archive, station catalog (GeoJSON), station series file (Parquet) | in the version directory | immutable | archive — only `stat`; station catalog — once per version; series — on demand (chart, set) through the Obserwator API |

Leftovers and edge cases are shown, never silently skipped:
working directories `versions/.incoming/` (skipped during indexing;
Kartograf cleans them up after 24 h, older ones we report), `kampanie/` directories
from 0.7.x (not read by Kartograf 0.8.0), segments outside the registry (e.g.
`orto/pl_2000_oblique` from the development version 0.8.0-dev — in the sample
store of the 0.8.0 release live test there are such directories and sidecars
with old source keys, e.g. `cz.cuzk.hy_net`), files without a sidecar,
unreadable sidecars and sidecars from before ADR-031 (Polish keys: missing key
= no information, as in Kartograf).
In Obserwator's two roots analogously: `.incoming/` leftovers older than 24 h,
version directories without a main-file sidecar (`missing_sidecar` — an interrupted
publication or one in progress: not a version, a non-critical problem
and possibly transient, which the next write of the same content completes;
IMGW-2), unreadable sidecars, unknown directories (also the `series/` and `stations/`
of a store written before Obserwator's ADR-017 and configured as the raw root:
`unknown_entry`, until it is split, [A-ADR-056](decisions/0056-obserwator-raw-and-data-roots.md)) and a directory
in an unsupported contract version (e.g. `obserwator-store/2` — reported,
not read; IMGW-13).

**Archiwista writes nothing to the store** (in none of the producers'
directories). In the project directory it writes, on a person's command, only the
project file `archiwista-project.json` (4.7), the area geometry file (`areas/`, 10.1),
the exports (`exports/`, section 8.4) and the snapshots of own data (4.7.1), or the same
folders under their old names in a project not yet migrated (4.7.2); the store's
versions are written only by the APIs of their producers — Kartograf and Obserwator ([A-ADR-003](DECISIONS.md#adr-003-read-only-store-writes-only-through-kartograf),
[A-ADR-019](DECISIONS.md#adr-019-two-store-producers-kartograf-and-imgwtools)).
Without a command it writes there once: a project file without the member `id` gets one
when it is first loaded, and the file as it was is kept beside it (4.7, [A-ADR-071](decisions/0071-a-stable-id-of-a-project.md)).

### 4.2 Reading through the producers' API

The rules of the `data/` layout (ARCH 3.3, rules 1-10), recognising links,
tolerant reading of old sidecars and computing a file's extent are
knowledge about Kartograf's format. Archiwista has no reader of its own for
this format: it uses the **KA** requirements package (section 12: `iter_store`,
`read_sidecar`, `describe_segment`, `file_footprint`, `link_target`,
`pinned_transform`). Thanks to this, a layout change in Kartograf
does not drift apart from Archiwista, and the QGIS plugin and Hydrograf can use
the same functions. Consequence: v0.1 requires a Kartograf release with KA
([A-ADR-014](DECISIONS.md#adr-014-knowledge-of-the-store-format-only-in-kartograf)).

Archiwista reads the Obserwator catalog the same way — through Obserwator's public read API
(IMGW-10: `store_info`, `iter_store`, `read_meta`,
`current_version`, `read_catalog`, `read_series_index`, `read_series`), without
its own parser of ZIP archives, Parquet files or `obserwator-meta/1` sidecars
([A-ADR-014](DECISIONS.md#adr-014-knowledge-of-the-store-format-only-in-kartograf), [A-ADR-019](DECISIONS.md#adr-019-two-store-producers-kartograf-and-imgwtools)). Both adapters sit behind a common source interface
(5.3): the index, the map and actions do not know which producer wrote the file.

#### 4.2.1 Dataset keys (contract with producers)

The dataset key — the `dataset` field of the sidecar (`kartograf-meta/1`, `obserwator-meta/1`)
and the key of the Kartograf source descriptor or of an Obserwator dataset — has the form
`<country>.<provider>.<dataset>[_<variant>]`:

- lowercase ASCII letters and digits; a dot only between the three parts,
  an underscore inside a part (`pl.gugik.nmt_0_5m`, `cz.cuzk.dmr5g_laz`,
  `pl.imgw.meteo_climate_daily`);
- `<country>` — an ISO 3166-1 alpha-2 code in lowercase, and for supranational
  datasets the scope (`eu.clms.corine`, `global.isric.soilgrids`);
- `<provider>` — the key prefix assigned by the producer (`gugik`,
  `cuzk`, `imgw`, `chmu`), not the provider identifier;
- `<dataset>[_<variant>]` — the dataset name and an optional variant.

Producer commitments (KA-8, IMGW-20):

1. **Immutability.** A key published in a producer release does not
   change; version sidecars are immutable (ADR-036, IMGW-1), so every
   key ever written stays on disk forever.
2. **Renaming only through the producer's alias table.** The raw `dataset`
   stays in the sidecar unchanged, and the read API supplies alongside it a normalised
   `dataset_key` (the current descriptor key). Model: Kartograf's `_DEV_DATASETS`
   (`Kartograf/src/kartograf/store.py:227`, ADR-044 D7) read
   by `read_sidecar` (KA-2). A key unknown to the producer gives an empty
   `dataset_key`, not an error.
3. **Provider from the `provider` field.** The provider's identity is in the
   `provider` field of the sidecar and the descriptor (Kartograf: the descriptor's `provider_name`,
   e.g. `GUGiK`, `CUZK`, `Copernicus CLMS`, `ISRIC` —
   `Kartograf/src/kartograf/sources/sidecar.py:259`; Obserwator: `IMGW`,
   `CHMU` — IMGW-15), and the country in the `country` field; the middle part of the key
   (`imgw`, `chmu`) is not a provider identifier.

Archiwista treats the key as an opaque identifier: it compares it
as a whole (index, filters, linking a version to a segment), but never
derives the product, variant, provider or country from it — it takes them
from the sidecar fields and from `describe_segment` (KA-3). Thanks to this,
irregular keys break nothing, e.g. `pl.gugik.nmpt` (NMPT 1 m without `_1m`; a key
from 0.7 (ADR-031) preserved in ADR-041 and ADR-044,
`Kartograf/src/kartograf/sources/registry.py:321`).

### 4.3 Local index

The index ([A-ADR-002](DECISIONS.md#adr-002-source-of-truth-on-disk-local-index-as-a-cache)) is a SQLite file (WAL mode) on the local disk, in Archiwista's state folder
`<state_dir>/archiwista/` (`state_dir` of `nogat.toml`, by default the user state directory of
`nogat`: Linux `~/.local/state/nogat/archiwista/`; [A-ADR-067](decisions/0067-local-state-under-state-dir.md)); next to it are the job logs
(`jobs/`), the processes' scratch (`work/`) and the server's logs (`logs/`, [A-ADR-057](decisions/0057-nogat-server-logs.md)). The
caches, the preview cache `previews/` and the producers' `cache/`, lie in `<cache_dir>/archiwista/`
(by default the user cache directory of `nogat`: Linux `~/.cache/nogat/archiwista/`). Archiwista
0.8 kept the index, `jobs/`, `work/` and, without `cache_dir`, the caches in its data folder;
the first start of 0.9.0 moves them, keeping the index's rows (5.5). The configuration (stores, project directories,
limits, assistant provider, the download schedule) is in a readable TOML file in the user's
configuration directory and in the "Ustawienia" (Settings) view (the schedule in
„Harmonogram” of „Zadania”, [A-ADR-065](decisions/0065-download-schedule.md)); the default store and project directory come from
`nogat.toml` at each start and are never written there (5.5, [A-ADR-066](decisions/0066-default-store-and-projects-from-nogat-toml.md)); a person's view
preferences (the kind of years, 6.7, the base map in team mode, path aliases) are in the state
database below from v0.4. The index can be deleted
at any time — "Pełny skan" (Full scan) of the "Magazyn" (Store) view or `archiwista index build` recreates it from the stores and the project files;
the session tokens (everyone signs in again), the job history, the areas, the kept plans and
the assistant conversations are lost.

The **state database** ([A-ADR-029](DECISIONS.md#adr-029-store-write-role-and-project-sharing)) is a separate SQLite file
`state.sqlite` in Archiwista's data folder (`<data_dir>/archiwista/` when `nogat.toml` names a
`data_dir`, [A-ADR-053](decisions/0053-nogat-toml.md); else the user data directory, Linux `~/.local/share/archiwista/`, Windows
`%LOCALAPPDATA%\archiwista\`), beside the areas' files `areas/`, on a disk of the computer that
runs Archiwista: accounts
(`users`), groups and memberships (`groups`, `memberships`), roles (`admin`,
`store_writer`), project visibility (`project_acl`: project key —
the `id` of the project file, independent of the index and of where the directory lies,
or the directory after `realpath` while the file has none ([A-ADR-071](decisions/0071-a-stable-id-of-a-project.md)); owner; `public` /
`users` / `group` / `private`; entries for people and groups), the known `id`s with their
directories (`project_ids`), from v0.4 the passwords
(Argon2id hashes in a table of their own, 10.2), each person's preferences and the action
log, which the log of permission changes of v0.1 became (10.2, [A-ADR-047](decisions/0047-team-shared-work.md)), and the
feedback reports of "Zgłoś uwagę" (table `feedback`: text, contact,
page, browser, diagnostics, read flag and the sending account; 6.5, 9.2). This state cannot
be rebuilt from disk, so rebuilding the index
does not touch it, the schema changes through migrations (not by rebuilding; schema
version 2, the `id`s of the projects; a database numbered 5 before Nogat REL-1.4 is version
1). Before a migration the file is copied beside it as `state-schema-<n>.sqlite` (`0600`; a
further copy, of another state, with its UTC time), which an older Archiwista opens.
`archiwista serve` copies the whole file every day ([A-ADR-067](decisions/0067-local-state-under-state-dir.md)): at its start
when the newest copy is more than 24 hours old, and at 04:30 local time, with SQLite's online
backup into `<data_dir>/backup/archiwista/state-YYYY-MM-DD.sqlite` (mode `0600`, checked with
`PRAGMA quick_check`), deleting its own copies older than 30 days; `archiwista state backup
[--output FILE]` writes one at once, and `archiwista doctor` warns when the newest copy is
more than two days old. `archiwista state export` (JSON `archiwista-state/1`, with the password
hashes: a secret, written with mode `0600`; a copy written as `archiwista-state/2` or before
v0.4 still imports), restored by `archiwista state import` into an empty database, moves
accounts between installations; the feedback reports are not in that document, only in a
copy of the file.

In a production deployment the store may remain on an HDD/NAS, but the state folder (the
index) and the caches (the preview cache) should be on a local SSD. `archiwista serve` refuses
to start when the folder of `state.sqlite`, the state folder or the caches lie on an SMB share
where SQLite cannot write from Linux (a `cifs` or `smb3` mount without the option `posix`;
`io_error`, reason `sqlite_on_share`). Store files must not be copied manually in order to
speed up previews.

Contents (logical tables; the schema will be set by the implementation plan):

| Table | What it holds |
|---|---|
| `stores` | stores: identifier (a short name given by the user, e.g. `zespol`), producer directories (Kartograf, Obserwator) and path aliases, availability, scan times and statistics |
| `segments` | segments: producer, product, source (`dataset`), human-readable name (`describe_segment`; for Obserwator the name of the dataset from the Obserwator registry in Polish, for a station catalog or stored analyses the name after its provider, the country of the provider and the family of the dataset as the product: `hydro`, `meteo`, `groundwater` (from 0.4.0, „Stacje wód podziemnych”), `imgw_pmaxtp` (the slug of PMAXTP, which has no family), `stations` or `analyses`, because Obserwator has no products and the "Magazyn" (Store) view and the Map panel group by product — ADR 0032, decision 10; a producer without a list of segments, like Obserwator, describes the segments that its entries named, after the pass), recognized / unrecognized |
| `slots` | slots: segment, hierarchy, name, unit kind and code, the producer's slot key (`slot_key`, opaque to the index), current version, `full_sheet/` version, number of versions; in the Obserwator catalog a slot is an archive file (path on the server), a station directory or the dataset series (from 0.4.0 also one slot per month of an hourly series, `series:<key>:<YYYY-MM>`, 4.8.7) — the name of an archive slot is its file, that of a station directory its key (`catalog:pl.imgw.stations`), and the slot key is the Obserwator key (`archive:pl.imgw.hydro_daily:2024/codz_2024.zip`) |
| `versions` | versions: label and its source, `sha256`, size, coordinate systems, resolution, `nodata`, data year and date, campaign and request number, release, download date, provider (`provider`: `IMGW`, `CHMU`), full sheet, coverage (`extra.coverage`), license, `parent_request` group key, native extent and its source, kind of location (`footprint`, `country`, `none` with a reason; [A-ADR-022](DECISIONS.md#adr-022-data-without-location-catalog-instead-of-the-map)), whether a footprint waits for the boundary of the file's unit (`outline_pending`, from 0.7.0, [A-ADR-064](decisions/0064-map-extent-and-unit-outlines.md)), state, the tier and publication state its sidecar records (`tier`: `telemetry`, `operational`; `publication`: `public`, `private`; empty for none, 4.8.7), full sidecar (JSON) |
| `version_shapes` | a version's footprint that is not a plain box: the WGS84 outline (a sheet's polygon, the boundary of the file's unit) and the native one, and for an outline of more than 200 positions the map's copy simplified within 0.0005°, about 50 m (`display`, from 0.7.0, [A-ADR-064](decisions/0064-map-extent-and-unit-outlines.md)); the map draws the copy, the area filter, the local coverage and the file card the outline |
| `observations` | the publication history of a slot (Obserwator only): a source served other bytes with the content of a version the producer already has — time, address, `ETag`, `Last-Modified`, size, `sha256` and the version with that content; it is neither a version nor a current version and enters no count; a record the pass did not see disappears |
| `footprints` | R*Tree: version extent in WGS84 (area filter and map) — only versions with a footprint |
| `stations` | stations from the current version of the station catalog: code, kind (`hydro`, `meteo`, `groundwater`, with a groundwater object's `groundwater_kind` `bore` or `spring`, 4.8.7), name, river, hydrographic code (with a prefix index, P19) and order, location (WGS84) with source and uncertainty, or no location with the reason from the catalog (IMGW-9), 1° square from the code, active or historical, year established, gauge zero elevation with its height system (`gauge_zero_vertical_crs`, from 0.14.0), river kilometre |
| `station_points` | R*Tree: station points (degenerate rectangles) — area filter and station layer |
| `station_series` | a variable of a station's series in the current dataset series version: file, `sha256` and rows, the variable's key (with the half-year period, e.g. `Q_max@winter`) and unit, first and last date with a value (of an hourly series the start of an hour, a UTC time), list of gaps, units with a value and aggregate sums (from the `series.json` listing, IMGW-8) and the station's own known periods (datasets of station files, ČHMÚ); `series_catalogs` keeps the version read, with the dataset's unit (`day`, `week`, `month`, `half_year`, `hour`), kind of years of its archives, first year and the periods known to the version, and of a series kept as one version per month the version of its latest month and every month read (`months`, 4.8.7); `skipped_series` keeps the series slots whose current version the index does not read because it knows no series of its unit (4.4) |
| `series_years` | each year of a variable in hydrological and calendar years (half-year characteristics: hydrological only): units, known units, units with a value — computed during indexing from the gap lists against the known periods (4.8.4); the labels, the Timeline and filters, whose longest gap comes from the gap list |
| `search` | FTS5: sheet codes, TERYT, KU, labels, request numbers, file names, human-readable product names, project names and the names of their pin groups, station codes and names, river names |
| `projects`, `project_stores`, `pin_groups`, `pins` | known projects, one per directory, as their file `archiwista-project.json` was last read (its state or problem, name, description, area): the store of each producer it names with the configured store matched, its groups with their origin, state (`open`, `closed`), the members of their closing (`closed_at`, `closed_by`, `pins_sha256`) and `digest_state` (`ok`, `mismatch`: the recorded digest against the pins as read; `NULL` without one), and the pins of each group with their `calls` linked to versions by store and path — the "which projects use the file" index (SCOPE 3.3; [A-ADR-049](decisions/0049-projects-in-archiwista.md) and its erratum 6) |
| `version_calls` | the command of a stored version as its producer rebuilds it (`command_for_version`), or the producer's refusal, per version, with the producer version that answered (asked again under another one): filled by pinning, by the project jobs and by the command of a version (`GET …/versions/{version}/command`), read by the project card ([A-ADR-049](decisions/0049-projects-in-archiwista.md) decision 10) |
| `availability` | latest availability reports per area and product, with a date (visible without a network); for IMGW datasets — published years with publication dates |
| `jobs`, `job_events` | history of background jobs and their events |
| `conversations`, `messages`, `proposals` | conversations with the assistant and its proposals |

Attributes for filters are computed during indexing from the sidecar by
`read_sidecar` (KA-2), which normalizes fields that differ between
products: the **data year** (campaign, LAZ flight date, release year) is
a separate field from the **download date** and is never replaced by it;
a version without a data year has an empty year, not the download year.

The **extent (footprint) of a file** is computed by `file_footprint` (KA-4) in the following order of
sources: `request.bbox` with `bbox_crs` (clips, collection area results,
SoilGrids, HSG) → sheet code from the parser (PL-1992, PL-2000, TM33) → file header
(GeoTIFF, ASC, JPEG with JGW, GeoPackage, LAS) → unit (TERYT from PRG, KU
from RUIAN, SM5 sheet from the CUZK index — with a network in the `footprints` job (5.6)
and with a local cache, from which a scan without a network takes the footprints of already
known units) → country. That order gives the envelope. From 0.7.0 (Kartograf 0.11.0, its
ADR-065; [A-ADR-064](decisions/0064-map-extent-and-unit-outlines.md)) a file of one TERYT unit (a county or a voivodeship, e.g. a BDOT10k
GeoPackage of a county) or of one KU is outlined by its unit's boundary, whichever source gave
the envelope: Kartograf reads it from the local cache, then from the store's own country
package of PRG (`boundaries/pl_prg_shp/country/pl.zip`) or RUIAN
(`boundaries/cz_ruian_shp/country/cz.zip`) without the network, then, only in the `footprints`
job, from the unit index, and simplifies it within 10 m. Such a footprint has the source `unit`
and no native outline. Until the boundary is known the file keeps its envelope, marked as
waiting (`outline_pending`); every full scan and the `footprints` job ask for it again, and only
a boundary replaces it. An SM5 sheet keeps its envelope.
An extent without a source is marked "bez obrysu" (no footprint) (the file is in the "Katalog" (Catalog), not
on the map). Conversion to WGS84 uses only Kartograf's pinned
transformation (KA-6): the default transformer can silently use an
approximate operation, and for S-JTSK that is a shift on the order of 100 m (ADR-024).
IMGW archives and series have the "country" extent; the map shows stations — points
from the station catalog (IMGW-9) in the `station_points` R*Tree.

**Location of objects (P13, [A-ADR-022](DECISIONS.md#adr-022-data-without-location-catalog-instead-of-the-map)).** Every index object — version,
slot, station — has a kind of location: `footprint` (footprint), `point` (station),
`country` (country extent: national files, IMGW archives and series) or
`none` with a reason — files: `no_source` ("bez obrysu"),
`unreadable` (unreadable sidecar); stations: the reason from the station catalog
(IMGW-9: `none` — no source has coordinates, `zero` — `0,0`, `outside_country`).
Rules common to all producers and products:

1. The map draws only `footprint` and `point`; a location is never
   guessed or approximated (e.g. by the centre of the 1° square from the station code).
2. `country` and `none` objects are in the "Katalog" (Catalog) (6.8) — a view without a map
   with search and attribute filters, which shows all kinds of
   location.
3. The area filter splits the result into "w obszarze" (in the area) (intersection), "na granicy
   obszaru" (on the area boundary) (stations, 6.7), "cały kraj" (the whole country) (`country`, when the country of the area
   matches) and "bez położenia" (no location) (`none`) — the last group is never
   silently added to the area or removed from it; it is narrowed
   with attribute filters (river and hydrographic code, name, country, unit,
   product). For stations there is also a rough hint "kwadrat 1° z kodu
   przecina obszar" (the 1° square from the code intersects the area) (4.8.1), described as an inference from the code, not a location.
4. Every map view with a result gives a count of objects without a location
   ("3 stacje bez położenia", "2 pliki bez obrysu") with a link to the
   "Katalog" (Catalog) with the same product and filters.

### 4.4 Build and refresh

- **Full scan** (first start, `archiwista index build`): a pass of
  `iter_store` separately for each segment from `list_segments` (KA-1)
  in a bounded thread pool (SMB latency, not CPU); on a share, a
  segment is read in disjoint parts (`list_partitions`, KA-1),
  the heaviest first (weight: known versions of the part), so the largest segment
  does not end up last on a single thread; a local disk is read by one thread
  (GIL). The sidecar of each entry is read once by `iter_store` itself, and writes to the
  index go in batches within transactions; a background job with progress
  (an event after each segment, when all of its parts have finished).
- **Incremental scan:** version directories `<label>_<sha8>` are immutable,
  so known versions are neither read nor listed again: the index passes
  `iter_store` a mapping of version directory → file names (`skip_versions`,
  KA-1; a known directory costs 0 operations). The mapping covers only
  directories whose files were all valid versions at the last read;
  a directory with a problem, with a version marked "brak pliku" (file missing) or without
  metadata is listed and read like a new one. We check for the appearance of
  new version directories, the disappearance of known ones (a listing of the slot directory
  in `versions/`) and changes to link sidecars; a file deleted or added
  manually inside a known version directory is seen only by the full
  verification scan (below, "Triggers"). The current version is determined by the link
  sidecar (`StoreEntry.version_path`); the scan does not call `link_target`
  (KA-5), which on a share without stable inodes confirms the target by content
  — that is an on-demand action. The directory modification time is only
  a hint (on a share with an attribute cache it may be delayed) and does not
  replace the full verification scan.
- **Refresh on demand for a view:** when the user asks about an area
  and a product, Archiwista first refreshes exactly the slots of the units of that
  area (`iter_store(segment=…, units=…)`, KA-1; units from the availability
  report, from the sheet grid `find_sheet_outlines` or from footprints
  in the index), and only then shows the state of the store — the answer to
  the current question is up to date within seconds, also on SMB, independently of
  full scans. Known version directories of the area's slots and of their neighbours
  from the same directory (e.g. all units of a segment's `bbox/`) go
  into the `skip_versions` mapping, so they are not listed.
- **After own jobs:** Kartograf's result (`files[].file.version_path`,
  project pins) goes into the index immediately, without a scan.
- **The Obserwator catalog** is incremental only (IMGW-1): an incremental scan is
  listing the new version directories through Obserwator's `iter_store`. A new
  version of a station catalog or of a dataset's series rebuilds the tables
  `stations`, `station_series` and `series_years` from a single file (the catalog
  or the `series.json` listing), without reading Parquet files; the station view
  needs neither the network nor reading the series. `iter_store` has no scope
  below the directory, so an Obserwator scan always covers the whole directory, and the
  dataset (segment) is only a label: the job that scans one segment is taken by the
  producer that has it in the index (`segments.producer`; a name the index does not
  know is taken by the producers that scan by segments, that is, Kartograf), and for
  an IMGW dataset it ends with the error `unsupported` before anything is scanned
  (ADR 0032, decision 9).
- **The current version of an IMGW slot** does not follow from a link (Obserwator has
  none), so at the end of the pass Archiwista asks the producer (`current_version`,
  the capability `CurrentVersionAdapter`) about the slots the pass touched: a version
  written, returning or gone, a problem found or resolved, and the slots without a
  current version although the pass saw a version of them (an interrupted scan
  leaves such slots). A scan with no changes asks for nothing; an answer that names
  a version the pass did not see (one published after the listing) waits for the
  next scan. A slot with a damaged version has no current version (an older one does
  not take its place) and is "nieczytelny" (unreadable) with the problem from
  `iter_store`; a version directory without a sidecar (`missing_sidecar`) is not a
  version and does not change the current version.
- **The stations of a station catalog** (v0.5) come from the
  current version of each provider's catalog (slots `catalog:pl.imgw.stations`,
  `catalog:cz.chmu.stations`; the capability `StationCatalogAdapter`): after a
  pass over the whole store the index reads a catalog with `read_catalog` only
  when its current version is not the one the stations were read from (a full
  scan reads every catalog again), and replaces the provider's rows and points in
  one transaction. A station is the store, the provider and the code as text,
  so the codes of IMGW-PIB and ČHMÚ never collide; a station without a location
  keeps the catalog's reason (P13). A provider whose catalog has no current
  version has no stations; a version Obserwator refuses leaves it none, with the
  scan notice `stations_unreadable`, and is read again by the next scan.
- **The coverage of a dataset's series** (v0.5) comes from the
  current version of each dataset's series (slots `series:<dataset key>`; the
  capability `SeriesIndexAdapter`): after a pass over the whole store the index reads
  the `series.json` listing with `read_series_index`, never a Parquet file, only when
  its current version is not the one the coverage was read from (a full scan reads
  every listing again), and replaces the dataset's rows in one transaction, counting
  each year of each variable in both kinds of years from the gap lists against the
  known periods (4.8.4). A dataset whose series has no current version has no
  coverage; a version Obserwator refuses leaves it none, with the scan notice
  `series_unreadable`, and is read again by the next scan. From 0.4.0 ([A-ADR-059](decisions/0059-obserwator-3.2.0.md)) a
  series kept as one version per calendar month (slots `series:<dataset key>:<YYYY-MM>`,
  Obserwator's hourly series) is one series of its dataset: when the current version of
  any of its months is not the one read, every month is read again and the months are
  joined (4.8.7); a month Obserwator refuses is left out with `series_unreadable`, and
  the dataset has no coverage only when no month is left. A series of a unit Archiwista
  does not know (`unsupported`, reason `series_unit`; Nogat ECO-085) is skipped, never a
  failure: its versions stay listed, the coverage of its stations is not read, its slots
  are recorded in `skipped_series` with the version refused, and the scan gives one
  warning notice `series_skipped` per dataset when the version of one of its slots is not
  the one recorded, and on every full scan.
- **The trees of Obserwator's data root** (0.6.0, [A-ADR-063](decisions/0063-obserwator-catchments-and-profiles.md)): `series/`, `stations/`,
  `analyses/`, `catchments/` and `profiles/`. The CAMELS-PL catchments are the versions of
  one slot (`catchments:pl.imgw.catchments`); the profiles of Copernicus Marine are the
  versions of a slot per dataset and month (`profiles:<dataset key>:<YYYY-MM>`), like the
  months of an hourly series, and nothing in them is read (no coverage, no station); the
  Obserwator release 0.7.0 pins (3.7.0) lists them. An Obserwator that does not know a
  tree reports it as its problem `unknown_entry` (3.5.1, pinned by 0.5.1 and 0.6.0, so
  reports `profiles/`). A slot a directory lists in a tree the path rule
  places in the other directory (5.5) is left out of the pass, never asked about, and the
  scan gives one warning notice `unknown_tree` per directory and tree, at every pass that
  leaves such slots out (Nogat ECO-085): never a failure.
- **Triggers:** application start (incremental, if the last one is older than
  15 min), interval (by default 15 min for a share, 5 min for a local
  disk), the "Odśwież" (Refresh) button (store, segment, view), end of a background
  job; file-system change watching for local disks only
  (optional). A full verification scan every `full_scan_interval_h` hours
  (a setting, 24 h by default) or on demand with the "Pełny skan" (Full scan) button
  in the "Magazyn" (Store) view — only it notices a file deleted or added manually
  inside a known version directory. The time of the last full scan is visible
  in "Magazyn" (Store), in `/health` (`full_scan_at`) and in `archiwista status`.
- **Store unavailable** (missing directory or an empty mount point):
  scan aborted, index unchanged, banner "Magazyn „Zespół” jest niedostępny. Wyniki pochodzą
  z indeksu z 14:02 i nie dowodzą, że plików nie ma."; write actions disabled. We never
  mark the whole store as deleted because of a disconnected share. Each directory of a
  store is judged apart: one that reads nothing while the index holds entries in it is an
  unmounted share (`scan.store_empty`), and the scheduler counts a store with entries
  unreachable only when all its directories are empty (an empty Obserwator raw root beside
  its data root is one nothing was downloaded into yet; [A-ADR-056](decisions/0056-obserwator-raw-and-data-roots.md)).
- **Disappearances:** a version that is missing after a full pass gets the state
  "brak pliku" (file missing) (with a date); projects pinning it are marked. The entry
  disappears from the index only after the next full scan.
- **A change of index schema** in a new version of Archiwista = rebuild (it is a
  cache — no migration): an index of another `SCHEMA_VERSION` is emptied and recreated,
  its job history included, and the next full scan fills it. An addition within version
  1 (Nogat ECO-085: a column, a table or a wider constraint that older code never reads)
  keeps the number and is made in place instead, in one transaction, keeping everything
  the index holds (`initialize` answers `completed`, then `current`). The additions of
  0.4.0 ([A-ADR-059](decisions/0059-obserwator-3.2.0.md)): `versions.tier` and `versions.publication`, `stations.groundwater_kind`,
  the table `skipped_series`, and `series_catalogs` rebuilt in place with its rows for its
  wider `time_unit` check (`day`, `week`, `month`, `half_year`, `hour`) and its new column
  `months`. Versions an older Archiwista indexed keep an empty tier and publication until
  a full scan (`archiwista index build`, "Pełny skan"), which reads every sidecar again. The
  additions of 0.7.0 ([A-ADR-064](decisions/0064-map-extent-and-unit-outlines.md)): `versions.outline_pending` and `version_shapes.display`;
  an addition may carry a one-off data step run right after it, and that of
  `outline_pending` marks every footprint taken from a file's header or its unit's envelope
  as waiting, so the next full scan asks for the boundary of each such file's unit (4.3)
  and replaces the envelope when the boundary comes.
- Producer commands run outside Archiwista (Kartograf's CLI
  and Obserwator's, Hydrograf) are a normal situation: the index will see them at the
  next refresh.

### 4.5 Performance

Reference store: 50,000 slots, 80,000 versions (about 260,000 files
with sidecars and links, about 150,000 directories), 30 projects; an SMB 3
share on a 1 Gb/s network or a local SSD disk. Targets (acceptance criteria for v0.1,
a test on a synthetic store from the generator, section 11):

| Operacja | Udział SMB | Dysk lokalny |
|---|---|---|
| first full scan | ≤ 10 min | ≤ 2 min |
| incremental scan with no changes (in the background) | ≤ 3 min | ≤ 20 s |
| view refresh (area + product, ≤ 500 slots) | ≤ 5 s | ≤ 1 s |
| list query (page of 50 rows), p95 | ≤ 200 ms | ≤ 200 ms |
| footprints in the map view (≤ 5,000 objects; above that aggregation to a grid), p95 | ≤ 300 ms | ≤ 300 ms |
| text search, p95 | ≤ 200 ms | ≤ 200 ms |
| file card without preview, p95 | ≤ 200 ms | ≤ 200 ms |
| (v0.5) station layer in the view (≤ 5,000 points; above that clusters), p95 | ≤ 300 ms | ≤ 300 ms |
| (v0.5) table of the area's stations with coverage labels (≤ 200 stations), p95 | ≤ 300 ms | ≤ 300 ms |
| (v0.5) chart of a station's full daily series (about 27 thousand days → ≤ 2,000 points), first read, p95 | ≤ 500 ms | ≤ 200 ms |
| (v0.5) first scan of the reference Obserwator catalog | ≤ 2 min | ≤ 30 s |

Index ≤ 500 MB for 80,000 versions; server memory ≤ 500 MB without previews.
Reference Obserwator catalog: datasets from 4.8 over the full range of years (about 2,000
archives), a catalog of about 3,500 stations, one version of the dataset's series each.
The interface never waits for a scan: queries go to the index, and a scan in progress
is shown in the index banner ("Indeksowanie magazynu „Zespół”: 63 z 100 segmentów.").

Measurements of release 0.2.0 on the same store and share:
full scan on SSD 64.8 s, incremental 13.2–13.6 s, map query
for 4964 footprints p95 117.4 ms after the response improvement (`5610065`),
index 263 MB and server RSS 188–202 MiB. For previews, the p95 of an orthophoto
tile after the first read is 222 ms, a GeoPackage snapshot of 123 MB
5.8–6.3 s, own scan of 1000 files p95 0.89–1.07 s.
The threshold of ≥ 30 frames/s at 5000 footprints remains unverified
without access to a hardware GPU (SwiftShader: 8.4 frames/s).

### 4.6 Working on an SMB share

1. Archiwista writes none of its own SQLite files or caches over the share: the index and the
   caches lie on a local disk (4.3), and `archiwista serve` refuses a state database on an SMB
   mount without the option `posix`.
   The store is written only by the producers: Kartograf, which
   works without byte-range locks (versions through `os.link`), and Obserwator (point 9).
   On a share Archiwista writes only user data in a project directory on a person's
   command, the same way: the project file under a `mkdir` lock and with `os.replace`
   (4.7), area files, exports and snapshots through a temporary name and a rename.
2. The link target comes only from the link sidecar (`extra.link_target`).
   No logic based on inode numbers or link counts: on a CIFS share of the sample store
   the standard path and its version returned
   different inode numbers and different link counts (measurement 2026-10-17).
   Confirmation by content on such shares is done by Kartograf (KA-5).
3. Occupied space = the sum of file sizes in `versions/` (each version once);
   a sum over paths would count hard links multiple times.
4. A GeoPackage from the store is opened read-only as immutable
   (`immutable=1`): versions do not change, while an ordinary SQLite open on
   a share takes locks.
5. A file that disappeared between listing and reading is skipped
   and checked again in the next scan.
6. We do not follow symbolic links pointing outside the store.
7. The same share may be mounted under different paths (`Z:\kartograf`,
   `/mnt/nas/kartograf`): the store in the configuration has path aliases. A project
   file names the store root of each producer as written: relative to the project directory
   when the store has path aliases, so that it holds on every computer where projects and
   store lie on the same share, else absolute; Archiwista matches it by resolved path or
   alias, and moves it to another configured store on the owner's command
   (`PUT /projects/{project}/stores/{producer}`, 4.7), not by manual editing.
8. Share not connected — as in 4.4: banner, no scan and no write jobs
   (Kartograf requires an existing store directory anyway).
9. The Obserwator catalog follows the same rules: it is written exclusively by Obserwator,
   following Kartograf's publication model (IMGW-2): files from `.incoming/`
   reach the version directory through hard links (`os.link`), the sidecar
   of the main file commits the version last. A share with the Obserwator catalog must
   therefore support hard links — the same requirement as for Kartograf's catalog
   (point 1); without them
   an Obserwator write ends with the error `not_atomic`. After publication each file
   has one name (no persistent hard links) and there are no mutable
   files — so the inode pitfalls from point 2 do not apply to it; Parquet
   and GeoJSON files are read directly, without locks; Obserwator's SQLite cache
   is not part of the store and never lives on a share (IMGW-1).

### 4.7 Projects

A project records the work on one task: the area it covers, the store versions it
uses, the activity on it and its exports (ECO-054). It is Archiwista's own: Kartograf
and Obserwator keep no projects and only give the command of a stored version (KB-6,
IMGW-21). Decisions: [A-ADR-049](decisions/0049-projects-in-archiwista.md) (D1 to D7, decided 2026-10-31).

- **The file:** a project is a directory holding `archiwista-project.json`
  (`archiwista-project/1`), written only by Archiwista: `id`, the project's stable
  identifier (below); `name`, `description`,
  `created_at` and `created_by`; `layout`, `"en"` when the project's folders carry 0.5.1's
  English names (left out in a project written by 0.5.0 or older, 4.7.2); `area`, a
  geometry file in the project's `areas/` (`obszary/` in a project not yet migrated) with
  its SHA-256 (`areas/<area id>.geojson`, GeoJSON in WGS84); `stores`, for each producer
  the store of its pins: `producer` and an optional `root`, the producer's directory of a
  configured store as written (relative to the project directory when the store has path
  aliases, 4.6 point 7, else absolute); an entry without `root` (`null` reads as absent)
  means this computer's store of that producer, the default store's directory of it (5.5;
  [A-ADR-066](decisions/0066-default-store-and-projects-from-nogat-toml.md) decision 6, Nogat DEV-18.7; the schema stays `archiwista-project/1`); and
  `groups` of pins, each with a name, its origin
  — `plan`, the producer's calls (`command` and `options`) that the plan window downloaded
  it with, or `local`, the selections in the store that chose it ("Stan lokalny", the
  "Katalog" (Catalog), a "Karta pliku" (File card)) —, its state (`state`: `open`, a set in
  the making, or `closed`, also when the member is absent; a closed set holds `closed_at`,
  `closed_by` and `pins_sha256`, all three, an open set none) and its pins: `producer`,
  `version` (the version's file relative to the store, never a standard path), `sha256`,
  `content_sha256` when the sidecar has one, `size_bytes`, `unit`, `label`, `pinned_at` and
  `pinned_by`, and in a `plan` group `calls`, the places in `origin.calls` of the calls
  whose runs pinned it (`[]` for a pin added by hand; absent on a pin written before
  [A-ADR-049](decisions/0049-projects-in-archiwista.md) erratum 6). A set holding calls is `plan` (1 to 1,000 calls; the requests of its
  hand pins in `origin.selections`), any other `local`. Who sees and changes the project is
  in the state database (4.3, [A-ADR-029](DECISIONS.md#adr-029-store-write-role-and-project-sharing)), never in the file; own data and snapshots stay as
  4.7.1 says.
- **The stable `id`** ([A-ADR-071](decisions/0071-a-stable-id-of-a-project.md)): a UUID in lower-case hexadecimal digits; permissions and history
  go by it, so a project whose directory is moved or renamed keeps them. A new project has
  one. An existing one gets it when a scan or a change first loads it: under the project's
  lock, by one of the processes that load it at once, with the file as it was kept as
  `.archiwista-project.before-id.json` and its modification time kept. A folder that is read
  only keeps the project known by its directory until it can be written. A copied folder has
  the `id` of its original and shares its access and history, which `archiwista doctor`
  names, until the member is removed from the copy's file.
- **Writing:** every change takes the lock `.archiwista-project.lock` (a directory made
  with `mkdir`, an `owner` file in it), reads the file again, changes it and replaces it
  atomically (`os.replace`); a lock held by another writer is waited for 5 s, then the
  change is refused (`409 conflict`, `project_locked`, the lock's path): a lock stays only
  when a process dies during the milliseconds of a write, and only a person removes it
  (Archiwista never does). Members of a newer Archiwista's `/1` that this one does not
  know are kept; a file in a newer schema (`archiwista-project/2`) or an invalid one is
  shown with its problem and never written over.
- **What is pinned** ([A-ADR-072](decisions/0072-the-pinned-versions-from-the-project-files.md)): `archiwista version list-pinned` lists every version
  the projects pin, once, by store and dataset, for a copy of a store that keeps only the
  current and the pinned versions. It reads the project files, writes nothing and refuses the
  whole list when one project cannot be read.
- **Discovery:** the project directories in effect (`<data_dir>/projects` of `nogat.toml`
  first, then those of the configuration; 5.5, [A-ADR-066](decisions/0066-default-store-and-projects-from-nogat-toml.md)) are searched
  for `archiwista-project.json` only (depth ≤ 4, skipping `.git`, store directories and
  hidden directories; a file that is a symbolic link out of the project directory is
  invalid with `path_outside_root`). A directory holding only a producer's old manifest
  (`kartograf-project.json`, `imgw-project.json`) is no project and is not migrated (D4).
  A project is created by "Nowy projekt…" (`POST /projects`) in a project directory of the
  settings, by any signed-in person, who owns it ([A-ADR-039](decisions/0039-project-changes.md) erratum 3, kept by [A-ADR-049](decisions/0049-projects-in-archiwista.md)).
- **Link to the store:** each store root of the file is matched to the producer's
  directory of a configured store by resolved path or alias; an entry without `root` is
  matched to the default store `nogat` when it holds a directory of the producer (the
  producer's own default root, DEV-18.1, existing with its marker), and to no store when
  this computer has no such default store; a present root keeps its rules and matching.
  No match — "Magazyn projektu nieznany (…): …", whose fix adds the store in the settings
  or chooses a configured store for the producer (for an entry without `root` the problem
  says the file names no directory and this computer has no default store with one of the
  producer). The first pin of a producer adds its store, and `project store` (`PUT
  /projects/{project}/stores/{producer}`) moves it: Archiwista writes the entry without
  `root` when the store is the default store, so the project opens on any computer whose
  `nogat.toml` names its storage, and with `root` for a store added by hand ([A-ADR-066](decisions/0066-default-store-and-projects-from-nogat-toml.md)).
  Hydrograf reads entries without `root` (its ADR-095) before an Archiwista release stops
  writing it. A pin from another store than the one the project names for that producer
  is refused.
- **Pins → versions:** by the `version` path (relative to the store) and `sha256`; a pin
  without a present version in the index has the state "brak w magazynie", one with other
  content "inna treść niż przypięta (SHA-256)", one of an unknown store "magazyn projektu
  nieznany". Many projects and groups may pin the same version.
- **Pinning what the store holds** (no network): "Dodaj do projektu…" of "Stan lokalny"
  (the area, product, year and variant of the map), of the "Katalog" (its current result)
  and of the "Karta pliku" (the version chosen on its timeline, an older one too) adds the
  versions with their `sha256` from the index to a new set, written closed at once (open
  when every version was skipped), or to a set in the making of either origin ("Zestaw w
  budowie"); a closed set takes none (`409 set_closed`). A closed set also keeps the
  project's area it was closed for: another area or none is `409 set_closed` until it is
  opened for editing ([A-ADR-049](decisions/0049-projects-in-archiwista.md) erratum 9).
- **Pinning new data:** the plan window's "Dodaj do projektu" (a project and a new set's
  name, or a set in the making of the project) makes the window's download pin, at its
  end, every file of its `files[]` and every position of its plan the store already held,
  as a new set of origin `plan` with the calls (closed at once, or left open with "Zostaw w
  budowie"), or appended with its calls to the chosen open set, each pin naming its call;
  a run that did not wholly succeed pins nothing, and a set closed meanwhile takes nothing
  (the job ends `partial`, the files stay).
- **Sets in the making and closed sets** ([A-ADR-049](decisions/0049-projects-in-archiwista.md) erratum 6): a set is built in the
  making ("w budowie": "Nowy zestaw w budowie…" on the card, `archiwista project draft`,
  or "Zostaw w budowie" in the plan window) from several plan windows and hand pins of one
  producer (another producer's are refused, `409 set_producer`), and "Usuń polecenie"
  removes one call with the pins only it pinned. "Zamknij zestaw" freezes it: refused for
  a set with no pin, a job writing into it, or a pin that is not `ok` at the last scan
  ("Weryfikuj" first is advised); it writes `closed_at`, `closed_by` and `pins_sha256`, the
  SHA-256 of the lines `<producer>\t<version>\t<sha256>\n` of its pins sorted by producer
  and version (`archiwista.projects.document.pins_digest`), which a reader of the file
  (Hydrograf) can compute to see that the set did not change. A closed set takes no pin,
  unpin, removed call or re-pin; "Otwórz do edycji" opens it again (and removes the three
  members), and closing it again records a new digest. A digest that no longer matches the
  pins (the file changed outside Archiwista) is shown on the card ("Skrót zestawu nie
  zgadza się z przypięciami: …"). Sets written before are closed without a digest. At the
  terminal: `archiwista project draft`, `project pin … --open | --add`, `project uncall`,
  `project close`, `project reopen` and `jobs start --kind download … --pin-open | --pin-add`
  ([AGENT_API.md](AGENT_API.md)).
- **Jobs of a project** (5.6): "Weryfikuj" (`project_verify`, no network: Archiwista
  hashes the pinned files; a pin whose bytes changed but whose `content_sha256` matches a
  present version is shown apart, not as an error), "Sprawdź aktualizacje"
  (`project_check`: the producer's check of each group's calls, or of the command of each
  version pinned locally, compared by slot and `sha256`, never by count), "Przepnij"
  (`project_repin`: one group's calls in the update mode, its pins replaced after the whole
  run succeeded) and "Przywróć brakujące" (`project_restore`: the calls in the default
  mode; a missing pin is kept when its `sha256`, or for ČHMÚ its `content_sha256`,
  returns). "Przepnij" and "Przywróć brakujące" of a set open its plan window first (6.1
  "Plan before action"; [ADR-042](decisions/0042-actions-in-the-interface.md) erratum 2): the set's check runs, the window shows the
  set's plan (the pins by state, the pins a re-pin moves, the positions it adds, the
  missing versions a restore downloads again, the command lines), and the job starts
  only when the person confirms it, naming that check (`plan_job`); a set changed since
  its check is refused (`409 plan_mismatch`), and the job asks the source again, so it
  fetches what the source has then. A version whose command the producer cannot rebuild
  (KB-6, IMGW-21) is pinned, verified and exported, and its check, restore and re-pin are
  disabled with the producer's reason (D5). In a set of calls and hand pins each run pin
  goes by the set's calls and each hand pin by its own command; the calls run with their
  options as written (`year` too), never dropped or changed. A closed set is not re-pinned
  (`409 set_closed`, before the job and again under the lock). IMGW pins of archives are
  checked, re-pinned and restored by the call Obserwator rebuilds of their versions
  (`store sync`; [A-ADR-050](decisions/0050-obserwator-commands.md)); Obserwator has no mode that keeps the
  stored versions, so a restore fetches the source's current file and reports
  `not_restored` when its bytes differ. Pins of series and station catalogs (versions of
  the data root, which Obserwator builds offline) are `not_checkable` ([A-ADR-056](decisions/0056-obserwator-raw-and-data-roots.md)).
- **Activity:** the project card lists the action log's entries of the project ([A-ADR-047](decisions/0047-team-shared-work.md);
  D7): who created, changed, pinned, unpinned and exported it and which of its jobs ran,
  without the client addresses.
- **Exports:** "Eksportuj…" copies the pinned files into the category folders of
  `exports/<name>/` with `README.txt`, optionally also `exports/<name>.zip` (8.4; D6,
  [A-ADR-049](decisions/0049-projects-in-archiwista.md) erratum 1; `eksport/` in a project not yet migrated, 4.7.2); the QGIS project
  comes with v1.1.
- **Usage index** ("Przypięta w: …") is the table of pins of the index; nothing goes
  into sidecars (a sidecar is immutable, SCOPE 3.3).
- **Changes from outside:** a project file changed while the application runs (another
  Archiwista, a person) is noticed by its modification time and size at the next scan and
  read again under the lock before every change.
- **IMGW data in projects (P18):** IMGW archive and series versions are pins like any
  other, from the "Katalog" and the file card, and from v0.5 the station views ([A-ADR-023](DECISIONS.md#adr-023-imgw-data-in-projects-the-imgwtools-manifest) erratum 3);
  restoring by content (`content_match`) is shown apart from "przywrócone", never as a
  silent re-pin.

#### 4.7.1 Own data and snapshots (v0.2, A-ADR-027)

Decided 2026-10-18: own data are read from the folder assigned
to the project, and snapshots are made by Archiwista in that folder.

- **Data folder:** every project has an own-data folder — by default
  `<project directory>/data/` (`dane/` in a project not yet migrated, 4.7.2); another folder is set by the project's owner or an
  administrator (`project.write`, `PUT /projects/{project}/data-dir`; an owner
  who is no administrator only inside the project's directory, [A-ADR-029](DECISIONS.md#adr-029-store-write-role-and-project-sharing)
  erratum 2) and saved as its real path. Every folder lies outside the stores,
  Archiwista's local directory and the folders of other projects, and a folder
  inside the project's directory (the default one too) must still lie there after
  resolving symbolic links: every scan and every snapshot check these rules again,
  and a folder breaking one is `invalid` and not read (`own_folder_invalid`). Archiwista's
  configuration saves the choice, not the project file.
  The folder is indexed like a read-only store: raster
  and vector files recognized by GDAL/OGR (GeoPackage, Shapefile as a complete set
  of files, GeoTIFF, GeoJSON, FlatGeobuf…), with extent, CRS, layers,
  feature count and attribute schema; other files are "nierozpoznane" (unrecognized). Reading
  happens in the worker process as with geometry files (10.1).
- **Three SQLite states:** a GeoPackage without `-wal` (and without an active `-journal`)
  is read through `immutable=1` with an immutability check; with `-wal`
  and `-shm` a local copy of committed rows is created through
  `Connection.backup`; with `-wal` without `-shm` (or with an active `-journal`)
  the stable files are copied to a working directory and the state is
  recreated only there. GDAL does not open an active WAL directly in the
  source folder; working files are outside the store and the project folder
  (`owndata/content.py:consistent_sqlite_read`).
- **View:** general kind ([PRD](PRD.md) N8.3): footprint from the extent, preview as for
  store files (5.7), metadata; in the project view the "Dane własne" (Own data) group
  next to the producers' jobs, on the map together with the project's pinned data.
  No availability labels (there is no remote source).
- **Snapshot** ("Zrób migawkę" (Make a snapshot); requires `project.write`: the project owner
  or an administrator, [A-ADR-029](DECISIONS.md#adr-029-store-write-role-and-project-sharing)): the plan shows
  the file, size and location; the copy goes to
  `<data folder>/.versions/<name>/<YYYY-MM-DD>_<sha8>/` (`.wersje/` in a project not yet
  migrated, 4.7.2) together
  with `snapshot.json` (`migawka.json`; `archiwista-snapshot/1`: source path, files with SHA-256
  checksums, size, date, author, feature count, extent, user
  description). Rules:
  1. append-only: snapshots are never overwritten or deleted;
  2. atomic write: copy to `.versions/.incoming/<host>_<pid>_<token>/`,
     checksum verification, publication by renaming the directory — an error when
     the target exists; leftovers older than 24 h are a project problem;
  3. consistent copy of a file in use: GeoPackage through an SQLite backup
     (not a byte copy with an open WAL), Shapefile and other multi-file
     formats as a complete set;
  4. the same content as the last snapshot = "bez zmian od migawki z …", with no
     new directory.
- **Version series:** a file's snapshots are its versions: the version timeline in the
  "Karta pliku" (File card), layers in the "Wachlarz" (the Fan), the curtain and metadata comparison (feature
  count, extent, schema). Feature differences (added, removed, changed)
  — later, as a separate decision.
- **Change since snapshot:** a scan compares the current file with the last snapshot
  (checksum, date, feature count) and shows "zmieniony od migawki z …";
  the history of observed states (without content) is kept in the index.

#### 4.7.2 The folder names of a project (0.5.1, A-ADR-062)

Decided 2026-12-02 (Nogat ECO-101, DEV-2.6): the folders Archiwista writes in a project are
English, within `archiwista-project/1`, a bounded exception to ECO-085.

| 0.5.0's names (layout `pl`) | 0.5.1's names (layout `en`) |
|---|---|
| `obszary/` | `areas/` |
| `eksport/<name>/`, `eksport/<name>.zip` | `exports/<name>/`, `exports/<name>.zip` |
| `dane/` (the default data folder) | `data/` |
| `<data folder>/.wersje/` | `<data folder>/.versions/` |
| `migawka.json` | `snapshot.json` |
| `area.path` and the plan groups' call options `obszary/<id>.geojson` | `areas/<id>.geojson` |
| no `layout` | `"layout": "en"` |

- **The marker:** the project file's optional member `layout`, the one value `"en"` (any
  other is `invalid_project_file`, rule `layout`). A project without it is in the old names.
  REST names it in each project's item and card (`layout`, `en` or `pl`), so the interface
  and the API's descriptions name the project's own folders.
- **Writing:** a new project is written in the new names with `layout`; a project in the
  old names is written in its old names, so it does not become mixed. A new export's
  category folders are English in either ([A-ADR-049](decisions/0049-projects-in-archiwista.md) erratum 10). The snapshot's document
  `archiwista-snapshot/1` and a snapshot's ref do not change.
- **Reading, both names:** the area and the calls' area files by the path the file records,
  below `areas/` or `obszary/` (a missing file is looked for under the other folder); the
  exports and the snapshots under both folders and both documents, listed together, a name
  under both once, from the project's own folder; the default data folder is the one of the
  project's names when it exists, else the other one. A new snapshot's label is free under
  both folders. Deleting a project removes its exports and area files under both names.
  Archiwista never overwrites, merges or deletes an entry because of its name.
- **`project migrate`** (`archiwista project migrate --project PROJEKT [--check]`, `POST
  /projects/{project}/migration`; `project.write`, offline, logged as `project.migrate`)
  moves a project from the old names to the new ones:
  1. refused, nothing changed, while the project file cannot be read, a job of the project
     waits or runs (a snapshot or a scan of its data folder too), a snapshot is being made
     (`.incoming/` holds entries: `snapshot_running`) or, for a run, another writer holds the
     lock (`project_locked`);
  2. the plan: each folder (`snapshots` in the data folder, `data`, `exports`, `areas`) is
     `rename`, `move_entries` (both names are there: the old one gives up its entries one by
     one and goes), `unchanged` or `conflict`; the snapshot documents to rename; the file's
     changes (`area.path`, the number of the calls' area options, `layout`). `--check`
     stops here, a success also with a conflict (DEV-19.10);
  3. a conflict refuses the run with nothing moved: the default data folder, or one entry
     (an area file, an export with its ZIP, a snapshot), under both names (`409 conflict`,
     `migration_conflict`, both paths in `details.paths`);
  4. the run, under the project's lock: the snapshot documents, `.wersje/`, `dane/`,
     `eksport/` and `obszary/`, each a rename within one file system that never replaces an
     entry (nothing is copied; a snapshot's `0555` directory gets its owner's write bit for
     the moment of the rename), and last the file, written atomically with `area.path`, the
     calls' options and `layout`, keeping its modification time (the exports'
     `changed_since` holds). A data folder of `own_data_dirs` keeps its name; only its
     `.wersje/` and documents move. A run stopped anywhere leaves a project 0.5.1 reads;
     running it again completes it, and a finished one is `unchanged`;
  5. afterwards the card is indexed again and the data folder scanned (`own_scan`).
- **`doctor`** names each project of the project directories: in the old names (which
  `project migrate` moves), in the new names (read only by Archiwista 0.5.1 or newer and
  Hydrograf 0.8.1 or newer), or, as a warning, mixed, with both paths (an interrupted
  migration, a folder moved by hand, or what an older Archiwista wrote into a migrated
  project).
- **Older readers:** a project in the new names, migrated or new, cannot be read by
  Archiwista 0.5.0 or older nor by Hydrograf 0.8.0 or older, and is not refused cleanly
  (with an area, `invalid_project_file` at `/area/path`; without one, its exports, data
  folder and snapshots are missed). Hydrograf 0.8.1 and every Archiwista reading a project
  folder come first; a rollback first restores the project files, or undoes the migration
  by hand ([CHANGELOG](CHANGELOG.md) 0.5.1).

### 4.8 IMGW data: datasets, stations, series

IMGW-PIB measurement data is written by Obserwator to the store: the archives to its raw
root, the series and station catalogs it builds from them to its data root (Obserwator's
ADR-017, [A-ADR-056](decisions/0056-obserwator-raw-and-data-roots.md); [A-ADR-019](DECISIONS.md#adr-019-two-store-producers-kartograf-and-imgwtools); contract: 12.7–12.8). Archiwista reads it through the Obserwator
read API and keeps only a cache in the index (4.3). Scope of v0.5 (MVP v1.0)
(decided 2026-10-17; paths relative to
`https://danepubliczne.imgw.pl/data/dane_pomiarowo_obserwacyjne/`,
`IMGWTools/src/imgwtools/core/url_builder.py:104-250`):

| Dataset (Obserwator key) | IMGW archives | Variables | Interval, years |
|---|---|---|---|
| Hydro daily (`pl.imgw.hydro_daily`) | `dane_hydrologiczne/dobowe/<year>/codz_<year>_<mm>.zip` (up to 2022), `codz_<year>.zip` (from 2023) | H — water level [cm], Q — discharge [m³/s], T — water temperature [°C] | day; hydrological, 1951–2025 |
| Hydro monthly (`pl.imgw.hydro_monthly`) | `dane_hydrologiczne/miesieczne/<year>/mies_<year>.zip` | H, Q, T: month minimum, mean and maximum (`H_min`, `H_mean`, `H_max`, … `T_max`) | month; hydrological |
| Hydro semiannual and annual (`pl.imgw.hydro_semiannual`) | `dane_hydrologiczne/polroczne_i_roczne/<year>/polr_<H\|Q\|T>_<year>.zip` | H, Q, T: min., mean and max. (`H_min` … `T_max`) with the dates of the extremes; winter half-year (XI–IV), summer half-year (V–X), year (the listing has keys with the period, e.g. `Q_max@winter`) | half-year, year; hydrological |
| Meteo daily — climate (`pl.imgw.meteo_climate_daily`) | `dane_meteorologiczne/dobowe/klimat/<folder>/<year>_k.zip` (up to 2000; folder = five-year period), `<year>_<mm>_k.zip` (from 2001) | Tmax, Tmin, Tmean (`Tmean`) — air temperature [°C]; P — daily precipitation total [mm]; in 3.0.0 also `Tground` — minimum ground-level temperature [°C] and `snow_cover` — snow cover depth [cm] | day; calendar, from 1951 |
| Meteo daily — precipitation (`pl.imgw.meteo_precip_daily`) | `dane_meteorologiczne/dobowe/opad/<folder>/<year>_o.zip` (up to 2000), `<year>_<mm>_o.zip` (from 2001) | P [mm]; in 3.0.0 also `snow_cover` — snow cover depth [cm] and `fresh_snow` — depth of freshly fallen snow [cm] | day; calendar, from 1950 |
| Meteo daily — synoptic (`pl.imgw.meteo_synop_daily`) | `dane_meteorologiczne/dobowe/synop/<period>/<period>_<nr>_s.zip` (five-year folders 1966–2000), `<year>/<year>_<nr>_s.zip` (from 2001; `<nr>` the last three digits of the station code), `<year>/<year>_<mm>_s.zip` (the whole country, running year) | Tmax, Tmin, Tmean, Tground [°C], P [mm], `snow_cover` [cm] (the climate names) and the synoptic variables: sunshine, phenomena durations, cloud cover, wind speed, vapour pressure etc. (Obserwator ADR-022 D3) | day; calendar, from 1966 |

The names of variables and units in Obserwator files (the `series.json` listing,
Parquet metadata, CSV export) are keys, not interface texts: `H`, `Q`,
`T`, `Tmax`, `Tmin`, `Tmean`, `P` etc. and the units `cm`, `m3/s`,
`degC`, `mm`; the interface shows them in Polish ([m³/s], [°C], "Tśr").

Outside the scope of MVP v1.0: current data and warnings (IMGW API), alarm levels,
ice phenomena (`zjaw_<year>.zip`), term and monthly meteo, PMAXTP and IMGW grids (e.g. PL1GD-T). The archives are handled by
a single mechanism, so further datasets are new Obserwator entries, with no changes
to the model. Obserwator also downloads, without a store, synoptic term data
(`pl.imgw.meteo_synop_terms`), the archives of hydrological and meteorological warnings
(`pl.imgw.warnings_hydro_archive`, `pl.imgw.warnings_meteo_archive`) and actinometric
data (`pl.imgw.actinometric`) (Obserwator ADR-023); Archiwista does not index them.

#### 4.8.1 Stations, series, archives and versions

| Entity | Attributes | Source |
|---|---|---|
| **Station** | code — 9 digits as text (e.g. `149190310`; first digit: `1` hydro, `2` or `3` meteo; digits 2–3 and 4–5 are the degrees of latitude and longitude of the 1° square — an inference from the data, to be confirmed with IMGW: consistent for 905 of 910 hydro stations from the map API and 786 of 787 stations of the public meteo API); kind (`hydro`, `meteo`), for meteo also synoptic, climatological or precipitation (`meteo_kind`: `synoptic` — a station in the current `pl.imgw.meteo_synop_daily` series (Obserwator's `synop`, ADR-022 D5 of Obserwator), `climate` — otherwise one in the current `pl.imgw.meteo_climate_daily` series, `precipitation` — only in the current `pl.imgw.meteo_precip_daily` series, `null` — a station without a current series, and always for ČHMÚ; Archiwista shows a meteo station with `null` as "stacja meteorologiczna" (meteorological station), not as an error); name; river and its hydrographic code from the IMGW list (e.g. Raba `2138`, Mszanka `21382`); order from the IMGW list (grows along the river's course — an inference from the data); location (lon, lat; EPSG:4326 assumed — IMGW does not declare it) or none, the source and uncertainty of the location, catalog date (the label of the catalog version and `downloaded_at` of its sidecar, not a station field); active (present in the public API on the catalog date; `active`) or historical; year of establishment, gauge zero elevation, river kilometre, height of the meteo station | station catalog (IMGW-9; `stations.geojson` fields) |
| **Series** | station × dataset: variables with units, interval (day, week, month, half-year, year, hour; 4.8.7), kind of years, for each variable the first and last date with a value and a list of gaps | the station's Parquet file in the dataset's series version and the `series.json` listing (IMGW-7, IMGW-8) |
| **Dataset series** | version = snapshot of the series of all stations in the dataset built from specified versions of archives (`source_files[]`); the periods of the inputs (`periods`, and for ČHMÚ stations — the station periods `stations[<code>].periods`) determine the known years (4.8.4) | `obserwator-meta/1` sidecar and the listing (12.8) |
| **IMGW archive** | path on the server (slot `archive:<key>:<path relative to the dataset directory>`, e.g. `archive:pl.imgw.hydro_daily:2024/codz_2024.zip`), period (year or month), versions with `sha256`, size, `ETag`, `Last-Modified` and download date; for ČHMÚ also signal observations (`observations/`, `obserwator-observation/1`) — the publication history of a file without new content, not versions (4.8.6) | `obserwator-meta/1` sidecar (IMGW-3, IMGW-5, IMGW-16) |
| **Station catalog** | a version of the station list with locations, separate for each provider (slots `catalog:pl.imgw.stations`, `catalog:cz.chmu.stations`); sources (URL, time, number of stations) in the sidecar | IMGW-9, IMGW-17 |

**Versions.** The identity of a version is the SHA-256 of the bytes (as in Kartograf),
and the label is only a name — a UTC date, and when on the same day
the same bytes arrive under a different signal, with the suffix `+<8 hex>` (e.g.
`2025-08-28+1a2b3c4d`; the version directory is `<label>_<sha8>`):

- **archive** — the `Last-Modified` date of the publication (e.g. `2025-08-28`,
  `label_source = "last_modified"`), without the header — the download date
  (`"downloaded"`); different bytes = a new version (for ČHMÚ — unless it is the same
  canonical content: then `unchanged` with a signal observation, 4.8.6), the same
  bytes under new headers = `relabeled`; current = the latest
  publication;
- **dataset series** — the latest `Last-Modified` of the inputs (`"inputs"`, like the
  release of HSG inputs); a new version only for a different set of `sha256` of
  the input archives or a new version of the `obserwator-series/1` schema;
  current = the most recently built; "nieaktualne" (outdated) when the current archives of the dataset
  are not its inputs (Obserwator `series_state`: `outdated`; no version —
  `missing`);
- **station catalog** — the download date (`"downloaded"`); current = the newest.

The current version is computed by the Obserwator API (`current_version`, IMGW-10), not
by Archiwista: the index stores the answer after a scan of the slots the scan
touched (4.4). A damaged version in a slot yields an error instead of silently choosing
an older one, so the slot then has no current version, and Archiwista shows it as
unreadable with the problems from `iter_store`
(12.7, IMGW-10). A version directory without the main file's sidecar is not
a version, but an interrupted or ongoing publication (IMGW-2): `current_version`
skips it without an error, and Archiwista shows the current version and next to it the problem
`missing_sidecar` (4.4). Nobody deletes old versions: a set pointing to older
series remains rebuildable, and Archiwista marks it as "nieaktualny" (outdated)
(8.4).

**Station location** (measurement 2026-10-17). IMGW archives carry no
coordinates; Obserwator assembles them in the station catalog (IMGW-9) from sources
in this order:

| Source | What it provides | Notes |
|---|---|---|
| public API `danepubliczne.imgw.pl/api/data/hydro` (listed on the `apiinfo` page, without field descriptions) | 913 hydro stations: `lon`, `lat`, river, voivodeship, year of establishment, gauge zero elevation, river kilometre | 32 stations with the placeholder `0,0` (= no location); usually 4 decimal places, 46 stations — from 1 to 3; responds without a `User-Agent` header |
| public API `…/api/data/meteo` | 788 meteo stations, 787 with `lon` and `lat`; year of establishment, height | telemetric network only: of the 2,149 codes of the meteo list in the IMGWTools repository (`data/meteo_stations_names.csv`) 562 have a location, and 225 API stations are not on that list |
| Obserwator local location file `hydro_stations_locations.csv` (`station_code,latitude,longitude`; in 3.0.0 outside the package — in `OBSERWATOR_REFERENCE_DIR`, by default `<cache_dir>/obserwator/reference`; created by `python -m obserwator.reference_data` from the map API) | hydro stations (file from the IMGWTools 2.1.1 repository: 1,288, including closed ones) | measurement for the 2.1.1 file (origin unknown) against the hydro API (779 common stations): median difference 33 m, p90,127 m, max. 2.9 km; no file = no this source |
| user coordinates file (CSV UTF-8 `station_code,latitude,longitude[,source]`) | supplements to locations of stations known from other sources, e.g. closed ones | `location_source = "user"`; a code only from this file does not create a station — it goes to the catalog problems (`catalog_problem`) |
| map API `hydro-back.imgw.pl` (undocumented) | 910 hydro stations with TERYT and the IMGW office | without `User-Agent` it responds 403 — **not required**; in 3.0.0 only indirectly, through the local location file (catalog building does not query it) |

A station without a location is neither guessed nor shown on the map (P13,
[A-ADR-022](DECISIONS.md#adr-022-data-without-location-catalog-instead-of-the-map)): it stays in the station catalog with the reason for the missing location (IMGW-9),
and Archiwista shows it in the "Katalog" (Catalog) (6.8), where it is selected by
attributes (river and hydrographic code, name, type); the 1° square from the code
is only a rough hint there. The location uncertainty is the
greater of: 150 m (p90 of differences between sources, rounded up)
and half the coordinate rounding step (two decimal places — up to
about 550 m).

A located station's `location_source` names where its position came from (Obserwator
3.1.0, Nogat ECO-082): the key of the dataset, `pl.imgw.hydro_now` and
`pl.imgw.meteo_now` (the two public APIs above), `cz.chmu.hydro_now`,
`cz.chmu.hydro_stations`, `cz.chmu.meteo_now` and `cz.chmu.meteo_stations` (ČHMÚ's,
4.8.6), or `static` (Obserwator's location file) and `user` (the user's coordinates
file). Archiwista shows it as the dataset's label of the "Katalog" (Catalog).

#### 4.8.2 Time

- **Hydrological year** N runs from 1 XI of year N−1 to 31 X of year N
  (`IMGWTools/src/imgwtools/db/models.py:101-140`); it numbers the archives
  and the hydro characteristics. Half-years: winter XI–IV (indicator 13), summer V–X
  (14), year (15) (`IMGWTools/data/desc/dane_hydrologiczne/polr_info.txt`).
- **Meteo archives** are numbered by calendar year. The numbering of the archives
  does not bind the view: both kinds of years are available for hydro and meteo data
  (P15, 6.7). The meteo hydrological year starts on 1 XI of the previous
  calendar year, so it is known only once the XI–XII archives of that year are available;
  the hydro calendar year works analogously, with the I–X and XI–XII archives of two
  hydrological years. Exception: IMGW half-year and annual characteristics
  are computed in hydrological years (half-years XI–IV and V–X) and have no
  calendar equivalent, so this dataset stays in hydrological
  years, and the year-kind switch does not apply to it (explanation
  at the switch; decided 2026-10-17, P15).
- **Dates in series** are calendar dates (ISO in files and the API, `RRRR.MM.DD`
  in the interface, [A-ADR-016](DECISIONS.md#adr-016-date-format-in-the-interface-and-the-map-basemap)); the hydrological year is a helper column in
  all datasets (IMGW-7). The view computes coverage in the selected kind of
  years (6.7).
- **Delayed publication:** hydro archives appear or are
  refreshed 10–19 months after the end of the year (`Last-Modified` measurement
  2026-10-17: `codz_2023.zip` — 2024-12-11, `codz_2024.zip` — 2025-08-28,
  `codz_2025.zip` — 2026-08-31, `codz_2022_06.zip` — 2024-04-24). The interface
  shows the publication dates of the latest yearly archives.

#### 4.8.3 Values and gaps

Obserwator does the normalization (IMGW-6); Archiwista receives a value or a gap
with a flag and does not know IMGW codes:

| Dataset | Missing value | Special value | IMGW description (`IMGWTools/data/desc/`) |
|---|---|---|---|
| daily hydro | H `9999`; Q `99999.999` ("przepływ nie był opracowywany"); T `99.9`; day without a record | — | `dane_hydrologiczne/codz_info.txt` |
| monthly, half-year and annual hydro | as above — gaps in observations made it impossible to compute the characteristic | — | `mies_info.txt`, `polr_info.txt` |
| meteo climate and precipitation | status "8" (no measurement); month without records | status "9" (no phenomenon) = 0; precipitation: day without a record in a month with records = no phenomenon; daily precipitation sum preceded by days with status "8" = **cumulative sum** for those days (a flag, not a daily value) | `dane_meteorologiczne/k_d_format.txt`, `o_d_format.txt` |

A missing Q does not mean a missing H, so coverage is computed separately for each
variable. Values are never filled in or interpolated. Some IMGW data
may be unverified (terms of use §6 para. 3) — the station card
says so.

#### 4.8.4 Coverage and series labels

The label ([A-ADR-021](DECISIONS.md#adr-021-coverage-labels-of-imgw-series)) says how complete a station's variable is within the range of
years. The server computes it from the gap lists in the series inventory (IMGW-8), separately for
each variable.

**Labels separately for each quantity (P16, decided
2026-10-17).** A station does not have one coverage label: each quantity
of the dataset has its own label, full years and gap list — hydro:
H, Q and T; meteo: precipitation, air temperature (Tmax, Tmin, Tśr) and other variables of the dataset.
The interface shows them together and separately (station panel, "Zestawienie" (Summary),
"Katalog" (Catalog), station card), and coverage filters apply to the indicated variable
("Q: ≥ 30 lat pełnych") and do not affect the others: a missing Q does not hide H.
A variable row has the short form "brak danych (tylko stan wody)": it names up to three
variables that have a value and counts more of them. Definitions for a station
and a variable:

- **R** — the year range of the view in the selected kind of years (4.8.2); by default from the
  first year of the dataset to the last published one.
- **Time unit** — day (daily datasets), week (weekly: a calendar week, Monday to Sunday,
  in the year of its Monday), month (monthly), half-year (half-year and annual), hour
  (sub-daily: a UTC hour); the week and the hour from 0.4.0 (4.8.7).
- **Known units** — units of R in the input periods of the current version of the
  dataset's series (`periods`); when the inventory gives station periods
  (`stations[<code>].periods` — datasets with station files, ČHMÚ), the units
  known for a station are the units of R in its periods ([A-ADR-021](DECISIONS.md#adr-021-coverage-labels-of-imgw-series) errata 3).
  The rest are **unknown** (archive or station file not downloaded, year
  not published by ČHMÚ, series not prepared, year not chosen for a series version of
  chosen stations and years) and are not gaps.
  Since Obserwator 3.1.0 a series version may hold a subset of its dataset's stations
  and years (`subset` of `series.json`, Obserwator ADR-026), whose periods are cut to
  the chosen years: Archiwista reads it as any version, so the years not chosen are
  unknown, not gaps, and a station not chosen has no series of the dataset, as a station
  without series (on the map a point without coverage colour).
  A year is known when all its units are known.
- **Value** — a unit with a value after normalization (4.8.3); a cumulative
  precipitation sum is the value of the day on which it was reported, and the days before it
  with status "8" are gaps.
- **y₁, y₂** — the first and last known year of R with at least one value;
  **K₁, K₂** — the first and last known year of R.
- **Gaps** — known units of years y₁–y₂ without a value; **gap share** =
  gaps / known units of years y₁–y₂.

| Label | When |
|---|---|
| "ciągły · 1951–2025" | y₁ = K₁, y₂ = K₂ and zero gaps; the label shows years y₁–y₂ |
| "luki 3% · najdł. 1981.06.02–1982.12.31" | y₁ = K₁, y₂ = K₂ and gaps > 0. The gap share in percent is rounded **up** to a whole number (2.15% → "3%"); a nonzero share below 1% is "<1%", never "0%". Longest gap = the longest run of consecutive known units without a value (dates `RRRR.MM.DD`, for characteristics `RRRR.MM`) |
| "częściowy · od 1972", "częściowy · do 1990", "częściowy · 1972–1990" | y₁ > K₁ or y₂ < K₂ — the station (or variable) starts or ends within the range; with gaps in years y₁–y₂ the suffix "· luki N%" is added |
| "brak danych" (hydro: "brak danych (tylko stan wody)" for the discharge when the water level exists in those years) | known years of R without any value |
| "nieznane" | no year of R is known |

When some years of R are unknown, the label gets the suffix "· nieznane:
2011–2025" (at most two ranges, otherwise "· nieznane: 15 lat").
In the row details: the number of gaps, **full years** (known years of y₁–y₂ without
gaps; the filter "≥ 30 lat pełnych" corresponds to the threshold below which Hydrolog
warns when analyzing flood frequency —
`Hydrolog/hydrolog/statistics/high_flows.py:167-172`), gaps longer than
30 days and the number of cumulative sums.

**All data, including data with gaps (P14, decided 2026-10-17).**
"Ciągły" (continuous) means zero gaps — no tolerance. The label describes the series but
filters nothing out: Obserwator downloads all archives of the range
and builds series for all stations of the dataset (IMGW-7), and the map, "Zestawienie",
"Oś czasu" (Timeline), "Katalog", station card, set, CSV export (IMGW-12)
and assistant proposals cover every station and every series regardless of
gaps, with a label ("luki 3%", "częściowy", "brak danych (tylko stan wody)").
Coverage filters ("≥ 30 lat pełnych", "etykieta: ciągły") work only
when explicitly enabled, are visible as chips, and a counter says how many stations
they hide ("ukryte filtrem: 4").

**Archive badge in the store** — archives are national, so there is one badge per
dataset and range, not per station:

| Badge | When |
|---|---|
| "pobrane" | every year of R has in the store the current versions of all parts of the dataset's archive (e.g. up to 2022 twelve `codz_<year>_<mm>` files, from 2023 one `codz_<year>`) |
| "pobrane 60/75 lat" | some of the years |
| "niepobrane" | no year |

Next to it is the state of the dataset's series: "szeregi 2026-08-31" (the label of the current version), "szeregi nieaktualne" (the current archives are not its inputs) or "szeregi nieprzygotowane" (Obserwator `series_state`: `current`, `outdated`, `missing`), and after a check at the source, the last published year and the date of its publication.

**Appearance** (as in 6.4: never color alone; decided 2026-10-26, M11): the colours of "pełne" (green) and "częściowe" (amber, called orange below) of 6.4, told apart also by fill and outline, so that colour-blind users can read them: "ciągły" (continuous) — green, solid fill; "luki" (gaps) — orange, solid fill; "częściowy" (partial) — orange, half fill; "brak danych" (no data) — grey, hollow (outline only); "nieznane" (unknown) — grey dashed outline, no fill. On the map the fill is that of the point, whose shape says the station type (6.7).

#### 4.8.5 IMGW license and terms

IMGW-PIB regulations (https://danepubliczne.imgw.pl/regulations):

- **§5 para. 3** — a work or product containing IMGW data carries the formula "Źródłem pochodzenia danych jest Instytut Meteorologii i Gospodarki Wodnej – Państwowy Instytut Badawczy";
- **§5 para. 4** — after processing, the following is added: "Dane Instytutu Meteorologii i Gospodarki Wodnej – Państwowego Instytutu Badawczego zostały przetworzone";
- **purpose of use** — Archiwista assumes private or research use (decided 2026-10-17; regulations §2 item 2, §4, §5 para. 1); the purposes in §3 para. 2 (including business activity, research for planning in water management) require an agreement with IMGW-PIB, unless the data are high-value data;
- **§6 para. 3** — some of the data may be unverified.

Every product of Archiwista with data of IMGW-PIB or ČHMÚ carries the lines Nogat's standard
prescribes (DEV §20, ECO-060, ECO-065; [A-ADR-055](decisions/0055-provider-attribution.md)), verbatim and in Polish whatever the language
of the answer: the attribution (`attribution`, in the order of DEV-20.4), then the terms notice
(`terms_notice`, DEV-20.7): the links to the IMGW-PIB terms that apply, never a summary of
them (ECO-065); each line once. The lines of IMGW-PIB (the standard's marks):

| Mark | Line |
|---|---|
| S | "Źródłem pochodzenia danych jest Instytut Meteorologii i Gospodarki Wodnej – Państwowy Instytut Badawczy" (§5 para. 3) |
| P | "Dane Instytutu Meteorologii i Gospodarki Wodnej – Państwowego Instytutu Badawczego zostały przetworzone" (§5 para. 4) |
| PS | "Źródłem pochodzenia danych jest Instytut Meteorologii i Gospodarki Wodnej – Państwowy Instytut Badawczy, dane pochodzą ze strony https://klimat.imgw.pl/opady-maksymalne" (PMAXTP, in place of S) |
| PP | "Dane Instytutu Meteorologii i Gospodarki Wodnej – Państwowego Instytutu Badawczego pochodzące ze strony https://klimat.imgw.pl/opady-maksymalne zostały przetworzone" (PMAXTP, in place of P) |
| M | "„Modele probabilistyczne opadów maksymalnych o określonym czasie trwania i prawdopodobieństwie przewyższenia – Projekt PMAXTP”, red. Bogdan Ozga-Zieliński, Instytut Meteorologii i Gospodarki Wodnej – Państwowy Instytut Badawczy, Warszawa 2022" (PMAXTP) |
| RD | "Regulamin danych IMGW-PIB: https://danepubliczne.imgw.pl/regulations" (terms notice: the terms of danepubliczne.imgw.pl) |
| RH | "Regulamin serwisu hydrologicznego IMGW-PIB: https://hydro.imgw.pl/#/regulamin" (terms notice: the station positions of the IMGW-PIB catalog, from the hydrological service) |
| RK | "Regulamin danych PMAXTP: https://klimat.imgw.pl/opady-maksymalne" (terms notice: PMAXTP) |

The ČHMÚ lines C and CP follow M (4.8.6). GUGiK's G and ČÚZK's Z follow CP, G before Z: the
state borders (PRG, RÚIAN) Obserwator checked a station catalog's positions against, named with
their products and days in the attribution of the catalog's sidecar ([A-ADR-055](decisions/0055-provider-attribution.md) erratum 3).

| Where | Lines |
|---|---|
| archive and station catalog sidecar (`license.attribution`, IMGW-3; Obserwator's text) | §5 para. 3; a station catalog's also G and Z |
| dataset series sidecar and CSV export (processed data: normalization and format change; Obserwator's text) | §5 para. 3 and 4 |
| a stored version as it is: the file card ("Kopiuj atrybucję" (Copy attribution) in its strip's dialog), `GET /stores/{store}/versions/{version}`, the version comparison (`GET /compare`, 8.5), the "Katalog" (Catalog) list of files (a page of `GET /slots`, 9.2) | an archive S, RD; a dataset series S, P, RD; the station catalog S, P, RD, RH and the G and Z of its sidecar; a PMAXTP cell PS, PP, M, RK |
| stations with their positions: the map, the "Katalog" (Catalog) list and "Oś czasu" (Timeline) of stations, the station card and the station comparison ("Kopiuj atrybucję" in the strip's dialog of both) | S, P, RD, RH and the G and Z of their catalog; when none of the stations has a position, S, P, RD and those G and Z |
| a station's series without positions: the chart (values simplified for display), the coverage of `GET /stations/{code}/coverage`, the datasets of stations | S, P, RD |
| hand-off `nogat-handoff/1` (`GET /stations/{code}/handoff`, 9.2) | S, P, RD |
| export (the section "Źródła danych i warunki korzystania" of its `README.txt` and `ATTRIBUTION.txt`, 8.4) | the lines of all versions of the export, each once |
| "Okno planu" (Plan window) and assistant proposals | Obserwator message about the purpose of use (IMGW-11), without blocking |

The lines are Obserwator's: its plugin declares, from Obserwator's own registry and
attribution, every provider with the lines of each origin and form of its data and their
order (`ProviderCatalogAdapter`, 5.3; `archiwista.providers`, [A-ADR-055](decisions/0055-provider-attribution.md) erratum 6), so the
data of every provider Obserwator has (IMGW-PIB, ČHMÚ, PIG-PIB, CAMELS-PL, Copernicus Marine,
SMHI, Syke, FMI, …) carry the lines Obserwator gives them, never copied from a sidecar (but
the lines with values a product fills, G and Z of a station catalog and PIG-PIB's W or
CAMELS-PL's L, which Archiwista finds by their fixed text in a sidecar and carries as written,
A-ADR-055 erratum 3): the producer names the
origin of a version's data (`DataOriginAdapter`, 5.3), so versions written by older Obserwator
releases carry the same lines. A version whose producer names no origin (Kartograf) carries
the attribution of its sidecar (`license.attribution`) as its one line, without a terms
notice. The PNG previews draw no lines, an open point against DEV-20.5 (A-ADR-055).
On screen a view or a card has one strip of Nogat's kit (`<nogat-sources>`, DEV-20.5,
A-ADR-055 erratum 1): S, P, PS, PP and the short lines CK, GK and ZK of C, G and Z
("Źródło: ČHMÚ, CC BY 4.0", "Źródło: GUGiK (PRG)", "Źródło: ČÚZK, CC BY 4.0"), each once, then
"Źródła i warunki" (Sources and terms), which opens every line and the terms (6.7,
"Licence"); the answers, the CSV, the hand-off and the exports keep every line in full.
Archiwista informs about the terms but does not enforce them — it does not know the purpose of use.

#### 4.8.6 ČHMÚ stations (CZ, from v0.6)

From v0.6 Obserwator also writes ČHMÚ data to the same Obserwator directory (Český hydrometeorologický ústav, https://opendata.chmi.cz; decided 2026-10-18; requirements IMGW-15..IMGW-19). Archiwista reads them with the same Obserwator adapter and shows them in the same views as IMGW stations (6.7): stations on the map and in the "Katalog" (Catalog), the "Zestawienie" (Summary) with series coverage separately for each variable, the "Karta stacji" (Station card) with a chart, freshness and synchronization of archives, project jobs. Scope (Obserwator 3.0.0 keys and paths, ADR-003 D4 Obserwator):

| Dataset | ČHMÚ archives | Variables | Interval, years |
|---|---|---|---|
| Daily hydro (`cz.chmu.hydro_daily`) | `hydrology/historical/data/daily/H_<WIGOS>_DQ_<year>.json` — one JSON file per station and year | H [cm], Q [m³/s], T [°C] | day; archives numbered by calendar years (`year_type` `calendar`), the view — both kinds of years |
| Daily meteo (`cz.chmu.meteo_daily`) | `meteorology/climate/historical_csv/data/daily/{precipitation,temperature,snow}/dly-<WIGOS>-{SRA,T,TMA,TMI,SCE,SNO}.csv` — one CSV file per station and element (six per station since Obserwator 3.1.0, its ADR-003 erratum of 2026-11-21), whole history | precipitation `P` [mm], air temperature `Tmean`, `Tmax`, `Tmin` [°C], snow cover `snow_cover` and fresh snow `fresh_snow` [cm] (Obserwator 3.1.0) | day; `year_type` `calendar`, the view — both kinds of years |

Differences from IMGW, which Obserwator handles and Archiwista only displays:

- **Provider**: the identifier `CHMU` (machine value in `provider` of sidecars, entries and filters), display name "ČHMÚ" from the Obserwator provider descriptor; the dataset key prefix `cz.chmu.` is not the provider identifier (IMGW-15).
- **The publication unit is the station**, not the country: there is no archive of the whole country, so the freshness check and synchronization cover selected stations (area, list of codes, project job), not "the whole dataset". A station file for a year that ČHMÚ does not publish has the state "nieopublikowany" (unpublished) (Obserwator: `unverifiable` with `error` `"nieopublikowany"`): neutral information, not an error or a problem, and not the same as `missing` ("nowy plik u źródła" (new file at the source) — published, not downloaded). In coverage such a year is unknown, not a gap (IMGW-16). Station selection is mandatory (`stations`), years are chosen only for hydro (a meteo file covers the station's whole history); IMGW-PIB and ČHMÚ are not combined in one check.
- **Versions and pins** (ADR-003 D6, D14, D17, D18 Obserwator): the same bytes under a new signal = `relabeled`, as with IMGW; different bytes of the same canonical content (`content_sha256`, form `chmu-json/1`: JSON in canonical form without the envelope fields `zaznamID` and `datumVytvoreni`; `cz.chmu.hydro_daily` and the station lists have it) = `unchanged` without a new version, and the new signal goes once to the `observations/` registry of the slot. Archiwista shows observations as the publication history of a file — they are not versions or problems. A ČHMÚ pin is restored with identical bytes or explicitly by content (`restored_by_content`, job state `content_match` — "zgodne treścią" (matching by content), not "bieżące" (current)); a project job concerns one dataset, so one provider.
- **Identifier** of a station is WIGOS (e.g. `0-203-0-…`); identity in the index and in project jobs = provider + identifier, so PL and CZ codes do not collide. The ČHMÚ station catalog is a separate version (`stations/versions/chmu_stations/…`, slot `catalog:cz.chmu.stations`; hydro from the metadata `meta1.json` and `meta3.json`, meteo from `meta1-<YYYYMMDD>.json`, both families also from station list archives) with the same fields and rules for missing location as 4.8.1 (`meteo_kind`, `river_order`, `gauge_zero_m`, `river_km` empty), with SPA thresholds in the `thresholds` object; the hydro catchment hierarchy code is `HLGP4` (text, e.g. `1-05-03-0110`; meteo does not have it), and the prefix filter by full segments (e.g. `1-05`) works like P19.
- **Format**: hydro — JSON in UTF-8 (missing = no row or `null`), meteo — CSV (missing = empty `VALUE`); normalization to records with a flag (4.8.3; meteo also the source `QUALITY` and `FLAG` in the columns `<V>_quality`, `<V>_source_flag`) and the `hydro_year` column (XI–X) are on the Obserwator side; the inventory has `year_type` `calendar` and station periods (`stations[<code>].periods`), so the labels of 4.8.4 (units known per station) and the year-kind switch work unchanged.
- **License** CC BY 4.0 (`license.id` `CC-BY-4.0`, additive `terms_url`): ČHMÚ attribution in `license.attribution` of sidecars (IMGW-19; in series, catalog and export with a note about processing). Archiwista's products carry the line C "Źródło danych: Český hydrometeorologický ústav (ČHMÚ), https://opendata.chmi.cz, licencja CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/)" and, for processed data, the line CP "Dane ČHMÚ zostały przetworzone", once and never saying how (Nogat ECO-071): Obserwator's series and station catalog, as stored and in a hand-off, and Archiwista's station views (map, lists, card, chart, comparison); an older product's "Dane ČHMÚ zostały przetworzone (…)", whatever its words in parentheses, is read as CP; an archive as published C alone; never a terms notice (4.8.5, [A-ADR-055](decisions/0055-provider-attribution.md)). The lines come from Archiwista's catalog, not from the sidecar; the IMGW regulations (4.8.5) do not apply to ČHMÚ stations.

Out of scope for v0.6: current and hourly ČHMÚ data, CAP warnings, SPA states (shown at most as station attributes). Adapter: one Obserwator adapter — Obserwator 3.0.0 has ČHMÚ in the `obserwator` package (ADR-003 Obserwator; the tool and its package were renamed from IMGWTools and `imgwtools` in ECO-057, and the adapter and the extra follow as `archiwista.adapter.obserwator` and `archiwista[obserwator]`); should the provider ever move to a separate package, the decision on the adapter and extra will be made at that release (5.8, [A-ADR-024](DECISIONS.md#adr-024-data-sources-as-plugins-kartograf-required-imgwtools-optional); open question in the [PRD](PRD.md)).

#### 4.8.7 Obserwator 3.2.0: tiers, captures, hourly series and groundwater (from 0.4.0)

Obserwator 3.2.0 adds to version 1 of its formats (Nogat ECO-085: a reader that does not
know an addition can skip it) the tiers and captures of operational data (its ADR-030,
Nogat ECO-084), the hourly series kept as one version per month (ADR-031) and ČHMÚ's
groundwater (ADR-032). Archiwista 0.4.0 reads them ([A-ADR-059](decisions/0059-obserwator-3.2.0.md)); it is deployed on a shared
store before Obserwator 3.2.0 writes these additions there.

- **Tier and publication of a version.** A sidecar of a dataset whose tier is not
  `verified` has `tier` — `telemetry` (IMGW-PIB's monthly telemetry) or `operational` (what
  a source gives as current or unverified: the captures, ČHMÚ's `recent`, the hourly
  series) — and `publication`, `public` or `private`, the state of the version's source
  when it was written. A verified version's sidecar has neither, which Archiwista reads as
  verified and public (`null`). The index keeps both (4.3); the API's `Version` gives them,
  the command line prints „telemetria: dane operacyjne, niezweryfikowane” or „dane
  operacyjne, niezweryfikowane” and the state, and the „Katalog” and the file card show
  them as badges (with „publiczne” or „prywatne” when the sidecar records a state).
  Downloads are unchanged: a signed-in person may download a private version, as
  Obserwator's ADR-030 D5 allows Archiwista's signed-in users; a view without sign-in that
  honours `private` is a later release's (ECO-084).
- **Captures.** The answers a source of current data gives are archive versions of the raw
  root, one a dataset and UTC day (slot `archive:<key>:<YYYY-MM-DD>.jsonl.gz`), which
  Obserwator's `store sync` seals from its spool `<state_dir>/obserwator/captures/`.
  Archiwista indexes them as any archive version, with their tier and publication; it never
  reads the spool.
- **The week.** ČHMÚ's weekly groundwater readings (`cz.chmu.groundwater_weekly`) keep each
  reading at its own date. A unit is a calendar week, Monday to Sunday, named by its
  Monday; a week belongs to the year of its Monday, so the last week of a year may end in
  the next one, and the range R never runs past the year of the last known day. A
  variable's `first` and `last` are the dates of readings; a gap runs from the Monday of
  its first week without a reading to the Sunday of its last (a label writes it in days).
- **The hour.** A sub-daily series (`pl.imgw.hydro_subdaily`, `cz.chmu.hydro_subdaily`;
  tier `operational`, each value with its own tier inside the series) counts UTC hours: a
  variable's `first` and `last` and a gap's ends are the starts of hours, UTC times
  `YYYY-MM-DDTHH:MM:SSZ` in the API; a known period (days) covers every hour of its days,
  so it ends at 23:00 UTC of its last day; a year has 8,760 or 8,784 units. A label writes
  a gap `2026.09.15 06:00–11:00 UTC`, the date of the last hour only when it is another
  day. As for every unit, a year is known only when all its units are, so the label of an
  hourly series whose months do not fill a year is „nieznane”, while its first and last
  values and its gaps are given.
- **A series of months joined.** Each month of an hourly series is a version of its own
  slot `series:<key>:<YYYY-MM>` (`series/versions/<slug>/<YYYY-MM>/<label>_<sha8>/`, with
  `month` in `series.json` and `request.month` in the sidecar, which gives the version's
  data year). Archiwista makes one series of the dataset from the current version of
  every month: its known periods are the union of the months'; a station's are its own
  periods in each month that has it (else that month's periods) and the periods of each
  month without it whose stations have no periods of their own — a country-wide source
  publishes every station there, so the station's hours in that month are known without a
  value (gaps), while a month of a per-station source that lacks the station leaves them
  unknown. A variable's `first` is the earliest of the months', `last` the latest, its
  gaps every known unit between them without a value, across the months' boundaries too,
  and its units with a value and accumulated sums the sums. The series' version
  (`series_version`) is its latest month's, the station's file that of the latest month
  that has it, and `months` lists the months (`YYYY-MM`). A new version of any month makes
  the scan read every month again (4.4).
- **Groundwater stations.** The station kind `groundwater`: ČHMÚ's observation bores and
  springs (`groundwater_kind` `bore` or `spring`) from the ČHMÚ catalog, whose positions
  come from `cz.chmu.groundwater_now` or `cz.chmu.groundwater_stations` (and a meteo
  station's from 3.2.0 also from `pl.imgw.meteo_details`, the station page of IMGW-PIB's
  hydrological service). Their series are `cz.chmu.groundwater_daily` (day) and
  `cz.chmu.groundwater_weekly` (week), calendar years, with the variables `H_asl` [m]
  („rzędna zwierciadła wody”), `spring_yield` [l/s] („wydajność źródła”) and `T`; without
  `year_type` they take the year type remembered for meteo data (6.7). The map draws them
  as a diamond (6.7). `cz.chmu.groundwater_recent` (operational) is stored as archive
  versions without a series, and the statistics `cz.chmu.groundwater_characteristic`
  (`time_unit` `statistics`, one file per object) are archive versions that never form a
  series slot.
- **No chart of hours or weeks.** The station card's chart and the comparison take series
  of days, months and half-year characteristics (annual) only: a series of weeks or hours
  is never offered, and asked by `dataset` it is `400` with reason `no_chart`
  (`details.unit` `hour` or `week`); its coverage is listed. Obserwator's interface draws
  the hourly chart.
- **A unit Archiwista does not know.** A series of any other `time_unit` (a later
  Obserwator's) is skipped: its versions stay listed, the coverage of its stations is not
  read, and the scan records it with one warning `series_skipped` (4.4).

## 5. Architecture

Status: accepted (stage 0, decided 2026-10-18): [A-ADR-004](DECISIONS.md#adr-004-python-server-with-fastapi), 006, 007, 008, 013, 015 and [A-ADR-028](DECISIONS.md#adr-028-ui-in-preact--htm-without-a-build-step) (Preact + htm interface without a build step, replaces [A-ADR-005](DECISIONS.md#adr-005-interface-as-a-spa-in-svelte-api-first)). Product requirements independent of technology are in [`docs/PRD.md`](PRD.md).

### 5.1 Overview

```mermaid
flowchart LR
  UI["Browser: Preact + htm application<br/>Map, Fan, Catalog, Summary,<br/>File card, Station card, Jobs, Assistant"]
  subgraph S["Archiwista Server (127.0.0.1)"]
    API["HTTP API /api/v1 + SSE"]
    SVC["Services layer"]
    IDX[("SQLite index<br/>(local)")]
    PRV["Previews<br/>rio-tiler + memory"]
    SUP["Background job supervisor"]
    AG["Assistant<br/>model provider adapter"]
    SRCI["Source interface"]
    AK["Kartograf adapter"]
    AI["Obserwator adapter"]
  end
  W["Worker processes<br/>(Kartograf API or Obserwator)"]
  MAG[("Kartograf directory<br/>local disk or SMB")]
  MIG[("Obserwator raw root and data root<br/>local disk or SMB")]
  PRJ[("Project directories<br/>archiwista-project.json, areas/, exports/, data/")]
  SRC["GUGiK, CUZK, CLMS, ISRIC"]
  SIM["IMGW-PIB<br/>danepubliczne.imgw.pl"]
  LLM["Model provider<br/>or local model"]
  UI <--> API
  API --> SVC
  SVC --> IDX
  SVC --> PRV
  SVC --> SUP
  SVC --> AG
  SVC --> SRCI
  SRCI --> AK
  SRCI --> AI
  AG --> LLM
  SUP --> W
  W --> MAG
  W --> MIG
  W --> PRJ
  W --> SRC
  W --> SIM
  AK -. "read (KA)" .-> MAG
  SVC -. "project file (read, write under its lock)" .-> PRJ
  AI -. "read (IMGW-10)" .-> MIG
  PRV -. read .-> MAG
  PRV -. "series (read_series)" .-> AI
```

Since v0.2, `PRV` is a service that supervises
`archiwista.previews.worker` processes: rio-tiler/GDAL/OGR/laspy do not read
data files in the server process. The cache and the `work/` directories are local,
`ObjectResolver` authorizes `ref` before the cache, and writing outside the Archiwista
directory is limited to the project folder (the project file with its area files and
exports, [A-ADR-049](decisions/0049-projects-in-archiwista.md); own-data snapshots, [A-ADR-027](DECISIONS.md#adr-027-own-data-in-the-project-directory-and-archiwista-snapshots)); the assistant and the merging jobs
in the diagram belong to later versions.

Architecture principles:

- **API first.** A single HTTP API (`/api/v1`, section 9) serves the
  browser, the assistant tools and user scripts. The interface has
  no path beside the API.
- **Producers in adapters.** Archiwista code imports Kartograf
  only in `src/archiwista/adapter/kartograf/`, and Obserwator only
  in `src/archiwista/adapter/obserwator/`; a test ensures that nowhere else (model:
  the CLI import test in Kartograf, ADR-037 Z1). The rest of Archiwista knows only the
  source interface (5.3). The adapter translates, it does not decide: no data
  rules, no choice of sheets, versions, transformations or value normalization.
- **Sources as plugins.** Kartograf is a required dependency, Obserwator
  optional (extra `archiwista[obserwator]`); adapters are registered through entry
  points (group `archiwista.sources`), and a missing producer package gives "źródło
  niedostępne" — hidden views, an API error and no assistant tools — not
  an application failure (5.8, [A-ADR-024](DECISIONS.md#adr-024-data-sources-as-plugins-kartograf-required-imgwtools-optional)).
- **Long-running and writing operations in worker processes.** The server does not
  perform downloads or heavy computation in its own process (COG building,
  merging, SHA-256 sums — these are background jobs, 5.6); the server keeps only
  lightweight tile rendering from ready files, in render processes it supervises (5.7). A GDAL crash or an interrupted
  job does not take down the interface.
- **The browser does not know the server's file system.** Files are referenced
  by identifiers from the index and served through the API — the same locally
  and in team mode. Paths to copy (e.g. to QGIS) are shown
  in the form appropriate for the client (path aliases, 4.6).
- **Every action has an executor.** Locally "lokalny użytkownik",
  in a team the logged-in person — the job history and the action log from v0.1
  record who ordered what.

### 5.2 Technology choice

Technology choices adopted in stage 0 (decided 2026-10-18; [A-ADR-004](DECISIONS.md#adr-004-python-server-with-fastapi), 006, 007, 008, 015, 028). The column "Odrzucone warianty" (Rejected options) documents the evaluation:

| Obszar | Wybór | Odrzucone warianty i powód |
|---|---|---|
| Server language | **Python 3.12+** | Node.js, Go, Rust: Kartograf is a Python library; from another language all that remains is calling the CLI and parsing text — exactly what Kartograf rejected in ADR-037 (option C) |
| HTTP framework | **FastAPI + Uvicorn + Pydantic 2** — typed models = OpenAPI schema for the interface, the assistant and scripts; the same choice as Hydrograf (its ADR-002) | Flask: no typed schemas and OpenAPI only with add-ons; Django: ORM and admin panel unnecessary, heavier; NiceGUI, Streamlit, Panel, Dash: interface tied to the Python process, Streamlit reruns the script on every interaction (unsuitable for long jobs and many views), no clean API for the assistant and the team |
| Index | **SQLite (WAL) on a local disk + R*Tree + FTS5** — in the standard `sqlite3` module, zero services | PostgreSQL/PostGIS: a server to install for one person; DuckDB with the spatial extension: extension downloaded from the network, one writer; SpatiaLite: an additional native library, and rectangular footprints are covered by R*Tree; in-memory-only index: a full scan at every start (minutes over SMB); SQLite on a share: excluded (SCOPE 3.3) |
| Background jobs | **Worker processes started by the job supervisor in the server**, a queue in the index, events as JSON Lines through a pipe | threads in the server process: a thread cannot be interrupted, a native library crash takes down the server; Celery/RQ + Redis: infrastructure beyond the needs of one person and a small team; asyncio: Kartograf is synchronous |
| Stream to the browser | **Server-Sent Events** (progress, messages, assistant reply) | WebSocket: bidirectionality unnecessary, harder proxies and tests; polling: delays and traffic |
| Interface | **Preact + htm, ES modules with no build step** ([A-ADR-028](DECISIONS.md#adr-028-ui-in-preact--htm-without-a-build-step)) — like the mockup; libraries (Preact, htm, MapLibre) bundled in the Python package, no CDN and no Node.js | Svelte 5 + TypeScript + Vite ([A-ADR-005](DECISIONS.md#adr-005-interface-as-a-spa-in-svelte-api-first), superseded): a second ecosystem (Node.js, build step) and a rewrite of the mockup; server templates + htmx: good for lists and forms, but the main screen is a map application with shared state (area, year layers, the Fan, panels, chat, progress), which in htmx falls apart into HTML fragments and manual JS; React, Vue: a build step and more dependencies at the same scale |
| Map | **MapLibre GL JS** — WebGL (tens of thousands of footprints and station points smoothly), vector styles and expressions (colour and pattern by coverage and state), XYZ and WMS sources (GUGiK, CUZK) in EPSG:3857. "Wachlarz" (the Fan) is not a map layer but an SVG component of the interface (5.4), so it does not require 3D (erratum to [A-ADR-006](DECISIONS.md#adr-006-map-in-maplibre-gl-js)) | Leaflet (Hydrograf's precedent, its ADR-003): canvas layer performance with tens of thousands of footprints; OpenLayers: arbitrary projections, but a heavier API (and the conversion for display is done by the server anyway); CesiumJS: a heavy globe engine; deck.gl: a possible addition later (point clouds), an unnecessary layer today |
| Charts | **Custom SVG components**: the timeline of years and coverage, the series chart and comparison of up to 5 series, with server-side aggregation to ≤ 2,000 points per series | chart libraries (e.g. uPlot, ECharts): after server aggregation, a few series of 2,000 points each are lightweight SVG; a dependency only when a measurement in v0.5 shows SVG is not enough |
| Raster previews | **rio-tiler** (a library on top of rasterio/GDAL, which Kartograf already installs): XYZ tiles on demand; a local COG for files without tiling; cache keyed by the version's `sha256` | TiTiler as a separate service: an additional process; GeoServer/MapServer: heavy servers and layer configuration; `gdal2tiles` up front: minutes and gigabytes per sheet |
| Vector previews | **pyogrio** (already in Kartograf's dependencies) → GeoJSON of the objects in view; MVT tiles later, when needed | GeoServer, Martin, pg_tileserv: require a server or PostGIS |
| Point clouds | **laspy + lazrs**: header and a 2D image from a sample; 3D after v1.0 | Potree: conversion to an octree (a separate C++ tool); COPC: conversion of the whole cloud — later |
| Assistant | **A thin custom provider adapter** (Anthropic Messages API, OpenAI-compatible API — also local models: Ollama, vLLM, llama.cpp) with tools = Archiwista API operations | LangChain, LlamaIndex: large dependencies and abstractions beyond need; an agent in the browser: API keys in the browser; only an external agent through MCP: requires a separate client (MCP as an additional entry to the same tools — after v1.0) |
| Packaging | **The Python package `archiwista`**, the command `archiwista`; Kartograf a required dependency, Obserwator the extra `archiwista[obserwator]` (plugins, [A-ADR-024](DECISIONS.md#adr-024-data-sources-as-plugins-kartograf-required-imgwtools-optional), 5.8); installation with `pip`, `pipx` or `uv tool`; a Docker image optionally for the team server | Electron/Tauri: the browser is enough, more to maintain; Docker as the only route: unnecessary for one person, mounting SMB in a container complicates installation |

### 5.3 Server modules

Split of the modules (`src/archiwista/assistant/` is planned, section 7):

| Module | Responsibility |
|---|---|
| `src/archiwista/app.py` | FastAPI application, route registration, static files of the interface |
| `src/archiwista/config.py` | configuration (TOML): stores (producer directories), path aliases, project directories, limits, base maps (the ids of Nogat's catalogue, which `basemaps.py` reads, with the deployment's copies and own base maps; [A-ADR-061](decisions/0061-nogat-shared-base-maps.md)), the download schedule (`[[schedule]]`, `[schedule_alert]`; [A-ADR-065](decisions/0065-download-schedule.md)), assistant provider; with `default_store.py`, the settings in effect: the default store and project directory derived from `nogat.toml` at each start, never written (5.5, [A-ADR-066](decisions/0066-default-store-and-projects-from-nogat-toml.md)) |
| `src/archiwista/security.py` | `Host` check, startup token, CSRF, CSP headers, `current_principal` (request identity); from v0.4 team mode: TLS and proxy rules, sign-in sessions (10.2) |
| `src/archiwista/state/` | state database (4.3): accounts, groups, memberships, roles, project visibility, the permission change log (from v0.4 the action log), from v0.4 passwords and preferences; migrations, export |
| `src/archiwista/auth/` | `Principal` (`id`, `kind`, `roles`, `groups`), `can(principal, action, resource)`, `visible_projects(principal)` — a single place for permission decisions for the API, CLI and index queries ([A-ADR-029](DECISIONS.md#adr-029-store-write-role-and-project-sharing)) |
| `src/archiwista/sources/` | source interface: adapter protocol, shared types (store entry, metadata, plan, job events), registry of adapters loaded from entry points (group `archiwista.sources`), source states, check of producer versions and schemas (5.8) |
| `src/archiwista/adapter/kartograf/` | the only place that imports Kartograf: KA-KH calls and type conversions |
| `src/archiwista/adapter/obserwator/` | the only place that imports Obserwator: IMGW-1..IMGW-13 and IMGW-21 calls (from v0.6 also IMGW-15..IMGW-19 — ČHMÚ stations) and type conversions |
| `src/archiwista/index/` | schema, scanner, queries, footprints, search, stations and series coverage |
| `src/archiwista/jobs/` | job supervisor, queue, worker process (`python -P -m archiwista.jobs.worker`), event protocol; the schedulers of scans and of the scheduled downloads, the alerts of scheduled runs, systemd's `OnCalendar` syntax ([A-ADR-065](decisions/0065-download-schedule.md)) |
| `src/archiwista/previews/` | tiles and previews of rasters, vectors, LAZ, ZIP; preview cache |
| `src/archiwista/projects/` | the project file `archiwista-project/1`: reading, validation, the lock and the atomic write, area files and the exports `exports/<name>/` with their ZIPs (4.7, 8.4, [A-ADR-049](decisions/0049-projects-in-archiwista.md)), the migration to 0.5.1's folder names (`migration.py`, 4.7.2, [A-ADR-062](decisions/0062-english-project-folders.md)); the QGIS set from v1.1 |
| `src/archiwista/assistant/` | provider adapters, tools, proposals, conversations, cost counters |
| `src/archiwista/services/` | the operations the API and the CLI share, e.g. the series chart data (aggregation for display, `series_chart.py`) |
| `src/archiwista/api/` | `/api/v1` routes (section 9) — thin, only calls to the service layer |
| `src/archiwista/web/` | interface: ES modules (Preact + htm) and bundled libraries, served statically — no build step ([A-ADR-028](DECISIONS.md#adr-028-ui-in-preact--htm-without-a-build-step)) |
| `src/archiwista/cli.py` | `archiwista serve`, `archiwista index build`, `archiwista doctor` (diagnostics: Kartograf, Obserwator, stores and producer directories, Archiwista's own folders and the copies of the state database, permissions, port), `archiwista token create` (one-time agent session token), `archiwista users`, `groups`, `share` (permission administration), `archiwista state export`, `state import` and `state backup`; read commands `status`, `sources`, `search`, `entry`, `version`, `projects`, `project` with `--json` using the API response schema (`archiwista/reader.py`; [`docs/AGENT_API.md`](AGENT_API.md)); the other commands (previews, own data, comparison, layers, producer commands, availability, jobs, projects and their jobs, stations, log) in `src/archiwista/commands/`, one module each; the text for a person of a data answer (`search`, `version`, `compare`, `stations list`, `timeline`, `show`, `series`, `compare` and `datasets`) ends with the answer's `attribution` and `terms_notice` under „Źródła danych i warunki korzystania:”, one line each, indented two spaces; `--json` gives the fields (9.1, [A-ADR-055](decisions/0055-provider-attribution.md)) |

Interface (`src/archiwista/web/`, [A-ADR-028](DECISIONS.md#adr-028-ui-in-preact--htm-without-a-build-step)): routes
with the whole state in the URL (area, product, filters, map view — the link
can be sent to a colleague), view components from section 6, compliance with the server's API
checked by the interface tests against a real `archiwista serve` (`tests/e2e`), interface texts in a single dictionary (`web/src/labels/`; Polish; other languages
possible later).

**Source interface** (`src/archiwista/sources/protocol.py`). Two adapters, one contract — the layers above do not know
which producer wrote the file:

| Operation | Purpose | Kartograf adapter | Obserwator adapter |
|---|---|---|---|
| `probe(root)` | recognition of the producer directory and contract version; a refusal has a `reason` and a `hint` | the marker `kartograf-store.json` and the segments of `list_segments` (KA-1; [A-ADR-031](decisions/0031-judge-the-store-marker-in-the-adapter.md)) | `store_info` of the raw root (`obserwator-store/1`; IMGW-10, IMGW-13); its data root (`obserwator-data/1`) is `incompatible` with the reason `wrong_root` ([A-ADR-056](decisions/0056-obserwator-raw-and-data-roots.md)) |
| `probe_data(root)` | optional (`DataRootAdapter`): as `probe`, for a producer's data root, the root of what it builds offline; Archiwista only reads it; a store root given there is `incompatible` with the reason `wrong_root`, and a data root of a producer without the capability is an `error` state ([A-ADR-056](decisions/0056-obserwator-raw-and-data-roots.md)) | — | `store_info` of the data root (`obserwator-data/1`); a raw root, or a store written before Obserwator's ADR-017 and not yet split, is `wrong_root` |
| `iter_entries(root, *, scope)` | scan: versions, current versions, problems (4.4) | `list_segments`, `list_partitions`, `iter_store` (KA-1; on a share of segment parts in parallel; current version from the link sidecar, without `link_target`) | `iter_store`, `current_version` (IMGW-10) |
| `read_meta(entry)` | metadata in a shared envelope: dataset, label and its source, dates, `sha256`, size, license, inputs (`source_files`) | `read_sidecar` (KA-2), `describe_segment` (KA-3) | `read_meta` (IMGW-10) — `obserwator-meta/1` (IMGW-3) |
| `footprint(entry)` | geometry on the map or no location with a reason (4.3, [A-ADR-022](DECISIONS.md#adr-022-data-without-location-catalog-instead-of-the-map)) | footprint `file_footprint` (KA-4; network only in the `footprints` job): a file of one TERYT unit or KU by its unit's boundary, source `unit`, else its envelope, marked `outline_pending` while its unit's boundary is not known ([A-ADR-064](decisions/0064-map-extent-and-unit-outlines.md)); without a source — `no_source` | country for archives and series; station points from the catalog or the reason for absence (IMGW-9) |
| `commands()`, `validate(…)`, `format(…)` | optional (`ActionAdapter`): forms and a command to copy | KB-1, KB-3, KB-4 | IMGW-11: `data_commands` and `command_schema` (Polish or English texts); the catalog is the one command that writes the raw root, `store sync` ([A-ADR-050](decisions/0050-obserwator-commands.md), [A-ADR-056](decisions/0056-obserwator-raw-and-data-roots.md): `series build` and `store catalog` build the data root offline and are Obserwator's own) |
| `check(command, options, *, root)` | "Okno planu" (Plan window) without downloading | `check_command` (KB-5) | `check_command` → `check_store`: `obserwator-plan/1` as the producer-neutral plan, each position named by its slot's directory in the raw root (IMGW-5, [A-ADR-050](decisions/0050-obserwator-commands.md)) |
| `run(command, options, *, root, plan, upgrade, on_progress, on_notice)` | action — only in the worker process (5.6); an interrupt (`KeyboardInterrupt`) goes through it | `run_command` (KB-5) | `run_command` → `sync_store` into the raw root (a kept plan as its plan file; IMGW-5, IMGW-11); an interrupt goes through and leaves whole versions only; without a plan it always takes the source's newer versions ([A-ADR-050](decisions/0050-obserwator-commands.md)) |
| `with_area(call, *, area_file, geometry, countries)` | optional (`AreaCommandAdapter`): a call of the catalog with an area of Archiwista in place of the options that choose its own (`AreaCommand`: the call, `way` `geometry` or `bbox`, the `replaced` options), offline, no disk access; a command that takes no area is `unsupported` / `no_area_option` ([A-ADR-049](decisions/0049-projects-in-archiwista.md) erratum 5) | the schema's `one_of` group `area` replaced by `geometry` (the area's GeoJSON), else by `bbox` with `bbox_crs`; the area's `country` when the call gives none (`command_schema`, `pinned_transform`) | every command refused with `no_area_option`: IMGW-PIB's archives are files of the whole country ([A-ADR-050](decisions/0050-obserwator-commands.md)) |
| `command_for_version(version, *, root)` | optional (`VersionCommandAdapter`): the call that selects a stored version, from its metadata, offline; the producer's coded refusal is `unsupported` / `command_not_rebuildable` (4.7, [A-ADR-049](decisions/0049-projects-in-archiwista.md)) | `command_for_file(sidecar)` (KB-6) | `command_for_version(version, root=…)` (IMGW-21) for a version of the raw root; a version of the data root (a series, a station catalog, analyses) is refused as `unsupported` / `command_not_rebuildable` with the text `source.obserwator_data_version`, which names the Obserwator command that builds it ([A-ADR-056](decisions/0056-obserwator-raw-and-data-roots.md)) |
| `current_call(call)` | optional (`RenamedCallAdapter`): a call kept in a project file, a schedule or a job by an earlier version, under the names of commands and options the installed producer has now; the values stay, offline, by the adapter's own table, which keeps a name after the producer forgot it (`adapter/former_names.py`, [A-ADR-075](decisions/0075-the-command-line-follows-nogats-convention.md) erratum 2) | the table and the options of `command_schema` | the table; a name it lacks by `parse_command` of a line with the old option |
| `export_folder(product, dataset_key)` | optional (`ExportFolderAdapter`): the category folder of a version in a project's export (`NMT`, `BDOT`, `ORTO`…), a table in the adapter; without it the upper-cased product id (8.4, [A-ADR-049](decisions/0049-projects-in-archiwista.md) erratum 1) | a table of Kartograf's products in the adapter | the provider of the dataset key's prefix: `IMGW` (PMAXTP too), `CHMU`, `SMHI`, `SYKE`, `FMI`, `CMEMS`, …; none for a key of no provider |
| `product_name(product)` | optional (`ProductNameAdapter`): the name of a product for people in the language of the call, offline; without it, or `None`, the product is named after its biggest segment (6.3) | every product, from the one table of names in both languages (`messages/product.py`): „Numeryczny model terenu” (`nmt`), „Ortofotomapa” (`orto`), … | the same table: „Stacje hydrologiczne” (`hydro`), „Stacje hydrogeologiczne” (`groundwater`), … |
| `data_origin(path, segment)` | optional (`DataOriginAdapter`): whose data a version holds and in what form (`DataOrigin`, a key of the producer's `ProviderCatalog.origins`), offline, no disk access; Archiwista takes the lines of the providers' terms by it (4.8.5); without it, or `None`, a version carries its sidecar's attribution alone ([A-ADR-055](decisions/0055-provider-attribution.md)) | — | by tree and the dataset's origins in Obserwator's registry (`dataset_origins`), `<origins>_<form>`: `archives/` → `…_file` (`imgw_file`, `smhi_file`); `series/` and `analyses/` → `…_processed` (`imgw_processed`, `imgw+imgw_hydro_processed`, `camels_pl+e_obs_processed`); `stations/` → the provider's `…_stations` (`imgw_stations` with hydro.imgw.pl's positions); `pmaxtp/` → `pmaxtp_processed` |
| `provider_catalog()` | optional (`ProviderCatalogAdapter`): the producer's station providers, their names for people, the names of the stations' variables in both languages and the lines of each origin of their data with the order of every line (`ProviderCatalog`), offline; the registry hands it to `archiwista.providers` as it loads the plugin ([A-ADR-055](decisions/0055-provider-attribution.md) erratum 6) | — | every provider of `providers()` by its `short_name`, every variable of `list_variables()` by its `label`, the lines of `attribution(…)` of `provider_origin` and `dataset_origins`, the order of `attribution` over every origin and the borders |
| `default_root()` | optional: the directory the producer uses when a call names no store, with the layer of the settings that gave it, whether it exists and whether it holds the marker; when it exists with its marker it is a directory of the default store `nogat` (5.5; [A-ADR-066](decisions/0066-default-store-and-projects-from-nogat-toml.md), which reverses [A-ADR-033](decisions/0033-offer-the-default-root-in-the-wizard.md) decision 2), and `archiwista doctor` prints it; a call still names its store's root and never relies on the producer's default | `store_root()` | `store_root(kind="raw")` of `obserwator` (`OBSERWATOR_RAW_ROOT`, `[obserwator] raw_root` of `nogat.toml`, else `<data_dir>/obserwator-raw`) |
| `default_data_root()` | optional (`DataRootAdapter`): as `default_root()`, the producer's default data root and whether it holds the data marker; the data root of the default store when it exists with that marker ([A-ADR-056](decisions/0056-obserwator-raw-and-data-roots.md), [A-ADR-066](decisions/0066-default-store-and-projects-from-nogat-toml.md)) | — | `store_root(kind="data")` (`OBSERWATOR_ROOT`, `[obserwator] root` of `nogat.toml`, else `<data_dir>/obserwator`) |

The Obserwator adapter also has the "stations and series" capabilities, which the Kartograf
adapter does not implement: `StationCatalogAdapter` (`station_catalog(slot_key)`,
`read_stations(root, version)`: the stations of a provider's catalog version, IMGW-9),
`SeriesIndexAdapter` (`series_dataset(slot_key)`, `read_series_index(root, version)`:
the `series.json` listing with the coverage, IMGW-8) and `SeriesValuesAdapter`
(`read_values(root, version, *, station, variables, start, end)`: a station's values
from `read_series`, IMGW-10, the chart, with the occurrences of a half-year extreme;
`characteristics_dataset(dataset)` and `extremes_of(dataset, variable)`: the half-year
characteristics with the extremes of a variable, and `statistics_of(dataset)`: the
variables whose monthly or half-year minimum, mean and maximum a dataset holds, [A-ADR-051](decisions/0051-monthly-and-annual-charts.md);
all from the registry), and from v1.1 `export_series(…)` (IMGW-12). Adapters are registered as plugins (5.8): from v0.1 the interface has
the Kartograf adapter and a plugin mechanism with a stub of a second adapter, and a test
ensures that the layers above do not depend on Kartograf (sections 11 and 13).

### 5.4 Map, basemaps and tiles

- Display in EPSG:3857; footprints in WGS84 from the index; data in their
  own coordinate systems is converted for display only (Kartograf's pinned
  transformation, KA-6).
- **Where the map opens** ([A-ADR-064](decisions/0064-map-extent-and-unit-outlines.md)). Without a position in the address, an area or a version
  previewed, the map frames everything its filters match: the union of the `extent` of
  `GET /map/footprints` and of `GET /map/stations` (9.2; asked for the whole world with
  `limit=1` and `grid_columns=1`, so no outline crosses the network) with the project's own
  files, widened to at least 0.003°. An index before its first scan shows PL + CZ
  (12.0–24.2° E, 48.5–55.0° N) and is framed once the scan ends. The button „Pokaż cały
  zasięg danych”, right above the zoom buttons, frames the same at any time (PL + CZ when
  nothing matches). Which position of the address the map keeps: 6.1, "State in the URL".
- **Unit outlines** ([A-ADR-064](decisions/0064-map-extent-and-unit-outlines.md)). A file of one TERYT unit or KU is drawn by its unit's
  boundary (4.3), by the copy simplified within 0.0005° (about 50 m) that the index keeps for
  an outline of more than 200 positions (`version_shapes.display`): a county's has a median
  of 9.5 kB, all 380 counties of PRG 3.8 MB. The area filter, the local coverage and the file
  card use the outline itself (within 10 m of the boundary).
- Base maps ([A-ADR-061](decisions/0061-nogat-shared-base-maps.md); Nogat DEV-15.15, ECO-089; earlier [A-ADR-016](DECISIONS.md#adr-016-date-format-in-the-interface-and-the-map-basemap) and its errata): the map
  offers the entries of Nogat's shared catalogue that the setting `basemaps` allows (5.5), in
  the catalogue's order, then the deployment's own base maps (`basemap_extra`), and "bez
  podkładu" (no base map) last; offline mode offers none. The catalogue is
  `web/nogat/nogat-basemaps.json` ([A-ADR-069](decisions/0069-the-gui-components-and-the-pages-own-routes.md)): "OpenFreeMap szary"
  (OpenFreeMap gray, `openfreemap`, the default) — OpenFreeMap's vector tiles (TileJSON
  `https://tiles.openfreemap.org/planet`, OpenMapTiles schema from OpenStreetMap data, no key
  and no `Referer` header) in the kit's light gray style: land use, water, boundaries, roads
  and the names of places and waters in the order `name:pl`, `name:latin`, `name` — Polish
  names in Poland and Polish exonyms abroad (Praga, Drezno, Lwów), no German names of Polish
  cities — in the glyphs bundled in the package (Noto Sans: Latin with extensions, Cyrillic,
  punctuation), with no external sprites or fonts; MapLibre draws a character outside the
  glyphs locally (this is not a map failure); "OSM GUGiK szary (tylko Polska)" (OSM GUGiK
  gray, Poland only, `gugik-osm`) — GUGiK's raster OSM BaseMap in shades of gray, with Polish
  names, **only within Poland** (the box 13.8–24.4° E, 48.8–55.0° N); "Ortofotomapa GUGiK"
  (GUGiK orthophoto, `gugik-ortho`) — GUGiK's WMTS orthophoto in the same box. GUGiK's
  services are often unstable, so neither of its two is ever the default. A deployment's own
  base map (5.5) is `xyz` (a template with `{z}`, `{x}` and `{y}`), `wms` (GetMap tiles of
  256 px in EPSG:3857) or `vector` (a TileJSON of the OpenMapTiles schema, drawn in the kit's
  grey style). The browser asks each base map's server directly,
  never through Archiwista. OpenStreetMap's own tiles (tile.openstreetmap.org) are no use as
  an own base map: without the `Referer` header, which Archiwista does not send
  (`Referrer-Policy: no-referrer`), they answer an "Access blocked" image, and their tile
  usage policy does not suit team work. "Tryb offline" (Offline mode) in the settings
  disables all external browser requests (section 15, P6).
- The map's corners (Nogat DEV-15.19; [A-ADR-054](decisions/0054-nogat-gui-kit.md) erratum 13): top right the kit's
  button "Podkład mapy" (Base map), bottom left the kit's legend `<nogat-map-legend>`, bottom
  right the zoom buttons, "Pokaż cały zasięg danych", the scale and the credit, top left the
  year buttons. The legend is one card "Legenda" whose fold the browser keeps
  (`archiwista/map-legend`; up to 860 px it opens folded), with the map's parts, each under
  its subheading: the previews on the map ("Podgląd pliku", "Warstwa …"), "Dane własne",
  "Pliki w magazynie" (the outlines, a year layer's or the grid's cells), "Stacje" (shapes,
  coverage fills, clusters), "Obszar", "Siatka godeł" and, in offline mode, the note "Tryb
  offline: bez podkładu i bez zapytań poza Archiwistę.". Up to 860 px the folded legend stands
  above the credit shown open at the map's first view (Nogat issue #6).
- The switcher and the drawing ([A-ADR-061](decisions/0061-nogat-shared-base-maps.md) erratum 2): the dialog of "Podkład
  mapy", beside the button and a sheet from the bottom up to 860 px, holds the kit's
  `<nogat-basemaps>`, a radio group "Podkład kartograficzny" (Base map); Esc, a click outside
  and a choice close it. Without an entry, offline included, there is no button. The map opens on the choice
  while it is offered, else on the first allowed entry the catalogue marks as a default
  ("OpenFreeMap szary"), else on "bez podkładu"; an own base map is never a default. Outside
  team mode the browser keeps the choice (`localStorage` `nogat-basemap`, no server, no
  cookie); in team mode the account's preference `basemap` does (9.2), which a choice saves
  ("Nie udało się zapamiętać wyboru podkładu." when that fails). The kit's `maplibreBasemap`
  draws the entry under the first data layer, in place of the one before, and keeps the
  view; a vector entry asks its TileJSON first and is refused before any tile is asked when a
  tile address leaves the entry's origin, the only one the CSP names for it (10.1). Each base
  map carries its credit in MapLibre's attribution control at the bottom right, at 12 px, never
  in the strip of the providers' lines (Nogat DEV-20.9): "OpenFreeMap © OpenMapTiles, dane ©
  autorzy OpenStreetMap", "© autorzy OpenStreetMap, GUGiK" and "Ortofotomapa © GUGiK", linked,
  or an own base map's `attribution`; up to 860 px it shows when the map opens and folds
  behind "i" ("Pokaż lub ukryj źródło podkładu") at the first drag. A base map whose TileJSON
  or first tiles fail leaves the map, which shows its data on the background: the switcher
  marks it "Podkład nie odpowiada", the map says "Podkład nie odpowiada — sprawdź połączenie
  albo wybierz inny podkład przyciskiem „Podkład mapy”.", and nothing switches by itself;
  choosing it again asks for it again. The comparison has the same corners on its stage, over
  both maps: one button, whose choice draws the base map under both sides and is kept as the
  map view's is, and one legend of both sides' previews; each map keeps its zoom, scale and
  credit.
- Data layers: footprints (color by state and coverage), raster previews
  (tiles `/api/…/tiles/{z}/{x}/{y}.png`, [A-ADR-070](decisions/0070-map-tiles-of-the-previews.md)), vector objects (GeoJSON).
- IMGW station layer: points from the index (`station_points`), shape by
  station kind, coverage state by colour and fill (4.8.4), neutral clusters with
  their count at low zoom (6.7, M11). Stations without a location are not on the map — the counter
  leads to the "Katalog" (Catalog) (4.3, 6.8). The station layer is not present
  in the "Wachlarz" (the Fan) (it is not a layer of years).
- Sheet grid (PL-1992, PL-2000) as an overlay for selecting sheets:
  the server computes it for the view with Kartograf's `find_sheet_outlines`
  (a PL-2000 sheet in the zone of the powiats it lies over, Kartograf ADR-055).
- The "Wachlarz" (the Fan) (6.5 c; [A-ADR-018](DECISIONS.md#adr-018-interface-patterns-after-the-mockup-chat-stack-previews), erratum 1) is not a map layer but a
  SVG component of the interface: the result's year layers (campaigns, releases) as
  thumbnails of the area arranged on an arc like a stack of files in the macOS dock —
  newest year on top, each thumbnail fully in its own place on the
  arc (none covers another), the selected one enlarged in the arc, and on a
  wide screen also a large preview beside it. A thumbnail is the footprint of the area
  and sheets in the area's coordinate system (PL: EPSG:2180, from index footprints via
  KA-6) in coverage colors (6.4: full, campaigns of the year, hatching of
  incomplete ones), and sheets in the store — with a light preview of the data (5.7)
  and a "pobrane" (downloaded) outline. Next to the thumbnail is a caption: year, coverage label,
  store badge, variant. Hovering highlights the year, clicking
  selects it in the panel and on the map; a job result (e.g. a mosaic) is an
  additional thumbnail at the top. Requirement A-ADR-018: the selected year is
  always fully visible.

### 5.5 Configuration and startup

`archiwista serve` starts the server on `127.0.0.1` (port from the configuration),
opens the browser with a one-time token in the address (section 10.1)
and prints the address on a terminal (not when standard output is a service's journal);
in team mode (10.2) it listens on the address of `--host`, issues no token and prints the
configured `origin` on a terminal. It keeps Nogat's logs (DEV-12.4 to DEV-12.9, [A-ADR-057](decisions/0057-nogat-server-logs.md))
in `<state_dir>/archiwista/logs/`: access, application and lifecycle records, deleted
after 14 days; standard error gets only the lifecycle records and errors reduced to their
type, whatever the level of the command line's log. It refuses to start, before it creates
anything, when its SQLite files would lie on an SMB share (4.3), and it writes the daily copy
of the state database (4.3). Every
command but `archiwista doctor` first moves what Archiwista 0.8 kept in the data folder
(`index.sqlite`, `jobs/`, `work/`, `previews/`, `cache/`) to the state folder and the caches
([A-ADR-067](decisions/0067-local-state-under-state-dir.md) decision 3): a rename, or across file systems a checked copy; it refuses
(`conflict`, reason `local_state_in_use`) while an Archiwista process still uses them, and
(`io_error`, reason `no_space`) when the target lacks room for the copy and 10 % more, nothing
moved either way. On first run the wizard shows the
default store and the project directory that `nogat.toml` gives (below), read-only, each
directory with where it was found; when they exist it asks for no first store, and it
offers further stores and project directories by hand ([A-ADR-066](decisions/0066-default-store-and-projects-from-nogat-toml.md) decision 5). A store
entered by hand — Kartograf's store root (the directory with `kartograf-store.json`) and/or
(only when the Obserwator source is available, 5.8) Obserwator's raw root (the directory
with `obserwator-store.json`, into which `store sync` downloads) and its data root (the
directory with `obserwator-data.json`, which Obserwator builds offline and Archiwista only
reads; [A-ADR-019](DECISIONS.md#adr-019-two-store-producers-kartograf-and-imgwtools), [A-ADR-056](decisions/0056-obserwator-raw-and-data-roots.md)), at least one of them — and a project directory entered by
hand are checked as before: the wizard checks the versions and schemas of the producers (5.8; ranges compatible with the requirements from section 12), probes each
directory by its kind (a root of the other kind is refused with the reason `wrong_root`) and checks that
no producer directory lies inside another one or inside a store of any Nogat tool, or
holds one (the marker `kartograf-store.json`, `obserwator-store.json`, `obserwator-data.json`
or `koga-store.json` in a parent directory or up to two levels below; the full search of
the tree is done by the producer's writer), and it creates the index.
The wizard no longer offers a producer's default root under an empty field („Użyj tego
katalogu”, [A-ADR-033](decisions/0033-offer-the-default-root-in-the-wizard.md)): that root is a directory of the default store.
`archiwista doctor` prints diagnostics in the language of `--lang`, else of `lang` of `nogat.toml`, Polish by default (versions and state of source
plugins, compatibility of producer schemas, availability of
stores and producer directories by settings field, version of the `obserwator-store/1`
and `obserwator-data/1` contracts, the producers' default store and data roots with the
source of each, the default store or why there is none, the project directory of
`nogat.toml` with the key that gave it, the data folder, the state folder, the caches and
the folder of the copies of the state database each with its setting, a folder of SQLite
files on an SMB share (an error), files still waiting in the data folder for the move (a
note), a daily copy that stopped, a folder of copies that cannot be written and a state folder
with less free space than the index (warnings; [A-ADR-067](decisions/0067-local-state-under-state-dir.md)),
permissions, port, and the folder names of each project of the project directories:
old, new or, as a warning, mixed, 4.7.2). A store entry
in the configuration (`config.toml`):

```toml
[[stores]]
id = "zespol"                          # short name in the API and interface
name = "Zespół"
kartograf = "/mnt/nas/kartograf"            # Kartograf store root (kartograf-store.json)
obserwator = "/mnt/nas/obserwator-raw"      # Obserwator's raw root (obserwator-store/1), where store sync downloads
obserwator_data = "/mnt/nas/obserwator"     # Obserwator's data root (obserwator-data/1): series, station catalogs, analyses
path_aliases = { "/mnt/nas/" = 'Z:\' }  # the same share on another computer (4.6)
```

An entry has at least one of the directories `kartograf`, `obserwator` and
`obserwator_data` (none is a settings error); an entry with `kartograf` alone, as in the
versions before the Obserwator source, works unchanged. The field `obserwator` has kept
its meaning since the Obserwator source: the directory of `obserwator-store.json`, which
Obserwator's ADR-017 calls the raw root; `obserwator_data` was added with it ([A-ADR-056](decisions/0056-obserwator-raw-and-data-roots.md)).
One producer, `obserwator`, owns both directories: a scan reads them in one pass, and
every indexed path lies in the root of its first part (`series/`, `stations/`,
`analyses/`, `catchments/` and `profiles/` in the data root, the rest in the raw root), so
the paths are those of the combined store written before ADR-017 and project pins keep
matching. A slot that one directory lists in a tree the rule places in the other, such as
a tree a later Obserwator adds to its data root, is left out of the index with the scan's
warning `unknown_tree`, never a failure ([A-ADR-063](decisions/0063-obserwator-catchments-and-profiles.md)). Such a combined
store entered as `obserwator` is read as a raw root (its `series/` and `stations/` are
`unknown_entry` problems) and entered as `obserwator_data` is refused (`wrong_root`); it is
split once as Obserwator's `docs/USAGE.md` "Splitting a store" says. A store with only
`obserwator_data` is read; `store sync` of it is refused (`store_without_producer`).
Saving the settings does not decide on the availability of
a source: a new or moved `obserwator` or `obserwator_data` directory requires the source
`obserwator` in the state `available`, and an entry saved earlier stays even when the
Obserwator package has disappeared (5.8).

**The default store and the project directory of `nogat.toml`** ([A-ADR-066](decisions/0066-default-store-and-projects-from-nogat-toml.md), Nogat
DEV-18.7: every store and project of a deployment under one `[nogat] data_dir`). Without
`[[stores]]` in `config.toml` the settings in effect hold one store, `nogat` („Magazyn
domyślny”), made of each producer's default root as the producer itself resolves it
(DEV-18.1; `default_root`, `default_data_root`, 5.3): Kartograf's store root
(`KARTOGRAF_ROOT`, `[kartograf] root` of `nogat.toml`, else `<data_dir>/kartograf`),
Obserwator's raw root (`OBSERWATOR_RAW_ROOT`, `[obserwator] raw_root`, else
`<data_dir>/obserwator-raw`) and its data root (`OBSERWATOR_ROOT`, `[obserwator] root`, else
`<data_dir>/obserwator`). A root joins the store only when it exists and holds its
producer's marker; with none there is no default store (a computer that never ran a
producer, a share not mounted). It is the first of the stores, named `nogat` like any
store by jobs, scans, commands and the download schedule, and a project file that names
its directory by an absolute path still matches it. `<data_dir>/projects`, with
`data_dir` as Archiwista reads it from `nogat.toml` (`[archiwista]` before `[nogat]`), is
the first project directory when it exists and `project_dirs` does not name it; without
`data_dir` there is none. Both are derived each time the server or a command starts and
never written to `config.toml`: the file refuses a `derived` key, a save leaves them out,
`PUT /settings` keeps them in effect whether its body gives them back or not, a store of the
file with the id `nogat` beside the default store is refused (`stores[i].id`), and `GET
/settings` names them in the read-only `derived` (9.2). A root that appears later, or a
share mounted after the start, joins at the next start. A `[[stores]]` written by hand
keeps working as before and takes no default store (the default roots are not even read)
unless the file says `default_store = true`; `default_store = false` turns it off.
Archiwista writes `default_store = true` itself when a person adds a store beside the
default one, so the next start keeps both. A host of DEV-18.7 needs no path in
`config.toml`: moving the storage is one line of `nogat.toml` and a restart.

```toml
# nogat.toml
[nogat]
data_dir = "/srv/nogat"   # stores kartograf/, obserwator-raw/, obserwator/ and projects/
```

The base maps (5.4, [A-ADR-061](decisions/0061-nogat-shared-base-maps.md)) are three settings of the same file. Nogat's DEV-18.1 names
them among its shared keys; Archiwista reads them from its own `config.toml` only, not from
`nogat.toml` or the environment ([A-ADR-053](decisions/0053-nogat-toml.md)). `basemaps` lists the ids of the catalogue's
entries the map offers, kept in the catalogue's order with duplicates dropped; every entry
when the key is missing, `[]` none; an unknown id is a settings problem, so the server does
not start. `basemap_mirrors` names a deployment's copy of an entry (its id → the http(s)
address of the copy: a TileJSON for a vector entry, a tile template with `{z}`, `{x}` and
`{y}` or a WMS with `{bbox-epsg-3857}` for a raster one), drawn as the entry, with its label,
style and credit, its origin in the CSP in the provider's place; a copy of an entry not
allowed is accepted and unused. `basemap_extra` holds the deployment's own base maps, offered
after the catalogue's: `id` (the form of a store's id, unique, never a catalogue id or
`none`), `name`, `kind` (`xyz`, `wms`, `vector`), `url` (http or https with a host),
`attribution` (the credit, required) and `grayscale`:

```toml
basemaps = ["openfreemap", "gugik-osm", "gugik-ortho"]   # the default: every entry; [] none
basemap_mirrors = { openfreemap = "https://kafle.example.org/planet" }   # a copy in its provider's place

[[basemap_extra]]                       # a base map of the deployment's own
id = "gmina"
name = "Mapa gminy"
kind = "xyz"                            # xyz, wms, or vector: a TileJSON of the OpenMapTiles schema
url = "https://kafle.example.org/gmina/{z}/{x}/{y}.png"
attribution = "© Gmina Przykładowa"
grayscale = false
```

A file Archiwista saved names every setting, so it pins the ids it allows: an entry a later
catalogue adds is offered once an administrator ticks it ("Ustawienia", step "Tryb pracy").
A `basemaps` of tables, the form before 0.5.0, is translated when the file is read: exactly
the two earlier built-in base maps become every entry; otherwise a table with a catalogue
entry's kind and address becomes its id, and every other table an own base map, its `id`
made from its name and its `attribution` its name when it had none ([A-ADR-061](decisions/0061-nogat-shared-base-maps.md) decision 13).
`archiwista doctor` warns (`setting_translated`) until the next save writes the new form; a
list that mixes tables and ids is not translated and is a settings problem.

Team mode (from v0.4, 10.2, [A-ADR-046](decisions/0046-team-sign-in-sessions-and-tls.md)) is the table `[team]` of the same file. The server
reads it when it starts; the API neither shows nor changes it, so it is edited in the file
while the server is stopped, and `archiwista doctor` checks it (the address, the certificate
and key loaded as a pair, the key not readable by other accounts, an administrator who can
sign in). Two settings of the team are ordinary ones that an administrator changes in
"Ustawienia": `network_jobs_per_person` (2) and `action_log_retention_days` (365).

```toml
[team]
enabled = true
origin = "https://archiwista.example.org"     # the address people open (https, host, port)
tls_cert = "/etc/archiwista/tls/fullchain.pem"  # TLS in the server: both files or neither
tls_key = "/etc/archiwista/tls/privkey.pem"
trusted_proxies = ["127.0.0.1"]                 # a reverse proxy with TLS; addresses or small networks
proxy_user_header = "X-Remote-User"             # optional: the proxy names the person
proxy_autocreate = false                        # create a missing account on its first visit
```

The demo mode ([A-ADR-073](decisions/0073-the-demo-mode.md)) is the table `[demo]` of the same file, read when the server
starts and neither shown nor changed by the API: `enabled`, `project` (the project's key) and
`set` (the name of its closed set) and `notice` (the absolute path of the text file every visit
opens with, [A-ADR-074](decisions/0074-the-notice-of-the-demo.md)), all required with `enabled = true`.

```toml
[demo]
enabled = true
project = "raba"
set = "2026-1"
notice = "/srv/demo/notice.md"
```

### 5.6 Background jobs

| Kind | What it calls | Network | What it writes |
|---|---|---|---|
| `scan` | `list_segments`, `iter_store` (KA-1); the project files `archiwista-project.json` of the project directories (Archiwista's own reader, 4.7); Obserwator: `iter_store` (IMGW-10) of its raw root and of its data root in one pass, each probed by its kind ([A-ADR-056](decisions/0056-obserwator-raw-and-data-roots.md)) | no | index |
| `footprints` | `file_footprint(network=True)` (KA-4) for versions without a footprint and for those whose footprint waits for its unit's boundary (`outline_pending`, [A-ADR-064](decisions/0064-map-extent-and-unit-outlines.md)), with the local memory of unit extents (`unit_extents.sqlite`); refused in offline mode | yes | index, the memory of unit extents |
| `link_check` | `link_target` (KA-5) for a single slot, on demand from the "Karta pliku" (File card) | no | index (a problem on mismatch) |
| `own_scan` | the data folders of every project, or of one (Archiwista's own reader in the sandbox, [A-ADR-027](DECISIONS.md#adr-027-own-data-in-the-project-directory-and-archiwista-snapshots)) | no | index |
| `snapshot` | a snapshot of an own-data file in its folder's `.versions/` (`.wersje/` in a project not yet migrated; [A-ADR-027](DECISIONS.md#adr-027-own-data-in-the-project-directory-and-archiwista-snapshots), [A-ADR-062](decisions/0062-english-project-folders.md)) | no | the project's data folder, index |
| `availability` | `check_availability` (heights: NMT, NMPT, LAZ), for the other products of the KD extension; Obserwator has no availability report (the freshness of IMGW archives is the `check` job's plan) | yes | report in the index |
| `check` | `check_command` (KB-5) → `check_data`, `check_landcover`, `check_soil`, `check_hsg`, `check_collection` → `kartograf-plan/1` plan; Obserwator: `check_store` (IMGW-5) → the archive freshness plan of the raw root | yes | index (the plan of each call, with the job) |
| `download` | `run_command` (KB-5) → `download_data`, `download_landcover`, `download_soil`, `calculate_hsg`, `download_collection` with `update` and `plan`; Obserwator: `sync_store` (IMGW-5) | yes | store (through the producer) |
| `series` | withdrawn ([A-ADR-056](decisions/0056-obserwator-raw-and-data-roots.md)): Obserwator builds a dataset's series (`build_series`, IMGW-7) offline in its data root, and Archiwista reads them | — | — |
| `project_verify`, `project_check`, `project_repin`, `project_restore`, `project_export` | over the groups of a project ([A-ADR-049](decisions/0049-projects-in-archiwista.md)): `project_verify` hashes the pinned files itself; `project_check` runs the producer's `check_command` (KB-5) of each group's calls, or of the command of each version pinned locally (`command_for_version`, KB-6, IMGW-21); `project_repin` runs one group's calls with `run_command` in the update mode; `project_restore` runs them in the default mode; `project_export` writes an export (8.4), which a large set needs as a job; started by `POST /projects/{id}/jobs` | yes; `project_verify` and `project_export` no | `project_repin`: store (through the producer) and the project file (its pins); `project_restore`: store (through the producer); `project_export`: the project's `exports/`; a check and a verification nothing |
| `compose` | Kartograf's merge functions (KE, KF, KG) | usually no | store (through Kartograf) |
| `export` | the QGIS set of a project (from v1.1; the exports of copies are written at once, without a job, 8.4), series to CSV through `export_series` (IMGW-12) | no | `exports/<name>/` in the project |
| `preview` | local COG or preview of a large file | no | preview cache |
| `preview_warm` | render processes of its own at the lowest priority: the thumbnail of the preview pane and the map's tiles at the file's smallest zoom of current versions (with a project: its pinned current versions and its own data), within the room the cache has without evicting previews used in the last week; never a local COG ([ADR-041](decisions/0041-preview-warm-up.md)) | no | preview cache |

- **Life cycle:** "w kolejce" (queued) → "trwa" (running) → "zakończone" (succeeded) / "zakończone częściowo" (partial: some units or calls failed, the summary names them) / "błąd" (error) /
  "anulowane" (cancelled) / "przerwane" (interrupted) (server stopped midway); in the API
  `queued`, `running`, `succeeded`, `partial`, `failed`, `cancelled`, `interrupted`.
  Each job records its executor (`actor`: `local` locally, the
  account in a team). An assistant's proposal is not a job until a human
  approves it.
- **Concurrency (default):** 2 network jobs at a time, of them at most
  `network_jobs_per_person` (2) of one person, a free place going to the oldest waiting job
  of the person with the fewest running ones (v0.4, 10.2); 1 job per
  project ([A-ADR-049](decisions/0049-projects-in-archiwista.md)), worker processes up to half of the processors (at least two; the rest wait in the queue),
  1 index-writing job per store (`scan`, `footprints`; the next one
  gets `409 conflict`). Overlapping jobs (the same segment and the same
  units) are marked with a warning — Kartograf will still write the version
  once (exclusive write), but the second person would waste time. From v0.4 a planned
  download leaves out the positions another active download of the store has claimed
  (`taken`, "2 pozycje pobiera <osoba> (zadanie <id>)"), and a download without a plan of the same call as a
  running one waits for it (10.2, [A-ADR-047](decisions/0047-team-shared-work.md)).
- **Worker process → job supervisor protocol:** JSON Lines on standard
  output: `progress` (`current`, `total` and the counts of the job's kind; a download adds
  the producer event's unit, status and message; from KC-2 also phase and bytes), `notice`
  (level, code, message), `result` (the job's summary as JSON), `partial` (the summary of a
  job that did part of its work), `error` (a registry `code`, `detail`, the exception class,
  `hint` and `details`, as an error of a request is described). The job supervisor stores the events in the index
  and passes them on through SSE.
- **Cancellation:** eventually cooperative — a `cancel` parameter in
  Kartograf's functions (KC-1): Kartograf finishes the current unit and returns a partial
  report. Until KC-1: an interrupt signal (SIGINT; on Windows
  CTRL_BREAK_EVENT to the process group), which in the worker process is
  `KeyboardInterrupt` — like Ctrl-C in Kartograf's CLI: versions are created
  atomically from `versions/.incoming/`, so no half-written version remains. After 30 s
  without finishing, the process is killed; only if that hits the milliseconds of a write of
  the project file (a re-pin, or the pin at the end of a download, [A-ADR-049](decisions/0049-projects-in-archiwista.md)) does Archiwista's
  lock `.archiwista-project.lock` remain, and the next change of the project names it with
  instructions to remove it by hand (section 14; Archiwista never removes it). After
  cancellation, Archiwista refreshes the slots the job concerned.
  A job that another process supervises (a server's job cancelled at the
  terminal, or the reverse) is cancelled by that process: the request is a
  file `<jobs>/<id>.cancel` that its supervisor carries out within half a
  second ([ADR-038](decisions/0038-job-controls.md)).
  Obserwator jobs work the same way: `cancel` (IMGW-11), and until then an
  interrupt signal; writing through `.incoming/` with a sidecar that commits the version
  (IMGW-2) does not leave half a version: an interrupt or killing the process during
  publication can leave at most a version directory without a sidecar (problem
  `missing_sidecar`, 4.4), which is not a version, and repeating the same
  job completes it (the station catalog and an archive without `Last-Modified` —
  only on the same UTC day, because the label is the build or download date;
  otherwise the problem remains until removed manually).
- **Server restart:** "trwa" (running) jobs without a live process get the state
  "przerwane" (interrupted) with a "Ponów" (Retry) button; retrying is safe (Kartograf
  uses the ready local versions).
- **Logs:** one file per job (Kartograf's logger at INFO level
  and events), retained for 90 days or 1 GB (the last job of each
  kind in a store is kept). Routine scans — incremental scans of an entire
  store from the scheduler, finished successfully and with no changes in the index, with no
  messages other than `footprints_failed`, `source_skipped` and `unknown_tree` (footprints
  that failed are retried by every scan, and an unavailable source and a tree Archiwista
  does not place are said so by every scan; this is not a change either, likewise
  re-reading the project files of projects without a store) — disappear with their
  history and log after 48 h, except the newest in a store; full scans stay. Pruning
  runs at server start and every hour.
- **Kartograf metadata cache:** worker processes get a local
  `MetadataCache` in Archiwista's cache directory (`<cache_dir>/archiwista/cache/kartograf/`, the plugin's
  `SourceContext.cache_dir`) — never `cache=True` (a file
  in the current directory) and never on a share (rule M12 of the manifest spec).
  Obserwator (version 3 has no SQLite cache) gets the store's root in every call, never a
  path relative to the current directory (IMGW-1); a run of a kept plan hands it the plan
  file in its own cache directory.
- **Source credentials** (e.g. the account of the CLMS, in the key file that
  `CLMS_CREDENTIALS_FILE` names or in its fixed place) reach the worker processes as
  the names of files in the environment; Archiwista does not read, store
  or show them — only "CLMS: skonfigurowane / brak (podgląd
  WMS)" (CLMS: configured / missing (WMS preview)) is visible.
- **Producer command:** every download, check and merge
  job shows the equivalent CLI command — `kartograf …`
  (`format_command`, KB-4) or `obserwator …` (IMGW-11).

### 5.7 Previews

| File family | Preview | Notes |
|---|---|---|
| NMT, NMPT, DMR, DMP, SoilGrids | hillshade and hypsometric tinting with a legend | ASC (text, not tiled) → local COG with a pyramid at the first preview (`preview` job); tiled GeoTIFF is read directly |
| Orthophotomap, true orthophoto, intensity, TIFF maps | RGB or grayscale with contrast stretch | CZ JPEG with JGW: georeference from the header footprint KA-4, without reading the world file; rotation → `no_georeference` |
| CORINE, HSG | class palette with a legend | |
| GeoPackage (BDOT10k, PRG, EGiB, ZABAGED, RUIAN…) | layers, feature count, features in view (GeoJSON, up to 5,000), attribute sample | opened with `immutable=1`; above the limit "Przybliż albo otwórz w QGIS" |
| ZIP (SHP, GML, CityGML, XLS, PDF, OBJ) | list of members with sizes and recognised format | SHP and GML preview via `/vsizip/` later |
| LAZ | header (extent, point count, classes, density) and a 2D image from a sample | 3D view after v1.0 (section 15, P5) |
| TXT, PDF | metadata and the reason `document_no_preview` | never shown in the browser, a PDF neither: "Pobierz plik" downloads it (v0.4, [A-ADR-047](decisions/0047-team-shared-work.md) decision 5); XYZ grids like ASC |
| IMGW series (Parquet in the dataset's series version) | variable chart (up to 2,000 points per series: min./avg./max. in intervals; a monthly series as each month's published minimum, mean and maximum; of half-year characteristics the annual maximum and minimum of each hydrological year, found for display, [A-ADR-051](decisions/0051-monthly-and-annual-charts.md)), first and last rows | read through `read_series` (IMGW-10); cache keyed by the `sha256` of the station file (6.7) |
| IMGW archives (ZIP), station catalog (GeoJSON) | list of members with sizes; points and attribute table | the contents of the archives are read only by Obserwator |

Rules: `nodata` is transparent; conversions and resampling are only for
display (a preview is never a data product); the preview cache key covers
the `sha256` of the content and the metadata that affect the result
(format, CRS and georeference, `nodata`, product and data kind);
thumbnails and tiles are also distinguished by style. A change in the way of
rendering raises the renderer version and invalidates its old objects. Cache
limit 20 GB (LRU, a setting); a file larger than 2 GB does not get a preview
automatically
— the "Zbuduj podgląd" (Build preview) button.

Release v0.2: `GET /…/preview` returns `ready`, `needs_build`, `building`,
`unavailable` or `failed` (a time or memory limit: try again later) and an understandable `reason` (`code`, description, recommendation).
Renderers run in isolated processes (`python -P -m
archiwista.previews.worker`), and the local COG is created in the `preview` job.
A lasting reason a renderer answers (`unreadable`, `unsupported_format`) is kept in
the preview cache; `timeout` and `memory_limit` are remembered for 10 minutes only,
and a renderer that crashed (ended by a signal or an exit status without an answer)
is not the file's verdict: that request answers `unreadable` and nothing is kept.
`POST /…/preview` (the "Sprawdź ponownie" (Check again) button of an unreadable
file) reads such a file anew and replaces what was kept or remembered.
All images/tiles go through the API with a CSRF header; vector `features`
are simplified to the zoom (≤ 5000 features and 500,000 vertices).
Layer tiles are composed from version tiles. The supported own data families
also include Shapefile, GeoJSON, FlatGeobuf and native TAB; an auxiliary
JGW file gets `auxiliary_file`, a ZIP gets `archive_members_only`, a raster
without a map gets `no_georeference`. A raster > 1 Gpx or > 8 GiB of unpacked
data requires an on-demand build. Sandboxed reading disables GDAL access
to other files in the directory (`GDAL_DISABLE_READDIR_ON_OPEN=EMPTY_DIR`).

**Previews are lightweight ([A-ADR-018](DECISIONS.md#adr-018-interface-patterns-after-the-mockup-chat-stack-previews)):** low-resolution, generated
from overview layers (COG pyramid/overviews), not from the full raster
data; they serve to recognise the content, not for analysis. Screenshots and previews
stored in the repository (documentation, mockup) are WebP or JPEG
about 1280 px wide, not full-resolution PNG.

**Pre-building (v0.3; decided 2026-10-19).** The background job
`preview_warm` (5.6) prepares thumbnails and an overview at low zoom for the
current versions, not all tiles: what a person's first look asks for, the
preview pane's thumbnail and the map's tiles at the file's smallest zoom
([ADR-041](decisions/0041-preview-warm-up.md)). After an index refresh it covers the newly indexed versions if the
administrator enables the setting `preview_warm_after_scan` (disabled by
default). The manual `archiwista preview build` (a command of its own: `preview`
takes an object's ref) accepts the filters `--store`, `--product`,
`--segment`, `--project` and `--area-id`, and `--json`; `POST /previews/warm`
(9.2) is the equivalent action for the HTTP API and the agent token, open to
every session. The job can be cancelled; it renders in processes of its own
at the lowest CPU priority, so pre-building does not delay interactive
previews. It respects the cache limit and LRU, does not evict previews used in
the last week; when the available budget is exhausted it stops and reports the
cause and the number of skipped versions. It does not use the network, reads
the store as read-only and builds no local COG (such a file gets its thumbnail
only). The same visibility rules apply as for previews ([A-ADR-029](DECISIONS.md#adr-029-store-write-role-and-project-sharing)): own data of
a project only with `--project`, for those who see the project, whose
warm-up only they see; a hidden project is refused as an unknown one, so
nothing of it shows in the selection, the results or the preview cache.

A store on an HDD/NAS can stay on slower media, while the local
preview cache on an SSD serves the first display of a prepared
version; the first read of an unprepared version remains the slow path.

### 5.8 Sources as plugins: registration, installation, versions

Decision [A-ADR-024](DECISIONS.md#adr-024-data-sources-as-plugins-kartograf-required-imgwtools-optional) (supplements [A-ADR-001](DECISIONS.md#adr-001-separate-project-kartograf-as-a-dependency) and [A-ADR-019](DECISIONS.md#adr-019-two-store-producers-kartograf-and-imgwtools)). Rejected: both
libraries required (Obserwator Beta would block releases, version conflicts),
reading formats and calling the CLI without dependencies (breaks [A-ADR-014](DECISIONS.md#adr-014-knowledge-of-the-store-format-only-in-kartograf)),
producers as HTTP services (cost).

**Installation.** Kartograf is a required dependency (pinned by its tag, in release 0.4.0
`v0.8.2`, and Obserwator's `v3.2.0`; while a producer's release is pending, by its commit,
REL-5.3; release 0.4.1 pins Kartograf `v0.9.0` and Obserwator `v3.2.1`, release 0.4.2
Obserwator `v3.3.0`, release 0.4.3 Obserwator `v3.3.1`, release 0.4.4 Obserwator `v3.3.2`,
release 0.5.0 Kartograf `v0.10.0` and Obserwator `v3.5.0`, release 0.5.1 Kartograf `v0.10.1`
and Obserwator `v3.5.1`, release 0.6.0 as 0.5.1, release 0.7.0 Kartograf `v0.11.0` and
Obserwator `v3.7.0`, release 0.7.1 Kartograf `v0.11.0` and Obserwator `v3.9.0`, release 0.7.2
Kartograf `v0.12.0` and Obserwator `v3.9.7`, release 0.7.3 Kartograf `v0.12.0` and Obserwator
`v3.9.8`, releases 0.8.0 to 0.8.2 Kartograf `v0.12.0` and Obserwator `v3.10.0`, release 0.8.3
Obserwator `v3.10.1`, release 0.9.0 Kartograf `v0.13.0` and Obserwator `v3.11.1`, release
0.10.0 Kartograf `v0.14.0` and Obserwator `v3.12.0`, release 0.11.0 Kartograf `v0.15.0` and
Obserwator `v3.13.0`, release 0.11.1 Kartograf `v0.15.3` and Obserwator `v3.13.1`,
release 0.12.0 Kartograf `v0.16.0` and Obserwator `v3.14.0`, release 0.13.0 Kartograf
`v0.16.3` and Obserwator `v3.14.0`, release 0.14.0 Kartograf `v0.17.0` and Obserwator `v3.15.0`,
release 0.15.0 Kartograf `v0.18.0` and Obserwator `v3.16.0`, releases 0.16.0 and 0.16.1 Kartograf `v0.19.0`
and Obserwator `v3.19.0`;
the adapters read Kartograf `>=0.19.0,<0.20` (from 0.7.0 Kartograf's `UnitExtent` and a
footprint's `unit` and `outline`, [A-ADR-064](decisions/0064-map-extent-and-unit-outlines.md)) and Obserwator `>=3.19.0,<4`,
`SUPPORTED_VERSIONS`, which start at the development version while a commit is pinned,
REL-5.6 (release 0.15.0 reads Kartograf `>=0.18.0,<0.19` and Obserwator `>=3.16.0,<4`, release 0.14.0 `>=0.17.0,<0.18` and Obserwator `>=3.15.0,<4`, releases 0.12.0 and 0.13.0 read Kartograf `>=0.16.0,<0.17` and Obserwator `>=3.14.0,<4`, release 0.11.0 Kartograf `>=0.15.0,<0.16` and Obserwator
`>=3.13.0,<4`, release 0.10.0 Kartograf `>=0.14.0,<0.15` and Obserwator `>=3.12.0,<4`, release
0.9.0 Kartograf `>=0.13.0,<0.14` and Obserwator `>=3.11.1,<4`, releases
0.7.1 to 0.8.3 Obserwator `>=3.9.0,<4`; of Kartograf, releases 0.7.2 to 0.8.3 read
`>=0.12.0,<0.13`, releases 0.7.0 and 0.7.1 `>=0.11.0,<0.12`, releases 0.5.0 to 0.6.0
`>=0.10.0,<0.11`, releases 0.4.1 to 0.4.4
`>=0.9.0,<0.10`, release 0.4.0 `>=0.8.0,<0.9`) — the public store reading KA-1..KA-6
arrives in Kartograf 0.8.0; [A-ADR-024](DECISIONS.md#adr-024-data-sources-as-plugins-kartograf-required-imgwtools-optional) errata 1, 3, 7, 8, 9, 10, 11, 12 and 13), Obserwator is an extra
(`<version>`: a release of Archiwista, which is not on PyPI, Nogat REL-5.1):

```bash
# Kartograf; Obserwator source unavailable
pip install "archiwista @ git+https://github.com/Daldek/Archiwista@v<version>"
# Kartograf + Obserwator
pip install "archiwista[obserwator] @ git+https://github.com/Daldek/Archiwista@v<version>"
```

`pipx install` and `uv tool install` take the same requirement.
Installing Obserwator into an existing installation requires no other change: its
directories are then entered in a store's settings (`obserwator`, `obserwator_data`, 5.5),
an entry saved earlier is read again at the next start, and the index is refreshed by an ordinary scan.

**Registration.** Source adapters are plugins pointed to by entry points
in the `archiwista.sources` group (`pyproject.toml`):

```toml
[project.entry-points."archiwista.sources"]
kartograf = "archiwista.adapter.kartograf:load"
obserwator = "archiwista.adapter.obserwator:load"   # loaded only with extra [obserwator]
```

The registry (`src/archiwista/sources/`) loads entry points lazily, one by one,
and records the state of each source: `available`, `not_installed` (ImportError
of the producer package), `incompatible` (version or schema outside the supported
range) or `error` (exception on loading — it does not bring the server down and is
visible in `GET /sources`, in "Ustawienia" (Settings) and in `archiwista doctor`). The plugin
factory returns an adapter with the source interface (5.3) and a declaration: producer
identifier, library and supported version range, schemas read. The import
test from [A-ADR-019](DECISIONS.md#adr-019-two-store-producers-kartograf-and-imgwtools) stays: only the adapter imports the producer's library,
and the registry and the rest of Archiwista know only the interface.

**An unavailable source** (a state other than `available`) is a state, not an
application failure:

- the interface hides the views of this source (for Obserwator: the station layer
  and "Karta stacji" (Station card), the "bez położenia" (without location) group of stations) and shows in "Ustawienia" (Settings)
  and "Magazyn" (Store) the state and how to fix it (6.2);
- the API returns `503` with the code `source_unavailable` or `source_incompatible`
  (message in the request's language, English by default, with the install command of the extra at the running version's tag as its hint), and `GET /sources`
  reports the states (9.1);
- the assistant does not offer the tools of this source (7.3);
- a scan skips the source's catalog but does not remove its configuration
  entries; background jobs of such a source do not start.

**Versions and schemas.** At start, in the wizard and in `archiwista doctor`
Archiwista checks the version of each producer library against the range
its adapter reads (`SUPPORTED_VERSIONS`) and the schemas it reads: `kartograf-meta/1`,
`kartograf-store/1`, `obserwator-store/1`, `obserwator-data/1`, `obserwator-meta/1` and
`obserwator-series/1` (contract versions:
`store_info`, IMGW-10, IMGW-13). A mismatch gives a readable message
(installed version, supported range, repair command) and the state
`incompatible` for that source only. Encountering an unknown schema version
in a file (e.g. `obserwator-meta/2`) is a file problem in the index, not a state
of the source.

**Dependencies and CI.** A single dependency lock file covers a consistent
set of scientific libraries including the `[obserwator]` extra, so both sources work
in one environment. CI has two configurations (without and with `[obserwator]`); the
contract tests run in both against the producers' `develop` commits pinned in `pyproject.toml` (REL-5.3; section 11).

**A third producer** is a new plugin: a new adapter and entry point, with no changes
in the layers above; the consideration of a shared contract library then returns
([A-ADR-019](DECISIONS.md#adr-019-two-store-producers-kartograf-and-imgwtools), option E; [A-ADR-023](DECISIONS.md#adr-023-imgw-data-in-projects-the-imgwtools-manifest)).

## 6. Interface

The interface patterns will be confirmed on the mockup before implementation
(section 16). The names of views and labels below are shared by the spec
and the mockup.

### 6.1 Principles

- **Map at the center, overview in the middle, details alongside.** The main screen is
  the map; the same result can be viewed as "Mapa" (Map), "Wachlarz" (the Fan) or "Katalog" (Catalog)
  (view switcher), and "Katalog" shows the whole set as "Kafle" (Tiles),
  "Lista" (List) or "Oś czasu" (the Timeline). The side panel on the right is "Szczegóły zestawu" (Set details)
  — one selected set.
- **One piece of information — one place** (user remark of 2026-10-17 after
  the mockup review: the right panel repeated the content of the middle): Every
  piece of information has one place, and the roles of the areas are fixed:

  | Area | What it shows | What it does not repeat |
  |---|---|---|
  | "Wybór" (Selection) panel (left) | area, product, check summary: years by coverage labels, report date, source of the numbers | lists of years or set details |
  | Middle: "Mapa", "Wachlarz", "Katalog" | overview of sets and selection: years as buttons on the map, year layers in the "Wachlarz", all variants in the "Katalog" (cards, list, timeline); a tile, row and timeline cell is a set — a click, `Enter` or `Spacja` selects it | the flight, campaigns and download command of the selected set |
  | "Szczegóły zestawu" (Set details) panel (right) | only the selected set: formats (download format choice), sheets YES/NO, flight, campaigns, coverage, producer command, actions ("Pobierz…" (Download…), "Mozaika…" (Mosaic…), "Karta pliku" (File card)), outside the "Katalog" a year variant switcher | lists of years, a table or the timeline |
  | "Asystent" (Assistant) | conversation, plans and job progress | — |

  There is one shared selection: a set selected in any view is highlighted
  in the others (map, "Wachlarz", "Katalog", panel). The details panel
  appears only with a result and can be collapsed; the year badge on the map
  is shown only when the panel is collapsed. Sketches 6.5 a, b, i, j show
  the earlier layout with the "Zestawienie" (Summary) panel (Table, Timeline) — under this principle their
  table and timeline belong to the middle ("Katalog": "Lista",
  "Oś czasu"). Mockup: screenshots `24-katalog-wybor`, `25-panel-szczegoly`.
- **Wide screens (≥ 2400 px, ultrawide up to 5120 px).** The extra space
  goes to panels and content, not only to the map: "Wybór", "Asystent"
  and "Szczegóły zestawu" stand next to the map at the same time, with a default
  width growing with the screen (the details panel least — it holds one
  set); the "Oś czasu" in the "Katalog" gives the years more room without
  enlarging the text; the "Wachlarz" enlarges thumbnails and the preview of the selected
  year and is centered, the "Katalog" arranges years in columns. When ≥ 2000 px remain
  for the middle, the "Wachlarz" or "Katalog" stands next to the map (two
  halves) instead of replacing it. Text does not stretch to the full width
  (readable line length, about 80 characters).
- **Adjustable width of side panels.** On a computer every panel
  has a handle on its edge (`role="separator"`, `aria-valuenow/min/max`):
  dragging with mouse or touch, arrow keys on the handle (with `Shift` a larger
  step), `Home`/`End` = minimum/maximum, double-click or `Enter` = default width.
  Widths have limits (e.g. "Szczegóły zestawu" 340–720 px), the middle
  keeps at least 480 px, and user widths are remembered
  in the browser (`localStorage`). The map (MapLibre `resize()`) and the "Wachlarz"
  adjust live. Mockup: screenshots `22-ultrawide-*`, `23`.
- **Only objects with a position on the map** (P13, [A-ADR-022](DECISIONS.md#adr-022-data-without-location-catalog-instead-of-the-map)): objects without
  a position (stations without coordinates, files without a footprint) are shown by the
  "Katalog" (6.8); the map gives their count with a link to the "Katalog"
  and never guesses a position.
- **One search field** (command palette, `Ctrl+K`): sheet code, TERYT,
  product, project, version label or action ("Sprawdź aktualność" (Check currency)).
- **State in the URL:** area, product, filters, view and map position —
  the link opens the same view (useful in a team). The position (`center`, `zoom`) is written
  only by a person's move of the map; the map's own framings (the data, the area, the version
  previewed, „Pokaż cały zasięg danych”) write none and remove one that is there, and its
  first view and a resize of the map (a panel folded, the window) write nothing. A
  page opened anew (a link, a bookmark, a history entry or a typed address; not a reload,
  Back or Forward) at an address that names nothing but a position frames the whole extent of
  the data instead (5.4) and removes the position from the address at once, so a bookmark
  cannot freeze an old view; a reload, Back and Forward, the interface's own navigation and a
  link naming anything more (a product, filters, an area, a preview, a station) keep the
  position. Archiwista keeps no saved map view: a place to keep or share is an area
  ("Widok mapy", `area_id`; [A-ADR-064](decisions/0064-map-extent-and-unit-outlines.md)).
- **Plan before action:** every action involving the network or a write opens
  the "Okno planu" (Plan window) (6.5 h, l) with the number of files, what is already local,
  the size, the write location and the producer command (`kartograf …` or
  `obserwator …`); a project set's re-pin and restore open the plan window of the set's
  check (4.7, 6.5 g).
- **Transparency:** a human-readable name on top, the technical value
  (segment, source key, EPSG code, version path) in "Szczegóły techniczne" (Technical details)
  or in a tooltip.
- **Producer messages unchanged:** `Info:` and `Warning:` from Kartograf
  and Obserwator messages as notifications and a list in the job, a validation
  error next to the form field (the same text as in the CLI).
- **Progress on the map:** job units change color as they are downloaded;
  the job bar at the bottom of the screen shows running jobs.
- **Texts in Polish** (with Polish characters; abbreviated in the sketches below),
  numbers `12 345`, dates in the interface `RRRR.MM.DD` (easy sorting; in the API and files ISO `RRRR-MM-DD`, [A-ADR-016](DECISIONS.md#adr-016-date-format-in-the-interface-and-the-map-basemap); version labels, e.g. `2025-04-26_82710`, are identifiers and stay unchanged), sizes in MB and GB, inflection
  of numerals ("1 kampania", "2 kampanie", "5 kampanii").
- **Digital accessibility (WCAG 2.1 AA):** contrast, keyboard support
  (`/` or `Ctrl+K` search, `Esc` closes, `?` list of shortcuts), ARIA
  labels; the coverage state is never conveyed by color alone — always also text and a pattern.
- **Light and dark theme** in Nogat's visual identity: its tokens (`tokens.css`) for every
  colour, type size, radius and control height, the system's theme by default, and the map's
  data colours of Archiwista's own in both themes ([A-ADR-068](decisions/0068-nogat-visual-identity.md); Nogat DEV-15.3).

### 6.2 Navigation

| Item | Content |
|---|---|
| "Mapa" (Map) | main flow (6.3): area → product → availability; modes "Mapa", "Wachlarz", "Katalog"; the "Szczegóły zestawu" (Set details) panel |
| "Katalog" (Catalog) | view without a map (6.8): all objects of a product or dataset with search and filters — with or without an area, including objects without a position; the same state as the "Katalog" mode in the "Mapa" |
| "Projekty" (Projects) | list of known projects, project view (6.5 g) |
| "Zadania" (Jobs) | queue and history of background jobs (6.5 f): in a team every person's jobs with who runs them; a counter of running ones next to the name |
| "Łączenie" (Combining) | wizards: "Mozaika" (Mosaic), "PL + CZ", "Zestaw QGIS" (QGIS set), "Porównanie" (Comparison) (section 8) |
| "Magazyn" (Store) | stores, usage by product, state and problems (UC-13) |
| "Ustawienia" (Settings) | stores and path aliases, project directories, base maps and offline mode, limits, preview cache, assistant; without `settings.write` its steps are read-only from the start, without the step that saves, and name the role that changes them |
| "Konta", "Grupy", "Zgłoszenia", "Dziennik" (Accounts, Groups, Feedback, Action log) | for administrators only, at the bottom of the navigation (from v0.4), on a phone with "Ustawienia" in a menu under "Więcej" (More), so that every view keeps its whole name: accounts with roles, temporary passwords, sessions; groups and members; the reports people sent with "Zgłoś uwagę" (Send feedback, a button of the top bar), shown by the component `<nogat-admin-feedback>` (9.2); the action log with filters and export (6.5 p, q, s; 10.2) |
| Account menu | in team mode at the right of the top bar (from v0.4): the person, "Zmień hasło…", "Sesje…", "Token dla agenta…", "Moje ścieżki…", "Wyloguj" (6.5 o) |
| "Instrukcja" (Guide) | at the right of the top bar in both modes, its icon alone on a phone: the user guide in Polish, slides with pictures of the interface, at `/guide` in a new tab (its old address `/instrukcja` answers `308` there); readable without a session, linked from the sign-in page and printable one slide a page ([A-ADR-048](decisions/0048-the-user-guide.md)) |
| "Aplikacje" (Apps) | at the right of the top bar, left of "Motyw", in both modes, its icon alone on a phone: the ecosystem's other GUIs the deployment names in the table `gui` of `nogat.toml` (Archiwista marked as this one), each opened in its own tab `nogat-<name>`; Nogat's kit element `<nogat-app-menu>`, not drawn without another GUI ([A-ADR-054](decisions/0054-nogat-gui-kit.md); Nogat DEV-15.4) |
| "Motyw" (Theme) | right of "Aplikacje", before the session, in both modes: one icon button cycling „Motyw: systemowy”, „Motyw: jasny” and „Motyw: ciemny”, kept in the browser only (`localStorage` `nogat-theme`) and set before the first paint of the next page; the maps repaint their base map and data at a change ([A-ADR-068](decisions/0068-nogat-visual-identity.md)) |
| "Asystent" (Assistant) | chat available from every view: on a computer a pinned side panel (the map narrows), on a phone a drawer (section 7.5, [A-ADR-018](DECISIONS.md#adr-018-interface-patterns-after-the-mockup-chat-stack-previews)) |
| "Karta pliku" (File card) | opened over the current view (with its own URL) from the list, map, the Fan, the Catalog and search |
| "Karta stacji" (Station card) | an IMGW station: metadata, position or the reason for its absence, coverage, chart, versions (6.5 k, 6.7); opened like the "Karta pliku" from the map, the "Katalog", search and comparison |

Views and items tied to an unavailable source (e.g. without Obserwator: the station
layer, the stations of the "Katalog", the "Karta stacji", the Obserwator choice in "Ustawienia"
and the "bez położenia" (without position) group of stations) are hidden; "Ustawienia" and "Magazyn" show
the state of the sources and how to install the missing ones (`archiwista[obserwator]`; 5.8).

### 6.3 Main flow: area → product → availability

1. **Area.** Tools: rectangle, polygon, "Widok mapy" (Map view), sheet code (typed
   or clicked in the sheet grid), unit code (TERYT, KU; search by
   name after KB-7), geometry file (GPKG, SHP, GeoJSON — copied to
   Archiwista's local working directory and read in a separate process, 10.1),
   a project's area ("Obszar projektu": the projects the session sees whose area
   file is in order; the area's card names the project; [A-ADR-049](decisions/0049-projects-in-archiwista.md) erratum 5),
   country. Whatever its origin, the area goes to Kartograf as Archiwista's
   GeoJSON of it, `<data-dir>/areas/<area id>.geojson`: the polygon as it is,
   in WGS84 (RFC 7946), the same file a project keeps as its area; it stays as
   long as the area, and the command lines of the report name it, so a plan or
   download selects the sheets the polygon meets, not those of its envelope
   ([A-ADR-035](decisions/0035-availability-at-the-source.md) erratum 2, Kartograf ADR-058). Above the map sits a badge "Obszar: Kraków · 120 km² · PL" with "Zmień"
   (Change), "Wyczyść" (Clear) and "Ustaw jako obszar projektu…" (Set as a project's area: the
   area is written as GeoJSON into the project's `areas/`, 4.7, 10.1). The country (PL, CZ, both) follows from the area
   (`countries_for_bbox`); an area crossing the border gives PL and CZ results
   side by side.
2. **Product.** A searchable list grouped like Kartograf's groups
   ("Wysokości", "Obrazy", "Pokrycie terenu", "Gleby", "Granice",
   "Ewidencja", "Modele 3D", "Hydrografia", "Nazwy", "Mapy", "Geodezja")
   and the group "Pomiary IMGW" (IMGW measurements; datasets from 4.8: "Stany i przepływy dobowe", 
   "Charakterystyki miesięczne", "Charakterystyki półroczne i roczne",
   "Opad dobowy", "Temperatura powietrza dobowa"), with a short description
   and countries. A product has one name in every view, in the exports and in the
   API (`product_name`, `name`): that of the table `messages/product.py`, English and
   Polish, for every product of Kartograf and Obserwator („Numeryczny model terenu” for
   `nmt`, „Stacje hydrologiczne” for `hydro`, whose datasets are daily, monthly and
   half-year data); a dataset keeps its own name at the variants, and a product of
   another producer is named by it (`ProductNameAdapter`), else after its biggest
   segment. The key of a product is one click away. The map offers a product of the station
   producer only as a station kind (`hydro`, `meteo`): the station catalog holds the
   stations of both and is listed in the Catalog. **The map shows nothing of
   the store until a person chooses**: each product of the list is a switch, and so is
   "Pokaż wszystko" (Show everything; `show=all` in the address), which shows only the
   store (UC-02): the outlines of its files and its stations of every kind, without a
   coverage colour. A note over the empty map says what to do in one line. A text, a unit
   or a project among the filters names files, so it shows them by itself; the other
   filters narrow what is switched on. The browser keeps the choice (`localStorage`, as the
   widths of the panels), and a map opened without one starts with it. Outlines over one
   another have one tint: they do not add up to a darker colour.
3. **Check.** The local part (index, after refreshing the area's slots,
   4.4) appears immediately; the check at the source runs as a background
   job with progress in the panel ("Sprawdzam skorowidz GUGiK: 3/7 warstw
   rocznych"). A report less than 7 days old (Kartograf's cache TTL) is
   shown with its date; "Sprawdź ponownie" (Check again) forces a query (`force=True`).
   What the source provides depends on the product family:

   | Family | Check at the source | Summary rows |
   |---|---|---|
   | NMT, NMPT, LAZ (PL, CZ) | `check_availability` (`kartograf-availability/1`) | years × variants with sheet completeness |
   | Orthophotomap PL | `check_availability` (KD-3): years × sheet system, pixel and colour | years |
   | True ortho, intensity PL | the `check_data` plan of units (their index has no years to compare) | units |
   | BDOT10k, BDOO, 3D buildings and trees | `check_unit_availability` (KD-4): the units with a package of each release and format; BDOT10k of the current edition and the last three years, all of them on request | releases (annual editions) |
   | Other unit products (PRG, EGiB…) | `check_*` plan of units | releases |
   | Area results (WFS, ArcGIS, OGC API: area PRG, ZABAGED, RUIAN…) | `check_collection` plan | one "bieżące" (current) row |
   | SoilGrids, CORINE, HSG | `check_*` plan; release from the `metadata` signal (HSG: release of the inputs) | releases |
   | IMGW measurements (stations and series) | published years: directory listing and `HEAD` of archives (`Last-Modified`, `ETag`; `check_store`, IMGW-5); stations from the station catalog; station coverage is known only from archives in the store (IMGW does not publish a station index) | stations (Table), stations × years (Timeline); 6.7 |

4. **Result.** Layers of years (or campaigns, releases) on the map with year
   buttons, the "Mapa / Wachlarz / Katalog" (Map / the Fan / Catalog) switch ("Katalog": Kafle (Tiles), Lista (List),
   Oś czasu (Timeline)) and the "Szczegóły zestawu" (Set details) panel of the selected set (6.1). Above the
   view sits the active variant filter in the form of
   chips ("NMT · 1 m · EVRF2007 · ASC · układ arkuszy: dowolny"). A row
   and a card is a variant (6.4: year, horizontal system, resolution, height
   system, submission); the formats of the same set are its badges,
   e.g. "5 m · EVRF2007 · ASC, ASCII-NMT", and the format is chosen only
   at download. A dimension the user has not fixed (e.g. sheet
   layout) is chosen for each year separately by the ranking from 6.4, and the row
   shows the chosen value (e.g. "PL-2000") and a chip "+N warianty" when the year
   has other variants. The default variant is visible and changeable — nothing
   is chosen silently.
   For IMGW measurements a row is a station, and the chips are the variable (e.g. "Q") and the kind of
   years (6.7); the list covers all stations of the area, including those with gaps
   (P14), and the counter "N bez położenia" (N without location) leads to the "Katalog" (Catalog) (6.8).
5. **Row actions.** "Pobierz…" (Download…), "Dodaj do projektu…" (Add to project…), "Pokaż na mapie" (Show on map),
   "Porównaj z…" (Compare with…), "Mozaika…" (Mosaic…), "Polecenie Kartografa" (Kartograf command); for IMGW stations:
   "Karta stacji" (Station card), "Porównaj z…", "Pobierz archiwa…" (Download archives…), "Dodaj do projektu…" (a pin group of the project, [A-ADR-049](decisions/0049-projects-in-archiwista.md)),
   "Dodaj do zestawu" (Add to set), "Polecenie Obserwatora" (Obserwator command). Each one involving the network or a write
   goes through the "Okno planu" (Plan window).

### 6.4 Coverage labels

The label ([A-ADR-010](DECISIONS.md#adr-010-year-coverage-labels-and-the-store-badge)) says what the source has for the area in a given year and variant;
the badge next to it says how much of that is in the store. The definitions are based
on Kartograf's availability report (`AvailabilityCombination`: `complete`,
`sheets_full`, `sheets_partial`, `campaigns`, `uncovered_m2`;
`AvailabilityArea.land_m2`) — "land" is the area intersected with PRG land, as
Kartograf computes it (ADR-041 R8).

| Label | When | Kartograf data |
|---|---|---|
| "pełne" (complete) | `complete = true` and a single campaign of that year covers the area's land with full sheets on its own (`TAK`) | `complete`; split of sheets into campaigns — KD-1 |
| "pełne · 2 kampanie" (complete · 2 campaigns) (N campaigns) | `complete = true`, but no single campaign does it alone; the full sheets of N campaigns of that year together cover the land. N = number of distinct campaigns among the sheets that Kartograf will download (the newest sheet record, ADR-028) | `complete`, KD-1 (`campaigns` also counts incomplete records, so `len(campaigns)` alone is not enough) |
| "częściowe · 58%" (partial · 58%) | `complete = false`; 58% = land within the footprints of full sheets / `land_m2` (the lower bound of what certainly has data), rounded down — an incomplete combination never shows 100%, and a non-zero share below 1% is "<1%". The suffix "· N ark. niepełnych" (N incomplete sheets) is added when `sheets_partial` is not empty | `full_m2` — KD-2 (new field); `land_m2`, `sheets_partial` |
| "brak danych" (no data) | a year with no combination in the active variant | no combination |

The row details add the upper bound: land within the frames of any
sheets (`land_m2 - uncovered_m2`) / `land_m2` ("w ramkach arkuszy: 92%" (within sheet frames: 92%)),
the list of incomplete sheets and the area without sheets. After the download Kartograf measures
the actual coverage of an incomplete flight (`extra.coverage` in the version sidecar)
and the file card shows it instead of the estimate.

**Store badge:**

| Badge | When |
|---|---|
| "pobrane" (downloaded) | every unit of the combination (full and incomplete sheets) has a version from this combination in the store (campaign of this year, this variant; a campaign is matched by its survey work number, the version's `survey_work_id`, never by the producer's campaign id of the file) |
| "pobrane 5/12" (downloaded 5/12) | some of the units |
| "niepobrane" (not downloaded) | none |

Without a network (no source report) the badge says "lokalnie 83% obszaru" (locally 83% of the area):
the share of the area covered by the footprints of versions from this year and variant in the store.

**Choosing the year's combination:** when in the active variant a year has several combinations
(e.g. PL-1992 and PL-2000), the row shows the best one by this order: complete
before partial → larger share of full sheets → fewer campaigns (fewer
seams between flights) → finer resolution → order of Kartograf's
report; the others are under the chip "+N warianty" (+N variants). Example from the mockup
(area "Kraków", NMT 1 m, 2023): PL-1992 gives "pełne · 2 kampanie",
PL-2000 gives "pełne" from a single campaign, so the 2023 row shows "pełne ·
PL-2000", and PL-1992 is under "+1 wariant" (+1 variant). Whoever needs sheets
in EPSG:2180 sets "układ arkuszy: PL-1992" (sheet system: PL-1992) and the ranking does not change it.

**Variant and formats ([A-ADR-017](DECISIONS.md#adr-017-grouped-variants-without-file-format)).** A card in the "Wachlarz" (the Fan)
and the "Katalog" (Catalog) is a **variant**: (product, year, horizontal system, resolution,
height system, submission/campaign). The file format is not part of the variant
key: files of the same set in several formats (e.g. NMT 2019,
5 m, EVRF2007, submission DFT.7201.003.2019: `ASC` and `ASCII-NMT`) are
one card, and the formats are its badges: "5 m · EVRF2007 · ASC,
ASCII-NMT". Archiwista groups them itself from the combinations of the
`check_availability` report (Kartograf returns combinations with the format and
does not change). Rules:

- Counters ("N wariantów" (N variants), chip "+N warianty"), table rows, Timeline
  bars, thumbnails of the "Wachlarz", cards of the "Katalog", thumbnails and the ranking above
  count variants, not formats: two formats of one set are one
  variant. The coverage label and the size concern the set of sheets, so they are
  shared by the formats; the size is given for the default format.
- The format is chosen only in "Pobierz…" (Download…) and the "Okno planu" (Plan window); by default
  the first raster format ready for a mosaic (ASC, GeoTIFF, in that order);
  when the variant has none (e.g. only `ASCII-NMT` or ZIP), nothing
  is chosen silently: the plan requires an explicit choice. The chosen format
  goes into the command (`--format`, if the command accepts it).
- The store badge counts units in the chosen (default) format;
  a unit that has a version only in another format of the set is marked
  in the details ("w innym formacie: ASCII-NMT" (in another format: ASCII-NMT)) and does not count towards
  "pobrane".
- Different submissions with the same year, system, resolution
  and height system are separate variants (different campaign, different flight).
- The file card shows the format of the specific file; versions of other formats
  of the same slot are links "Inne formaty" (Other formats).

**Other product families:**

- **CZ** (CUZK does not publish years or completeness flags): one row per
  model and system, e.g. "DMR 4G · S-JTSK · Bpv — pełne (publ. 2025-02)";
  "pełne" = every sheet of the area has a file (`complete`), "częściowe · 2 ark.
  bez pliku" (partial · 2 sheets without a file) (`sheets_missing`).
- **Unit products** (BDOT10k, BDOO, PRG, 3D models…): a row per
  release; "pełne" = every unit of the area has a package at the source, "częściowe
  · 3/4 jedn." (partial · 3/4 units), "brak danych"; the badge "pobrane 3/4". The label and
  the badge need a Kartograf with KD-4 (not 0.15).
- **IMGW measurements:** the labels describe time, not area — definitions,
  the badge of archives in the store and the appearance in 4.8.4 ([A-ADR-021](DECISIONS.md#adr-021-coverage-labels-of-imgw-series)).

**Appearance:** "pełne" — green and full fill; "pełne · N kampanie" —
green with a thin seam pattern; "częściowe" — amber with hatching;
"brak danych" — grey with dots; badge — full circle, half,
empty. Colours chosen for colour-blind users; the label text is always visible.
Inflection: "1 kampania", "2-4 kampanie", "5+ kampanii" (by language rules:
22-24 kampanie, 25 kampanii) and "1 ark. niepełny", "2 ark. niepełne",
"5 ark. niepełnych".

### 6.5 Views (sketches)

The Assistant (7.5) has no separate sketch in this section: on a computer it is a
pinned side panel next to the map (the map narrows), on a phone a drawer
([A-ADR-018](DECISIONS.md#adr-018-interface-patterns-after-the-mockup-chat-stack-previews)).

The sketches show layout and content, not appearance (the mockup will settle that); years, numbers
and version labels are illustrative. Sketch a) has the sheet system
PL-1992 set (as in UC-01).

**a) "Mapa" (Map) with the "Zestawienie" (Summary) panel (Table)**

```text
+-----------------------------------------------------------------------------+
| ARCHIWISTA  Mapa  Katalog  Projekty  Zadania (1)  Łączenie  Magazyn [Ctrl+K] |
+-----------------------------------------------------------------------------+
| Obszar: Kraków · 120 km² · PL [Zmień]   Produkt: [NMT v]                    |
| Widok: (Mapa) Wachlarz Katalog                                              |
+---------------------------------------+-------------------------------------+
|                                       | ZESTAWIENIE      [Tabela] Oś czasu  |
|  +----+----+----+----+                | NMT · 1 m · EVRF2007 · PL-1992      |
|  |####|####|####|////|  #### pełny    |                       +2 warianty   |
|  +----+----+----+----+  //// niepełny | ----------------------------------- |
|  |####|####|####|####|  .... brak     | Rok   Pokrycie             Magazyn  |
|  +----+----+----+----+  [=] pobrany   | 2025  pełne                ( )      |
|  |####|####|####|####|                | 2023  pełne · 2 kampanie   5/12     |
|  +----+----+----+----+                | 2022  częściowe · 58%      ( )      |
|                                       | 2019  częściowe · 97%      (=)      |
|  Lata: [x]2025 [x]2023 [ ]2022        |       · 1 ark. niepełny             |
|        [ ]2019                        | ----------------------------------- |
|                                       | ( ) niepobrane  (=) pobrane         |
|                                       | [Pobierz...]  [Dodaj do projektu]   |
+---------------------------------------+-------------------------------------+
| Trwa: Pobieranie NMT 2023 (Kraków)  4/7 ark.  [######----]  [Anuluj]        |
+-----------------------------------------------------------------------------+
```

**b) "Zestawienie" panel — Timeline** (years on the horizontal axis, including those without
data; bar = share of land in full and incomplete sheets; under the
bar the store state)

```text
 ZESTAWIENIE  Tabela [Oś czasu]          NMT · 1 m · EVRF2007 · PL-1992
 100% |  //                          ##            ##
  75% |  ##                   //     ##            ##
  50% |  ##                   ##     ##            ##
  25% |  ##                   ##     ##            ##
   0% +--+------+------+------+------+------+------+----->
        2019   2020   2021   2022   2023   2024   2025
        (=)                  ( )    5/12          ( )
 ## pełne arkusze  // niepełne  (=) pobrane  5/12 częściowo  ( ) niepobrane
```

**c) "Wachlarz" (the Fan)** (layers of the result's years as thumbnails of the area on an arc like
a stack of files in the macOS dock: the newest year on top, each thumbnail
whole in its own place, the selected one enlarged in the arc and large beside it;
a click selects the year in the panel and on the map; 5.4, [A-ADR-018](DECISIONS.md#adr-018-interface-patterns-after-the-mockup-chat-stack-previews) erratum 1;
mockup: screenshots `05a`–`05c`, `14`, `17`, `21-wachlarz-*`)

```text
 WACHLARZ LAT · 5 warstw    najnowszy rok na górze · każda w całości
        [####]  2025  pełne                 niepobrane
      [####]    2024  pełne                 niepobrane
   +--------+                                2023 pełne · 2 kampanie
   |##//##//|  2023  pełne · 2 kampanie    +---------------------------+
   |##//##//|        pobrane 5/12          |####////####////####////###|
   +--------+        1 m · PL-1992         |####////####////####////###|
      [##..]    2022  częściowe · 58%      | (wybrany rok, duży widok) |
        [#...]  2019  częściowe · 97%      +---------------------------+
 #### arkusz pełny  // kampanie roku  .... niepełny  [=] pobrane (podgląd)
```

**d) "Katalog" (Catalog), "Karty" (Cards)** (an option for products with a footprint or a
thumbnail, the "Lista" (List) is the default; a card: year, thumbnail from previews when the
data is local, otherwise a sheet schema, coverage label, formats, sheet count and size,
store badge; list mode and objects without a location — 6.8, sketch m; M5)

```text
+--------------------+ +--------------------+ +--------------------+
| 2025               | | 2023               | | 2022               |
| [schemat arkuszy]  | | [miniatura]        | | [schemat arkuszy]  |
| pełne              | | pełne · 2 kampanie | | częściowe · 58%    |
| ASC                | | ASC, ASCII-NMT     | | GeoTIFF            |
| 12 ark. · 0,46 GB  | | 12 ark. · 0,45 GB  | | 9 ark. · 4 niepełne|
| niepobrane         | | pobrane 5/12       | | niepobrane         |
+--------------------+ +--------------------+ +--------------------+
```

**e) "Karta pliku" (File card)**

```text
NMT 1 m · PL-1992 · EVRF2007 > N-34-130-D-d-2-4                         [x]
Arkusz 1:10 000 · GUGiK · PL-PGiK-40a
-----------------------------------------------------------------------------
Wersje:      2019-06-11_61234     2023-05-02_80011     2025-04-26_82710
             o--------------------o--------------------O  bieżąca, pełna
Przypięta w: -                    Wisła-2026 (dem)     Raba (teren)
-----------------------------------------------------------------------------
[Podgląd] [Metadane] [Pochodzenie] [Szczegóły techniczne]
 Kampania 82710 · lot 2025.04.26 · skaning laserowy · błąd wys. 0,06 m
 Arkusz pełny · 37,8 MB · EPSG:2180 · EPSG:9651 · nodata -9999
-----------------------------------------------------------------------------
[Kopiuj ścieżkę wersji] [Polecenie Kartografa] [Sprawdź aktualność]
[Porównaj wersje] [Dodaj do projektu]
-----------------------------------------------------------------------------
[Źródła i warunki]
```

The strip at the card's foot shows on screen only the lines S, P, PS, PP and CK (4.8.5), so
for GUGiK's data only its button: the sidecar's line "Główny Urząd Geodezji i Kartografii"
is in its dialog "Źródła danych i warunki korzystania", with "Kopiuj atrybucję".

**f) "Zadania" (Jobs)** (from v0.4 the team's queue: every person's jobs with who runs them;
"Anuluj" for whoever started a job and administrators; "Ponów" disabled with the reason
for a job the person may not retry: a store's scan, unit outlines or link check and the
scan of every project's data folder without `admin`, a download without "zapis do
magazynu"; a job of a project the person does not see shows its kind, who and progress
only; a planned download leaves out what another job fetches; 10.2, [A-ADR-047](decisions/0047-team-shared-work.md))

```text
ZADANIA W TLE                          [Wszystkie] [Trwa] [Błędy] [Moje]
TRWA    Pobieranie: NMT 1 m 2023 (Kraków)  Marek  4/7 ark. [####--] [Anuluj]
        Info: (tekst Kartografa bez zmian)
        3 ark. pobiera Anna (zadanie 3f9c1a7e): nie będą pobrane drugi raz
CZEKA   Sprawdzenie: NMT 2025 (Raba)       Marek  trwają 2 zadania sieciowe osoby
TRWA    Zadanie projektu (bez dostępu)     Anna   40%
GOTOWE  Sprawdzenie aktualności: projekt Raba  Kasia   2 min temu
        3 aktualne, 1 nowsza                             [Pokaż plan]
BŁĄD    Pobieranie: BDOT10k 1261           Ty     wczoraj 14:02
        (tekst błędu Kartografa)                         [Ponów] [Dziennik]
```

**g) Project** ([A-ADR-049](decisions/0049-projects-in-archiwista.md): the area, groups of pins with their origin and state, the actions
of the project and of each group disabled with their reason, the activity from the action log,
the exports and the own data; the names and numbers are illustrative)

```text
PROJEKT Raba                        katalog: ~/projekty/raba · właściciel: Kasia
Zlewnia Raby do Dobczyc             obszar: zlewnia Raby · 1470 km² [Pokaż na mapie]
                                    [Pliki obszaru w Katalogu]
                                    Pliki w obszarze: 120 plików z obrysem w obszarze
                                    · 3 pliki dla całego kraju
[Weryfikuj] [Sprawdź aktualizacje] [Eksportuj…] [Udostępnij…]
[Nowy zestaw w budowie…]
-----------------------------------------------------------------------------
Zestaw           Pochodzenie                                Pliki  Stan
NMT 2023         okno planu: kartograf elevation download…  12     w magazynie
  zamknięty 2026.11.02 14:05 · Kasia · e7319a8d77a1
  [Sprawdź aktualizacje] [Otwórz do edycji] [Przywróć brakujące] [Usuń zestaw]
Stan lokalny     Stan lokalny: NMT · 2019 · Raba            9      1 brak w magazynie
  w budowie
  [Sprawdź aktualizacje] [Przepnij] [Przywróć brakujące] [Zamknij zestaw]
  [Usuń zestaw]
Gleby HSG        Karta pliku                                 4      w magazynie
  zamknięty
  sprawdzanie i przywracanie niedostępne: producent nie odtworzy polecenia
-----------------------------------------------------------------------------
Aktywność   Kasia  przypięcie zestawu „NMT 2023” · 12 plików      wczoraj 14:02
            Marek  weryfikacja projektu · zakończone               dziś 09:15
Eksport     raba-model  NMT · BDOT · ORTO · ZIP                   2026.10.31
Dane własne kanalizacja.gpkg · zmieniony od migawki                 [Odśwież]
```

**h) "Okno planu" (Plan window)**

```text
POBRAĆ?  NMT 1 m · EVRF2007 · 2023 · obszar Kraków
  12 arkuszy: 5 w magazynie, 7 do pobrania (ok. 265 MB)
  Magazyn: Zespół
  Obszar: Kraków · Obszar projektu Kraków-centrum
  [x] Dodaj do projektu [Kraków-centrum v]  zestaw [NMT 2023]
  Polecenie: kartograf elevation download --product nmt --country pl
    --bbox 561000,239000,573000,249000 --sheet-system 1992 --resolution 1m
    --vertical-crs EVRF2007 --year 2023 -o <store>              [Kopiuj]
  [Anuluj]                            [Pobierz 7 arkuszy i przypnij 12]
```

**i) "Mapa" (Map) with IMGW stations and "Zestawienie" (Summary) (Table)** (station names
from the IMGW list; coverage, years and numbers are illustrative; the shape of a point is
the station type — `^` water gauge, a square climatological station, a circle precipitation
post —, its colour and fill the coverage of the "Kolor punktów" variable (4.8.4); `(12)` is a
neutral cluster with its count; the year-type switch stands in the "Katalog" and the
station card, the map follows it; M11)

```text
+-----------------------------------------------------------------------------+
| ARCHIWISTA  Mapa  Katalog  Projekty  Zadania  Łączenie  Magazyn  [Ctrl+K]   |
+-----------------------------------------------------------------------------+
| Obszar: Zlewnia Raby (zlewnia.gpkg) · 1 470 km² · PL [Zmień]                |
| Produkt: [Stany i przepływy dobowe (IMGW) v]   Kolor punktów: (Q) H T       |
| Lata: hydrologiczne 1951–2025                       Widok: (Mapa) Katalog   |
+---------------------------------------+-------------------------------------+
|                                       | ZESTAWIENIE      [Tabela] Oś czasu  |
|   [^] Rabka 2                         | Hydro dobowe · 9 stacji · 1951–2025 |
|           [^] Mszana Dolna            | ----------------------------------- |
|       [^] Kasinka Mała                | Proszówki                           |
|  [^] Stróża      [^.] Dobczyce        |   H ciągły · 1951–2025              |
|                [^] Gdów               |   Q ciągły · 1951–2025              |
|                      [^] Proszówki    |   T częściowy · od 1972             |
|  [^?] Stradomka                       | Stróża                              |
|                                       |   H ciągły · 1951–2025              |
|  [^] wodowskaz (kształt = typ stacji) |   Q luki 3% · najdł. 1981.06.02–    |
|  [^.] brak danych Q (szary, pusty)    |     1982.12.31                      |
|  [?] na granicy obszaru               |   T luki 12% · od 1972              |
|  2 bez położenia → [Katalog]          | Dobczyce                            |
|  (12) skupisko: liczba stacji         |   H ciągły · 1951–2025              |
|                                       |   Q brak danych (tylko H)           |
|                                       |   T brak danych                     |
|                                       | ...                                 |
|                                       | Archiwa: pobrane · szeregi aktualne |
|                                       | r.h. 2025 opubl. 2026.08.31         |
|                                       | [Sprawdź aktualność] [Zestaw...]    |
+---------------------------------------+-------------------------------------+
```

**j) Station "Katalog" (Catalog) — the "Oś czasu" (Timeline) tab next to the "Lista" (List)**
(row = station × variable — a station expands into variable rows, each with its own
coverage; column = year in the chosen kind of years, the colour saturation of a cell = the
share of units with a value; below, the archives in the store — shared by all stations,
because the archives are national; M3, M11)

```text
 KATALOG  Lista [Oś czasu]          Hydro dobowe · lata hydrologiczne (XI–X)
                  1951    1961    1971    1981    1991    2001    2011    2025
                  |       |       |       |       |       |       |          |
 Proszówki    H   ############################################################
              Q   ############################################################
 Stróża       H   ############################################################
              Q   ########################::###############:##################
 Mszana Dolna Q   ................############################################
 Kasinka Mała Q   ################################............................
 Dobczyce     H   ############################################################
              Q   ............................................................
 Archiwa          ============================================================
 # rok pełny   : rok z lukami   . brak danych   ? nieznane (archiwum
   niepobrane)   = archiwa w magazynie   (szkic: 1 znak = 1,25 roku;
   w interfejsie komórka = 1 rok, nasycenie koloru = udział jednostek
   z wartością; podpowiedź: etykieta i najdł. przerwa)
```

**k) "Karta stacji" (Station card)**

```text
Wodowskaz STRÓŻA · Raba (kod hydrograficzny 2138) · 149190310           [x]
IMGW-PIB · czynna · Lata: [hydrologiczne (XI–X) v]
Położenie: 49,7963° N, 19,9247° E · API IMGW (danepubliczne), 2026.10.17
           · niepewność ±150 m                          [Strona stacji IMGW]
-----------------------------------------------------------------------------
[Wykres] [Metadane] [Pochodzenie] [Szczegóły techniczne]
(Dobowe) Miesięczne  Roczne (z charakterystyk półrocznych)    [Porównaj z...]
Zmienna: (Q) H T
 m³/s                                          zakres: 1950.11.01–2025.10.31
  300 |       o                            o
  200 |  o    |      o                     |     o           o
  100 | ||   |||  | ||  |  (przerwa)  |  | || ||   | |  || ||
    0 +-----+-----+-----+-----+-----+-----+-----+-----+-----+-----+--
      1951  1958  1966  1973  1981  1988  1996  2003  2011  2018  2025
      wykres uproszczony: min./śr./maks. z 14 dni (cały okres; po
      przybliżeniu wartości dobowe) · przerwa = brak danych: linia
      przerwana i szare pasmo, bez uzupełniania
      o maks. roczne opublikowane przez IMGW (polr_Q)
-----------------------------------------------------------------------------
Pokrycie — osobno dla każdej zmiennej:
H: ciągły · 1951–2025 · 75 lat pełnych
Q: luki 3% · najdł. 1981.06.02–1982.12.31 (578 dni) · 71 lat pełnych
T: częściowy · od 1972 · luki 12%
Szeregi: hydro dobowe · wersja 2026-08-31_ab12cd34 · z 867 archiwów [Lista]
-----------------------------------------------------------------------------
[Kopiuj ścieżkę pliku] [Polecenie Obserwatora] [Sprawdź aktualność]
[Przygotuj szeregi...] [Dodaj do zestawu]
-----------------------------------------------------------------------------
Źródłem pochodzenia danych jest Instytut Meteorologii i Gospodarki Wodnej –
Państwowy Instytut Badawczy  Dane Instytutu Meteorologii i Gospodarki Wodnej –
Państwowego Instytutu Badawczego zostały przetworzone  [Źródła i warunki]
```

**l) "Okno planu" (Plan window) for IMGW archives**

```text
POBRAĆ?  Archiwa IMGW · hydro dobowe · lata hydrologiczne 1951–2025
  867 plików: 720 w magazynie (1951–2010), 147 do pobrania (ok. 30 MB)
  Magazyn: Zespół (katalog surowy Obserwatora)
  Dane IMGW-PIB: cel prywatny lub badawczy; inne cele wymagają umowy
  z IMGW-PIB (regulamin §3 ust. 2)
  Polecenie: obserwator store sync --dataset hydro-daily --years 1951-2025
    --root <katalog surowy Obserwatora>                        [Kopiuj]
  [Anuluj]                                         [Pobierz 147 plików]
```

**m) "Katalog" (Catalog) — list with objects without a location** (IMGW stations; for
Kartograf files the same layout with a "bez obrysu" (without footprint) group; names and codes of stations
without a location replaced by a description — the sketch shows the layout; 6.8)

```text
+-----------------------------------------------------------------------------+
| ARCHIWISTA  Mapa  Katalog  Projekty  Zadania  Łączenie  Magazyn  [Ctrl+K]   |
+-----------------------------------------------------------------------------+
| KATALOG  Stany i przepływy dobowe (IMGW)   [Szukaj: nazwa, kod, rzeka]      |
| Zakres: [obszar: Zlewnia Raby v]   Rzeka: [2138 · Raba z dopływami v]       |
| Położenie: [x] w obszarze [x] na granicy [x] bez położenia   Lata: [r.h. v] |
| Widok: (Lista)                        Pokrycie: H, Q i T osobno [Filtr +]   |
+-----------------------------------------------------------------------------+
| W OBSZARZE (9)                                             [Pokaż na mapie] |
| Stacja      Kod        Rzeka (kod)  Pokrycie                     Położenie  |
| Proszówki   (kod)      Raba (2138)  H ciągły · 1951–2025         API IMGW   |
|                                     Q ciągły · 1951–2025                    |
| Stróża      149190310  Raba (2138)  H ciągły · 1951–2025         API IMGW   |
|                                     Q luki 3% · najdł. …                    |
|                                     T częściowy · od 1972                   |
| …                                                                           |
| v BEZ POŁOŻENIA (2) — pasują do filtrów atrybutów; nie ma ich na mapie      |
| (nazwa)     (kod)      (dopływ)     H ciągły · 1951–1990         brak: 0,0  |
|                        (2138…)      Q częściowy · do 1990                   |
| (nazwa)     (kod)      (dopływ)     H ciągły · 1951–2025         brak       |
|                        (2138…)      Q brak danych (tylko H)                 |
|   kwadrat 1° z kodu przecina obszar — wskazówka zgrubna, nie położenie      |
+-----------------------------------------------------------------------------+
| [Dodaj do projektu...]  [Dodaj do zestawu]  [Plik współrzędnych...]         |
+-----------------------------------------------------------------------------+
```

**n) "Logowanie" (Sign-in)** (team mode, 10.2; the two messages are examples, one shows at
a time; the second button only when a trusted proxy names the person; a temporary password
leads to the change form before anything else)

```text
+-------------------------------------------------+
|  ARCHIWISTA · archiwista.example.org            |
|                                                 |
|  Konto  [ marek.lis                          ]  |
|  Hasło  [ ••••••••••••••••          ] [Pokaż]   |
|                                    [Zaloguj]    |
|  Nieprawidłowa nazwa konta lub hasło.           |
|  Zbyt wiele prób: spróbuj ponownie za 2 min.    |
|  ---------------------------------------------  |
|  [Zaloguj kontem firmowym]                      |
|  Nie pamiętasz hasła? Administrator ustawi      |
|  hasło tymczasowe. Otwórz instrukcję            |
+-------------------------------------------------+

ZMIEŃ HASŁO TYMCZASOWE · marek.lis
  Obecne hasło   [ ••••••••••••••••    ]
  Nowe hasło     [ ••••••••••••••••••• ]  co najmniej 12 znaków, dowolnych
  Powtórz        [ ••••••••••••••••••• ]
  [Wyloguj]                                              [Zmień hasło]
```

**o) Account menu, "Sesje" and "Moje ścieżki"** (team mode; a session is ended at once;
the path aliases only change the paths shown and copied, 10.2)

```text
 … Magazyn  [Ctrl+K]   Pobieranie 1/2 · 45%   [Marek Lis v]
                                  +-----------------------------------+
                                  | Marek Lis · marek.lis             |
                                  | zapis do magazynu · grupy: gis    |
                                  |-----------------------------------|
                                  | Zmień hasło…                      |
                                  | Sesje (3)…                        |
                                  | Token dla agenta…                 |
                                  | Moje ścieżki…                     |
                                  | Wyloguj                           |
                                  +-----------------------------------+
SESJE · marek.lis
  ta sesja  przeglądarka · Firefox, Linux · 192.0.2.31 · od 08:02     teraz
  5b2d4c60  przeglądarka · Chrome, Windows · 192.0.2.47 · od wczoraj [Zakończ]
  9e01a2c3  agent (token) · 192.0.2.31 · do 20:02                    [Zakończ]
                                             [Zakończ pozostałe sesje]
MOJE ŚCIEŻKI · tylko do pokazywania i kopiowania ścieżek
  Na serwerze             U mnie
  [ /mnt/nas/        ]    [ Y:\          ]                         [Usuń]
  [+ Dodaj]                                                       [Zapisz]
```

**p) "Konta" (Accounts; administrators)** (the temporary password is generated by the server
and shown once; giving one ends the person's sessions; the last administrator cannot be
disabled, removed or lose the role)

```text
KONTA                                        [+ Nowe konto]  [Szukaj      ]
Konto        Nazwa        Role                  Hasło                  Stan
anna.nowak   Anna Nowak   administrator, zapis  ustawione              aktywne
marek.lis    Marek Lis    zapis do magazynu     tymczasowe · do 29.10  aktywne
kasia.wrona  Kasia Wrona  —                     brak                   wyłączone
  […] przy każdym: Role… · Hasło tymczasowe… · Zakończ sesje ·
      Wyłącz / Włącz · Usuń…

HASŁO TYMCZASOWE · marek.lis (widoczne tylko teraz)
  hT4q-9xWm-P2kd-Lr7v   [Kopiuj]
  ważne do 29.10.2026 14:02; przy pierwszym logowaniu trzeba je zmienić;
  sesje marek.lis zostały zakończone
```

**q) "Grupy" (Groups; administrators)** (removing a group takes it out of the projects
shared with it, after a confirmation)

```text
GRUPY                                                     [+ Nowa grupa]
hydro  Dział hydrologii  3: Anna Nowak, Kasia Wrona, …  [Członkowie…] [Usuń…]
gis    Dział GIS         1: Marek Lis                   [Członkowie…] [Usuń…]

CZŁONKOWIE · hydro
  [x] Anna Nowak (anna.nowak)     [ ] Marek Lis (marek.lis)
  [x] Kasia Wrona (kasia.wrona)
  [Anuluj]                                                       [Zapisz]
```

**r) "Udostępnianie" of a project (its owner and administrators)** (opened with
"Udostępnij…" on the project card; people and groups come from `GET /directory`; the folder
rule follows [A-ADR-029](DECISIONS.md#adr-029-store-write-role-and-project-sharing) erratum 2)

```text
UDOSTĘPNIANIE · projekt Raba            właściciel: Kasia Wrona [Przekaż…]
Kto widzi projekt (administratorzy widzą każdy):
  ( ) wszyscy
  ( ) wybrane osoby    [Marek Lis ×] [+ osoba]
  (o) wybrane grupy    [hydro ×] [+ grupa]
  ( ) tylko właściciel
Folder danych własnych:
  [ /mnt/nas/projekty/raba/dane                                    ]
  domyślnie <katalog projektu>/dane (puste pole go przywraca); leży w katalogu
  projektu (administrator może wskazać inny, poza magazynami i folderami innych
  projektów)
                                                      [Anuluj] [Zapisz]
```

**s) "Dziennik działań" (Action log; administrators)** (newest first; a row opens the state
before and after; the export holds the filtered entries; 10.2)

```text
DZIENNIK  [Kto v] [Działanie v] [Wynik v] [od 2026-10-01] [do —] [Eksportuj v]
Kiedy        Kto         Działanie             Obiekt         Wynik   Adres
26.10 14:02  Marek Lis   uruchomił pobieranie  NMT 2025 Raba  ok      192.0.2.31
26.10 14:01  Marek Lis   zalogował się: hasło  —              ok      192.0.2.31
26.10 13:58  —           nieudane logowanie    m.lis          błąd    192.0.2.31
26.10 13:40  Anna Nowak  zmieniła widoczność   projekt Raba   ok      192.0.2.15
26.10 13:39  Kasia Wrona odmowa: pobieranie    zespol         odmowa  192.0.2.22
wpisy 1–50 z 1204 · starsze niż 365 dni są usuwane           [Dalej]
```

### 6.6 Search and filters

Filters (in the panel and in the URL): product; country; horizontal reference system; height
reference system; resolution; data year (range); campaign or release
(label); versions: "bieżące" (current, default), "wszystkie wersje" (all versions), "pełne arkusze" (full sheets)
(`full_sheet/`), "przypięte w projektach" (pinned in projects), "niebieżące i nieprzypięte" (non-current and unpinned);
area (from the map, or a project's: "Obszar projektu", [A-ADR-049](decisions/0049-projects-in-archiwista.md) erratum 5); project ("używane przez" (used by), "nieużywane przez żaden
projekt" (not used by any project)); state ("w porządku" (OK), "brak pliku" (file missing), "bez pliku metadanych" (no sidecar),
"nieczytelny plik metadanych" (unreadable sidecar), "nierozpoznany segment" (unrecognised segment)); supplier and licence; download date.
For IMGW measurements the following are added: station type (water gauge, climatological,
precipitation); variable (stations that have it; it does not limit the coverage columns); year
type (hydrological, calendar — for hydro and meteo, 6.7); active
or historical station; coverage filters separately for the chosen variable (P16):
full years ("Q: ≥ 30") and coverage label ("H: ciągły" (continuous)) — several such
chips are combined with "and", and the lack of one variable does not hide
the others; river — name or hydrographic code (P19, decided
2026-10-17) in two variants: exactly this river (equal
code) or "z dopływami" (with tributaries) (the code starts with the river's code: Raba `2138`
includes Mszanka `21382` and Stradomka `21388`). The river filter works on
the attributes of the station catalogue, so it also covers stations without a location;
the tooltip lists the rivers covered by the filter. The prefix rule is the hierarchy
of hydrographic division codes (MPHP) — a conclusion from the IMGW list, verified by a
test on examples from that list. Coverage filters work only after being
explicitly enabled (P14, 4.8.4).

For all products, **location** is added (4.3, [A-ADR-022](DECISIONS.md#adr-022-data-without-location-catalog-instead-of-the-map)): "w obszarze" (in the area),
"na granicy obszaru" (on the area boundary) (stations), "cały kraj" (whole country), "bez położenia" (no location) (stations without
coordinates, files without a footprint) — with counters; objects without a location
are shown only by the "Katalog" (Catalog) view (6.8).

Search recognises: sheet code PL-1992, PL-2000, TM33 and SM5; TERYT (2, 4,
6 and 7 digits); KU (6 digits); EPSG code; version label (`2025-04-26_82710`);
work ticket number; the beginning of a SHA-256 sum (from 8 characters); file name;
project name and the names of its pin groups; IMGW station code (9 digits), station name
and river name. For advanced users: prefixes `produkt:nmt rok:2023 uklad:2180
projekt:raba`, `stacja:149190310 zmienna:Q rzeka:Raba`, `kodrzeki:2138`
(with tributaries `kodrzeki:2138*`), `polozenie:brak` (every prefix has
a counterpart in the filters).

### 6.7 IMGW stations and series

Rules of the views for IMGW measurements (sketches 6.5 i–l, definitions 4.8; patterns
decided 2026-10-26, M11):

- **Points on the map.** Stations of the area from the `station_points` layer. The
  **shape** of a point says the station type: a water gauge is a triangle, a
  climatological or synoptic station a square, a precipitation post a circle, a groundwater
  station (a bore or a spring, from 0.4.0, 4.8.7) a diamond, brown where the legend and the
  lists show the type without coverage; colour is reserved
  for coverage. The colour and fill say the coverage state of one variable (4.8.4,
  "Wygląd" (Appearance)): "ciągły" green solid, "luki" orange solid, "częściowy" orange
  half fill, "brak danych" grey hollow, "nieznane" grey dashed outline. Label —
  name, and for a water gauge also the river. At low zoom stations form clusters: a
  neutral circle with the number of stations and no coverage colour; a click zooms in,
  or spreads a few stations that cannot be told apart at the deepest zoom (M11). The
  station type and the colour variable ("Kolor punktów" (Point colour))
  are chosen with chips above the panel; "Opad dobowy" (Daily precipitation) combines climatological stations
  and precipitation posts. A point has one colour; its tooltip only names the station
  (name, type and river, code and provider; decided 2026-11-05: the
  labels covered the map, and they are on the card), and the station panel and card
  give the labels of all its variables separately (H, Q, T or precipitation,
  temperature and other variables of the dataset; P16) — a station has no single
  coverage label.
- **A station in the area** is a point inside the area polygon (WGS84 points
  converted to the area's system with the pinned transformation, KA-6). A station
  closer to the boundary than its location uncertainty (4.8.1) has the badge "na granicy obszaru" (on the area boundary),
  and the switch "Uwzględnij stacje na granicy obszaru" (Include stations on the area boundary)
  (default: yes) is always visible. Stations without a location do not end up
  on the map or in the selection silently (P13, [A-ADR-022](DECISIONS.md#adr-022-data-without-location-catalog-instead-of-the-map)): the counter "N bez
  położenia" (N without location) leads to the "Katalog" (Catalog) view (6.8), where they are selected
  by attributes — river and hydrographic code (also with tributaries, P19),
  name, type; the 1° square from the code that intersects the area is there only a
  rough hint.
- **Summary.** The "Lista" (List) of the "Katalog", the default (M3): station, river, type, and for each variable of the
  dataset separately the coverage label and full years (P16), series badge;
  sorting along rivers (hydrographic code and the order of the provider's list) or by
  name. "Oś czasu" (the Timeline) of stations is a tab of the
  "Katalog" (Catalog) next to the "Lista" (List), one click away (M3, M11; sketch 6.5 j):
  a row is a station that expands into its variable rows, a cell is a year whose colour
  saturation is the share of units with a value (full, fraction, none; unknown as in
  4.8.4), tooltip with the label and the longest gap; below the axis a bar
  of archives in the store and the publication dates of the latest annual volumes. The rows
  cover all stations, also those with gaps and without data (P14). "Wachlarz"
  (the Fan) does not apply to stations (they are not year layers), and the "Katalog" (Catalog) view shows them as
  a list, also without a location (6.8; the "Karty" (Cards) are for products with a footprint, M5).
- **Year type (P15, decided 2026-10-17).** The switch
  "lata hydrologiczne / kalendarzowe" (hydrological / calendar years) is available for hydro and meteo
  data. Default: hydro — hydrological (like the archives, IMGW characteristics
  and Hydrolog), meteo — calendar (like the archives). The choice is
  remembered separately for hydro and meteo data in the person's preferences
  (the state database, 4.3; the owner's in local mode, 9.2) and applies in
  all views until the next change; the `year_type` parameter in the URL
  takes precedence (the link opens the same view), but does not change the
  remembered choice. In a mixed view (comparison of hydro and meteo
  stations, "Pokaż wszystko" (Show everything)) one year type applies — the choice
  remembered for hydro. Exception: half-year and annual characteristics
  stay in hydrological years (4.8.2). The change recalculates labels
  from the gap lists, without reading the series, and headers always show
  the convention: "r.h. 2024 (2023.11.01–2024.10.31)" or "2024
  (kalendarzowy)"; the set (8.4) and the CSV export (IMGW-12) record the year
  type. The switch stands in the filter bar of the "Katalog" (Catalog) and in the header of the
  station card (M11); the map and the comparison follow the choice in effect.
- **Station card** (6.5 k): the year-type switch in its header (M11); metadata (code, type, river and hydrographic
  code, year of establishment, gauge zero elevation, river
  kilometre), location with source, catalogue date and uncertainty or the reason
  for the missing location, coverage
  of each variable separately (label, full years, longest gap; no
  aggregate station label, P16), chart, versions of series and input archives
  (`sha256`, `ETag`, `Last-Modified`), the lines of the provider's terms in a strip at the card's foot (6.7, "Licence")
  and the link "Strona stacji IMGW" (IMGW station page) (`https://hydro.imgw.pl/#/station/hydro/<code>`
  — a plain link, no background requests). Actions: "Kopiuj ścieżkę pliku" (Copy file path),
  "Polecenie Obserwatora" (Obserwator command), "Sprawdź aktualność" (Check freshness),
  "Porównaj z…" (Compare with…), "Dodaj do projektu…" (Add to project…; a pin group, [A-ADR-049](decisions/0049-projects-in-archiwista.md)), "Dodaj do zestawu" (Add to set);
  beside a daily or annual chart "Kopiuj do Hydrologa" and "Plik przekazania" hand the series to Hydrolog (`nogat-handoff/1`, [A-ADR-052](decisions/0052-station-series-to-hydrolog.md)).
- **Chart.** One variable or two with different units (two axes);
  range by selection. By default the chart shows the whole available period
  simplified (M11). The server returns at most 2,000 points per series:
  for a longer range min/avg/max in intervals with the note
  "wykres uproszczony: … z 14 dni" (simplified chart: … from 14 days), after zooming in daily values. A gap
  (as the variable's label counts it, 4.8.4) = a break in the line plus a grey band over its time, never interpolation; the aggregate precipitation sum has a separate
  marker; extremes from half-year and annual characteristics (`polr_*`)
  are points with a date — values published by IMGW, not calculated by
  Archiwista. Aggregation serves only display (like previews, 5.7)
  and never goes into a set or the store.
- **Monthly and annual charts ([A-ADR-051](decisions/0051-monthly-and-annual-charts.md)).** The card names the charts its series give
  (`charts` of `GET /stations/{code}`): days first, then months, then the annual
  chart of the half-year characteristics, chosen by the series chips ("dobowe",
  "miesięczne", "Roczne (z charakterystyk półrocznych)"); the tab opens on the first. A
  monthly series is drawn per quantity (H, Q, T): the monthly mean as the line and the
  band from the monthly minimum to the maximum, all three as IMGW published them; a
  longer range takes per interval the least minimum, the mean of the means and the
  greatest maximum. The annual chart draws per hydrological year the maximum (the
  greater of the winter and summer maxima, a solid line) and the minimum (the lesser
  of their minima, a dashed line) with the dates, half and occurrences of the half that
  holds each in the tooltip; a year with one half only shows that half's value as a
  hollow point with "niepełny rok: brak półrocza zimowego" (or "letniego"), a year
  with neither half is a gap. Archiwista finds these two values for display, says so
  in the chart's note ("roczne maksimum i minimum wyznaczone z charakterystyk półrocznych IMGW-PIB") and stores none of them; the chart numbers
  hydrological years only, which the card says beside its year-type switch. A station
  with none of the three charts shows "Stacja nie ma szeregu, który można narysować na
  wykresie".
- **Station comparison.** 2–5 stations, one variable, a common time axis
  and year type: one chart panel per station, stacked one above another with a shared
  time axis (not lines overlaid in one chart; M11), each with its gaps as in the chart; below them
  a table of facts (period, gaps, full years, location source). No statistics or correlations (1.3).
- **Linking with spatial data.** An area from a file — e.g. a catchment
  boundary from Hydrograf (`zlewnia.gpkg`, EPSG:2180) — selects Kartograf's
  data and IMGW stations at the same time: "Pokaż wszystko" (Show everything) (UC-02) shows
  the slots and stations of the area, and the set (8.4) combines the layers of both producers
  with the lines of both providers' terms (4.8.5). Optionally, later (M11 did not decide it): a common timeline of the years of
  NMT flights and series coverage.
- **Licence.** The lines the providers' terms require (4.8.5, 4.8.6; [A-ADR-055](decisions/0055-provider-attribution.md) and its
  erratum 1) stand in one strip of Nogat's kit (`<nogat-sources>`, Nogat DEV-20.5) per view or
  card, at the foot of its data: 12 px, muted, on screen only S, P, PS, PP and CK ("Źródło:
  ČHMÚ, CC BY 4.0", with "ČHMÚ" and "CC BY 4.0" linked), each once, then "Źródła i warunki"
  (Sources and terms), which opens the dialog "Źródła danych i warunki korzystania" (Data
  sources and terms of use) with every line (M, C and CP too) and the links to the terms (RD, RH, RK),
  addresses as links, and at its end "Kopiuj atrybucję" (Copy attribution: every line, one per
  line); Esc closes the dialog only. The strip stands at the foot of the station card (with the
  lines of its chart, which has none of its own), under the station comparison's facts, under
  the map, under the "Katalog" (Catalog) lists (the lines of the pages read and of the map
  beside, merged) and under the list of "Projekty" (Projects: the lines of the data the listed
  projects and the chosen one pin, merged); an answer without lines shows none.
- **ČHMÚ stations (from v0.6, 4.8.6).** The same views and rules; the point, row
  and card have a supplier badge ("IMGW-PIB", "ČHMÚ" — the display names
  for the identifiers `IMGW` and `CHMU`), the "Dostawca" (Supplier) filter works in the map
  and the "Katalog" (Catalog), and the comparison combines stations of both suppliers on a
  common timeline. "Sprawdź aktualność" (Check freshness) and "Pobierz archiwa…" (Download archives…) for ČHMÚ
  stations cover only the selected stations (archives per station). The result of the
  check distinguishes "nowy plik u źródła" (new file at the source) (`missing`, to be downloaded)
  and "nieopublikowany" (unpublished) (grey, neutral text without a warning icon,
  not counted as problems or job errors; a separate counter, e.g.
  "12 plików nieopublikowanych przez ČHMÚ" (12 files not published by ČHMÚ)).

### 6.8 Catalog: data without a location

The "Katalog" (Catalog) is the second, non-spatial way of presenting data (P13,
decided 2026-10-17; [A-ADR-022](DECISIONS.md#adr-022-data-without-location-catalog-instead-of-the-map)). The map shows only objects
with a location (4.3); the "Katalog" shows all objects of the selected
product or dataset, including those without a location, and applies to every producer
and product, not only IMGW (sketches 6.5 d, m).

- **Entry.** The "Katalog" navigation item (6.2), the "Katalog" mode
  in the "Mapa" (Map) (the same state: product, area, filters, URL), the counter
  "N bez położenia" (N without location) or "N bez obrysu" (N without footprint) on the map (it opens the "Katalog" with the same product and filters
  and with the "bez położenia" (without location) group expanded), search (`Ctrl+K`).
- **Scope.** With an area or without one. With an area, the result is divided into the groups
  from 4.3 (item 3): "w obszarze" (in the area), "na granicy obszaru" (on the area boundary), "cały kraj" (whole country), "bez
  położenia" (without location), each with a counter in its heading,
  and objects without a location are never assigned to an area. "Bez położenia" is
  the last group of the list and collapsible; it is collapsed by default when the area has
  many located objects, and the map counter opens it expanded (M5). Without
  an area, all objects of the product or dataset.
- **Search and filters** as in 6.6 (chips, URL), including filters
  independent of geometry: name, code and identifier (station code, sheet code,
  TERYT, version label), river and hydrographic code (with tributaries, P19),
  country, product and variant, state, project; for stations also type,
  variable, label and full years of the indicated variable (P16), active or
  historical.
- **Layout.** "Lista" (List) (rows with sorting, virtualized, the goal from 4.5) is
  the default for every producer. "Karty" (Cards) (sketch 6.5 d) is an option only for
  products with a footprint or a thumbnail (Kartograf rasters), and the choice is
  remembered per product kind (M5). A card shows the year, the thumbnail from the
  previews when the data is local (otherwise a sheet schema), the coverage label, the
  formats, the sheet count and size, and the store badge. Columns: name, identifier,
  producer and product with the variant in plain words (resolution and height system,
  e.g. "1 m · EVRF2007", "1 m · Kronsztadt 86"; nothing for a product without
  variants: a store segment is one variant and keeps its own current version, so one
  sheet in three variants is three rows), location (source or reason for absence with a hint,
  4.3), coverage labels separately for each variable (in the "Lista" consecutive
  variable rows, in the "Karty" a list of variables; P16) and store badge,
  current version. Stations are
  sorted along rivers (hydrographic code and the order of the provider's list) or by name,
  other objects by name or identifier.
- **Actions** as on the map: "Karta pliku" (File card), "Karta
  stacji" (Station card), "Pokaż na mapie" (Show on map) (only with a location), "Porównaj z…" (Compare with…),
  "Pobierz…" (Download…), "Dodaj do projektu…" (Add to project…) (stations without a location only explicitly,
  [A-ADR-023](DECISIONS.md#adr-023-imgw-data-in-projects-the-imgwtools-manifest)), "Dodaj do zestawu" (Add to set). In a set (8.4), objects without a location
  are tables without geometry (e.g. a station CSV with the reason for the missing location),
  not map layers.
- **Completing a station's location.** Obserwator builds a new version of the station
  catalog with the user's coordinates file offline, with its own command in its data root
  (`location_source = "user"`, 4.8.1, IMGW-9; [A-ADR-056](decisions/0056-obserwator-raw-and-data-roots.md): Archiwista runs only `store sync`);
  Archiwista does not write coordinates itself. A station
  with a location from the new version appears on the map after reindexing.

## 7. Assistant (chat agent)

### 7.1 Purpose and limits

The Assistant lets the user order data preparation with a sentence in Polish ("NMT 1 m
i ortofotomapa dla zaznaczonego obszaru z najnowszego pełnego roku, dodaj
do projektu Raba", "przygotuj przepływy dobowe dla stacji w tej zlewni").
It is a second route to the same operations as the interface: it uses only
the Archiwista API, and through it the producers' APIs, Kartograf and Obserwator
([A-ADR-011](DECISIONS.md#adr-011-server-side-assistant-with-human-confirmation), [A-ADR-019](DECISIONS.md#adr-019-two-store-producers-kartograf-and-imgwtools)).

Permission limits (hard, enforced by the server, not by the content of
the prompt):

- **It downloads, re-pins and saves nothing without confirmation.**
  The Assistant can only read and prepare a proposal; execution requires
  a human to click "Zatwierdź i uruchom" (Approve and run).
- **It deletes nothing**: there is no such tool (Archiwista deletes nothing).
- **It does not change settings, stores or manifests directly**, does not read
  file contents or arbitrary paths, and does not run system commands.
- **Disabled by default:** it works only after a model provider is selected
  in "Ustawienia" (Settings) (7.6).
- **It calculates nothing:** it prepares data and commands for Hydrolog
  and Retman, but does not compute statistics or hydrological indicators (1.3;
  decided 2026-10-17, section 15, P17).

### 7.2 Flow

```mermaid
sequenceDiagram
  actor U as User
  participant UI as Interface (panel "Asystent" (Assistant))
  participant AS as Assistant (server)
  participant M as Model provider
  participant API as Archiwista services
  participant J as Background jobs (Kartograf, Obserwator)
  U->>UI: command + view context (area, product, filters)
  UI->>AS: message (SSE in response)
  loop read-only tools
    AS->>M: conversation + tool definitions
    M-->>AS: tool call
    AS->>API: e.g. check_availability, plan_command
    API-->>AS: result (concise)
  end
  AS->>API: propose_actions
  API-->>UI: proposal card + unit highlighting on the map
  U->>UI: "Zatwierdź i uruchom" (Approve and run) (or change / reject)
  UI->>API: execute proposal (user's CSRF token)
  API->>J: background jobs
  J-->>UI: progress on the map and in "Zadania" (Jobs)
  AS->>API: get_job (after completion)
  AS-->>UI: result summary
```

The Assistant runs on the server, not in the browser: API keys stay on the
server side, and the tools are the same service-layer operations as the
HTTP API (section 9). Each message carries a **view context**: the area
(GeoJSON, surface area, countries), product, active variant and year, filters,
shown as a badge in the message field ("Kontekst: Kraków · NMT ·
2023"), which can be unpinned.

### 7.3 Tools

| Tool | What it does | Kind |
|---|---|---|
| `get_view_context` | current area, product, variant, filters, visible layers | read |
| `list_products` | products, countries, descriptions and options (command catalog, KB-1, IMGW-11) | read |
| `find_units` | units by name or code: municipality, county, KU (KB-7) | read |
| `search_store` | search in the index with filters (like `GET /api/v1/slots`) | read |
| `get_slot`, `get_version` | file card: versions, metadata, pins | read |
| `list_projects`, `get_project` | projects, pin groups, pins, state (no network) | read |
| `find_stations` | stations of an area or by attributes (river and hydrographic code with tributaries, P19): type, variable, years, coverage labels separately for each variable of the station (P16), location and its source or the reason for its absence; always with a counter of stations without a location (like `GET /stations`) | read |
| `get_station` | station card: metadata, coverage of each variable separately, versions of series and archives, the lines of the provider's terms (`attribution`, `terms_notice`, 4.8.5) | read |
| `get_series_coverage` | coverage of a station's variables by year from the index; without archives: "unknown" and a plan to download them | read |
| `check_availability` | availability at the source for an area; for IMGW datasets, published years and publication dates | read with network (limit per turn, can be disabled) |
| `plan_command` | plan of a producer command (`check_command` KB-5, `check_store` IMGW-5): units or files, local, to download, size | read with network |
| `validate_command`, `format_command` | validation without network and command text (KB-3, KB-4, IMGW-11) | read |
| `get_job`, `list_jobs` | state and result of background jobs | read |
| `show_on_map`, `open_view` | highlighting units or an area, zooming, opening a view or a file card | interface effect (no data changes) |
| `propose_actions` | proposal: a list of actions (download, Kartograf or IMGW project job, re-pinning, merging, set) | proposal, requires confirmation |

Executing a proposal is not an Assistant tool. The server accepts it
only from the interface, with the CSRF token of the user's session (section 10.1);
in team mode, with the permissions of the person who approves.

The set of tools depends on the available sources ([A-ADR-024](DECISIONS.md#adr-024-data-sources-as-plugins-kartograf-required-imgwtools-optional), 5.8): without Obserwator
installed, the Assistant gets no IMGW tools (`find_stations`, `get_station`,
`get_series_coverage` or the IMGW variants of the other tools), and its description contains
only the available sources; a query about IMGW data ends with a hint that the Obserwator
source is unavailable and how to install it, without any attempt to work around it.

### 7.4 Proposal and confirmation

A proposal is data, not model text: a list of actions, and for each
a producer command (`producer`, `command`, `options`), the store,
an optional project and project job name, a plan summary
(`check_command` or `check_store`: units or files, how many local,
how many to download, estimated size), warnings (producers' messages)
and the total of everything. The proposal card in the chat and the highlighting on the map
are built from this data, so what the human sees is exactly what
will be executed.

- The user can deselect some of the actions, change options (a form as
  in "Pobierz…"), or reject the proposal.
- Before execution, Archiwista validates the commands again
  (`validate_command`) and, when the plan is older than 15 minutes, checks
  it again; it shows the differences before the start.
- The proposal specifies the file format for each variant download
  (`format` in the command options); the Assistant proposes the default raster
  format (ASC, GeoTIFF), and another only on explicit request, and writes
  "wariant" (variant) in the sense of 6.4 (as in "Pobierz…").
- Large actions (by default over 5 GB or over 500 files) require
  additional confirmation ("Rozumiem: ok. 12 GB"). Kartograf's limits
  (e.g. collection: 100 files and 10 GB per job) apply unchanged.
- A proposal expires after 24 h; once executed, it becomes ordinary background jobs
  (visible in "Zadania" (Jobs) and on the map), and the Assistant receives their result
  and summarizes it in the conversation.

### 7.5 Panel sketch

**Layout ([A-ADR-018](DECISIONS.md#adr-018-interface-patterns-after-the-mockup-chat-stack-previews), decided 2026-10-17):** on a computer the chat
is a **pinned side panel**: the map narrows instead of being covered;
the panel is neither a floating window nor a bottom drawer. On a phone the chat is a
**drawer** that slides onto the screen. The content (conversation, proposal card, command
field) is the same in both layouts.

```text
Komputer: mapa | panel „Zestawienie” | przypięty „Asystent” (mapa węższa)
Telefon:  mapa pełna szerokość; „Asystent” jako szuflada wysuwana od dołu

ASYSTENT                                          [Nowa rozmowa] [x]
Ty: NMT 1 m dla zaznaczonego obszaru z najnowszego pełnego roku,
    dodaj do projektu Raba.
Asystent: Rok 2025 jest „pełne” (12 arkuszy, PL-1992, EVRF2007);
    2023 też pełne, ale z 2 kampanii. Proponuję:
  +---------------------------------------------------------------+
  | PROPOZYCJA (wygasa za 24 h)                                   |
  | [x] Pobierz NMT 1 m · EVRF2007 · 2025 — 12 ark., 0 lokalnie,  |
  |     ok. 455 MB do magazynu Zespół                             |
  |     kartograf elevation download --product nmt --country pl   |
  |     --bbox ... --resolution 1m --vertical-crs EVRF2007        |
  |     --year 2025 --sheet-system 1992                           |
  | [x] Dodaj zadanie projektu Raba: „teren-2025”                 |
  | Razem: 12 plików, ok. 455 MB                                  |
  |                       [Zmień] [Odrzuć] [Zatwierdź i uruchom]  |
  +---------------------------------------------------------------+
[Kontekst: Kraków · NMT x]  Napisz polecenie...                 [Wyślij]
Zużycie w tym miesiącu: 41 tys. tokenów (ok. 0,30 USD z 20 USD)
```

### 7.6 Model provider

Configurable in "Ustawienia" (Settings) (a TOML file); the default is `none` (panel
disabled):

```toml
[assistant]
provider = "none"            # none | anthropic | openai | openai_compatible
model = ""                   # provider's model name
base_url = ""                # openai_compatible: e.g. http://localhost:11434/v1 (Ollama)
api_key_env = ""             # NAME of the environment variable holding the key, never the key itself
allow_source_checks = true   # the assistant may check availability at the source
monthly_budget = 20.0        # monthly cost limit in the price list's currency; once exceeded the assistant refuses
price_input_per_mtok = 0.0   # price list entered by the user (Archiwista does not guess prices)
price_output_per_mtok = 0.0
```

Adapters: Anthropic Messages API, OpenAI Chat Completions and any server
compatible with it (Ollama, vLLM, llama.cpp — local models). Requirements for the
model: tool calling, a context of at least 32k tokens,
good Polish. The list of tested models with evaluation results (7.10)
is in the user documentation — the set changes faster than the spec.

### 7.7 Privacy

- **What goes to the provider:** user messages, descriptions of tools
  and products, tool results — store metadata (products, units,
  labels, dates, sizes), the area (coordinates), names of projects and project
  jobs, **relative** paths within the store (`<store>/nmt/…`).
- **What never goes:** the content of data files, absolute paths
  (home directories, server names), keys and credentials,
  job logs.
- **IMGW series values** are data content — they do not go to the provider;
  the assistant sees only station metadata and coverage (labels, years, gaps).
- **The area of interest may be confidential** (e.g. a client's plans): the first
  run of the assistant shows what is sent and where; for confidential
  projects a local model is recommended (nothing leaves the computer or the
  local network).
- **Conversation history** is kept locally in the index (90 days by default), with "Usuń
  rozmowę" (Delete conversation) and "Eksportuj" (Export); in a team — separately for each person.
- Archiwista sends no telemetry.

### 7.8 Costs

- A token counter per message, conversation and month (from the provider's
  usage fields) and an estimated cost based on a price list entered by the user.
- Monthly limit: once it is exceeded, the assistant refuses with a clear
  message until the start of the next month (or until the limit is changed).
- Savings built into the tools: concise results (summaries,
  paging, at most 50 rows), prompt cache at providers
  that have one, shortening the older part of the conversation, no background
  work by the assistant at all — it acts only after a user message.
- Checks at the source cost no money, but they load public
  services: the per-turn limit (7.9) and Kartograf's cache.

### 7.9 Assistant security

- **Prompt injection** through data (sidecar fields, attributes, project
  names) cannot break anything: the assistant has no executing tools,
  and a proposal is approved by a human on the basis of structured data.
- **Per-turn limits:** up to 20 tool calls, up to 5 checks at the source,
  up to 2 minutes; after exceeding them the assistant ends the turn and says why.
- **Log:** every tool call (name, argument digest,
  result size, time) is visible in "Szczegóły rozmowy" (Conversation details).

### 7.10 Quality

Evaluation set: at least 30 commands in Polish (area, product,
year, project, border region, merging, ambiguous and hostile commands;
from v1.2 also at least 5 about IMGW data: stations in a catchment, variable,
years, purpose of use) on a test store with recorded responses of
producers; expected proposals (commands and options) are compared
automatically. In the offline gate — recorded model responses
(deterministically); live — when the model or the prompt changes. Criteria
for v1.2: at least 80% correct proposals on the reference model and zero
executions without confirmation (also for hostile commands).

### 7.11 Example: daily flows for stations in a catchment (from v1.2)

Ola (area: the boundary of the Raba catchment from a Hydrograf file) writes: "Przygotuj
przepływy dobowe dla stacji w tej zlewni". The course (station names from the IMGW
list, illustrative numbers, Obserwator commands — proposals from 12.7):

1. `get_view_context` — the area and the current product.
2. `find_stations(area, product="hydro_daily", variable="Q")` — 9 stations
   with coverage labels (all of them, including those with gaps, P14) and a count of stations
   without a location; when the archives are not in the store — "nieznane".
3. `check_availability(product="hydro_daily")` — published years
   1951–2025, the 2025 year published 2026.08.31.
4. `plan_command(producer="obserwator", command="store sync", …)` — 867
   files: 720 in the store, 147 to download (about 30 MB); Obserwator builds
   the dataset's series from them offline in its data root ([A-ADR-056](decisions/0056-obserwator-raw-and-data-roots.md)).
5. `propose_actions` — a proposal card: (1) synchronisation of archives
   (the series follow from Obserwator), (2) a pin group "przeplywy" in the Raba project (the dataset's
   series version and its archives for 9 stations as a list of codes, Q, hydrological years;
   [A-ADR-049](decisions/0049-projects-in-archiwista.md)), (3) the export "raba-przeplywy" with CSV flows of the 9 stations
   (Obserwator export), a station layer and the attributions of its `README.txt`; warnings:
   "Mszana Dolna: dane od 1972", "Stróża: luki 3%", "Dobczyce: tylko H",
   "r.h. 2025 opublikowany 2026.08.31" and the Obserwator message about the purpose of use
   of the data; stations highlighted on the map.
6. After "Zatwierdź i uruchom" (Approve and run) — Obserwator background jobs; the assistant summarises
   the result and points to the CSV files as input for Hydrolog (`daily_values`,
   `dates`), but calculates nothing.

Clarifying questions: Q or H, the range of years (full by default), what to do with
stations on the border of the area and without a location (the latter only explicitly, by
river or hydrographic code — 6.8). The assistant does not skip stations with gaps:
each goes into the proposal with a coverage label (P14), and the choice
is saved in the pin group of the project ([A-ADR-049](decisions/0049-projects-in-archiwista.md)). **Decided
2026-10-17 (section 15, P17):** calculations — characteristic flows,
frequency analysis, low flows — are done by Hydrolog or Retman; the Archiwista
assistant only prepares data and commands.

## 8. Merging data

Four modes of "preparation for merging" (decided
2026-10-17): sheet mosaic, PL + CZ set-up,
a set for a project and QGIS, version comparison. Each is described in the same way: input, result,
where it is saved, the result sidecar, limitations, what Kartograf already provides,
what must be added and where to implement it.

### 8.1 Common principles

- **L1. Input = specific versions** (`versions/…` and `sha256`), never
  standard paths: a link may jump to a newer flight, and the result
  would then silently change its content. A selection from the interface (a year from the summary,
  a selection, a pin group of a project) is expanded to the list of versions shown
  in the plan.
- **L2. No silent substitutions.** Different horizontal systems, resolutions,
  height systems or data types are an error with an explanation or an explicit choice
  by the user (result system, resolution, resampling method), which
  goes into the result sidecar.
- **L3. Only pinned transformations** (ADR-022, ADR-024, ADR-027):
  an operation with accuracy, enforced on GDAL, described in the `transform`
  of the sidecar; no safe operation = an error before the calculations.
- **L4. `nodata` is carried over, never zero.** A pixel without data in the source
  remains without data in the result.
- **L5. A data result (raster, vector) = a derived product in the Kartograf
  store**: a version with a `kartograf-meta/1` sidecar, `extra.derived`
  (the operation name) and a list of inputs `extra.source_files[]` (`name`, `file` —
  the version path, `sha256`, `label`) — exactly like HSG (ADR-036 D33).
  The same list of inputs and parameters = the same version (`reused`), so a result
  computed once serves the whole team.
- **L6. A packaging result** (QGIS project, list of paths, VRT wrappers) is
  a set directory in the project: not data, without versions, rebuildable from the project
  file (8.4).
- **L7. Plan before calculation:** every merging operation has a `check_*`
  twin (ADR-037 Z2) — inputs, grid and result system, size,
  warnings — without computing; Archiwista shows it in the "Okno planu" (Plan window).
- **L8. Reproducibility in the project:** a merging operation is a Kartograf
  command, so its run through the plan window can be pinned in a project as a group of
  origin `plan` ([A-ADR-049](decisions/0049-projects-in-archiwista.md)), with its result pinned like any version and its inputs named by
  the result's sidecar (`extra.source_files`) — like `soil hsg`.

Proposed names in Kartograf (the final ones will be set by a Kartograf ADR): commands
in data groups, like `soil hsg` (ADR-039: groups by data type) —
`kartograf elevation mosaic` and `kartograf imagery mosaic` (`build_mosaic`
/ `check_mosaic`), `kartograf elevation cross-border`
(`build_cross_border` / `check_cross_border`), `kartograf elevation compare`
(`compare_versions` / `check_compare`). The input is a data selection (the same
options as for download — Kartograf fetches missing versions like HSG, and the selection
expands to the specific versions saved in `source_files`, L1) or
an explicit list of versions (what the user selected in Archiwista).

### 8.2 Mode 1: mosaic (a set of rasters from many sheets)

**Input.** Versions of a single raster product (NMT, NMPT, orthophotomap,
true ortho, intensity, TIFF maps) from one segment, and, once reprojection is
added, also from segments that differ only in the sheet layout
(PL-2000 zones; CZ: SM5 sheets in EPSG:5514 and TM33 tiles in EPSG:3045).
Sources of the selection: a year row from the "Katalog" (Catalog),
a selection on the map or in the "Katalog",
the pins of a project's group.
Choosing a variant from the "Katalog" (Catalog) ([A-ADR-017](DECISIONS.md#adr-017-grouped-variants-without-file-format)) expands to
versions in a single format: by default a raster format ready for mosaicking (ASC,
GeoTIFF), and when the variant has several such formats, the one chosen in the plan.
The mosaic does not accept non-raster formats (e.g. ASCII-NMT, archives);
mixing formats in one input is an error (L2), because an explicit choice of
format is part of the plan.

**Result.** To choose from:

- **VRT** (default for large areas): a small XML file referring to the
  version files by relative paths, with an explicit CRS and `nodata` (ASC
  does not carry them); no copy of the data, ready immediately.
- **GeoTIFF (COG) on a common grid:** a single file, optionally cropped to the
  area, DEFLATE compression with a predictor, the data type of the inputs,
  explicit `nodata` (NMT: −9999).

Explicit parameters: the result CRS (by default the CRS of the inputs, when there is one),
resolution (by default that of the inputs; changed only together with a method: bilinear for
heights, nearest neighbour for classes and images), overlap rule (sheets
of a single selection do not overlap; with overlapping inputs, the
newest campaign wins, with a list in the sidecar, or an error).

**Where it is saved.** In the store, as a derived product (L5). The proposed
segment follows rule 10 (operation token before the height system):
`nmt/pl_1992_0.5m_mosaic_evrf2007/bbox/561000_239000_573000_249000.tif`
(or `.vrt`); the file's CRS comes from the sidecar, as in the `bbox/` of cutouts. Version:
a label from the inputs (the year, when all are from one year, otherwise the range of years),
`<sha8>` from the content. A VRT in the store refers to versions of the same
store, so it moves together with it (`rsync -aH`).

**Result sidecar** (example):

```json
{
  "dataset": "pl.gugik.nmt_0_5m",
  "country": "PL",
  "product": "nmt",
  "provider": "GUGiK",
  "horizontal_crs": "EPSG:2180",
  "vertical_crs": "EPSG:9651",
  "vertical_source": "native",
  "resolution": "0.5m",
  "nodata": -9999.0,
  "request": {"bbox": [561000.0, 239000.0, 573000.0, 249000.0],
              "bbox_crs": "EPSG:2180", "year": 2023, "format": "tif"},
  "transform": null,
  "extra": {
    "derived": "mosaic",
    "source_files": [
      {"name": "M-34-64-D-d-1-4-1",
       "file": "nmt/pl_1992_0.5m_evrf2007/versions/M-34/64/D/d/1/4/1/2023-05-02_80011_ab12cd34/M-34-64-D-d-1-4-1.asc",
       "sha256": "ab12cd34…", "label": "2023-05-02_80011"}
    ],
    "version": {"label": "2023", "label_source": "inputs"}
  },
  "license": {"id": "PL-PGiK-40a", "attribution": "…", "url": "https://www.geoportal.gov.pl"},
  "sha256": "…", "size_bytes": 0, "schema": "kartograf-meta/1"
}
```

**Limitations.**

- Different horizontal CRSs → reprojection with a pinned operation (L3), only
  in Kartograf; without it, an error with a list of CRS groups.
- Different resolutions (e.g. 0.5 m and 1 m) → error, unless the user
  chooses a resolution and a method.
- **Different height systems (EVRF2007 and KRON86, Bpv and EVRF2007) → always
  an error.** Kartograf does not convert heights when combining; the hint
  points to the command for downloading the right variant.
- Different campaigns and years are allowed, but the result lists them (sidecar,
  plan), and the interface warns about possible seams (different flight dates, different
  colours of orthophotomaps).
- RGB orthophotomap: `mosaic_and_crop` with `dtype` wraps only single-band
  rasters — an RGB mosaic without a type change.
- GUGiK archives (TBD, TIN, XYZ, DXF…) and ZIP files are not grid rasters —
  outside the mode.
- Size: an estimate before computing (pixels × type); above 2 GB
  a warning and a proposal to use VRT.
- A sheet published in a CRS other than the one implied by the sheet code (E17): the truth
  is the sidecar's `horizontal_crs` (Kartograf checks this).

**What Kartograf already provides.** `mosaic_and_crop` (public, stable since
0.7.1: the same CRS and resolution, `nodata` carried over, explicit `dtype`,
sources opened one at a time — over 1,200 sheets) and `check_source_grid`
(sources outside the grid of the majority); the cutout `cutout=True` (a single GeoTIFF
of the area straight from the source — WCS 1 m PL, ImageServer CZ, orthophotomap
Standard/High) — often better than a mosaic when specific
flights are not needed, nor a resolution other than 1 m; internally `warp_to_grid`
and `PinnedTransform` (ADR-027).

**What needs to be added (KE).** `build_mosaic` / `check_mosaic` with writing of the version
and sidecar (L5), pinned reprojection and VRT writing; CLI commands; entries
in `kartograf/project/commands.py`.

**Where to implement.** Computation, reprojection, writing and the sidecar —
Kartograf. Choosing inputs, the plan, running as a background job, preview of the result —
Archiwista.

### 8.3 Mode 2: PL + CZ summary

Kartograf deliberately does not merge data from two countries (ARCH 1: separate files
and sidecars per country linked by `extra.parent_request`; merging into one
surface is R6 in Kartograf's backlog — as KF it blocks v0.6, 12.5).

**Input.** PL and CZ files of the same kind for a border area,
usually from a single `country="auto"` job (shared `parent_request`), e.g.
a PL NMT 1 m cutout and a DMR 5G 2 m cutout in the same `horizontal_crs`;
or vectors: PRG and RUIAN boundaries, BDOT10k and ZABAGED.

**Result.** Two variants:

- **"Zestawienie bez scalania" (Summary without merging)** (from v0.6, no changes in Kartograf): PL
  and CZ files together on the map and in the catalog (the `parent_request` group), a
  consistency check (CRSs, resolutions, vertical datum, dates) with a hint about the missing
  download (e.g. CZ in EVRF2007: `--vertical-crs pl=EVRF2007,cz=EVRF2007`);
  from v1.1 export to a QGIS set (8.4) with the groups "PL" and "CZ" and
  the attributions of both providers. Vectors always use this variant: the attribute
  schemas of PRG and RUIAN (BDOT10k and ZABAGED) differ, and their harmonisation
  is outside the scope of v1.0.
- **"Scalona powierzchnia" (Merged surface)** (from v0.6; Kartograf R6 = KF): a single raster on a common
  grid in a CRS chosen by the user (e.g. EPSG:2180, 5514, 3045),
  a common resolution chosen explicitly with a method, heights in EVRF2007 on
  both sides, a contact rule: PL data on PL territory (PRG land mask, as
  in the PL cutout), CZ data on CZ territory, and in the contact strip the
  territory's country takes precedence; a report of differences at the contact (mean, deviation, length
  of the contact).

**Where it is saved.** The set — the set directory (8.4). The merged surface —
the store, a derived product; proposed segment: `nmt/pl-cz_2180_1m_evrf2007/
bbox/<coords>.tif` (country `pl-cz`, the result CRS as a token like
`--horizontal-crs EPSG:3045 -> 3045`, rule 10).

**Result sidecar.** As in 8.2, and additionally: inputs from both countries
in `source_files`, `transform` with a description of each pinned operation
(S-JTSK → ETRS89: EPSG:1622/1623, nominally 1.0 m — ADR-024 errata 2),
`extra.parent_request` of the input job, the contact rule and the statistics
of differences. The value of the `country` field for a two-country result will be set by an ADR
of Kartograf.

**Limitations.**

- Vertical: only one family of height system (EVRF2007 on both sides;
  the PL realisation `EPSG:9651` and the CZ realisation `EPSG:5621` — the difference between realisations is described
  in the sidecar); Bpv with EVRF2007 → an error with a hint to download CZ
  in EVRF2007 (the Bpv → EVRF2007 conversion is done by Kartograf at download).
- PL and CZ resolutions are usually different (1 m and 2 m or 5 m) — choosing
  a resolution and a method is mandatory.
- Measurement dates on both sides differ; the contact report shows the scale
  of the differences.
- CUZK fills the area beyond the border with zeros (ADR-022), and 0 m looks like
  sea level — merging relies on `nodata` from the sidecar and the territory mask,
  and never treats a zero from outside the country as data (L4).
- The accuracy of the S-JTSK transformation, about 1 m, goes into the result's sidecar.

**What Kartograf already provides.** Separate files per country with explicit CRSs
of both axes, `nodata`, a description of the operation with its accuracy and a shared
`parent_request` (ARCH 1: "Kartograf provides everything such
merging requires"); `--country auto --cutout --horizontal-crs` gives both
cutouts in one CRS; the PRG land mask of the PL cutout; live measurement of the contact
(ARCH 4.6).

**What needs to be added (KF).** `build_cross_border` / `check_cross_border`
(backlog R6 and `harmonize_dem`, both already described in Kartograf as
API candidates) with the contact rule, vertical checking and the report.

**Where to implement.** Merging — Kartograf. Grouping by
`parent_request`, the consistency check with a hint, the plan and a background job
(v0.6), and the set without merging (v1.1) — Archiwista.

### 8.4 Mode 3: the exports of a project (category folders and `README.txt`; QGIS from v1.1)

Decided 2026-10-31 (D6, [A-ADR-049](decisions/0049-projects-in-archiwista.md) decision 13 and its errata 1 and 4): a
project collects the data of one or more sets ("Zestaw" in the interface: a group of pins,
e.g. NMT, BDOT10k and orthophoto of 2024, a second one of 2014) for one purpose, and the
comparison happens outside Archiwista (QGIS). An export hands a complete set of input data
over: a folder (optionally also a ZIP) with a flat layout, never the store's nested one. The
QGIS project and the other v1.1 files of the table come later.

**Input.** A project's pins: of every group or of the chosen ones. A selection in the
"Katalog" (Catalog) or on the map is pinned first ("Dodaj do projektu…", 4.7), so an export
always names pinned versions; IMGW stations enter it through their pinned archive and series
versions. Stations without a location are in the export as a table (CSV with the reason for
the missing location), not as points of the station layer (6.8; v1.1).

**Result** — the export directory:

| File | Contents | From |
|---|---|---|
| `<KATEGORIA>/` | one folder per category, named for people by the producer's adapter (`ExportFolderAdapter`: `NMT`, `NMPT`, `LAZ`, `ORTO`, `BDOT`, `HSG`, `CORINE`, `SOILGRIDS`, `CONTOURS`…; for Obserwator's data the provider's id, `IMGW`, `CHMU`, `SMHI`, `SYKE`, `FMI`, `CMEMS`…; else the upper-cased product id): each pinned version once, **copied** (never hard-linked: a recipient may write to a GeoPackage, which must not change a store version) under its original name and format, with the companion files the store holds beside it named after its stem (`.prj`, `.tfw`, `.aux.xml`, every part of a Shapefile), never a `*.meta.json` sidecar. A version stored as a ZIP holding exactly one raster (one file, XYZ, ASC or GeoTIFF, under a plain name; the rule of previews, `formats.raster_member`; GUGiK's NMT of 2020: an XYZ grid per sheet) is unpacked: the raster under the member's own name, its bytes unchanged, without the ZIP's companions; any other ZIP is copied as it is ([A-ADR-049](decisions/0049-projects-in-archiwista.md) erratum 4). Two files of one name in a folder (case-folded; the same sheet of two sets) both get their version's label before the extension (`M-33-44-A-d-2-2_2025-06-13.asc`), their companions alike, and the SHA-256 prefix too when the labels are equal | now |
| `README.txt` | Polish, UTF-8 with LF: per file its folder and name, product, year and label, coordinate and height systems when the index knows them, size, SHA-256 and the sets that pin it; for an unpacked raster the ZIP it came from and the ZIP's SHA-256 (the version's), for a ZIP kept whole that it does not hold exactly one raster; for an XYZ file (it holds no coordinate system) the CRS to set in QGIS, EPSG:2180 with the version's height system (PL-EVRF2007-NH for the NMT), and that points missing from the grid are nodata; ending with "Źródła danych i warunki korzystania": the lines the providers' terms require of the copied versions, each once, then the terms notice, as `ATTRIBUTION.txt` holds them (4.8.5, [A-ADR-055](decisions/0055-provider-attribution.md)) — for IMGW-PIB and ČHMÚ by the data's origin, for a producer that names none the attribution of the sidecar (`license.attribution`, kept in the index) — required by the GUGiK license (art. 40a), CC BY 4.0 ČÚZK, Copernicus (CORINE), CC BY 4.0 ČHMÚ and the IMGW-PIB terms (§5 para. 3 and 4; 4.8.5); without any line "Magazyn nie podaje atrybucji dla tych plików." | now |
| `ATTRIBUTION.txt` | at the export's root, UTF-8: the same lines alone, one per line, the attribution lines, then the terms notice (Nogat DEV-20.5, [A-ADR-055](decisions/0055-provider-attribution.md)); listed in the export's files; not written when the copied versions have no line | now |
| `<name>.qgz` | QGIS project: a group per pin group (or product), a layer per exported file, layer CRS from the sidecar (`horizontal_crs`), default style by product (NMT hillshade, orthophoto RGB, CORINE palette, HSG classes), project CRS = CRS of most layers, attributions in the project metadata; the "IMGW" group: a station layer and series tables from `szeregi/` | v1.1 |
| `vrt/` | VRT wrappers for files without a stored CRS (ASC, JPEG with JGW) — with an explicit SRS from the sidecar; optionally VRT mosaics of groups (references only) | v1.1 |
| `szeregi/` | IMGW series as CSV (`<code>_<dataset>.csv`) from the Obserwator export (IMGW-12) — not processed by Archiwista; units in the header, gaps as empty cells, a flag column; input for, among others, Hydrolog | v1.1 |
| `zestaw.json` | description of the export (`archiwista-set/1`): project, the SHA-256 of the project file it was made from, generation time, versions of Archiwista, Kartograf and Obserwator, list of files, and for IMGW — stations, variables, years and their kind, versions of the series and of the station catalog — allows detecting an outdated export exactly | v1.1 |

**ZIP.** With `zip` the folder's content (the category folders, `README.txt` and `ATTRIBUTION.txt`, no top
directory) is also `<project directory>/exports/<name>.zip`, written under a temporary name
and renamed; `GET /projects/{project}/exports/{name}/zip` sends it as an attachment
`archiwista_export_<project>_<name>.zip` (Nogat DEV-19.21, the name in lower-case ASCII with
`-` for anything else; `Cache-Control: private, no-store`), to a link of the interface without the CSRF header as
a file download ([A-ADR-047](decisions/0047-team-shared-work.md) decision 5).

**Where it is saved.** `<project directory>/exports/<name>/` (`eksport/<name>/` in a project not yet migrated, 4.7.2), not in the store, without
versions. Writing an export of an existing name replaces the folder and its ZIP: the new one
is written in a hidden sibling directory and swapped in, so a failure leaves the old one
whole; written without `zip`, the old ZIP of that name is removed (it would show other data).
The project's list of exports says "projekt zmieniony po eksporcie — wygeneruj ponownie"
(the project changed after the export — regenerate) when the project file is newer than the
export's `README.txt` (from v1.1 exactly, by `zestaw.json`). From v1.1 a new current version of a
dataset's series marks an export with an older version as "nieaktualny" (outdated) in the
same way.

**Sidecar.** An export holds copies for another tool, so it has no sidecars; `README.txt`
(and from v1.1 `zestaw.json`) describes it, and each version keeps its own sidecar in the
store.

**Limitations.** QGIS ≥ 3.34 LTR (QGZ, VRT); a multi-layer GeoPackage =
one QGIS layer per layer; ZIP packages with SHP or GML — layers through
`/vsizip/` when the format is recognized, otherwise only in the list; LAZ — a
point cloud layer (QGIS builds an index on first opening — information
in the export); CityGML and OBJ — only in the list; a pin whose version is missing or whose
store is not configured is left out, and the export says how many. The copy takes the disk
space of the data; it runs at once, without a job.

**What the producers provide.** Sidecars with CRS and license (read into the index), the
category folder of a product (`ExportFolderAdapter`, a table in the adapter), the origin of a
version's data (`DataOriginAdapter`, 5.3; optional) and `export_series` (IMGW-12) for
`szeregi/`. Nothing else is required.

**Where to implement.** Archiwista entirely (`src/archiwista/projects/`) — it is packaging
and presentation without data processing (the IMGW series CSV is exported by Obserwator).

### 8.5 Mode 4: version comparison

**Input.** Two versions of the same slot (flights of 2019 and 2025 of a sheet,
BDOT10k of a county from two dates, SoilGrids in two releases), two slots of the
same product and area (two extracts from different dates), or two years
from the "Katalog" (Catalog) (dataset versions).

**Result** — three levels:

1. **Metadata** (always, immediate): a table of sidecar differences — dates
   (flight, PZGiK, download), campaign and submission number, data source,
   accuracies (`height_rmse_m`, `position_rmse_m`), full sheet
   and coverage, resolution, CRS, `sha256`, size, source address,
   license, Kartograf version; with the lines of both versions' providers' terms
   (`attribution`, `terms_notice`, 4.8.5, [A-ADR-055](decisions/0055-provider-attribution.md)) in the strip under the maps, and in the
   CSV made in the browser as the last columns `attribution` and `terms_notice`, one line
   per cell from the first data row down (DEV-20.5).
2. **Visual** (from previews): the curtain and cross-fade on the map, two views
   side by side synchronized, switching years in the "Wachlarz" (the Fan).
3. **Computed differences** (KG): raster — a difference model `B − A` on a common
   grid with statistics (mean, deviation, percentiles, area
   of change above a threshold, histogram); vector — object counts in layers,
   schema differences, later objects added, removed and changed by a stable
   identifier (e.g. `lokalnyId` of BDOT10k).

**Where it is saved.** Levels 1 and 2 save nothing (the report can be
exported as JSON or CSV, e.g. to the project directory). Level 3 —
the store, a derived product; the slot must point to both versions (e.g. labels
A and B in the file name), because different pairs are different contents that cannot
share a slot (rule 9); proposal: `nmt/pl_1992_1m_diff_evrf2007/
<hierarchy>/<sheet code>_<etykieta A>_<etykieta B>.tif`.

**Result sidecar.** As in 8.2: `extra.derived = "compare"`, two `source_files`
entries (A and B), difference statistics, significance threshold, resampling
(if any), `nodata`.

**Limitations.**

- The same height CRS — otherwise an error (the difference between EVRF2007 and KRON86 is not
  a change of terrain).
- The same grid or an explicit alignment with the method in the sidecar.
- `nodata` in either version = `nodata` in the result; incomplete flights —
  comparison only in the common part, with its share in the report.
- Different campaigns have different accuracies: the report gives a significance threshold
  from the mean errors of both flights (√(σA² + σB²)), so that noise does not pose as change.
- Orthophotos: only levels 1 and 2 (a pixel difference of colors has no
  physical meaning).
- Vectors without a stable identifier — only counts and schema.

**What Kartograf already provides.** Both versions are in the store and are
immutable; sidecars carry the campaign, dates, accuracies and coverage
(`extra.coverage`).

**What needs to be added (KG).** `compare_versions` / `check_compare` (raster),
later `compare_vector_versions`.

**Where to implement.** Levels 1 and 2 — Archiwista (presentation of metadata
and previews). Level 3 — Kartograf.

### 8.6 Kartograf or Archiwista — recommendation

| Mode | Part | Where |
|---|---|---|
| Mosaic | computation, reprojection, VRT/GeoTIFF, sidecar | **Kartograf** (KE) |
| | input selection, plan, background job, preview | Archiwista |
| PL + CZ | merged surface | **Kartograf** (KF = R6) |
| | grouping by `parent_request`, consistency check, set without merging | Archiwista |
| QGIS set | everything | **Archiwista** |
| Comparison | metadata and visual comparison | **Archiwista** |
| | difference model, vector changes | **Kartograf** (KG) |
| IMGW series | archives, dataset series, CSV export | **Obserwator** (IMGW-5, IMGW-7, IMGW-12) |
| | station selection, plan, background job, chart, set | Archiwista |

**Recommendation: every operation that creates or changes data goes to
the producer's library — Kartograf or Obserwator (CLI = API); Archiwista
provides selection, plan, launch, preview and packaging.** Rationale:

1. **The overlay principle** (SCOPE 3.3): overlays call only the public
   API and have no download or processing logic of their own. Mosaic,
   reprojection and difference are processing.
2. **Transformation policy** (ADR-022, ADR-024, ADR-027): pinned
   operations, axis correction and the grid anchor live in `transform/crs.py`
   and `transform/raster.py`. A second implementation in Archiwista risks
   the return of errors of the "135 m off the truth" class (ADR-024).
3. **CLI = API** (ADR-037): the same operation from the CLI, the library
   (Hydrograf), the QGIS plugin and Archiwista, with conformance tests; R6
   and `harmonize_dem` are already in Kartograf's backlog as API candidates.
4. **Reproducibility:** only a Kartograf command can be run again for a pin group of
   origin `plan`, its result pinned and its inputs named by its sidecar (the `soil hsg` pattern).
5. **Shared store:** a result as a version with a sidecar is visible
   and reused by everyone (L5), instead of being computed separately in each
   instance.

Counterargument considered — pace: Archiwista waits for Kartograf releases.
Answer: the roadmap order (section 13) first delivers the modes that need no new
Kartograf features (a PL + CZ listing without merging, metadata comparison
and visual comparison); KF blocks v0.6, and so the MVP too (decided
2026-10-18, risk in 14), while KE and KG come after the MVP.

## 9. HTTP API

### 9.1 Principles

- Prefix `/api/v1`, JSON in UTF-8; field names in English (`snake_case`),
  texts for people (labels, messages) in English or Polish (text language below). OpenAPI schema:
  `/api/v1/openapi.json`, whose paths are relative to `/api/v1` (`servers`: `../v1`, Nogat
  AGI-6.2) and whose `security` names the session cookie with the CSRF header as one
  requirement, none for an operation open without a session; the API page `/api/v1/docs/`
  shows it to a person (9.2). Until v1.0
  the API may change; from v1.0 `/api/v1` is
  stable.
- **Readable identifiers:** a store has a short name (`zespol`), a slot
  and a version are addressed by a path relative to the store
  (`nmt/pl_1992_1m_evrf2007/…`). The server accepts only paths known to the
  index — never an arbitrary file system path (10.1).
- **Producer commands:** every command names the producer
  (`producer`: `kartograf` or `obserwator`). Kartograf command options have
  the same JSON form as the `options` of a call of a pin group of origin `plan` in the project file (`bbox`
  as 4 numbers with `bbox_crs`, per-country values as an object
  `{"pl": …, "cz": …}`, lists as arrays, `geometry` as the path of the area's
  GeoJSON: in a pin group `areas/<area id>.geojson` (`obszary/` in a project not yet migrated), relative to the
  project directory), and Obserwator options have the form
  from its command catalog (IMGW-11).
- **Coverage labels are computed by the server** and returned alongside the
  structural values — the interface, the assistant and scripts share one vocabulary.
- **Long operations:** `202 Accepted` with a background job resource; events
  via SSE (`/jobs/{id}/events`). A second job writing the index of the same
  store (scan, footprints) gets `409 conflict` with the identifier of the
  running job in the `job` field. A job that failed has an
  `error` described like a request problem: `code` from the registry, `detail`, `hint`
  and `details` with the job's cause in `reason` (`worker_crashed`,
  `interrupted`, `offline_mode`, `snapshot_blocked`...); this also applies to the
  last `state` event.
- **Errors:** RFC 9457 (`application/problem+json`) with the fields `type` (the code's entry
  in the Nogat error registry: `…/ERROR_REGISTRY.md#<code>`), `title` (the title
  from the registry), `status`
  (from the registry), `detail` and `hint`, `instance` (the request path),
  `code` (the code from the registry: `validation_error`, `not_found`, `conflict`,
  `forbidden`, `unauthorized`, `method_not_allowed`, `rate_limited`,
  `missing_dependency`, `source_unavailable`, `store_unavailable`, `data_error`, `io_error`, `unsupported`,
  `calculation_error`, `internal_error`), `details` and — for invalid
  values — `errors[]` (JSON `pointer`, `type`, `message`). The project's own cause
  is `details.reason` (`session_required`, `csrf_rejected`,
  `invalid_host`, `permission_denied`, `offline_mode`, `source_unavailable`,
  `source_incompatible`, `kartograf_error`, `obserwator_error`…), and the context
  is the remaining `details` fields: `job`, `source`, `problems`, `layers`,
  `preview_reason`, `blocked_by`, `building`, `build_required` and — when the error
  comes from a producer — `kartograf` or `obserwator` (`exception`,
  `message` unchanged). An operation on a source whose package is not
  installed (`missing_dependency`, cause `source_unavailable`, state
  `not_installed`) or whose version or schema is incompatible
  (`source_incompatible`) returns `503` with the `details.source` field (`id`,
  `state`, versions) and the install command or the supported range in `hint`;
  `GET /sources` gives the state of each source (5.8).
- **Text language (AGI-6.4, AGI-9.2):** `title`, `detail`, `hint`, texts
  in `details` (`preview_reason`, `problems`) and `message` in `errors[]` are in
  English, and in Polish when `Accept-Language` prefers Polish (highest
  weight; another language, an invalid header and no header give English). Every
  JSON response under `/api/v1`, problem and event stream has
  `Content-Language` and `Vary: Accept-Language`; images, `openapi.json`
  (always in English) and interface files do not have them. The interface sends
  `Accept-Language: pl`. Texts stored at the time of an event stay
  in Polish: the store state `detail` (column `stores.detail`), the `message`
  of job `notice` events, texts in a job's `result` and `error.details`;
  the `detail` and `hint` of a job error remember the message key and values and are
  rendered in the request language on read (a row from before this change
  stays in Polish). Commands: text for a person (help, diagnostics, the line
  before an error document) in the language of `--lang pl|en` (before or after the
  command), else of `lang` of `nogat.toml`, Polish by default ([A-ADR-053](decisions/0053-nogat-toml.md), erratum 2), the `--json`
  output and the `archiwista-error/1` document in English.
- **Provider lines (Nogat DEV §20, [A-ADR-055](decisions/0055-provider-attribution.md)):** the answers with data of versions or
  stations — `GET /slots`, `GET /stores/{store}/versions/{version}`, `GET /compare`,
  `GET /map/stations`, the `GET /stations…` routes of 9.2 but the hand-off, `GET /projects`
  and `GET /projects/{id}` — have
  `attribution` and `terms_notice`, arrays of the lines the terms of the data's providers
  require (4.8.5, 4.8.6): verbatim, in Polish whatever `Accept-Language` says, each line
  once, `attribution` in the order of DEV-20.4 (IMGW-PIB, PMAXTP, ČHMÚ, then the sidecar's
  attribution of a version whose producer names no data origin) and `terms_notice` in that
  of DEV-20.7; both are empty arrays for an answer without such data. A client shows them
  with the data and carries them into everything it makes of it (copies, CSV, reports); they
  inform and never block. The hand-off (`GET /stations/{code}/handoff`) carries them as
  optional keys, and a command's text for a person ends with them (5.3).
- **Pagination:** `limit` (up to 200) and an opaque `cursor`.
- **Filters** in the query have the names of the interface filters (6.6); an area
  in the query as `bbox` + `bbox_crs`, in the body as GeoJSON (WGS84) or an
  area identifier.
- **Security:** no CORS; every `/api` request (except the token exchange, the sign-ins, `GET /session/methods`,
  `GET /server` and the API page `/api/v1/docs/`), including reads, requires a session and the
  `X-Archiwista-CSRF` header with the session's CSRF token (10.1), the OpenAPI document the
  session's cookie only; clients without a browser (scripts, the agent) use the same
  session and header; in team mode — the session of a logged-in person and a role (10.2).

### 9.2 Resources

| Method and path | What it does |
|---|---|
| `POST /session` | exchange of a one-time token for a session (`HttpOnly` cookie) and a CSRF token sent with every request (10.1); only here and in a sign-in does the response contain the token; a new session id every time, the session of the cookie the request carried ends (10.2) |
| `GET /session/methods` | without a session (from v0.4): the mode (`local`, `team`) and the ways to sign in (`password`; `proxy`: this request came from a trusted proxy with the header naming a person), nothing else (10.2) |
| `POST /session/login` | team mode, without a session (from v0.4): `account` and `password` → a new session (cookie `__Host-archiwista_session`) and its CSRF token, as `POST /session`, with `password_change_required` after a temporary password; one answer `401 login_failed` for an unknown account, a wrong password, a disabled account and one without a password; `401 password_expired` for a correct temporary password past its end; `429 rate_limited` with `Retry-After` while the back-off lasts; `409 local_mode` in local mode (10.2) |
| `POST /session/proxy` | team mode, without a session, only from a trusted proxy whose header names an enabled account (or, with `proxy_autocreate`, a new one): a new session as that person, as `POST /session/login` but without a password or the back-off; anything else `401 login_failed`; `409 local_mode` in local mode (10.2) |
| `GET /session` | session state: actor (`actor`) and the account's display name (`name`), kind (`kind`), how it signed in (`method`: `startup`, `token`, `password`, `proxy`), the actor's roles read on every request (`roles`; the interface uses them to show administrator actions) and groups (`groups`, from v0.4; the account menu shows them), whether the session may write the stores (`store_write`: the role `store_writer` or the setting `store_write_for_all`, read on every request; the interface shows a download disabled with its reason without it), whether its temporary password must be changed first (`password_change_required`), the mode (`team`), label (`label`), expiry, and the GUIs of the deployment by registry name with their addresses (`gui`: the table `gui` of `nogat.toml` as the server read it at its start, `{}` without it; the menu "Aplikacje" lists them, [A-ADR-054](decisions/0054-nogat-gui-kit.md)) — without the CSRF token |
| `DELETE /session` | logout: ends the session and removes the cookie |
| `PUT /session/password` | from v0.4, a session signed in with a password: `current_password` and `new_password` (12 to 1,024 characters, not the account's id or name, not a common password, not the current password ignoring case, so a temporary password never stays: `400 password_policy` with `details.rule`); a wrong current password is `403 wrong_password` and counts as a failed sign-in; ends every other session and agent token of the account and answers the session anew (new id, new CSRF token); an agent's session gets `403 permission_denied`, a session of the reverse proxy `409 proxy_session`, local mode `409 local_mode` |
| `GET /sessions`, `DELETE /sessions/{label}` | from v0.4: the person's live sessions (label, browser or agent, sign-in method, client address and browser, start, last request, end, the current one) and ending one; an administrator lists and ends any person's (`?user=`) |
| `POST /session/tokens` | one-time agent session token, valid for 5 min (10.1), acting as the session's account with its roles; in team mode its address is the configured `origin`; an agent session gets `403 permission_denied` |
| `GET /stores` | stores, availability, statistics |
| `GET /sources` | data sources (plugins): producer, state (`available`, `not_installed`, `incompatible`, `error`), library version, supported scope, schemas, message in Polish (5.8), `default_root` (the directory the producer uses when a call names no store: path, layer of the settings, existence, marker; `null` without one; not in `/health`, [A-ADR-033](decisions/0033-offer-the-default-root-in-the-wizard.md)) and `default_data_root` of the same shape (the producer's default data root, Obserwator's `store_root(kind="data")`; `null` for a producer without a data root or an unavailable plugin, [A-ADR-056](decisions/0056-obserwator-raw-and-data-roots.md)); the default roots that exist with their marker make the default store `nogat`, and they say why a root is not in it (5.5, [A-ADR-066](decisions/0066-default-store-and-projects-from-nogat-toml.md)) |
| `GET /stores/{store}` | store state: occupancy by product, problems, last scan |
| `POST /stores/{store}/scan` | scan (`mode`: `incremental` or `full`, optionally `segment`) → background job; from v0.4 administrators only (`store.scan`; the scheduler scans by itself); `409 conflict` when a job writing the store index is running |
| `POST /stores/{store}/footprints` | footprints of units (TERYT, KU, SM5) with the network for versions without a footprint → background job (5.6); administrators only (`store.scan`); in offline mode `409 offline_mode` |
| `POST /stores/{store}/link-check` | confirmation of the slot link target by content (`slot`; KA-5) → background job; administrators only (`store.scan`) |
| `GET /products` | products with descriptions, countries and counters in stores (KB-1, IMGW-11 + index); `name` is the producer's name of a product (`ProductNameAdapter`), else `null` |
| `GET /slots` | search and filters: slots with the current version; `location` (`any`, `with`, `none`), `unit` and `project` (only pins in the visible project); `attribution` and `terms_notice` (9.1) of the page's current versions, merged, by their producers' data origin (empty for versions whose producer names none, e.g. Kartograf's) |
| `GET /stores/{store}/slots/{slot}` | file card: versions, current and full, pins |
| `GET /stores/{store}/versions/{version}` | version: metadata in human-readable form and sidecar; `attribution` and `terms_notice` (9.1): the lines of its data's origin (an IMGW-PIB archive S with RD, a series S, P with RD, the station catalog S, P with RD, RH; ČHMÚ C, or C and CP; 4.8.5, 4.8.6), for a producer that names none the sidecar's `license.attribution` as its one line; `attribution` is an array since [A-ADR-055](decisions/0055-provider-attribution.md) (before, that string or `null`) |
| `GET /stores/{store}/versions/{version}/sidecar` | raw sidecar |
| `GET /stores/{store}/versions/{version}/command` | the producer's command that selects this version (`command_for_version`: KB-6, IMGW-21; offline): `producer`, `command`, `options` and its `line` (`format_command`; `null` for a producer without commands); `422 unsupported` with the reason `command_not_rebuildable` and the producer's text when its metadata does not rebuild the call, or `no_commands`; the file card's "Polecenie Kartografa" ([A-ADR-049](decisions/0049-projects-in-archiwista.md)) |
| `GET`/`POST /stores/{store}/versions/{version}/preview` | preview state or build in a `preview` job |
| `GET /stores/{store}/versions/{version}/file` | the version's file, or one of a version of several (`member`, [A-ADR-077](decisions/0077-a-version-of-several-files.md)) (from v0.4, 10.2): streamed with `Range`, `Content-Disposition: attachment` with the file's name, the type of its format, `nosniff`, `Cache-Control: private, no-store`; never inline (a PDF too); a version the index knows, resolved inside the store; at most two downloads at once per person (`429 rate_limited`); logged from its first byte; a link of the interface needs no CSRF header (`Sec-Fetch-Site: same-origin` or `none`, [A-ADR-047](decisions/0047-team-shared-work.md)); stops about a second after its session ends (a sign-out, its expiry, the person, an administrator or a password change ending it, a revocation of agent sessions) or its account is disabled or removed: the connection closes before the file's end (`security.session_watch`) |
| `GET /stores/{store}/versions/{version}/preview.png` | thumbnail |
| `GET /api/stores/{store}/versions/{version}/tiles/{z}/{x}/{y}.png` (the page's own, outside `/api/v1` and the OpenAPI document: [A-ADR-070](decisions/0070-map-tiles-of-the-previews.md)) | preview tiles (`style`: `hillshade`, `rgb`, `classes`…) |
| `GET /stores/{store}/versions/{version}/features` | vector features in the view (`layer`, `bbox`, `limit`) |
| `GET /stores/{store}/versions/{version}/members` | list of ZIP members |
| `POST /previews/warm` | the first look at current versions prepared in the preview cache → `202` with the `preview_warm` job (5.7, [ADR-041](decisions/0041-preview-warm-up.md)): optional filters `store`, `product`, `segment`, `project` (adds its own data; the job is that project's) and `area_id`; any session; a store that is not configured, a hidden or unknown project and an unknown area → `404` before a job; a request of the filters of a waiting warm-up returns that job |
| `GET /requests/{parent_request}` | files of one Kartograf job (also PL and CZ); `/groups` belongs to permission groups |
| `GET /compare?a=…&b=…` | comparison of `ref` metadata of two versions, own files or snapshots (8.5, level 1), with `attribution` and `terms_notice` of both sides' versions merged (9.1; none for own data) |
| `GET /map/footprints` | footprints in the view (`bbox`, filters, `limit`, `grid_columns`) or, above `limit`, a grid of counts, with the location groups and `extent`, `[min_lon, min_lat, max_lon, max_lat]` of every footprint counted in `total`, whole where it reaches out of the view (`null` without any): with the world as `bbox`, `limit=1` and `grid_columns=1`, the box the map frames (5.4, [A-ADR-064](decisions/0064-map-extent-and-unit-outlines.md)); an outline of a unit's boundary is the map's simplified copy (4.3) |
| `GET /map/sheets` | sheet grid in the view (`system`, `scale`): each sheet with its zone and outline; a PL-2000 sheet that a zone boundary cuts is outlined inside its zone (zones of powiats, Kartograf ADR-055) |
| `GET /map/stations` | the located stations of the view (`bbox` in WGS84, required; `area_id` with `boundary`, the filters of `GET /stations`, `limit`, `grid_columns`) as points, each with the state and label of each variable when `dataset` is given (its colour and tooltip), or above `limit` a grid of counts; `counts` as in `GET /stations` (the stations without a location are counted, never drawn), and `extent`, `[min_lon, min_lat, max_lon, max_lat]` of the stations counted in `total` (`null` without any; [A-ADR-064](decisions/0064-map-extent-and-unit-outlines.md)). Unlike `GET /stations`, `dataset` alone labels and keeps every station of the other filters: one without a series of it is drawn with no data of it, so a station catalog downloaded without series shows its stations (2026-11-06); with `variable`, `coverage` or `min_complete_years` it keeps only the stations with its series; `attribution` and `terms_notice` (9.1) of the providers of the stations drawn, points or cells: IMGW-PIB S, P with RD, RH; ČHMÚ C and CP (4.8.5, 4.8.6) |
| `GET /stations` | stations in an area and filters (`area_id` or `bbox` + `bbox_crs`, `dataset` (the dataset key, e.g. `pl.imgw.hydro_daily`: an IMGW product is the dataset's family, ADR 0032 decisions 10 and 13), `variable` (repeatable: stations having the variable), `kind`, `meteo_kind` (repeatable: `synoptic`, `climate`, `precipitation`, the station types of the map's chips; the counts follow it, ADR 0045 decision 1), `years`, `year_type` (by default the type remembered for the data's family, `year_types` of `GET /preferences`, and for a list of both families, without `dataset`, `kind` or `meteo_kind`, hydro's; P15, ADR 0045 decision 3), `coverage` (repeatable filter of a single variable, e.g. `Q:continuous`, `H:gaps`; several states of one variable are alternatives), `min_complete_years` (repeatable, e.g. `Q:30`; both coverage filters need `dataset`), `active`, `boundary`, `location`, `river_code` + `river_scope`: `exact` or `tributaries`, `q` (a station whose name or river contains the text, case-folded, or whose code begins with it; no character is a wildcard), `sort` (`river`, the default: along rivers, by the hydrographic code, then the provider's order on the river, then the name, 6.8; or `name`; both bound to `cursor`, ADR 0045 decision 4), `store`, `provider`, `limit`, `cursor`) with coverage labels separately for each variable of the station (P16) and location groups with counters: `located` (with the stations on the area's boundary, closer to it than their location uncertainty, unless `boundary=false`), `boundary`, `unlocated` (stations without a location — after attribute and coverage filters, never placed in an area, 6.8) and `hidden` (stations the coverage filters hid); `attribution` and `terms_notice` (9.1) of the page's stations: IMGW-PIB S, P, RD, with RH when a row has a point; ČHMÚ C and CP (4.8.5, 4.8.6); the archive badge is not built yet (it needs the archives of a dataset's years from the producer); this route, the station card, the Timeline and `GET /map/stations` answer `503 missing_dependency` while Obserwator is not available |
| `GET /stations/datasets` | the datasets with station series in the index (`store` optional): each with its key, the producer's name of its segment, provider, family, time unit, the year type of its labels (the one remembered for its family; hydrological for half-year characteristics), R by default in it (`years`), the label of its current series version and its variables (key, variable, unit, half-year period: the distinct keys of its stations' series, the first the default "Kolor punktów"); `attribution` and `terms_notice` (9.1) of the datasets' providers, without positions (IMGW-PIB S, P, RD; ČHMÚ C and CP); `503` without Obserwator (ADR 0045 decision 1) |
| `GET /stations/timeline` | a page of the stations of one dataset year by year, the "Oś czasu" (Timeline) tab of the Catalog (6.5 j): the filters, order and cursor of `GET /stations` with `dataset` required; each item the station (code, name, kind, river with its hydrographic code, active, location) and its series as `GET /stations/{code}/coverage` gives it for the same `variable`, `years` and `year_type`; `variable` (repeatable) keeps the stations with a value of each variable and only their rows; the years of the whole page are read from the index at once; `attribution` and `terms_notice` as in `GET /stations`; `503` without Obserwator (ADR 0045 decision 6) |
| `GET /stations/{code}` | station card: metadata, location with source and uncertainty, coverage of each variable separately, versions of series with the file and its SHA-256, the licence and the attribution of the version's sidecar (`attribution` of an item of `station.series`, a string; the input archives are not built yet), `paths`: each series file by dataset on this computer and as mounted on others (path aliases, 4.6), and `charts`: the charts of `GET /stations/{code}/series` its series give (`dataset`, `time_unit`, `resolution`, `variables` with their unit and first and last day; days, then months, then the annual charts of half-year characteristics; [A-ADR-051](decisions/0051-monthly-and-annual-charts.md)); `attribution` and `terms_notice` (9.1), the lines to show: IMGW-PIB S, P, RD, with RH when the station has a point; ČHMÚ C and CP (4.8.5, 4.8.6); a code several stations share (two stores or providers) is `400` (reason `ambiguous_station`, `details.stations`) until `store` and `provider` name one |
| `GET /stations/{code}/coverage` | coverage of variables by year (`variable` repeatable, by default all variables of the station; `dataset`, `year_type`, `years`) — the Timeline: every year of R with its units, the known ones and those with a value, and its cell (`full`, `fraction`, `none`, `unknown`); `attribution` and `terms_notice` (9.1) of the station's series, without positions (IMGW-PIB S, P, RD; ČHMÚ C and CP) |
| `GET /stations/{code}/series` | chart data, for display only (`variable` once or twice, `store`, `provider`, `dataset` — by default the one series of the station with every variable, one of days before one of months —, `resolution`, `from`, `to` — by default the variables' known span —, `year_type`, `max_points` ≤ 2,000, `version` — the index's current one, else `409`): the current series version read through the producer; each unit's value up to `max_points` units, else the least, mean and greatest value of each interval of `ceil(units / max_points)` units (`null` without a value, never interpolated); a variable of a monthly series (`Q`, not `Q_max`) gives each month's published minimum, mean and maximum, an interval the least minimum, the mean of the means and the greatest maximum; `gaps` the gaps each variable's label counts in `year_type` (4.8.4) cut at the range's ends; `markers` the accumulated sums and the extremes IMGW published in the half-year characteristics (with their dates); half-year characteristics are not drawn as a line (`400 half_year_chart`); a series of weeks or hours has no chart (from 0.4.0, 4.8.7): without `dataset` it is not chosen, and named by `dataset` it is `400 no_chart` (`details.unit` `week` or `hour`). `resolution=annual` ([A-ADR-051](decisions/0051-monthly-and-annual-charts.md)) reads the station's half-year characteristics instead (`400 no_annual_source` without them; `variable` optional, by default each variable with a value; hydrological years only, else `400 annual_year_type`): a point a hydrological year with `max` and `min`, the greater of the winter and summer maxima and the lesser of their minima, each with `value`, `start`, `end`, `occurrences`, `halves` and `partial` (the half without a value), `null` when neither half has one; `derived` `annual_extremes`, found for display and never stored; `attribution` and `terms_notice` (9.1): IMGW-PIB S, P, RD; ČHMÚ C and CP; `attribution` is an array since [A-ADR-055](decisions/0055-provider-attribution.md) (before, the sidecar's formula as a string or `null`) |
| `GET /stations/{code}/handoff` | a variable of a station's series as a hand-off to Hydrolog's statistics ([A-ADR-052](decisions/0052-station-series-to-hydrolog.md)): `nogat-handoff/1` around `hydrolog-series/1`; the station, `dataset`, `variable` (one), `resolution`, `from` and `to` as for the chart, but by default the variable's values, not its known span (A-ADR-052 erratum 4); `unit`: every day of a series of days over the range, by default from the variable's first value to its last, `null` without a value (a series not of days is `400 no_daily_series`); `annual`: the annual maxima of the annual chart, by default from the first to the last year with a maximum, a year missing a half `null` and named in `provenance.series.left_out`; the optional `attribution` and `terms_notice` of the envelope (DEV-20.6, [A-ADR-055](decisions/0055-provider-attribution.md)), each left out when empty: IMGW-PIB S, P with RD; ČHMÚ C and CP as Obserwator stores the series, without `terms_notice` (4.8.5, 4.8.6) |
| `GET /stations/compare` | 2–5 stations of one variable on a common time axis (`station` repeatable as `<store>/<provider>/<code>`, `dataset`, `variable`, `from`, `to` — by default the variable's known spans at the stations together —, `year_type`, `max_points` ≤ 2,000): one range and one interval for every station; each station with its location, its series version, the variable's label and facts as on its card (`coverage`) and its chart as `GET /stations/{code}/series` gives it for that range (`chart`); a station without the series or the variable keeps its place with `null` ("brak danych", P14); `attribution` and `terms_notice` (9.1) of the stations' providers, merged (IMGW-PIB with RH when a station has a point), a station's own `attribution` staying its sidecar's string; `400` (reason `unknown_variable`) when no station's series has the variable, `400 no_chart` for a dataset of weeks or hours (from 0.4.0, 4.8.7), `404` when none has a series of the dataset |
| `POST /areas` | area from GeoJSON or from a geometry file → `id`, surface area, countries (limits: 10.1) |
| `GET /areas/{id}` | area: geometry (WGS84), surface area, countries |
| `GET /local-coverage` | store state for an area and product ("lokalnie 83% obszaru"; `area_id`, `product`, `store`) after refreshing the area's slots (4.4); the percentage in the flat coordinate system of the product's country |
| `GET /local-layers`, `GET /local-layers/thumbnail.png`, `GET /api/local-layers/tiles/{z}/{x}/{y}.png` (the page's own, as a version's tiles) | local years/campaigns, layer thumbnail and tiles |
| `GET /projects/{project}/files`, `GET /projects/{project}/files/{file_id}` | the project's own folder and file card, only for those who can see the project |
| `PUT /projects/{project}/data-dir` | the project's owner or an administrator sets the own data folder (`project.write`; logged as `project.data_dir`), saved as its real path; for an owner who is no administrator the folder is a subfolder of the project's directory after resolving links, given as an absolute path, refused like the other folder rules: `400 validation_error`, reason `invalid_settings`, with the problem `own_data_dir_outside_project` ([A-ADR-029](DECISIONS.md#adr-029-store-write-role-and-project-sharing) erratum 2) |
| `POST /projects/{project}/scan` | background scan of own data, for those who can see the project; a waiting scan covering the folder is joined; from v0.4 at most one waiting or running per person (`429 rate_limited`, reason `scan_running`) and one start per project a minute (`scan_too_soon`, `Retry-After`) |
| `GET /projects/{project}/files/{file_id}/snapshot-plan`, `POST …/snapshots` | plan and snapshot requiring `project.write` |
| `GET /projects/{project}/files/{file_id}/layers` | working file and snapshots as layers (`unavailable` while their data folder breaks the rules of its scan) |
| `GET`/`POST /projects/{project}/files/{file_id}/preview` and `…/snapshots/{label}/preview` | previews of own data and snapshots; analogous `preview.png`, `features`, `members`, and `tiles` under `/api/projects/…` (the page's own, as a version's); only from a data folder the rules of its scan let be read now and that its last scan read, else `409 own_folder_invalid` (the preview cache answers nothing of it either; v0.4) |
| `GET /projects/{project}/files/{file_id}/file`, `…/snapshots/{label}/file` | an own file or a file of a snapshot, as `GET …/versions/{version}/file` (`member`: one file of a set; a working file changed since its scan is `409 own_file_changed`; only from a data folder the rules of its scan let be read now, else `409 own_folder_invalid`), for those who can see the project (v0.4) |
| `POST /availability` | availability of an area for a product → background job; result: local state, source report, rows with labels; Obserwator checks the availability of no area (`422 unsupported`, reason `no_availability`) |
| `GET /availability` | last report for an area and product (no network); `204` while there is none |
| `GET /commands` | catalog of producers' data commands (KB-1, IMGW-11) |
| `POST /commands/parse` | pasted command → `command`, `options` (KB-2) |
| `POST /commands/validate` | validation without the network (KB-3, IMGW-11) |
| `POST /commands/format` | options → text of the `kartograf …` or `obserwator …` command (KB-4, IMGW-11) |
| `POST /commands/area` | a call with an area of `/areas` (drawn, uploaded or a project's) in place of the area options it names: the area's GeoJSON as the command's geometry file (`way` `geometry`), else the box that encloses it (`way` `bbox`); the area's country when the command needs one; the line without a store root, the `replaced` options; `422 unsupported` for a command that takes no area (`no_area_option`) or a producer without the capability `AreaCommandAdapter` (`no_area_commands`); no network ([A-ADR-049](decisions/0049-projects-in-archiwista.md) erratum 5) |
| `POST /jobs` | background job: `check` or `download`, which take `calls` (each a command with its options) of one `producer` (9.1, [ADR-044](decisions/0044-one-job-per-row.md)); the plans a `check` job kept are read with `GET /jobs/{id}/plan`, and a `download` with `plan_job` runs them (another store, producer or calls: `409 plan_mismatch`); a `download` with `pin` pins its files and the positions of its plan the store held into that project when it succeeds: `{project, group}` a new set written closed, with `open: true` a new set left open, with `add: true` appended with its calls to the open set `group` (`add` and `open` not both: `400`) — it also needs `project.write`, and is refused before a job: a taken name `409 group_exists` (new sets), no such set `404 group_not_found`, a closed one `409 set_closed`, another producer than the set's `409 set_producer`, more than 1,000 calls together `400 too_many_calls` (`add`); a set closed meanwhile ends the job `partial` with the pin's error, the files kept ([A-ADR-049](decisions/0049-projects-in-archiwista.md) decision 9, erratum 6); a project's jobs start at `POST /projects/{id}/jobs` |
| `GET /jobs`, `GET /jobs/{id}` | list and state of jobs with the actor (`actor`), `project` filter; from v0.4 the list holds every job of the queue, and a job only of projects the session does not see shows its kind, store, actor, state and progress counts only (`hidden: true`); such a job at its own address → `404` |
| `GET /jobs/{id}/events` | SSE of a visible job (`progress`, `notice`, `state`), resumption via `Last-Event-ID`; ends after the final state, about a second after its session ends or its account is disabled or removed (as for `…/file`, from v0.4), or once the session no longer sees the job |
| `POST /jobs/{id}/cancel`, `POST /jobs/{id}/retry` | cancel a waiting or running job (whoever started it or an administrator; also a job another process supervises, through that process; `409` once it ended); retry a job that did not succeed as a new job of the session with the same kind, store and parameters, asking again what its kind needs (a download: `store.write`, with `pin` also `project.write`; a project's re-pin or restore: `project.write` and `store.write`; from v0.4 a store's scan, outlines or link check and the scan of every project's folder: `store.scan`; the scan of one project's folder: the limits of a person's scans, `429`) ([ADR-038](decisions/0038-job-controls.md), [A-ADR-049](decisions/0049-projects-in-archiwista.md)) |
| `GET /jobs/{id}/log` | the end of the job log (the last MiB), for a session that sees the whole job ([ADR-038](decisions/0038-job-controls.md)) |
| `GET /schedule`, `GET /schedule/{entry}` | any session, served with the jobs ([A-ADR-065](decisions/0065-download-schedule.md)): the download schedule, the tables `[[schedule]]` of `config.toml` in the file's order (`items`), each entry with its fields (`id`; `name`; `producer`; `command`, one of the producer's catalog that works on a store and has a check; `options` as the producer normalizes them; `store`, `null` for the first store with a store root of the producer; `when` in systemd's `OnCalendar` syntax with a named zone, e.g. `*-*-* 00:30:00 UTC`; `after`, an entry whose run must end first; `catch_up`, systemd's `Persistent=true`; `enabled`), `line` (the producer's command line of the call in the root of the entry's store, never the default root; `null` when it cannot be written), `when_text` (in words, in the language of the request), `when_normalized`, `next_run`, `last_run` (the newest run, the scheduler's or a person's: `job`, `state`, `actor`, `actor_kind`, `due`, `created_at`, `started_at`, `finished_at`, `error`), `state` (`paused`, `queued`, `running`, `invalid` with its `problems`, `waiting` for the entry of `after` since `waiting_since`, `ended`, `scheduled`) and `refusal` (the last run the scheduler could not start, until one starts); `alerts` (whether `[schedule_alert]` names a command) and `running` (whether this server's scheduler starts the runs); an unknown entry `404`. A scheduled run is a `download` job of the actor `scheduler` with `params.schedule` (`id`, `due`), started once for the newest elapse not dealt with, never twice while one waits or runs, after the run of `after` ended, and at the server's start once more with `catch_up` when an elapse was missed |
| `POST /schedule/when` | any session: an expression of `when` read for a form: `when`, `normalized` (systemd's form, as `systemd-analyze calendar` gives it), `text` (in words) and `next_runs` (the next three elapses, UTC); one that cannot be read (no zone, an unknown zone, a value out of range, an expression that never elapses) is `400 validation_error` with the problem of `when` |
| `POST /schedule`, `PUT /schedule/{entry}`, `DELETE /schedule/{entry}` | an administrator (`schedule.manage`) adds an entry at the end of the schedule (`201` with the entry, `Location`), replaces one in its place (also how it is paused and resumed, `enabled`; a body `id` other than the address's is `400`, field `id`) or removes one (`204`; its runs stay jobs; an entry another one names in `after` is `400`, field `after`); an entry is checked as a job would be, without the network (the producer offers the command, it works on a store and has a check, the store resolves to a configured store with the producer's store root, the producer accepts the options): `400 validation_error` with `problems`, each naming its field (`producer`, `command`, `store`, `options.<name>`, `when`, `after`); a taken id is `409` (`schedule_entry_exists`); the change is written to `config.toml` atomically as `PUT /settings` writes it, applied without a restart (a new entry, a changed `when` and a resumed entry start from now, so no run of a past elapse) and logged as `schedule.update` with the entry before and after. An entry edited in the file is read at the next start or by `archiwista schedule reload` |
| `POST /schedule/{entry}/run`, `POST /schedule/{entry}/check` | an administrator (`schedule.manage`): „Uruchom teraz” starts the entry's run now as the person's `download` job with the entry's call in its store (it also needs `store.write`; the view names both permissions and offline mode to an administrator who cannot run it), which counts as the entry's run (`params.schedule`, due now; the scheduler starts none beside it, and it sends no alert); a run of the entry still waiting or running is `409` naming it (`details.job`); „Sprawdź” starts a `check` job of the entry's call (its plan by `GET /jobs/{id}/plan`), which is no run of the entry; otherwise refused as `POST /jobs` refuses a download or a check; `202` with the job and its `Location` |
| `GET /projects`, `POST /projects` | list (each project, one per directory with `archiwista-project.json`: `name`, `description`, `state` (`ok`, `invalid`, `unsupported_schema`) with its problem, `stores` (each producer's `root` as written, `null` when the file names none — this computer's default store of the producer, 4.7, [A-ADR-066](decisions/0066-default-store-and-projects-from-nogat-toml.md) —, and the configured store it matches, `null` when none), `area` (path, state, `area_id`), counts of groups, sets in the making (`open_groups`), pins and missing pins, `scanned_at`, `layout` (`en` or `pl`, the names of its folders, 4.7.2); `store` lists the projects whose store entry matches the store); a new project (`path`: absolute, a project directory of the settings or at most four levels below one where a scan finds it, made when missing; `name`, by default the directory's name; `description`; `area_id`, an area of the index written into `areas/`) → Archiwista writes `archiwista-project.json` with `"layout": "en"`, `201` with the card; a directory holding the file already is `409 project_exists`; any signed-in person creates a project and becomes its owner (visibility `default_project_visibility`; logged as `project.create`), and a directory with an access entry but no file needs `project.write` ([A-ADR-039](decisions/0039-project-changes.md) erratum 3, kept by [A-ADR-049](decisions/0049-projects-in-archiwista.md)); the list has `attribution` and `terms_notice` (9.1) of the listed projects' cards, merged |
| `GET /projects/{id}` | the card: the project of the list with its directory, its groups (name; `state` `open` or `closed` with `closed_at`, `closed_by`, `pins_sha256` and `digest_state`: `ok`, `mismatch` when the recorded digest does not match the pins, `null` without one; origin: the producer's calls of `plan` and the selections of either origin) and their pins (producer, version, `sha256`, `content_sha256`, size, unit, label, who pinned and when, `calls` of a plan set's pin: the places of its calls, `[]` for one added by hand, `null` for one written before; the state from the index: `ok`, `missing`, `sha256_mismatch`, `unknown`; for a local pin whether its command can be rebuilt: `rebuildable`, `not_rebuildable` with the producer's text, `unknown`), problems (an invalid project file, an unknown store, missing pins, a changed area); this card and each item of `GET /projects` say whether the session may change the project (`project_write`: its owner or an administrator, read on every request; the interface shows a change it may not make disabled with its reason); `attribution` and `terms_notice` (9.1) of every version its pins name that the index knows, merged: the lines of its data's origin, for a producer that names none its sidecar's `license.attribution`, as the export's `ATTRIBUTION.txt` |
| `PATCH /projects/{id}`, `PUT /projects/{id}/area`, `PUT /projects/{id}/stores/{producer}` | the owner or an administrator changes the name and description (`project.update`), sets or clears the area (`area_id` or `null`; `project.area`; another area or none while the project holds a closed set is `409 set_closed`, the set in `details.group`, [A-ADR-049](decisions/0049-projects-in-archiwista.md) erratum 9), or moves a producer's store entry to another configured store (`store`; `project.store`; written without `root` for the default store `nogat`, with it for a store added by hand, 4.7, [A-ADR-066](decisions/0066-default-store-and-projects-from-nogat-toml.md)); each answers the card; the project file is changed under its lock (`409 project_locked`, `invalid_project_file`, `unsupported_project_schema`) (A-ADR-049) |
| `POST /projects/{id}/groups`, `POST /projects/{id}/groups/{group}/pins` | the owner or an administrator pins versions the store holds, without the network, into a new set (`name`; written closed at once, or left open with `open: true`, which may name no versions: an empty set in the making) or an open set of either origin (the request recorded in `origin.selections`, pins of a plan set marked as added by hand): `from` (`local_state`, `catalog`, `file`) and either `versions` (store and version path) or `query` (the filters of `GET /slots`, every page); a version not present or without `sha256` is skipped with its reason, one pinned already is counted (a new set whose every version was skipped is left open); above 60,000 pins `400 too_many_pins`; a version of another store than the project's for its producer `409 other_store`; a closed set `409 set_closed`, versions of another producer than an open set's, or of several producers for a new open set, `409 set_producer`, no such set `404 group_not_found`; answers the card, what was pinned and skipped and the set's `state` (`project.pin`, with `open`) ([A-ADR-049](decisions/0049-projects-in-archiwista.md) erratum 6) |
| `POST /projects/{id}/groups/{group}/unpin`, `DELETE /projects/{id}/groups/{group}` | removes the named pins of an open set (`pins`: producer and version; a closed set `409 set_closed`) or the whole set in either state; the files stay in the store (`project.unpin`) |
| `DELETE /projects/{id}/groups/{group}/calls/{call}` | the owner or an administrator removes the call `call` (its place in `origin.calls`, as `files[].call` of the download's summary) from an open set: the place leaves every pin's `calls` (the higher ones shift down), a pin left with no call goes, hand pins and other calls' pins stay; the last call gone, the set is `local` again; answers the card; a closed set `409 set_closed`, no such call `404 call_not_found`, a pin written without `calls` `409 pins_without_calls` (a re-pin writes them); `project.unpin` with `call` ([A-ADR-049](decisions/0049-projects-in-archiwista.md) erratum 6) |
| `POST /projects/{id}/groups/{group}/close`, `POST /projects/{id}/groups/{group}/reopen` | the owner or an administrator closes a set in the making ("Zamknij zestaw"; no body): refused, in this order, for no such set (`404 group_not_found`), a closed set (`409 set_closed`), a waiting or running job writing into it (`409 set_job_active`, `details.job`: a download pinning into it or its re-pin), no pin (`409 set_empty`) and a pin not `ok` at the last scan (`409 set_pins_not_ok`, `details.counts` of `missing`, `sha256_mismatch`, `unknown` and the first 100 in `details.pins`); writes `state` `closed`, `closed_at`, `closed_by` and `pins_sha256` (`project.set_close`); reopening ("Otwórz do edycji") writes `state` `open` and removes the three (`project.set_open`), an open set `409 set_open`; both answer the card ([A-ADR-049](decisions/0049-projects-in-archiwista.md) erratum 6) |
| `DELETE /projects/{id}` | the owner or an administrator removes the project from Archiwista, never data → `204`: under its lock only what Archiwista wrote in the directory goes (`archiwista-project.json`, the area files of `areas/` and `obszary/`, `exports/` and `eksport/`), the data folder with its snapshots and every other file stay, the directory goes only when then empty; the project's access entry and its rows of the index go, no store is touched (the pinned versions stay); refused while a job of the project waits or runs (`409 conflict`, the job in `details.job`) and for a project file Archiwista cannot read (`409 invalid_project_file`, `unsupported_project_schema`); `project.delete` with `kept`, the earlier entries stay ([A-ADR-049](decisions/0049-projects-in-archiwista.md) erratum 2) |
| `POST /projects/{id}/migration` | the owner or an administrator moves a project written by 0.5.0 or older to 0.5.1's folder names, or with `{"check": true}` only plans it (4.7.2, [A-ADR-062](decisions/0062-english-project-folders.md)): `ProjectMigration` with `status` (`planned`, `migrated`, `unchanged`), `layout` before, `data_dir` and `data_dir_set`, `folders` (each `folder`, `old`, `new`, `action` `rename`, `move_entries`, `unchanged` or `conflict`, `entries`), `snapshot_files`, `manifest` (`area_path`, `call_options`, `layout`), `conflicts` and `scan_job` (the `own_scan` a run starts); offline; refused, nothing moved, for a file it cannot read (`409 invalid_project_file`, `unsupported_project_schema`), a waiting or running job of the project, a snapshot or a scan of its data folder too (`409 conflict`, `details.job`), a snapshot being made (`409 snapshot_running`), a held lock (`409 project_locked`) and an entry or the default data folder under both names (`409 migration_conflict`, `details.paths`, `details.conflicts`); `project.migrate` |
| `POST /projects/{id}/jobs` | a job over the project's groups (`kind`: `verify` — the pinned files hashed in the store, no network; `check` — the pins against the source; `repin` — exactly one group anew in the producer's update mode, its pins replaced after the whole run succeeded; `restore` — missing pinned versions downloaded again and kept by `sha256` or `content_sha256`; `groups` optional, every group by default) → `202` with the job; a re-pin and a restore need `project.write` and `store.write`, a check and a verification only visibility; one job per project (`409`); a group whose producer has no commands is `422 no_commands`, one whose versions have no command is refused for a re-pin (`422 command_not_rebuildable`); a re-pin of a closed set is `409 set_closed` before a job and again under the lock (the job then ends `partial`, no pin changed); the store must be configured (`409 unknown_store`); a retry asks the same ([A-ADR-049](decisions/0049-projects-in-archiwista.md)) |
| `GET /projects/{id}/activity` | whoever sees the project: its entries of the action log newest first, with a cursor — the project's changes (`project.*`) and its jobs (`job.start`, `job.retry`, `job.cancel`), with who, when, the outcome and the details, without the client address or session (D7, [A-ADR-049](decisions/0049-projects-in-archiwista.md)) |
| `POST /projects/{id}/exports`, `GET /projects/{id}/exports`, `GET /projects/{id}/exports/{name}/zip` | the owner or an administrator writes `exports/<name>/` (`eksport/` in a project not yet migrated, 4.7.2; `{name, groups?, zip}`): copies of the pinned files of every group or of `groups` in category folders with `README.txt` and `ATTRIBUTION.txt`, with `zip` also `exports/<name>.zip`, replacing an export of that name (`project.export`; a pin left out is counted); the list of exports (under both folder names) says whether each has a ZIP and whether the project changed after it; the ZIP route sends it to whoever sees the project; the QGIS set from v1.1 (8.4) |
| `POST /assistant/conversations`, `GET …`, `DELETE …/{id}` | from v1.2: conversations |
| `POST /assistant/conversations/{id}/messages` | from v1.2: message → SSE stream (text, tool calls, proposals, effects in the interface) |
| `GET /assistant/proposals/{id}` | from v1.2: proposal |
| `POST /assistant/proposals/{id}/execute`, `…/reject` | from v1.2: execution or rejection — only from the interface, with a CSRF token |
| `GET /settings`, `PUT /settings` | settings (`GET` any session; `PUT` in team mode an administrator); each store with `kartograf`, `obserwator` (Obserwator's raw root) and `obserwator_data` (its data root, `null` without one; [A-ADR-056](decisions/0056-obserwator-raw-and-data-roots.md)), each probed by its kind when new or moved (a root of the other kind: a problem with the reason `wrong_root`); from v0.4 also `network_jobs_per_person` (2) and `action_log_retention_days` (365); the table `[team]` of `config.toml` is neither shown nor changed here (10.2); the kind of years is each person's preference since v0.4 (`GET /preferences`), and a `year_types` an earlier build wrote into `config.toml` is ignored and named by `archiwista doctor` ([A-ADR-047](decisions/0047-team-shared-work.md) erratum 1); the base maps (5.4, 5.5, [A-ADR-061](decisions/0061-nogat-shared-base-maps.md)): `basemaps` (the ids of Nogat's catalogue the map offers, in its order; every entry when omitted, `[]` none; an unknown id is a problem of `basemaps[i]`), `basemap_mirrors` (a catalogue id → the http(s) address of the deployment's copy) and `basemap_extra` (own base maps: `id`, `name`, `kind`, `url`, `attribution`, `grayscale`), and the read-only `basemap_entries`, which `PUT` ignores and the action log leaves out: what the map offers in the catalogue's shape (`id`, `label`, `kind` `vector` or `raster`, `url`, `origin`, `minzoom`, `maxzoom`, `bounds`, `grey`, `default`, `credit` `{text, links}`, `blocks`), the allowed entries in the catalogue's order with their copies, then the own base maps (a WMS as a tile template, `default` false, `blocks` `null`), none in offline mode; the default store `nogat` is the first of `stores` and `<data_dir>/projects` of `nogat.toml` the first of `project_dirs` (5.5, [A-ADR-066](decisions/0066-default-store-and-projects-from-nogat-toml.md)), named in the read-only `derived`, which `PUT` ignores: `store` (`"nogat"`, or `null` without a default store), `directories` (each directory of the default store by its field, `kartograf`, `obserwator`, `obserwator_data`: `path`, `source` — `default`, `env`, `dotenv` or `file` — and `name`, the variable or key that gave it, `null` for a producer's default) and `project_dir` (`path`, `source` `file`, `name` the key of its `data_dir`, e.g. `[nogat] data_dir`; `null` without one); `PUT` keeps both in effect whether its body gives them back or leaves them out and never writes them to `config.toml` (a problem names a store or directory by its place in the body, the derived ones left out counted after the body's own; a store of the body with the id `nogat` beside the default store is refused), writes `default_store = true` when the body adds a store beside the default store, and keeps the download schedule (`[[schedule]]`, changed by `/schedule`, [A-ADR-065](decisions/0065-download-schedule.md)) |
| `GET /users`, `POST /users`, `PATCH /users/{id}`, `DELETE /users/{id}` | accounts and their roles (`admin`, `store_writer`) — administrator only; from v0.4 each with the state of its password (`password`: `none`, `set`, `temporary`, `expired`; `password_expires_at`), never a hash; the last administrator who can sign in cannot be removed, disabled or lose the role (`409 last_admin`) |
| `POST /users/{id}/password` | administrator, from v0.4: a temporary password generated by the server, answered once (`password`, `expires_at`: 72 h), to be changed at the first sign-in; ends the account's sessions |
| `DELETE /users/{id}/sessions` | administrator, from v0.4: ends every session and agent token of the account (its revocation time) |
| `GET /groups`, `POST /groups`, `PUT /groups/{id}/members`, `DELETE /groups/{id}` | groups (e.g. departments) and memberships — administrator only |
| `GET /directory` | any session, from v0.4: the enabled accounts (`id`, `name`) and the groups (`id`, `name`) to share a project with |
| `GET /projects/{id}/access`, `PUT /projects/{id}/access` | owner and visibility of a project (`public`, `users`, `group`, `private`) with a list of people and groups — owner or administrator; every change goes to the action log |
| `GET /log`, `GET /log/export` | administrator, from v0.4: the action log newest first (filters `actor`, `action`, `outcome`, `target`, `since`, `until`; a cursor); the export streams the same entries as `format=jsonl` or `csv` (cells that could start a formula are escaped), an attachment `archiwista_log_<UTC date>_<time>Z.<format>` (Nogat DEV-19.21), and is itself an entry (10.2) |
| `GET /preferences`, `PUT /preferences` | any session, its own preferences (the owner's in local mode; an agent's are its account's; the defaults before the first change): `year_types` (`hydro`, `meteo`: `hydrological` or `calendar`, by default hydrological and calendar; the numbering of the station routes without `year_type`, 6.7), `basemap` (the base map the map opens on in team mode, [A-ADR-061](decisions/0061-nogat-shared-base-maps.md): the id of one the map offers, an allowed entry of Nogat's catalogue or an own base map, offline or not (`basemap_entries` of `GET /settings`), `""` for "bez podkładu", `null` for the default; another value is `400 validation_error`, reason `unknown_basemap`, with `details.basemaps` the ids, unless it is the value already kept; the names an earlier Archiwista kept, "OpenFreeMap szary" and "OSM GUGiK szary (tylko Polska)", read as `openfreemap` and `gugik-osm`; outside team mode the browser keeps the map's choice) and `path_aliases` (at most 20 pairs `server` (an absolute prefix on the server) and `personal` (the same place on the person's computer), each at most 400 characters) applied only to paths shown and copied (`CopyPath.personal`: through the first alias whose server prefix holds the path, `null` without one), never to the server's access to files (10.2); `PUT` replaces them all (an omitted field takes its default) and is not logged ([A-ADR-047](decisions/0047-team-shared-work.md)) |
| `POST /api/feedback` (the page's own, outside `/api/v1` and the OpenAPI document: Nogat DEV-15.22, [A-ADR-069](decisions/0069-the-gui-components-and-the-pages-own-routes.md)) | any session: a report of "Zgłoś uwagę" (Hydrograf's mechanism and limits): `message` (1 to 5,000 characters, blank refused), `contact` (at most 200), `page_url` (at most 500), `diagnostics` (any JSON object of at most 100,000 characters as compact JSON: the interface's last 50 events, the view and its parameters, the environment; never a request body, a token or a file's content) → `201 {id, status: "ok"}`; kept with the account that sent it (none for the local owner) and the `User-Agent` (cut to 500); over a limit `400 validation_error`; not logged |
| `GET /api/admin/feedback`, `PATCH /api/admin/feedback/{id}`, `DELETE /api/admin/feedback/{id}` (the page's own, as above) | administrator (`feedback.manage`), every answer `Cache-Control: no-store` (as every answer under `/api/admin/`): the reports newest first (`limit` 1–200, default 50; `offset`) as `{items, total, unread_count}`, each report `{id, created_at, message, context, is_read}` with `context` `{user_id, contact, page_url, user_agent, diagnostics}`; marking one read or unread (`{is_read}`, a strict boolean; answers the report); deleting one (`{"status": "deleted"}`); an unknown report `404 not_found`, reason `feedback_not_found`; the view "Zgłoszenia" (6.5), `<nogat-admin-feedback>` |
| `GET /health` | versions of Archiwista, Kartograf and Obserwator, state of stores (producers' directories, a running job), index, the preview cache and the last scan of own data |
| `GET /server` | without a session, in local and team mode (from 0.9.0; Nogat AGI-6.7, [A-ADR-046](decisions/0046-team-sign-in-sessions-and-tls.md) erratum 3), also `HEAD`: Nogat's `nogat-server/1` (`schemas/nogat/server-1.schema.json`) with one service, `tool` `archiwista`, its `version` as `/health` reports it, `api` `{"1": "../v1"}` (relative to the document), `gui` Archiwista's entry of `[nogat.gui]` of `nogat.toml`, else `/`, and `capabilities`, each only when served: `stores`, `map`, `previews` (with the render pool), `projects`, `jobs`, `schedule` and `commands` (with the background jobs), `stations` (while the Obserwator plugin is available); no `instance`, `terms`, `attribution` or `terms_notice`; Latarnik and Goniec read it before a sign-in |

Outside `/api/v1`, `GET` and `HEAD /health` at the root of the server (from 0.9.0; Nogat
AGI-6.11, standard 1.11) is what uptime monitors check: without a session in local and team
mode, `200` with `Cache-Control: no-store` and `{"status": "ok", "app": "archiwista",
"version": "<installed version>"}`, read from none of the server's data (no index, state
database, store or producer), not in the OpenAPI document. `GET /api/v1/health` stays the
state the interface polls and `GET /server` the discovery document.

The API page `/api/v1/docs/` (from 0.9.0; Nogat AGI-6.12, standard 1.11) shows the OpenAPI
document to a person in local and team mode: `GET` and `HEAD` of `/api/v1/docs/`,
`/api/v1/docs/nogat-api-docs.js` and `/api/v1/docs/nogat-api-docs.css` answer Nogat's kit files
`nogat-api-docs.html`, `.js` and `.css` (kit 1.6.0, copied byte for byte into
`src/archiwista/api/nogat/`) as `text/html`, `text/javascript` and `text/css` with
`charset=utf-8`, `Cache-Control: no-cache` and an `ETag` (`304` when it matches), under a
`Content-Security-Policy` naming no other origin (`default-src 'self'`), without a session and
outside the OpenAPI document. `/api/v1/docs` answers `308` with `Location: docs/`, and the
former Swagger UI page `/api/docs` `308` with `Location: v1/docs/`. The page reads
`../openapi.json` with the origin's cookies and no header of its own, so the document answers
`GET` with the session's cookie alone (no `X-Archiwista-CSRF`; [A-ADR-046](decisions/0046-team-sign-in-sessions-and-tls.md) erratum 4) and
refuses a request without a session (`401 session_required`) in both modes; without a session
the page shows the server's refusal.

### 9.3 Examples

**Search** — `GET /api/v1/slots?q=N-34-130-D-d-2-4&versions=current&limit=1`

```json
{
  "items": [
    {
      "store": "zespol",
      "slot": "nmt/pl_1992_1m_evrf2007/N-34/130/D/d/2/4/N-34-130-D-d-2-4.asc",
      "name": "N-34-130-D-d-2-4.asc",
      "segment": {"path": "nmt/pl_1992_1m_evrf2007",
                  "label": "NMT 1 m · PL-1992 · EVRF2007",
                  "producer": "kartograf", "product": "nmt", "country": "PL",
                  "dataset_key": "pl.gugik.nmt_1m", "known": true},
      "unit": "N-34-130-D-d-2-4",
      "product": "nmt",
      "country": "PL",
      "status": "ok",
      "location": {"kind": "footprint", "reason": null, "source": "sheet"},
      "version": {
        "path": "nmt/pl_1992_1m_evrf2007/versions/N-34/130/D/d/2/4/2025-04-26_82710_fdd30535/N-34-130-D-d-2-4.asc",
        "label": "2025-04-26_82710",
        "label_source": "campaign",
        "data_date": "2025-04-26",
        "full_sheet": true,
        "sha256": "fdd30535e8085f861a106824ba4401a7e96187a6c54abc33511803acd87b4623",
        "size_bytes": 37798349,
        "crs": {"horizontal": "EPSG:2180", "vertical": "EPSG:9651"},
        "is_current": true,
        "pinned_by": [{"project": "raba", "name": "Raba", "group": "NMT 2023",
                       "sha256": "fdd30535e8085f861a106824ba4401a7e96187a6c54abc33511803acd87b4623",
                       "state": "ok"}],
        "…": "…"
      },
      "versions_count": 1
    }
  ],
  "next_cursor": null,
  "groups": {"footprint": 1, "country": 0, "none": 0},
  "attribution": [],
  "terms_notice": [],
  "stale": false,
  "stale_stores": []
}
```

**Availability** — `POST /api/v1/availability` with `{"area_id": "5f2b9c0e7d41a3b6",
"product": "nmt"}` returns `202` and the `availability` job; once it succeeded,
`GET /api/v1/availability?area_id=5f2b9c0e7d41a3b6&product=nmt` with `Accept-Language: pl`
returns its report (excerpt):

```json
{
  "area": {"id": "5f2b9c0e7d41a3b6", "name": "Kraków", "area_km2": 120.0, "countries": ["PL"]},
  "producer": "kartograf",
  "product": "nmt",
  "checked_at": "2026-10-20T08:15:02Z",
  "job_id": "3f9c1a7e5b2d4c60",
  "store": "zespol",
  "variant": {"horizontal": null, "resolution": "1m", "vertical_crs": null},
  "rows": [
    {"country": "PL", "year": 2023, "label": "pełne · 2 kampanie",
     "coverage": {"kind": "full_campaigns", "campaigns": 2, "full_share": 1.0, "percent": 100,
                  "below_one": false, "partial_sheets": 0, "missing_sheets": 0},
     "local": {"store": "zespol", "state": "some", "units": 5, "of": 12, "label": "pobrane 5/12"},
     "other_variants": 2, "variants": ["…"]},
    {"country": "PL", "year": 2022, "label": "częściowe · 58% · 4 ark. niepełne",
     "coverage": {"kind": "partial", "campaigns": 1, "full_share": 0.58, "percent": 58,
                  "below_one": false, "partial_sheets": 4, "missing_sheets": 0},
     "local": {"store": "zespol", "state": "none", "units": 0, "of": 9, "label": "niepobrane"},
     "other_variants": 0, "variants": ["…"]}
  ],
  "report": {"producer": "kartograf", "schema": "kartograf-availability/1", "ok": true, "…": "…"}
}
```

**Download** — `POST /api/v1/jobs`

```json
{
  "kind": "download",
  "producer": "kartograf",
  "store": "zespol",
  "calls": [{"command": "elevation download",
             "options": {"product": "nmt", "country": "pl",
                         "bbox": [561000, 239000, 573000, 249000], "bbox_crs": "EPSG:2180",
                         "sheet_system": "1992", "resolution": "1m",
                         "vertical_crs": "EVRF2007", "year": 2023}}],
  "plan_job": null,
  "pin": {"project": "raba", "group": "NMT 2023"}
}
```

Response `202`: the job (`Location: /api/v1/jobs/3f9c1a7e5b2d4c60`), e.g. `{"id":
"3f9c1a7e5b2d4c60", "kind": "download", "state": "queued", …}`. Event stream
(`GET /api/v1/jobs/3f9c1a7e5b2d4c60/events`):

```text
id: 3
event: progress
data: {"current":3,"total":7,"call":0,"calls":1,"unit":"N-34-…","status":"completed","message":""}

id: 4
event: notice
data: {"level":"info","code":"sheet_list","message":"(tekst Kartografa bez zmian)"}

id: 12
event: state
data: {"state":"succeeded","result":{"status":"ok","counts":{"new":7,"unchanged":5,"relabeled":0},"failed":0,"…":"…"}}
```

**Error from Kartograf** — `500`, `application/problem+json` (code `data_error`,
cause `kartograf_error`):

```json
{
  "type": "https://github.com/Daldek/Nogat/blob/main/standards/ERROR_REGISTRY.md#data_error",
  "title": "Invalid data",
  "status": 500,
  "detail": "(tekst ValidationError Kartografa bez zmian)",
  "instance": "/api/v1/map/sheets",
  "code": "data_error",
  "details": {
    "reason": "kartograf_error",
    "kartograf": {"exception": "ValidationError",
                  "message": "(tekst ValidationError Kartografa bez zmian)"}
  }
}
```

**Source unavailable** — `GET /api/v1/stations?…` with `Accept-Language: pl` without
Obserwator installed, `503`, `application/problem+json` (code `missing_dependency`, cause
`source_unavailable`, [A-ADR-024](DECISIONS.md#adr-024-data-sources-as-plugins-kartograf-required-imgwtools-optional); the station card, the Timeline and `GET /map/stations`
answer the same):

```json
{
  "type": "https://github.com/Daldek/Nogat/blob/main/standards/ERROR_REGISTRY.md#missing_dependency",
  "title": "Brak opcjonalnej zależności",
  "status": 503,
  "detail": "Źródło danych obserwator jest niedostępne: pakiet producenta nie jest zainstalowany: brak pakietu obserwator. Naprawa: zainstaluj zgodną wersję: pip install \"archiwista[obserwator] @ git+https://github.com/Daldek/Archiwista@v<version>\"",
  "instance": "/api/v1/stations",
  "code": "missing_dependency",
  "hint": "zainstaluj zgodną wersję: pip install \"archiwista[obserwator] @ git+https://github.com/Daldek/Archiwista@v<version>\"",
  "details": {
    "reason": "source_unavailable",
    "source": {"id": "obserwator", "state": "not_installed", "package_version": null,
               "supported_versions": ">=3.19.0,<4",
               "requirement": "archiwista[obserwator] @ git+https://github.com/Daldek/Archiwista@v<version>"}
  }
}
```

**Stations in an area** — `GET /api/v1/stations?area_id=raba&dataset=pl.imgw.hydro_daily&years=1951-2025&year_type=hydrological&limit=1`
with `Accept-Language: pl` (`coverage` has a separate entry for each variable of each
series of the station — never one for the whole station, P16; the `label` field is
interface text in the request's language with dates in the `RRRR.MM.DD` format,
structural fields in ISO; an excerpt: `H` and `T` have the fields of `Q`; illustrative
numbers)

```json
{
  "area": {"id": "raba", "name": "zlewnia.gpkg", "area_km2": 1470.0, "countries": ["PL"]},
  "counts": {"located": 14, "boundary": 2, "unlocated": 3, "hidden": 0},
  "items": [
    {
      "store": "zespol",
      "provider": "IMGW",
      "station_code": "149190310",
      "code": "149190310",
      "name": "STRÓŻA",
      "kind": "hydro",
      "meteo_kind": null,
      "river": "Raba",
      "hydrographic_code": "2138",
      "river_order": 12,
      "active": true,
      "established_year": 1951,
      "gauge_zero_m": 296.47,
      "river_km": 74.3,
      "elevation_m": null,
      "catalog": "2026-10-17",
      "catalog_version": "stations/versions/imgw_stations/2026-10-17_5c1d9a20/stations.geojson",
      "location": {"kind": "point", "longitude": 19.9247, "latitude": 49.7963,
                   "lon": 19.9247, "lat": 49.7963, "reason": null,
                   "source": "pl.imgw.hydro_now", "uncertainty_m": 150.0, "on_boundary": false},
      "series": [
        {
          "dataset": "pl.imgw.hydro_daily",
          "kind": "hydro",
          "time_unit": "day",
          "year_type": "hydrological",
          "years": {"from": 1951, "to": 2025},
          "series": "2026-08-31",
          "series_version": "series/versions/imgw_hydro_daily/2026-08-31_ab12cd34/series.json",
          "file": "series/versions/imgw_hydro_daily/2026-08-31_ab12cd34/stations/149190310.parquet",
          "sha256": "fdd30535e8085f861a106824ba4401a7e96187a6c54abc33511803acd87b4623",
          "license": "IMGW-PIB",
          "attribution": "Źródłem pochodzenia danych jest Instytut Meteorologii i Gospodarki Wodnej – Państwowy Instytut Badawczy. Dane Instytutu Meteorologii i Gospodarki Wodnej – Państwowego Instytutu Badawczego zostały przetworzone",
          "coverage": {
            "H": {"key": "H", "state": "continuous", "label": "ciągły · 1951–2025",
                  "first": "1950-11-01", "last": "2025-10-31", "complete_years": 75},
            "Q": {"key": "Q", "variable": "Q", "unit": "m3/s", "period": null,
                  "state": "gaps", "label": "luki 3% · najdł. 1981.06.02–1982.12.31",
                  "first": "1950-11-01", "last": "2025-10-31",
                  "known": {"from": 1951, "to": 2025}, "valued": {"from": 1951, "to": 2025},
                  "units": 27394, "with_value": 26804, "missing_share": 0.0215,
                  "percent": 3, "below_one": false,
                  "longest_gap": {"from": "1981-06-02", "to": "1982-12-31", "units": 578},
                  "gap_count": 12, "long_gaps": 2, "complete_years": 71,
                  "unknown_years": [], "accumulated": 0, "only": []},
            "T": {"key": "T", "state": "partial", "label": "częściowy · od 1972 · luki 12%",
                  "first": "1971-11-01", "last": "2025-10-31", "complete_years": 41}
          }
        }
      ]
    }
  ],
  "next_cursor": "…",
  "attribution": [
    "Źródłem pochodzenia danych jest Instytut Meteorologii i Gospodarki Wodnej – Państwowy Instytut Badawczy",
    "Dane Instytutu Meteorologii i Gospodarki Wodnej – Państwowego Instytutu Badawczego zostały przetworzone"
  ],
  "terms_notice": [
    "Regulamin danych IMGW-PIB: https://danepubliczne.imgw.pl/regulations",
    "Regulamin serwisu hydrologicznego IMGW-PIB: https://hydro.imgw.pl/#/regulamin"
  ],
  "stale": false,
  "stale_stores": []
}
```

**Datasets of the stations** — `GET /api/v1/stations/datasets?store=zespol` (the dataset
chip of the map; `variables` are the distinct keys of the stations' series, the first is
the default "Kolor punktów"; `name` is the producer's name of the segment)

```json
{
  "items": [
    {
      "store": "zespol",
      "dataset": "pl.imgw.hydro_daily",
      "name": "Dane hydrologiczne dobowe",
      "provider": "IMGW",
      "kind": "hydro",
      "time_unit": "day",
      "year_type": "hydrological",
      "years": {"from": 1951, "to": 2025},
      "series": "2026-08-31",
      "series_version": "series/versions/imgw_hydro_daily/2026-08-31_ab12cd34/series.json",
      "variables": [
        {"key": "H", "variable": "H", "unit": "cm", "period": null},
        {"key": "Q", "variable": "Q", "unit": "m3/s", "period": null},
        {"key": "T", "variable": "T", "unit": "degC", "period": null}
      ]
    }
  ],
  "attribution": [
    "Źródłem pochodzenia danych jest Instytut Meteorologii i Gospodarki Wodnej – Państwowy Instytut Badawczy",
    "Dane Instytutu Meteorologii i Gospodarki Wodnej – Państwowego Instytutu Badawczego zostały przetworzone"
  ],
  "terms_notice": [
    "Regulamin danych IMGW-PIB: https://danepubliczne.imgw.pl/regulations"
  ],
  "stale": false,
  "stale_stores": []
}
```

**Remembered year type** — `PUT /api/v1/preferences` with
`{"year_types": {"hydro": "hydrological", "meteo": "hydrological"}}` answers the
session's preferences, among them
`"year_types": {"hydro": "hydrological", "meteo": "hydrological"}`. After it the same
session's `GET /api/v1/stations?dataset=pl.imgw.meteo_precip_daily` labels in
hydrological years (`"year_type": "hydrological"` in each `series`), the same request
with `year_type=calendar` in calendar years without changing the preferences, and a
half-year characteristic stays in hydrological years; another person's session still
labels the meteo data in calendar years.

**Timeline of a page of stations** — `GET /api/v1/stations/timeline?dataset=pl.imgw.hydro_daily&river_code=2138&river_scope=tributaries&limit=200`
(the "Oś czasu" tab; each item's `series` is what
`GET /api/v1/stations/{code}/coverage?dataset=pl.imgw.hydro_daily` gives for the
station; one of its variables and three of its 75 years shown)

```json
{
  "area": null,
  "counts": {"located": 14, "boundary": 0, "unlocated": 3, "hidden": 0},
  "items": [
    {
      "store": "zespol",
      "provider": "IMGW",
      "station_code": "149190310",
      "code": "149190310",
      "name": "STRÓŻA",
      "kind": "hydro",
      "meteo_kind": null,
      "river": "Raba",
      "hydrographic_code": "2138",
      "active": true,
      "location": {"kind": "point", "longitude": 19.9247, "latitude": 49.7963,
                   "lon": 19.9247, "lat": 49.7963, "reason": null,
                   "source": "pl.imgw.hydro_now", "uncertainty_m": 150.0, "on_boundary": false},
      "series": [
        {
          "dataset": "pl.imgw.hydro_daily",
          "kind": "hydro",
          "time_unit": "day",
          "year_type": "hydrological",
          "years": {"from": 1951, "to": 2025},
          "series": "2026-08-31",
          "variables": [
            {
              "key": "Q", "variable": "Q", "unit": "m3/s", "period": null,
              "state": "gaps", "label": "luki 3% · najdł. 1981.06.02–1982.12.31",
              "longest_gap": {"from": "1981-06-02", "to": "1982-12-31", "units": 578},
              "complete_years": 71,
              "years": [
                {"year": 1981, "units": 365, "known": 365, "with_value": 152, "cell": "fraction"},
                {"year": 1982, "units": 365, "known": 365, "with_value": 0, "cell": "none"},
                {"year": 1983, "units": 365, "known": 365, "with_value": 365, "cell": "full"}
              ]
            }
          ]
        }
      ]
    }
  ],
  "next_cursor": "…",
  "attribution": [
    "Źródłem pochodzenia danych jest Instytut Meteorologii i Gospodarki Wodnej – Państwowy Instytut Badawczy",
    "Dane Instytutu Meteorologii i Gospodarki Wodnej – Państwowego Instytutu Badawczego zostały przetworzone"
  ],
  "terms_notice": [
    "Regulamin danych IMGW-PIB: https://danepubliczne.imgw.pl/regulations",
    "Regulamin serwisu hydrologicznego IMGW-PIB: https://hydro.imgw.pl/#/regulamin"
  ],
  "stale": false,
  "stale_stores": []
}
```

**Chart data** — `GET /api/v1/stations/149190310/series?variable=Q&from=1950-11-01&to=2025-10-31&max_points=2000`
(27,394 days → 14-day intervals; illustrative values)

```json
{
  "store": "zespol",
  "provider": "IMGW",
  "station_code": "149190310",
  "code": "149190310",
  "dataset": "pl.imgw.hydro_daily",
  "kind": "hydro",
  "time_unit": "day",
  "series": "2026-08-31",
  "series_version": "series/versions/imgw_hydro_daily/2026-08-31_ab12cd34/series.json",
  "file": "series/versions/imgw_hydro_daily/2026-08-31_ab12cd34/stations/149190310.parquet",
  "sha256": "…",
  "from": "1950-11-01",
  "to": "2025-10-31",
  "units": 27394,
  "interval": 14,
  "variables": [
    {
      "key": "Q", "variable": "Q", "unit": "m3/s",
      "points": [
        {"t": "1950-11-01", "min": 2.9, "mean": 3.6, "max": 5.1},
        {"t": "1981-06-03", "min": null, "mean": null, "max": null}
      ],
      "gaps": [{"from": "1981-06-02", "to": "1982-12-31", "units": 578}],
      "markers": [
        {"t": "1997-07-09", "kind": "max", "value": 412.0, "period": "annual", "end": "1997-07-10"}
      ]
    }
  ],
  "license": "IMGW-PIB",
  "attribution": [
    "Źródłem pochodzenia danych jest Instytut Meteorologii i Gospodarki Wodnej – Państwowy Instytut Badawczy",
    "Dane Instytutu Meteorologii i Gospodarki Wodnej – Państwowego Instytutu Badawczego zostały przetworzone"
  ],
  "terms_notice": [
    "Regulamin danych IMGW-PIB: https://danepubliczne.imgw.pl/regulations"
  ],
  "stale": false,
  "stale_stores": []
}
```

**Comparison** — `GET /api/v1/stations/compare?station=zespol/IMGW/149190310&station=zespol/IMGW/149200090&dataset=pl.imgw.hydro_daily&variable=Q&max_points=2000`
(one range and interval for both stations; the second has no series of the dataset;
`coverage` and `chart` as on the card and in the chart data above, shortened;
illustrative values)

```json
{
  "dataset": "pl.imgw.hydro_daily",
  "variable": "Q",
  "kind": "hydro",
  "time_unit": "day",
  "year_type": "hydrological",
  "from": "1950-11-01",
  "to": "2025-10-31",
  "units": 27394,
  "interval": 14,
  "stations": [
    {
      "store": "zespol", "provider": "IMGW", "station_code": "149190310",
      "code": "149190310", "name": "STROZA",
      "kind": "hydro", "river": "Raba", "hydrographic_code": "2138",
      "location": {"kind": "point", "longitude": 19.9247, "latitude": 49.7963,
                   "lon": 19.9247, "lat": 49.7963, "reason": null,
                   "source": "pl.imgw.hydro_now", "uncertainty_m": 150.0, "on_boundary": false},
      "years": {"from": 1951, "to": 2025},
      "series": "2026-08-31",
      "series_version": "series/versions/imgw_hydro_daily/2026-08-31_ab12cd34/series.json",
      "file": "series/versions/imgw_hydro_daily/2026-08-31_ab12cd34/stations/149190310.parquet",
      "sha256": "…",
      "license": "IMGW-PIB",
      "attribution": "Źródłem pochodzenia danych jest … zostały przetworzone.",
      "coverage": {"key": "Q", "state": "gaps", "label": "luki 3% · najdł. 1981.06.02–1982.12.31", "complete_years": 71, "…": "…"},
      "chart": {"key": "Q", "variable": "Q", "unit": "m3/s", "points": ["…"],
                "gaps": [{"from": "1981-06-02", "to": "1982-12-31", "units": 578}], "markers": []}
    },
    {
      "store": "zespol", "provider": "IMGW", "station_code": "149200090",
      "code": "149200090", "name": "PROSZOWKI",
      "kind": "hydro", "river": "Szreniawa", "hydrographic_code": "2136",
      "location": {"kind": "point", "longitude": 20.29, "latitude": 50.19,
                   "lon": 20.29, "lat": 50.19, "reason": null,
                   "source": "pl.imgw.hydro_now", "uncertainty_m": 150.0, "on_boundary": false},
      "years": null, "series": null, "series_version": null, "file": null, "sha256": null,
      "license": null, "attribution": null, "coverage": null, "chart": null
    }
  ],
  "attribution": [
    "Źródłem pochodzenia danych jest Instytut Meteorologii i Gospodarki Wodnej – Państwowy Instytut Badawczy",
    "Dane Instytutu Meteorologii i Gospodarki Wodnej – Państwowego Instytutu Badawczego zostały przetworzone"
  ],
  "terms_notice": [
    "Regulamin danych IMGW-PIB: https://danepubliczne.imgw.pl/regulations",
    "Regulamin serwisu hydrologicznego IMGW-PIB: https://hydro.imgw.pl/#/regulamin"
  ],
  "stale": false,
  "stale_stores": []
}
```

## 10. Security

### 10.1 Local mode (default)

Decision: [A-ADR-012](DECISIONS.md#adr-012-protecting-local-mode). Team mode (10.2, [A-ADR-046](decisions/0046-team-sign-in-sessions-and-tls.md)) keeps every rule of this section except
four: the address rules compare with its configured `origin`, the cookie is
`__Host-archiwista_session` with `Secure`, there is no startup token, and every request comes
over TLS.

- **Only `127.0.0.1`.** Running on any other address requires team mode
  with sign-in and TLS (10.2) — otherwise the server refuses to start.
- **The `Host` header** only `127.0.0.1:<port>` or `localhost:<port>`
  (protection against DNS rebinding).
- **Startup token:** random (128 bits) at every launch,
  single-use, valid for 10 min, in the **fragment** of the address opened by
  `archiwista serve` (`http://127.0.0.1:<port>/#token=…`) — the fragment does
  not reach the server, the access log or the `Referer` header. The UI
  exchanges it through `POST /api/v1/session` and removes it from the address
  (`history.replaceState`). Without a session, another user or process on the
  same computer gets `401`. No setting disables the token.
- **Session:** the `archiwista_session` cookie (`HttpOnly`,
  `SameSite=Strict`, `Path=/`); the actor is the "local user"
  (`actor` = `local`). Browsers send cookies to every port of a
  host, so the cookie alone is never enough ([A-ADR-012](DECISIONS.md#adr-012-protecting-local-mode) errata 2).
- **Session CSRF token:** a separate 128-bit session secret, returned only
  in the response to `POST /api/v1/session` and to a sign-in (not in a cookie and not in a
  `GET`).
  **Every** `/api` request — reads too — requires the `X-Archiwista-CSRF`
  header equal to this token (otherwise `403 csrf_rejected`). The exceptions: (from v0.4,
  [A-ADR-047](decisions/0047-team-shared-work.md)) a `GET` or `HEAD` of a file download (`…/file`) with the session cookie and
  `Sec-Fetch-Site: same-origin` or `none` passes without it, since a link cannot send a header
  and a page on another port of the host sends `same-site`; (from 0.9.0, [A-ADR-046](decisions/0046-team-sign-in-sessions-and-tls.md)
  erratum 4) a `GET` of the OpenAPI document `/api/v1/openapi.json` passes with the session
  cookie alone, as the API page reads it (9.2); a read from another site stays rejected.
  The UI keeps it in the `sessionStorage` of its own origin (scheme, host
  and port), so a page on another port of this computer does not know it; a new tab
  gets it from an open Archiwista tab (`BroadcastChannel`). It reads job
  events through `fetch` (with the header), not `EventSource`. A foreign page
  cannot set the header without CORS, and CORS is disabled. `DELETE
  /api/v1/session` ends the session (logout).
- **Links from sidecars:** the license address from a sidecar (data from a shared
  store) is a link only for `http(s)` to another computer — never to a
  loopback address.
- **`Origin` and `Sec-Fetch-Site`:** a present `Origin` must be the address of the
  server. A state-changing request with `Sec-Fetch-Site` (a browser) must
  have `Sec-Fetch-Site: same-origin` and `Origin`; a read with `cross-site` or
  `same-site` is rejected, while `none` (an address typed in or opened from the terminal)
  and `same-origin` pass. From v0.4 a `GET` or `HEAD` from another site passes when it
  is a top-level navigation (`Sec-Fetch-Mode: navigate` and `Sec-Fetch-Dest: document`
  or no `Sec-Fetch-Dest`) to a path outside `/api/` — a link on another site, or the
  redirect back from a sign-in proxy (Cloudflare Access) — and the interface it opens
  then reads `same-origin`; a frame (`iframe`), a subresource and every `/api/*` read,
  a file link included, from another site stay rejected (Fetch Metadata resource
  isolation policy). A client without `Origin` and `Sec-Fetch-*` (curl,
  an agent script) passes only with a session and the CSRF header — also
  for reads. UI files (the page `/`, the user guide `/guide` of [A-ADR-048](decisions/0048-the-user-guide.md), its old path `/instrukcja`, and
  `/static/…`) and from 0.9.0 the uptime path `/health` (9.2) do not require a session, `/api/*` (except the
  token exchange, from v0.4 `GET /session/methods` and the two sign-in routes of 10.2, and from 0.9.0 `GET /server` and the files and redirects of the API page `/api/v1/docs/` with the former `/api/docs`)
  does.
- **Further sessions (external agent):** a single-use token valid for 5 min
  is issued by the owner's browser session (`POST /api/v1/session/tokens`)
  or by the owner in the terminal (`archiwista token create`); an agent session does not
  issue tokens (`403 permission_denied`). The index holds only the SHA-256 hash
  of the token and who issued it (`id`, `kind`) — session roles and groups are
  read from the state database on every request, so revoking a role, disabling
  or deleting an account takes effect immediately (a disabled account ends its sessions).
  An agent session ends at the latest 12 h after start; `archiwista token create
  --revoke-all` immediately ends all agent sessions and invalidates
  unused agent tokens. Each session has a label (`label`), which
  jobs (`actor_kind`, `session`) and the action log (the permissions log before v0.4) record next to the
  actor. The server's access log ([A-ADR-057](decisions/0057-nogat-server-logs.md)) keeps no client address and drops the values
  of `token`, keys, search texts and names from a query.
- **Opening the browser:** `archiwista serve` does not put the address with the token
  on the browser's command line (readable by other accounts through
  `/proc`): it opens a file `open-<random>.html` (mode `0600`) in the private
  data directory, which redirects to the address; the file disappears after the token
  is used, after it expires and when the server stops. The address is also
  printed on a terminal, never when standard output is not one.
- **Request limits:** request body ≤ 4 KiB for the token exchange, ≤ 16 KiB for a sign-in
  (v0.4), ≤ 16 MiB for the pins of a set and ≤ 1 MiB for
  the remaining routes (checked before reading the body, also with
  `Transfer-Encoding: chunked`; `400 validation_error`, reason `request_too_large`); area files
  have their own limit of 50 MB. The server handles at most 100 connections at a time.
- **Private local data:** the data folder (state database, area copies), the state
  folder (index, job logs, scratch, logs) and the folder of the copies of the state
  database have mode `0700` (an existing one too), `archiwista`
  commands and worker processes run with `umask 077`;
  `archiwista doctor` warns when the data folder or the state folder is accessible to other
  accounts. What Archiwista writes in a project's directory (the project file,
  `areas/`, `exports/` and the directories it makes there, or their old names, 4.7.2) is not local data:
  each file gets the read and write bits of its folder, each directory all of
  them (`0640` and `0750` in a `0750` folder; [A-ADR-058](decisions/0058-project-files-take-the-folders-permissions.md)), so whoever may read
  the folder reads the project.
- **CSP:** `default-src 'self'; script-src 'self'; style-src 'self';
  worker-src 'self'; img-src 'self' data: blob: <basemaps>; connect-src
  'self' <basemaps>; font-src 'self'; object-src 'none'; base-uri 'none';
  form-action 'self'; frame-ancestors 'none'` — `<basemaps>` are the origins of the
  base maps the map offers (5.4, [A-ADR-061](decisions/0061-nogat-shared-base-maps.md); Nogat DEV-15.15): of the entries of Nogat's
  catalogue that `basemaps` allows, a copy of `basemap_mirrors` in its entry's place, and of
  the own base maps of `basemap_extra`, each once, as a browser writes an origin, never a
  scheme source, and none in offline mode; with every entry `https://tiles.openfreemap.org`
  and `https://mapy.geoportal.gov.pl` (MapLibre fetches tiles and TileJSON through `fetch`,
  so `connect-src` needs them too; the tiles of a vector base map stay on the origin of its
  TileJSON, which the kit checks before asking any); the MapLibre worker comes from the
  package as a module from the same origin, without `blob:`. Changing offline mode,
  `basemaps`, `basemap_mirrors` or `basemap_extra` reloads the page. Additionally
  `Referrer-Policy: no-referrer` and `X-Content-Type-Options: nosniff`. The UI libraries are
  in the package (no CDN — it also works without the internet).
- **File reading in v0.2:** isolated GDAL processes with an explicit format
  driver (`formats.py`), `GDAL_DISABLE_READDIR_ON_OPEN=EMPTY_DIR`,
  `GDAL_PAM_ENABLED=NO`, `PROJ_NETWORK=OFF`, `GDAL_SKIP` as a second
  line of defense, with a time and memory limit. The server does not open data for
  rendering; before the preview cache it checks `ref` and the visibility of the
  project. Tiles from `/api/v1` also require a session and CSRF.
- **Paths:** the API accepts only paths known to the index; the file to
  read is resolved (`realpath`) and must lie in the root of a
  configured store or the project directory; symbolic links
  leading outside the root are rejected. The same applies to checking links
  and project state in jobs. A project file that is a symbolic
  link outside the configured projects directory is not read:
  the project appears as invalid with the message `path_outside_root`.
- **Writing:** Archiwista has no code that writes to the store (in none
  of the producer directories); it writes
  only the index, the preview cache and logs (locally) and — at the
  user's command — in the project directory: the project file
  `archiwista-project.json` under its lock (4.7, [A-ADR-049](decisions/0049-projects-in-archiwista.md)), snapshots of own data
  in `<data folder>/.versions/` (4.7.1, from v0.2), the area's geometry file
  in `<project directory>/areas/` (GeoJSON from an area of the index, so it moves with the
  project directory) and the exports in `exports/` (8.4), or the same under their old
  names in a project not yet migrated, which only `project migrate` renames (4.7.2);
  and once, without a command, the `id` of a project file that has none, with the copy of
  the file before it (4.7).
- **Geometry files from the user:** content ≤ 50 MB; an archive is rejected
  before unpacking when the declared unpacked size exceeds
  200 MB or a member leaves the directory; reading in a worker process
  killed after 30 s (GDAL on untrusted input neither crashes nor
  blocks the server); geometry ≤ 100,000 vertices, with no silent
  simplification; the copy in the local working directory is removed after 7 days.
  GeoJSON is first read as JSON: a `crs` member of a type other than
  `name` (e.g. `link`, `url`) is rejected before GDAL; the reading process
  gets a minimal environment without proxies and credentials, with
  `GDAL_HTTP_PROXY` pointing to a closed local port, so GDAL fetches nothing
  from the network.
- **Secrets:** the model provider key only through the name of an environment
  variable (later: the system keyring); never in the browser,
  in API responses or in logs. Source credentials
  (`CLMS_CREDENTIALS_FILE`) — as in 5.6.
- **Dependencies:** pinned versions; a vulnerability audit of the locked PyPI dependencies
  (`pip-audit` in CI, DEV-13.6). External UI files
  (`src/archiwista/web/vendor/`) are built into the package, with no CDN. The
  directory has a `vendor.json` manifest: name, version, license, source
  (an npm package with the registry's `integrity` or an archive with sha256), for each
  file the path in the source (`from`) and the sha256 sum; exceptions are described
  (`modified`). The test `tests/unit/test_vendor_integrity.py` checks without
  the network that every file in the directory is in the manifest and has a recorded sum;
  an unknown or changed file is an error. Archiwista's own file
  (`vendor.json`) is excluded by name. The components of Nogat's former GUI kit in
  `src/archiwista/web/nogat/` (the menu "Aplikacje", the hand-off module, the strip of
  the providers' lines `<nogat-sources>`, the administrators' view `<nogat-admin-feedback>`,
  the base maps, [A-ADR-061](decisions/0061-nogat-shared-base-maps.md), the chart module, [A-ADR-060](decisions/0060-charts-are-nogats-kit-chart-module.md), and the
  map legend with its MapLibre control) are Archiwista's own code
  ([A-ADR-069](decisions/0069-the-gui-components-and-the-pages-own-routes.md)). The files still copied from Nogat (the tokens, the marks, the social
  image, the API page, the schemas and the reference modules) are never edited here:
  `schemas/nogat/README.md` lists each with its SHA-256, and the same test checks them. The three files of the API page (9.2), `nogat-api-docs.html`, `.js` and
  `.css` of kit 1.6.0, lie in `src/archiwista/api/nogat/`, copied byte for byte and never edited;
  `tests/integration/test_api_docs_page.py` pins their SHA-256 of Nogat's `nogat-kit.json`. The Python
  environment is pinned by `uv.lock` (`uv sync --locked`, DEV-6.3); Kartograf and Obserwator
  are pinned by tag in `pyproject.toml` (release 0.4.0: `v0.8.2` and `v3.2.0`; by commit while a producer's release is pending, REL-5.3). Updating an external library: download
  the package from the source, check `integrity`, replace the files and sums
  in the manifest in the same commit.

### 10.2 Team mode and permissions (model from v0.1, login from v0.4; extensions from v1.1 and v1.2)

- **Responsibility boundary ([A-ADR-029](DECISIONS.md#adr-029-store-write-role-and-project-sharing)):** Archiwista enforces permissions
  only within its own surface — the interface, HTTP API, CLI, agent tokens,
  preview cache. Security of the server and the share, as well as file system
  access, is the responsibility of the server administrator, not of Archiwista: a person
  with access to the share sees the files regardless of project visibility.
- **Model from v0.1:** every service and every request gets a `Principal`
  (`id`, `kind`, `roles`, `groups`) from `current_principal`; decisions are made in one
  place (`can(principal, action, resource)`, `visible_projects(principal)`).
  In local mode the `Principal` is the owner with the roles `admin`
  and `store_writer`, so it sees and can do everything; accounts, groups and project
  visibility can already be created in v0.1 (administrator API and CLI, state database
  4.3), and login of other people works from v0.4.
- **Team mode (v0.4, [A-ADR-046](decisions/0046-team-sign-in-sessions-and-tls.md)):** an explicit setting, the table `[team]` of `config.toml`
  (5.5): `enabled`, `origin` (the `https` address people open), `tls_cert` and `tls_key` (TLS
  in the server: both or neither), `trusted_proxies` (addresses or networks of at most 256
  addresses), `proxy_user_header`, `proxy_autocreate`. The server reads it when it starts;
  the API neither shows nor changes it, so no session can widen the server's exposure.
  `archiwista serve --host ADDRESS` listens outside `127.0.0.1` only in team mode and only
  (a) with TLS in the server, the files loaded before anything binds, or (b) with
  `trusted_proxies` and a specific address (not `0.0.0.0` or `::`), a loopback one when every
  trusted proxy is a loopback address; and only when an enabled administrator can sign in (a
  usable password, or the proxy header configured). Otherwise it refuses to start: exit 2,
  `validation_error`, reason `host_refused`, `tls_required`, `tls_unusable`,
  `proxy_bind_wildcard`, `proxy_bind_not_loopback` or `team_no_admin`, with a hint.
- **Demo mode ([A-ADR-073](decisions/0073-the-demo-mode.md)):** an explicit setting, the table `[demo]` (5.5). Anyone who
  reaches the server sees one closed set of one project, without a session, and nothing else.
  The answers come from an index that holds only the set; the routes, their query parameters and
  the fields of their answers are a closed list (`demo/shown.py`), a field that is not listed
  being empty. Another path answers `404 not_found` (reason `not_in_demo`), any method but `GET`
  and `HEAD` `403 forbidden` (reason `demo_read_only`), an unlisted parameter `400
  validation_error` (reason `not_in_demo`), and an error carries its code without the normal
  mode's text. The rules of `Host`, `Origin`, TLS and the proxy hold as below. No job, scan or
  schedule runs, no cookie is set and the action log gets no entry. Images missing from the
  preview cache are rendered by one process, at most 600 in 10 minutes together (`429
  rate_limited`). `GET /session/methods` answers `mode` `demo`, and `GET /session` the visitor
  every request acts as, with `demo` (`project`, `set`, `notice`). The notice is the file of
  `[demo]` read at that request, as blocks of plain strings (`kind`, `level`, `spans` of `text`
  and `href`, `items`); the page shows it before it loads anything else, as text and never as
  markup, with links to `http`, `https` and `mailto` only.
- **Transport in team mode:** every request comes over TLS: directly, or from a trusted proxy
  whose last `X-Forwarded-Proto` is `https`; any other answers `403 forbidden` (reason
  `tls_required`), and without TLS in the server a peer that is not a trusted proxy answers
  `403` (reason `proxy_required`). `Host` must be the host of `origin` and a present `Origin`
  must be `origin` (the rules of 10.1); `X-Forwarded-Host` is not read, so the proxy keeps
  `Host`. The client address of the action log, the limits and the session list is the peer,
  or behind a trusted proxy the right-most `X-Forwarded-For` address that is no trusted proxy.
  Every response carries `Strict-Transport-Security: max-age=31536000`. The API page
  `/api/v1/docs/` is served as in local mode (9.2), and there is no startup token.
- **Accounts and passwords (v0.4):** local accounts of the state database (4.3). A password is
  kept as an Argon2id hash (argon2-cffi defaults: 64 MiB, 3 passes, 4 lanes; rehashed at the
  next sign-in when the defaults grow) in a table of its own; no answer, log or export of the
  API shows it. A password is normalised to NFKC and has 12 to 1,024 characters of any
  composition, is not the account's id or name (ignoring case) and not one of the 3,000 most
  common passwords of at least 12 characters (a list in the package); nothing forces a
  periodic change. The first administrator is created on the server: `archiwista users add --id ID
  --role admin` and `archiwista users password --id ID` (no setup page on the network). An
  administrator gives a person a temporary password generated by the server (`POST
  /users/{id}/password`; shown once, valid 72 h), which must be changed at the first sign-in:
  until then the session may only read itself, change the password and sign out (`403`,
  reason `password_change_required`). The last administrator who can sign in (enabled, with
  a password that has not expired or through the proxy) cannot be removed, disabled or lose
  the role (`409 conflict`, reason `last_admin`).
- **Sign-in and sessions (v0.4):** `POST /session/login` with the account and the password.
  An unknown account, a wrong password, a disabled account and an account without a password
  give the same `401` (reason `login_failed`) after the same work (a stand-in Argon2id hash is
  verified when there is none); a correct temporary password past its end is `401
  password_expired`. At most two password hashes are computed at once (64 MiB each). A
  sign-in, a token exchange and a password change start a new session (a random 256-bit id,
  kept as its SHA-256 hash) and end the session of the cookie the request carried. The cookie
  is `__Host-archiwista_session` (`Secure`, `HttpOnly`, `SameSite=Strict`, `Path=/`), and every
  `/api` request carries the session's CSRF token as in 10.1. A session ends after 8 h without
  a request and 7 days after its start (an agent's after 12 h), at sign-out, when its account
  is disabled or removed, when its password changes (every other session and agent token of
  the account ends: `PUT /session/password`, with the current password) and when an
  administrator ends the account's sessions (`DELETE /users/{id}/sessions`, `archiwista users
  end-sessions --id ID`); a restart of the server ends every session. A person sees their live
  sessions and ends any of them (`GET /sessions`, `DELETE /sessions/{label}`). Sessions live in
  the server's memory; the command line ends them through the account's revocation time in
  the state database.
- **Guessing (v0.4):** after 5 failed sign-ins of one account name, or from one client
  address, every further attempt is refused without checking the password for 1 s, 2 s, 4 s…
  up to 15 min (`429 rate_limited` with `Retry-After`); a success clears both counts, which the
  server keeps in memory. Attempts at once count as the failures they may become: an attempt
  that could not start if those under way all failed waits 1 s, so attempts sent together
  pass no more than one after another. Every failure is in the action log.
- **Reverse proxy (optional, v0.4):** with `proxy_user_header`, a request from a trusted proxy
  carrying the header with an account id starts a session as that person (`POST
  /session/proxy`); the account must exist and be enabled (with `proxy_autocreate` a missing
  one is created without roles). Every later request of that session must come from a trusted
  proxy with the same value, else the session ends. The header from any other address is
  ignored and logged. The proxy authenticates as it likes (SSO, Active Directory through
  Kerberos or LDAP) and replaces any such header a client sent.
- **Groups** are managed in Archiwista (administrator API, CLI and the screen "Grupy"). Groups
  from LDAP/AD are deferred ([A-ADR-046](decisions/0046-team-sign-in-sessions-and-tls.md)): they need a directory client, the directory's
  credentials stored on the server and rules for groups in both places, while the proxy
  already brings sign-in against AD.
- **Agents:** an agent's token belongs to the account that issued it and acts with its roles
  (10.1); in team mode `POST /session/tokens` gives an address of `origin`, and `archiwista
  token create --user ID` issues one at the server's terminal (required in team mode, which has no
  local owner).
- **Roles:** a regular "user" (without roles: browsing the store, previews, projects
  visible to them, creating projects (from v0.4: the creator owns the project), changes to and
  sharing of their own projects with their data folder, snapshots in them;
  exports of their projects (the QGIS set from v1.1), from v1.2 conversations with the assistant; executing a proposal requires
  the permissions of the given action), "write to the store" (`store_writer`: actions
  that write to the central store through the producers' API — download, a project's re-pin
  and restore ([A-ADR-049](decisions/0049-projects-in-archiwista.md)), synchronization and IMGW series, from v0.6 merging; checked from v0.3),
  "administrator" (`admin`; administrator of the Archiwista system, not of the server:
  settings, stores and their scans, the download schedule (`schedule.manage`, [A-ADR-065](decisions/0065-download-schedule.md)),
  accounts, groups, permissions, all projects, the action
  log; from v1.2 the assistant provider). The `store_write_for_all` setting grants write access to the
  store to everyone.
- **Project visibility:** `public` (everyone), `users` (selected people),
  `group` (a selected group, e.g. a department), `private` (owner only);
  the administrator sees all. A project found by a scan without an entry has
  the visibility from the `default_project_visibility` setting (default `public`).
  The central store is visible to everyone; visibility covers the project, its own
  data, snapshots and pins ("Przypięta w:" (Pinned in:), search, previews of own
  data). An invisible project → `404 not_found`; visible but without
  permission for the action → `403 permission_denied`. Aggregate reports count
  all projects and give names only of the visible ones.
- **Projects in a team (v0.4):** every signed-in person creates a project in a project
  directory where none is yet and becomes its owner (decided 2026-10-26,
  [A-ADR-039](decisions/0039-project-changes.md) erratum 3); its visibility is `default_project_visibility` until the owner changes
  it on the sharing screen. The owner or an administrator sets the data folder; for an owner
  who is no administrator it lies inside the project's directory ([A-ADR-029](DECISIONS.md#adr-029-store-write-role-and-project-sharing) erratum 2). A
  scan of a project's data folder: anyone who sees the project, at most one waiting or running
  per person and one start per project a minute (`429`); scans of a store (`scan`,
  `footprints`, `link_check`) and of every project's folder: administrators and the
  scheduler.
- **Action log ([A-ADR-047](decisions/0047-team-shared-work.md)):** who signed in (and how), signed out or failed to sign in,
  changed a password, ended sessions, issued or revoked agent tokens; who changed accounts,
  roles, temporary passwords, groups, a project's access, owner or data folder, created a
  project or changed it (its name and description, area, stores, pins and groups, exports:
  [A-ADR-049](decisions/0049-projects-in-archiwista.md)), changed settings or the download schedule (`schedule.update`, with the entry
  before and after; also the server's reading of a schedule edited in the file, as the
  scheduler); who started, cancelled or retried a job (not
  the scheduler), downloaded a file, was refused an action (`403`), exported the log; from
  v1.2 who approved a proposal. Each entry: when (UTC), who (`actor`, `actor_kind`, the
  session's label), from where (the client address), what (`action`, `target`), the outcome
  (`ok`, `denied`, `failed`), the state before and after. It lives in the state database (the
  permissions log of v0.1 became it) and is append-only for Archiwista: no route or command
  changes or deletes an entry; entries older than `action_log_retention_days` (365) are
  deleted by the server, which logs it. Administrators read it (`GET /log`, "Dziennik",
  `archiwista log list`) and export it (`GET /log/export`, `archiwista log export`: JSON Lines
  or CSV with formula-safe cells); whoever sees a project reads its own entries, without the
  client address (`GET /projects/{id}/activity`, A-ADR-049 decision 14).
- **Shared queue (v0.4, [A-ADR-047](decisions/0047-team-shared-work.md)):** everyone sees every job of the queue (kind, store, who,
  state, progress); a job of projects the person does not see shows no more (`hidden`) and
  answers `404` at its own address. A planned download (`plan_job`) claims the positions it
  fetches when it starts; a position another active download of the store has claimed is not
  fetched again but reported as `taken` with that job and person ("pobierane przez Marka"),
  the download then ending `partial`, and a retry fetches it if that job failed it. A
  download without a plan of the same call as
  a running download of the store waits in the queue until that one ends. The warning about
  overlapping jobs stays (5.6). Downloads of projects stay one per project; two projects that
  share a unit may both fetch it (the producer writes it once).
- **Per-person limits:** a person runs at most `network_jobs_per_person` (2) network jobs at
  once, further ones wait (5.6); at most two file downloads at once (`429`); the scan limits
  above; assistant budget from v1.2.
- **File download over HTTP (v0.4, [A-ADR-047](decisions/0047-team-shared-work.md)):** a version of a store, an own file or a file
  of a snapshot (`…/file`, a member of a set by `member`): only what the index knows and the
  session sees, resolved inside its root (10.1, "Paths"); streamed with `Range`, as an
  attachment with its name, the type of its format, `nosniff` and no caching; never shown
  inline (a PDF too: a browser shows one only without a sandboxing CSP); no listing of
  directories; each download from its first byte is logged. A link of the interface carries no
  CSRF header: these `GET` routes accept the session cookie without it when `Sec-Fetch-Site`
  is `same-origin` or `none` (10.1).
- **Preferences per person (v0.4, [A-ADR-047](decisions/0047-team-shared-work.md)):** `GET`/`PUT /preferences` (the owner's in local
  mode): the kind of years for hydro and meteo data (6.7), which left the settings, the base
  map the map opens on in team mode (an id; outside team mode the browser keeps the choice,
  [A-ADR-061](decisions/0061-nogat-shared-base-maps.md)), and the path aliases of the person's computer (a prefix on the
  server and the same share on that computer, e.g. `/mnt/nas/` → `Y:\`), applied only to paths
  shown and copied ("Kopiuj ścieżkę", `CopyPath.personal`), never to the server's access to
  files; the store's path aliases of the settings stay for matching project files' store roots (4.6), and the
  widths of panels stay in the browser.
- Writes to the shared store still only through the producers (Kartograf,
  Obserwator) in the server's worker processes; parallel use of the CLI by
  team members is safe thanks to the producers' guarantees (exclusive write
  of a version) and Archiwista's lock of a project file (4.7).

### 10.3 Threats and protection

| Threat | Consequence | Protection |
|---|---|---|
| A foreign site sends requests to `127.0.0.1` (CSRF, DNS rebinding) | downloads, data reading | `Host`, startup token, CSRF token in a header, `Origin` and `Sec-Fetch-Site`, no CORS, `SameSite=Strict` |
| Another person on the same computer | access to the interface and local data | startup token kept off the command line (file `0600`), CSRF token in the header of every request (a cookie sent to another port is not enough), data and state folders `0700`, `umask 077` |
| A path outside the store in a request | reading of any file | only paths from the index, `realpath` within the roots |
| A malicious geometry file | crash or hang of a native library | worker process, size and time limits |
| Command injection into the assistant | unwanted actions | no executing tools, human confirmation (7.9) |
| API key leak | costs, abuse | key only in the server environment |
| Accidental mass download | gigabytes, load on sources | "Okno planu" (Plan window), additional confirmation thresholds, Kartograf's limits |
| Interruption during a write | corrupted store or project file | atomic writes by the producers (Kartograf; Obserwator — IMGW-2) and by Archiwista (the project file replaced whole under its lock); recognition of a leftover lock with instructions (4.7, 5.6) |
| Disclosure of the area of interest (basemaps, model provider) | project confidentiality | offline mode, local model, notice on first use |
| Unusual or corrupted IMGW archive (encoding, ZIP) | crash or hang of the parser | parsing only in Obserwator in a worker process, size and time limits, job error with Obserwator text |
| Guessing or reused passwords (team mode) | another person's account | Argon2id hashes, 12 characters and a list of common passwords, a growing wait per account name and per address, one answer and the same work for every failure, every failure in the action log (10.2) |
| A stolen or planted session (team mode) | acting as another person | TLS only, `__Host-` cookie with `Secure`, `HttpOnly`, `SameSite=Strict`, a new session id at every sign-in, 8 h idle and 7 days at most, revocation by password change, administrator and command line |
| A forged header of the reverse proxy | acting as any person | the header read only from `trusted_proxies`, ignored and logged from other addresses; a proxy on the server's own machine lets its other accounts forge it (remedy: a dedicated server, or TLS in Archiwista without the header) |
| Plain HTTP on the local network | passwords and cookies read on the way | no listening outside `127.0.0.1` without TLS or a trusted proxy, every request over TLS, HSTS |
| An owner points a project's data folder elsewhere on the server, or replaces it by a symbolic link out | files read, previewed and served to the project's viewers | a non-administrator's folder lies inside the project's directory; a folder inside it (the default `data/` or `dane/` too) is checked again after resolving links at every scan and snapshot; the general folder rules ([A-ADR-029](DECISIONS.md#adr-029-store-write-role-and-project-sharing) erratum 2) |
| Mass downloads over HTTP or crowding of the queue | load on the server, the share and the sources | two file downloads and two network jobs per person, fair dispatch, scan limits (10.2) |

## 11. Testing and verification

- **Gate (`scripts/gate.sh`, from Nogat's template):** `ruff format --check .`, `ruff check .`,
  `mypy src tests`, `pytest -m "not live and not perf and not smb"` with coverage; interface: browser tests
  (Playwright) and a syntax check of the ES modules; no build step
  ([A-ADR-028](DECISIONS.md#adr-028-ui-in-preact--htm-without-a-build-step)). Everything offline.
- **Test store:** a generator (`tests/fixtures/make_store.py`) builds a
  small store covering every product family (64 × 64 px rasters, small
  GeoPackage, ZIP, LAZ with a few points), versions and hard links,
  `full_sheet/`, `bbox/` clips, collections, HSG and edge cases:
  `kampanie/`, keys from development versions, unrecognised segments, files
  without a sidecar, `.incoming`. Contract test: Kartograf's `iter_store` (KA-1)
  on this store returns the expected list — the test store conforms
  to the Kartograf format, not to Archiwista's idea of it. Separately, a large
  synthetic store (50,000 slots) for performance tests (`-m perf`).
- **Test Obserwator catalog (from v0.5):** built by Obserwator (not Archiwista)
  from small fixture archives: several stations, both daily hydro file layouts
  (monthly until 2022, annual from 2023), CP1250, UTF-8 with BOM, lines
  in quotation marks, missing-data codes, statuses "8" and "9", the aggregate precipitation sum;
  archive versions (including `relabeled`), two versions of a dataset's series (current
  and outdated), a station catalog (a station without a location, `0,0`, coordinates
  with two decimal places) and edge cases (`.incoming/`,
  unknown contract version, unreadable sidecar, file without a sidecar). Contract test:
  Obserwator's `iter_store` (IMGW-10) on this catalog returns the expected list — the catalog
  conforms to the Obserwator format, not to Archiwista's idea of it — and its
  `command_for_version` (IMGW-21) answers a call or its coded refusal.
- **Unit and integration tests:** index (full scan, incremental,
  disappearances, store unavailable, hard links on a "share" without inodes);
  coverage labels (6.4) on recorded availability reports, including the
  "Kraków" area from real records of the sheet index; every API resource and
  RFC 9457 errors; background jobs (protocol, cancellation by signal and cooperative,
  restart → "przerwane" (interrupted), retry); previews of every family and cache
  keys; set (layers, CRSs and paths in `.qgz`, `README.txt`,
  attributions); assistant (tools, proposal validation, execution only
  with CSRF, hostile commands on recorded model responses).
- **Series labels and stations in an area (from v0.5):** the table of edge cases
  from 4.8.4 — zero gaps, one day of gap ("<1%"), rounding
  up (2.15% → "3%"), leap year, hydrological year boundary
  (31 X / 1 XI), labels separately for each variable (P16: a station with H but no Q has two different labels, the "Q: …" filter does not hide H), switching the year type for hydro and for meteo (P15; also
  remembering the choice, precedence of `year_type` from the URL and a
  half-year dataset staying in hydrological years), a station opened or
  closed within the range ("częściowy" (partial)), missing Q with H, unknown years, precipitation
  "brak zjawiska" (no phenomenon) = 0, the aggregate sum; no station disappears from the list
  because of gaps without an explicit filter (P14); station selection in an area
  (boundary, location uncertainty); objects without a location — location
  groups and counters, absent on the map, present in the "Katalog" (Catalog), attribute
  filters (P13, 4.3, 6.8), also for Kartograf files "without a footprint";
  the hydrographic code filter "exactly" and "with tributaries" on examples
  from the IMGW list (Raba `2138`, Mszanka `21382`, Stradomka `21388`; P19);
  a chart without interpolation of gaps.
- **Permissions (from v0.1, [A-ADR-029](DECISIONS.md#adr-029-store-write-role-and-project-sharing)):** a visibility matrix `public` /
  `users` / `group` / `private` × owner / person or group member
  from the entry / another person / administrator (also an agent with a token of each of them)
  at the level of services, API and CLI — several identities injected in tests,
  although local mode has a single owner; every route returning projects
  or pins in this matrix; `404` for an invisible project, `403
  permission_denied` for an action without permission; from v0.3 actions
  writing to the store with `store_writer`, without it and with `store_write_for_all`;
  rebuilding the index does not change the state database, export → import restores it.
  From v0.4 the matrix covers the team: administrator, store writer, user, an agent of each
  and a person signed in through the proxy × every action of the `Authorizer` and every route
  of 10.2 (sign-in, sessions, accounts, groups, sharing, data folder, scans, the queue, the
  log, files, preferences), with real sessions over TLS; a test performs every action of the
  action log and finds its entry; the refusals of `archiwista serve` outside `127.0.0.1` are
  tested one by one.
- **Compliance with producers:** an import test — Kartograf only
  in `src/archiwista/adapter/kartograf/`, Obserwator only
  in `src/archiwista/adapter/obserwator/`, the rest knows only `src/archiwista/sources/`
  (from v0.1 also a test with a mock second adapter); a parity test —
  a download through the Archiwista API and by the same CLI command on recorded
  source responses yields the same store (versions, `sha256`, sidecars
  with a frozen clock), and a group pinned from that download names exactly those versions (model: Kartograf's
  compliance tests, ADR-037 Z7), and from v0.5 likewise synchronisation
  and IMGW series against the `obserwator …` commands; supported version ranges
  of Kartograf (required dependency) and Obserwator (extra `[obserwator]`)
  in `pyproject.toml` (5.8).
- **Two configurations ([A-ADR-024](DECISIONS.md#adr-024-data-sources-as-plugins-kartograf-required-imgwtools-optional)):** CI runs the gate above with `[obserwator]` and its
  tests again without `[obserwator]`. Without Obserwator: IMGW tests
  are skipped with an explicit reason, and the interface, API and assistant behave
  according to "źródło niedostępne" (source unavailable) (station views hidden, the error
  `source_unavailable` in Polish, no IMGW tools in the assistant);
  the import test ensures that Archiwista starts without the `obserwator` package.
  With `[obserwator]`: tests of the Obserwator adapter and of the contract on a catalog built by
  Obserwator. The check of versions and schemas (`kartograf-meta/1`,
  `kartograf-store/1`, `obserwator-store/1`, `obserwator-data/1`, `obserwator-meta/1`, `obserwator-series/1`) has tests
  of compatibility and incompatibility with a message, and the plugin registry — a test
  with a mock second adapter registered through an entry point and a test of a
  broken plugin (an exception on loading does not bring the server down).
  The contract tests run against the producers' `develop` commits
  pinned in `pyproject.toml` (REL-5.3; early detection of breaking changes); one
  lock file for both configurations.
- **Interface:** Playwright offline on the test store with sources
  from recordings: the main flow (UC-01), the file card, a job with cancellation,
  project status and verification, from v1.1 the set, from v1.2 the assistant with a recorded model, from
  v0.5 stations in a catchment (UC-16), a station card with a chart with a gap (UC-17)
  and a new IMGW publication (UC-19);
  digital accessibility (axe) on key views; screenshots of key
  screens for comparisons.
- **Performance:** the targets from 4.5 on the synthetic store; measurement on a
  real SMB share as a deliberate scenario (`-m smb`).
- **Live tests (deliberately, `-m live`):** UC-01 (Kraków, NMT), UC-05,
  UC-06, from v0.6 UC-09 (border area, merged surface) and UC-20 (ČHMÚ
  stations), from v1.1 UC-10 (opening the set in QGIS — manually),
  from v0.5 UC-19 (`HEAD` of the hydro archives 2023–2025, synchronisation of one
  year) and the station catalog from the public IMGW API;
  data only in `<data-dir>` outside the repo and outside `/tmp`; a report
  with exact commands and results (paths as `<data-dir>`), kept outside the repository
  (ECO-116).
- **Proof of operation for every version:** starting the application
  (`archiwista serve`), going through the version's acceptance criteria (section 13)
  in the browser, with screenshots as its evidence.

## 12. Requirements for Kartograf and Obserwator

Gaps in the producers' public API that Archiwista needs filled
on their side, not on its own (the overlay rule SCOPE 3.3; [A-ADR-014](DECISIONS.md#adr-014-knowledge-of-the-store-format-only-in-kartograf), [A-ADR-019](DECISIONS.md#adr-019-two-store-producers-kartograf-and-imgwtools)):
Kartograf 0.8.0 (12.1–12.6) and Obserwator 2.1.1 (12.7–12.8). The names are
proposals — the producers' ADRs will settle them finally. All new Kartograf functions
follow its rules: keyword-only arguments (ADR-044
erratum 1), a `check_*` twin for writing operations (ADR-037 Z2),
`on_notice`, messages in Polish in ASCII (Z5), exceptions from the
`KartografError` hierarchy, export in `kartograf.__all__`, description in ARCH and USAGE,
CLI and API compliance tests; Obserwator rules — 12.7.

The "Wersja" (Version) column says from which Archiwista version the requirement blocks
(section 13).

### 12.1 KA — store reading

State (2026-10-18): KA-1..KA-6 accepted in Kartograf 0.8.0 (ADR-045, ARCH
3.3.1; branch `feat/archiwista-store-api` awaiting merge) — the names in the table are
final, and the "API" column describes the contract on which the v0.1 plan
is based. All functions are read-only; any number of `iter_store` calls
can run at the same time in separate threads (different segments, parts
of one segment from `list_partitions`, or disjoint `units` batches of one
segment; each generator consumes one thread), and so can `read_sidecar`,
`describe_segment` and `link_target`. Addendum 2026-10-19 (v0.1 measurements):
`list_partitions`, the `partition` argument and the mapping in `skip_versions` in the same
0.8.0 release — a scan on a share
splits the largest segment between threads, and an incremental scan and a view refresh
do not list known version directories (4.4).

| ID | API (proposal) | Purpose | Version |
|---|---|---|---|
| KA-1 | `list_segments(root) -> list[str]` — sorted `<product>/<variant>` of all real second-level directories (without symbolic links and directories with a dot), including unrecognised ones (1 listing of the store root + 1 per product); `list_partitions(root, segment, *, target=32) -> list[str]` — disjoint parts of a segment for parallel `iter_store` calls: `.` (segment level), `<directory>[/<directory>…]` (a hierarchy directory with the subtree under the standard path, `full_sheet/` and `versions/`) or `<directory>/.` (the directory alone, when its subdirectories are separate parts), split by levels until there are fewer parts than `target` (cost: 3 listings + up to 3 per split directory); `iter_store(root, *, segment=None, units=None, skip_versions=None, partition=None) -> Iterator[StoreEntry]` — versions, links (standard path, `full_sheet/`), leftovers (`kampanie/`, `.incoming` older than 24 h, segments outside the registry, files without a sidecar, unreadable sidecars); `units` narrows the walk to the hierarchy directories of the given units of a segment (sheet codes, TERYT, `<coords>`), without listing the whole segment; `partition` (requires `segment`, without `units`) reads one part of `list_partitions` — the sum of the parts gives the whole segment, each entry once; `skip_versions` — version directories known to the caller, relative paths `<segment>/versions/<hierarchy>/<label>_<sha8>`: a set — their files are returned without opening the sidecar (`sidecar=None`, `skipped=True`; cost: a directory listing); a mapping directory → data file names — a directory present in the parent's listing is not listed, and the given names (narrowed by `units`) are returned as skipped (cost: 0; a file deleted or added in such a directory is seen only by a walk without the mapping); `StoreEntry`: kind, segment, hierarchy, name, path, version path, label, `sha8`, sidecar, problem, `skipped`. Cost per entry: directory — 1 listing; link, `full_sheet/`, new version, unreadable sidecar — 1 sidecar read; skipped version and missing sidecar — 0 opens; a data file is never opened or `stat`-ed | an index without its own copy of the `data/` rules (4.2), a parallel scan by segments and their parts, an incremental one without re-reading and listing known versions, a fast view refresh (4.4) | v0.1 |
| KA-2 | `read_sidecar(path) -> Sidecar` — a typed, tolerant read of `kartograf-meta/1` (also from before ADR-031 and the 0.8.0-dev developer keys): fields from ARCH 3.2, the raw `dataset` and the recognised descriptor key, normalised: data year and date, campaign, submission number, release, full sheet, coverage, unit | filters, file card, data year ≠ download date (4.3) | v0.1 |
| KA-3 | `describe_segment(segment) -> SegmentInfo` — the inverse of `resolve_subdir`/`content_segment`: product, country, descriptor key, human-readable name (descriptor name + variant: resolution, height system, format, vintage, level), `known` | human-readable names ("NMT 1 m · PL-1992 · EVRF2007") | v0.1 |
| KA-4 | `file_footprint(entry, *, network=False, cache=None) -> Footprint \| None` — extent in WGS84 and native with the CRS and source (`request`, `sheet`, `header`, `unit`); offline for PL and TM33 sheet codes, job bboxes and headers; for TERYT (PRG), KU (RUIAN), SM5 (CUZK index) — with a `cache` owned by the caller (`MutableMapping[tuple[str, str], UnitExtent]` from Kartograf 0.11.0, `BBox` before; key `("teryt" \| "ku" \| "sm5", code)`), read also without network, and filled with `network=True` (from 0.11.0 also by reads of the store's boundary packages); also accepts a plan item (`PlanItem`). From Kartograf 0.11.0 (its ADR-065; [A-ADR-064](decisions/0064-map-extent-and-unit-outlines.md)) a file of one TERYT unit or KU also gets `unit` and `outline`, its unit's boundary in WGS84 simplified within 10 m, from the `cache`, the store's PRG or RUIAN country package (without network) or, with `network=True`, the unit index; an SM5 sheet keeps its envelope | map, area filter, highlighting of planned units (6.3, 7.4); the unit's boundary as the footprint of a file of one unit | v0.1 (`PlanItem`: v0.3; `unit` and `outline`: Kartograf 0.11.0, Archiwista 0.7.0) |
| KA-5 | `link_target(path) -> Path \| None` — the target of a standard path or `full_sheet/` from `extra.link_target`, confirmed by content on shares without stable inodes (it may read the whole file to compute SHA-256) | "current version" without inode logic (4.6) — on request only (the `link_check` job, 5.6); the scan takes the target from the link's sidecar (`StoreEntry.version_path`) | v0.1 |
| KA-6 | `pinned_transform(src_crs, dst_crs) -> PinnedTransform` — public access to `transform/crs.py` (`transform(xs, ys)`, `description`, `accuracy_m`) | footprints and vectors on the map without approximate operations (S-JTSK: about 100 m) | v0.1 |
| KA-7 | (optional, after the v0.1 measurements) store change log: a separate file per writing process (no shared file and no locks), with a list of new versions and re-pointed links | cheaper index refresh on SMB (4.4) | — |
| KA-8 | **Dataset key convention** (4.2.1) as a contract rule in ARCH: descriptor key = the sidecar's `dataset` in the form `<country>.<provider>.<dataset>[_<variant>]` (lowercase, dots between parts, underscores within); immutable after release; renaming only through an alias table (the raw `dataset` in the sidecar unchanged, a normalised `dataset_key` on read — like `_DEV_DATASETS`, `Kartograf/kartograf/store.py:186`); the provider in the sidecar's `provider` field (the descriptor's `provider_name`), not in the key | index, filters and pins based on the key without parsing the key; old sidecars readable after a rename | v0.1 (0.8.0 satisfies it in code; the rule is not written down) |

Notes on KA-8 (for Kartograf to decide, not required — Archiwista does not read
the key by parts): the supranational keys `eu.clms.corine`
and `global.isric.soilgrids` (`Kartograf/kartograf/sources/registry.py:2888,
2919`) have a scope rather than a country code in the first part (in the descriptor
`country` `EU` and `GLOBAL`) — 4.2.1 adopts this as a rule; `pl.gugik.nmpt`
(NMPT 1 m without `_1m`) is a known historical exception (a key from 0.7, ADR-031;
kept in ADR-041 and ADR-044) — unchanged.

### 12.2 KB — command catalog and generic invocation

| ID | API (proposal) | Purpose | Version |
|---|---|---|---|
| KB-1 | `data_commands() -> tuple[CommandInfo, ...]` — data commands (like `kartograf/project/commands.py::COMMANDS`) with products from the registry and options: name, kind (`str`, `int`, `flag`, `bbox`, `path`, `per_country`, `str_list`), allowed values from the registry and variants, whether required and dependencies (e.g. `cutout` requires `horizontal_crs`), CLI flag, description in Polish from `--help` | download forms without a copy of Kartograf's rules; product list; assistant tools; the same need in the QGIS plugin | v0.3 |
| KB-2 | `parse_command(argv) -> CommandCall` (`command`, `options`) — the same parser as `kartograf project add` | pasted command (UC-15) | v0.3 |
| KB-3 | `validate_command(command, options) -> None` — validation without network (the same as `add_project_task`); `ValidationError` with the name of the option concerned | errors at the right form field | v0.3 |
| KB-4 | `format_command(command, options) -> str` — the `kartograf …` text | "Polecenie Kartografa" (Kartograf command), assistant proposals | v0.3 |
| KB-5 | `run_command(command, options, *, root, update=None, plan=None, …)` and `check_command(…)` — invocation by command name; Kartograf returns the envelope `kartograf-result/1` (the report of the family, or the plan, in `result`) and has no `cancel` yet (request KC-1) | worker process without a switch over Kartograf functions | v0.3 |
| KB-6 | `command_for_file(sidecar) -> CommandCall` — the command that selects this file (from `request`, `dataset`, variant and year), offline; where the sidecar does not rebuild the call (land cover and collections chosen by a box, CZ collections by a box, the derived `soil hsg`) a refusal with `code` `unsupported` and `details.reason` `command_not_rebuildable` | the check, re-pin and restore of a version pinned from the store (4.7, [A-ADR-049](decisions/0049-projects-in-archiwista.md)); "Polecenie Kartografa" (Kartograf command) of the file card; `polecenia.sh` of an export (8.4, v1.1) | projects (released with v0.3 and v0.4, D2) |
| KB-7 | `find_admin_units(query, *, country, level) -> list[AdminUnit]` (code, name, level, envelope) — PRG and RUIAN, by name or code | choosing an area by municipality or county name; assistant tool | v0.3 (without KB-7: codes only) |

### 12.3 KC — long-running operations

| ID | API (proposal) | Purpose | Version |
|---|---|---|---|
| KC-1 | parameter `cancel: Callable[[], bool] \| None` in all download, check, HSG, merge and project functions and in `check_availability` — checked between units and transfer chunks; result: a partial report (`failed` with `kind="cancelled"`) without partial versions | cancelling from the interface without killing the process (5.6) | v0.3 |
| KC-2 | uniform `on_progress` in all of the above (in 0.8.0 the following lack it, among others: `download_soil`, `calculate_hsg`, `check_*`, `verify_project`, `check_availability`); `DownloadProgress` with a phase (`index`, `download`, `write`, `verify`, `compose`) and `bytes_done`/`bytes_total` | progress bar, also for national files of 0.3-25 GB | v0.3 |
| KC-3 | `PlanItem.size_bytes` — size of a plan item, when it is cheaply known (index record, `HEAD`, ATOM feed) | "ok. 265 MB" in the "Okno planu" (Plan window) and in proposals | v0.3 |

### 12.4 KD — extended availability

| ID | API (proposal) | Purpose | Version |
|---|---|---|---|
| KD-1 | sheet details in `AvailabilityCombination`: sheet → the record that Kartograf will download (campaign, flight date, full), and the completeness of each campaign separately | labels "pełne" (full) and "pełne · N kampanie" (full · N campaigns) (6.4) | v0.3 |
| KD-2 | `AvailabilityCombination.full_m2` — land of the area within the footprints of full sheets (from the same 1 m grid as `complete`) | "częściowe · 58%" (partial · 58%) (6.4) | v0.3 |
| KD-3 | availability report for PL images (orthophotomap, true ortho, intensity): years and sheet completeness from the WMS sheet index | summary of years for images | v0.3 |
| KD-4 | availability of releases of single-unit products (BDOT10k and its archive, BDOO, 3D models, CORINE): which units of the area have a package in a given release | release rows with a coverage label (6.4) | v0.3 |

### 12.5 KE, KF, KG — merging (section 8)

| ID | API (proposal) | Purpose | Version |
|---|---|---|---|
| KE | `build_mosaic` / `check_mosaic` (+ `kartograf elevation mosaic`, `kartograf imagery mosaic`; project items): input as a data selection or a list of versions; VRT or GeoTIFF on a common grid; reprojection pinned; derived product with `extra.derived` and `extra.source_files` | mode 1 (8.2) | v1.3 |
| KF | `build_cross_border` / `check_cross_border` (+ `kartograf elevation cross-border`) — R6 from the backlog: common grid, EVRF2007 on both sides, seam rule, seam report | mode 2, merged surface (8.3) | v0.6 |
| KG | `compare_versions` / `check_compare` (+ `kartograf elevation compare`): difference model with statistics and a significance threshold; later `compare_vector_versions` | mode 4, level 3 (8.5) | v1.3 |

### 12.6 KH — projects (withdrawn)

Withdrawn on 2026-10-31 (ECO-054, [A-ADR-049](decisions/0049-projects-in-archiwista.md)): Kartograf keeps no projects, so Archiwista
asks it for none of these; Archiwista writes its own project file.

| ID | API (proposal) | Purpose | Version |
|---|---|---|---|
| KH-1 | withdrawn: `set_project_root(project_dir, *, root)` | moving a project's store is Archiwista's own change of its file (`PUT /projects/{id}/stores/{producer}`, 4.6, 4.7) | — |
| KH-2 | withdrawn: `download_project(..., offline=True)` | pinning what the store holds needs no producer: Archiwista pins from its index (4.7) | — |

### 12.7 IMGW — requirements for Obserwator

Obserwator 2.1.1 (Beta, then named IMGWTools with the command `imgw`) had no store: `imgw fetch` wrote ZIP files flat
to `--output`, directly to the target file, without sidecars, checksums or versions,
and the daily and term meteo archives collided on names; the SQLite cache (WAL)
covered only hydro and kept the first loaded value (`INSERT OR
IGNORE`) (`IMGWTools/src/imgwtools/cli/fetch.py:28-67`,
`IMGWTools/src/imgwtools/core/url_builder.py:230-241`,
`IMGWTools/src/imgwtools/db/repository.py:226, 328, 434`). The requirements
below make
Obserwator a producer of the Obserwator catalog ([A-ADR-019](DECISIONS.md#adr-019-two-store-producers-kartograf-and-imgwtools), [A-ADR-020](DECISIONS.md#adr-020-imgw-data-format-own-sidecar-parquet-geojson)). Rules as
in Kartograf: named arguments only, a `check_*` twin for operations
that write, `on_progress`, `on_notice` (messages in Polish), `cancel`,
exceptions from the `ObserwatorError` hierarchy, export in `obserwator.__all__`, CLI = API,
offline tests on archive fixtures. The core stays light (`httpx`,
`pydantic`), and Parquet writing and reading go into an extra (e.g.
`obserwator[store]`). IMGW-2, IMGW-4 and IMGW-11 also fix errors
independent of Archiwista. A standalone requirements document for the Obserwator team
(goal, acceptance criteria, priorities, dependencies and rollout
order) was kept until Obserwator 3.0.0 met IMGW-1..IMGW-20; it is in the git
history (`git show 345a7d8:docs/IMGWTOOLS_REQUIREMENTS.md`).

ČHMÚ (CZ) stations from v0.6 (decided 2026-10-18; 4.8.6): Archiwista
needs IMGW-15..IMGW-19 in the same contracts (`obserwator-store/1`,
`obserwator-meta/1`, `obserwator-series/1`, `imgw-project/1` — additive changes according to
IMGW-13) and through the same read API, so that the Obserwator adapter can handle both
providers without a separate path. Obserwator implemented this as the
`CHMU` provider (display name "ČHMÚ") of the `obserwator` package (ADR-003 Obserwator,
accepted 2026-10-18; the value domains of `/1` widened before tag 3.0.0, and the provider
code — according to erratum D16 — in 3.0.0 instead of 3.1.0). A file not published by the source =
`unverifiable` with `error` `"nieopublikowany"`, not `missing`.

**Implementation state (conformance audit 2026-10-19):** Obserwator 3.0.0
(branch `slave` from `cb6af4f`, untagged) meets IMGW-1..IMGW-20; the table
gives names and signatures from 3.0.0 (ADR-001..ADR-003 Obserwator), while the goals, acceptance
criteria, the state of each requirement and Archiwista's answers to
the ADR-003 questions were in that document (sections 4 and 6.3), which is now in the
git history (`git show 345a7d8:docs/IMGWTOOLS_REQUIREMENTS.md`).
Writing the Obserwator catalog follows Kartograf's publication model (erratum
ADR-001 Obserwator of 2026-10-19, `cb6af4f`, instead of `renameat2`,
available only on Linux): hard links from `.incoming/`, the sidecar
of the main file commits the version last, and the `obserwator-store.json` marker
is also created through a hard link. Writing from Linux, macOS and Windows works,
on an SMB share — when the share supports hard links (a requirement
shared with Kartograf, 4.6 items 1 and 9); Obserwator has not yet run writing on real Windows
and macOS. In 3.0.0 (fixes on branch
fix/archiwista-compat-2): rolling back an interrupted publication without removing
files taken over by a concurrent write (IMGW-2), `meteo_kind`
in the station catalog (always empty in `cb6af4f`) and a regression test for name
collisions (IMGW-4).
Obserwator describes the criteria involving the network (live tests) as done; the audit
did not repeat them.

| ID | Requirement (names from Obserwator 3.0.0) | Why | Version |
|---|---|---|---|
| IMGW-1 | **Versioned store** (`obserwator-store/1`, 12.8): its own directory with an `obserwator-store.json` marker, never inside a Kartograf directory (nor the reverse); immutable versions `<label>_<sha8>` (identity = SHA-256 of the content; the label is a name — UTC date, with the same bytes under a different signal on the same day with a suffix `+<8 hex>`) of archives, the station catalog and dataset series; the catalog is append-only — no overwriting, deleting, permanent hard links (after publication each file has one name) and no mutable files; the current version is computed by the API (IMGW-10) from the rule in 4.8.1; paths independent of the current directory (in 2.1.1 `data_dir` and `db_path` were relative, `IMGWTools/src/imgwtools/config.py:35-39`; in 3.0.0 the store is independent of it, but the local IMGW-9 location file still lies by default in `./data`); the SQLite cache only locally, never in the Obserwator directory (3.0.0: cache removed); the marker and versions are created through hard links, so writing requires a file system with hard links, like the Kartograf store (without them `not_atomic`; 4.6 item 9) | versions, rebuildable sets and team work on SMB without locks; simpler semantics than ADR-036 of Kartograf means fewer places for the two implementations to diverge | v0.5 |
| IMGW-2 | **Atomic write**: a working directory `.incoming/<host>_<pid>_<token>/` on the same file system, a single read of the content (SHA-256), `fsync`, exclusive publication (error when the target exists; 3.0.0: Kartograf's model — files by hard links `os.link` into the version directory, the sidecar of the main file commits the version last; a directory without a sidecar is an interrupted publication, not a version: `current_version` skips it, `iter_store` reports `missing_sidecar`, the next write of the same content completes it; Linux, macOS, Windows and SMB with hard links), cleanup of leftovers older than 24 h; series files built locally and copied as ready bytes; flat download (2.1.1: `imgw fetch`; 3.0.0: `obserwator datasets download`) — `.part` and `os.replace`, and an incomplete file is never "already exists" (in 2.1.1 writing directly to the target file, `IMGWTools/src/imgwtools/cli/fetch.py:28-67`) | no half-written files after interruption and cancellation (5.6) | v0.5 |
| IMGW-3 | **Sidecar `obserwator-meta/1`** (12.8): `<file>.meta.json` next to each version, written once; a common envelope of fields from `kartograf-meta/1` and Obserwator fields (producer and its version, period, series schema, sources of the station catalog); `license.attribution` with IMGW formulas (4.8.5); 3.0.0: the `request` of dataset series is just the dataset key (input periods are in `series.json`), `license.id` `IMGW-PIB` or `CC-BY-4.0` with an additive `terms_url`, and datasets with a canonical form (ČHMÚ) have additive `content_sha256` and `content_form` | one logic of version, provenance and license in the index for both producers | v0.5 |
| IMGW-4 | **1:1 archives and separated names**: a public file catalog `archive_files(dataset, /, *, years=None, months=None, params=None, stations=None)` with a relative path as on the server and period fields; the archive slot from this path (`archive:<key>:<path relative to the dataset directory>`), so `dane_meteorologiczne/dobowe/klimat/2001/2001_01_k.zip` and `…/terminowe/klimat/2001/2001_01_k.zip` do not collide (in 2.1.1 in the flat `--output` the second file was silently skipped, `IMGWTools/src/imgwtools/core/url_builder.py:230-241`); the same layout in flat download (3.0.0: `obserwator datasets download`); IMGW station lists (`lista_stacji_hydro.csv`, `wykaz_stacji.csv`) also as archives | no silent skips; one file list for CLI, API and Archiwista | v0.5 |
| IMGW-5 | **Freshness and synchronization**: `check_store(root, /, *, datasets, years=None, months=None, stations=None, plan=None, …) -> StorePlan` without downloading — `HEAD` of archives (`ETag`, `Last-Modified`; `Content-Length` as the size in the plan) and a listing of published years; `years` required for `pl.imgw.*`, `stations` not allowed for them (selection error → `ObserwatorValidationError` with `details.option` before the network); statuses like `kartograf-plan/1` (`current`, `newer`, `missing`, `unverifiable`, `check_failed`) and the state of dataset series `series_state` by dataset slug (`current`, `outdated`, `missing`); JSON form `obserwator-plan/1` for `--plan`; `sync_store(root, /, *, datasets=None, …, plan=None, series=True, …) -> SyncReport` (plan or selectors): a new version only for different bytes, the same bytes under new headers = `relabeled` (new label, copy of the content — archives are small), items changed since the plan = `stale_plan` without downloading; item statuses `new`, `relabeled`, `unchanged`, `restored_by_content` (project), `failed`, `stale_plan`, `cancelled`, and for series `new`, `unchanged`, `cancelled`, `failed`; `download_hydro_data`/`download_meteo_data` return `DownloadResult` (`data`, `url`, `etag`, `last_modified`, `content_length`) instead of bare bytes (2.1.1: `IMGWTools/src/imgwtools/fetch.py:453-460, 549-556`) — a change incompatible with 2.x | "Sprawdź aktualność" (Check freshness) and "Pobierz nowsze" (Download newer) (UC-19); delayed and repeated IMGW publications (4.8.2) | v0.5 |
| IMGW-6 | **Parsers and normalization**: daily meteo parsers — climate (`k_d`) and precipitation (`o_d`) — alongside hydro (`IMGWTools/src/imgwtools/db/parsers.py:436-445`); records with a flag: value, missing, no phenomenon = 0, precipitation accumulated sum (4.8.3); detection of encoding, separator and quotes for all vintages 1951–2025 (in 2.1.1 checked for 2019–2024) | values and gaps without knowledge of the IMGW format outside Obserwator ([A-ADR-014](DECISIONS.md#adr-014-knowledge-of-the-store-format-only-in-kartograf)) | v0.5 |
| IMGW-7 | **Dataset series**: `build_series(root, /, *, dataset, …) -> SeriesReport` (`new`, `unchanged`, `cancelled`, `failed`) — a snapshot of all stations of the dataset from the current archive versions, including stations with gaps and without location (nothing is skipped because of missing data, P14): an `obserwator-series/1` Parquet file per station (columns `date`, `hydro_year`, `<V>_value`, `<V>_flag`) and the `series.json` index (12.8); the `hydro_year` column in all datasets, also meteo (both kinds of years for both kinds of data, P15); `source_files[]` = input archives; the same set of input `sha256` and the same schema version = `unchanged`, without writing (HSG pattern, ADR-036 D33) — it also protects against versions that differ only in the write bytes of the Parquet library; publication as in IMGW-2 | chart, coverage, set and Hydrolog without parsing archives | v0.5 |
| IMGW-8 | **Series coverage**: `summarize_coverage(records, /, *, dataset, station_periods=None) -> list[StationCoverage]` — separately for each variable of a station (P16; result per station × variable, no station aggregate): first and last date with a value, list of gaps (from–to), number of units with a value and accumulated sums (`with_value`, `accumulated`); stored in `series.json` together with the input periods (`periods`; in datasets with station files, ČHMÚ, also the station periods `stations[<code>].periods`) | labels of 4.8.4 for any range and kind of years without reading series ([A-ADR-021](DECISIONS.md#adr-021-coverage-labels-of-imgw-series)) | v0.5 |
| IMGW-9 | **Station catalog**: a versioned `stations.geojson` (RFC 7946) with the fields from 4.8.1 for hydro and meteo; sources and validation from 4.8.1 (public IMGW API → Obserwator local location file → user file `station_code,latitude,longitude[,source]`, which supplements locations only — a code present only in it goes to `CatalogReport.problems`, not to the catalog; `0,0` and points outside the country = no location); a station without a location is a full entry (`geometry: null` and the reason for the lack: `none`, `zero`, `outside_country`), never skipped (P13, [A-ADR-022](DECISIONS.md#adr-022-data-without-location-catalog-instead-of-the-map)); the hydrographic code as text (prefix comparison, P19) and the order from the IMGW list (rejected in 2.1.1, `IMGWTools/src/imgwtools/stations.py:284-292`); fix of the nonexistent field `riverName` (`IMGWTools/src/imgwtools/stations.py:349`); the `hydro-back` map API not required; `meteo_kind` = `climate` \| `precipitation` \| `null` (a station without a current series; ČHMÚ always `null`; Archiwista shows `null` as "rodzaj nieznany" (kind unknown), not an error): `slave` at `cb6af4f` always writes `null` — filled in 3.0.0 (fix on branch fix/archiwista-compat-2) | stations on the map, in the "Katalog" (Catalog) (also without location) and in the catchment; rebuildable station selection when sources change | v0.5 |
| IMGW-10 | **Read API** (the counterpart of KA): `store_info(root, /)` (contract versions, providers), `iter_store(root, /, *, kind=None, provider=None) -> Iterator[StoreEntry]` (entries `archive`, `series`, `catalog`, `pmaxtp`, `observation` and `problem` with `problem_code` — among others `.incoming/` older than 24 h, unreadable sidecar, unknown schema version, version directory without a sidecar (`missing_sidecar`: interrupted or ongoing publication, IMGW-2 — a non-critical and possibly transient problem), unknown directory; ČHMÚ signal observations are publication history, not versions or problems), `read_meta(path, /) -> Meta` (typed, tolerant; `path` = main file of the version or its sidecar), `current_version(root, /, *, slot)` (slots `archive:<key>:<path>`, `series:<key>`, `catalog:pl.imgw.stations` \| `catalog:cz.chmu.stations`; a damaged version in a slot → `ObserwatorDataError`, and the adapter then shows the slot's problems from `iter_store`; a directory without a sidecar is not a version and is skipped without error), `read_catalog(version=None, /, *, root=None, provider=None)`, `read_series_index(version, /)`, `read_series(version=None, /, *, root=None, dataset=None, station, variables=None, start=None, end=None) -> Iterator[NormalizedRecord]` | Obserwator adapter without its own file parser ([A-ADR-014](DECISIONS.md#adr-014-knowledge-of-the-store-format-only-in-kartograf), [A-ADR-019](DECISIONS.md#adr-019-two-store-producers-kartograf-and-imgwtools)) | v0.5 |
| IMGW-11 | **Command catalog and CLI = API** (the counterpart of KB): `data_commands()` (commands, options, allowed values, descriptions in Polish), `validate_command`, `format_command` → `obserwator …`, `run_command` and `check_command` with `on_progress`, `on_notice` (level, code, text — also the information about the purpose of data use, 4.8.5) and `cancel` checked between files; the CLI calls the same functions (in 2.1.1 `imgw fetch` downloaded with its own `download_file`, `IMGWTools/src/imgwtools/cli/fetch.py:12-67`); exceptions from the `ObserwatorError` hierarchy | forms, the "Okno planu" (Plan window), a command to copy, cancellation without killing the process | v0.5 |
| IMGW-12 | **Series export**: `export_series(version=None, /, *, root=None, dataset=None, station, variables=None, start=None, end=None, year_type=None, format="csv", path=None, …) -> Path \| Iterator[str]` (`station` and `path` named only; `path=None` = row stream) — UTF-8, separator `,`, decimal point, ISO dates, one header row with units, a year column in the chosen convention (`year_type`: `hydrological` or `calendar`, for hydro and meteo, P15; `None` = the numbering convention of the dataset's archives, i.e. the `year_type` of the `series.json` index), empty cell = missing, a flag column, the providers' lines in the trailing columns `attribution` and `terms_notice` (Nogat DEV-20.5; Obserwator 3.1.0 has no `attribution_source` and `attribution_processed`); all days of the station's continuous calendar, also those with gaps (P14) | set (8.4) for Excel, QGIS and Hydrolog (`daily_values`, `dates`), consumed by Archiwista from v1.1 | v0.5 (Obserwator) |
| IMGW-13 | **Schema versioning**: `obserwator-store/1`, `obserwator-meta/1`, `obserwator-series/1`, `imgw-project/1` (3.0.0 adds among others `obserwator-plan/1` and `obserwator-observation/1`) — within `/1` only additive changes, an incompatible change = `/2` and a reader of both versions in a transition period; read API version policy; offline contract tests on archive fixtures (CP1250, UTF-8 with BOM, quotes, both layouts of daily hydro files) | Archiwista declares the supported versions and does not read unknown ones instead of guessing | v0.5 |
| IMGW-14 | **Withdrawn (2026-10-31, ECO-054, [A-ADR-049](decisions/0049-projects-in-archiwista.md)):** the IMGW project manifest `imgw-project/1` and the project functions (`imgw project …`); Obserwator removes its projects and IMGW versions are pinned in Archiwista's project file `archiwista-project/1`; the command of a stored version is IMGW-21. The text of the requirement is in the history of this file | — | — |
| IMGW-15 | **Provider in the contract**: every dataset, sidecar, station catalog entry and project job carries a provider (`dataset` `cz.chmu.<dataset>`, `country` `CZ`, `provider` `CHMU` — machine identifier; display name "ČHMÚ" from the provider descriptor); station identity = provider + identifier (WIGOS for ČHMÚ); `store_info` lists the supported providers (identifier, display name, datasets, license); `provider` filter (`IMGW` \| `CHMU`) in `iter_store`, `read_catalog` and the command catalog; ČHMÚ archive slot = file path on the server (as in IMGW-4); change only additive in `/1` or `/2` with a reader of both (IMGW-13) | one adapter and one index for PL and CZ stations, without code collisions; the "ČHMÚ" badge without translation in Archiwista's code | v0.6 |
| IMGW-16 | **ČHMÚ archives, freshness and synchronization**: the datasets from 4.8.6 as 1:1 archives with an `obserwator-meta/1` sidecar (written as in IMGW-1..IMGW-3); `check_store`/`sync_store` for `cz.chmu.*` with a required `stations` (the unit of publication is the station — no "whole country"; `years` optional for hydro, not allowed for meteo; no combining with `pl.imgw.*` in one call), signal from the server directory listing, statuses as in IMGW-5; a file not published by the source = `unverifiable` with `error` `"nieopublikowany"` (synchronization: `unchanged` without a version; flat download: `not_published`), distinct from `missing` (file published, absent locally), without a job error; the same bytes under a new signal = `relabeled`, different bytes of the same canonical content (`content_sha256`, form `chmu-json/1`) = `unchanged` with the message `content_unchanged` and a signal observation (`observations/`, `obserwator-observation/1`); an `obserwator-plan/1` plan with the number of requests | freshness and "Pobierz nowsze" (Download newer) for ČHMÚ stations in the catchment; "nieopublikowany" (not published) as information, not a problem | v0.6 |
| IMGW-17 | **ČHMÚ station catalog**: a separate version of the provider's station catalog (slot `catalog:cz.chmu.stations`, `stations/versions/chmu_stations/`; hydro from `meta1.json`, `meta3.json` and the station list archive, meteo from `meta1-<YYYYMMDD>.json` and the station list archive) with the fields and validation of 4.8.1 (WGS84 position with source and uncertainty; outside CZ or `0,0` = no position, the entry stays); name, river, catchment hierarchy code (`HLGP4`) as text in `hydrographic_code`; SPA thresholds in the `thresholds` object | ČHMÚ stations on the map, in the "Katalog" (Catalog) and in the catchment | v0.6 |
| IMGW-18 | **ČHMÚ series and coverage**: `build_series` for `cz.chmu.*` (`obserwator-series/1`: the same columns, `null` → missing with a flag, `hydro_year` XI–X for hydro and meteo; `year_type` of the listing `calendar`; station periods `stations[<code>].periods`, so a year without a station file is unknown, not a gap; meteo also `<V>_quality` and `<V>_source_flag`); `summarize_coverage` separately for each variable (IMGW-8) written in `series.json`; `read_series`, `read_series_index` and `export_series` with unchanged signatures | coverage labels, chart and set for ČHMÚ stations the same as for IMGW | v0.6 |
| IMGW-19 | **ČHMÚ commands, project and license**: ČHMÚ synchronization and series commands in `data_commands()` with `format_command` → `obserwator …` (CLI = API, `cancel`); an `imgw-project/1` project with jobs of both providers (a job = one dataset, so one provider); restoring ČHMÚ pins with identical bytes or explicitly by content (`restored_by_content`, job state `content_match`); `license` CC BY 4.0 (`id` `CC-BY-4.0`, `terms_url`) with ČHMÚ attribution in archive sidecars, the catalog and series, and in the CSV export (in processed form with a note about the processing); `on_notice` messages in Polish | the "Okno planu" (Plan window), a command to copy, project jobs and attributions without Archiwista's knowledge of ČHMÚ | v0.6 |
| IMGW-20 | **Dataset key convention** (4.2.1): dataset key = `dataset` of the `obserwator-meta/1` sidecar and of the `series.json` listing in the form `<country>.<provider>.<dataset>[_<variant>]` (lowercase, dots between parts, underscores within: `pl.imgw.hydro_daily`, `cz.chmu.meteo_daily`); unchanged from the first release with the store; renaming only through the Obserwator alias table — raw `dataset` in the sidecar unchanged, normalized `dataset_key` from `read_meta` (`None` for an unknown key, not an empty string; 3.0.0: `DATASET_KEY_ALIASES`, `resolve_dataset_key`; model: `_DEV_DATASETS` of Kartograf); the provider only in the `provider` field (`IMGW`, `CHMU`), and the key prefix (`imgw`, `chmu`) is not its identifier (IMGW-15) | index, filters and pins based on the key without parsing the key; the same key contract as in Kartograf (KA-8); old sidecars readable after renaming | v0.5 |
| IMGW-21 | **The command of a stored version** (added 2026-10-31, ECO-054; the counterpart of KB-6): `command_for_version(version, *, root=None) -> CommandCall` for a stored archive or series version (a path relative to the store), offline and read-only; where the metadata does not rebuild the call, a refusal of its error class with `code` `unsupported` and `details["reason"]` `command_not_rebuildable` | the check, re-pin and restore of an IMGW version pinned from the store, the command shown for a version, `polecenia.sh` (4.7, 8.4, [A-ADR-049](decisions/0049-projects-in-archiwista.md)) | projects (released with v0.3 and v0.4, D2) |

### 12.8 Obserwator format contract (recommendation, A-ADR-020)

State: the contract is implemented in Obserwator 3.0.0 (ADR-001 and ADR-003
of Obserwator); the description below gives the form from 3.0.0, with the store in two
roots since Obserwator's ADR-017 (pin `0591b82`, [A-ADR-056](decisions/0056-obserwator-raw-and-data-roots.md)).

**Sidecar: its own `obserwator-meta/1`, not compatibility with `kartograf-meta/1`.**
Only its producer knows and develops the format ([A-ADR-019](DECISIONS.md#adr-019-two-store-producers-kartograf-and-imgwtools)), and the schema
name tells who wrote the file — a `kartograf-meta/1` sidecar from Obserwator would mislead
Kartograf's `read_sidecar`, the QGIS plugin and Hydrograf (e.g. through the field
`kartograf_version`). The spatial fields (`horizontal_crs`, `vertical_crs`,
`resolution`, `nodata`, `transform`) mean nothing for archives
and series; what is needed instead is units, missing-value codes, periods and stations. What
compatibility would have given is provided by a **common envelope** — the same field names and meanings:

| Field | Meaning in `obserwator-meta/1` |
|---|---|
| `schema` | `obserwator-meta/1` |
| `dataset`, `country`, `provider` | `pl.imgw.<dataset>` (e.g. `pl.imgw.hydro_daily`; key convention 4.2.1, IMGW-20), `PL`, `IMGW`; ČHMÚ — `cz.chmu.<dataset>`, `CZ`, `CHMU`; station catalog — `pl.imgw.stations`, `cz.chmu.stations` |
| `request` | what produced the file: archive — `server_path`, `year`, `month` (ČHMÚ also `station_code`, `param`); dataset series — only `dataset` (the full key; the periods of the inputs are in `series.json`: `periods`, and for ČHMÚ also `stations[<code>].periods`); station catalog — `user_locations` (the user's file name or `null`), and the sources in `extra.catalog` |
| `license` | `{id, attribution, url}` with the IMGW formulas (4.8.5); `id` `IMGW-PIB` (ČHMÚ: `CC-BY-4.0` and the additive `terms_url`); in the series sidecar (and the ČHMÚ catalog) the processing formula is appended after ". ", without a trailing period |
| `downloaded_at` | the moment the version was written (UTC, ISO 8601) |
| `sha256`, `size_bytes` | the content of the file; for dataset series — the content of the index `series.json`, which lists the `sha256` of each station file |
| `extra.version` | `label`, `label_source` (`last_modified`, `downloaded`, `inputs`; 4.8.1) |
| `extra.http` | `url`, `etag`, `last_modified`, `content_length` of the IMGW response |
| `extra.derived`, `extra.source_files[]` | dataset series: `series`, station catalog: `catalog`; series inputs (`name`, `file` — the path of the archive version, `sha256`, `label`; ČHMÚ also `content_sha256`, `content_form`), as in HSG (ADR-036 D33) |
| `content_sha256`, `content_form` | additive, optional, always together: the SHA-256 sum of the canonical form and its identifier (`chmu-json/1`) — only datasets with a canonical form (`cz.chmu.hydro_daily`, ČHMÚ station lists); the IMGW sidecars do not have these fields (read as `null`) |

Obserwator-only fields: `producer` (`obserwator`), `producer_version`,
`extra.period` (the year or month of the archive and the year type),
`extra.series_schema` (`obserwator-series/1`), `extra.catalog` (the station catalog
sources: URL, time, number of stations, `sha256` of the response; Obserwator does not store
the API responses themselves, because they carry current data). The envelope is also
a candidate for a common `store-meta/1`, should a third producer appear.

**Obserwator's raw root (`obserwator-store/1`) and data root (`obserwator-data/1`)** —
increment only (IMGW-1). Until Obserwator's ADR-017 both trees lay under one root with
the marker `obserwator-store.json`; the paths below each root are the ones that store had,
so the index and project pins keep them ([A-ADR-056](decisions/0056-obserwator-raw-and-data-roots.md)). A root of the other kind is refused
(`wrong_root`).

```text
<raw root>/                        settings field `obserwator`; written by store sync
  obserwator-store.json            {"schema": "obserwator-store/1", "tool": "obserwator", "created_at": "…", "producer_version": "…", "created_by": "obserwator …"}
  archives/versions/<directory on the server>/<file without extension>/<label>_<sha8>/<file>
                                   + <file>.meta.json
    e.g. archives/versions/dane_hydrologiczne/dobowe/2024/codz_2024/2025-08-28_7c41e0b2/codz_2024.zip
  archives/versions/<…>/<file without extension>/observations/<YYYY-MM-DD>_<sha8>.json
                                   observations of the ČHMÚ signal (obserwator-observation/1; not versions)
  pmaxtp/versions/…                PMAXTP cells (outside the MVP scope)
  .incoming/<host>_<pid>_<token>/  working directories (cleaned up after 24 h)

<data root>/                       settings field `obserwator_data`; built offline by Obserwator, read by Archiwista
  obserwator-data.json             {"schema": "obserwator-data/1", …}
  stations/versions/imgw_stations/<label>_<sha8>/stations.geojson        + stations.geojson.meta.json
  stations/versions/chmu_stations/<label>_<sha8>/stations.geojson   ČHMÚ station catalog
  series/versions/<dataset slug>/<label>_<sha8>/series.json + series.json.meta.json
                                            stations/<code>.parquet
    e.g. series/versions/imgw_hydro_daily/2026-08-31_ab12cd34/stations/149190310.parquet
  analyses/versions/<pl.imgw|cz.chmu>/<label>_<sha8>/analyses.json + analyses.json.meta.json
                                   Hydrolog's analyses of the stations (Obserwator's ADR-016)
  catchments/versions/imgw_catchments/<label>_<sha8>/catchments.json + catchments.json.meta.json
                                   CAMELS-PL catchments of IMGW-PIB's gauges (Obserwator's ADR-037)
  profiles/versions/<dataset slug>/<YYYY-MM>/<label>_<sha8>/profiles.json + profiles.json.meta.json
                                   Copernicus Marine's profiles of a month (Obserwator's ADR-047;
                                   listed as versions, never read, A-ADR-063)
  .incoming/<host>_<pid>_<token>/  working directories (cleaned up after 24 h)
```

**Dataset series (`obserwator-series/1`).** One version is a snapshot of all
stations of the dataset built from specific archive versions: one Parquet file per
station (a continuous calendar from the first to the last record of the station;
columns: `date` — the calendar date (in monthly and half-year datasets
the start of the period), `hydro_year` in all datasets (also meteo, P15),
and for each variable `<V>_value` and `<V>_flag` (`value`, `missing`,
`no_phenomenon`, `accumulated`); half-years — also `period`, `<V>_start`,
`<V>_end`, `<V>_occurrences`; ČHMÚ meteo — `<V>_quality`
and `<V>_source_flag`; units in the file metadata — `units`, JSON, e.g.
`degC`) and the index `series.json` with the numbering convention of the dataset's archives
(`year_type`; this is not the year type of the view — that is chosen by the user, 6.7;
ČHMÚ — `calendar`), the periods of the inputs (`periods`) and — for each station —
its file, its `sha256`, the number of rows, the variable coverage (IMGW-8; per
variable `unit`, `first`, `last`, `with_value`, `accumulated`, `gaps`,
in half-years keys with the period, e.g. `Q_min@winter`) and — in datasets
with station files (ČHMÚ) — its `periods`. From the index
Archiwista builds the coverage index in a single read; it reads the Parquet files
only for the chart and the set. Sidecar and index (excerpts, illustrative values):

```json
{
  "schema": "obserwator-meta/1",
  "producer": "obserwator",
  "producer_version": "…",
  "dataset": "pl.imgw.hydro_daily",
  "country": "PL",
  "provider": "IMGW",
  "request": {"dataset": "pl.imgw.hydro_daily"},
  "license": {"id": "IMGW-PIB",
              "attribution": "Źródłem pochodzenia danych jest Instytut Meteorologii i Gospodarki Wodnej – Państwowy Instytut Badawczy. Dane Instytutu Meteorologii i Gospodarki Wodnej – Państwowego Instytutu Badawczego zostały przetworzone",
              "url": "https://danepubliczne.imgw.pl/regulations"},
  "downloaded_at": "2026-10-17T12:00:00.000000Z",
  "sha256": "ab12cd34…",
  "size_bytes": 0,
  "extra": {
    "version": {"label": "2026-08-31", "label_source": "inputs"},
    "derived": "series",
    "series_schema": "obserwator-series/1",
    "source_files": [
      {"name": "codz_2025.zip",
       "file": "archives/versions/dane_hydrologiczne/dobowe/2025/codz_2025/2026-08-31_5e0c1a77/codz_2025.zip",
       "sha256": "5e0c1a77…", "label": "2026-08-31"}
    ]
  }
}
```

```json
{
  "schema": "obserwator-series/1",
  "dataset": "pl.imgw.hydro_daily",
  "year_type": "hydrological",
  "periods": [["1950-11-01", "2025-10-31"]],
  "stations": {
    "149190310": {
      "file": "stations/149190310.parquet", "sha256": "…", "rows": 27394,
      "variables": {
        "Q": {"unit": "m3/s", "first": "1950-11-01", "last": "2025-10-31",
              "with_value": 26804, "accumulated": 0,
              "gaps": [["1981-06-02", "1982-12-31"], ["2003-01-14", "2003-01-25"]]},
        "H": {"unit": "cm", "first": "1950-11-01", "last": "2025-10-31",
              "with_value": 27394, "accumulated": 0, "gaps": []}
      }
    }
  }
}
```

The ČHMÚ dataset index has `year_type` `calendar`, and for each station its
periods, e.g. `"periods": [["2004-01-01", "2004-12-31"], ["2006-01-01",
"2006-12-31"]]` — a year without a station file (here 2005) is unknown, not a gap
(4.8.4).

**Schema versioning (IMGW-13):** `obserwator-store/1`, `obserwator-meta/1`,
`obserwator-series/1` and `imgw-project/1` change additively (3.0.0 added,
among others, the fields `content_sha256`, `content_form`, `terms_url`, station periods
and the schema `obserwator-observation/1`); an incompatible change is `/2`
and a reader of both versions during the transition period. Archiwista declares the
supported versions, and a directory in an unknown version it does not read, only
reports it (UC-13).

**Obserwator 3.2.0: additions within `/1` (Nogat ECO-085; its ADR-030 to ADR-032;
Archiwista 0.4.0, [A-ADR-059](decisions/0059-obserwator-3.2.0.md), 4.8.7).** A new value of an existing field or a new form of
an identifier stays at `/1` when a reader that does not know it can skip it and every
consumer is changed first. The values Archiwista reads:

| Where | Addition | Archiwista |
|---|---|---|
| `obserwator-meta/1` | optional `tier` (`telemetry`, `operational`; absent: `verified`) and `publication` (`public`, `private`; absent: public), written only on a version of a dataset whose tier is not `verified` | `EntryMeta.tier`, `.publication`; the index, `Version.tier`, `Version.publication` (`null` for none) |
| raw root | captures: archive versions of one dataset and UTC day (`archive:<key>:<YYYY-MM-DD>.jsonl.gz`, e.g. `pl.imgw.hydro_operational`, `pl.imgw.hydro_current`), sealed by `store sync` from the spool `<state_dir>/obserwator/captures/`; IMGW-PIB's monthly telemetry (`pl.imgw.hydro_telemetry`, tier `telemetry`); ČHMÚ's `recent` (operational) and its validated hourly years | archive versions, listed with their tier and publication |
| data root, slot grammar | one slot per calendar month of a sub-daily series, `series:<key>:<YYYY-MM>`, in `series/versions/<slug>/<YYYY-MM>/<label>_<sha8>/` (`pl.imgw.hydro_subdaily`, `cz.chmu.hydro_subdaily`); `series.json` with `month` and `tiers`, the sidecar with `request.month` | `series_dataset` takes both forms; the months joined into one series (4.8.7) |
| `time_unit` | `hour` (coverage as UTC times `YYYY-MM-DDTHH:MM:SSZ`, gaps of hours) and `week` (each reading at its date; a gap named by the Mondays of its first and last week); `ten_minutes`, `snapshot` and `statistics` of datasets that build no series | `hour` and `week` indexed with their coverage; any other unit of a series skipped (`unsupported`, reason `series_unit`; `skipped_series`, `series_skipped`) |
| station catalog | the kind `groundwater` with `groundwater_kind` `bore` or `spring`; `location_source` `cz.chmu.groundwater_now`, `cz.chmu.groundwater_stations` and `pl.imgw.meteo_details`; the variables `H_asl` [m] and `spring_yield` [l/s] | `Station.groundwater_kind`, `kind` `groundwater`; the product „Stacje wód podziemnych” |
| ČHMÚ groundwater archives | `cz.chmu.groundwater_daily` and `cz.chmu.groundwater_weekly` (series), `cz.chmu.groundwater_recent` (operational, no series), the statistics `cz.chmu.groundwater_characteristic` (`time_unit` `statistics`, `archive_scope` `station`) | the statistics and `recent` are archive versions without series |

### 12.9 What we do not require

- No Archiwista fields in sidecars; no Archiwista file
  in the store (store identifier, index, locks).
- No interface logic in Kartograf: coverage labels, preview styles
  and the QGIS project belong to Archiwista.
- No changes to the formats `kartograf-meta/1`
  and `kartograf-plan/1` beyond the listed extensions (new fields
  are additive; derived products use the HSG shape).
- From Obserwator — likewise: no Archiwista fields or files
  in Obserwator's roots, no interface logic (coverage labels are computed by
  Archiwista from the gap lists), no dependency on Kartograf (and vice versa);
  the `hydro-back` map API is not required (4.8.1).

## 13. Roadmap (v0.1 → v1.0 MVP → v1.x)

MVP = v1.0 (decided 2026-10-17, [A-ADR-025](DECISIONS.md#adr-025-mvp-scope-and-release-order); v0.6 "PL + CZ" is in the MVP — erratum 3, 2026-10-18). The order and scope of releases are defined by [`docs/SCOPE.md`](SCOPE.md); this section keeps the scope details of the individual versions and the acceptance criteria. First come the functions that do not require new Kartograf functions, and later the modes that depend on its releases. IMGW data (v0.5) waits for an Obserwator release with the contract (12.7), and v0.6 — for KF in Kartograf and the ČHMÚ stations in Obserwator (IMGW-15..IMGW-19); the source interface and the plugin mechanism are created in v0.1 ([A-ADR-024](DECISIONS.md#adr-024-data-sources-as-plugins-kartograf-required-imgwtools-optional)), so the Obserwator adapter (extra `archiwista[obserwator]`) requires no rebuild. The release after v0.2 holds v0.3, v0.4 and the projects of [A-ADR-049](decisions/0049-projects-in-archiwista.md) together (D2, decided 2026-10-31); "Projects" below gives their scope and criteria.

| Version | Scope | Requires from producers |
|---|---|---|
| v0.1 "Browser" | local, read-only: index, "Mapa" (Map), "Katalog" (Catalog), File card, Projects (preview), Store (state), local state of an area; source plugin mechanism with a dummy second adapter; permissions model (state database, `Principal`, project visibility, administrator API and CLI) | KA-1..KA-6, KA-8 |
| v0.2 "Previews" | previews, the Fan and the Timeline for local data, metadata comparison and the curtain; project own data and snapshots | — |
| v0.3 "Actions" | availability at the source with labels (PL and CZ heights, PL images, releases of single-unit products), Plan window, downloading, background jobs, freshness, project actions (since [A-ADR-049](decisions/0049-projects-in-archiwista.md) those of "Projects"); preliminary preview building; the "write to store" permission checked during actions | KA-4 for plan items, KB-1..KB-5, KB-7, KC-1..KC-3, KD-1..KD-4 |
| v0.4 "Team" | server on the local network: sign-in (local accounts, optionally a reverse proxy), sessions, account and group management and the project sharing screen in the interface, TLS, action log, shared queue without double downloads, limits per person, file download, preferences and path aliases per person; groups from LDAP/AD deferred ([A-ADR-046](decisions/0046-team-sign-in-sessions-and-tls.md)) | — |
| Projects ([A-ADR-049](decisions/0049-projects-in-archiwista.md); in release 0.3.0 with v0.3 and v0.4) | the project file `archiwista-project/1` of Archiwista: area, stores, groups of pins from "Stan lokalny", the "Katalog", the file card and the plan window; the jobs verify, check, re-pin and restore; the project card with its activity; the exports of copies in category folders with `README.txt` and a ZIP; the command of a version on the file card | Kartograf: KB-6; Obserwator: IMGW-21 |
| v0.5 "IMGW stations" | extra `archiwista[obserwator]` (Obserwator adapter as a plugin); Obserwator catalog: stations on the map and in the "Katalog" (Catalog) (also without a location), Summary and Station card with a chart, station comparison, series coverage labels separately for each variable, in both year types, freshness and archive synchronization, series, the check, re-pin and restore of pinned IMGW versions | Obserwator: IMGW-1..IMGW-13 |
| v0.6 "PL + CZ" | border area: PL + CZ summary without merging (the `parent_request` group, consistency check) and a merged border surface via Kartograf (mode 2, 8.3); ČHMÚ stations via Obserwator in the v0.5 views (4.8.6) | Kartograf: KF; Obserwator: IMGW-15..IMGW-19 |
| v1.0 "Release (MVP)" | stable API, Linux and Windows installation, user documentation, audits; MVP scenarios | Kartograf and Obserwator releases required for v0.6 |
| v1.1 "Set" | the QGIS export of a project (including the IMGW and ČHMÚ station layer, CSV and formulas), PL + CZ export without merging | IMGW-12 |
| v1.2 "Assistant" | chat with tools (also IMGW), proposals and confirmation; assistant budget per person | — |
| v1.3 "Mosaic and comparison" | VRT/GeoTIFF mosaic, difference model, set with a copy of the data | KE, KG |

### v0.1 "Browser"

Scope: `archiwista serve` with the first-run wizard; stores
and project directories; the source interface with the Kartograf adapter (5.3) and the plugin
mechanism (registry with entry points, source states, version and schema check,
the "źródło niedostępne" (source unavailable) error; 5.8) with a dummy second adapter;
the index (full, incremental, view refresh);
the "Mapa" (Map) with footprints and area selection (rectangle, polygon, sheet code, file)
and the store state for an area and product ("lokalnie 83% obszaru" (locally 83% of the area));
the "Katalog" (Catalog) with filters, search and the "bez obrysu" (no footprint) group (6.8); the "Karta pliku" (File card) (versions, metadata,
license, the `parent_request` group, copying paths); the "Projekty" (Projects) view (manifests,
pins, `get_project_status`, usage index); the "Magazyn" (Store) view (usage,
problems); local mode protection (10.1); the permissions model (10.2, [A-ADR-029](DECISIONS.md#adr-029-store-write-role-and-project-sharing)):
the state database (4.3), `Principal` in every service and query, project
visibility in index queries and the API, the administrator API and CLI for accounts, groups
and sharing, the permissions change log, `archiwista state export`
and `state import`.

Acceptance criteria:

1. The index of the sample store of the live test of release 0.8.0
   (`<data-dir>`) matches `iter_store`: the same versions, links
   and problems (including segments and keys from the development version).
2. The goals from 4.5 are met on a synthetic store of 50,000 slots.
3. Store mounted read-only — all v0.1 functions work.
4. Disconnected share: banner, index unchanged; after reconnecting, the refresh
   works without a rebuild.
5. Security tests (Host, token, CSRF, paths) are green; the server
   refuses to start outside `127.0.0.1` without team mode.
6. Every technical value has a human-readable name, and every human-readable name
   gives access to the technical value.
7. Layers other than the adapters use only the source interface: the import test
   and the test with the dummy second adapter are green (section 11).
8. Plugin mechanism ([A-ADR-024](DECISIONS.md#adr-024-data-sources-as-plugins-kartograf-required-imgwtools-optional)): adapters are registered through entry points
   in the group `archiwista.sources`; the dummy second adapter, registered
   in a test the same way, appears in the interface and API without changes
   in the layers above; a missing producer package gives "źródło niedostępne"
   (not a crash), and the version and schema check at startup shows
   a clear message in Polish (5.8).
9. Permissions ([A-ADR-029](DECISIONS.md#adr-029-store-write-role-and-project-sharing)): the visibility matrix `public` / `users` / `group` /
   `private` × owner / person or group member from the entry / other person /
   administrator is consistent across services, API (`/projects`, "Przypięta w:" (Pinned in:),
   search) and CLI; invisible project → `404`, action without
   permission → `403 permission_denied`; administrator routes reject
   a person without `admin`; local mode sees everything; "Przebuduj indeks" (Rebuild index) does not
   change the state database, and export → import (`archiwista state export`,
   `state import`) restores it.

### v0.2 "Previews"

Scope: previews (5.7) with a cache keyed by `sha256`; the "Wachlarz" (the Fan) and the "Oś czasu" (the Timeline) for
local data (years and campaigns in the store); metadata comparison
and the curtain (8.5, levels 1 and 2); own data and snapshots (4.7.1, [A-ADR-027](DECISIONS.md#adr-027-own-data-in-the-project-directory-and-archiwista-snapshots)).

Criteria: every file type of the sample store has a preview or a stated
reason for its absence; CZ footprints match reality (control point at the
PL/CZ border, deviation ≤ 2 m); the same file is not processed a second time;
the preview cache limit is respected; a map with 5,000 footprints is smooth (≥ 30 frames/s
on the reference computer). Own data: a project folder with GeoPackage,
Shapefile and GeoTIFF indexed with extent and preview; a snapshot of
a GeoPackage open for editing in QGIS gives a consistent copy (SQLite
integrity test); interrupting a snapshot leaves no partial version; the same content
does not create a second snapshot; a file change after a snapshot is detected.

### v0.3 "Actions"

Scope: the main flow with availability at the source (PL and CZ elevations; PL
imagery — KD-3; releases of single-unit products, e.g. BDOT10k — KD-4; user
decisions of 2026-10-18)
and coverage labels (6.4); the "Okno planu" (Plan window); downloading from a form
and from a pasted command; background jobs with progress and cancellation;
checking for updates and "Pobierz nowsze" (Download newer); project actions (since
[A-ADR-049](decisions/0049-projects-in-archiwista.md) those of "Projects" below, released with v0.3); area selection by unit name; pre-building
previews of current versions (5.7; decided 2026-10-19);
checking the "write to store" permission (`store_writer`,
`store_write_for_all`) before every action that writes to the store (10.2).

Criteria:

1. Parity with the CLI: a download through Archiwista and by the same CLI command gives
   the same versions and `sha256` (sidecars with a frozen clock).
2. Cancellation midway: no partial versions; the project's verification (`project_verify`)
   and a scan without errors.
3. Coverage labels for the "Kraków" area match a manual calculation
   from the index records.
4. Every action involving the network or a write goes through the "Okno planu" (Plan window).
5. Server restart during a job → "przerwane" (interrupted); a retry does not download
   finished units again.
6. Live tests UC-01 and UC-06 with a report (UC-06 as [A-ADR-049](decisions/0049-projects-in-archiwista.md) gives it: criterion 9 of "Projects").
7. An action writing to the store without `store_writer` (and without
   `store_write_for_all`) → `403 permission_denied`, no background job.
8. After pre-building, the first thumbnail of a prepared current version
   from an HDD/SMB store is served from the local preview cache within
   the target time for a preview from cache in 4.5 (without changing the thresholds).

Status (2026-10-26): built on the branch `feature/kartograf-data-output`, in `develop` since 2026-11-03; it is in release 0.3.0 together
with v0.4 and the projects (D2 of 2026-10-31; decided 2026-11-16). Its project actions are
rewritten by [A-ADR-049](decisions/0049-projects-in-archiwista.md). Criteria 3, 5 and 7 are met, criterion 8 on a local disk (the first
thumbnail of a warmed version p95 4.1 ms), and criterion 4 for the downloads of the map
and of a pasted command and, since 2026-11-10, for the project card's re-pin and restore,
which start from the plan window of the set's check ([ADR-042](decisions/0042-actions-in-the-interface.md) erratum 2, decided
2026-11-09). Criteria 1, 2 and 6 are the `live` test
`tests/integration/test_live_actions.py` and criterion 8 on a share the `smb` run, both
run by hand. Area selection by unit name waits for KB-7; the list of jobs with
cancel, retry and the log ("Zadania") came with v0.4.

### v0.4 "Team"

Scope: 10.2 and the topology from [A-ADR-013](DECISIONS.md#adr-013-team-mode-as-a-single-server-on-the-local-network) (server on the local network) on the permissions
model from v0.1, as [A-ADR-046](decisions/0046-team-sign-in-sessions-and-tls.md) and [A-ADR-047](decisions/0047-team-shared-work.md) decide it: team mode with sign-in (local accounts
with Argon2id passwords, optionally a trusted reverse proxy that names the person) and
sessions, TLS in the server or in the proxy, account and group management in the interface,
project creation by every signed-in person ([A-ADR-039](decisions/0039-project-changes.md) erratum 3), the project sharing screen
with the data folder set by the owner ([A-ADR-029](DECISIONS.md#adr-029-store-write-role-and-project-sharing) erratum 2), the action log with its view and
export, the shared queue without double downloads, job limits per person, file download over
HTTP, preferences and path aliases per person. Groups from LDAP/AD are deferred (A-ADR-046).

Criteria:

1. Three people share one server: the shared queue does not download the same unit twice.
   Automated: three accounts in three browser contexts on one machine, overlapping planned
   downloads at once; live: three computers on a real local network with the store on an SMB
   share, run by hand.
2. Role permissions are verified by tests: the matrix of 11 (administrator, store writer,
   user, an agent of each, a person signed in through the proxy × every action and route of
   10.2).
3. The action log is complete: a test performs every action that 10.2 logs and finds its
   entry with who, when, from where and the outcome.
4. The server does not start outside `127.0.0.1` without team mode, an administrator who can
   sign in, and TLS (in the server, or a trusted reverse proxy): a test of each refusal.
5. A security review checklist (OWASP ASVS 5.0: the level 1 requirements of authentication,
   sessions, access control and transport, and the logging requirements of level 2) with the
   evidence of each.

Status (2026-11-16): implementation, the review's fixes and the automated acceptance on
`feature/v0.4-team`, in `develop` since 2026-11-03: the three-person browser scenario
(criteria 1 and 3), the action matrix with a call of every route of 10.2 by each role, and
the security checklist with its five deviations accepted for a deployment on a local network
(criteria 2 and 5). The live SMB/TLS scenario ran on a local network on 2026-10-30 on two
computers with three people's sessions; a third computer is untested. v0.4 is in release
0.3.0 with v0.3 and the projects (D2 of 2026-10-31; decided 2026-11-16).

### Projects (A-ADR-049; in release 0.3.0 with v0.3 and v0.4)

Scope (decided 2026-10-31, ECO-054, D1 to D7): the project file
`archiwista-project.json` (`archiwista-project/1`) written by Archiwista under its lock and
found by that file only, with its index tables; a project created with a name, description
and area (written into `obszary/`), changed, and its producer's store moved; versions the
store holds pinned from "Stan lokalny", the "Katalog" (Catalog) and the "Karta pliku" (File
card), older ones too, and data downloaded through the plan window pinned with "Dodaj do
projektu"; pins and groups removed; the project jobs `project_verify`, `project_check`,
`project_repin` and `project_restore` over the producers' `check_command`, `run_command` and
the command of a stored version (KB-6, IMGW-21), with D5 (a version whose command cannot be
rebuilt is pinned, its check and restore disabled with the reason); the command of a version
on the file card; the project card with its area on the map, groups and pins with their
state, its actions and its activity from the action log; the exports of copies in
category folders with `README.txt` in `eksport/<name>/`, also as a ZIP (the QGIS export is
v1.1); the guide's slide on projects; sets in the making, closed with the digest of their
pins and reopened ([A-ADR-049](decisions/0049-projects-in-archiwista.md) erratum 6 of 2026-11-02).
The producers' manifests are not read and none is migrated (D4). The check, re-pin and
restore of IMGW pins of archives go through Obserwator's `store sync` ([A-ADR-050](decisions/0050-obserwator-commands.md));
pins of series and station catalogs are `not_checkable` ([A-ADR-056](decisions/0056-obserwator-raw-and-data-roots.md)).

Criteria:

1. A project created in the interface and by `archiwista project init` gives the same
   `archiwista-project.json` (apart from times and authors), and a rebuilt index reads it
   back; a file of `archiwista-project/2`, an invalid file and a directory holding only
   `kartograf-project.json` are shown as [A-ADR-049](decisions/0049-projects-in-archiwista.md) decisions 2 and 5 say, and none is written
   over.
2. Two writers of one project never lose a change: the second waits for the lock or is
   refused with `409 project_locked` and the lock's path; a writer killed between its
   temporary file and the replace leaves the old file whole and its lock, which a person
   removes.
3. Pinning without the network: "Dodaj do projektu…" of "Stan lokalny", the "Katalog" and the
   file card pins exactly the versions the index shows for the selection, with their
   `sha256`, and no request leaves the computer; an older version chosen on the file card is
   pinned.
4. The plan window's "Dodaj do projektu": a download that succeeded pins every file of its
   `files[]` and every position the store already held; one that ended `partial` pins
   nothing; on the same recorded source responses the group names exactly the versions that
   the same CLI command writes.
5. `project_verify` finds a missing, a corrupt and a content-equal (ČHMÚ) pin without the
   network; `project_check` reports `current`, `newer`, `removed`, `added` and
   `not_checkable` by slot and `sha256` on recorded responses; `project_repin` replaces a
   group's pins only after a whole run; `project_restore` brings the pinned versions back
   into a colleague's empty store with identical `sha256` (for ČHMÚ by content, shown apart)
   and never re-pins.
6. A version whose command the producer cannot rebuild (`soil hsg`) is pinned, verified and
   exported; its check, restore and re-pin are disabled in the card with the producer's
   reason and refused by the API with it.
7. A project's activity shows its creation, pins, unpins, exports and jobs with who and when
   to whoever sees the project, never the client address; a hidden project's activity is
   `404`.
8. An export copies each pinned version once into its category folder (never a hard
   link, never a `*.meta.json`; one sheet of two sets told apart by the labels) and writes
   `README.txt` (each attribution once); with `zip` also the ZIP of the same tree.
9. Live test UC-06 with a report: a project filled from the plan window and from "Stan
   lokalny", verified, checked, and restored on another computer.
10. A set in the making ([A-ADR-049](decisions/0049-projects-in-archiwista.md) erratum 6) built from two plan windows and hand pins
    of one producer is refused "Zamknij zestaw" while a pin is missing, then closes with
    a `pins_sha256` equal to the digest a one-line script computes from its pins; a
    closed set refuses pins, unpins, removed calls and re-pins (`409 set_closed`), and
    "Otwórz do edycji" followed by a new closing records a new digest.

### v0.5 "IMGW stations"

Scope: the Obserwator adapter as a plugin (`archiwista[obserwator]`, [A-ADR-024](DECISIONS.md#adr-024-data-sources-as-plugins-kartograf-required-imgwtools-optional)) and the Obserwator catalog in the store configuration ([A-ADR-019](DECISIONS.md#adr-019-two-store-producers-kartograf-and-imgwtools));
an index of stations, series and archives; a station layer, the "Katalog" (Catalog) of stations
with a "bez położenia" (without location) group and a hydrographic code filter (6.8, P13, P19),
the station "Zestawienie" (Overview) (Tabela (Table); the Oś czasu (Timeline) as a tab of the "Katalog", M11) with series coverage labels
separate for each variable (4.8.4, P16) and a year-type switch for hydro and meteo (P15); the "Karta
stacji" (Station card) with a chart; station comparison; a check of archive currency
(`ETag`, `Last-Modified`), synchronization and series as Obserwator background jobs
with the "Okno planu" (Plan window) and the `obserwator …` command; the check, re-pin and restore of
IMGW versions pinned in projects ([A-ADR-049](decisions/0049-projects-in-archiwista.md)); in a team, downloading is done by a person with the "zapis do magazynu" (write to store) permission, as for Kartograf.

Why v0.5: it uses the mechanisms of v0.3–v0.4 (background jobs, the "Okno
planu", team mode), and Obserwator needs time for the
store contract (Beta without a store until 3.0.0, released with Archiwista 0.3.0 in the first joint release of the ecosystem, 12.7); it comes before v1.0, because IMGW data
belongs to the release scope (decided 2026-10-17). If Obserwator
releases IMGW-1..IMGW-10 earlier, the read-only part (map, card,
chart) can ship earlier without changing the order of the remaining versions.

The `archiwista[obserwator]` extra ([A-ADR-024](DECISIONS.md#adr-024-data-sources-as-plugins-kartograf-required-imgwtools-optional)): the Obserwator adapter is a plugin, so v0.5
uses the source interface and the plugin mechanism from v0.1; the version adds to the package
the `[obserwator]` extra (the Obserwator version range is set at release), the
entry point of the Obserwator adapter, a check of the version and of the `obserwator-meta/1`
schema, and a second CI configuration (with `[obserwator]`). Without
Obserwator the application works as in v0.4, and the IMGW views are
hidden (5.8).

Release 0.4.0 ([A-ADR-059](decisions/0059-obserwator-3.2.0.md)) carries the built part of v0.5 to Obserwator 3.2.0 (4.8.7): a
version's tier and publication state in the API, the CLI and the interface, downloads
unchanged; ČHMÚ's groundwater stations; weekly and hourly series indexed with their
coverage, the months of an hourly series joined into one series, without a chart (`400
no_chart`); a series of an unknown unit skipped with a warning; the index completed in
place within schema version 1. Its acceptance: a store built by `obserwator.testing`
with the groundwater variant, telemetry, a sealed capture and two months of
`pl.imgw.hydro_subdaily` scans without warnings, a second scan gives none, and the
coverage, tiers and kinds read back as 4.8.7 says; an index written by 0.3.3 opens as
`completed` with its rows, then `current`.

Acceptance criteria:

1. The index of the test Obserwator catalog matches `iter_store` of Obserwator (the same
   versions and problems); a catalog mounted read-only — browsing,
   the station card and the chart work.
2. Parity with the CLI: synchronization and series via Archiwista and via the same
   `obserwator …` command give the same versions and `sha256` (recorded IMGW
   responses, frozen clock).
3. Coverage labels match a manual calculation for the table of edge
   cases (section 11), in both year types for hydro and meteo;
   all stations are present regardless of gaps (P14).
4. New `ETag` and `Last-Modified` on a recording → "nowsza publikacja" (newer publication); after
   downloading, a new archive version and a new version of the dataset's series,
   old versions untouched.
5. Cancelling synchronization midway: no partial versions; a scan with no
   errors apart from reported `.incoming/` leftovers. Interruption by a
   signal or killing the process during publication may additionally
   leave a directory without a sidecar (`missing_sidecar`, IMGW-2): a
   non-critical problem, with no change to the current version, disappearing on retry.
6. Stations in a catchment from a Hydrograf file (EPSG:2180) match a manual
   intersection; stations near the boundary with a badge according to location uncertainty;
   stations without location are not on the map, only in the "Katalog" — with a counter
   on the map and selection by river or hydrographic code (6.8).
7. The chart of a station's full daily series meets the target from 4.5, and a gap
   in the data is a break in the line (test on a series with a gap — zero interpolation).
8. IMGW formulas (§5 para. 3, for series also para. 4) in sidecars,
   the station card and the comparison.
9. IMGW versions in projects: an IMGW archive version and a series version pinned from the
   "Katalog" are verified, checked against the source and restored on a colleague's empty Obserwator
   directory with identical `sha256` ([A-ADR-049](decisions/0049-projects-in-archiwista.md)), in one project with Kartograf's pins.
10. Live test (deliberate) with a report: currency of the 2023–2025 annual
    hydro daily files and synchronization of one year with series.

### v0.6 "PL + CZ"

Scope: mode 2 (8.3) — a PL + CZ set without merging
(files of both countries together on the map and in the "Katalog" with a `parent_request` group,
a check of consistency of coordinate systems, resolutions, vertical datum and dates, with a hint of the missing download)
and "Łączenie › PL + CZ" (Merging › PL + CZ): a merged surface via KF of Kartograf with a
`check_cross_border` plan in the "Okno planu", a background job,
the `kartograf elevation cross-border` command and the result as a derived product
in the store (L1–L8, 8.1), pinned in a project like any version; ČHMÚ stations (4.8.6)
via the Obserwator adapter in the v0.5 views: map and "Katalog" with a provider badge,
"Zestawienie" with coverage labels for each variable, "Karta stacji"
with a chart, comparison of PL and CZ stations, currency and synchronization
of selected stations, ČHMÚ versions pinned in projects; in a team, merging and downloading
require the "zapis do magazynu" permission (10.2).

Why v0.6, before v1.0: the PL + CZ border area belongs to the MVP (user
decision 2026-10-18, [A-ADR-025](DECISIONS.md#adr-025-mvp-scope-and-release-order) erratum 3); it uses the actions of v0.3,
the team mode of v0.4 and the station views of v0.5. The release waits for KF in the public
Kartograf API (today R6 in the backlog; Kartograf 0.8.0 already has CZ downloading:
extracts, SM5 sheets and TM33 tiles, LAZ, orthophoto, `countries_for_bbox`)
and for Obserwator with ČHMÚ stations (IMGW-15..IMGW-19).

Acceptance criteria:

1. A surface for an area near the border (e.g. Cieszyn) in EPSG:2180
   and EPSG:5514 with a junction report lands in the store with a sidecar
   and `source_files`, and a rerun gives `reused`; Bpv with EVRF2007 →
   an error with a hint; not a single zero in place of `nodata`.
2. Parity with the CLI: merging via Archiwista and via the same
   `kartograf elevation cross-border` command gives the same version and `sha256`.
3. PL and CZ files of one job are grouped by `parent_request`;
   an inconsistent vertical datum or coordinate system gives a warning with a ready-made command
   for the missing download.
4. The index of the Obserwator catalog with ČHMÚ data matches `iter_store` of Obserwator; PL
   and CZ station codes do not collide; ČHMÚ entries have `provider` `CHMU`,
   and the interface shows the "ČHMÚ" badge; ČHMÚ stations without location only
   in the "Katalog".
5. Coverage labels of ČHMÚ stations match a manual calculation for the table of
   edge cases (section 11), in both year types; a year
   not published by ČHMÚ is unknown, not a gap. The currency check
   shows an unpublished file (`unverifiable` with `error`
   `"nieopublikowany"`) as a neutral "nieopublikowany" (unpublished), separately from "nowy
   plik u źródła" (new file at the source) (`missing`), with no problem and no job error.
6. Parity with the CLI for synchronization and series of ČHMÚ (the same versions
   and `sha256` on recorded responses); cancelling with no partial
   versions.
7. CC BY 4.0 attribution of ČHMÚ in the station card, the comparison and sidecars;
   a project with pins of both providers is restored with identical
   `sha256` or — for ČHMÚ, when the source gives different bytes of the same content —
   explicitly by content (`content_match` of `project_restore`, [A-ADR-049](decisions/0049-projects-in-archiwista.md)),
   never by a silent re-pin.
8. Live tests with a report: UC-09 (Olza catchment, merged surface)
   and UC-20 (currency and synchronization of several ČHMÚ stations).

### v1.0 "Release (MVP)"

Scope: a stable `/api/v1`; installation with `pipx`/`uv tool` on Linux
and Windows, a Docker image for the team server; user documentation in
Polish; a digital accessibility audit (WCAG 2.1 AA) and a security review;
performance measurement on a real SMB share.

Criteria: the MVP scenarios UC-01..UC-07, UC-09, UC-13..UC-17, UC-19 and UC-20
pass live and are described in the report. After the MVP: UC-08 from v1.3, UC-09
in the set variant without merging and the QGIS set of UC-10 from v1.1, UC-11 from v1.3
(difference model; the curtain is from v0.2), UC-12 and UC-18 from v1.2.
Targets from 4.5 met on a real share; no known critical
errors; CI green in both configurations (without and with `[obserwator]`)
with current releases of Kartograf and Obserwator.

### After the MVP

### v1.1 "Set"

Scope: mode 3 (8.4): the QGIS export of a project and the rest of the table of 8.4 beside
the category folders and `README.txt`, export of a PL + CZ set without merging to a set
(8.3), the "Katalog" as cards. "Polecenie Kartografa" and "Dodaj do projektu" of the file
card (KB-6) came with the projects ([A-ADR-049](decisions/0049-projects-in-archiwista.md)).

Criteria: the `.qgz` opens in QGIS 3.34 LTR and 3.40 without coordinate system prompts;
layers point to the exported files; the sums of `README.txt` equal the pins;
`README.txt` lists every provider of the export; a change of pins
in the project file marks the export as outdated (`zestaw.json`); UC-09 (border area) live
in the variant without merging. The IMGW export includes the station layer, CSV series
from the Obserwator export (IMGW-12) and the IMGW formulas in `README.txt`;
an export of IMGW pins takes their versions, and after a series
update an export with older versions is marked "nieaktualny" (outdated).

### v1.2 "Assistant"

Scope: section 7, including the IMGW tools (7.3, 7.11) and UC-18; from this version
per-person assistant budget limits apply in a team.

Criteria: zero executions without confirmation (also for hostile commands);
at least 80% correct proposals in the evaluation set on the
reference model; the cost counter and the monthly limit work; `provider =
"none"` disables the panel and all requests to providers; the result of a local model
(OpenAI-compatible API) is measured and published in the documentation;
at least 5 IMGW commands in the evaluation set, zero IMGW executions
without confirmation, proposals without calculations.

### v1.3 "Mosaic and comparison"

Scope: mode 1 (8.2), mode 4 level 3 (8.5), set "with data copy".

Criteria: a VRT and GeoTIFF mosaic of NMT 0.5 m sheets for an area goes into the store with a sidecar and `source_files`, and running it again gives `reused`; different height systems end in an error with a hint; the difference model has a statistic and a significance threshold; both operations run as project jobs with the inputs and the result pinned.

## 14. Risks

| Risk | Impact | Likelihood | Mitigation |
|---|---|---|---|
| Dependence on Kartograf releases (KA-KH) | Archiwista waits; KF (merged surface, today R6 in the backlog) blocks v0.6, and therefore the v1.0 MVP | medium | KA is small and first; the roadmap starts with the parts that need no new features; KF reported early as an MVP requirement (12.5); shared schedule with Kartograf's roadmap |
| SMB semantics (attribute cache, inodes, directory times) | stale index | high | immutable versions, link sidecars as the truth, refreshing the view before answering, daily control scan, visible index state; KA-7 after measurements |
| Large files (an ASC sheet of about 38 MB of text, national files up to 25 GB) | slow previews, disk space | high | on-demand previews, local COG, memory limit, no automatic previews above 2 GB |
| Conversion for display with an approximate operation | CZ footprints about 100 m off | medium | KA-6, control point test at the junction |
| A process killed while it writes a project file | `.archiwista-project.lock` stays until removed manually; the project cannot be changed meanwhile | low | the whole file replaced at once (`os.replace`), so the file is the old or the new one; the lock's owner and the instruction named in the refusal and in the interface; Archiwista never removes a lock (4.7, [A-ADR-049](decisions/0049-projects-in-archiwista.md)) |
| Breaking changes in Kartograf 0.x | failures after an update | medium | version range, contract tests, CI against Kartograf's `develop` |
| Assistant: wrong proposals, costs | wrong actions, bills | medium | proposals from data, human confirmation, evaluation, monthly limit, disabled by default |
| Scope creep toward a GIS program | slower work, less simplicity | medium | boundaries from 1.3; analyses in QGIS through the set |
| Coverage labels misunderstood | wrong choice of year | medium | mockup (M2), definitions in hints, lower and upper bound in details |
| Windows in the team (UNC paths, signals, hard links on SMB) | different behavior | medium | path aliases, `CTRL_BREAK_EVENT`, `archiwista doctor`, tests on Windows before v1.0 |
| Load on public services | slowdowns, blocks on the source side | low | Kartograf's cache, assistant limits, 2 network jobs at a time |
| UI without type checking ([A-ADR-028](DECISIONS.md#adr-028-ui-in-preact--htm-without-a-build-step): Preact + htm with no build step) | errors detected only at runtime | medium | browser tests (Playwright), JSDoc annotations, contract tests with OpenAPI; adding Vite and TypeScript later without rewriting components |
| Data license terms on handover | attribution violation | low | the lines of the providers' terms ([A-ADR-055](decisions/0055-provider-attribution.md)) in every answer and view of the data, the CLI text, the hand-off and the export (`README.txt`, `ATTRIBUTION.txt`); on screen one strip a view with every line in its dialog, and there "Kopiuj atrybucję" |
| Dependence on Obserwator (3.0.0 with the store, IMGW-1..IMGW-13 and IMGW-21, released with Archiwista 0.3.0; release 0.3.3 pinned its tag `v3.1.0`, whose provider ids `IMGW` and `CHMU` it alone reads, and release 0.4.0 pins `v3.2.0`, whose tiers, hourly series and groundwater it reads, [A-ADR-059](decisions/0059-obserwator-3.2.0.md)); optional from [A-ADR-024](DECISIONS.md#adr-024-data-sources-as-plugins-kartograf-required-imgwtools-optional) (extra `[obserwator]`) | IMGW data (v0.5), and with it the MVP (v1.0, [A-ADR-025](DECISIONS.md#adr-025-mvp-scope-and-release-order)), wait for Obserwator; releases v0.1–v0.4 and an installation without Obserwator do not need it | medium | Obserwator is a plugin and does not block v0.1–v0.4 (5.8); contract agreed early (12.7–12.8), source interface from v0.1, contract tests on a catalog built by Obserwator; IMGW-2, IMGW-4 and IMGW-11 fix errors independent of Archiwista |
| ČHMÚ stations in Obserwator (IMGW-15..IMGW-19; the tool was renamed from IMGWTools in ECO-057) | v0.6, and with it the MVP, waits for Obserwator; a separate package changes the adapter and the extra | medium | requirements reported before v0.5 (section 12.7), the same contracts with the supplier as an additive change, one Obserwator adapter; adapter decision at the Obserwator release (4.8.6, [A-ADR-024](DECISIONS.md#adr-024-data-sources-as-plugins-kartograf-required-imgwtools-optional)) |
| ČHMÚ archives per station (no country-wide archive) | hundreds of requests during synchronization, slow plans | medium | synchronization of selected stations only (area, project), plan with the number of requests, 2 network jobs at a time |
| Version conflicts of scientific libraries between Kartograf and Obserwator (numpy, pandas, GDAL/rasterio, pyarrow) | installation impossible or environment divergence with `[obserwator]` | medium | one lock file for a consistent set, CI in two configurations (without and with `[obserwator]`), contract tests against the producers' `develop` (5.8, 11, [A-ADR-024](DECISIONS.md#adr-024-data-sources-as-plugins-kartograf-required-imgwtools-optional)) |
| Incompatible version or schema of an installed producer (e.g. `obserwator-meta/2`) | the source does not work or reads incorrectly | medium | check at startup and in `archiwista doctor`, clear message in Polish, only that source disabled (5.8) |
| Two implementations of version semantics (Kartograf's ADR-036 and the Obserwator catalog) | divergent guarantees ("never overwrites") | medium | simpler Obserwator contract (increment only, no permanent links and no mutable files) with the same publication model as Kartograf (hard links from `.incoming/`, the sidecar commits the version; erratum to Obserwator ADR-001 of 2026-10-19), so both catalogs have the same file system requirements (4.6 items 1 and 9); contract tests on both sides, description in the Obserwator ADR |
| Undocumented IMGW map API (`hydro-back`, answers 403 without `User-Agent`) | no station location, fragile station catalog | medium | map API not required: based on the public `danepubliczne` API (hydro and meteo; answers without `User-Agent`, measurement of 2026-10-17); station catalog versioned in the store |
| No location for meteo stations (of the 2,149 codes on Obserwator's meteo list the public API has 562) | stations off the map, incomplete selection in a catchment | high | "Katalog" (Catalog) with a "bez położenia" (no location) group and attribute filters (river, hydrographic code with tributaries; 6.8, P13, P19), counter on the map, user coordinates file, request to IMGW-PIB for a list |
| Coordinate quality (`0,0` for 32 of 913 hydro API stations, 1–3 decimal places for 46; source differences: p90,127 m, max 2.9 km) | station in the wrong catchment | medium | validation in Obserwator (`0,0` and outside the country = none), uncertainty in attributes, "na granicy obszaru" (at the area boundary) badge, source in the station card |
| IMGW publication delay (10–19 months) and republished archives | incomplete last year, silent data changes | high | published years and publication dates in the interface; `ETag`/`Last-Modified` signal; new versions instead of overwriting; sets with older versions marked |
| IMGW terms (purpose of use, regulations §3 para. 2; formulas, §5 para. 3–4) | regulations violation | medium | formulas in sidecars; the lines of 4.8.5 with the terms notice in every product of IMGW-PIB data ([A-ADR-055](decisions/0055-provider-attribution.md)); Obserwator message about the purpose of use in the plan; assumption: private or research use (4.8.5) |
| Growth of series versions (full dataset snapshot after each archive change) | Obserwator catalog size (on the order of 0.1 GB per dataset snapshot — an estimate) | medium | `unchanged` for the same inputs, synchronization only on request, measurement in v0.5 |
| Archiwista's assistant vs. Retman | duplication, unclear division | low | Archiwista only prepares data, calculations in Hydrolog and Retman (P17, decided 2026-10-17); the shared language is the producers' commands |
| One project file written by two versions of Archiwista or by hand | a lost change or a file Archiwista cannot read | low | every change under the lock, after reading the file again; members a reader does not know are kept; a newer schema or an invalid file is shown with its problem and never written over (4.7, [A-ADR-049](decisions/0049-projects-in-archiwista.md)) |
| Visibility filter skipped in a new route or query (search, "Przypięta w:" (Pinned in:), previews of own data) | leak of names and data of private projects | medium | model from v0.1 ([A-ADR-029](DECISIONS.md#adr-029-store-write-role-and-project-sharing)): `Principal` in every service, one place of decision (`can`, `visible_projects`) in services and queries, not in routes; visibility matrix in the v0.1 gate (11) |
| Loss of the state database (accounts, groups, project visibility) — it cannot be rebuilt from disk | projects return to default visibility | low | database on a disk of the computer that runs Archiwista, migrations instead of rebuilding, the server's daily copy kept 30 days and `archiwista state backup`, warned of by `archiwista doctor`; `archiwista state export` / `state import` (4.3, [A-ADR-067](decisions/0067-local-state-under-state-dir.md)) |

## 15. Open questions (with recommendations)

| # | Question | Recommendation |
|---|---|---|
| P1 | Team: one instance per person (everyone local, shared share) or one server on the local network? | **Resolved 2026-10-18 ([A-ADR-013](DECISIONS.md#adr-013-team-mode-as-a-single-server-on-the-local-network)):** one server from v0.4 (a shared queue without double downloads, one history, paths on the server side); local instances are always supported |
| P2 | Should the results of combining (mosaic, PL + CZ, differences) be derived products in the Kartograf store (the HSG pattern, new segment tokens `mosaic`, `diff`, country `pl-cz`)? | **Yes** (8.6, [A-ADR-009](DECISIONS.md#adr-009-data-merging-processing-in-kartograf-packaging-in-archiwista)); the alternative — a separate results directory outside the store — loses versioning, sharing and pinning in projects |
| P3 | Combining commands in the data groups (`kartograf elevation mosaic`, like `soil hsg`) or a new group (`kartograf compose …`)? | **In the data groups** (ADR-039: groups by data type) |
| P4 | Deleting versions from the store? | **Not in v1.0:** only a "deletion candidates" report (non-current and unpinned in known projects) with disk usage. Deletion — if ever — as a Kartograf function with confirmation, because Archiwista does not know projects outside its own index |
| P5 | 3D preview of LAZ point clouds? | **After v1.0;** the header and a 2D image are enough to recognise the data |
| P6 | Online basemaps (OSM, WMS GUGiK and CUZK) reveal the area of interest to external servers — acceptable? | **Resolved 2026-10-17 ([A-ADR-016](DECISIONS.md#adr-016-date-format-in-the-interface-and-the-map-basemap)):** the basemap is a monochrome (grey) version of OSM, **online by default**, with an offline mode (the "Tryb offline" (Offline mode) switch); in a team the administrator decides |
| P7 | Default model provider for the assistant? | **None** (assistant disabled) until a deliberate choice; for confidential projects a local model |
| P8 | Archiwista's license? | ~~MIT, like Kartograf~~ **Resolved 2026-10-17: MIT (file `LICENSE`); contributions with a [CLA](CLA.md) as in Hydrolog — [A-ADR-026](DECISIONS.md#adr-026-mit-license-and-contributions-with-a-cla).** |
| P9 | Pinning in a project any older version selected in the browser? Kartograf's job model selects a version only through options (e.g. `year`), and for products with a download-date label an older version cannot be indicated | ~~Not in v1.0; we pin through project jobs~~ **Resolved 2026-10-31 (ECO-054, [A-ADR-049](decisions/0049-projects-in-archiwista.md)):** a pin names a stored version and its `sha256`, so "Dodaj do projektu…" of the file card pins any version of its timeline, older ones too, without the network; its check and restore use the version's command (KB-6), disabled with the reason where the producer cannot rebuild it |
| P10 | Platforms | **Linux and Windows** from v1.0; macOS without guarantees |
| P11 | UI framework | ~~Svelte~~ **Resolved 2026-10-18 ([A-ADR-028](DECISIONS.md#adr-028-ui-in-preact--htm-without-a-build-step)):** Preact + htm without a build step, like the mockup |
| P12 | "Stos" (the Stack): slabs with footprints (MapLibre) or with preview textures (additionally deck.gl)? The selected year must be fully visible; the layout variant (a fan like a stack in the macOS dock?) to be confirmed after the mockup | ~~Footprints in v0.2; textures only if the mockup shows clear value; fan layout — open~~ **Resolved 2026-10-17 ([A-ADR-018](DECISIONS.md#adr-018-interface-patterns-after-the-mockup-chat-stack-previews) erratum 1):** "Wachlarz" (the Fan) completely replaces "Stos" (the Stack) — year thumbnails on an arc, each in full, the selected one enlarged; sheet footprints in coverage colours, and sheets in the store with a light preview (5.4, 6.5 c); the isometric view, `fill-extrusion` and textures in deck.gl are dropped |
| P13 | Source of station coordinates for meteo stations, especially closed ones (the public meteo API has only stations of the telemetry network: 787 with a location) | **Resolved 2026-10-17 ([A-ADR-022](DECISIONS.md#adr-022-data-without-location-catalog-instead-of-the-map)):** stations without coordinates are **not shown on the map**; data without a location (of any producer, not only IMGW) is shown by the "Katalog" (Catalog) — a list and cards with search and attribute filters, and the map has a counter "N stacji bez położenia" (N stations without location) leading to it (4.3, 6.8). The coordinate sources are unchanged: the public IMGW API for active stations, the user's coordinates file (`location_source = "user"`), a request to IMGW-PIB for the list (terms of use §8) — never guessing; a 1° square from the code only as a rough hint in the "Katalog" (Catalog) |
| P14 | Definition of series "continuity" | **Resolved 2026-10-17 ([A-ADR-021](DECISIONS.md#adr-021-coverage-labels-of-imgw-series) erratum 1):** "continuous" = **zero missing units** in the known years of the range, with no tolerance. We download and show **all** data, including data with gaps — with an appropriate label; nothing is filtered out because of gaps, and coverage filters ("≥ 30 full years") work only explicitly (4.8.4) |
| P15 | Hydrological or calendar year in the UI? | **Resolved 2026-10-17 ([A-ADR-021](DECISIONS.md#adr-021-coverage-labels-of-imgw-series) erratum 1):** both kinds of year for **both** kinds of data (hydro and meteo) with a switch; by default hydro — hydrological, meteo — calendar; the choice is remembered separately for hydro and meteo in the user settings, `year_type` in the URL takes precedence; IMGW half-year and annual characteristics only in hydrological years, the switch does not apply to them — confirmed (4.8.2, 6.7) |
| P16 | Q and H separately? | **Resolved 2026-10-17 ([A-ADR-021](DECISIONS.md#adr-021-coverage-labels-of-imgw-series) erratum 2):** coverage labels **separately for each quantity**, not one per station — hydro: H, Q, T; meteo: precipitation, temperature and other dataset variables. The station panel, the "Zestawienie" (Summary), the "Katalog" (Catalog) and the station card show them together; coverage filters apply to the indicated variable; the API returns `coverage` per variable (4.8.4, 6.7, 6.8, 9) |
| P17 | Should the assistant only prepare data, while calculations (characteristic flows, frequency analysis, low flows) are done by Hydrolog and Retman? | **Resolved 2026-10-17:** yes — the assistant only prepares data and commands, may point to a Hydrolog input (CSV: `daily_values`, `dates`), but calculates nothing; calculations in Hydrolog and Retman (1.3, 7.1, 7.11). **Amended 2026-11-05 ([A-ADR-051](decisions/0051-monthly-and-annual-charts.md)):** for display, Archiwista finds the annual maximum and minimum of a hydrological year in the half-year characteristics (the greater of the winter and summer maxima, the lesser of their minima), never stored; it computes no other statistic (6.7) |
| P18 | IMGW data in projects: the manifest `kartograf-project/1` accepts only Kartograf commands | ~~Not in v1.0: rebuildability through immutable versions and a set~~ ~~Resolved 2026-10-17 ([A-ADR-023](DECISIONS.md#adr-023-imgw-data-in-projects-the-imgwtools-manifest)): IMGW data in the Obserwator manifest `imgw-project.json`~~ **Resolved anew 2026-10-31 (ECO-054, [A-ADR-049](decisions/0049-projects-in-archiwista.md)):** IMGW data is in projects in v1.0 as pins of IMGW archive and series versions in Archiwista's own project file `archiwista-project/1`; Obserwator keeps no projects (IMGW-14 withdrawn) and gives the command of a stored version (IMGW-21) |
| P19 | Hydrographic code as a "river basin" filter (prefix: Raba `2138`, Mszanka `21382`, Stradomka `21388`)? | **Resolved 2026-10-17:** yes — as one of many filters: "exactly this river" or "with tributaries" (code prefix); it works on attributes, so it also covers stations without a location; the prefix rule is checked by a test on the IMGW list (6.6, 6.8, IMGW-9) |

## 16. Mockup

In parallel with this spec, a clickable interface mockup is being built: the `mockup/` directory in this repository (history of the first versions: branch `feat/mockup`, deleted from `origin` on 2026-11-10). It is a static
prototype on data from real GUGiK index records (skorowidz) for the area
"Kraków" (bbox `561000,239000,573000,249000`, EPSG:2180) — not production
code and not a technology choice. The fields proposed for Kartograf
(KD-1: sheet → campaign, KD-2: `full_m2`) are computed by the mockup from the same
records and marked as proposed.

Update 2026-10-18 (MVP scope): the mockup shows previews in line with
the [PRD](PRD.md) ("Widoki według rodzaju danych"): the orthophotomap of each year
from the GUGiK archive WMS with a time dimension, the NMT (DTM) assembled from sheet tiles
in the store (hillshading from real sheet files downloaded by Kartograf;
the GUGiK hillshading service has no time dimension), BDOT10k as counties (powiaty) from PRG — and the project's own data
with snapshots (4.7.1, [A-ADR-027](DECISIONS.md#adr-027-own-data-in-the-project-directory-and-archiwista-snapshots); the sewer network is sample data).
The Assistant and the mosaic carry a "po MVP" (post-MVP) badge in the mockup.

Decisions the mockup is meant to help make:

| # | Question to check on the mockup |
|---|---|
| M1 | Is starting from the map (area → product → availability) natural, or would starting from the catalog be better? |
| M2 | Are the labels "pełne" (full), "pełne · 2 kampanie" (full · 2 campaigns), "częściowe · 58%" (partial · 58%), "brak danych" (no data) and the store badge understandable without instructions; colors and patterns (6.4) |
| M3 | ~~"Zestawienie" (Summary): default "Tabela" (Table) or "Oś czasu" (Timeline); how much information per row~~ **Resolved 2026-10-26 (with M11):** the default is the "Tabela" (Table) of the "Zestawienie" and the "Lista" (List) of the "Katalog" (Catalog); the "Oś czasu" (Timeline) is a tab one click away; for stations it is the tab of the "Katalog" next to the "Lista" (6.7, sketch 6.5 j) |
| M4 | ~~"Stos" (Stack): does the isometric view help choose a year (stays as a mode or goes away); plates with footprints or with textures (P12); layout variant~~ **Resolved 2026-10-17 ([A-ADR-018](DECISIONS.md#adr-018-interface-patterns-after-the-mockup-chat-stack-previews) erratum 1):** "Wachlarz" (the Fan) completely replaces "Stos" — year layers as thumbnails on an arc like a stack of files in the macOS dock, each shown in full, the selected one enlarged; the isometric "Stos" and the "Wachlarz / Stos" switch removed from the mockup (screenshots `05a`–`05c`, `14`, `17`, `21-wachlarz-*`) |
| M5 | ~~"Katalog" (Catalog): cards or list; what the card shows; the "bez położenia" (no location) group and the counter on the map (6.8, P13)~~ **Resolved 2026-10-26:** the "Lista" (List) is the default layout for every producer; "Karty" (Cards) is an option only for products with a footprint or a thumbnail (Kartograf rasters), remembered per product kind; a card shows what sketch 6.5 d shows (year, thumbnail from previews when local, else a sheet schema, coverage label, formats, sheet count and size, store badge); objects without a location form a collapsible group "Bez położenia" at the end of the list with its count in the heading (collapsed by default when the area has many located objects), and the map counter "N stacji bez położenia" opens the "Katalog" with the same filters and the group expanded (P13, [A-ADR-022](DECISIONS.md#adr-022-data-without-location-catalog-instead-of-the-map); 6.8) |
| M6 | "Asystent" (Assistant): ~~side or bottom panel~~ **resolved 2026-10-17 ([A-ADR-018](DECISIONS.md#adr-018-interface-patterns-after-the-mockup-chat-stack-previews)):** desktop — pinned side panel (the map narrows), phone — drawer; open: the look of the proposal card and of highlights on the map |
| M7 | Job progress: on the map (units change color) and in the "Zadania" (Jobs) bar |
| M8 | "Karta pliku" (File card): version axis, pins, order and names of actions |
| M9 | Vocabulary: names of views, labels and actions; date format in the interface. **Resolved 2026-10-17 ([A-ADR-016](DECISIONS.md#adr-016-date-format-in-the-interface-and-the-map-basemap)):** `RRRR.MM.DD` in the interface (e.g. `2024.06.21`, flight range `2024.06.21–2024.07.30`), ISO `RRRR-MM-DD` in the API and files |
| M10 | ~~Light and dark theme, typography~~, information density. **Resolved 2026-12-13 ([A-ADR-068](decisions/0068-nogat-visual-identity.md)):** Nogat's tokens for colours, type, radii and control heights, the system's theme by default with „Motyw” in the top bar, the map's data colours light and dark |
| M11 | ~~IMGW stations: symbols and clusters on the map, series coverage labels (4.8.4) and their patterns, the station × years Timeline, the year-kind switch, the "Karta stacji" (Station card) with a chart (aggregation, gaps, extremes), station comparison, the assistant proposal card for IMGW data~~ **Resolved 2026-10-26 (4.8.4, 6.7, sketches 6.5 i–k):** (1) the station type by the **shape** of the point — water gauge a triangle, climatological station a square, precipitation post a circle; colour is reserved for coverage; label: the name, for a water gauge also the river; (2) at low zoom clusters are a neutral circle with the count, without a coverage colour; a click zooms in or spreads a few stations; (3) coverage of the chosen point variable: "ciągły" (continuous) green, solid fill; "luki" (gaps) orange, solid fill; "częściowy" (partial) orange, half fill; "brak danych" (no data) grey, hollow; "nieznane" (unknown) grey dashed outline — the colours of "pełne" and "częściowe" of 6.4, fill and outline so that colour-blind users can read them; (4) the station × years Timeline is a tab of the "Katalog" next to the "Lista": a row is a station that expands into its variables, a cell is a year whose colour saturation is the share of units with a value, the tooltip gives the label and the longest gap; the default view is the "Lista", the Timeline one click away (this also resolves M3); (5) the year-type switch (behaviour: P15) stands in the filter bar of the "Katalog" and in the header of the station card; (6) the chart of the station card shows by default the whole available period simplified (min./avg./max.) and daily values after zooming in; a gap is a break in the line plus a grey band, never interpolation; the extremes from the IMGW characteristics are points with a date; (7) comparison: up to 5 stations as stacked panels with a shared time axis (not lines overlaid in one chart), plus the table of facts; (8) the assistant proposal card for IMGW data is deferred after the MVP and does not block the station views |

Vocabulary agreed after the mockup (2026-10-17): the views "Mapa" (Map),
"Wachlarz" (the Fan; replaced "Stos", decided 2026-10-17), "Katalog" (Catalog), the "Zestawienie" (Summary) panel with the tabs "Tabela" (Table) and "Oś czasu" (Timeline),
"Karta pliku" (File card), "Zadania" (Jobs), "Asystent" (Assistant); in the navigation "Projekty" (Projects), "Łączenie" (Merging),
"Magazyn" (Store), "Ustawienia" (Settings) (inactive in the mockup); coverage labels
and badges from 6.4 (with the inflection "2-4 kampanie", "5+ kampanii"), the chip "+N
warianty" and the assistant proposal card buttons "Zatwierdź i uruchom" (Approve and run),
"Zmień" (Change), "Odrzuć" (Reject) ("Anuluj" (Cancel) remains for background jobs).

After the mockup review, the decisions go to [`docs/DECISIONS.md`](DECISIONS.md)
(a new ADR "Wzorce interfejsu po mockupie") and to section 6 of this spec.
The mockup lives in the `mockup/` directory as comparison material; it is not application
code.

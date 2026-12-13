# SCOPE: Archiwista

2026-10-17 · @Piotr

**Status:** MVP scope approved; v0.1 and v0.2 released; v0.3, v0.4 and the projects in release 0.3.0; the current release is 0.8.0 (the download schedule, [A-ADR-065](decisions/0065-download-schedule.md), and the paths of `nogat.toml`, [A-ADR-066](decisions/0066-default-store-and-projects-from-nogat-toml.md); PRD F1.6, F7.5) · requirements:
[`PRD.md`](PRD.md) · details of each version and acceptance criteria:
[`SPEC.md`](SPEC.md) section 13 · decision on the scope: [A-ADR-025](DECISIONS.md#adr-025-mvp-scope-and-release-order)
([`DECISIONS.md`](DECISIONS.md)). The interface is Polish; the names of views
and controls are given in English with the Polish label on first use.

## MVP

**MVP = release v1.0** (user decision 2026-10-17; the PL + CZ border area is in
the MVP by user decision 2026-10-18). It has six areas:

1. **Browser:** index, map, catalog, file card, projects (preview), store
   state; read-only; permissions model and project visibility.
2. **Previews and the Fan:** file previews, the "Fan" (Wachlarz) and the
   "Timeline" (Oś czasu) of years, metadata comparison and the curtain.
3. **Actions:** availability at the source with coverage labels, the plan
   window, downloads, background jobs, freshness, project actions.
4. **Team mode:** a server on the local network with sign-in, roles and
   project sharing.
5. **IMGW data:** stations, coverage of series, station card, freshness and
   synchronisation of archives, IMGW versions pinned in projects.
6. **PL + CZ:** a combined view of border data without merging, a merged border
   surface produced by Kartograf, and ČHMÚ stations through Obserwator in the
   station views.

The QGIS export of a project, the assistant, the mosaic and version comparison
with a difference model come **after the MVP** (v1.1 to v1.3).

## In scope of the MVP

- Configuration of stores (a Kartograf directory and/or Obserwator's raw root and data root, [A-ADR-056](decisions/0056-obserwator-raw-and-data-roots.md)) and
  of project directories; the first-run wizard.
- A local, rebuildable index: full and incremental scan, view refresh, a
  visible index state; work on an SMB share, also read-only.
- Permissions ([A-ADR-029](DECISIONS.md#adr-029-store-write-role-and-project-sharing)): Archiwista enforces them only on its own surface
  (interface, API, CLI, agent tokens, preview memory); the roles "administrator"
  (`admin`), "store write" (`store_writer`, the setting `store_write_for_all`)
  and an ordinary "user"; project visibility `public` / `users` / `group` /
  `private`; a separate local state database with export. The model and its
  enforcement exist from v0.1 (one local owner), store writes are checked from
  v0.3, sign-in and screens from v0.4.
- Data sources as add-ons: Kartograf required, Obserwator optional; a missing
  producer is "source unavailable", not a failure.
- The "Map" with footprints, area selection (rectangle, polygon, sheet code,
  TERYT, KU, file, unit name) and the state of the store for the area.
- The "Catalog" with filters, search by identifiers and a group of data without
  location.
- The "File card": version timeline, metadata in plain words, licence and
  attribution, pins in projects, version paths, the producer's command of a
  version (KB-6) and "Add to project…" ("Dodaj do projektu…", any version, older
  ones too).
- The "Store": usage and problems with a repair command; a report of unused and
  non-current versions (nothing is deleted).
- Previews with content-addressed memory, the "Fan", the "Timeline", metadata
  comparison, the curtain.
- Own project data (a data folder, by default `<project folder>/data/`): a
  read-only index, a preview, snapshots made by Archiwista in
  `<data folder>/.versions/`, detection of changes since a snapshot.
- Availability at the source (PL and CZ elevation; PL images: orthophoto, true
  orthophoto, intensity; releases of unit products, for example BDOT10k) with
  coverage labels and the store badge.
- The "plan window", downloads from a form and from a pasted command,
  background jobs with progress and cancellation, freshness and "download
  newer".
- Projects ([A-ADR-049](decisions/0049-projects-in-archiwista.md); the author's decision of 2026-10-31, ECO-054): Archiwista's
  own project file `archiwista-project.json` with a name, a description, an area
  (`areas/`), the stores of its producers and groups of pinned versions; pinning
  what the store holds from "Stan lokalny", the "Catalog" and the file card,
  without the network, and new data from the plan window ("Dodaj do projektu");
  verification, update check, re-pinning and restoring of missing versions; the
  project's activity from the action log; exports of copies in category folders with
  `README.txt` (`exports/<name>/`, optionally a ZIP). The producers keep no projects;
  a project of 0.5.0's Polish folder names moves to the English ones by `project-migrate`
  ([A-ADR-062](decisions/0062-english-project-folders.md)).
- Local mode with protection (`127.0.0.1` only, CSRF, DNS rebinding, paths).
- Team mode: sign-in (local accounts or a reverse proxy), account and group management and
  the project sharing screen in the interface, TLS, an action log, a shared queue,
  per-person limits, file download over HTTP, path aliases (groups from LDAP/AD deferred,
  [A-ADR-046](decisions/0046-team-sign-in-sessions-and-tls.md)).
- IMGW data: stations on the map and in the "Catalog", the "summary" with the
  coverage of series for each variable and both year types, the "station card"
  with a chart, station comparison, freshness and synchronisation of archives,
  series, IMGW versions pinned in projects.
- The PL + CZ border: files of both countries grouped by task with a
  consistency check (systems, vertical datum, resolution) and a hint for the
  missing download; a merged DEM surface on a common grid with a seam report
  (Kartograf, KF) as a background job, pinned in a project like any version; ČHMÚ stations (daily
  hydro and meteo) in the same views as IMGW stations (Obserwator, IMGW-15 to
  IMGW-19).
- Installation on Linux and Windows, user documentation, a WCAG 2.1 AA audit, a
  security review, performance measurement on a real SMB share.

## Out of the MVP

| Item | Status | Reason |
| --- | --- | --- |
| The QGIS export of a project (`.qgz`, VRT wrappers, `zestaw.json`; also with IMGW and ČHMÚ data), PL + CZ export without merging | v1.1 | decision on the MVP scope; the exports of copies with `README.txt` are in the release with v0.3 and v0.4 (the author's decision D6 of 2026-10-31, [A-ADR-049](decisions/0049-projects-in-archiwista.md)) |
| The "Catalog" as cards | v1.1 | user decision 2026-10-18 ("Kartograf command" and "Add to project" from the file card moved into the release with v0.3 and v0.4: D2 of 2026-10-31, KB-6) |
| The assistant (an LLM agent), also IMGW tools and the assistant budget per person | v1.2 | decision on the MVP scope |
| Sheet mosaic, version difference model, a set with a copy of the data | v1.3 | needs KE and KG in Kartograf |
| Deleting versions from the store | out of scope | only a report of candidates; deleting, if ever, belongs to Kartograf ([SPEC 15](SPEC.md#15-open-questions-with-recommendations) P4) |
| 3D preview of LAZ point clouds | after v1.0 | the header and a 2D image are enough to recognise a file ([SPEC 15](SPEC.md#15-open-questions-with-recommendations) P5) |
| Direct sign-in through LDAP, groups from LDAP/AD | later | the MVP has local accounts or a reverse proxy (a path to SSO and AD); groups from LDAP/AD are deferred from v0.4 ([A-ADR-046](decisions/0046-team-sign-in-sessions-and-tls.md)): they need a directory client and its credentials on the server, while a team keeps a few groups by hand |
| macOS | no guarantee | priority is Linux and Windows ([SPEC 15](SPEC.md#15-open-questions-with-recommendations) P10) |
| GIS analyses | out of scope | analyses belong to QGIS |
| Hydrological calculations and statistics of series | out of scope | Hydrolog and Retman; for display only, Archiwista finds the annual maximum and minimum of a hydrological year in IMGW's half-year characteristics ([A-ADR-051](decisions/0051-monthly-and-annual-charts.md)) |
| Current IMGW and ČHMÚ data (states, warnings) | out of scope | only archives and series from the store |
| Own downloading or processing of data | out of scope | only the producers' APIs; a missing function is a requirement for the producer |
| QGIS plugin | out of scope | subproject 4 of the Kartograf roadmap |
| Object differences between snapshots of own data (added, removed, changed) | later | a separate decision; the MVP has metadata comparison and the curtain |
| A cap on a person's parallel sessions (ASVS 7.1.2) | later | v0.4 accepts unlimited parallel sessions for a small LAN team: a person and an administrator list and end them ([`docs/reports/v0.4-security-checklist.md`](reports/v0.4-security-checklist.md), delegated approval 2026-10-29) |
| A tamper-evident or remote copy of the action log (ASVS 16.4.2) | later | v0.4 keeps the log in the local state database (private directory, read by administrators through the API); an account with access to the server's files can still change it ([`docs/reports/v0.4-security-checklist.md`](reports/v0.4-security-checklist.md), delegated approval 2026-10-29) |
| Editing data and the history of single objects | out of scope | Archiwista is not an editor; snapshots are of whole files |
| Own data in a project's pins (restoring at a colleague's, "Verify") | out of scope | a pin names a store version ([A-ADR-049](decisions/0049-projects-in-archiwista.md)); own data has its own versions, the snapshots, which lie in the project directory and move with it |
| Deleting snapshots by Archiwista | out of scope | only growth; delete by hand outside Archiwista |
| File rights on the server and share | out of scope | Archiwista enforces permissions only in its interface, API, CLI, agent tokens and preview memory; file system access is the server administrator's responsibility ([A-ADR-029](DECISIONS.md#adr-029-store-write-role-and-project-sharing)) |

## Stages and their products

The stages follow each other. Each ends with a gate, the condition to go on.
Full acceptance criteria: [SPEC 13](SPEC.md#13-roadmap-v01--v10-mvp--v1x).

1. **Stage 0: architecture and plan.** Architecture decisions, **accepted
   2026-10-18**: Python + FastAPI, a Preact + htm interface without a build
   step, MapLibre GL, worker processes, rio-tiler, a Python package, team mode
   as one server ([A-ADR-004](DECISIONS.md#adr-004-python-server-with-fastapi), 006, 007, 008, 013, 015, 028). The reference
   computer and the v0.1 implementation plan are in
   [`plans/2026-10-18-plan-v0.1.md`](plans/2026-10-18-plan-v0.1.md).
   - Gate: architecture ADRs accepted (met), the v0.1 plan approved by the user
     (met: the plan after the review of 2026-10-18, executed in steps 0 to 14).
2. **v0.1 "Browser"**, **released as 0.1.0 (2026-10-19)**. Index, "Map",
   "Catalog", "File card", "Projects" (preview), "Store", the source mechanism
   with a stand-in second adapter, protection of local mode, the permissions
   model (state database, `Principal`, project visibility, administrator API and
   CLI).
   - Gate (met; evidence of every [SPEC 13](SPEC.md#13-roadmap-v01--v10-mvp--v1x) v0.1 criterion:
     [`reports/v0.1-measurements.md`](reports/v0.1-measurements.md)): the index
     agrees with the Kartograf read API (three live stores); the performance
     targets for 50,000 slots are met on SSD and SMB 3; a read-only store works;
     the security tests and the project visibility matrix are green. The
     Kartograf API is released in Kartograf 0.8.0 (tag `v0.8.0`; releases 0.7.2 to 0.8.0
     pin `v0.12.0`).
3. **v0.2 "Previews", released as 0.2.0 (2026-10-20).** Previews, the "Fan",
   the "Timeline", metadata comparison and the curtain; own project data and
   snapshots.
   - Gate: every file type has a preview or a reason it has none (met); CZ
     footprints within 2 m of a control point (met); a GeoPackage snapshot made
     during editing is consistent and an interruption leaves no partial version
     (met). **30 frames per second or more with 5,000 footprints is
     unverified** without a hardware GPU. Evidence and conditions:
     [`reports/v0.2-measurements.md`](reports/v0.2-measurements.md).
4. **v0.3 "Actions".** Availability with coverage labels (also PL images and
   releases of unit products), the "plan window", downloads, background jobs,
   freshness, project actions; the "store write" permission on actions;
   pre-building of previews of current versions (user decision 2026-10-19).
   - Gate: parity with the CLI; cancellation without partial versions; labels
     for the area "Kraków" agree with a manual calculation; UC-01 and UC-06
     live; an action that writes the store is refused without the permission;
     after pre-building, the first thumbnail of a current version from an
     HDD/SMB store is served from the local memory within the target time of a
     preview from memory ([SPEC 4.5](SPEC.md#45-performance)).
   - Status (2026-10-26): built; criteria 3, 5, 7 and 8 (local disk)
     met, the live criteria written for the user to run. Evidence and conditions:
     [`reports/v0.3-measurements.md`](reports/v0.3-measurements.md). In release 0.3.0
     with v0.4 and the projects (stage 6; D2 of 2026-10-31; the release named and frozen
     by the author on 2026-11-16); its project actions are rewritten by [A-ADR-049](decisions/0049-projects-in-archiwista.md).
5. **v0.4 "Team".** A server on the local network: sign-in, account management
   and project sharing in the interface, TLS, an action log, a shared queue, limits per
   person, file download, preferences ([A-ADR-046](decisions/0046-team-sign-in-sessions-and-tls.md), [A-ADR-047](decisions/0047-team-shared-work.md); LDAP/AD groups deferred).
   - Gate: a scenario with three people without double downloads (automated, and live by
     the user from a runbook); the permissions of the roles checked by tests; the action log
     complete; no start outside `127.0.0.1` without sign-in and TLS; a security checklist
     (OWASP ASVS 5.0 level 1 subset).
   - Status (2026-11-16): implementation, the review's fixes and T12's automated
     acceptance in `develop` since 2026-11-03, every C9 route called by each role as the
     matrix says; the checklist's five deviations accepted for the LAN deployment
     (delegated approval). The LAN runbook ([`reports/v0.4-lan-runbook.md`](reports/v0.4-lan-runbook.md)) ran on 2026-10-30
     on one machine and on the LAN (SMB, TLS, two computers with three people's sessions;
     a third computer is untested). In release 0.3.0 (the author's decision of 2026-11-16).
6. **Projects ([A-ADR-049](decisions/0049-projects-in-archiwista.md))**, in release 0.3.0 together with v0.3 and v0.4 (the
   author's decisions of 2026-10-31: option B of the Nogat plan, ECO-054, D2 and D6).
   Archiwista's own project file `archiwista-project/1`, pins of stored versions from
   "Stan lokalny", the "Catalog" and the file card, and of new data from the plan window;
   verification, update check, re-pinning and restoring; the project card with its area
   and activity; the exports of copies with `README.txt`. Plan:
   [`plans/2026-10-31-archiwista-projects.md`](plans/2026-10-31-archiwista-projects.md)
   (phases P2 to P6, after Kartograf and Obserwator remove their projects).
   - Gate: [SPEC 13](SPEC.md#13-roadmap-v01--v10-mvp--v1x) "Projects" (the file written and read back, two writers, pinning
     offline, the plan window's pins, the four jobs, D5, the activity, the exports, UC-06
     live).
   - Status (2026-11-16): P1 to P6 done, in `develop` since 2026-11-03; in release 0.3.0.
7. **v0.5 "IMGW stations".** The Obserwator add-on, stations, coverage of series,
   station card, freshness and synchronisation of archives, the check, re-pin and
   restore of IMGW archive versions pinned in projects (Obserwator builds the series
   offline, [A-ADR-056](decisions/0056-obserwator-raw-and-data-roots.md)).
   - Gate: the IMGW catalog index agrees with the Obserwator API; parity with
     the `obserwator` CLI; coverage labels agree with the table of edge cases.
   - Status (2026-11-16): the Obserwator source, the station views and the
     synchronisation of archives are in `develop` ([A-ADR-032](decisions/0032-imgwtools-source.md), [A-ADR-045](decisions/0045-station-views.md), [A-ADR-050](decisions/0050-obserwator-commands.md),
     [A-ADR-056](decisions/0056-obserwator-raw-and-data-roots.md)) and are in release 0.3.0 with Obserwator 3.0.0, in 0.3.3 with
     Obserwator 3.1.0 (the provider ids `IMGW` and `CHMU`) and in 0.4.0 with Obserwator
     3.2.0 (a version's tier and publication, ČHMÚ's groundwater stations, weekly and
     hourly series; [A-ADR-059](decisions/0059-obserwator-3.2.0.md)); the archive badge of the stations is not built.
8. **v0.6 "PL + CZ".** A PL + CZ view without merging, the merged border
   surface by Kartograf (KF), ČHMÚ stations through Obserwator in the v0.5
   views.
   - Gate: a surface at the border (Cieszyn) in EPSG:2180 and 5514 with a seam
     report, no zeros where `nodata` is, parity with the CLI; the ČHMÚ data index
     agrees with the Obserwator API, the coverage labels of ČHMÚ stations agree
     with the table of edge cases; UC-09 and UC-20 live.
9. **v1.0 "Release" (MVP).** A stable API, installation on Linux and Windows,
   user documentation, audits, measurement on a real SMB share.
   - Gate: the MVP success criteria of the [PRD](PRD.md).
10. **After the MVP:** v1.1 "Set", v1.2 "Assistant", v1.3 "Mosaic and
   comparison".

## Dependencies

**Producers** (requirements: [SPEC 12](SPEC.md#12-requirements-for-kartograf-and-obserwator)):

| Archiwista version | Needs from the producers |
| --- | --- |
| v0.1 | Kartograf: KA-1 to KA-6 (store read), KA-8 (dataset key convention: Kartograf 0.8.0 meets it in code, the rule is to be written in its ARCH) |
| v0.2 | none |
| v0.3 | Kartograf: KA-4 for plan items, KB-1 to KB-5, KB-7, KC-1 to KC-3, KD-1 to KD-4 |
| v0.4 | none |
| projects (released with v0.3 and v0.4) | Kartograf: KB-6 (`command_for_file`); Obserwator: IMGW-21 (`command_for_version`); both producers without projects (ECO-054) |
| v0.5 | Obserwator: IMGW-1 to IMGW-13, IMGW-20 (dataset key convention); IMGW-14 is withdrawn ([A-ADR-049](decisions/0049-projects-in-archiwista.md)) |
| v0.6 | Kartograf: KF (merged PL + CZ surface); Obserwator: IMGW-15 to IMGW-19 (ČHMÚ stations) |
| v1.0 | releases of Kartograf and Obserwator with all of the above |
| v1.1 | Obserwator: IMGW-12 (series export for the QGIS export) |
| v1.3 | Kartograf: KE, KG |

**Data in the store and its terms** (Archiwista shows the attributions and does
not change the terms):

| Data | Source | Licence notes |
| --- | --- | --- |
| NMT, NMPT, LAZ, orthophoto, BDOT10k, PRG, EGiB and others | GUGiK (through Kartograf) | free of charge, with the source named |
| DMR, DMP, orthophoto, ZABAGED, RUIAN and others | ČÚZK (through Kartograf) | CC BY 4.0 |
| CORINE, SoilGrids | Copernicus, ISRIC (through Kartograf) | open, with attribution |
| Hydro and meteo archives, station catalog | IMGW-PIB (through Obserwator) | IMGW-PIB terms: source formulas (section 5 items 3 and 4), purpose of use (section 3 item 2) |
| Hydro and meteo archives, station metadata (from v0.6) | ČHMÚ (through Obserwator) | CC BY 4.0, ČHMÚ attribution |
| Map base maps | Nogat's shared catalogue ([A-ADR-061](decisions/0061-nogat-shared-base-maps.md)): OpenFreeMap (OpenMapTiles vector tiles from OSM data, the kit's grey style); GUGiK's OSM BaseMap (raster, Poland only) and orthophoto (Poland only); a deployment's own base maps | ODbL and GUGiK's conditions of reuse; the credits on the map: „OpenFreeMap © OpenMapTiles, dane © autorzy OpenStreetMap”, „© autorzy OpenStreetMap, GUGiK”, „Ortofotomapa © GUGiK”; an own base map's as its deployment gives it |

**Test environment:** the sample live test store of Kartograf and a test Obserwator
directory in `<data-dir>`; the synthetic store of 50,000 slots from the
generator ([SPEC 11](SPEC.md#11-testing-and-verification)); an SMB 3 share for measurements.

## Risks and countermeasures

The full list: [SPEC 14](SPEC.md#14-risks).

| Risk | Effect | Countermeasure |
| --- | --- | --- |
| The MVP depends on an Obserwator release with a store (3.0.0, released with Archiwista 0.3.0 in the first joint release of the ecosystem; IMGW-1 to IMGW-13, IMGW-21) | v1.0 waits for Obserwator | requirements agreed early; v0.1 to v0.4 without Obserwator; the Obserwator source is an add-on |
| The MVP depends on ČHMÚ stations in Obserwator (IMGW-15 to IMGW-19, in its development version and read by the Obserwator adapter; the tool was renamed from IMGWTools in ECO-057) | v0.6, and with it v1.0, waits for Obserwator; a separate package changes the adapter | requirements reported early ([SPEC 12.7](SPEC.md#127-imgw--requirements-for-obserwator)); the same contracts with the supplier as an additive change; one Obserwator adapter, the adapter decision at the Obserwator release |
| Dependence on Kartograf releases (KA to KH); KF (merged surface, today R6 in the backlog) blocks the MVP | stages wait, v0.6 and v1.0 wait for KF | KA small and first; KF reported as an MVP requirement; a common schedule with the Kartograf roadmap |
| Team mode in the MVP widens the security scope | a longer way to v1.0 | v0.4 before the IMGW data; a security review in the v1.0 gate |
| An interface without type checking (Preact + htm without a build, [A-ADR-028](DECISIONS.md#adr-028-ui-in-preact--htm-without-a-build-step)) | errors found late | browser tests (Playwright), JSDoc; Vite and TypeScript can be added later without a rewrite |
| SMB semantics | a stale index | immutable versions, view refresh, a visible index state |
| Coverage labels misunderstood | a wrong choice of year | mockup, definitions in tooltips, a test with a user |
| Scope growing into a GIS program | less simplicity | the [PRD](PRD.md) boundaries; analyses in QGIS |
| No QGIS export in the MVP | loading data into QGIS by hand | a project's export of copies in category folders (and its ZIP), copying version paths and CLI commands in the MVP; the QGIS export in v1.1 |
| A snapshot of a file being edited (GeoPackage in QGIS, Shapefile) | an inconsistent copy | an SQLite backup copy for GeoPackage, the whole set of files for multi-file formats, a test in the v0.2 gate |
| Snapshots grow in the project directory | no disk space | the size in the snapshot plan, usage in the project view |
| The visibility filter missed in a new route or query (search, "Pinned in:", previews of own data) | a leak of names and data of private projects | the model from v0.1: a `Principal` in every service, one place of decision, the visibility matrix in the v0.1 gate ([A-ADR-029](DECISIONS.md#adr-029-store-write-role-and-project-sharing)) |
| Loss of the state database (accounts, groups, project visibility): it cannot be rebuilt from disk | projects return to default visibility | the database only local, migrations instead of rebuilding, `archiwista state export` / `state import` in the backup documentation |
| Projects move from the producers to Archiwista while the producers' releases are prepared (ECO-054) | Archiwista's build breaks when it is re-pinned to producers without projects | Archiwista keeps its producer pins until the phase that replaces the adapter calls (P4 of [`plans/2026-10-31-archiwista-projects.md`](plans/2026-10-31-archiwista-projects.md)); its own project file needs no producer |

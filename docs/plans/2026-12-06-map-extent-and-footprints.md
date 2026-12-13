# Plan: the map opens on the whole extent of the data, and a file of one unit is drawn as its unit

Approved: requested by the author on 2026-12-06; merge and release approved by the author on 2026-12-06 („approval to merge and release given”), and by the author's delegation to Fable on 2026-12-06 („Wszystkie pytania rozwiaz wg rekomendacji Fable.”)

Requirements: [SPEC 4.3](../SPEC.md#43-local-index) (the footprint of a file, the index tables), 5.4 (the map), 6.1 (the state in the URL), 9.2 (`GET /map/footprints`, `GET /map/stations`) and 12.1 KA-4; [A-ADR-014](../DECISIONS.md#adr-014-knowledge-of-the-store-format-only-in-kartograf) (the store's format only in Kartograf), [A-ADR-022](../DECISIONS.md#adr-022-data-without-location-catalog-instead-of-the-map) (only located objects on the map), [A-ADR-059](../decisions/0059-obserwator-3.2.0.md) (additions within the index's version 1); Kartograf's ADR-065 (the producer's side, released in Kartograf 0.11.0); REL-5.6, ECO-085, DEV-17.2, DEV-17.4. Decision: [A-ADR-064](../decisions/0064-map-extent-and-unit-outlines.md).

## Goal

Two faults of the map the author reported on 2026-12-06:

1. **The map opens on the whole extent of the data.** The author's sign-ins open on a small patch near Murowana Goślina instead of the data. The map opens on everything the filters match, footprints, stations and the project's own files together, also when the address the browser opens is an old one holding nothing but a position, and a new button „Pokaż cały zasięg danych” frames everything again at any time.
2. **A BDOT10k county file is drawn as its county, not as a rectangle.** A file of one administrative unit (a BDOT10k GeoPackage of a county, the other `teryt/` packages of GUGiK, a ČÚZK file of a cadastral territory) is drawn by the boundary of its unit, which Kartograf gives (its ADR-065), and the area filter, the local coverage and the file card use that boundary too.

## Findings (2026-12-06, `develop` `1e1567a`)

**Problem 1.**

- The production access logs (`<state_dir>/archiwista/logs/access-*.jsonl`) show that the author's sessions of 2026-11-27 09:43, 2026-12-05 19:56 and 2026-12-06 21:05 all start at the same address, `/?center=16.59447,52.53980&zoom=12.19`: a bookmark or an entry of the browser's history. The map took any `center` and `zoom` in the address for a shared view and never framed the data, so it opened on a patch of about 0.44° × 0.1° near Murowana Goślina, while the data span 12.07–26.36° E × 47.07–56.09° N (3,481 footprints; the soil and HSG files cover PL and CZ).
- The map wrote its own framing into the address: opening `/` became `/?center=17.99276,51.41118&zoom=6.34` at once, so whatever address the browser kept froze a view.
- The framing at the start asked `GET /map/footprints` of the whole world with 512 grid columns and downloaded every outline to work out a box (about 3 s on production); above 5,000 footprints it framed the grid cells of the footprints' centres, not their extent, and it left the stations out.
- No saved map view per person exists: the production `preferences` table holds only the base map, the year types and the path aliases. The bare address framed the footprints correctly (`bbox=-180,…` in the log entries of 21:06 and 21:13).

**Problem 2.**

- `file_footprint` (KA-4, Kartograf's ADR-045) gave envelopes only. A BDOT10k GeoPackage of a county takes the envelope of its header (`gpkg_contents`, source `header`), a unit file without one the envelope of its unit from the unit index (source `unit`), so neighbouring counties are drawn as overlapping rectangles. Archiwista may not compute a footprint itself ([A-ADR-014](../DECISIONS.md#adr-014-knowledge-of-the-store-format-only-in-kartograf)).
- On the author's store (56 BDOT10k counties, 112 entries; the PRG package `boundaries/pl_prg_shp/country/pl.zip` in the store) the header envelopes match the PRG county envelopes within about 13 m. Kartograf outlined all 112 entries offline from the store's PRG package in 3.77 s, the package read once; a county's boundary simplified within 10 m has a median of about 1,070 points and 25 kB of GeoJSON.
- The map draws every outline of a view. A copy simplified within 0.0005° (about 50 m) has a median of 9.5 kB per county, 3.8 MB for all 380 counties of PRG.
- The area filter already intersects an outline that is not a box exactly (`index/queries.py`), and the local coverage (`index/coverage.py`, `services/layers.py`) measures `version_shapes.wgs84`, so both follow a polygon once the index holds one.

## Decisions

| # | Decision |
|---|---|
| D1 | **`extent` in the map's answers.** `GET /map/footprints` and `GET /map/stations` gain `extent`, `[min_lon, min_lat, max_lon, max_lat]` in WGS84: the exact union of the boxes of everything counted in `total`, whole where it reaches out of the view, in the list and in the grid alike; `null` without any. Asked with the world as `bbox`, `limit=1` and `grid_columns=1`, it is the box of everything the filters match, and the answer carries no outline. |
| D2 | **The data framing.** Without a position, an area or a preview, the map frames the union of the footprints' `extent`, the stations' `extent` (a station product, or „Wszystkie produkty” when the store holds a station product) and the project's own files, widened to at least 0.003°. It replaces the query of 512 grid columns and the download of every outline. |
| D3 | **Only a person's move writes a position.** The map's own framings (the data, the area, the version previewed, the button of D5) write no `center` and `zoom` into the address and remove any that are there; the map's first view and a resize of its box (a panel folded, the window, the bar wrapping) write nothing. A drag, the wheel, the keys, the zoom buttons and a click on a cluster, a grid cell or a hint write the position, as before. |
| D4 | **A page opened anew.** When the page was opened anew (navigation type `navigate`: a link, a bookmark, a history entry, a typed address) and its address is unchanged since it loaded, an address naming nothing but a position (`center`, `zoom`) frames the whole extent (D2) and loses the position at once. A reload, Back and Forward, the interface's own navigation and a link that names a product, filters, an area, a preview or a station keep the position. The map embedded in another view keeps it too. Archiwista keeps no saved view of its own: the place to keep is an area („Widok mapy” → `area_id`). |
| D5 | **„Pokaż cały zasięg danych”.** A button right above the zoom buttons frames everything the filters match (D2) at any time; when nothing matches it frames the home view, PL + CZ (12.0–24.2° E, 48.5–55.0° N). |
| D6 | **An empty index.** Before the first scan the map shows PL + CZ and frames the data once the first scan ends, as before. |
| D7 | **A unit's boundary from Kartograf.** Kartograf 0.11.0's `file_footprint` gives `Footprint.unit` and `Footprint.outline` (its ADR-065: the PRG county or voivodeship, the RUIAN KU, from the caller's cache, the store's country package, or with network the unit index). The adapter maps an outline to a footprint of source `unit` with no native outline; a file of a unit whose boundary is not known yet keeps its envelope, marked `outline_pending` (`archiwista.sources.Footprint.outline_pending`). |
| D8 | **The pending mark.** A full scan and the `footprints` job ask again for every version marked pending; `write_footprints` replaces a pending envelope only by a footprint that no longer waits, and keeps it otherwise. An incremental scan does not ask again. |
| D9 | **The map's copy.** An outline of more than 200 positions gets a copy simplified within 0.0005° (topology kept, 6 decimals) in `version_shapes.display`, which the map draws (`GET /map/footprints`); the area filter, the coverage and the file card keep the outline itself (`version_shapes.wgs84`), and the R*Tree keeps the box. |
| D10 | **The local memory of units.** `UnitExtentCache` (`adapter/kartograf/unit_cache.py`, file `unit_extents.sqlite` in the plugin's cache directory, with `UNIT_CACHE_FILE`) keeps each unit's envelope and boundary for `file_footprint`; the envelopes-only `unit_bboxes.sqlite` of 0.6.0 and older is deleted by `remove_former_cache` when the adapter starts. |
| D11 | **The index, within version 1.** `versions.outline_pending` and `version_shapes.display` are additions within version 1 ([A-ADR-059](../decisions/0059-obserwator-3.2.0.md), ECO-085), made in place. `_Addition` gains `then`, statements run once right after the addition: that of `outline_pending` marks every footprint taken from a header or from a unit's envelope as pending, so the next full scan asks for its unit's boundary. |
| D12 | **The pin.** Kartograf `v0.11.0` by its tag, `SUPPORTED_VERSIONS` `>=0.11.0,<0.12` (REL-5.6): a Kartograf 0.10 lacks `UnitExtent` and is reported `incompatible`. |
| D13 | **Docs.** [A-ADR-064](../decisions/0064-map-extent-and-unit-outlines.md) with the errata it brings ([A-ADR-001](../DECISIONS.md#adr-001-separate-project-kartograf-as-a-dependency) erratum 6, [A-ADR-014](../DECISIONS.md#adr-014-knowledge-of-the-store-format-only-in-kartograf) erratum 5, [A-ADR-024](../DECISIONS.md#adr-024-data-sources-as-plugins-kartograf-required-imgwtools-optional) erratum 9), [SPEC 4.3](../SPEC.md#43-local-index), 4.4, 5.3, 5.4, 5.6, 5.8, 6.1, 9.2 and 12.1 KA-4, [SCOPE](../SCOPE.md), [USAGE](../USAGE.md) ("Updating to 0.7.0"), [AGENT_API](../AGENT_API.md), [ARCHITECTURE](../ARCHITECTURE.md), README, `CLAUDE.md`, [CHANGELOG](../CHANGELOG.md), [PROGRESS](../PROGRESS.md). The guide (`/guide`) does not describe how the map opens, so it stays. |

Out of scope: a saved map view per person (D4: the place to keep is an area); the PRG voivodeship GML package and the area GeoPackages of PRG and RUIAN, which Kartograf does not read (its ADR-065, C4); the guide's pictures.

## Phases

| # | Change | Verified by |
|---|---|---|
| P1 | Kartograf: `UnitExtent`, `Footprint.unit` and `Footprint.outline`, the store's boundary packages (its ADR-065), released as 0.11.0 | Kartograf's gate on `feat/unit-outlines` `7f6d1f8f`; its tag `v0.11.0` |
| P2 | D1, D7 to D12: the server (`index/queries.py`, `index/writer.py`, `index/schema.py`, `index/geometry.py`, the adapter and its cache, the API models), the pin | unit tests of the writer's pending replacement, the schema's data step, `display_outline` and `extent`; integration tests of the `footprints` job, the station `extent`, the HTTP `extent`; contract tests of Kartograf 0.11.0 and the cache |
| P3 | D2 to D6: the map view, the router (`openedAnew`), the canvas (the framing moves, the button) | e2e (Chromium): a stale position address frames the whole extent and loses `center` and `zoom`; a reload after a drag keeps the position; the button frames everything; a county is drawn as a polygon |
| P4 | D13 | review against the code |
| P5 | `scripts/gate.sh`; screenshots before and after on the same fixture stores; the migration measured on a copy of the production index (`archiwista reindex`); merge into `develop`, release 0.7.0 | the gate's log; the screenshots; the number of BDOT10k versions outlined and the wall time |

## Migration

- **The index** is completed in place on the first start (D11): two columns, and every footprint taken from a header or from a unit's envelope marked pending. Nothing is rebuilt and nothing is lost; until its unit's boundary comes, a pending file is drawn by its envelope as before.
- **The local memory of units** starts empty: the adapter deletes `unit_bboxes.sqlite` (with its `-wal` and `-shm`) and fills `unit_extents.sqlite` as boundaries are read.
- **The next full scan** (the scheduler's, every `full_scan_interval_h` hours, 24 by default; „Pełny skan” in „Magazyn”; `archiwista reindex`) asks for the pending versions without the network: from the memory, then from the store's PRG package (`boundaries/pl_prg_shp/country/pl.zip`) or RUIAN package (`boundaries/cz_ruian_shp/country/cz.zip`). On the author's store Kartograf outlined the 112 BDOT10k entries so in 3.77 s.
- **A unit the store's packages do not hold** gets its boundary from „Uzupełnij obrysy jednostek” (the `footprints` job, with the network: PRG's WFS or RUIAN), once per unit; an entry whose query fails is counted failed and keeps its envelope.
- **Kartograf** must be 0.11: `uv sync --locked --all-extras` installs `v0.11.0`; a Kartograf 0.10 installed beside Archiwista is reported `incompatible` by `archiwista doctor` and `GET /sources`.
- **The author's bookmark** opens once on the whole extent and the address loses its position; nothing else needs doing.

## Risks

- **Kartograf's tolerance.** Kartograf simplifies a boundary within 10 m, but GEOS may move a point next to a ring's start: on the PRG counties of 2026-12, 16 of 380 outlines lie up to 15.2 m from the boundary somewhere (its ADR-065). The map's copy adds up to about 50 m, under a pixel up to zoom 11 and a few pixels at zoom 14.
- **A unit without a usable boundary.** `UnitExtent.outline` is `None` when the index gives no usable geometry, and Kartograf attaches no outline whose envelope does not cover half of the file's (its sanity rule). Such a file keeps its envelope and its pending mark, so every full scan asks for it again; the memory answers without the network, so the cost is a lookup.
- **A shared plain position.** A link holding nothing but a position, sent to someone, opens on the whole extent too (D4); a place to share is an area or a link with filters.
- **The network job.** With the network the `footprints` job may now ask PRG or RUIAN once per pending unit and fail with Kartograf's `DownloadError` per entry; the job counts such entries as failed.

## Results

- P1: Kartograf's ADR-065 on `feat/unit-outlines` (`7f6d1f8f`; its gate: 9,577 passed, 1 skipped, coverage 94.84%), released as Kartograf 0.11.0 (tag `v0.11.0`); between `7f6d1f8f` and the tag only the version in `__init__.py` differs.

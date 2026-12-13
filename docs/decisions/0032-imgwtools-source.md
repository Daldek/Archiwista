# ADR 0032: The IMGWTools source: one adapter, the extra, read first

**Date:** 2026-10-25
**Status:** Accepted. Supplements [A-ADR-019](../DECISIONS.md#adr-019-two-store-producers-kartograf-and-imgwtools) and [A-ADR-024](../DECISIONS.md#adr-024-data-sources-as-plugins-kartograf-required-imgwtools-optional). Decided by the plan
[`docs/plans/2026-10-25-archiwista-next.md`](../plans/2026-10-25-archiwista-next.md) (Part 2, steps I1 to I7), whose approval is
delegated; the author may still amend it (D8). Decision 14 is superseded by [ADR-049](0049-projects-in-archiwista.md)
(erratum 1); the tool is called Obserwator (erratum 2, ECO-057).

**Context:** [A-ADR-019](../DECISIONS.md#adr-019-two-store-producers-kartograf-and-imgwtools) gave Archiwista two producers behind one source interface, and
[A-ADR-024](../DECISIONS.md#adr-024-data-sources-as-plugins-kartograf-required-imgwtools-optional) made Kartograf required and IMGWTools an optional plugin, both before IMGWTools
had a store contract. IMGWTools 3.0.0 (untagged; its branch `feature/data-output`, its
ADR-007) has one now: the marker `imgw-store.json` (`imgw-store/1`), the sidecar
`imgw-meta/1`, the series index `imgw-series/1`, the project manifest `imgw-project/1` and a
read API (`store_info`, `iter_store`, `read_meta`, `open_project`, `get_project_status`).
One package and one store root serve two providers, IMGW-PIB and ČHMÚ (`provider`
`IMGW-PIB` and `CHMI`); the dataset key (`pl.imgw.hydro_daily`, `cz.chmi.hydro_daily`) tells
their files apart. The plan builds the read side first, on its own branch, and ships it with
0.5.0 (D4). Options: (a) one plugin for both providers; (b) one plugin per provider; (c)
IMGWTools as a required dependency; (d) reading the files of the store without the package;
(e) the actions of IMGWTools (check, synchronise, build, export) together with the read
side.

**Decisions:**

1. **One plugin for both providers (a).** The entry point is
   `imgw = "archiwista.adapter.imgw:load"`. `archiwista.adapter.imgw` declares
   `PRODUCER = "imgw"`, `PACKAGE = "imgwtools"`, `SUPPORTED_VERSIONS = ">=3.0.0,<4"` and the
   four `SCHEMAS` it reads; its factory compares the installed IMGWTools with the range
   before it imports the package, so a missing or unsupported one is a state of this source
   (`not_installed`, `incompatible`) and nothing else stops. The segment of an entry is its
   dataset, so the files of the two providers never mix; a slot is the directory that holds
   the versions of one file. (b) is rejected: one package, one store root and one marker
   would be probed by two plugins, and the settings name one directory per producer.
2. **The dependency is the extra `archiwista[imgw]`.** It is `imgwtools[store]` pinned by
   commit (REL-5.3) until the tag `v3.0.0`; `[store]` brings `pyarrow` for the Parquet
   series, which the adapter never imports. One lock holds both configurations
   ([A-ADR-024](../DECISIONS.md#adr-024-data-sources-as-plugins-kartograf-required-imgwtools-optional), item 5) and CI runs the offline suite once with the extra, in the gate, and
   once without it (A-ADR-024, item 6). (c) stays rejected by A-ADR-024; (d) by [A-ADR-014](../DECISIONS.md#adr-014-knowledge-of-the-store-format-only-in-kartograf):
   the knowledge of the layout stays with the producer.
3. **A missing source is a state.** `GET /sources` and `archiwista doctor` list `imgw` whether
   or not IMGWTools is installed. Without it the state is `not_installed` and the fix is
   `pip install "archiwista[imgw]"`; for a source that no store uses, `doctor` reports a
   warning and its exit status stays 0. Kartograf and everything else are unaffected.
4. **Read first (e is rejected).** The adapter implements the source interface and two optional
   capabilities (decisions 7 and 8): it probes a directory, scans the entries of `iter_store`, reads
   the metadata of a file again, places a file by its country and reads a project and its
   status. It writes nothing and uses no network; the store stays read-only for Archiwista.
   Archives, series, station catalogs and PMAXTP cells are versions; what the producer cannot
   read is a problem with the producer's own problem code, never a state of the source;
   the observation register of a slot (a source republished the same content) is
   publication history and never a version, a link or a count. The actions of IMGWTools
   follow on the action layer of v0.3 (plan, Part 3), in v0.5.
5. **The marker is judged in the adapter, by file name and schema** (DEV-19.12, DEV-19.13).
   An empty root, or one holding only the server's `api_keys.json`, is `available` (the first
   write creates the marker); a root with `archives`, `series`, `stations` or `pmaxtp` and
   no marker is `incompatible` with the reason `no_marker` and the hint
   `imgw store init --root <path>`; another schema or an unusable marker is
   `unsupported_marker`, decided by the codes of `StoreInfo.problem_codes`
   (`unsupported_store`, `invalid_marker`); `kartograf-store.json` is `foreign_store`; any
   other directory is `not_a_store`. The producer gives a layout without its marker and a
   directory that is no store the same code (`missing_marker`), so the names in the
   directory tell those apart. `SourceState` carries the `reason` and the `hint`. The
   contract tests pin every verdict to the codes of `store_info` and to what `init_store`
   and `open_store` of IMGWTools do with the same directory, so the judgement cannot drift.
6. **A settings change looks for nested stores two levels down.** DEV-19.14 wants the
   ancestors and the existing descendants of a store root searched for markers. The producers'
   writers walk the whole tree below a root before they write; a settings change that did the
   same would list the 50,000 slots of a large store, on a share, at every new or moved
   directory. `check_nesting` looks in the ancestors of the real path, and in the directories
   up to two levels below it (the products and segments of Kartograf, the trees and datasets
   of IMGWTools: a few dozen), never through a link, and only around a new or a moved
   directory, so a share that is not connected does not block other edits. A store put deeper
   is found by the producer's writer when it writes. Rejected: the full walk, and the ancestors
   alone (a store below the directory is the nesting that a later write would refuse).
7. **A slot has the producer's key, a segment is a dataset, and history stays history**
   (plan I3, `SCHEMA_VERSION` 7). Beside what Kartograf's layout gives, the index keeps the
   producer's own name of a slot (`slots.slot_key`, opaque to the index: for IMGWTools
   `archive:pl.imgw.hydro_daily:2024/codz_2024.zip`, `series:<dataset>`,
   `catalog:<provider prefix>.stations`), the provider of a version (`versions.provider`)
   and the observation register of an archive slot (table `observations`). `SourceEntry`
   carries `slot_key`, `slot_name` (a name for people where the directory's name is none:
   the file of an archive, the key of a catalog) and `observation`. IMGWTools has no
   segments to scan: `iter_store` has no scope below the root, so a pass per dataset would
   read the whole store once per dataset. Its entries still name their dataset, so the
   optional capability `SegmentDescriptionAdapter` (`describe_segment`; `SegmentedAdapter`
   extends it) lets the scan describe the segments the entries named, at the end of the
   pass. A dataset is described from the producer's registry: its Polish title, the
   country of its provider, `dataset_key` the current key and a product that only groups
   it (decision 10); the station catalogs `pl.imgw.stations` and `cz.chmi.stations`, which
   are slots of the store but no datasets of the registry, are named after their provider;
   any other key is not recognised, keeps its own name and has no product. An observation
   is history, never a version, a link or a count: it is kept only when its slot is known
   by the end of its batch (it never makes a slot), a known record costs nothing, and one
   that a pass does not see again is forgotten. Rejected: reading the key from the layout
   (the layout is the producer's knowledge, [A-ADR-014](../DECISIONS.md#adr-014-knowledge-of-the-store-format-only-in-kartograf)); a list of segments for IMGWTools;
   observations as versions (they would change every count and, for an archive, its
   current version).
8. **IMGWTools names the current version of a slot, and the index only asks** (plan I3,
   commit 2). IMGWTools has no links, so no entry says which version of a slot is current.
   The optional capability `CurrentVersionAdapter` (`current_version(root, slot_key)`) asks
   the producer, which reads every sidecar of the slot: the newest `Last-Modified` of an
   archive, the newest download of a series, a catalog or a PMAXTP cell. The index asks once,
   at the end of a pass (`IndexWriter.finish_pass(current=...)`), before its transaction: for
   the slots with a key that the pass touched (a version written, back or gone, a problem
   found or resolved) and for those with a key and no current version of which the pass saw
   a version (the batches are written before `finish_pass`, so a pass that did not finish
   would leave them with none for ever). An unchanged incremental scan asks for no slot; a
   slot with a damaged version is asked at every scan, which costs the producer a read of its
   few sidecars. The answer becomes `slots.current_path` only for a version the pass saw (a
   version published since the listing is taken by the next scan, and the index never holds a
   current path it has no version for, which would read as an orphan link); a slot with a key
   is not unlinked for want of a link. A damaged version in a slot (an invalid sidecar,
   another schema, a size that differs, a stray file) gives no answer: the slot has no
   current version, an older one is not chosen in its place, and the slot is `unreadable`
   with its problem. So does a slot the producer cannot read at all (a link in its path, a
   key it no longer knows), because a slot an earlier pass indexed must not fail the scan
   that finds it gone. A file the system cannot read is an unavailable store, as in a
   listing, and a root that is no store anymore is the producer's error. `missing_sidecar` is
   an interrupted or a running publication, not a version: the older version stays current
   and the problem is explained as non-critical and usually temporary; `unknown_schema` has
   its own text. Rejected: choosing the newest version in Archiwista (the producer's rule,
   [A-ADR-014](../DECISIONS.md#adr-014-knowledge-of-the-store-format-only-in-kartograf)); asking at every scan (a read of every slot, on a share); a current version
   for a version the pass did not see.
9. **A segment is scanned by the producer that owns it** (plan I3, commit 3). A job that
   scans one segment (`ScanRequest.segment`) asks the index which producers described it
   (`segments.producer`, `IndexQueries.segment_producers`) and scans only their directories,
   so a Kartograf segment is never offered to the IMGW directory of the same store. A name
   the index does not know belongs to the producers that scan by segment
   (`SegmentedAdapter`: Kartograf), so a store of only Kartograf behaves as it did before
   the IMGW source. IMGWTools cannot scan one segment (decision 7: `iter_store` has no scope
   below the root, and a pass per dataset would read the whole store once per dataset), so
   for it a segment is a label and a job that names one fails as `unsupported` (message
   `job.segment_scan_unsupported`) before anything is scanned, as the link check does for a
   producer without links; so does a name nobody owns in a store without a producer that
   scans by segment. The IMGW directory is always scanned whole, and an incremental scan of
   it costs only what is new. Rejected: the `ValueError` of `scan_store` (an internal error
   for a valid request that the producer cannot serve); a pass per dataset (above); the
   whole directory for a job that names a segment (the caller asked for less than it gets,
   and the result would name a segment that was not scanned).
10. **An IMGW dataset has its family for a product** (plan I3, commit 3). IMGWTools has no
    products, but the store view and the product list of the Map group segments by product
    and put the ones without under "unknown product" ("Nierozpoznane segmenty"), where
    every IMGW dataset would sit among the segments a plugin did not recognise.
    `describe_segment` therefore gives a dataset the family the registry declares for it
    (`DatasetDescriptor.kind`: `hydro`, `meteo`), the one dataset that has none (PMAXTP) its
    short name, `pmaxtp`, and a station catalog `stations`; a key the registry does not
    know has no product, as an unrecognised segment of Kartograf has none. The product is a
    label that groups datasets, those of both providers together (`hydro` holds IMGW-PIB
    and ČHMÚ, which stay apart in their segments); it follows the segment into the slots,
    the catalog filter `product` and the search. The key stays opaque ([SPEC 4.2.1](../SPEC.md#421-dataset-keys-contract-with-producers): Archiwista
    never derives a product from it), so the family is the producer's own word for the
    dataset the key names, not a part of the key. Rejected: no product (the store view
    and the Map would call every IMGW dataset unrecognised); the first word of the key (the
    same labels today, by a rule the [SPEC](../SPEC.md) forbids); one product `imgw` (hydrological and
    meteorological files, station lists and PMAXTP cells have only their provider in
    common, and `provider` already says it).
11. **The stations are those of each provider's current catalog, read when it changes**
    (plan I4). The optional capability `StationCatalogAdapter` names the provider whose
    catalog a slot is (`station_catalog(slot_key)`: `catalog:<key prefix>.stations` of the
    producer's registry, no disk access) and reads a catalog version
    (`read_stations(root, version)`: IMGWTools' `read_catalog`, which checks the file
    against its sidecar). After a pass over the whole store, outside its transaction,
    the index reads the current version of each provider's catalog only when it is not
    the version its stations came from (`station_catalogs`); a full scan reads every
    catalog again, so a rebuild needs no other trigger. The provider's rows and points
    are replaced in one transaction, so a reader sees the old catalog or the new one. A
    station is its store, provider and code as text (IMGW-PIB codes have nine digits,
    ČHMÚ ones are WIGOS identifiers; the provider of the catalog decides), and a code met
    twice in one catalog keeps its first row. A station without a location keeps the
    catalog's reason (`none`, `zero`, `outside_country`) and has no point (P13,
    [A-ADR-022](../DECISIONS.md#adr-022-data-without-location-catalog-instead-of-the-map)). A provider whose catalog has no current version (gone, or a damaged
    version in it: decision 8) has no stations; a version IMGWTools refuses
    (`ProducerError`) leaves it none as well, with the scan notice `stations_unreadable`,
    and the next scan reads it again; a file the system cannot read makes the store
    unavailable, as a listing does, and the rows stay. The queries (`IndexQueries.stations`,
    commit 2) keep the location groups apart ([SPEC 4.3](../SPEC.md#43-local-index) point 3): a box (`station_points`,
    then the stored coordinates, edges included) takes located stations only, and the
    stations without a location are counted beside it after the attribute filters, never
    narrowed by the box; asking for the group `none` lists them. A river with its
    tributaries (P19) is the range `code <= x < next` over the index of hydrographic codes,
    where `next` follows every text that begins with the code; a code with `-` between its
    parts (ČHMÚ HLGP4) begins with whole parts only, so `1-05` takes `1-05-03-0110` and not
    `1-050-01-0001`, while the IMGW `2138` takes `21382` and never `2139`. Rejected: reading
    the catalogs at every scan (a parse of every station per scan on a share); keeping the
    rows of a version the producer refuses (stations that are no current catalog's); a
    station by code alone (the codes of two providers could meet); `LIKE` or `GLOB` for the
    prefix (their wildcards are characters a code may hold, and a range uses the plain
    index).
12. **The coverage is that of each dataset's current series, counted by year when it
    is written** (plan I5). The optional capability `SeriesIndexAdapter` names the
    dataset whose series a slot is (`series_dataset(slot_key)`: `series:<dataset key>`
    of a dataset of the registry, no disk access) and reads a series version
    (`read_series_index(root, version)`: IMGWTools' `read_series_index`, which checks
    the listing against its sidecar and the presence of every station's file, never
    reading one; the dataset's provider, family, unit and first year come from the
    registry entry, and each station's file is made relative to the store). After the
    stations, as in decision 11, the index reads a dataset's listing only when its
    current version is not the one its coverage came from (`series_catalogs`), and
    replaces the dataset's rows (`station_series`: one per variable key of a station,
    `Q` or `Q_max@winter`, with the first and last date with a value, the gaps, the
    accumulated sums and the station's own periods) in one transaction. Each year of a
    variable is counted then (`series_years`, `index/series.py`), in hydrological and
    calendar years (half-year characteristics: hydrological only, [SPEC 4.8.2](../SPEC.md#482-time)), in units
    of the series (a day, a month, one half-year value per hydrological year): its
    units, the known ones (within the station's own periods for a dataset of station
    files, else the version's; [A-ADR-021](../DECISIONS.md#adr-021-coverage-labels-of-imgw-series) erratum 3) and those with a value (the known
    units from the first to the last value outside the gaps). The gap lists decide, not
    the producer's count of units with a value, which the fixture shows can differ; a
    year without a known unit between two known ones has a row with nothing known, so
    an unknown year is never a gap. A version IMGWTools refuses leaves the dataset no
    coverage, with the scan notice `series_unreadable`; a unit the index cannot count
    is refused the same way. Rejected: reading the Parquet series (the labels must
    follow from the listing, [SPEC 4.8.4](../SPEC.md#484-coverage-and-series-labels)); counting the years when a label is asked for
    (every range and year type of every station would walk the gap lists again);
    trusting `with_value` of the listing (it disagrees with its own gaps). The labels
    (commit 2) are computed from those rows when asked (`IndexQueries.station_coverage`,
    `series_label`), as structure; the text comes from the catalog `series.*` in the
    language of the request (`api/models_stations.py`), as the availability labels do.
    R defaults to the dataset's first year (else the first known year) up to the last
    year of the version's periods, the year type to hydrological for hydro and
    calendar for meteo; the share of gaps is rounded up and capped at 99% (a range with
    a value is never all gaps); "brak danych" of a hydro series names the station's
    variables with a value ("tylko H").
13. **The stations are read through four routes, from the index only, while their source
    is available** (plan I6). `GET /stations`, `/stations/{code}`,
    `/stations/{code}/coverage` (the Timeline) and `/map/stations` read `stations`,
    `station_series` and `series_years`, never a series file, and answer `503
    missing_dependency` (`source_unavailable`) while IMGWTools is not available
    (`STATION_PRODUCER`), even when the index still holds its stations ([SPEC 5.8](../SPEC.md#58-sources-as-plugins-registration-installation-versions)): they
    could not be refreshed, and the formula and the licence they carry are the
    producer's. The dataset is the parameter `dataset` (its key, `pl.imgw.hydro_daily`)
    where [SPEC 9.2](../SPEC.md#92-resources) had `product`: an IMGW product is a family of datasets (decision 10)
    of both providers and every time unit, while a label belongs to the series of one
    dataset. An area (`area_id`, or `bbox` with `bbox_crs`) takes the located stations
    it covers, edges included, and those on its boundary ([SPEC 6.7](../SPEC.md#67-imgw-stations-and-series)): closer to the
    boundary than their location uncertainty, on either side, the circle drawn as an
    ellipse at the station's latitude (`geometry.area_places`); the candidates come from
    the R*Tree in the area's bounds widened by the largest uncertainty, so a far station
    with a wide circle is not missed. `boundary=false` leaves the boundary group out of
    the rows and still counts it. A station without a location is never placed in an
    area or a box: it is counted after the attribute and coverage filters ([SPEC 4.3](../SPEC.md#43-local-index)
    point 3) and listed by `location=none`. The coverage filters (`coverage`
    `<variable>:<state>`, `min_complete_years` `<variable>:<years>`) need `dataset` and
    label the variables they name, in R and the year type, for every station the other
    filters leave, before the page is cut, so a cursor pages one result and
    `counts.hidden` says how many stations they hid; states of one variable are
    alternatives, different variables must all match, a variable of several half-year
    periods passes when each period does, and a station without the variable never
    passes. A code is its provider's in a store: a code that several stations share
    (two stores, two providers) is `400` (reason `ambiguous_station`,
    `details.stations`) until `store` and `provider` name one. `archiwista stations
    list` and `stations show` take the parameters of the first two routes as options of
    the same names, built from the routes' query models, and print the routes' models
    with `--json` ([AGENT_API](../AGENT_API.md)). The archive badge of SPEC 9.2 and the input archives of
    the card need the archives of a dataset's years from the producer, a capability the
    source interface lacks, and are not built. Rejected:
    the filters after paging (pages of any length, and no count of what they hid);
    placing a station without a location by its province or river (a guessed location,
    P13); the first of the stations an ambiguous code means (an answer about another
    station than the one asked for); the stations without their source (decision 3).
14. **A project is its directory, with the manifest of each producer** (plan I7, [SPEC](../SPEC.md)
    4.7). A project directory may hold `kartograf-project.json`, `imgw-project.json` or
    both, each written only by its producer. The index keeps one project per directory
    (`projects`: the key, the path, the access key and the name; the key is made from
    the name when the first manifest is read and kept while the directory holds one)
    and each producer's manifest as it was last read (`manifests`: the store it names,
    its status or the producer's message, its stamp); `project_tasks` and `pins` carry
    the producer of their manifest and go with it. `PROJECT_MANIFESTS` names both files
    in the order in which a project's manifests and their tasks are listed, Kartograf's
    first. A scan of a producer's directory reads that producer's manifests and
    replaces only their tasks and pins; a manifest that is gone takes its tasks and
    pins, and the project goes with its last manifest. An invalid manifest stays
    visible with its producer's message and hides nothing of the other's; a task name
    used in both manifests is the project problem `duplicate_task` ([SPEC 14](../SPEC.md#14-risks)). One key
    per directory cannot live on rows of one producer each (`UNIQUE (producer, path)`,
    a key per row), so the index moves to `SCHEMA_VERSION` 13: an existing index is
    rebuilt and filled by the next full scan. The API is changed without an alias: a
    project (`ProjectItem`, `ProjectCard`) lists `manifests[]` (`producer`, `store`,
    `status`, `problem`, `scanned_at`) in place of those members of its one manifest;
    tasks and pins name their `producer`; `GET /projects/{project}/status` answers
    `manifests[]`, the producer's check of each manifest now (or, while its store is
    unavailable, the last scan's, `stale`), and the first refusal of a producer is the
    answer; `GET /projects?store=` lists a project once when any of its manifests
    names the store. A change (`POST /projects/{project}/tasks`, `DELETE
    /projects/{project}/tasks/{name}?producer=`) and a job (`POST
    /projects/{project}/jobs`) act on one manifest: the one of the `producer` they name
    (`--producer` of the commands), else the project's only one. A project of several
    manifests refuses a request that names none (`400 validation_error`, reason
    `producer_required`), and a producer without a manifest in the project is `400`,
    reason `other_producer`, both with `details.option` `producer`; a job keeps the
    named producer in its `params`, so a retry acts on the same manifest. IMGWTools
    has no project actions yet (`422 unsupported`, `no_project_actions`): v0.5 adds its
    commands. Rejected: a project per producer and directory sharing one key (a key
    that names two rows, while the access entry, the own data and a job are each the
    project's, by its key or its directory); the members of a primary manifest
    (Kartograf's) at the top level with the other beside them (a second store, state or
    problem shown nowhere, and a broken primary would hide the other); a job over the
    tasks of every manifest (each producer runs its own manifest, with its own store
    and lock; dropping `producer_required` for a job is left to v0.5, when both
    producers have project actions).

**Consequences:** A default installation shows `imgw` as `not_installed` in the sources list
and as a warning of `doctor`. The tests that assumed Kartograf is the only source change;
the tests of the adapter import IMGWTools and are not collected without it. The pinned
commit is not on GitHub yet, so the lock resolves it only where the uv git database of
IMGWTools holds it, and CI cannot be green before IMGWTools is pushed (plan, risks); the
release pull request replaces the commit with the tag. The four things IMGWTools lacked at
its first commit of ADR-007 were requested there (DEV-17.5) and are met at the pinned
commit: a machine code of each problem in `StoreInfo.problem_codes`, the `producer` and
`producer_version` of a sidecar in `Meta`, `iter_store(skip_versions=)` in the shape of
`ScanScope.known_versions` (an incremental scan reads no sidecar of a known version) and
one rule for a marker (the reader needs only its `schema`, as `open_store` does). A store
takes an IMGW directory beside or instead of its Kartograf one (the settings step of the
same plan, `StoreConfig.imgw`): the scan indexes its files as versions of their slots,
with the current version IMGWTools names (decision 8); a source that is not available has its directory skipped and its
entry kept ([SPEC 5.8](../SPEC.md#58-sources-as-plugins-registration-installation-versions)); and a directory that lies in a store of any producer or holds one is
refused by the marker file names at its own field (DEV-19.14), looking two levels down
because the producer's writer, which looks at the whole tree, is not run by a settings
change. The index keeps the stations of each provider's current catalog (decision 11)
and the coverage of each dataset's current series with its years (decision 12), and
serves them through the station routes and `archiwista stations` (decision 13). The
projects of IMGWTools are found beside Kartograf's, in the same directories or alone
(decision 14); [ADR-039](0039-project-changes.md) and [ADR-040](0040-project-jobs.md) have an erratum for a project of two manifests.

**Erratum 1 (2026-10-31, the author's decision ECO-054; [ADR-049](0049-projects-in-archiwista.md)):** decision 14 is
superseded. IMGWTools and Kartograf remove their projects, so a project is no longer its
directory with the manifest of each producer: it is a directory holding Archiwista's own
`archiwista-project.json` (`archiwista-project/1`), found by that file only (no
`PROJECT_MANIFESTS`), with the stores of its producers and groups of pins of any producer in
one file (ADR-049 decisions 1, 5 and 7). The index tables `manifests` and `project_tasks` go
(`projects`, `project_stores`, `pin_groups` and `pins` instead, `SCHEMA_VERSION` 15), and with
them `manifests[]` of the API, `producer_required`, `other_producer`, `duplicate_task` and
`no_project_actions`. The adapter no longer reads projects (`read_project`, `project_status`)
and its `SCHEMAS` lose `imgw-project/1`. The other decisions are unchanged; the IMGW versions a
project pins are pins like Kartograf's (ADR-049 decision 8).

**Erratum 2 (2026-11-03, the author's decision ECO-057; Obserwator ADR-009):** IMGWTools is
called Obserwator, and every name this record derives from the tool follows; no decision
changes. The extra is `archiwista[obserwator]` (`obserwator[store]`, pinned by commit), the
entry point `obserwator = "archiwista.adapter.obserwator:load"`, and the package
declares `PRODUCER = "obserwator"`, `PACKAGE = "obserwator"` and the `SCHEMAS`
`obserwator-store/1`, `obserwator-meta/1` and `obserwator-series/1`. A store names the
directory `obserwator` (`StoreConfig.obserwator`, field "Katalog Obserwatora"), the
marker is `obserwator-store.json`, the fix of a store without it is `obserwator store init
--root <path>`, the default root comes from `OBSERWATOR_ROOT`, `[obserwator] root` of
`nogat.toml` or `<data_dir>/obserwator`, and a producer error has the reason
`obserwator_error`. The provider IMGW-PIB, the dataset keys `pl.imgw.*` and the
requirement ids IMGW-1 to IMGW-21 keep their names. Nothing is migrated (ECO-056): the
index is rebuilt (`SCHEMA_VERSION` 18), and a settings file, a store or a project file
that names `imgw` is renamed by hand or written again. The names above in decisions 1
to 14 read through this map.

**Erratum 3 (2026-11-21, Nogat ECO-082, its plan `2026-11-21-national-provider-names`
step 4; Obserwator 3.1.0):** ČHMÚ's identifiers are its national acronym without
diacritics. The provider this record calls `CHMI` is `CHMU`, the dataset keys `cz.chmi.*`
are `cz.chmu.*` (the station catalog `cz.chmu.stations`), and the store directories
named by them `series/versions/chmu_*`, `stations/versions/chmu_stations` and
`analyses/versions/cz.chmu`. A station's `location_source` names the dataset its
position came from (`pl.imgw.hydro_now`, `pl.imgw.meteo_now`, `cz.chmu.hydro_now`,
`cz.chmu.hydro_stations`, `cz.chmu.meteo_now`, `cz.chmu.meteo_stations`), or `static`
and `user` as before. No decision changes and nothing is translated: Archiwista reads
only the new names, and its index is rebuilt (`archiwista reindex`) from a data root
that Obserwator 3.1.0 built; the raw root stays, as Obserwator reads its archives' older
sidecars under the new key and provider. The old names in decisions 1 to 14 read through this map.

**Erratum 4 (2026-11-21, Nogat ECO-082 as extended the same day, DEV-2.5; Obserwator
3.1.0):** IMGW-PIB's identifiers lose the legal suffix too. The provider this record and
erratum 2 call `IMGW-PIB` is `IMGW`: the `provider` of the API, of its filters
`?provider=` and `--provider`, of a station's reference `<store>/IMGW/<code>` and of the
index, and the hand-off's `provenance.series.source` `imgw` (Nogat's registry id). Its
slugs and store directories start with its acronym as ČHMÚ's do (Nogat's plan,
decision 1a): `series/versions/imgw_*` (`imgw_hydro_daily`…) and the station catalog
`stations/versions/imgw_stations` beside `chmu_stations`, no longer `stations/versions`
itself; PMAXTP, the one dataset without a family, keeps its slug for a product
(decision 10), now `imgw_pmaxtp`. The dataset keys `pl.imgw.*` and the licence id
`IMGW-PIB` (which names IMGW-PIB's terms in Obserwator's sidecars) are unchanged. Text
for a person keeps the institute's acronym: the interface and the command line's text
name a provider by its id through one table (`common.provider_imgw`,
`common.provider_chmu` of the messages, `provider` of `web/src/labels/common.js`),
„IMGW-PIB” and „ČHMÚ” ([SPEC 6.7](../SPEC.md#67-imgw-stations-and-series)); the attribution lines are unchanged. No decision
changes and nothing is translated: the index is rebuilt (`archiwista reindex`) from a
data root Obserwator 3.1.0 built, which reads stored sidecars with the provider
`IMGW-PIB` as `IMGW`.

**Erratum 5 (2026-11-23, [A-ADR-059](0059-obserwator-3.2.0.md); Nogat ECO-085, Obserwator 3.2.0):** decision 12's "a
unit the index cannot count is refused the same way" no longer holds. The index counts
days, weeks, months, half-years and hours; a series of any other unit is refused by the
adapter as `unsupported` (reason `series_unit`) before its file is read, and the scan
skips it without failing: its versions stay listed, its slots are recorded in
`skipped_series` and one warning `series_skipped` is given per dataset when a slot's
version changes and on a full scan. The months of an hourly series, each in a slot
`series:<key>:<YYYY-MM>`, are joined into one series of the dataset.

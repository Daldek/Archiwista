# ADR-062: A project's folders in English within `archiwista-project/1`, the marker `layout` and `project-migrate`

**Date:** 2026-12-02
**Status:** accepted (2026-12-02; release 0.5.1); Nogat ECO-101 (its bounded exception to ECO-085) and DEV-2.6; amends [ADR-049](0049-projects-in-archiwista.md) (decisions 1, 4 and 13, errata 2, 3 and 8; its erratum 11) and [SPEC 4.7.1](../SPEC.md#471-own-data-and-snapshots-v02-a-adr-027) (the default data folder and the folder and document of the snapshots, [ADR-027](../DECISIONS.md#adr-027-own-data-in-the-project-directory-and-archiwista-snapshots))

**Context:** Until 0.5.0 Archiwista wrote a project in Polish names chosen by [ADR-049](0049-projects-in-archiwista.md) and [ADR-027](../DECISIONS.md#adr-027-own-data-in-the-project-directory-and-archiwista-snapshots): its area files in `obszary/` (`area.path` `obszary/<area id>.geojson`, and a plan group's calls name the same file, ADR-049 erratum 3), its exports in `eksport/<name>/` and `eksport/<name>.zip`, its default data folder `dane/`, and the snapshots of its own data in `<data folder>/.wersje/<path>/<label>/` with the document `migawka.json` (`archiwista-snapshot/1`). On 2026-12-02 it was decided that the names a tool writes or hands to a person are English (Nogat ECO-101, DEV-2.6), that the project file stays `archiwista-project/1`, that the projects are moved only by an explicit command, and that an export's content stays as written.

A renamed area path is a change an older reader cannot skip, so ECO-085 would increment the schema; under `/1` nothing tells an older reader that a project was moved. Read at the tags `v0.4.4` and `v0.5.0` and at Hydrograf's `v0.8.0`: Archiwista 0.5.0 and 0.4.4 refuse an `area.path` outside `obszary/` (`invalid_project_file`, `details` `{"pointer": "/area/path", "rule": "area_path"}`), list the project by its directory's name without its area, sets and pins, and never write over it; a project without an area reads, but its exports, its `data/` and its snapshots under `.versions/` are missed and what it writes lands under the old names. Hydrograf 0.8.0 refuses the same `area.path` (`data_error`, reason `project_file_invalid`). Both ignore a manifest member they do not know, and Archiwista keeps it when it writes ([ADR-049](0049-projects-in-archiwista.md) decision 2, H).

Production (`hydroni/projekty`, Archiwista 0.4.4) holds two projects, each a manifest and one area file in `obszary/`.

**Options:**
- The schema:
  - A) `archiwista-project/2` for the new names, which an older reader refuses cleanly (`unsupported_project_schema`). Rejected: the project file stays `archiwista-project/1`.
  - B) The new names within `/1`, a recorded exception to ECO-085 (ECO-101), contained by the consumers reading first, the rollback restoring the files first, and a marker.
- When a project moves:
  - C) At its next write. Rejected: it would rename a person's folders unasked (QGIS projects point into `dane/` and `eksport/`), and the project would become unreadable to an older Archiwista on the same share the moment anyone pins.
  - D) Only by a command that `--check` plans (DEV-19.10).
- What is read:
  - E) Only the names of the marker. Rejected: what an older Archiwista writes into a migrated project would be hidden.
  - F) Both names, the recorded path first; never two versions of one entry merged.
- The marker:
  - G) None. Rejected: a project without folders would give no sign of its names, and a mixed one no sign of which names are its own.
  - H) A number such as `layout: 2`. Rejected: a second version beside the schema's.
  - I) The optional member `layout` with the one value `"en"`, an addition ECO-085 keeps at `/1`.
- An old export's content:
  - J) Rename its category folders. Rejected: its `README.txt` would name folders that no longer exist.
  - K) The export folder moves whole, its content as written.
- The rollback:
  - L) A reverse command. Rejected: code kept for one rollback, a shim Nogat's twelfth principle forbids.
  - M) The backup of the project files restored, or the steps by hand in the [CHANGELOG](../CHANGELOG.md).

**Decision:** B, D, F, I, K and M.

1. **The names.** Within `archiwista-project/1` (`projects/document.py`, the schema unchanged on both sides):

   | 0.5.0's names (`pl`) | 0.5.1's names (`en`) |
   |---|---|
   | `obszary/` | `areas/` |
   | `eksport/`, `eksport/<name>.zip` | `exports/`, `exports/<name>.zip` |
   | `dane/` (the default data folder) | `data/` |
   | `<data folder>/.wersje/` | `<data folder>/.versions/` |
   | `migawka.json` (a snapshot's document) | `snapshot.json` |
   | `area.path` and the calls' area options `obszary/<id>.geojson` | `areas/<id>.geojson` |
   | no `layout` | `layout`: `"en"` |

   `src/archiwista/project_layout.py` holds the two sets (`ENGLISH`, `POLISH`, `FolderNames`) and the layout `Layout` = `"en"` | `"pl"`. The snapshot's document `archiwista-snapshot/1` does not change, nor does a snapshot's ref `snapshot:<project>:<label>:<path>`, which holds neither name, so pins, previews and links stay. Kept: `archiwista-project.json`, `.archiwista-project.lock`, `.incoming/`, `README.txt`, `ATTRIBUTION.txt`, and the names of Archiwista's own data directory. A data folder set in `own_data_dirs` is a person's and keeps the name given.
2. **The marker.** The manifest's optional member `layout`, with the one value `"en"`: the project's folders carry 0.5.1's names. `parse_document` refuses any other value (`invalid_project_file`, pointer `/layout`, rule `layout`); a project without it is in the old names (`pl`). Writers put it right after `schema`. `area.path` may lie below `areas/` or `obszary/` whatever the marker says. The marker does not stop an older reader: the order of release (ECO-101) and the rollback (decision 8) do.
3. **Writing in the project's own names.** A new project (`project-init`, `POST /projects`) is written with `layout: "en"` and its area in `areas/`. Every later write uses the names of the project's layout: an area file and a plan group's copy of it, an export, a snapshot. A project not yet migrated is written in its old names, so it does not become mixed. A new export's category folders are English whatever the layout ([ADR-049](0049-projects-in-archiwista.md) erratum 10): they are content, not layout.
4. **Reading under both names** (F):
   - the area file, and the calls' area files, by the path the manifest records, under `areas/` or `obszary/`; a recorded file that is missing is looked for under the other folder (a migration stopped before the manifest);
   - the exports under `exports/` and `eksport/`, listed together; a name under both is listed once, from the project's own folder; a ZIP is served from the folder it is found in;
   - the snapshots under `.versions/` and `.wersje/` with either document; a label under both is read once, from the project's own folder; a new snapshot's label must be free under both, and „the last snapshot” is looked for under both;
   - the default data folder is the folder of the project's names when it exists, else the other one when that exists, else the project's own (then `missing`); with both present the project's own is used, and `doctor` and `project-migrate --check` report the other;
   - deleting a project ([ADR-049](0049-projects-in-archiwista.md) erratum 2) removes its exports and area files under both names.

   Archiwista never overwrites, merges or deletes an entry because of its name: two versions of one entry, and two data folders, stay apart.
5. **`project-migrate`** (D). `archiwista project-migrate PROJEKT [--check] [--json]` and `POST /api/v1/projects/{project}/migration` with `{"check": bool}` (the answer `ProjectMigration`), as every project command has its route ([ADR-049](0049-projects-in-archiwista.md) decision 16); `project.write` (the project's owner or an administrator), offline, logged as `project.migrate` (`before`/`after` the layout; `details`: each folder's action, the number of snapshot documents, whether `area.path` changed, the number of call options). `src/archiwista/projects/migration.py` plans and runs it, `src/archiwista/services/migration.py` serves both.
   - **Refused, nothing changed,** while the project file cannot be read (`409`, `invalid_project_file`, `unsupported_project_schema`), a job of the project waits or runs, a `snapshot` or an `own_scan` of its data folder too (`409 conflict`, the job in `details.job`), or a snapshot is being made in its data folder (`.incoming/` of either folder of the snapshots holds entries: `409`, `snapshot_running`, `details.path`); for a run also while another writer holds the lock (`409`, `project_locked`). These are `project-delete`'s refusals plus the snapshot.
   - **The plan.** Each folder (`snapshots` in the data folder, the default `data`, `exports`, `areas`) under its two names is `rename` (only the old name is there), `move_entries` (both are: the old folder gives up its entries one by one and is removed once empty; after an interrupted run, or what an older Archiwista wrote into a migrated project), `unchanged` (the new name only, or neither) or `conflict`. The plan also lists the snapshot documents to rename and the manifest's changes: `area.path`, the number of the plan groups' call options naming an area file below `obszary/`, and `layout`. `--check` stops at the plan, a success also when it lists a conflict (`status` `planned`, or `unchanged`).
   - **A conflict** refuses the run with nothing moved: the default data folder under both names, or one entry under both (an area file, an export with its ZIP, a snapshot, a snapshot directory holding both documents). `409 conflict`, reason `migration_conflict`, the first pair in `details.paths` and every pair (at most 100) in `details.conflicts`. Entries merge recursively only down to a snapshot (a directory holding its document); an export is its folder and its ZIP together. A person keeps one of the two and runs the command again.
   - **The run,** under the project's lock, the plan made again there, in this order: the snapshot documents (`migawka.json` → `snapshot.json` in place, bytes unchanged), `.wersje/`, `dane/`, `eksport/`, `obszary/`. Each move is a rename that never replaces its target (`paths.rename_exclusive`: `renameat2` with `RENAME_NOREPLACE`), within one file system, so nothing is copied; a snapshot's `0555` directory gets its owner's write bit for the rename or a move to another parent and its mode back at once. Last the manifest, written atomically as every change, with `area.path` and the calls' options below `areas/` and `layout` after `schema`, keeping its modification time, so each export's `changed_since` holds. An entry that cannot be moved is `500 io_error`; what moved stays moved.
   - **Stopped anywhere,** the project is read by 0.5.1 under both names (decision 4) and named mixed by `doctor`, since the marker comes last; running the command again completes it. A finished project is `unchanged` and nothing is written.
   - **Afterwards** the project's card is indexed again at once and an `own_scan` of its data folder starts (`scan_job`); `project-migrate` follows that scan in the foreground, as `own-scan` does.
6. **`doctor`'s report.** `archiwista doctor` names each project of the configured project directories by its layout, from its marker and its folders: in the old names, which `project-migrate` moves; in the new names, migrated or new, which only Archiwista 0.5.1 or newer and Hydrograf 0.8.1 or newer read; and, as a warning, mixed, with both paths of each folder or document found under the names that are not the project's (an interrupted migration, a folder moved by hand, or what an older Archiwista wrote into a migrated project).
7. **What the interface and the API show.** A project's item and card in REST carry `layout` (`en` or `pl`), so the GUI's texts and the API's descriptions name the project's own folders: the dialogs of a project not yet migrated still say `obszary/` and `eksport/`. The index keeps `projects.layout` and `snapshots.folder`, additions within the index's version 1 ([ADR-059](0059-obserwator-3.2.0.md)): a project indexed before is read again once.
8. **Compatibility and rollback** (M). A project in the old names keeps working unchanged under 0.5.1 until a person migrates it. A project in the new names, migrated or new, cannot be read by Archiwista 0.5.0 or older nor by Hydrograf 0.8.0 or older, and they do not refuse it cleanly (Context). So Hydrograf 0.8.1 reads `areas/` before a project in the new names reaches it, every Archiwista that reads a project folder is 0.5.1 before a project there is migrated, and no older Archiwista runs against a migrated project. Rolling back to 0.5.0 or 0.4.4 first restores the project files from a backup taken before the migration, or undoes the migration by hand with 0.5.1 stopped: rename `areas/`, `exports/`, `data/`, `<data folder>/.versions/` and each `snapshot.json` back to `obszary/`, `eksport/`, `dane/`, `.wersje/` and `migawka.json` (a snapshot's directory is `0555`: give it the owner's write bit for the rename and take it away after), set `area.path` and the calls' area options back to `obszary/<id>.geojson`, and remove the member `layout`; a project made new by 0.5.1 is undone the same way. The [CHANGELOG](../CHANGELOG.md) of 0.5.1 gives these steps.
9. **Left unchanged** (findings outside the renamed folders): the index's fallback project key `projekt` (`index/writer.py` `_PROJECT_KEY_FALLBACK`, the key of a project whose name leaves no ASCII letter or digit) is a Polish word, but changing it changes such keys after an index rebuild, and a key is in addresses and the access entries; and `HEAD /guide` answers `405` (a GET-only route, as `/instrukcja` was before), so a `HEAD` on `/instrukcja` follows its `308` to a `405`. Neither is changed in 0.5.1.

**Consequences:**
- The project layout is English for every new project, and an existing one moves when a person runs `project-migrate`; a project with an area and no export or own data moves `obszary/` → `areas/` and gains `layout`, nothing else.
- 0.5.1 keeps a reader of the old names. It goes in a later minor, once no project in them is known to remain (`doctor` names them).
- Under `/1` no version number warns an older reader: the exception holds only by the order of release and the rollback's order (ECO-101). The release notes and the [CHANGELOG](../CHANGELOG.md) say so.
- The index's project stamp is the file's modification time and size; the migration keeps the time, so another server's index reads a migrated file again because its size changes (the marker adds bytes), and the migrating server indexes it at once.
- A QGIS project or a script that points into `dane/`, `eksport/` or `obszary/` must be pointed at the new names after a migration; to keep `dane/` a person first sets it in `own_data_dirs`.
- The tests cover the migration (plan, run, interruption after each step, conflicts, `own_data_dirs`, refusals) and reading and writing in both layouts.

# ADR-071: A stable `id` in the project file, which permissions and history go by

**Date:** 2026-12-24
**Status:** accepted; amends [ADR-049](0049-projects-in-archiwista.md) decisions 1, 5 and 14 and [ADR-029](../DECISIONS.md#adr-029-store-write-role-and-project-sharing)

**Context:** A project's access entry and its log entries went by its directory after `realpath`. When a person moved or renamed the directory, the project lost its owner, its sharing and its history: a private project followed the default visibility at its new place, and a new project in the old place took over the entry of the former one. Projects written before have no identifier, their files lie in people's folders, on shares and in copies, and several processes may read one of them at the same moment.

**Options:**
- A) An optional member `id` in `archiwista-project.json`, given to an existing project at its first load (chosen).
- B) An identifier in the state database, matched to a directory by its content (name, creation time, area). Rejected: two projects may agree in all of these, and a copy restored on another computer has no state database.
- C) A person's command that gives the identifier, as `project-migrate` moves the folders. Rejected: until every owner runs it, permissions would depend on where a folder lies, and nobody runs a command for a problem that shows only after a move.
- D) `archiwista-project/2`. Rejected: an older Archiwista and Hydrograf refuse a newer schema, while they ignore and keep a member they do not know (ADR-049).

**Decision:** A.

1. **The member.** `id` is a random UUID in lower-case hexadecimal digits, second in the file after `schema`; any other value is `invalid_project_file`, rule `project_id`. The schema stays `archiwista-project/1`. A new project is written with it.
2. **The first load.** A scan, or a change of the project, that reads a file without `id` writes one. This is the one write in a project directory that no person commanded, and it is bounded:
   - it holds the project's lock and reads the file again under it, so of several processes one writes and the others take the `id` it wrote; a file that has an `id` is never written;
   - the file as it was is kept first, once, as `.archiwista-project.before-id.json` beside it: putting it back, or removing the member, undoes the write;
   - the file is replaced whole (`os.replace`), every other member and the modification time as they were, so no export is „zmienione po eksporcie”;
   - an invalid file, one of a newer format and a project file that is a symbolic link are not written.
3. **A file that cannot be written** (a read-only folder, another writer's lock) leaves the project as before, known by its directory. The next scan tries again.
4. **The state database** has schema 2: `project_ids` keeps each `id`, the directory it was last loaded from and the directory that was its key before. In one transaction the access entry takes the `id` as its key. The log is append-only, so its older entries keep the directory they name, and the project's activity reads both; a directory gives its history to one project only. Before the schema changes, the database is copied to `state-schema-1.sqlite` beside it (`0600`; a later copy, of another state, has its UTC time in its name): an older Archiwista opens that copy. The index keeps the directory in `projects.access_key`, the only key an older version reads, and the `id` in a column of its own, so after a way back the access entries of the copy apply to the index as it is. The copy does not know a project created, moved or shared since: it follows the default visibility there, which USAGE says to check before people come back.
5. **Order.** The file, then the state database, then the index. Whatever process stops in between, the directory still names the access entry, so a private project is private at every moment, and the next load finishes.
6. **A move.** The project found at another place keeps its `id`, its access and its history, and its key (`/projects/<key>`) when the scan finds the old directory gone. A folder of own data set for a project elsewhere than its default stays a setting of the directory and is set again after a move.
7. **A copied folder** holds the `id` of its original: the two share their access and history. `archiwista doctor` names them. Removing the member `id` from the copy's file makes it a project of its own at the next scan. Deleting one of the two keeps the access of the other.
8. **The log's `target`** of `project.*` is the `id`. An entry of the API, the export and the view carries `target_path`, the project's directory, too, and the filter `target` takes either. Deleting a project frees its directory for another one; its entries then show the place its `project.delete` names.
9. **A copy put back.** The state export (`archiwista-state/1`) carries `project_ids`, optional. With a database or an export from before this decision the access entries go by directories again; the next start of the server or the next scan gives them to the projects' `id` as at the first load.

**Consequences:** `projects/document.py`, `projects/files.py` (`give_project_id`), `state/schema.py`, `state/store.py` (`adopt_project`), `index/projects.py` (`learn_projects`), the columns `stable_id` and `stable_id_at` of the index's `projects`, `doctor.project_id_checks`. Whoever can write a project's file can give it another project's `id`, and so that project's access; it opens nothing of the other project, whose files they do not reach by it.

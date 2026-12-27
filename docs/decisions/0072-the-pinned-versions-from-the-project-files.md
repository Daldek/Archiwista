# ADR-072: The pinned versions are listed from the project files, whole or not at all

**Date:** 2026-12-24
**Status:** accepted; applies [ADR-049](0049-projects-in-archiwista.md)

**Context:** A copy of a store on another computer holds the current versions and the pinned ones, and a push that keeps the copy small deletes the rest there. A producer lists its current versions (`obserwator store versions`); only Archiwista knows what the projects pin. A version left out of the list by mistake is deleted from the copy, and a project that pins it no longer opens there.

**Options:**
- A) A command that reads the project files at that moment and refuses to answer when one cannot be read (chosen).
- B) The pins of the index. Rejected: the index holds a project as the last scan read it, up to a day late, and an invalid file's pins are not in it.
- C) The list with a warning about the projects left out. Rejected: a script reads the list and its exit code, not the warning.
- D) A route of the API. Rejected for now: an account sees only its projects, so its list would be short without a sign of it. The command runs as the owner of the installation.

**Decision:** A.

1. `archiwista pinned-versions [--json]` lists each version any set of any project pins, open or closed, once, with the projects that pin it, ordered by store, producer, dataset and path. The JSON is `{projects, items}`; `projects` counts the projects read.
2. `version` is the version's directory relative to the producer's root and `file` its file, as in Obserwator's list, so the two join without conversion; `root` is that directory on this computer. `dataset` comes from the index and is `null` for a version it does not hold.
3. A version of a store that is not configured here is listed with `store` and `root` `null`.
4. A project directory that is missing or cannot be listed, a project file that is invalid, of a newer format or a link out of its directory refuses the whole list: `data_error`, reason `projects_unreadable`, exit code 7, every such place in `details.places`.
5. Nothing is written in a project, a store or the state database: a project without `id` ([ADR-071](0071-a-stable-id-of-a-project.md)) is not given one here.

**Consequences:** `commands/pinned_versions.py`, `services/pinned_versions.py`, `index.projects.read_every_project`, `IndexQueries.version_datasets`. An installation without project directories answers `0` projects and no version: a script that deletes by the list checks `projects` first.

**Erratum 1 (2026-12-25, release 0.14.0):** settings without a project directory refuse the list too: `data_error`, reason `no_project_dirs`, exit code 7. They answered `0` projects and no version with exit code 0, which a script reads as "nothing is pinned". Project directories that hold no project still answer `0`. The JSON has `listed_at`, the time before the first project file was read (UTC, whole seconds), so a producer that removes versions by the list can refuse an old one.

# ADR-076: A renamed dataset key is read from the files again; the old one still finds its data

**Date:** 2026-12-24
**Status:** accepted; applies Nogat DAT-1, DAT-2 and DAT-5.2 to the index, extends [ADR-059](0059-obserwator-3.2.0.md) (additions within version 1)

**Context:** Nogat's data model renames the scope of a provider's dataset keys (`xx.cmems.latest` becomes `eu.cmems.latest`), gives a provider an id where Kartograf's sidecars have its name (`GUGiK`, `GUGIK`) and asks a height to name its system. The producers' files keep what they were written with. An incremental pass does not read a settled version again, so the index would hold the old keys until a person asks for a full pass, and one dataset would have two names. Links, project files and schedules keep the old key for longer than that.

**Options:**
- A) A new `SCHEMA_VERSION`, so that the index is rebuilt. Rejected: the jobs and their history, the reports of availability and the observed states of own files are in it too, and are in no producer's file.
- B) An `UPDATE` of the keys in place alone. Rejected: the key is also in the producer's names of its slots and in the metadata, whose form only the producer knows, and the columns that are new have no value to take.
- C) One full pass where what was read is out of date (chosen).

**Decision:** C.

1. `producer_readings` holds, for each producer in a store, the number of the reading (`scanner.READING`) its files were last read whole with. An incremental pass over a whole store with an older number, or none, is a full one, once. The number is raised when Archiwista takes more from the files, or names it otherwise.
2. The same follows when the index holds a segment whose key the producer has renamed since: `DatasetKeyAdapter.current_key` of the adapter says so. The segment takes the new key first, with everything that hangs on it. For Obserwator that is the provider's prefix in its own registry: the key keeps its provider and its name, only the scope changes (DAT-2.2). It works in both directions, so an index made with a newer Obserwator is read by an older one too.
3. A filter by a key the index does not hold finds the one of the same provider and name. Stored calls get the present key when they run (`current_call`); the project file and the schedule stay as they were written.
4. A provider in the index is its id, the second part of a dataset's key in upper case.
5. A station's `gauge_zero_vertical_crs` and `vertical_crs` are the systems of its two heights, as keys of Nogat's vocabulary. The former name of the field (`gauge_zero_datum`) and of a system (`N60`) are read; a name the vocabulary does not have is kept as it is. A catalog that names no system has `null`: Archiwista does not guess it.

**Consequences:**
- The first scan of each store after the update takes as long as a full one. Nothing is computed or written in a store.
- A dataset whose provider or name changes, and not only its scope, needs the producer's own alias; none is planned.

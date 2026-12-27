# ADR-077: A version of several files: one entry, each file by its name

**Date:** 2026-12-25
**Status:** accepted; extends [ADR-047](0047-team-shared-work.md) (decision 5, file download)

**Context:** Kartograf keeps the catchments of CAMELS-CZ as ČHMÚ publishes them, a Shapefile: five files in one version, of
which only the `.shp` has a sidecar, and `extra.companions` of that sidecar names the others (Kartograf ADR-076). Until now a
version was one file. The export and the preview worked already, since they look beside the file; „Pobierz plik” gave a `.shp`
that no program opens alone.

**Options:**
- A) Each file an entry of the index. Four of them have no metadata and mean nothing alone. Rejected.
- B) The download packs the version into a ZIP. Its bytes would not be the ones the sidecar vouches for, and a range of it could
  not be asked. Rejected.
- C) The card lists the files and each is downloaded by its name, as those of an own set (chosen).

**Decision:** C.

1. The version card has `members`: the names of the version's files, the main one first; one name for nearly every version.
2. `GET /stores/{store}/versions/{version}/file?member=<name>` gives one of them. A name the sidecar does not list is `404`, also
   when such a file lies there. Without `member` it is the main file, as before.
3. „Metadane” of the file card has „Pliki zestawu”, the block of the own-data card, for a version of more than one file.
4. The names come from the indexed sidecar, so the index does not change.

**Consequences:**
- The size on the card is that of the main file.
- A store with such versions needs a Kartograf that knows them: an older one reports each companion as `missing_sidecar`. So
  Archiwista is deployed with it before CAMELS-CZ is downloaded into a store it reads (Nogat ECO-085).

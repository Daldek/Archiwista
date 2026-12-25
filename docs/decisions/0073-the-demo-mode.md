# ADR-073: The demo mode shows one closed set through a closed list

**Date:** 2026-12-24
**Status:** accepted; applies [ADR-029](../DECISIONS.md#adr-029-store-write-role-and-project-sharing) and [ADR-046](0046-team-sign-in-sessions-and-tls.md), amends [ADR-047](0047-team-shared-work.md) (no action log in this mode)

**Context:** Every view of Archiwista needs a session, and a session sees the paths of the stores, the accounts and every project shared with it. A public demonstration needs the opposite: no sign-in, one set of data, and nothing about the installation it was copied from. The project file of a published set also holds its description, the names of the accounts that pinned and closed, the commands with their paths and the project's other sets.

**Options:**
- A) The normal application with a visitor's session, the routes and fields a visitor must not have taken out one by one. Rejected: a route or a field added later is public until someone remembers it.
- B) A page and an API of their own for the demo. Rejected: it demonstrates another program, and both would have to be kept.
- C) The normal routes and page behind a closed list, over an index that holds only the set (chosen).

**Decision:** C.

1. The table `[demo]` of `config.toml` (`enabled`, `project`, `set`) turns the mode on. The server reads it when it starts; the API neither shows nor changes it. Where the server may listen is as in the normal mode: `127.0.0.1`, or an address of `[team]` with its `origin`, TLS or trusted proxies. No administrator is asked for, and no token is issued.
2. **The index.** At the start `index/demo.py` copies the versions the closed set pins, with their slots, segments, stores and outlines, the project's name and area and the set itself into an index of its own, column by column from lists of names. An open set, an unknown one and one with no version in a store refuse to start. A slot's current version is the one the set pins.
3. **The list.** `demo/shown.py` names each route the demo answers, the query parameters it takes and the fields it shows. The application is built from that list; a gate before it refuses any other path and every method but `GET` and `HEAD`. A field that is not listed is answered empty (`null`, `[]`), so the page finds the shape it knows. A test walks every route of the normal application and fails for one that neither the list nor the test's list of refused routes names.
4. **Errors** carry the registry's code and a text of the demo's own: a text of the normal mode may name a path.
5. **Nothing runs:** no job, scan, schedule or alert, and the answers rescan nothing. Images come from the preview cache; one render process makes a missing one, at most 600 in 10 minutes for all visitors together (`rate_limited` past that). A map preview that needs a local COG is there only when it was built before (`archiwista preview REF --build`).
6. **Nothing is kept about a visitor:** no cookie and no entry of the action log. The server's access log is as in the normal mode, without client addresses.
7. The page is the normal one with the views „Mapa”, „Katalog” and „Zestaw” and the file card, without the controls of what the demo refuses.
8. The API's documents (`/api/v1/server`, the OpenAPI document, `/api/v1/docs/`) are not served: the demo offers no API (a deviation from Nogat AGI-6.7 in this mode).

**Consequences:** The normal mode keeps its routes and answers. A later route or field is absent from the demo until it is listed. Stations are not shown: a set that pins Obserwator's files shows them as files. The set is read at the start, so a changed copy needs `archiwista reindex` and a restart.

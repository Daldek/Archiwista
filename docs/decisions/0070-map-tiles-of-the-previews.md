# ADR-070: The map tiles of the previews are the page's own routes

**Date:** 2026-12-24
**Status:** accepted (decided 2026-12-23); applies [ADR-069](0069-the-gui-components-and-the-pages-own-routes.md) decision 3 to the tiles and deviates from Nogat AGI-6.1 and AGI-6.9

**Context:** Archiwista draws previews on its map from four routes of tiles: a store version's, an own file's, a snapshot's and a local layer's. They stood under `/api/v1/`. Nogat's standard 1.12 keeps map tiles out of `/api/v1` and asks a server to serve them as OGC API – Tiles under `/ogcapi/` (AGI-6.1, AGI-6.9), which a GIS program can add as a layer.

**Options:**
- A) The page's own routes under `/api/` (chosen).
- B) OGC API – Tiles under `/ogcapi/`. Rejected: the tiles are previews behind the sign-in. A GIS program cannot open them: each request carries the session's cookie and its CSRF header, and an own file is visible only to those who see its project. A tile set would have to be described for every version of every store and change with each scan, for one client, the page, which reads its address from the preview's description. A public map service of the store is not in Archiwista's scope.
- C) Leave them in `/api/v1/`. Rejected: the API is what a front passes whole to the server and what its OpenAPI document describes.

**Decision:** A.

1. The routes keep their paths below another prefix: `/api/stores/{store}/versions/{version}/tiles/{z}/{x}/{y}.png`, `/api/projects/{project}/files/{file_id}/tiles/…`, `/api/projects/{project}/files/{file_id}/snapshots/{label}/tiles/…` and `/api/local-layers/tiles/…`. Their parameters, answers, caching, limits and visibility are unchanged; the session and the CSRF header guard them as every `/api` request.
2. The addresses under `/api/v1/` answer `404`, with no alias: a client takes a tile's address from `tiles_url` of the answer that describes the preview, and that names the new one.
3. The tiles are not in the OpenAPI document. The thumbnail, the features and the members of a preview stay in the API.
4. The deviation stands in `CLAUDE.md` (DEV-1.2). A public map service, should one be wanted, is a decision of its own, under `/ogcapi/`.

**Consequences:** `tile_router` of `api/previews.py`, `api/layers.py` and `api/owndata.py`, included under `PAGE_PREFIX` in `app.py`; `previews/service.py` `tiles_url`, `services/layers.py`. A program that wrote a tile's address itself takes it from `tiles_url`.

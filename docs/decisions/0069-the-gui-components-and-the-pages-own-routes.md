# ADR-069: The GUI components are Archiwista's own code, and the page's own routes lie outside the API

**Date:** 2026-12-24
**Status:** accepted (Nogat standard 1.12: DEV-15.6, DEV-15.22, ECO-120); supersedes [ADR-054](0054-nogat-gui-kit.md) decision 1 (the kit copied whole) and amends its erratum 3 (the address of the reports) and [ADR-068](0068-nogat-visual-identity.md) decision 1 (where the copies are recorded)

**Context:** Nogat's GUI kit ends: from its version 2.0.0 it holds the API page alone, and a copy of its GUI components made before belongs to the project that has it (DEV-15.6). Archiwista keeps its GUI, so `src/archiwista/web/nogat/` holds components that nobody else maintains for it any more. The same version of the standard keeps `/api/v1/` for the API alone and puts a page's own routes under `/api/`, its administrators' under `/api/admin/` (DEV-15.22). „Zgłoś uwagę” and „Zgłoszenia” stood at `/api/v1/feedback` and `/api/v1/admin/feedback`.

**Options:**
- The components: A) keep them where they are and edit them there (chosen); B) keep them as an unedited copy of kit 1.6.0. Rejected: a fault found in them could not be mended anywhere. C) Move them to `web/src/`. Rejected: nothing changes for anyone, and every import and stylesheet link moves.
- The former addresses of the reports: D) `404` (chosen); E) a redirect or an alias. Rejected: only Archiwista's own page used them, it moves with them, and a route in `/api/v1` that is no part of the API is what the rule ends.

**Decision:** A and D.

1. **The components** in `web/nogat/` (`nogat-*.js`, `nogat-*.css`, `nogat-basemaps.json`) are Archiwista's own code: a change is made there, with its tests. The manifest `nogat-kit.json` and the record `nogat.json` are gone, and so is `nogat-command-form.js` with its stylesheet, which no page loads. The element names and the folder stay. The numbers DEV-15.4 to DEV-15.19 in the code and in older decisions are those of the standard up to 1.11.
2. **What is still a copy of Nogat**: the schemas and the error registry, the reference modules, the API page in `api/nogat/`, and in `web/nogat/` the tokens (with the leading comment that names their commit, DEV-15.3), the marks and the social image. Nogat's `sync` writes them and lists each with its source and SHA-256 in `schemas/nogat/README.md`; `tests/unit/test_vendor_integrity.py` checks every file against that list.
3. **The page's own routes**: `POST /api/feedback`, `GET /api/admin/feedback`, `PATCH` and `DELETE /api/admin/feedback/{id}`. They are not in the OpenAPI document. The session, the CSRF header, the roles, the limits, the problems and their languages are those of every `/api` request, and an answer under `/api/admin/` is never stored. The former addresses answer `404 not_found`.

**Consequences:** `api/__init__.py` (`PAGE_PREFIX`), `api/feedback.py`, `api/language.py`, `security.py` (`ADMIN_PATH`), `app.py`; `web/src/api.js` (`PAGE_PREFIX`: the session's header goes to addresses under `/api/`), `views/feedback.js`; `tests/contract/test_tuga_suite.py` runs the conformance suite of Tuga, the shared layer of the ecosystem's servers, against the cases that hold for a server with sessions. A deployment that protects administrators' addresses in front of Archiwista protects `/api/admin/*`.

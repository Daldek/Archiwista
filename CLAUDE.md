# Archiwista: instructions for agents developing the project

Archiwista is a web application for browsing the spatial-data stores that Kartograf writes
and the IMGW-PIB and ČHMÚ archives that Obserwator writes, downloading into them through the
producers' API (on a person's command or by its download schedule, A-ADR-065) and keeping
projects in its own file (A-ADR-049), for one person on
`localhost` or a team on a local network (`[team]` of `config.toml`). Profile `app`
(DEV-1.1; `ecosystem.yaml` is authoritative). Introduction: [README.md](README.md);
specification: [docs/SPEC.md](docs/SPEC.md); the Nogat standard 1.9 (tag `std-1.9`):
[standards/](https://github.com/Daldek/Nogat/tree/std-1.9/standards).

## Critical rules

- Work on a topic branch `<type>/<topic>` from `develop`; Conventional Commits in
  English (DEV-4.1); author `Daldek <git@debever.pl>` set per repository (DEV-4.2);
  no AI attribution in messages (DEV-4.3). Without the author's approval in the
  session never merge, tag, publish or rewrite shared history (DEV-3.3); pushing the
  topic branch is allowed.
- Run `scripts/gate.sh` before every commit and do not commit while it fails (DEV-7.6).
- Order of work: specification, then plan, then implementation. A change of a public
  interface or across modules starts with a plan (DEV-17.4) that the author approves
  (`Approved:` line); plans are kept outside the repository (ECO-116). Decisions with
  alternatives are ADRs (DEV-17.2).
- Kartograf and Obserwator are dependencies, public API only (`kartograf.__all__`,
  `obserwator.__all__`). Archiwista has no downloading or processing of its own; a
  missing function is a requirement for the producer (SPEC section 12), reported as a
  GitHub issue labelled `request` in the producer's repository (DEV-17.5), never a
  workaround here. Only a producer's adapter (`src/archiwista/adapter/kartograf/`,
  `src/archiwista/adapter/obserwator/`) imports its package, and the Obserwator adapter never
  imports `pyarrow` (contract tests check it).
- The producer's store is read-only for Archiwista: writes only through the producer's
  API. Archiwista writes no SQLite file over a network share and none in the store: the
  index, the job logs and the preview cache lie on a local disk in `<state_dir>/archiwista`
  and `<cache_dir>/archiwista`; `state.sqlite`, which cannot be rebuilt, lies in
  `<data_dir>/archiwista`, copied daily into `<data_dir>/backup/archiwista`, and
  `archiwista serve` refuses to start when it lies on an SMB share (A-ADR-067). The one exception
  is user data written on the user's command in the project folder (the project file
  `archiwista-project.json` with its area files in `areas/` and the exports
  `exports/<name>/` with their ZIPs, A-ADR-049; own-data snapshots in
  `<data folder>/.versions/`, A-ADR-027): open formats, readable without Archiwista.
  Without a command only one write happens there: a project file without the stable `id`,
  which permissions and history go by, gets one when it is first loaded, with a copy of
  the file kept (A-ADR-071).
  A project written by 0.5.0 or older keeps `obszary/`, `eksport/`, `dane/`, `.wersje/`
  and `migawka.json`: Archiwista reads both names, writes a project in its own (the
  manifest's `layout: "en"` marks the English ones) and moves it only by
  `archiwista project migrate` (A-ADR-062, `src/archiwista/project_layout.py`).
- Overriding product principle: layout, interface and API are simple, clear and
  convenient for people.
- Data downloaded while working goes outside the repository and outside `/tmp`, into
  an explicit directory; documents write data paths as `<data-dir>`.
- Python only from `.venv`, through `uv` (DEV-6.2). `uv.lock` is committed; install
  with `uv sync --locked --all-extras` (DEV-6.3; the extra `obserwator` is the Obserwator
  source). Kartograf and Obserwator are pinned by tag in `pyproject.toml` (`v0.15.3`,
  `v3.13.1`); while a producer's release is pending, by its commit (REL-5.3, REL-5.6).
- Code, identifiers, comments, docstrings, logs, commit messages, ADRs, plans and
  documents are English (DEV-2.1). Every text for a person has an English and a Polish
  variant in the catalog `src/archiwista/messages/` (one module per area, key
  `<area>.<name>`, rendered with `message`; `tests/unit/test_messages.py` checks every
  call and that no other module holds such a text) and in `src/archiwista/web/src/labels/`
  (DEV-2.3). Documents quote Polish interface labels as they appear.
- A change that users see ships with its `docs/CHANGELOG.md` entry in the same commit
  (DOC-7.2); the progress note is updated before the last commit of a session
  (DEV-17.3).

## Environment and commands

```bash
uv sync --locked --all-extras          # environment in .venv (DEV-6.2, DEV-6.3)
uv run playwright install chromium firefox  # once, for the interface tests
uv run python -m scripts.guide_images  # refresh guide and USAGE WebPs; needs Chromium, ImageMagick and OpenFreeMap access
scripts/gate.sh                        # ruff format, ruff check, mypy, pytest + coverage, commits
uv run pytest tests/unit -q           # a part of the tests (coverage is measured by the gate)
uv run archiwista doctor               # checks the installation
uv run archiwista serve                # the server (on a terminal prints a one-time address)
# the interface snapshot (Nogat AGI-4.5) after changing the CLI, the API, the routes,
# the error registry or the calls Archiwista stores:
uv run scripts/generate_interface.py   # --check: fail when interface/ is stale
```

Python 3.12 or newer. The default run and the gate leave out the markers `live` (real
network services and stores), `perf` (the synthetic store of 50,000 slots) and `smb`
(a real SMB share); each needs its own setup (`.env.example`). `db` and `slow` are
registered (DEV-10.1) and not used yet. Coverage floor 80% (`fail_under` of
`[tool.coverage.report]`; the gate passes `--cov`). Run tests with `TMPDIR` on a local disk
(not a share, which breaks SQLite and hard links). The full gate takes about 75 to 90
minutes (Chromium; Firefox too).

## Code map

```
src/archiwista/
├── app.py cli.py server.py config.py shared_settings.py default_store.py doctor.py   # application, CLI entry, server, settings, nogat.toml and its default store
├── command_line.py old_names.py   # the CLI read by Nogat's convention (AGI §3, A-ADR-075); the one table of old names and REMOVED_IN
├── local_state.py  # the move of 0.8's local state to state_dir and cache_dir, SQLite on a share (A-ADR-067)
├── logs.py nogat_logging.py   # logs of the CLI and the server (Nogat's module, byte for byte, A-ADR-057)
├── basemaps.py     # Nogat's catalogue of base maps, origins, the old [[basemaps]] translated (A-ADR-061)
├── api/            # HTTP routes /api/v1 and the page's own under /api, models, problems (errors.py), OpenAPI (docs.py)
├── adapter/kartograf/ adapter/obserwator/  # the source plugins: the only importers of kartograf and obserwator
├── sources/        # plugin protocol, registry, shared types (archiwista.sources entry points)
├── index/          # local SQLite index: schema, scanner, writer, queries
├── jobs/           # background jobs: supervisor, worker processes, scan scheduler, download schedule (downloads, alerts, oncalendar)
├── previews/       # render pool, renderers per file kind, content-addressed cache, tiles
├── owndata/        # own project data: scan, reader, snapshots
├── projects/       # the project file archiwista-project/1: document, lock and writes, exports
├── demo/           # the demo mode: the closed list of what anyone may see (A-ADR-073; its index: index/demo.py)
├── services/ auth/ state/   # services shared by API and CLI, permissions, local state database
├── commands/ reader.py admin.py   # CLI commands
├── errors.py messages/   # exceptions, the message catalog (English and Polish texts)
└── web/            # the build-free interface: Preact + htm modules, vendor/ libraries, nogat/ components (own code) and copies of Nogat's tokens and marks
tests/{unit,integration,contract,e2e,perf,fixtures}
```

## Project rules

- **Tests** (DEV §10; the test tree, the markers and their stores: ARCHITECTURE section
  12): names `test_<module>_<function>_<scenario>`; arrange, act, assert; a change in
  `src/archiwista/web/` runs `tests/e2e` too; `perf` and `smb` run with `--no-cov`. Every
  test runs isolated from the producers' settings (`tests/fixtures/isolation.py`): pass
  every producer call a store root, as a file left in the canary tree fails the test; a
  test that needs another value sets it itself, and one that runs a real `archiwista`
  process sets `XDG_STATE_HOME` and `XDG_CACHE_HOME` beside `XDG_DATA_HOME`.
- **Public surface**: Archiwista is an application, not a library. Public are the HTTP
  API `/api/v1` (SPEC 9), the `archiwista` command and the source interface for
  plugins (entry-point group `archiwista.sources`, A-ADR-024; `archiwista.sources`
  `__all__`). Plugins and the layers above import that interface; the adapter imports
  `kartograf.__all__` and never an internal module of a producer (A-ADR-014); tests, scripts
  and the mockup's tools import public names only too, `<producer>.testing` among them
  (Nogat AGI-7.1).
- **Errors** (DEV §11): every error is an `ArchiwistaError` of `errors.py` with a code
  of the Nogat registry, a reason, details and a hint; the API, the CLI and the jobs
  describe it through `error_document.describe`. Producer exceptions are caught only in
  the adapter and become `ProducerError` (package, exception, message): the producer's
  text reaches the person unchanged (PRD N1.3). The plugin registry raises
  `SourceUnavailableError` or `SourceIncompatibleError` with the state of the source.
  Validate at the boundary: a path from outside is resolved and must lie inside a
  configured root (`PathOutsideRootError`, SPEC 10.1).
- **Demo mode** (A-ADR-073): strangers reach it, so a new route is decided in
  `src/archiwista/demo/shown.py` or in `REFUSED` of `tests/unit/test_demo_mode.py`, and a new
  field stays hidden there until it is listed; the page's controls of it ask `inDemo()`.
  The notice it opens with is the deployment's file (A-ADR-074): no text of one here.
- **Before a commit** run `scripts/gate.sh`; the change also updates the documents it
  makes untrue (SPEC, DECISIONS, CHANGELOG). Code, comments and docstrings
  are English (NumPy docstrings, enforced by ruff `D`); texts for people are in the
  catalogs only.

## Documentation map

| For | Read |
|---|---|
| Product requirements, scope and stages | [docs/PRD.md](docs/PRD.md), [docs/SCOPE.md](docs/SCOPE.md) |
| Details, use cases, API, requirements for the producers | [docs/SPEC.md](docs/SPEC.md) (13: scope and acceptance of each version; 12: producers) |
| Code architecture | [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) |
| Decisions | [docs/DECISIONS.md](docs/DECISIONS.md) (A-ADR-001 to 029; from 030 in [docs/decisions/](docs/decisions/)) |
| Views for users; API and CLI for scripts and agents | [docs/USAGE.md](docs/USAGE.md), [docs/AGENT_API.md](docs/AGENT_API.md) |
| Changes for users | [docs/CHANGELOG.md](docs/CHANGELOG.md) |
| Formats on disk (sidecar, `data/`, plan) | Kartograf, not Archiwista: its `docs/ARCHITECTURE.md`; the project file `archiwista-project/1`: [A-ADR-049](docs/decisions/0049-projects-in-archiwista.md) |

## Session workflow

Start (DEV-17.1): read this file and the progress note, run `git status` and
`git log --oneline -10`, confirm the branch, list the open GitHub issues labelled
`request`. The progress note and the plans are kept outside the repository (ECO-116);
the host's local agent configuration says where. Work on a topic branch from `develop`
(DEV-3.1). End: update the progress note (DEV-17.3) and the CHANGELOG (DOC-7.2) before
the last commit. Change only this repository (DEV-17.5).

## Cross-project context

Registry entry:
[ecosystem.yaml](https://github.com/Daldek/Nogat/blob/main/ecosystem.yaml)
(Archiwista). Kartograf is a runtime dependency (library and store read API,
contract KA-1 to KA-8, SPEC 12); Obserwator is an optional producer behind the extra
`archiwista[obserwator]` (`adapter/obserwator/`: its stores, stations and series, and
its commands, A-ADR-050).

## Deviations

- DEV-3.6, DEV-13.6, DEV-13.7, REL-2.1, REL-2.4: no ruleset protects `main`, `develop` or `v*`,
  merges are pushed after the gate, mostly without a pull request, and Dependabot security
  updates and private vulnerability reporting are off; the decision is open.
- DEV-5.2: `tests/e2e` (browser tests, one Chromium per package) and `tests/perf` (measurements
  on explicit stores) stand beside the standard tree.
- DEV-7.7, REL-7.1: CI and support are Linux only until the Windows and macOS port of v1.0.
- DEV-10.1: the gate also leaves out `perf` (a store of 50,000 slots) and `smb` (an SMB share).
- DEV-15.1: about 1,100 JavaScript lines exceed 100 columns, with no formatter (A-ADR-028).
- DEV-15.22: no `/admin/` page; „Zgłoszenia” is the view `<nogat-admin-feedback>` on
  `/api/admin/feedback` behind the session and `feedback.manage`, no `X-Admin-Key`, no
  statistics (A-ADR-069).
- DEV-16.5: the CLA is signed by a comment on the pull request (`docs/CLA.md`).
- DEV-18, DEV-19 (profile `tool`): its own `config.toml`; of `nogat.toml` it reads `data_dir`,
  `cache_dir`, `state_dir`, `lang`, `log_level` and `gui` (`[archiwista]` before `[nogat]`), not
  the `NOGAT_<KEY>` variables apart from `NOGAT_LOG_LEVEL`, with no `config show` (the doctor names each source, A-ADR-053);
  `basemaps`, `basemap_mirrors` and `basemap_extra` only from `config.toml` (A-ADR-061).
- DEV-18.2, DEV-18.7: without `[[stores]]` its store `nogat` comes from the producers' default
  roots and its projects from `<data_dir>/projects`, never written (A-ADR-066).
- DEV-20.5, DEV-20.12, DEV-20.14: the strip declares no `screen-lines`, so the lines of
  CAMELS-PL (LK), Copernicus Marine, SMHI, Syke and FMI stay in its dialog; of Copernicus
  Marine's use only the action log's `file.download` keeps a record.
- REL-2.3, REL-3.1: not on PyPI; the distribution is `archiwista`, and CI builds no wheel.
- AGI-3.2, AGI-3.17, AGI-3.20, AGI-4.1, AGI-4.2: `--json` output and API responses are the
  routes' models, with no `schema` member and no result envelope, so a plan (`--check`) and the
  warning of an old name have no member there: the plan is a model of its own, the warning a line
  on stderr. The error document alone is `archiwista-error/1`.
- AGI-6.2, AGI-6.6: `/api/v1/openapi.json` is behind the session, names an operation by its
  route function and, with no catalog, is compared with none; the whole document is validated
  against OpenAPI 3.1 (`tests/contract/test_openapi_contract.py`).
- AGI-6.1, AGI-6.9: the map tiles of the previews are the page's own routes under `/api/`, behind
  the session, not OGC API – Tiles under `/ogcapi/`: no public map service (A-ADR-070).
- AGI-6.7: the demo mode serves no `/api/v1/server`, as it offers no API (A-ADR-073).
- AGI-6.4, AGI-9.2: texts stored when they happen stay Polish (a store status's `detail`, a job
  notice's `message`, the texts in a job's `result` and `error.details`).
- AGI-6.9: team mode listens on an address of the computer with TLS (A-ADR-046);
  `trusted_proxies` is empty by default; `Location` is an absolute path (`/api/v1/jobs/<id>`);
  no request limit (every route but the sign-in needs a session), and a write of another site
  has the reason `csrf_rejected` (`tests/contract/test_tuga_suite.py` names each case left out).
- AGI-6.10: Archiwista's own jobs: 64-bit ids; `kind`, `params`, the result in the job, no
  `schema`, `tool`, `command`, `/result` or `job_expired`; two running network jobs a person.

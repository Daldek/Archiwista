# Archiwista Architecture

**Version described:** release 0.16.1 (with Kartograf `v0.19.0` and
Obserwator `v3.19.0`) and the changes after it under "Unreleased" of the changelog; the releases
before it, back to 0.2.0 "Podglądy" (Previews), are in the changelog.
History: [`CHANGELOG.md`](CHANGELOG.md), instructions:
[`USAGE.md`](USAGE.md), [`AGENT_API.md`](AGENT_API.md);
standards: [`CLAUDE.md`](../CLAUDE.md) (its deviations) and the Nogat standard 1.9 (tag `std-1.9`).

Every claim about the behaviour of the system describes the **code** in this repository
(`src/`, `tests/`), not a plan or a spec. Requirements and scope are in
[`PRD.md`](PRD.md), [`SCOPE.md`](SCOPE.md) and [`SPEC.md`](SPEC.md), decisions
(A-ADR-0xx) in [`DECISIONS.md`](DECISIONS.md). Where the code departs from the spec,
the document describes the code and says so explicitly. References point to a module and symbol
(to be found with `grep`), never to a line number.

Not to be confused with Kartograf's `docs/ARCHITECTURE.md`: it holds the contract of the store
format (`data/`, sidecar `kartograf-meta/1`), to which the spec refers with the
shorthand "ARCH".

---

## 1. Purpose and boundaries

Archiwista runs locally: FastAPI on `127.0.0.1` (in team mode, the table `[team]`, one
server on a local network; [A-ADR-013](DECISIONS.md#adr-013-team-mode-as-a-single-server-on-the-local-network), [ADR-046](decisions/0046-team-sign-in-sessions-and-tls.md)), a browser
interface, an API and a CLI. The store catalog comes from the producers' public API
(Kartograf, and Obserwator when its extra is installed)
and a rebuildable local SQLite index; own data comes
from separately scanned project folders. `state.sqlite` holds
accounts and permissions that are not rebuildable ([A-ADR-029](DECISIONS.md#adr-029-store-write-role-and-project-sharing)).

**The producer's store is read-only.** Scan, card, preview, footprints,
link confirmation and the project card write nothing to it.
`tests/integration/test_read_only_store.py` and the preview security tests
guard this boundary. The exceptions concerning projects:
`owndata/snapshots.py:make_snapshot` writes, on the command of a person
with `project.write`, a full snapshot of a file in `<data folder>/.versions/`
(`archiwista-snapshot/1` in `snapshot.json`), and on the command of the same
person `services/projects.py` writes the project file
`archiwista-project.json` and its area in `areas/` (`projects/files.py`,
[A-ADR-049](decisions/0049-projects-in-archiwista.md)) and the exports in `exports/<name>/` with their ZIPs
(`projects/exports.py`: copies of the pinned files, never links), or the same under
0.5.0's names (`.wersje/`, `migawka.json`, `obszary/`, `eksport/`) in a project not yet
migrated (`project_layout.py`, [A-ADR-062](decisions/0062-english-project-folders.md)), which `services/migration.py` renames on a
person's `project migrate`; neither
writes a store. The index, preview cache, areas and jobs
remain strictly local.

**Producers through the public API, in adapters.** Knowledge of the store
layout belongs to the producer ([A-ADR-014](DECISIONS.md#adr-014-knowledge-of-the-store-format-only-in-kartograf)). Archiwista does not walk the `data/` tree
itself, but calls the names from `kartograf.__all__` — `list_segments`,
`list_partitions`, `iter_store`, `read_sidecar`, `describe_segment`,
`file_footprint` (with its cache's `UnitExtent`), `link_target`, `pinned_transform`, `command_for_file`,
`countries_for_bbox`, `find_sheet_outlines`, `store_root`, `store_state` and, for its
commands, `list_commands`, `command_schema`, `parse_command`, `validate_command`,
`format_command`, `check_availability`, `check_command`, `run_command` and
`error_report` — and only in `src/archiwista/adapter/kartograf/`
(section 2.2). The rest of the application knows only the source interface
`src/archiwista/sources/`. A missing Kartograf function is a requirement on
Kartograf ([SPEC 12](SPEC.md#12-requirements-for-kartograf-and-obserwator)), not a workaround in Archiwista. The adapter reads Kartograf
`>=0.19.0,<0.20` with KA-1..KA-6 and, from Kartograf 0.11.0, its `UnitExtent` (`SUPPORTED_VERSIONS`; releases 0.16.0 and 0.16.1 pin the tag `v0.19.0`; release 0.15.0 reads `>=0.18.0,<0.19` pinning `v0.18.0`; release 0.14.0 reads `>=0.17.0,<0.18` pinning `v0.17.0`; releases 0.12.0 and 0.13.0 read `>=0.16.0,<0.17` pinning `v0.16.0` and `v0.16.3`; releases 0.11.0 and 0.11.1 read `>=0.15.0,<0.16` pinning `v0.15.0` and `v0.15.3`; release 0.10.0 reads `>=0.14.0,<0.15` pinning `v0.14.0`; release 0.9.0 reads `>=0.13.0,<0.14` pinning `v0.13.0`; releases 0.7.2 to 0.8.3 read `>=0.12.0,<0.13` pinning `v0.12.0`, [A-ADR-024](DECISIONS.md#adr-024-data-sources-as-plugins-kartograf-required-imgwtools-optional) erratum 11; releases 0.7.0 and 0.7.1 read `>=0.11.0,<0.12` pinning `v0.11.0`, [A-ADR-064](decisions/0064-map-extent-and-unit-outlines.md); releases 0.5.0 to 0.6.0 read `>=0.10.0,<0.11`, 0.5.0 pinning `v0.10.0`, 0.5.1 and 0.6.0 `v0.10.1`; while a
commit is pinned the range starts at the development version, REL-5.6; releases 0.4.1 to 0.4.4 read `>=0.9.0,<0.10`, release 0.4.0 `>=0.8.0,<0.9`), and the Obserwator adapter Obserwator `>=3.19.0,<4` (releases 0.16.0 and 0.16.1 pin the tag `v3.19.0`; release 0.15.0 reads `>=3.16.0,<4` pinning `v3.16.0`; release 0.14.0 reads `>=3.15.0,<4` pinning `v3.15.0`; releases 0.12.0 and 0.13.0 read `>=3.14.0,<4` pinning `v3.14.0`; releases 0.11.0 and 0.11.1 read `>=3.13.0,<4` pinning `v3.13.0` and `v3.13.1`; release 0.10.0 reads `>=3.12.0,<4` pinning `v3.12.0`; release 0.9.0 reads `>=3.11.1,<4` pinning `v3.11.1`; release 0.8.3 pins `v3.10.1`, 0.8.0 to 0.8.2 `v3.10.0`, A-ADR-024 erratum 13, 0.7.3 `v3.9.8`, 0.7.2 `v3.9.7`, 0.7.1 `v3.9.0`, all reading `>=3.9.0,<4`; 0.7.0 `v3.7.0`, 0.5.1 and 0.6.0 `v3.5.1`, all reading `>=3.2.0,<4`).

**Release boundaries:** Archiwista does not download data itself: a download is the
producer's command run by its adapter in a `download` job (v0.3, [ADR-037](decisions/0037-the-run-of-a-command.md)), started by a person
or by an entry of the download schedule ([A-ADR-065](decisions/0065-download-schedule.md), section 3); it does not
write or delete store files itself and does not delete snapshots. `JOB_KINDS` are `scan`,
`footprints`, `link_check`, `preview`, `own_scan`, `snapshot`, `availability` (v0.3:
what the source has for an area, [ADR-035](decisions/0035-availability-at-the-source.md)), `check` (v0.3: what a run of a
producer's command would do in a store, [ADR-036](decisions/0036-the-plan-of-a-run.md)), `download` (ADR-037), `preview_warm`
([ADR-041](decisions/0041-preview-warm-up.md)) and the jobs over a project's groups `project_verify`, `project_check`,
`project_repin`, `project_restore` and `project_export` ([A-ADR-049](decisions/0049-projects-in-archiwista.md) decision 11 and erratum 14). The network jobs
(`JobRule.network` in `JOB_RULES`: `footprints`, `availability`, `check`, `download`,
`project_check`, `project_repin`, `project_restore`) are refused while offline mode is
on. Data without a footprint
stays in the catalog with a reason, and the interface does not load libraries from a CDN.

---

## 2. Module map

### 2.1 Modules

The tables list the main modules of the `src/archiwista/` package and their symbols;
they are no longer an exhaustive list of helper files. The methods of `IndexWriter`,
`IndexQueries` and `JobSupervisor` are described in sections 4–5.

**Entry points: CLI, server, application**

| Module | Role | Key symbols |
|---|---|---|
| `cli.py` | the `archiwista` command (`[project.scripts]`); `umask 077` on POSIX; the person's language from `--lang` (read before the parser is built, as its help is rendered in it), else `lang` of `nogat.toml`; a usage error's document in English; before every subcommand but `doctor`, the move of 0.8's local state out of the data folder (`local_state.move`); dispatches subcommands | `main` |
| `local_state.py` | the local state under `state_dir` and the caches under `cache_dir` ([A-ADR-067](decisions/0067-local-state-under-state-dir.md)): `move` carries `index.sqlite`, `jobs/`, `work/`, `previews/` and `cache/` out of the data folder under `move.lock` (a rename, or across file systems a checked copy through SQLite's backup; refusals `local_state_in_use`, `no_space`), `pending` names what still waits there, `share_problems` the folders of SQLite files on a `cifs` or `smb3` mount without `posix` | `move`, `pending`, `share_problems`, `former_paths`, `ShareProblem` |
| `server.py` | `archiwista serve` (first the refusal of SQLite files on an SMB share, `local_state.share_problems`, `sqlite_on_share`, [A-ADR-067](decisions/0067-local-state-under-state-dir.md); where it may listen, `team_refusal`: `127.0.0.1` in local mode, team mode with TLS or trusted proxies; team mode only with an administrator who can sign in, `admin_refusal`; socket, startup token in local mode, the address printed on a terminal only, Uvicorn with the TLS files of team mode and no logging of its own, Nogat's logs with `AccessLog` outside the application, the settings in effect from `default_store.open_settings` ([A-ADR-066](decisions/0066-default-store-and-projects-from-nogat-toml.md)), job supervisor, the scans' `ScanScheduler`, the `DownloadScheduler` of the schedule and the `ScheduleAlerts` of its runs, [A-ADR-065](decisions/0065-download-schedule.md)) and `archiwista token create` (for the local owner, or with `--user` for an enabled account, which team mode requires; `token.issue` and `token.revoke_all` in the action log) | `serve_main`, `token_main`, `team_refusal`, `admin_refusal`, `Refusal`, `AppServer`, `LaunchFile`, `bind_address`, `open_in_browser`, `ACCESS_QUIET`, `LIMIT_CONCURRENCY` |
| `logs.py`, `nogat_logging.py` | the command line's log on stderr (`--verbose`, `--quiet`, `ARCHIWISTA_LOG_LEVEL`, `NOGAT_LOG_LEVEL`, `log_level` of `nogat.toml`) and the server's logs (Nogat DEV-12.4 to DEV-12.9, [A-ADR-057](decisions/0057-nogat-server-logs.md)): `nogat_logging.py` is Nogat's reference module copied byte for byte (`ServerLog`, `AccessLog`); `server_logging` sets the package's handler aside while the server serves, `log_to_server` gives a job or render process its app records | `configure_logging`, `server_log`, `server_logging`, `log_to_server` |
| `app.py` | FastAPI application factory: shared objects in `app.state` (the `Transport` built once from the settings), routers under `/api/v1`, the page's own under `/api`, the OpenAPI document and the kit's API page `/api/v1/docs/`, interface files, `SecurityMiddleware` | `create_app`, `WEB_DIR` |
| `demo/`, `index/demo.py` | the demo mode ([A-ADR-073](decisions/0073-the-demo-mode.md)): `build_demo_index` copies one closed set into an index of its own, column by column; `demo/shown.py` is the closed list of routes, query parameters and fields; `demo/notice.py` reads the deployment's notice into blocks of plain strings ([A-ADR-074](decisions/0074-the-notice-of-the-demo.md)); `demo/app.py` gives the application the listed routes only, stands `DemoGate` in the place of `SecurityMiddleware` and answers errors in its own words | `SHOWN`, `answers`, `shown_part`, `include_shown`, `DemoGate`, `DemoAuthorizer`, `DemoSite`, `build_demo_index`, `read_notice` |
| `reader.py` | read commands `status`, `source list`, `slot find`, `slot show`, `version show`, `project list`, `project show` built on API functions and models | `add_read_commands`, `read_main`, `search_filters`, `READ_COMMANDS` |
| `admin.py` | commands `users`, `groups`, `project share`, `state export`, `state import` and `state backup` (a copy of the state database at once, `state.backup.write_copy`), run as `LOCAL_OWNER` | `add_admin_commands`, `admin_main`, `ADMIN_COMMANDS` |
| `doctor.py` | `archiwista doctor`: diagnostics without writing — settings, `nogat.toml` and the source of each of its values, plugins and their default roots with their sources, the default store or why there is none and the project directory of `nogat.toml` with the key that gave it ([A-ADR-066](decisions/0066-default-store-and-projects-from-nogat-toml.md)), stores and project directories, the schedule's entries a run of which would be refused and an alert program it cannot find ([A-ADR-065](decisions/0065-download-schedule.md)), the folder names of each project found there ([A-ADR-062](decisions/0062-english-project-folders.md): old, new or, as a warning, mixed with both paths, from `projects/migration.py` `layout_report`), Archiwista's folders with the setting that placed each (the data folder, the state folder, the caches, the copies of the state database with the newest one) and their checks ([A-ADR-067](decisions/0067-local-state-under-state-dir.md): an error for SQLite files on an SMB share, a note while files wait for the move, warnings for copies that stopped, a folder of copies that cannot be written and a state folder with less room than the index), team mode (address, TLS files, trusted proxies, the administrators who can sign in, read by `read_users` without creating or upgrading the state database), port | `run_doctor`, `doctor_main`, `DoctorCheck`, `DoctorReport`, `source_check`, `team_checks`, `team_admin_check`, `is_port_available`, `REQUIRED_PRODUCERS` |
| `commands/previews.py`, `commands/layers.py`, `commands/compare.py`, `commands/owndata.py` | v0.2 CLI shared with the API services: `preview show`, `layer list`, `version compare`, `file list`, `file show`, `file snapshot`, `file scan` | `add_commands`, `main` in each module |
| `commands/producer_commands.py` | v0.3 CLI of the producers' commands over `services/commands.py` ([ADR-034](decisions/0034-producer-commands-as-data.md)): `commands list`, `parse`, `validate`, `format`, `area` (a call given an area of Archiwista, e.g. a project's, [A-ADR-049](decisions/0049-projects-in-archiwista.md) erratum 5); `version command` (the call that selects a stored version again, A-ADR-049 D-10) | `add_commands`, `main` |
| `commands/availability.py` | v0.3 CLI of the availability at the source over `services/availability.py` ([ADR-035](decisions/0035-availability-at-the-source.md)): `availability show` (the kept report) and `availability fetch` (the `availability` job in the foreground unless a fresh report answers) | `add_commands`, `main` |
| `commands/jobs.py` | v0.3 CLI of background jobs over `services/actions.py` and `services/jobs.py` ([ADR-036](decisions/0036-the-plan-of-a-run.md) to [ADR-038](decisions/0038-job-controls.md), [ADR-044](decisions/0044-one-job-per-row.md)): `jobs start` (`check` or `download` of one or more `--call` (all the lines of a row in one job), `--plan` the plans of a `check` job of the same calls; the job in the foreground, printed as it ended with what became of each call; as the local owner, with the `Authorizer` over the state database), `jobs retry` (a job that did not succeed, again in the foreground), `jobs list`, `jobs show`, `jobs cancel` (also a job a server supervises), `jobs plan` (the plans a `check` job kept) and `jobs log` (the end of a job's log) | `add_commands`, `main` |
| `commands/projects.py` | CLI of project changes over `services/projects.py` ([A-ADR-049](decisions/0049-projects-in-archiwista.md)): `project init` (a new project file in a directory, with a name, a description and an area), `project edit` (name, description), `project area` (`--area-id` or `--clear`) and `project store` (the configured store of a producer's pins), each printing the project's card as the route answers it; `project export --project PROJEKT --name NAZWA [--group ZESTAW …] [--zip]`, `project list-exports --project PROJEKT` and `project activity --project PROJEKT [--limit N] [--cursor ID]` printing the routes' models; `project delete --project PROJEKT --yes` (the project removed from Archiwista, never data; a supervisor to find a job of the project); `project migrate --project PROJEKT [--check]` (the move to 0.5.1's folder names over `services/migration.py`, [A-ADR-062](decisions/0062-english-project-folders.md); a run follows the `own_scan` it starts in the foreground); as the local owner, with the `Authorizer` over the state database | `add_commands`, `main` |
| `commands/pinned_versions.py` | `archiwista version list-pinned` ([A-ADR-072](decisions/0072-the-pinned-versions-from-the-project-files.md)): every version the projects pin over `services/pinned_versions.py`, as the owner of the installation; `--json` prints `PinnedVersions`; no route | `PinnedVersions`, `COMMANDS` |
| `commands/project_jobs.py` | CLI of the jobs over a project's groups ([A-ADR-049](decisions/0049-projects-in-archiwista.md) decision 11): `project verify --project PROJEKT [--group ZESTAW …]`, `project compare --project PROJEKT [--group ZESTAW …]`, `project repin --project PROJEKT --group ZESTAW [--plan ZADANIE]`, `project restore --project PROJEKT [--group ZESTAW …] [--plan ZADANIE]` (`--plan`: the `project compare` job whose plan is confirmed, `plan_job`, [ADR-042](decisions/0042-actions-in-the-interface.md) erratum 2), each started through `services/project_jobs.py` as the local owner and followed in the foreground (`commands.jobs.foreground`), exit 0, 10, 11 or 130 | `add_commands`, `main` |
| `commands/preview_warm.py` | v0.3 CLI of the warm-up of previews over `services/warm.py` ([ADR-041](decisions/0041-preview-warm-up.md)): `preview build` (filters `--store`, `--product`, `--segment`, `--project`, `--area-id`) starts the `preview_warm` job as `POST /previews/warm` and follows it in the foreground (`commands/jobs.py` `foreground`), printing it as it ended; as the local owner | `add_commands`, `main` |
| `commands/stations.py` | the CLI of the stations over `api/stations.py`: `stations list` (its options generated from `StationListFilters`, one per parameter of `GET /stations`, a repeatable one with `action="append"`, validated by the same model), `stations timeline` (`StationTimelineListFilters`: the same options with `--dataset` required; for a person a strip of year cells per variable), `stations show --station KOD` (the options of `StationLookup`), `stations series --station KOD` (`StationChartQuery`, a parameter read by an alias an option of the alias, `--from`, `--to`; for a person the range, each variable's points with a value, gaps and markers), `stations handoff --station KOD` (`StationHandoffQuery`: the `nogat-handoff/1` document of `GET /stations/{code}/handoff` as the text, [A-ADR-052](decisions/0052-station-series-to-hydrolog.md)), `stations compare` (`StationCompareQuery`, `--station` repeated; for a person the range once, then each station with the variable's label and full years and its chart as `series` writes it, or "brak danych") and `stations datasets` (`StationDatasetsQuery`); `--json` prints the route's model, a refusal the route's problem as `archiwista-error/1`; reads the index, and for `series`, `handoff` and `compare` the producer's series files, no network, no writes | `add_commands`, `main`, `query_of` |
| `commands/log.py` | v0.4 CLI of the action log over `services/log.py`: `log list` (a page as `GET /log`, `ActionPage` with `--json`) and `log export` (the bytes of `GET /log/export` to standard output or `--output`, mode `0600`), the filters of the routes validated by their models; as the local owner | `add_commands`, `main` |
| `commands/schedule.py` | the CLI of the download schedule over `services/schedule.py` ([A-ADR-065](decisions/0065-download-schedule.md)): `schedule list` (the schedule as `GET /schedule` answers it, `ScheduleList` with `--json`, read from the file with each entry's newest run from the jobs: `running` false and no entry `waiting`) and `schedule reload` (checks the file's schedule as `archiwista doctor` does and, when nothing is wrong, asks a running server to read it again through the file `schedule.reload` of the data directory, waiting at most `RELOAD_WAIT_S` (10 s) for it to be taken; `ScheduleReload` with `--json`; a schedule with a problem is refused, `validation_error`) | `add_commands`, `main`, `COMMANDS`, `RELOAD_WAIT_S` |

**HTTP and security**

| Module | Role | Key symbols |
|---|---|---|
| `security.py` | the rules of local and team mode for every request (`Transport`: origin, `Host` values, trusted proxies, TLS, the proxy's header; the client address), one-time tokens, in-memory sessions with the limits of the mode and their cookie (`__Host-archiwista_session` in team mode), the public requests (the exchange, the sign-ins, the ways to sign in, what the server serves, the API page's files), the OpenAPI document read with the cookie alone (`cookie_read`), the person a trusted proxy names and the end of a proxy session whose proxy names someone else or nobody, the proxy's header from other peers logged once an hour per address, the gate of a temporary password, CSP (the API page's `DOCS_CSP`) and HSTS, TLS files checked as a pair | `SecurityMiddleware`, `Transport`, `client_address`, `transport_rejection`, `named_by_proxy`, `ProxyHeaderLog`, `tls_problem`, `session_cookie_name`, `SessionStore`, `Session`, `SessionMethod`, `PASSWORD_CHANGE_ROUTES`, `issue_one_time_token`, `redeem_one_time_token`, `revoke_agent_sessions`, `session_principals`, `require_session`, `current_principal`, `csp_header`, `DOCS_CSP`, `cookie_read`, `fragment_url` |
| `api/__init__.py` | path constants | `API_PREFIX` (`/api/v1`), `OPENAPI_PATH`, `DOCS_PATH` (`/api/v1/docs`), `FORMER_DOCS_PATH` (`/api/docs`) |
| `api/dependencies.py` | route dependencies taken from `app.state`; the server's directories (`app.state.paths`, its `AppPaths`) | `authorizer`, `index_queries`, `settings_service`, `app_paths`, `plugin_registry`, `visible_projects` |
| `api/errors.py` | RFC 9457 problems with the codes of the Nogat registry; the same `Problem` serves the CLI; a `403 permission_denied` of a request goes to the action log (`permission.denied` with the action and the route, at most one entry per person and action a minute) | `ApiError`, `DenialLog`, `problem_body`, `problem_response`, `problem_responses`, `install_error_handlers` |
| `api/language.py` | the outermost middleware: the language of a request from `Accept-Language`, `Content-Language` and `Vary` | `LanguageMiddleware` |
| `api/models.py` | Pydantic models of requests and responses (except the session and administration models, which live next to their routers) — also the OpenAPI schema; the lines the data providers' terms require as the fields `attribution` and `terms_notice` of an answer ([A-ADR-055](decisions/0055-provider-attribution.md)) | `CatalogFilters`, `MapFilters`, `IndexAnswer`, `CatalogPage`, `SlotCard`, `VersionCard`, `MapView`, `Health`, `StoreDetail`, `ProjectCard`, `JobDetail`, `Area`, `AreaCoverage`, `Settings`, `ProblemDetails`, `AttributionLines`, `TermsNotice` |
| `api/docs.py` | OpenAPI (`operationId` = route function name; paths relative to `servers`, `../v1`; the cookie and the CSRF header one requirement of `security`) and the kit's API page from `api/nogat/` with its redirects (Nogat AGI-6.12) | `install_docs`, `operation_id`, `openapi_document` |
| `api/session.py` | `/session`: how a session starts here (`/methods`), a sign-in with an account's password (team mode; one answer for every refused account, the wait of `auth/throttle.py`), a sign-in through the reverse proxy (`/proxy`; `proxy_autocreate`), the token exchange, the session's state, the password change (a new session), signing out, agent tokens; each in the action log | `session_methods`, `sign_in`, `proxy_sign_in`, `exchange_token`, `read_session`, `change_password`, `end_session`, `issue_token`, models `SessionMethods`, `SignIn`, `PasswordChange`, `SessionExchange`, `NewSession`, `SessionState`, `OneTimeToken` |
| `api/sessions.py` | `/sessions`: a person's live sessions and their agents' (`?user=` an administrator's), ending one by its label | `list_sessions`, `end_session_label`, models `SessionItem`, `SessionList` |
| `api/health.py` | `/health`, `/sources` | `read_health`, `source_infos`, `source_list` |
| `api/server.py` | `/server` without a session: Nogat's `nogat-server/1`, the version, the API's base, the GUI and the capabilities served | `get_server`, `capabilities`, models `ServerDocument`, `ServerService` |
| `api/stores.py` | `/stores`, `/stores/{store}` | `read_stores`, `read_store` |
| `api/slots.py` | catalog and cards: `/slots`, `/products`, `/stores/{store}/slots/{slot}`, `/stores/{store}/versions/{version}` (with `/sidecar` and `/command`), `/requests/{parent_request}` | `search_slots`, `read_products`, `slot_card`, `version_card`, `get_version_command`, `copy_path`, `geo_adapter`, `checked_store` |
| `api/map.py` | `/map/footprints`, `/map/sheets` | `map_view`, `sheet_list` |
| `api/stations.py`, `api/models_stations.py` | the stations of the station catalogs: `/stations` (a page along rivers or by name, `sort`, found by a name, river or code, `q`, with the filters of [SPEC 9.2](SPEC.md#92-resources), among them the repeatable `meteo_kind` of the map's type chips, an area by `area_id` or `bbox` with the stations on its boundary, the counts of the location groups and of the stations the coverage filters hid), `/stations/datasets` (the datasets with station series, their variables and R by default; declared before `/stations/{code}`), `/stations/timeline` (the page of `/stations` of one dataset, each station with its series year by year as `/stations/{code}/coverage` gives it, the Timeline tab; one helper reads the page of both lists; declared before `/stations/{code}`), `/stations/compare` (one variable of 2 to 5 stations, each `<store>/<provider>/<code>`, of one dataset over one range, by default the variable's known spans together: each station's chart its own over it, its facts those of its card, `null` without the series or the variable; declared before `/stations/{code}`), `/stations/{code}` (the card), `/stations/{code}/coverage` (each variable year by year in R, the Timeline), `/stations/{code}/series` (one or two variables of the station's current series of a dataset as a chart, `services/series_chart.py`; the series chosen by `dataset` or as the one holding every variable, half-year characteristics refused, a series of weeks or hours refused here and by `/stations/compare` with `no_chart` (`_no_chart`, [A-ADR-059](decisions/0059-obserwator-3.2.0.md)) and never offered, a `version` other than the index's current one `409`), `/map/stations` (points or a grid); `503` while the source of the stations (`STATION_PRODUCER`, Obserwator) is not available; a code of several stations is refused with them named; the query models build the options of `archiwista stations`; the coverage label as text (a gap of hours `2026.09.15 06:00–11:00 UTC`, of weeks in days); an hourly series' `first`, `last` and gap ends as UTC `datetime`s, `months` of a series kept as one version per month, a station's `groundwater_kind`; a year of the Timeline and a point or marker of a chart are records (`TimelineYear`, `ChartPoint`, `ChartMarker`: `TypedDict`) and a Timeline row is built without validating its years again, as a page holds tens of thousands | `station_list`, `station_timeline_page`, `station_datasets`, `station_card`, `station_timeline`, `station_chart`, `station_comparison`, `station_map`, `find_station`, `require_station_source`, `StationListFilters`, `StationTimelineListFilters`, `StationLookup`, `StationDatasetsQuery`, `StationChartQuery`, `StationCompareQuery`, `StationList`, `StationTimelinePage`, `StationDatasets`, `StationCard`, `StationTimeline`, `StationChart`, `ChartVariable`, `StationComparison`, `ComparedStation`, `StationMapView`, `MAX_CHART_POINTS`, `series_label_text` |
| `api/projects.py` | `GET /projects`, `GET /projects/{project}`; `POST /projects/{project}/jobs` (`job_router`, served with the job supervisor: a job over the project's groups through `services/project_jobs.py`, `ProjectJobRequest` of `api/models_project_jobs.py`) and `DELETE /projects/{project}` (`job_router` too, `204`: the project removed from Archiwista, never data, refused while a job of the project waits or runs; [A-ADR-049](decisions/0049-projects-in-archiwista.md) erratum 2); `POST /projects/{project}/migration` (`job_router` too: `MigrationRequest` → `ProjectMigration` of `api/models_migration.py`, the move to 0.5.1's folder names or its plan over `services/migration.py`, [A-ADR-062](decisions/0062-english-project-folders.md)); `POST /projects`, `PATCH /projects/{project}`, `PUT /projects/{project}/area`, `PUT /projects/{project}/stores/{producer}` (A-ADR-049: Archiwista writes the project file under its lock, `project.write`, the answer is the card as the index holds it at once); `POST /projects/{project}/exports` (`201 ProjectExport`, `project.write`), `GET /projects/{project}/exports` (`ProjectExports`; models in `api/models_exports.py`) and `GET /projects/{project}/exports/{name}/zip` (the export's ZIP, `FileResponse`, whoever sees the project); `GET /projects/{project}/activity` (`ProjectActivity`, whoever sees the project; models in `api/models_activity.py`) | `read_projects`, `project_card`, `create_project`, `update_project`, `set_project_area`, `set_project_store`, `export_answer`, `exports_answer`, `export_project`, `list_project_exports`, `get_project_export_zip`, `activity_answer`, `get_project_activity`, `migrate_project` |
| `api/settings.py` | `GET` and `PUT /settings`; a change is logged with the settings it changed, before and after (`settings.update`); the read-only `derived` (`DerivedSettings`, `DerivedDirectory` of `api/models.py`) names the default store and project directory of `nogat.toml`, which `PUT` keeps in effect and never writes ([A-ADR-066](decisions/0066-default-store-and-projects-from-nogat-toml.md)) | `save_settings`, `settings_writer`, `log_change` |
| `api/preferences.py` | `GET` and `PUT /preferences` (v0.4, any session): the principal's own preferences (`principal_preferences` of `api/dependencies.py`, which the station, slot and own-data routes also take for the year types and `CopyPath.personal`) | `get_preferences`, `put_preferences`, models `Preferences`, `PathAlias` (`api/models.py`) |
| `api/areas.py` | `POST /areas`, `/areas/{area_id}`, `/local-coverage` | `save_area`, `save_area_file`, `read_area`, `read_local_coverage`, `REFRESH_TIMEOUT_S` |
| `api/jobs.py` | background jobs over HTTP and the SSE stream; the store jobs take the principal from `store_scanner` (`store.scan`, v0.4) | `start_scan`, `start_footprints`, `start_link_check`, `store_scanner`, `SCAN_LIMITED`, `list_jobs`, `get_job`, `get_job_events`, `job_event_stream`, `sse_message`, `JobStreams`, `EventStreamResponse` |
| `api/admin.py` | `/users`, `/users/{user_id}/password`, `/users/{user_id}/sessions`, `/groups`, `/projects/{project}/access` | models `User` (with the state of its password), `TemporaryPassword`, `Group`, `ProjectAccess`, `AccessChange` and routes named after the functions of `services/access.py` |
| `api/directory.py` | `GET /directory` (v0.4, any session): the enabled accounts and the groups, ids and names only, to share a project with | `get_directory`, models `Directory`, `DirectoryEntry` |
| `api/log.py` | `GET /log` (`ActionPageQuery` → `ActionPage` with `total`) and `GET /log/export` (`ActionExportQuery`; streamed as an attachment, `Cache-Control: private, no-store`); both need `log.read` | `get_log`, `export_log` |
| `api/previews.py`, `api/models_previews.py` | description, building, PNG, tiles, objects and ZIP members of a store version; `POST /previews/warm` in `job_router`, served with the supervisor ([ADR-041](decisions/0041-preview-warm-up.md): the `preview_warm` job, `202`) | `get_preview`, `build_preview`, `warm_previews`, `PreviewInfo`, `WarmRequest` |
| `api/owndata.py`, `api/models_owndata.py` | project files, folder, snapshots, scan, previews of own files | `read_own_files`, `snapshot_plan`, `start_snapshot`, `start_own_scan`, `OwnFilesQuery` |
| `api/files.py` | file download ([ADR-047](decisions/0047-team-shared-work.md) decision 5): `GET` and `HEAD` of a version's file, an own file's (or one file of its set, `member`) and a snapshot's; Starlette's `FileResponse` (`Range`) as an attachment with `Cache-Control: private, no-store`, its stream counted in `app.state.file_streams` until it ends, `file.download` logged for a `GET` from byte 0; mounted before the catalog's router, whose `/stores/{store}/versions/{version}` would take `…/file` | `download_version_file`, `download_own_file`, `download_snapshot_file`, `file_resolver`, `CACHE_CONTROL` |
| `api/layers.py`, `api/models_layers.py` | local years and campaigns, thumbnails and tiles of layers | `get_local_layers`, `get_layer_thumbnail`, `get_layer_tile`, `LayersQuery` |
| `api/compare.py`, `api/models_compare.py` | comparison of two `ref`s | `get_comparison`, `CompareQuery` |
| `api/commands.py`, `api/models_commands.py` | the producers' commands ([ADR-034](decisions/0034-producer-commands-as-data.md)): their catalog, a pasted line read into a call, a call checked without the network, the line of a call, a call given an area of Archiwista ([A-ADR-049](decisions/0049-projects-in-archiwista.md) erratum 5); a `422 unsupported` of a producer without commands, without areas or of a command without an area | `list_commands`, `parse_command`, `validate_command`, `format_command`, `apply_command_area`, `CommandList`, `CommandCallItem`, `CommandLine`, `ValidateRequest`, `AreaRequest`, `CommandAreaItem` |
| `api/availability.py`, `api/models_availability.py` | the availability at the source ([ADR-035](decisions/0035-availability-at-the-source.md)): `POST /availability` answers a kept report younger than seven days (`200`) or starts the `availability` job (`202`; `job_router`, served with the supervisor), `GET /availability` returns the kept report without the network | `check_availability`, `get_availability`, `AvailabilityInfo`, `AvailabilityRequest`, `AvailabilityQuery` |
| `api/actions.py`, `api/models_actions.py` | the jobs of producers' commands ([ADR-036](decisions/0036-the-plan-of-a-run.md), [ADR-037](decisions/0037-the-run-of-a-command.md), [ADR-044](decisions/0044-one-job-per-row.md); `router`, served with the supervisor): `POST /jobs` starts a job of `calls` of commands of the catalog on a configured store (`202`; `download` needs `store.write`, `plan_job` names the `check` job of the same calls whose plans it runs), `GET /jobs/{job_id}/plan` returns the plans a `check` job kept with their totals | `start_job`, `get_job_plan`, `JobRequest`, `CallRequest`, `ActionPlanInfo`, `CallPlanItem`, `PlanEntryItem` |
| `api/schedule.py`, `api/models_schedule.py` | the download schedule over HTTP ([A-ADR-065](decisions/0065-download-schedule.md); `router`, served with the supervisor): `GET /schedule` and `GET /schedule/{entry}` for any session (`ScheduleList`: `items`, `alerts`, `running`; `ScheduleItem`: an entry's fields with `line`, `when_text`, `when_normalized`, `next_run`, `last_run` as a `ScheduleRun`, `state`, `problems`, `refusal`, `waiting_since`), `POST /schedule/when` (`WhenRequest` → `WhenAnswer`), `POST /schedule` (`201`), `PUT` and `DELETE /schedule/{entry}` (`ScheduleEntryBody`, unknown fields refused; `schedule.manage`), `POST /schedule/{entry}/run` and `…/check` (`202` with the `JobDetail`); the routes translate only and `services/schedule.py` does the work; `download_scheduler` gives `app.state.download_scheduler` (`None`: the server runs no scheduler); `ScheduleReload` is what `schedule reload --json` prints, `alert_summary` a run's summary for the alert | `router`, `download_scheduler`, `list_schedule`, `read_when`, `get_schedule_entry`, `add_schedule_entry`, `replace_schedule_entry`, `delete_schedule_entry`, `run_schedule_entry`, `check_schedule_entry`, `ScheduleEntryBody`, `ScheduleItem`, `ScheduleList`, `ScheduleRun`, `ScheduleProblem`, `ScheduleRefusal`, `WhenRequest`, `WhenAnswer`, `ScheduleReload`, `entry_data`, `alert_summary` |
| `api/feedback.py`, `api/models_feedback.py` | feedback reports, the page's own routes (Nogat DEV-15.22, [A-ADR-069](decisions/0069-the-gui-components-and-the-pages-own-routes.md)): `POST /api/feedback` from any session („Zgłoś uwagę”, `201`), `GET /api/admin/feedback`, `PATCH` and `DELETE /api/admin/feedback/{feedback_id}` for `feedback.manage`, which `<nogat-admin-feedback>` of the view „Zgłoszenia” reads | `submit_feedback`, `list_feedback`, `update_feedback`, `delete_feedback`, `NewFeedback`, `FeedbackItem`, `FeedbackList` |

**Services, permissions, state**

| Module | Role | Key symbols |
|---|---|---|
| `services/problems.py` | a problem with a Polish description and a repair instruction | `Problem`, `explain`, `KNOWN_PROBLEMS` |
| `services/stores.py` | store state for the "Magazyn" (Store) view | `store_summary`, `StoreSummary`, `issue_problem` |
| `services/projects.py` | project card and the changes of the project file ([A-ADR-049](decisions/0049-projects-in-archiwista.md)); `project_lines`, the lines the providers' terms require with the data projects pin (`IndexQueries.pinned_versions`, `attribution.version` of each, merged; [A-ADR-055](decisions/0055-provider-attribution.md)) for `GET /projects` and its card: `delete_project` (`project.write`, no active job of the project: what Archiwista wrote in the directory, the index rows and the access entry go, `project.delete` with `kept`; erratum 2); a new project where a scan finds it (`project.create`, or `project.write` where an access entry is), written with `layout: "en"`, its name and description, its area written into the folder of the project's names (`areas/`, or `obszary/` in a project not yet migrated; [A-ADR-062](decisions/0062-english-project-folders.md)), the store of a producer (the root relative to the project directory when the store has path aliases: `written_root`), each logged and recorded in the index at once; the problems of a project (its file, its stores, its area, its pins); an export from the pins (each version once, resolved in its configured store, with what the index knows of it for `README.txt`, its category folder from the producer's `ExportFolderAdapter` and the lines of its data's origin, `ExportItem.lines` by `attribution.Origins`, A-ADR-055; pins without a configured store or a present version counted; `project.write`, `project.export`), the list of exports and an export's ZIP | `project_detail`, `ProjectDetail`, `project_problems`, `project_lines`, `create_project`, `update_project`, `set_area`, `set_store`, `export_project`, `ProjectExportDone`, `project_exports`, `project_export_zip`, `written_root`, `project_directory` |
| `services/migration.py` | `project migrate` and `POST /projects/{project}/migration` ([A-ADR-062](decisions/0062-english-project-folders.md)): `project.write`; refused while a job of the project waits or runs (`JobSupervisor.active_project_job` with `own_data=True`: a `snapshot` or an `own_scan` of its data folder too) or a snapshot is being made; `check` plans only; a run calls `migrate_project_folders`, indexes the card again (`record_changed`), logs `project.migrate` and submits an `own_scan` | `migrate_project`, `ProjectMigrationDone`, `MigrationStatus` |
| `services/pins.py` | pinning into a project's groups ([A-ADR-049](decisions/0049-projects-in-archiwista.md) decisions 7, 8 and 9): named versions or the rows of a `GET /slots` query (every page, through `api.slots.search_slots`) resolved by `IndexQueries.version_facts`, skipped (`missing`, `no_sha256`) or counted (`already`), into a new set (written closed at once, or left open) or a set in the making of either origin under the file's lock (A-ADR-049 erratum 6: a closed set refused, `require_open`; one producer per open set, D12, `require_producer`); the first pin of a producer names its store, another store or one matching none refused; the call of each version `pin_local` pinned kept in `version_calls` (D-10, offline, a producer without the capability skipped); removing pins of an open set or a set, and a call of an open set (`remove_call`: its place leaves the pins' `calls`, the higher ones shift down, a pin left without a call goes); closing a set (`close_set`: refused for a job that writes into it, `JobSupervisor.active_set_job`, for an empty set and for a pin not `ok` at the last scan; writes `closed_at`, `closed_by` and `pins_sha256`) and opening it again (`reopen_set`); `project.pin`, `project.unpin`, `project.set_close` and `project.set_open` in the log. The `pin` of a download is checked before its job exists (`check_plan_pin`: the project visible and writable, the store; for a new set (`pin_mode`) the name valid and free, with `add` the set open, of the job's producer and within `MAX_GROUP_CALLS` with the job's calls) and written by its worker after a download that succeeded (`pin_download`: the `plan` group of the job's producer and calls, or the job's calls appended to a set in the making checked open again under the lock, each pin's `calls` naming its call, the files of `files[]` and the current versions at the kept plans' other positions by `IndexQueries.current_version_at`, else `not_in_store`), the project recorded in the index at once | `pin_local`, `unpin`, `remove_call`, `close_set`, `reopen_set`, `check_plan_pin`, `pin_download`, `pin_mode`, `require_open`, `require_producer`, `PinResult`, `SkippedVersion`, `group_name`, `find_group`, `group_taken` |
| `services/pinned_versions.py` | the versions of all projects' pins, each once with its projects, store, root and dataset ([A-ADR-072](decisions/0072-the-pinned-versions-from-the-project-files.md)), from the project files (`index.projects.read_every_project`, which refuses when one cannot be read); the index names the datasets (`IndexQueries.version_datasets`) | `pinned_versions`, `PinnedVersionList`, `PinnedVersionUse`, `PinningProject` |
| `services/project_jobs.py` | the jobs over a project's groups for every interface ([A-ADR-049](decisions/0049-projects-in-archiwista.md) decision 11): `start` refuses before a job a hidden project or group (`404`), a re-pin or a restore without `project.write` and `store.write` (`403`), a group whose producer has no commands (`422 no_commands`), a re-pin of a local group with a pin known `not_rebuildable` (`422 command_not_rebuildable`), a project store matching none (`409 unknown_store`), a `plan_job` of a re-pin or a restore that is no `project_check` of the chosen groups the principal sees with its plan, or whose rows (producer, version, `sha256`) are no longer the groups' pins (`404 job.not_found`, `job.no_plan`, `409 plan_mismatch`; [ADR-042](decisions/0042-actions-in-the-interface.md) erratum 2), and submits `project_verify`, `project_check`, `project_repin` or `project_restore` with `project` and `groups` (a re-pin's and a restore's also `plan_job`); `require` for a retry; the groups, producers and store of a group shared with the runners | `start`, `require`, `chosen_groups`, `group_producers`, `group_store`, `PROJECT_JOB_KINDS`, `JOB_KIND` |
| `services/access.py` | accounts, groups and project access — for HTTP and the CLI; the directory of enabled accounts and groups for everyone | `list_users`, `add_user`, `update_user`, `remove_user`, `list_groups`, `add_group`, `set_group_members`, `remove_group`, `project_access`, `share_project`, `directory` |
| `services/log.py` | the action log for administrators (`log.read`): a page and the count of its filters; an export logged first (`log.export`) and streamed in batches as JSON Lines or CSV (BOM, CRLF, a formula's first character escaped with `'`); `entry_document` is the JSON of an entry, also `ActionEntryModel` | `read`, `export`, `entry_document`, `LogPage`, `LogExport`, `FIELDS` |
| `services/activity.py` | a project's activity ([A-ADR-049](decisions/0049-projects-in-archiwista.md) decision 14): the project the principal sees, its page of `StateStore.project_activity` and the names of the page's accounts | `project_activity`, `ActivityPage` |
| `services/owndata.py` | the data folder (its owner or an administrator; for an owner inside the project's directory), the limits of a person's scans of a data folder and project file problems | `set_data_dir`, `scan_limits`, `SCAN_INTERVAL_S`, `folder_problems`, `file_problems` |
| `services/preferences.py` | each principal's own preferences ([ADR-047](decisions/0047-team-shared-work.md) decision 6): read by `principal.id` (`local` for the local owner and the command line), the defaults before the first change or when a stored document no longer validates; the names of the two base maps an earlier Archiwista built in read as their catalogue ids (`basemaps.LEGACY_PREFERENCE_NAMES`); a `basemap` that is no id of `AppSettings.basemap_ids()` (offline or not) and not the one kept `400 unknown_basemap` with `details.basemaps` ([A-ADR-061](decisions/0061-nogat-shared-base-maps.md)); not logged | `read_preferences`, `save_preferences` |
| `services/files.py` | the file of a download as `ObjectResolver.resolve` finds it (known to the index, visible, inside its root, a working file unchanged since its scan; a file gone `404 missing_file`, an unreadable one or an invalid snapshot `409 file_unreadable`), an own file and a snapshot only from a data folder the resolver's `owndata.scan.folder_check` finds `ok` now and that the last scan read (else `409 own_folder_invalid`, `404 missing_file`, `409 file_unreadable`, `409 own_file_changed`), one file of a set by `member`, its media type (`FileFormat.media_type`, else Python's own `mimetypes` table, else `application/octet-stream`); the downloads each person streams (`FileStreams`: 2 at once, a third `429 too_many_downloads`) | `version_file`, `own_file`, `snapshot_file`, `media_type`, `FileDownload`, `FileStreams`, `FILE_DOWNLOADS_PER_PERSON` |
| `services/layers.py` | local layers of a product and layers of an own file | `read_local_layers`, `read_own_file_layers`, `LayerMemo` |
| `services/compare.py` | comparison of metadata and schema, not of object data | `compare` |
| `services/series_chart.py` | a station's series as a chart, for display only ([ADR-045](decisions/0045-station-views.md) decision 9 and erratum 1, [A-ADR-051](decisions/0051-monthly-and-annual-charts.md)): the values read through `SeriesValuesAdapter.read_values`, calendar units from the range's first (`ChartRange`; a unit without a row has no value; by default the variables' known span, `known_span`), each unit's value up to `max_points` units, else the least, mean and greatest value of each interval of `ceil(units / max_points)` units, `null` without a value; a variable of monthly statistics read from its published minimum, mean and maximum (`ChartSource`, `unit_sources`, named by `statistics_of`), an interval's least minimum, mean of the means and greatest maximum; the runs of gaps of each variable's label (`SeriesLabel.gap_runs`) cut at the range's ends; accumulated sums and the published half-year extremes (`characteristics_dataset`, `extremes_of`, read once) as markers of a variable of days; the annual chart of half-year characteristics (`annual_chart`): per hydrological year the greater of the winter and summer maxima and the lesser of their minima with the dates and occurrences of the half that holds each, the missing half of an incomplete year and the years the labels count as gaps (`AnnualSource`, `annual_sources`, `annual_points`, `annual_gaps`), never stored; the charts a station's series give, for its card (`chart_choices`, in `CHART_ORDER`: days, months, half-years; a series of weeks or hours has no chart, [A-ADR-059](decisions/0059-obserwator-3.2.0.md)) | `station_chart`, `annual_chart`, `chart_choices`, `unit_sources`, `annual_sources`, `annual_points`, `annual_gaps`, `chart_range`, `chart_values`, `chart_gaps`, `known_span`, `extreme_markers`, `ChartRange`, `ChartSource`, `AnnualSource`, `CHART_ORDER` |
| `services/commands.py` | producers' commands for HTTP and the CLI ([ADR-034](decisions/0034-producer-commands-as-data.md)): the catalogs of the producers that offer them, `parse`, `validate` (a command of the catalog, the configured store's root, no file path of a request but an area's GeoJSON Archiwista wrote) and `format`; a call given an area of the index in place of its own ([A-ADR-049](decisions/0049-projects-in-archiwista.md) erratum 5): the area's GeoJSON written by `write_area_geojson`, the producer's `AreaCommandAdapter.with_area`, the call's line, refused for an unknown area (`404`), a command outside the catalog and a producer without the capability (`no_area_commands`); the call of a stored version (A-ADR-049 D-10): the index's answer of the installed producer version, else the producer's `command_for_version`, kept in `version_calls`; a `command_not_rebuildable` refusal is `422 unsupported` with the producer's text | `list_commands`, `parse_command`, `validate_command`, `checked_call`, `command_info`, `format_command`, `command_with_area`, `AreaCommandLine`, `actions`, `store_root`, `version_command`, `version_commands`, `version_calls`, `not_rebuildable`, `NOT_REBUILDABLE` |
| `services/actions.py` | the jobs of producers' commands for HTTP and the CLI ([ADR-036](decisions/0036-the-plan-of-a-run.md), [ADR-037](decisions/0037-the-run-of-a-command.md), [ADR-044](decisions/0044-one-job-per-row.md)): `start` refuses before a job exists what the worker would refuse (a download without `store.write`, asked of the `Authorizer`; a store that is not configured; for each call a command outside the catalog, on no store or without a check, a file path, the producer's refusal of the options, named by `details.call`; a `plan_job` the principal does not see, without a kept plan or of another store or other calls (`plan_mismatch`); a download's `pin` the project refuses, `services.pins.check_plan_pin`; offline mode) and submits one job of all the calls with the options as the producer read them; `kept_plans` returns the plans a `check` job kept, for a job the principal sees | `start`, `kept_plans`, `KeptPlans`, `ActionKind`, `ACTION_KINDS` |
| `services/schedule.py` | the download schedule for every interface ([A-ADR-065](decisions/0065-download-schedule.md)): `schedule_view` shows each entry of `[[schedule]]` with its command line (`entry_line`), `when` in words, its next and last run and its state (`EntryView`, `EntryState`); `entry_problems` and `schedule_problems` check an entry against its producer's catalog without the network, as a job would (the plugin offers commands, the command is in its catalog, works on a store and has a plan, the store resolves to a configured store with the producer's store root, the producer accepts the options); `add_entry`, `replace_entry` and `remove_entry` (`schedule.manage`) change the file as `PUT /settings` does (`SettingsService.modify`: atomically, applied without a restart) and log `schedule.update`; `run_now` and `check_now` start the entry's `download` (with `params.schedule`) or `check` job for a person through `services.actions.start`; `preview_when` reads an expression of `when` with its next `PREVIEW_ELAPSES` elapses (`WhenPreview`) | `schedule_view`, `entry_problems`, `schedule_problems`, `entry_line`, `find_entry`, `checked_entry`, `add_entry`, `replace_entry`, `remove_entry`, `run_now`, `check_now`, `preview_when`, `EntryView`, `EntryState`, `WhenPreview`, `PREVIEW_ELAPSES` |
| `services/warm.py` | the warm-up of previews for HTTP and the CLI ([ADR-041](decisions/0041-preview-warm-up.md)): `start` refuses before a job exists a store that is not configured, a project the principal does not see and an area the index does not keep (each `404`), then submits `preview_warm` with the filters; any principal may warm | `start` |
| `services/availability.py` | the availability at the source for HTTP and the CLI ([ADR-035](decisions/0035-availability-at-the-source.md)): the area, the products the producer checks, a kept report younger than `REPORT_TTL` (seven days, Kartograf's metadata cache TTL) unless `force`, else the `availability` job; the kept report without the network. Without I/O, a report's rows ([SPEC 6.3](SPEC.md#63-main-flow-area--product--availability), 6.4): one per country and year, its variants (the formats of one set grouped, [ADR-017](DECISIONS.md#adr-017-grouped-variants-without-file-format); the default format the first of `DEFAULT_FORMATS`, ASC then TIFF, else none and an explicit choice; the size of the default format) ranked complete, full share (equal to a millionth of a percent), fewer campaigns, finer resolution, report order; a year without a variant of the `VariantFilter` is `no_data`; the label as structure (`CoverageLabel`: `full`, `full_campaigns`, `partial`, `no_data`; the campaigns of the sheet records, the percent rounded down and at most 99 when partial, `below_one`). `summary` adds each variant's `StoreBadge` from `IndexQueries.held_units` (present versions of the combination's dataset, sheets, year, campaigns and height system, whose EPSG codes `_HEIGHT_CODES` gives); `known_store` refuses a store that is not configured (`404`). `api/models_availability.py` renders the labels and badges in the request's language (`coverage_text`, `plural_form` of `messages`) | `check`, `stored`, `rows`, `summary`, `variants`, `coverage_label`, `known_store`, `AreaAvailability`, `AvailabilityRow`, `AvailabilityVariant`, `CoverageLabel`, `StoreBadge`, `VariantFilter`, `NO_DATA`, `DEFAULT_FORMATS`, `REPORT_TTL` |
| `services/feedback.py` | the feedback reports in the state database: sent by any session with Hydrograf's limits (a description of 1 to 5,000 characters), read newest first, marked read or unread and deleted by `feedback.manage`; not logged | `submit`, `read`, `mark`, `delete`, `MESSAGE_MAX_LENGTH` |
| `services/station_handoff.py`, `api/models_handoff.py` | a station's series as a hand-off to Hydrolog's statistics ([A-ADR-052](decisions/0052-station-series-to-hydrolog.md)): the `nogat-handoff/1` document around a `hydrolog-series/1` payload, a variable's daily values or the annual maxima of complete hydrological years ([A-ADR-051](decisions/0051-monthly-and-annual-charts.md)), by default from the variable's first value to its last or its first to last year with a maximum (`daily_range`, `valued_years`; A-ADR-052 erratum 4), with the lines of the provider's terms ([A-ADR-055](decisions/0055-provider-attribution.md)) | `daily_range`, `valued_years`, `daily_payload`, `annual_payload`, `handoff`, `StationHandoff`, `StationHandoffQuery` |
| `auth/principal.py` | who acts | `Principal`, `PrincipalKind`, `LOCAL_OWNER`, `SCHEDULER`, `LOCAL_PRINCIPAL_ID`, `LOCAL_ROLES` |
| `auth/authorize.py` | the only place where permission decisions are made | `Authorizer`, `Action`, `principal_for`, `session_principal` |
| `auth/visibility.py` | which projects are visible | `ProjectVisibility`, `ALL_PROJECTS`, `access_key` |
| `auth/passwords.py` | passwords of accounts ([ADR-046](decisions/0046-team-sign-in-sessions-and-tls.md)): the policy (12 to 1,024 characters after NFKC, not the account's id or name, not in `common-passwords.txt`, the package's list with its manifest and licence), Argon2id hashes of `HASHER` with at most `HASH_SLOTS` at once, verification of one hash on every path (a stand-in without a record), the check of a sign-in (`login_failed` for an unknown account, a wrong password or none, `disabled`, `password_expired`), a person's own change after the current password to another one (`same_as_current`), temporary passwords, the administrators who can sign in (`UserRecord.can_sign_in`: enabled, with a password that has not expired or through the proxy); the only reader and writer of the password table | `policy_problem`, `hash_password`, `verify`, `Verified`, `check_sign_in`, `SignInCheck`, `change_password`, `generate_temporary`, `set_password`, `set_temporary_password`, `TemporaryPassword`, `sign_in_administrators`, `HASHER`, `HASH_SLOTS`, `TEMPORARY_TTL` |
| `auth/throttle.py` | the wait after failed sign-ins ([ADR-046](decisions/0046-team-sign-in-sessions-and-tls.md)), in memory: per account name and per client address, from the fifth failure 1 s doubling up to 15 min; an attempt is admitted under the lock of the counts, as a failure that may come (attempts at once pass no more than one after another), a refused attempt verifies nothing, a success forgets both keys, a key idle for a day is forgotten | `LoginThrottle`, `LoginAttempt`, `LoginWaitError`, `throttle_keys`, `FREE_FAILURES`, `MAX_WAIT` |
| `state/schema.py` | schema and migrations of `state.sqlite`; a database numbered 5 before the renumbering (Nogat REL-1.4) is version 1 | `initialize`, `schema_version`, `MIGRATIONS`, `STATE_SCHEMA_VERSION`, `RENUMBERED_VERSION` |
| `state/store.py` | reading and changing the state database together with the action log (each change and its entries in one transaction; `record` for actions that change nothing here, `actions` pages the log newest first, `project_activity` a project's entries (`project.*` by target, `job.*` by `details.project`, done or failed), `prune_actions` deletes old entries; the password table for `auth/passwords.py`; an account's revocation time; each principal's preferences, `preferences` and `set_preferences`, not logged); `read_users` reads the accounts without creating or upgrading the database (the doctor) | `StateStore`, `UserRecord`, `GroupRecord`, `ProjectAccessRecord`, `ProjectIdRecord`, `PasswordRecord`, `PreferenceRecord`, `ActionEntry`, `ActionName`, `ActionQuery`, `ActionPage`, `StateSnapshot`, `read_users` |
| `state/backup.py` | the daily copies of the state database ([A-ADR-067](decisions/0067-local-state-under-state-dir.md)): `StateBackups.tick` writes `state-YYYY-MM-DD.sqlite` into `AppPaths.backup_dir` at the server's start when the newest copy is more than 24 hours old and after each 04:30 local time, then deletes its own copies dated more than 30 days before (`prune_copies`, only its own names); `write_copy` (SQLite's online backup into a `0600` temporary file, `PRAGMA quick_check`, `fsync`, rename) also serves `archiwista state backup`; a failed copy is an error record | `StateBackups`, `write_copy`, `newest_copy`, `prune_copies`, `copy_name`, `DAILY_AT`, `KEEP_DAYS` |
| `state/export.py` | the `archiwista-state/1` copy of the state database (a secret: it holds the password hashes); a copy written as `archiwista-state/2` or before v0.4 still imports | `export_state`, `import_state`, `dump_state`, `parse_state`, `StateDocument`, `LegacyStateDocument`, `STATE_DOCUMENT_SCHEMA`, `RENUMBERED_STATE_DOCUMENT_SCHEMA` |

**Index**

| Module | Role | Key symbols |
|---|---|---|
| `index/schema.py` | SQLite schema, connection settings (with the SQL function `casefold`), rebuild on version change, completion in place of the additions within version 1 (`_ADDITIONS`, [A-ADR-059](decisions/0059-obserwator-3.2.0.md)) | `SCHEMA_VERSION`, `initialize`, `SchemaState`, `connect`, `IndexUnsupportedError`, `MIN_SQLITE_VERSION` |
| `index/writer.py` | writing the index from source interface types (never from Kartograf objects); the stations of a provider's catalog, and the coverage of a dataset's series with its years (one series of its months for a series kept as one version per month, `months`), replaced in one transaction; the series slots skipped for a unit the index does not know (`skipped_series`); the producers' answers for the calls of stored versions | `IndexWriter` (`replace_stations`, `drop_stations`, `keyed_slots`, `station_catalogs`, `replace_series`, `drop_series`, `series_catalogs`, `skipped_series`, `replace_skipped_series`, `write_version_calls`) |
| `index/queries.py` | catalog, map, products, own data and snapshots, projects, state; stations by attributes (the meteo kinds too), a search (`q`: a part of the name or river, case-folded by `casefold`, or the beginning of the code; no wildcard), a box over `station_points` (located ones only), an area (R*Tree candidates in its bounds widened by the largest location uncertainty, placed by `area_places`) and a river with or without its tributaries (a range over the hydrographic code, whole parts of a ČHMÚ code), with the counts of the located, the boundary, the unlocated and the hidden, in the order along rivers or by name (`_STATION_ORDERS`, the keys of the last row kept in the cursor); the coverage filters label the stations the other filters leave before the page is cut; the located stations of a map view (by name) or their grid; the datasets with station series (`series_catalogs` with the name of the series slot's segment, R by default and the distinct keys of `station_series`); the coverage of a station's series with the labels of a range and a year type, from `station_series` and `series_years` only (only the years of R are read) | `IndexQueries` (`stations`, `station_map`, `station`, `station_datasets`, `station_coverage`) |
| `index/scanner.py` | store scan and view refresh; one pass over every directory of a producer in a store (Obserwator's raw root and data root, each probed by its kind, [A-ADR-056](decisions/0056-obserwator-raw-and-data-roots.md)), each read with the scope of the paths it holds, the current version of a slot asked of the root its path lies in; a directory that reads nothing while the index holds entries in it is an unmounted share (`scan.store_empty`) | `scan_store`, `refresh_view`, `ScanProgress`, `ScanNotice`, `ScanSummary`, `SegmentScan`, `BATCH_ENTRIES`, `BATCH_SECONDS`, `FOOTPRINT_THREADS`, `REFRESH_VIEW_MAX_UNITS` |
| `index/projects.py` | discovering and indexing project files (`archiwista-project.json`): the stores matched to configured ones (an entry without `root` to the default store `nogat` when it holds a directory of the producer, [A-ADR-066](decisions/0066-default-store-and-projects-from-nogat-toml.md)), the area read into `areas`; one project read again after Archiwista changed it; the stable `id` of each given and told to the state database ([A-ADR-071](decisions/0071-a-stable-id-of-a-project.md)) | `scan_projects`, `record_project`, `learn_projects`, `read_every_project`, `ProjectScanSummary`, `MAX_PROJECT_DEPTH` |
| `index/series.py` | the years of a variable of a series from its gap list and the known periods, in units of the series (day; week, Monday to Sunday, in the year of its Monday; month; half-year; hour, UTC); the months of a series kept as one version per month joined into one series (`join_months`, [A-ADR-059](decisions/0059-obserwator-3.2.0.md)); the coverage label of a range of years as structure ([SPEC 4.8.4](SPEC.md#484-coverage-and-series-labels)), with its runs of gaps (a chart's bands, [ADR-045](decisions/0045-station-views.md) erratum 1), whose text `api/models_stations.py` writes (`series_label_text`, catalog `series.label_*`); the year types a person remembers for each family (`YearTypes`, part of `Preferences`; groundwater data take meteo's); interval arithmetic, no I/O | `series_years`, `SeriesYear`, `series_label`, `SeriesLabel`, `GapRun`, `gap_run`, `join_months`, `label_year_type`, `default_span`, `year_types`, `year_span`, `unit_of`, `hydrological_year`, `YearTypes`, `DEFAULT_YEAR_TYPES` |
| `index/coverage.py` | local coverage in a planar coordinate system | `measure_coverage`, `planar_crs`, `PLANAR_CRS`, `CoverageShape`, `CoverageMeasure` |
| `index/geometry.py` | helper GeoJSON functions in WGS84; stations against an area: inside, on its boundary (closer to it than their location uncertainty, the circle drawn as an ellipse at the station's latitude) or outside; the map's copy of a detailed outline, simplified within 0.0005° (`DISPLAY_TOLERANCE_DEGREES`) for one of more than 200 positions ([A-ADR-064](decisions/0064-map-extent-and-unit-outlines.md)) | `polygon_bounds`, `is_box`, `box_geometry`, `require_wgs84_area`, `require_wgs84_bbox`, `widen_bounds`, `area_places`, `display_outline` |
| `index/types.py` | index query and response types, limits | `SlotQuery`, `MapQuery`, `SlotPage`, `SlotDetail`, `VersionDetail`, `FootprintPage`, `IndexStatus`, `StoreIndexState`, `StoreFreshness`, `AreaRecord`, `SlotUnit`, `ScanPass`, `BatchResult`, `PassSummary`, `KeyedSlot`, `StationCatalogRecord`, `SeriesCatalogRecord`, `SeriesMonth`, `StationQuery`, `StationRow`, `StationPage`, `StationCounts`, `StationMap`, `StationCoverage`, `CoverageVariable`, `RIVER_SCOPES`, `StationSort`, `STATION_SORTS`, `VersionCall`, `PinCommand`, `DEFAULT_PAGE_LIMIT`, `MAX_PAGE_LIMIT`, `MAP_FOOTPRINT_LIMIT`, `MAX_GRID_COLUMNS` |

**Background jobs**

| Module | Role | Key symbols |
|---|---|---|
| `jobs/supervisor.py` | job supervisor: queue, worker processes, events, crash recovery, history pruning; the rule of each kind (`JOB_RULES`: a store's job, a network job, the conflicts, joins and overlaps that refuse or join another job); the claims of the positions of planned downloads (`job_claims`) and the waiting of an unplanned download of a running call, the network jobs of one person (`network_jobs_per_person`; a free place to the person with the fewest running ones) and the `hidden` jobs of the list ([ADR-047](decisions/0047-team-shared-work.md); a download's `pin` makes it a job of the project); the jobs people start or retry go to the action log (`job.start`, `job.retry` with `action_details`, a download's `project` and `group` of its `pin`; a project job's `project` and `groups`; one job of a project at a time, of the `PROJECT_KINDS` (`_PROJECT_CONFLICT`); `active_set_job(project, group)`, beside `active_project_job`, the waiting or running job that writes into a set (a `download` whose `params.pin` names it, or its `project_repin`), which refuses closing the set ([A-ADR-049](decisions/0049-projects-in-archiwista.md) erratum 6); `record`, the state database of its paths by default; not the scheduler's) | `JobSupervisor`, `JobRecord`, `JobEvent`, `JobError`, `JobPage`, `ScanHistory`, `JOB_RULES`, `JobRule`, `MAX_NETWORK_JOBS`, `STOP_TIMEOUT_S`, `WORKER_COMMAND`, `default_max_jobs`, `action_details` |
| `jobs/worker.py` | job worker process: scan, footprints, link, preview, own scan, snapshot, availability at the source, the plan of each call of a job (`check`; calls or positions not checked end `partial` through `PartialResult`), the run of each call (`download`; with `plan_job` a call without a kept plan is skipped and a kept plan runs narrowed to the claimed positions, those of other jobs are `taken`; without `plan_job`, as a scheduled run, [A-ADR-065](decisions/0065-download-schedule.md), each call runs as the producer's command; with `pin`, after the rescan of a download that succeeded, the project's `plan` group through `services.pins.pin_download`, its outcome the summary's `pin`, a failed write ending the job `partial`; [A-ADR-049](decisions/0049-projects-in-archiwista.md) decision 9) and the warm-up of previews (`preview_warm`, [ADR-041](decisions/0041-preview-warm-up.md)) | `main`, `RUNNERS`, `run_scan`, `run_footprints`, `run_link_check`, `run_own_scan`, `run_snapshot`, `run_availability`, `run_check`, `run_download`, `run_preview_warm`, `PartialResult`, `Emitter` |
| `jobs/project_jobs.py` | the runners of the jobs over a project's groups ([A-ADR-049](decisions/0049-projects-in-archiwista.md) decisions 11 and 12), imported by the worker's runners only ([ADR-044](decisions/0044-one-job-per-row.md) C): `verify` (each pinned file hashed in 1 MiB chunks inside the root its path lies in, probed by its kind: Obserwator's raw root or data root, [A-ADR-056](decisions/0056-obserwator-raw-and-data-roots.md); `ok`, `corrupt`, `missing`, `content_match` through `IndexQueries.slot_versions`, `no_store`), `check` (`ActionAdapter.check` of a plan group's calls or of each local pin's call from `version_calls`; by slot and SHA-256, `added` positions, D5 `not_checkable`, which Obserwator's series and station catalogs are; each row with the pinned `sha256`, by which a re-pin or a restore that confirms the check's plan finds the set unchanged, [ADR-042](decisions/0042-actions-in-the-interface.md) erratum 2), `repin` (the calls with `upgrade`, each call's options as written, the group's pins replaced under the file's lock only after a whole success and only while the set is open, its run pins by the runs' files with their `calls` and each hand pin (`calls: []`) by the file of its own call at its slot; A-ADR-049 erratum 6) and `restore` (the missing pins' calls in default mode; `restored`, `content_match`, `not_restored`, `not_restorable`; the file never written); the rescans as a `download`'s; each answers its summary and whether it did all its work (`worker._ended`) | `verify`, `check`, `repin`, `restore`, `VERIFY_STATUSES`, `CHECK_STATUSES`, `RESTORE_STATUSES` |
| `jobs/protocol.py` | JSON Lines protocol supervisor ↔ worker process | `JobSpec`, `WorkerMessage`, `encode_spec`, `decode_spec`, `encode_message`, `decode_message`, `PROTOCOL_VERSION`, `JOB_KINDS`, `PROJECT_KINDS`, `WARM_FILTERS`, `INTERRUPTED_EXIT`, `REASON_WORKER_CRASHED` |
| `jobs/scheduler.py` | periodic scans of the store and own data; with `preview_warm_after_scan`, a `preview_warm` job of the versions a store's newest scan wrote (`since` its start), once per scan; every hour, the first time at the start, the action log's entries older than `action_log_retention_days` go (`log.prune`); each tick first writes the daily copy of the state database when it is due (`StateBackups`, [A-ADR-067](decisions/0067-local-state-under-state-dir.md)) | `ScanScheduler`, `plan_scans`, `plan_own_scan`, `PlannedScan` |
| `jobs/downloads.py` | the scheduled downloads ([A-ADR-065](decisions/0065-download-schedule.md)): `RunPlanner`, which reads no clock, decides from the time it is given which entries are due (`PlannedRun`: once for the newest elapse not dealt with; not twice while a run waits or runs; an entry with `after` waits for that entry's run, the entries ordered by `schedule_order`; at the start one run with `catch_up` for a missed elapse; a paused entry, a new or changed `when` and a resumed entry start from the change); `DownloadScheduler`, a thread beside `ScanScheduler`, plans every `TICK_S` (60 s), follows the changes of the settings and, every `POLL_S` (2 s), the reload request `RELOAD_REQUEST` (`schedule.reload` in the data directory, `reload_request`), which it removes once it read the file's schedule again (`SettingsService.reload_schedule`); a run is a `download` of the `scheduler` with `params.schedule` (`id`, `due`) through `services.actions.start`, in the store `entry_store` resolves; a refused run is logged and kept as the entry's `Refusal` until a run starts; `log_schedule_change` writes `schedule.update` per changed entry | `RunPlanner`, `PlannedRun`, `Refusal`, `DownloadScheduler`, `schedule_order`, `entry_store`, `reload_request`, `log_schedule_change`, `TICK_S`, `POLL_S`, `RELOAD_REQUEST` |
| `jobs/alerts.py` | the alert of a scheduled run that went wrong ([A-ADR-065](decisions/0065-download-schedule.md)): `ScheduleAlerts` follows the ends of jobs; a run of the scheduler that ends `failed`, or `partial` after a run of the same entry that ended `partial` (`alert_reason`), runs the command of `[schedule_alert]` without a shell, in a thread of its own, for at most `ALERT_TIMEOUT_S` (60 s), with `archiwista-schedule-alert/1` on its standard input (`alert_document`: the reason, the host, the entry, the run as `GET /jobs/{job_id}` answers it, the run before; `run_alert` → `AlertOutcome`); a run a person started sends none but counts as the run before the next; the outcome goes to the server's log, never to the job | `ScheduleAlerts`, `alert_reason`, `alert_document`, `run_alert`, `AlertOutcome`, `ALERT_SCHEMA`, `ALERT_TIMEOUT_S` |
| `jobs/oncalendar.py` | calendar events of systemd's `OnCalendar` syntax with a named zone as the last word (`[weekdays] [[year-]month-day] [hour:minute[:second]] zone`, the words `minutely` to `semiannually`; lists, ranges `a..b` and repetitions `a/s`): `parse_calendar` refuses with its own catalog message (`CalendarError`: no or an unknown zone, `~`, fractions of a second, `*/s`, values out of range, an expression that never elapses in the years 1970 to 2199); `CalendarEvent` computes elapses on the zone's wall clock as systemd does (`next_after`, `last_until`: a local time in the spring gap skipped, a repeated one elapses once) and gives systemd's normalized form (`normalized`, as `systemd-analyze calendar`); `describe_calendar` short words for people in the language of the call | `parse_calendar`, `describe_calendar`, `CalendarEvent`, `CalendarError` |
| `jobs/reindex.py` | `archiwista index build`: full foreground scan | `reindex_main` |
| `jobs/availability.py` | whether the store can be read now (an empty mount point of a known store = unavailable), as the error a job raises: `store_unavailable` with the reason and the hint of the probe; `all_empty`: a store with indexed entries is unreachable only when every directory is empty (an empty raw root beside a data root is no unmounted share, [A-ADR-056](decisions/0056-obserwator-raw-and-data-roots.md)) | `store_unreachable`, `all_empty` |
| `jobs/foreground.py` | tracking foreground CLI jobs | `run_foreground` |

**Areas**

| Module | Role | Key symbols |
|---|---|---|
| `areas.py` | areas: validation, measurement, file copies, launching the reader | `AreaFiles`, `area_from_geometry`, `read_area_file`, `area_from_file`, `keep_copy`, `discard_copy`, `prune_area_copies`, `area_id`, `area_crs`, `check_body_size`, `AREA_BODY_LIMIT_BYTES`, `AREA_READ_TIMEOUT_S`, `AREA_COPY_MAX_AGE`, `AREA_READER_COMMAND` |
| `area_reader.py` | process reading an untrusted area file (GDAL via `pyogrio`) | `main`, `read_area`, `AreaFileError`, `MAX_VERTICES`, `MAX_MEMBERS`, `UNPACKED_LIMIT_BYTES` |

**Previews and own data**

| Module | Role | Key symbols |
|---|---|---|
| `refs.py` | `version:`, `file:`, `snapshot:` references, a visibility check before reading and, for own data, the check of its data folder now (`owndata.scan.folder_check`: `ok` and the folder the last scan read, else `OwnFolderInvalidError` and the like), for `resolve` and `locate` alike | `ObjectResolver`, `parse_ref`, `format_ref` |
| `sandbox.py`, `formats.py` | process isolation and explicit file-reading drivers | `untrusted_env`, `file_format`, `open_raster` |
| `previews/service.py`, `previews/cache.py` | preview by `ref`, content-addressed cache and LRU with a local `cache.sqlite` | `PreviewService`, `PreviewCache`, `cache_key`, `RENDERER_VERSIONS` |
| `previews/pool.py`, `previews/worker.py` | queue and rendering processes (time, memory, answers without paths) | `RenderPool`, `default_render_workers`, `answer_line` |
| `previews/build.py`, `previews/compose.py`, `previews/tiles.py` | building the local COG, layer thumbnails/tiles, forced cartographic operation | `run_preview`, `layer_tile`, `layer_thumbnail`, `warp` |
| `previews/warm.py` | the `preview_warm` job ([ADR-041](decisions/0041-preview-warm-up.md)): the first look (`previews/service.py` `first_look`: the pane's thumbnail at 512 px, the map's tiles at `minzoom`) of the current versions `IndexQueries.warm_selection` selects, rendered in a pool of its own (one process, `nice` 19) within the room the cache has without evicting objects used in the last `RECENT_S` (`PreviewCache.room`, `peek`); never a local COG | `warm_previews`, `Warmer`, `WarmTally`, `RECENT_S`, `RESERVE_BYTES` |
| `owndata/scan.py`, `owndata/reader.py` | folder scan, the check of a data folder against the rules of every scan (also before a preview, a download or a snapshot's plan), restricted file-reading process | `scan_own_data`, `OwnReader`, `check_own_folder`, `folder_check` |
| `owndata/content.py`, `owndata/snapshots.py`, `owndata/document.py` | logical GeoPackage content, consistent copy, atomic snapshot and open manifest | `consistent_sqlite_read`, `check_snapshot`, `make_snapshot`, `SnapshotDocument` |
| `projects/document.py` | the project file `archiwista-project/1` ([A-ADR-049](decisions/0049-projects-in-archiwista.md) decisions 1 and 2, erratum 6): its members as frozen dataclasses, the optional `layout` (`"en"`, [A-ADR-062](decisions/0062-english-project-folders.md); `ProjectDocument.layout` `en` or `pl`, any other value refused with the rule `layout`, written right after `schema`), an `area.path` below `areas/` or `obszary/`, a `stores` entry's optional `root` (absent or `null`: this computer's store of the producer, the default store's directory of it; written only for a store added by hand, [A-ADR-066](decisions/0066-default-store-and-projects-from-nogat-toml.md) decision 6), a set's `state` with the members of its closing (rules `set_state`, `set_closed_members`) and a plan pin's `calls` (`pin_calls`), `parse_document` checking every rule and refusing with the JSON pointer and the rule (`invalid_project_file`; `unsupported_project_schema` for a newer format), members a reader does not know ignored; the JSON a writer sets; `pins_digest`, the digest `pins_sha256` of a set's pins for the writers and the index, and `seal_group` and `unseal_group`, which close and open a group's JSON object | `PROJECT_FILE`, `PROJECT_SCHEMA`, `LOCK_NAME`, `MAX_GROUP_PINS`, `MAX_GROUP_CALLS`, `MAX_PROJECT_FILE_BYTES`, `CLOSED_MEMBERS`, `ProjectDocument`, `PinGroup`, `PlanOrigin`, `LocalOrigin`, `Pin`, `StoreRoot`, `AreaRef`, `parse_document`, `document_json`, `rule_text`, `pins_digest`, `group_state`, `group_digest`, `seal_group`, `unseal_group` |
| `projects/files.py` | the project file on the disk (decisions 3 and 4): the lock `.archiwista-project.lock` made with `os.mkdir`, its owner written inside, waited for 5 s and never removed when another's; one change of the file's JSON object under the lock (unknown members kept, the result validated, written under its own name, `fsync`, `os.replace`), also by a caller that holds the lock already (`change_locked_project_file`, the migration); the area as `<area id>.geojson` in the folder of the project's layout (`areas/` or `obszary/`), read by the recorded path, else the same file under the other folder (`area_file`), as JSON only and only with the recorded SHA-256; a deleted project's own files removed under the lock (the file, the area files and the exports under both names; an emptied directory after it) | `read_project_file`, `read_project_json`, `project_lock`, `change_project_file`, `change_locked_project_file`, `remove_project_files`, `write_area_file`, `copy_area_geojson`, `area_file`, `read_project_area` |
| `projects/exports.py` | a project's exports (decision 13, erratum 1): the name rule; `exports/<name>/` (`eksport/` in a project not yet migrated, [A-ADR-062](decisions/0062-english-project-folders.md)) with one folder per category (`folder_name`) holding each version's file copied (never linked) under its name with its companions (`companions`: files of its stem beside it, never `*.meta.json`), files of one name in a folder told apart by label (then SHA-256 prefix), `README.txt` (Polish, from the catalog `messages/export.py`: every file, then „Źródła danych i warunki korzystania” with the lines of the copied versions' providers merged, each once, and the terms; [A-ADR-055](decisions/0055-provider-attribution.md)) and, when there are lines, `ATTRIBUTION.txt` at the root with the same lines one a line (Nogat DEV-20.5), listed before `README.txt`; with a ZIP `<name>.zip` beside it; written in a hidden sibling directory and swapped in, the ZIP renamed into place; the list of exports under both folder names, the project's own first, a name under both once, with their files, ZIP and whether the project file is newer; an export's ZIP | `write_export`, `list_exports`, `export_zip`, `companions`, `folder_name`, `is_export_name`, `ExportItem`, `ExportResult`, `ExportListing`, `EXPORT_NAME_PATTERN`, `README`, `ATTRIBUTION` |
| `projects/migration.py` | the move of a project from 0.5.0's folder names to 0.5.1's ([A-ADR-062](decisions/0062-english-project-folders.md)): `plan_migration` reads a project and gives each folder (`snapshots`, the default `data`, `exports`, `areas`) under both names its action (`rename`, `move_entries` merging down to a snapshot leaf, an export with its ZIP, `unchanged`, `conflict`), the snapshot documents to rename and the file's changes; `migrate_project_folders` runs it under the lock in `MIGRATION_STEPS` order with `paths.rename_exclusive` (a `0555` snapshot directory writable only for the rename), the manifest last with its modification time kept (`english_manifest`); refusals `snapshot_running` and `migration_conflict`; `layout_report` (`old`, `new`, `mixed` with both paths) for `doctor` | `plan_migration`, `migrate_project_folders`, `layout_report`, `require_migratable`, `english_manifest`, `MigrationPlan`, `MigrationPair`, `ManifestChanges`, `LayoutReport`, `MIGRATION_STEPS` |

**Sources and adapters**

| Module | Role | Key symbols |
|---|---|---|
| `sources/protocol.py` | adapter protocols (`runtime_checkable`): required and optional capabilities, the producer's commands as data, the availability at the source, the plan of a run and the run with the scope that reads its files again among them, the latter in the update mode of a re-pin (`ActionAdapter`, [ADR-034](decisions/0034-producer-commands-as-data.md), [ADR-035](decisions/0035-availability-at-the-source.md), [ADR-036](decisions/0036-the-plan-of-a-run.md), [ADR-037](decisions/0037-the-run-of-a-command.md)), a command of the catalog over an area of Archiwista, the producer's names of the options that choose an area kept in its adapter (`AreaCommandAdapter`, [A-ADR-049](decisions/0049-projects-in-archiwista.md) erratum 5), the call that selects a stored version again (`VersionCommandAdapter`, A-ADR-049 D-10), the category folder of a version in a project's export (`ExportFolderAdapter`, A-ADR-049 erratum 1), the origin of a version's data, offline, for the lines its providers' terms require (`DataOriginAdapter`: `data_origin`, [A-ADR-055](decisions/0055-provider-attribution.md); without it a version carries its sidecar's attribution), the producer's station providers with their names and the lines of their data (`ProviderCatalogAdapter`: `provider_catalog`, A-ADR-055 erratum 6), the values of a station's series with the dataset of their half-year characteristics and the extremes they hold (`SeriesValuesAdapter`, [ADR-045](decisions/0045-station-views.md)), a data root of what the producer builds beside its store root, judged and offered by its kind (`DataRootAdapter`: `probe_data`, `default_data_root`; [A-ADR-056](decisions/0056-obserwator-raw-and-data-roots.md)) | `SourceAdapter`, `SourceFactory`, `SegmentDescriptionAdapter`, `SegmentedAdapter`, `CurrentVersionAdapter`, `StationCatalogAdapter`, `SeriesIndexAdapter`, `SeriesValuesAdapter`, `PartitionedAdapter`, `GeoAdapter`, `LinkCheckAdapter`, `SheetGridAdapter`, `DefaultRootAdapter`, `DataRootAdapter`, `ActionAdapter`, `AreaCommandAdapter`, `VersionCommandAdapter`, `ExportFolderAdapter`, `DataOriginAdapter`, `ProviderCatalogAdapter`, `CoordinateTransformer` |
| `sources/types.py` | shared producer-independent types | `SourceContext`, `ScanScope`, `SourcePartition`, `SourceState`, `DefaultRoot`, `DefaultRootSource`, `SourceSegment`, `SourceEntry`, `SourceObservation`, `Station`, `SeriesListing`, `StationSeries`, `VariableCoverage`, `SeriesValues`, `Extreme`, `DateRange`, `TimeUnit`, `YearType`, `EntryMeta`, `Footprint`, `SheetGrid`, `SourceStatus`, `CommandInfo`, `CommandOption`, `CommandChoice`, `CommandCall`, `AreaCommand`, `AreaWay`, `OptionType`, `PathRole`, `CommandWrites`, `DataOrigin` (a name of the producer's `ProviderCatalog.origins`: `imgw_file`, `imgw_processed`, `smhi_processed`…), `OriginLines`, `ProviderCatalog`, `AvailabilityReport` (with `to_json`, `from_json`), `AvailabilityArea`, `AvailabilityCombination`, `AvailabilitySheet`, `AvailabilityCampaign`, `AvailabilityFailure`, `AvailabilityNotice`, `ActionPlan` (with `to_json`, `from_json`, `counts`, `todo`, `size_bytes`, `size_complete`), `PlanEntry`, `PlanStatus`, `PLAN_STATUSES`, `PLAN_TODO`, `ActionResult` (with `failed`), `ActionFile`, `ActionItem`, `ActionProgress`, `FileStatus`, `ItemStatus`, `RunStatus`, `FILE_STATUSES` |
| `sources/registry.py` | plugins from entry points of the `archiwista.sources` group, their states and adapters; the verdict on a root by its kind (`probe(…, data=)`, `probe_root(adapter, root, data=)`: a data root through `DataRootAdapter.probe_data`, an `error` state for a producer without it; [A-ADR-056](decisions/0056-obserwator-raw-and-data-roots.md)); the default store root or data root of a producer that has one ([ADR-033](decisions/0033-offer-the-default-root-in-the-wizard.md)), which makes the default store (`read_default_root`, [A-ADR-066](decisions/0066-default-store-and-projects-from-nogat-toml.md)) | `SourceRegistry`, `PluginRegistry`, `load_registry`, `check_package`, `install_requirement`, `source_fix`, `source_error`, `probe_root`, `read_default_root`, `ENTRY_POINT_GROUP`, `APP_DISTRIBUTION` |
| `adapter/kartograf/__init__.py` | plugin factory: compares the installed Kartograf with Archiwista's pin before import | `load`, `PRODUCER`, `PACKAGE`, `SCHEMAS` |
| `adapter/former_names.py` | the former names of Kartograf's and Obserwator's commands and options, kept for good ([A-ADR-075](decisions/0075-the-command-line-follows-nogats-convention.md) erratum 2): a call kept in a project file, a schedule or a job reads under the names the installed producer has (`FormerNames.command`, `current_options`), also after the producer forgot the old ones; a renaming of a producer adds an entry, none is deleted | `KARTOGRAF`, `OBSERWATOR`, `FormerNames` |
| `adapter/kartograf/adapter.py` | Kartograf adapter with the optional capabilities of a store of files (the export folders of its products and the names of those that hold the data of several countries, `ProductNameAdapter`: tables), not those of stations and series (`CurrentVersionAdapter`, `StationCatalogAdapter`, `SeriesIndexAdapter`, `SeriesValuesAdapter`), `DataRootAdapter` or `DataOriginAdapter` (its versions carry their sidecars' attribution, [A-ADR-055](decisions/0055-provider-attribution.md)); a footprint with Kartograf's `outline` becomes source `unit` without a native outline, one with a `unit` and no `outline` keeps its envelope marked `outline_pending` ([A-ADR-064](decisions/0064-map-extent-and-unit-outlines.md)) | `KartografAdapter` |
| `adapter/kartograf/actions.py` | Kartograf's commands as producer-neutral ones ([ADR-034](decisions/0034-producer-commands-as-data.md)): the catalog of `list_commands` and `command_schema` (the options of a call without the store root and the flags of a run), `parse_command`, `validate_command` (`root=` for a command on a store, never the default root) and `format_command`; a refusal as Kartograf's `error_report` in the call's language; `check_availability` (sheets) or, when the installed Kartograf has it, `check_unit_availability` (packages of counties and voivodeships) with Archiwista's own `MetadataCache` (`metadata.db` in the adapter's cache directory, never `cache=True`) and the area as its GeoJSON file (`geometry`, [ADR-035](decisions/0035-availability-at-the-source.md) erratum 2) with `country` `pl`, `cz` or `auto` (`area_country`, ADR-035), its report converted to `AvailabilityReport`; `check_command` with `root=` and the same cache, its `kartograf-plan/1` converted to `ActionPlan` (no size: KC-3; a refused root is the plan's one `conflict`; [ADR-036](decisions/0036-the-plan-of-a-run.md)); `run_command` with `root=`, the same cache and a kept plan as `update="upgrade", plan=…`, or `update="upgrade"` alone for a re-pin, its `kartograf-download/1` read as `ActionResult` (`files[]` below the root; a plain or outside file is a `BrokenContractError`), `DownloadProgress` counting units, and the scan scope of a standard path, `<segment>` and `<slot directory>/<stem>` ([ADR-037](decisions/0037-the-run-of-a-command.md)); a call over an area of Archiwista ([A-ADR-049](decisions/0049-projects-in-archiwista.md) erratum 5): the options of the schema's `one_of` group `area` and their companions (`bbox_crs`, `layer`) replaced by `geometry` (the area's GeoJSON), else by the box enclosing the densified polygon in EPSG:2180, EPSG:5514 (CZ alone) or WGS 84, widened to whole metres (`pinned_transform`), with the area's `country` when the call gives none; the call of a stored version from its sidecar (`read_sidecar` into `command_for_file`, KB-6, offline), Kartograf's `CommandNotRebuildableError` as `UnsupportedError` with the reason `command_not_rebuildable` and Kartograf's text (A-ADR-049 D-10) | `catalog`, `parse`, `validate`, `format_line`, `call_error`, `availability`, `availability_products`, `area_country`, `with_area`, `area_call`, `area_box`, `check`, `run`, `scope`, `command_for_version`, `BESIDE_OPTIONS`, `METADATA_CACHE_FILE`, `AVAILABILITY_COMMAND` |
| `adapter/kartograf/unit_cache.py` | local memory of unit extents (TERYT, KU, SM5: the envelope and, of a TERYT unit or a KU, the boundary; Kartograf's `UnitExtent`) for `file_footprint`, in `unit_extents.sqlite`; `remove_former_cache` deletes the envelopes-only `unit_bboxes.sqlite` of 0.6.0 and older when the adapter starts ([A-ADR-064](decisions/0064-map-extent-and-unit-outlines.md)) | `UnitExtentCache`, `UNIT_CACHE_FILE`, `remove_former_cache` |
| `sources/markers.py` | file names of the producers' store markers and data-root markers (DEV-19.12): an adapter refuses a foreign store by the file name alone, importing no other producer; the trees of a producer's data root and the settings field of the directory a path lies in by its first part (`series/`, `stations/`, `analyses/`, `catchments/`, `profiles/` in Obserwator's data root, field `obserwator_data`; Obserwator's ADR-017 D6, [A-ADR-056](decisions/0056-obserwator-raw-and-data-roots.md), [A-ADR-063](decisions/0063-obserwator-catchments-and-profiles.md)); the nesting check counts both markers | `STORE_MARKERS`, `DATA_MARKERS`, `DATA_TREES`, `data_field`, `field_producer`, `directory_field`, `foreign_markers`, `marker_in` |
| `adapter/obserwator/__init__.py` | Obserwator plugin factory: compares the installed Obserwator with the range `SUPPORTED_VERSIONS` before the import (ADR 0032) | `load`, `PRODUCER`, `PACKAGE`, `SUPPORTED_VERSIONS`, `SCHEMAS` |
| `adapter/obserwator/adapter.py` | Obserwator adapter for every provider of its registry (IMGW-PIB, ČHMÚ, PIG-PIB, CAMELS-PL, Copernicus Marine, SMHI, Syke, FMI, …) over its raw root and data root (Obserwator's ADR-017, [A-ADR-056](decisions/0056-obserwator-raw-and-data-roots.md)): the entries of `iter_store` (versions of `ScanScope.known_versions` come back as `skipped`, with no sidecar read: `skip_versions`) with the producer's slot key, a slot name for people and an observation record; a version's `tier` and `publication` from `Meta` (Obserwator ADR-030 D6; kept in the raw sidecar too) and a month version's data year from `request.month`; the description of a dataset from the Obserwator registry (a Polish name, the country of its provider and the family of the dataset as a product: `hydro`, `meteo`, `groundwater` „Stacje wód podziemnych”; `SegmentDescriptionAdapter`); the current version of a slot from Obserwator (`current_version` in the root the slot lies in: `CurrentVersionAdapter`; a slot with a damaged version has none); the stations of a provider's catalog version from `read_catalog` (`StationCatalogAdapter`: `station_catalog`, `read_stations`; a groundwater object's `groundwater_kind`); the index of a dataset's series version from `read_series_index`, with the dataset's provider, family, unit (`day`, `week`, `month`, `half_year`, `hour`, `fifteen_minutes`) and first year from the registry, the month of a version of a series kept as one version per month (slots `series:<key>:<YYYY-MM>`, Obserwator ADR-031) and each station's file relative to the store (`SeriesIndexAdapter`: `series_dataset`, `read_series_index`; a unit Archiwista does not know is `UnsupportedError` with reason `series_unit`, told from the registry by the directory `series/versions/<slug>/` before the file is read, [A-ADR-059](decisions/0059-obserwator-3.2.0.md)); a station's values of a series version from `read_series` (a missing unit `None`, accumulated sums flagged, the dates of half-year extremes; a station outside the series `NotFoundError`), the dataset of the half-year characteristics from the registry's provider, family and unit, and the characteristics `<variable>_min` and `<variable>_max` in the variable's unit as its extremes (`SeriesValuesAdapter`: `read_values`, `characteristics_dataset`, `extremes_of`); the default raw root from `store_root(kind="raw")` (`DefaultRootAdapter`, [ADR-033](decisions/0033-offer-the-default-root-in-the-wizard.md)) and the default data root from `store_root(kind="data")` (`DataRootAdapter.default_data_root`); the verdicts of `probe` (raw root, `obserwator-store.json`) and `probe_data` (data root, `obserwator-data.json`) by the marker, a root of the other kind `wrong_root`, and the codes of `StoreInfo.problem_codes`; metadata, the country of a file; the call of a stored version of the raw root from `command_for_version` (IMGW-21, without its `root` option; the refusal `command_not_rebuildable` as `UnsupportedError`; `VersionCommandAdapter`), a version of the data root refused with `command_not_rebuildable` and the text `source.obserwator_data_version`; the export folder of a version, the provider of its dataset key (`ExportFolderAdapter`); the origin of a version's data by its tree and its dataset's origins in the registry (`data_origin`: `archives/` a file as published, `series/` and `analyses/` processed forms, `stations/` the provider's catalog with the origins of its positions, `imgw_stations` with hydro.imgw.pl's, the `pmaxtp/` tree PMAXTP's; `DataOriginAdapter`, [A-ADR-055](decisions/0055-provider-attribution.md)) and the providers with their names and the lines of every origin, from `providers`, `provider_origin`, `dataset_origins` and `attribution` (`ProviderCatalogAdapter`, A-ADR-055 erratum 6); it never imports `pyarrow` | `ObserwatorAdapter` |

**Shared**

| Module | Role | Key symbols |
|---|---|---|
| `config.py` | local paths, TOML settings, validation, atomic write, change notification; a store's directories (`StoreConfig.directories()` in the order of `STORE_DIRECTORIES`: `kartograf`, `obserwator`, `obserwator_data`, each a `StoreDirectory` with its field, producer and kind; `directory_paths()` by field, `producers()`, `producer_directories(p)`, `producer_root(p)` (the store root, else the data root: what a project file names), `root_of(p, path)` (the root a path lies in) and `roots()` (the producers' store roots, which their commands write); [A-ADR-056](decisions/0056-obserwator-raw-and-data-roots.md)) | `AppPaths`, `AppSettings`, `StoreConfig`, `StoreDirectory`, `STORE_DIRECTORIES`, `BasemapConfig`, `ConfigStore`, `SettingsService`, `parse_settings`, `validate_settings`, `detect_store_kind`, `write_text_atomic` |
| `config.py` (`AppSettings`) | v0.2, v0.3 and v0.5 options | `preview_cache_limit_gb`, `preview_warm_after_scan` (off by default), `own_data_dirs`, the base maps ([A-ADR-061](decisions/0061-nogat-shared-base-maps.md): `basemaps`, the ids of Nogat's catalogue, every entry by default; `basemap_mirrors`; `basemap_extra`, `BasemapConfig` with an `id` and a required `attribution`, `entry()` its shape for the page) with `allowed_basemaps`, `basemap_ids` (what a preference may name), `basemap_entries` (what the page gets, none offline) and `basemap_origins` (the CSP's), `RETIRED_SETTINGS` (`year_types`: ignored when read, left out of the next save, named by the doctor; [ADR-047](decisions/0047-team-shared-work.md) erratum 1), `ConfigStore.translated` (a `basemaps` of tables, read translated by `parse_settings` and named by the doctor until the next save), `aliased_path` (shared by a store's aliases and `Preferences.personal_path`) |
| `config.py` (settings in effect, schedule) | the settings in effect ([A-ADR-066](decisions/0066-default-store-and-projects-from-nogat-toml.md)): `derive_paths` gives the `DerivedPaths` (`store`, the default store `DEFAULT_STORE_ID` = `nogat` of the producers' default roots that exist with their marker, taken when `wants_default_store`: no `[[stores]]` and no `default_store = false`, or `default_store = true`; `origins`, where each directory was found, `PathOrigin`; `project_dir`, `<data_dir>/projects`; `data_dir`, the key that gave it); `in_effect` puts them first among the stores and project directories and carries them as `AppSettings.derived`, also to job processes; `file_settings` takes them out again for `config.toml` (`default_store = true` written when a store of the file stands beside the default one); `default_store_clash` refuses a store of the file with the id `nogat`, and `ConfigStore.load` a `derived` key (`DERIVED_KEY`). The schedule ([A-ADR-065](decisions/0065-download-schedule.md)): `ScheduleEntry` (`id`, `name`, `producer`, `command`, `options`, `store`, `when`, `after`, `catch_up`, `enabled`; `parse_schedule_entry`), `schedule_links_problem` (an `after` naming no entry or itself, a circle), `ScheduleAlert` (`[schedule_alert] command`), `SettingsService.modify` (one change at a time, written as `update` writes it) and `SettingsService.reload_schedule` | `DerivedPaths`, `PathOrigin`, `derive_paths`, `in_effect`, `file_settings`, `wants_default_store`, `default_store_clash`, `DEFAULT_STORE_ID`, `DERIVED_KEY`, `ScheduleEntry`, `ScheduleAlert`, `parse_schedule_entry`, `schedule_links_problem` |
| `basemaps.py` | the map's base maps ([A-ADR-061](decisions/0061-nogat-shared-base-maps.md)): Nogat's catalogue, the kit's `web/nogat/nogat-basemaps.json`, read once; the origin of an address as a browser writes it (lower-case host, IDNA, IPv6 in brackets, the scheme's own port dropped), which the CSP and the kit's check compare; a WMS address as a GetMap template of 256 px EPSG:3857 tiles; the translation of a `basemaps` of tables an earlier Archiwista wrote (the two built-ins → unset, a catalogue entry's table → its id, any other → `basemap_extra` with an `id` made from its name) | `catalogue`, `catalogue_ids`, `catalogue_entry`, `origin`, `wms_template`, `is_legacy`, `translate_legacy`, `LEGACY_PREFERENCE_NAMES`, `NO_BASEMAP` |
| `shared_settings.py` | `nogat.toml` ([A-ADR-053](decisions/0053-nogat-toml.md), [A-ADR-054](decisions/0054-nogat-gui-kit.md), [A-ADR-057](decisions/0057-nogat-server-logs.md)): `data_dir`, `cache_dir`, `state_dir`, `lang`, `log_level` and the table `gui`, each from `[archiwista]` before `[nogat]`, the file from `NOGAT_CONFIG` or the user configuration directory of `nogat`; no `NOGAT_<KEY>` variable of these keys but `NOGAT_LOG_LEVEL`, which `logs.py` reads; a file that cannot be used gives no value | `SharedSettings`, `SharedValue`, `SharedGui`, `SHARED_KEYS`, `GUI_KEY`, `CONFIG_ENV` |
| `default_store.py` | the settings in effect: `config.toml` with what `nogat.toml` gives ([A-ADR-066](decisions/0066-default-store-and-projects-from-nogat-toml.md), Nogat DEV-18.7): `default_roots` reads each producer's default root by the settings field of its kind (`sources.registry.read_default_root`, as the producer resolves it from its variable, `nogat.toml` or `<data_dir>/<name>`), `deriver` gives a `SettingsService` its derivation with `data_dir` of `shared_settings`, and `open_settings` (a `SettingsService` that derives) and `load_settings` (the settings in effect, once, for a command that only reads them) are how the server and every command read their settings; a `SettingsService` made without `derive` takes nothing from `nogat.toml` | `open_settings`, `load_settings`, `deriver`, `default_roots` |
| `paths.py` | private directories and index paths within the root; a rename that never replaces its target (`renameat2` with `RENAME_NOREPLACE` where Linux and the file system have it), used by snapshots and the migration | `private_directory`, `indexed_path`, `resolve_indexed_path`, `rename_exclusive`, `PRIVATE_DIRECTORY_MODE` |
| `project_layout.py` | the names of a project's folders ([A-ADR-062](decisions/0062-english-project-folders.md)): `ENGLISH` (`areas`, `exports`, `data`, `.versions`, `snapshot.json`) and `POLISH` (`obszary`, `eksport`, `dane`, `.wersje`, `migawka.json`), the layout `en` (the file's `layout: "en"`) or `pl`, and the default data folder of a project (its own name when it exists, else the other); imports nothing of Archiwista | `Layout`, `FolderNames`, `ENGLISH`, `POLISH`, `AREA_FOLDERS`, `SNAPSHOT_FOLDERS`, `SNAPSHOT_FILES`, `LAYOUT_MEMBER`, `LAYOUT_EN`, `folder_names`, `other_layout`, `layout_of`, `default_data_dir` |
| `wal.py` | the switch of the index, the state database, the preview cache and the Kartograf adapter's unit cache to WAL, tried again while another process switches a new file | `use_wal` |
| `values.py` | a value of a document or a row Archiwista reads (a producer's sidecar, a JSON document, a column of a local database) taken only with the expected type, else absent; shared by the adapters, the index queries and the job supervisor | `as_mapping`, `as_text`, `as_date`, `as_datetime` |
| `product_names.py` | the names of the producers' products and of Kartograf's variants for people, English and Polish, from the one table `messages/product.py` (`product_name`, `variant_words`): the adapters, the API, the command line and the exports take a name here, and the page gets it from the API; no producer is imported |
| `errors.py` | application exceptions | `ArchiwistaError`, `SourceUnavailableError`, `SourceIncompatibleError`, `ProducerError`, `BrokenContractError`, `CheckFailedError`, `RunFailedError`, `CommandRequestError`, `PathOutsideRootError`, `IndexQueryError`, `PermissionDeniedError`, `NotFoundError`, `ConflictError`, `JobConflictError`, `ProjectLockedError`, `ProjectFileError`, `ProjectFileWriteError`, `ProjectAreaError`, `OfflineModeError`, `AreaTooLargeError`, `AreaUnreadableError`, `AreaTooComplexError`, `StateError`, `SnapshotError` |
| `error_document.py` | one description of an error for every interface: `Problem`, the `archiwista-error/1` document and the refusal of a command | `Problem`, `describe`, `refuse`, `error_document`, `validation_problem`, `language_of` |
| `_errors.py` | the error registry of the Nogat standard (ERR-3), generated by `scripts/generate_errors.py`: the codes with their exit codes and HTTP statuses, the outcomes 0, 10, 11 and 130 | `STANDARD_VERSION`, `OUTCOMES`, `CODES`, `BY_CODE`, `RegistryCode` |
| `attribution.py` | the lines the data providers' terms require with every product (Nogat DEV §20, ECO-060, ECO-065, [A-ADR-055](decisions/0055-provider-attribution.md)): a product names the origins of its data (`DataOrigin`) and gets `attribution` (DEV-20.4) and `terms_notice` (DEV-20.7) in the standard's order, each line once, from the lines and the order the producers declare (`providers`); a line with values (G, Z, PIG-PIB's W, CAMELS-PL's L) found in a sidecar by its fixed text replaces its line with placeholders; a station answer's origin by provider and whether it shows positions, a hand-off's by provider, a stored version's by its producer's `DataOriginAdapter` (`Origins`), else its sidecar's attribution; the CLI block „Źródła danych i warunki korzystania:” | `Attribution` (`lines`, `fields`), `of`, `merge`, `filled`, `station`, `station_origin`, `series_origin`, `version`, `text`, `Origins` |
| `providers.py` | the station providers the producers declare (`ProviderCatalogAdapter`, [A-ADR-055](decisions/0055-provider-attribution.md) erratum 6): the registry hands each catalog over as it loads the plugin; a provider's name for a person (Obserwator's `short_name`, else its id), a station variable's (`label`, with the half-year of a characteristic) and the lines of each origin | `declare`, `declared`, `name`, `variable_name`, `lines` |
| `file_names.py` | the names of the files Archiwista hands to a person (Nogat DEV-19.21, ECO-083): `archiwista_<content>_<qualifiers>.<extension>`, a person's text (a project's or an export's name) reduced as the kit's `nameSlug` reduces it in the interface; the action log's export `archiwista_log_<date>_<time>Z.<format>`, an export's ZIP `archiwista_export_<project>_<name>.zip` | `download_name`, `name_slug` |
| `messages/` | the message catalog: every text for a person in English and Polish, one module per area; rendered in the language of the request or of the command | `Text`, `Message`, `message`, `localize`, `localize_json`, `dump`, `load`, `language`, `STORED_LANG` |
| `messages/legal.py` | the area `legal`: the templates of G and Z (GUGiK, ČÚZK), by which `attribution.py` recognises a station catalog's lines, and the IMGW-PIB lines S, P, RD and RH as the OpenAPI document's examples; a product's lines are the producer's (`providers.py`); the Polish wording in both languages (DEV §20) | `MESSAGES` |
| `messages/calendar.py`, `messages/schedule.py` | the areas `calendar` (the refusals of an expression of `when`, `CalendarError`, and the words of `describe_calendar`: weekdays, times, repetitions, „czas polski” for `Europe/Warsaw`) and `schedule` (the download schedule's entries, their checks and `archiwista schedule`), in English and Polish ([A-ADR-065](decisions/0065-download-schedule.md)) | `MESSAGES` |

### 2.2 Direction of dependencies

```mermaid
flowchart LR
  subgraph PRZ["Browser"]
    UI["web/src: Preact + htm, MapLibre GL<br/>api.js: fetch + X-Archiwista-CSRF"]
  end
  CLI["CLI archiwista<br/>reader.py, commands/, admin.py, jobs/reindex.py"]
  subgraph SRV["Server process: archiwista serve, 127.0.0.1"]
    MW["SecurityMiddleware"]
    API["api/: /api/v1 routers, SSE"]
    SVC["services/ and non-HTTP functions from api/"]
    AUTH["auth/: Authorizer"]
    Q["index/: IndexQueries"]
    SUP["jobs/: JobSupervisor, ScanScheduler, DownloadScheduler, ScheduleAlerts"]
    AF["areas.py: AreaFiles"]
    REG["sources/: SourceRegistry"]
    POOL["previews/: RenderPool, PreviewService"]
  end
  W["background job process<br/>python -P -m archiwista.jobs.worker<br/>scan, own_scan, preview, snapshot, availability"]
  R["read processes<br/>area_reader, owndata.reader, previews.worker"]
  ADP["adapter/kartograf/: KartografAdapter"]
  KG["Kartograf: kartograf.__all__"]
  IDX[("index.sqlite")]
  ST[("state.sqlite")]
  MAG[("read-only store")]
  OWN[("project data folder: read<br/>.versions/ snapshots on command")]
  CACHE[("previews/cache.sqlite, objects/<br/>local work/")]
  UI --> MW --> API
  MW -. "session_principals" .-> AUTH
  API --> SVC --> Q --> IDX
  API --> AUTH --> ST
  API --> SUP
  API --> AF --> R
  API --> REG
  API --> POOL --> R
  POOL --> CACHE
  SUP -- "JobSpec, JSON Lines" --> W
  SUP --> IDX
  W --> IDX
  W --> REG
  W --> OWN
  R --> OWN
  R --> MAG
  REG -- "entry point archiwista.sources" --> ADP --> KG --> MAG
  CLI --> SVC
  CLI --> AUTH
  CLI --> SUP
```

The diagram describes the flow of data, not every import edge. `api/`
uses `services/`, `refs.py:ObjectResolver` and `index/`, and checks
visibility before a preview (`PreviewService`). `previews/pool.py` routes
requests to `previews.worker` processes; `jobs/worker.py` runs the scan,
the preview build, the own-data folder scan and the snapshot across separate
process boundaries. Reading untrusted files uses `sandbox.py:untrusted_env`
and `formats.py:open_raster` / `vector_source`. `owndata.reader` reads the
folder without changing it, and `owndata.snapshots:make_snapshot`, `projects/files.py`
(the project file and its area files), `projects/exports.py` (the exports) and
`projects/migration.py` (the rename of a project's folders, [A-ADR-062](decisions/0062-english-project-folders.md)) are the
only write paths in the project directory. The producer is reachable only through
an adapter with a public API.

**Rules enforced by tests** (`tests/contract/`):

- `kartograf` (and `obserwator`) is imported only by its adapter
  (`src/archiwista/adapter/kartograf/`, `src/archiwista/adapter/obserwator/`) —
  `test_imports.py::test_producers_are_imported_only_in_their_adapters`;
- the Kartograf adapter imports only `from kartograf import …` with names
  from `kartograf.__all__` —
  `test_imports.py::test_kartograf_adapter_uses_only_public_api`;
- every module outside `archiwista.adapter` imports without Obserwator and
  without loading Kartograf, the Kartograf plugin has the state `available` and the
  Obserwator plugin `not_installed` —
  `test_imports.py::test_archiwista_starts_without_obserwator`;
- the Obserwator adapter imports only public names of `obserwator` and never
  `pyarrow` — `test_imports.py::test_obserwator_adapter_uses_only_public_api_and_never_pyarrow`;
- tests, scripts and the mockup's tools import only the public names of a producer, those of
  its top level and of `<producer>.testing` (Nogat AGI-7.1) —
  `test_imports.py::test_repository_imports_only_public_names_of_a_producer`;
- the server and its plugins start without loading a preview library (rio-tiler,
  laspy and their kin) — `test_imports.py::test_server_start_imports_no_preview_library`;
- a producer without optional capabilities satisfies `SourceAdapter`
  (`test_source_protocol.py`); plugin states (`not_installed`,
  `incompatible`, `error`) and a second plugin alongside Kartograf —
  `test_plugins.py`; the Kartograf API contract and the test store —
  `test_kartograf.py`, `test_store_fixture.py`;
- `GET /api/v1/server` answers a document valid against the copy of Nogat's
  `server-1.schema.json` — `test_server_document.py`;
- the whole OpenAPI document is valid OpenAPI 3.1 and every reference in it resolves —
  `test_openapi_contract.py`.

**Rules adopted in the code (without a separate test):**

- nobody imports `archiwista.adapter`: the adapter is obtained from the plugin
  registry through the entry points `kartograf = "archiwista.adapter.kartograf:load"`
  and `obserwator = "archiwista.adapter.obserwator:load"`;
- FastAPI and Starlette are imported only by `api/`, `app.py` and `security.py`
  (`server.py`: Uvicorn and `starlette.types`); `jobs/`, `index/`, `auth/`, `state/`
  and `sources/` do not load them, and of `services/` only `layers.py` does (through
  `api.areas` and `api.slots`);
- `archiwista.jobs` loads its names on first use (module `__getattr__`, [ADR-044](decisions/0044-one-job-per-row.md)),
  so a worker process imports neither the supervisor nor the scheduler; the
  preview runners import `previews.build` and `previews.warm` inside the function;
- `index/` does not import `api`, `jobs`, `services`, `security`, `app` or
  `server`; `services/` imports of `api` its models (`api.models*`) and, in
  `layers.py`, `pins.py` and `projects.py`, functions of `api.areas` and `api.slots`;
- routes do not filter projects themselves: they take `visible_projects` and pass
  them to queries and services (`api/dependencies.py`, section 7);
- the CLI does not create a second read implementation: `reader.py` uses
  the shared index queries, services and API models, and it routes the preview, comparison,
  layers and project files through the same services and
  `RenderPool`; the `--json` output keeps the contract of the HTTP models.

---

## 3. Processes and threads

| Process | Started by | What it does | Communication |
|---|---|---|---|
| server `archiwista serve` | user | Uvicorn with the `create_app` application, `JobSupervisor`, `ScanScheduler` (with the daily copy of the state database, `StateBackups`), `DownloadScheduler` and `ScheduleAlerts` ([A-ADR-065](decisions/0065-download-schedule.md)); index reads and short, bounded store reads | HTTP on `127.0.0.1:<port>` (team mode: the address of `[team]`); Nogat's logs in `<state_dir>/archiwista/logs/`, on stderr only lifecycle records and reduced errors |
| job worker process | `JobSupervisor`, one per job, in its own process group (`python -P -m archiwista.jobs.worker`) | `RUNNERS`: `run_scan`, `run_footprints`, `run_link_check`, `run_own_scan`, `run_snapshot`, `run_preview`, `run_availability` (the producer's `check_availability` with its metadata cache under `cache/<producer>/`, [ADR-035](decisions/0035-availability-at-the-source.md)), `run_check` (the producer's `check_command` with `root=` the store's directory and the same cache, [ADR-036](decisions/0036-the-plan-of-a-run.md)), `run_download` (the producer's `run_command` with `root=`, the same cache and the kept plan of `plan_job` when the job names one, as a scheduled run does not, [A-ADR-065](decisions/0065-download-schedule.md), then `refresh_view` of its files' scopes, also of the units it named when interrupted, [ADR-037](decisions/0037-the-run-of-a-command.md)), `run_preview_warm` ([ADR-041](decisions/0041-preview-warm-up.md)), `run_project_verify`, `run_project_check`, `run_project_repin` and `run_project_restore` (`jobs/project_jobs.py`, [A-ADR-049](decisions/0049-projects-in-archiwista.md) decision 11) | stdin: `JobSpec`; stdout: JSON Lines `WorkerMessage`; stderr: `jobs/<id>.log`; warnings and errors also app records in `JobSpec.log_dir` |
| rendering pool | `RenderPool`, by default `min(4, cpu)` long-lived processes `python -P -m archiwista.previews.worker` | GDAL, OGR, laspy and ZIP: open attempt, thumbnail, tile, objects, ZIP and layer composition; time and memory limit, process restart after an error | queue ≤ 64, a shared request counted once, files in `previews/`; warnings and errors app records in `--log-dir` |
| own-data reader | `OwnReader` (`owndata/reader.py`) | one file from the folder at a time, GDAL in an isolated process; GeoPackage read consistently without writing at the source | response with metadata for the scan |
| area reader | `read_area_file` (`AREA_READER_COMMAND`: `python -P -m archiwista.area_reader`) | GDAL reads an untrusted area file, 30 s limit | one JSON line on stdout |
| CLI commands | human, script, agent | `reader.py`, `commands/`, `admin.py`, `reindex`, `token`, `doctor`; for the build and the snapshot its own supervisor | stdout, stderr; no server needed |
| browser | `open_in_browser` or a human | the `web/` interface | `fetch` to `/api/v1`, SSE through `fetch` |

The `-P` flag keeps the current directory (the `jobs/` directory) out of `sys.path`.
Running GDAL, the scan and the footprint download outside the server process
([A-ADR-007](DECISIONS.md#adr-007-background-jobs-in-separate-processes)) means that a crash of a native library or the interruption of a
job does not bring down the interface.

**Server threads.** The Uvicorn event loop serves `async` routes
and SSE streams (index reads through `asyncio.to_thread`); ordinary (`def`)
routes and `run_in_threadpool` run in the Starlette thread pool. Uvicorn
accepts at most `LIMIT_CONCURRENCY` (100) connections at a time, the following ones get
a bare `503`; the interface sends the requests of the many items of one answer (the
lines of a plan window, one per sheet of an area) at most four at a time (`requestEach`
in `web/src/api.js`), so a browser over HTTP/2 behind a proxy, which sends every request
at once, stays below it whatever the number of sheets. The server's own threads:
`archiwista-scheduler` (the `ScanScheduler` loop, every `TICK_S` = 60 s),
`archiwista-downloads` (the `DownloadScheduler` loop of the download schedule: it plans
every `TICK_S` = 60 s and looks for the reload request every `POLL_S` = 2 s, [A-ADR-065](decisions/0065-download-schedule.md)),
`archiwista-alerts` (`ScheduleAlerts`: it runs the alert command of a scheduled run that
went wrong, at most `ALERT_TIMEOUT_S` = 60 s each),
`archiwista-probe-<store>` (a probe of an unavailable
store, at most `PROBE_TIMEOUT_S` = 10 s), `archiwista-job-<id>` (the reader of
stdout of one worker process in `JobSupervisor`), `archiwista-job-cancels` (the cancel
requests of the supervisor's jobs, every `CANCEL_POLL_S` = 0.5 s), `archiwista-render-<n>`
(one per process of the rendering pool, with `archiwista-render-<n>-out` reading its
answers), a `threading.Timer`
killing an interrupted process after `STOP_TIMEOUT_S` (30 s), a timer removing the
startup file after the token validity ends, and the `webbrowser.open` thread. Listeners of
`JobSupervisor.subscribe` run in the supervisor thread under its lock, so the
SSE stream only wakes up through `loop.call_soon_threadsafe`. With `replay` a listener first
hears the events its job recorded so far, in the subscribing thread under the same lock, so
no event falls between them: a foreground command (`jobs/foreground.py`) follows its job so.

**Threads of the scan worker process.** The thread calling `scan_store` is
the only user of `IndexWriter`. The `archiwista-scan` pool (`_Readers`)
executes the `iter_entries` calls, one generator per thread from the first
to the last entry, and passes entries in chunks (`_READ_CHUNK` = 256) through a
bounded queue (`_QUEUE_CHUNKS_PER_THREAD` = 2 chunks per thread), which
keeps in memory only entries that have been read but not yet written. The
`archiwista-split` pool splits segments into parts in parallel, and the
`archiwista-footprint` pool (`_Footprints`) computes footprints without the network. The thread
`archiwista-supervisor` waits for the end of stdin: when the supervisor disappears, the process
terminates itself. The thread counts are chosen by `_target`: a store on a share
(`StoreConfig.kind` = `share`) is read by `AppSettings.scan_threads`
threads (8 by default), the monthly indexes of a series too, and footprints are computed by `FOOTPRINT_THREADS` (4) threads;
a local store is read by one thread in whole segments and one thread computes
footprints, because there the scan is limited by the CPU under the GIL.

**One writer.** Within a run the index is written only by the calling thread,
in batches: `BATCH_ENTRIES` (1000) entries or whatever arrived within
`BATCH_SECONDS` (1 s) of the first entry of the batch — one transaction per
batch. Between processes writes are serialised by SQLite (WAL, `BEGIN IMMEDIATE`,
`busy_timeout` 10 s; readers do not wait), and the supervisor allows at most
one job writing a store's index (the kinds of the index conflict in `JOB_RULES`: `scan`,
`footprints`): it checks this in the `jobs` table, so also against jobs of another
process, e.g. `archiwista index build` (`JobConflictError` → `409 conflict`).
Besides the scan write thread, the index is written by: the supervisor (`jobs`, `job_events`,
`IndexWriter.sync_stores`), the server (`refresh_view` and `write_area`
in the area routes, `record_project` after a change of a project file and
`remove_project` after its deletion, `write_version_calls` for the calls of stored
versions, `session_tokens`) and the other jobs in worker
processes — `footprints` (`write_footprints`), `link_check`
(`record_issue`, `clear_issue`), `own_scan` (`write_own_files` and the other own-data
tables), `snapshot` (`record_snapshot`), `availability` (`write_availability`),
`check` (`write_plans`) and the jobs over a project's groups (`record_project`,
`write_version_calls`).

**The server process does not render data.** Short store reads are
`refresh_view` in `GET /local-coverage`, the access probe and the project status
without hashing; rendering is handed by `RenderPool` to `previews.worker`.
`own_scan` uses `OwnReader`, and the snapshot (`make_snapshot`) and the COG build
(`run_preview`) take place in job processes with additional restrictions
on child processes. `sandbox.untrusted_env` disables GDAL and PROJ
network connections, credentials and `.aux.xml` writing; explicit drivers
and `GDAL_DISABLE_READDIR_ON_OPEN=EMPTY_DIR` block foreign files next to
the source. `consistent_sqlite_read` handles three WAL/journal states.

---

## 4. Local data

The local location is determined by `AppPaths.default()`: the configuration file in the
user configuration directory of `archiwista` (`platformdirs`; Linux `~/.config/archiwista/`),
the data (`state.sqlite`, `areas/`) in `<data_dir>/archiwista/` when `nogat.toml` names
`data_dir`, else in the user data directory of `archiwista` (Linux `~/.local/share/archiwista/`;
`archiwista.shared_settings`, [A-ADR-053](decisions/0053-nogat-toml.md)). The local state (`AppPaths.local_state`: `index.sqlite`,
`jobs/`, `work/`, `logs/`) lies in `<state_dir>/archiwista/` (`AppPaths.state_home`), by default in
the user state directory of `nogat` (`platformdirs.user_state_path("nogat")`, Linux
`~/.local/state/nogat/archiwista/`; [A-ADR-057](decisions/0057-nogat-server-logs.md), [A-ADR-067](decisions/0067-local-state-under-state-dir.md)); the caches (`AppPaths.caches`: `cache/`,
`previews/`) in `<cache_dir>/archiwista/` (`AppPaths.cache_home`), by default in the user cache
directory of `nogat` (`platformdirs.user_cache_path("nogat")`, Linux `~/.cache/nogat/archiwista/`);
the daily copies of the state database in `backup/archiwista/` under the deployment's
`data_dir` (`AppPaths.backup_home`, `AppPaths.backup_dir`; without `data_dir` under
`platformdirs.user_data_path("nogat")`). Paths built without a home (the tests) keep its files
in the data directory, the copies in `<data_dir>/backup/`. `local_state.move` carries what
Archiwista 0.8 kept in the data folder to the state folder and the caches on the first start
([A-ADR-067](decisions/0067-local-state-under-state-dir.md) decision 3), and `archiwista serve` refuses to start when the folder of
`state.sqlite`, the state folder or the caches lie on a `cifs` or `smb3` mount without the option
`posix` (`local_state.share_problems`, `sqlite_on_share`).
The same file gives the table `gui`, the ecosystem's GUIs of the deployment
(`SharedSettings.gui`), which `archiwista serve` keeps in `app.state.gui` and
`GET /session` hands to the interface's menu „Aplikacje” ([A-ADR-054](decisions/0054-nogat-gui-kit.md)).
A project's data folder may overlap none of these directories (`AppPaths.own_dirs`: the data
directory, the local state, the producers' caches and the preview cache), and a job knows them
from its areas, its index and its preview cache (`JobSpec.app_paths`, no member of the job
protocol of its own); the own-data reader process gets `--data-dir` and `--state-dir`. Apart from these,
Archiwista writes **only** snapshots, the project file `archiwista-project.json`
with its area files in `areas/` and the exports `exports/<name>/` in the project
directory (0.5.0's names in a project not yet migrated, which `project migrate` renames;
[A-ADR-062](decisions/0062-english-project-folders.md)), on the command of a person with `project.write` ([A-ADR-049](decisions/0049-projects-in-archiwista.md)), and, when a
project is first loaded, the member `id` of its file with a copy of the file before it
([A-ADR-071](decisions/0071-a-stable-id-of-a-project.md)); the store remains unchanged.

| Path (`AppPaths`) | Contents | Rebuildable | Who writes |
|---|---|---|---|
| `config_file` = `config.toml` | `AppSettings`: port, offline mode, store and project directories, `own_data_dirs` (an exception to `<project directory>/data/`, or `dane/` in a project not yet migrated), `preview_cache_limit_gb` (20), the base maps (`basemaps`: ids of Nogat's catalogue, every entry by default; `basemap_mirrors`; `[[basemap_extra]]`), the download schedule (`[[schedule]]`, `[schedule_alert]`; [A-ADR-065](decisions/0065-download-schedule.md)), `default_store` and permissions; a retired `year_types` is ignored and a `basemaps` of tables read translated; never the default store or the project directory of `nogat.toml`, derived at each start ([A-ADR-066](decisions/0066-default-store-and-projects-from-nogat-toml.md)) | no (wizard, Settings or „Harmonogram”) | `SettingsService.update` and `modify` → `ConfigStore.save` |
| `index_file` = `index.sqlite` (+ `-wal`, `-shm`; in `state_home`) | index of stores, projects, own files, snapshots and areas, job history, kept plans, token hashes | yes, schema 1 rebuilt with a full scan, which loses the sessions, the job history, the areas and the kept plans | `IndexWriter`, `JobSupervisor`, `security.py` |
| `state_file` = `state.sqlite` | accounts, groups, roles, project access, passwords, each person's preferences, the action log, the feedback reports | **no** — the server's daily copy (`backup_dir`), `archiwista state backup`; `archiwista state export` without the feedback reports | `StateStore` |
| `backup_dir` = `<data_dir>/backup/archiwista/` of the deployment (`backup_home`; `<data_dir>/backup/` without it) | `state-YYYY-MM-DD.sqlite`: the daily copies of the state database, mode `0600`, kept 30 days by the date in their names; other files of the folder are never touched | the copies themselves | `StateBackups` (`archiwista serve`), `archiwista state backup` |
| `cache_dir` = `cache/<producer>/` (beside `previews/`, in `cache_home`) | plugin cache (`SourceContext.cache_dir`); Kartograf: `unit_extents.sqlite` (`UnitExtentCache`; the `unit_bboxes.sqlite` of 0.6.0 and older is deleted, [A-ADR-064](decisions/0064-map-extent-and-unit-outlines.md)) | yes, from the store's boundary packages and the network | adapter |
| `jobs_dir` = `jobs/` (in `state_home`) | `<id>.log` (stderr of the worker process), `owner-<pid>.lock` (job supervisor lock), `<id>.cancel` (a cancel request for the job's supervisor, [ADR-038](decisions/0038-job-controls.md)) | logs not needed for operation | `JobSupervisor`, worker processes |
| `logs_dir` = `logs/` (in `state_home`) | `access-`, `app-` and `lifecycle-YYYY-MM-DD.jsonl`: the server's logs, `nogat-log/1` ([A-ADR-057](decisions/0057-nogat-server-logs.md)) | not needed for operation; deleted 14 days after their date | the server's `ServerLog` (`server_logging`), job and render processes (`log_to_server`) |
| `schedule.reload` in the data directory | the request of `archiwista schedule reload` to a running server to read the file's schedule again ([A-ADR-065](decisions/0065-download-schedule.md)) | — | `archiwista schedule reload`; removed by the `DownloadScheduler` once it read the schedule |
| `areas_dir` = `areas/` | `<id>/area.*` (copy of the area file), `.incoming/<random>/` (file being read), `<id>.geojson` (the area as the GeoJSON a producer reads, `write_area_geojson`; never pruned) | load the file again | `AreaFiles` |
| `open-<random>.html` in the data directory | start page with the token address for the browser (`LaunchFile`, `0600` file) | — | `serve_main`; disappears after the token is used, after 10 min and on shutdown |
| `previews_dir` = `previews/` (in `cache_home`) | `cache.sqlite`, `objects/<key>/<renderer>-r<version>/`: detection, thumbnails, tiles, COG, copies for consistent SQLite reads; local LRU | yes | `PreviewCache`, `RenderPool`, `preview` job |
| `work_dir` = `work/` (in `state_home`) | private working directories of processes; cleaned up after shutdown or a crash | yes | `sandbox.process_work_dir`, readers and renderers |
| `<data folder>/.versions/` (`.wersje/` in a project not yet migrated; outside `AppPaths`) | full snapshots of files, `snapshot.json` (`migawka.json`) with `archiwista-snapshot/1` | **no** — moves with the project | `make_snapshot`, only on the command of an authorized person |

**Access permissions.** `private_directory` creates or restricts a directory to
`0700` (`PRIVATE_DIRECTORY_MODE`) — the state folder each time the index is opened, the
data directory each time the state database is opened, `jobs/`, `work/`, `areas/`,
`previews/` and the folder of the copies; `cli.main`, the worker process
and the area reader set `umask 077`. `archiwista doctor` warns when the
data directory or the state folder is open to other accounts. A project's directory is not local
data: `projects/files.py` gives what it writes there (the project file, the area
files, `areas/`, a new project's directories through
`make_project_directories`) and `projects/exports.py` an export and its ZIP the
permissions of their folder (`folder_permissions`, `give_permissions`; [A-ADR-058](decisions/0058-project-files-take-the-folders-permissions.md)).

**Settings.** `ConfigStore.load` reads TOML or returns default
values (a `derived` key is refused); `open_settings` and `load_settings`
(`default_store.py`) give the server and every command the settings in effect,
`config.in_effect`: the file's with the default store and project directory of
`nogat.toml` first, which `file_settings` leaves out of every save ([A-ADR-066](decisions/0066-default-store-and-projects-from-nogat-toml.md),
section 2.1); `SettingsService.update` validates the whole (`validate_settings`:
existence and readability of directories, plugin `probe` for a new or moved
directory by its kind (`probe_data` for a data root; a root of the other kind is refused
with the reason `wrong_root`, and the problem names its field, e.g.
`stores[0].obserwator_data`), `check_nesting` — no producer directory inside another one or
inside a store of any Nogat tool: the marker `kartograf-store.json`,
`obserwator-store.json`, `obserwator-data.json` or `koga-store.json` in a parent directory
or up to two levels below, no links, `sources/markers.py`, DEV-19.14), writes
atomically (`write_text_atomic`: temporary file, `fsync`, `os.replace`)
and notifies listeners (`SettingsService.subscribe`): the job supervisor synchronizes
the index stores (`sync_stores` with each store's `directory_paths()`, kept by field in
the JSON column `stores.roots`), the scheduler plans a full scan of the new store.
A store (`StoreConfig`) has a `kartograf` directory, an `obserwator` directory
(Obserwator's raw root) and an `obserwator_data` directory (its data root), at least
one of them (a missing one is `None`, which `dump_settings` does not write;
[A-ADR-056](decisions/0056-obserwator-raw-and-data-roots.md)). `directories()` gives the present ones as `StoreDirectory` (field,
producer, data root or not), `producers()` the producers that have one,
`producer_directories(p)` a producer's, `root_of(p, path)` the root an indexed path lies
in (by its first part, `sources.markers.directory_field`) and `roots()` the producers'
store roots, which their commands write (Obserwator's raw root only). The search
for markers covers only new or moved directories: an unchanged one is not
read, so an unplugged share does not block other changes. A scan and the
scheduler skip the directory of a source that is not available (`not_installed`,
`incompatible`, `error`; [SPEC 5.8](SPEC.md#58-sources-as-plugins-registration-installation-versions)) and leave its entry in the settings:
`run_scan` reports the notice `source_skipped`, and `ScanScheduler` does not
order a scan of a store with no available source.
`StoreConfig.kind` without a value is detected by `detect_store_kind` from
`/proc/self/mountinfo` (`SHARE_FILESYSTEMS`: `cifs`, `smb3`, `smbfs`, `nfs`,
`nfs4`). `StoreConfig.local_path` and `foreign_paths` translate paths between
computers through `path_aliases` ([SPEC 4.6](SPEC.md#46-working-on-an-smb-share)).

### 4.1 The `index.sqlite` index

A cache rebuilt from the producers' files ([A-ADR-002](DECISIONS.md#adr-002-source-of-truth-on-disk-local-index-as-a-cache)),
`index/schema.py`:

- **Schema version** `SCHEMA_VERSION` 1 in `PRAGMA user_version`: until the first
  release every format is version 1 (Nogat REL-1.4, ECO-072), and an index numbered
  before that (6 in release 0.2.0, up to 18) is rebuilt like one of any other version.
  Every open (`IndexWriter`, `IndexQueries`,
  `JobSupervisor` at its start, `serve`, `reindex`, `token`) calls `initialize`: a different version (older
  or newer) means a rebuild instead of a migration — all objects are dropped
  and created anew in a single transaction (`BEGIN IMMEDIATE`), which
  readers in other processes see either before or after; then `VACUUM`.
  A rebuilt index is empty and is filled by the next full scan;
  job history and unused one-time tokens disappear along with it.
  An index of version 1 written before an addition within version 1 (Nogat ECO-085: a
  column, a table or a wider constraint that older code never reads) is completed in
  place instead (`_ADDITIONS`, [A-ADR-059](decisions/0059-obserwator-3.2.0.md)): in one `BEGIN IMMEDIATE` transaction a column
  is added last with `ALTER TABLE`, a table is created, and a table whose constraint
  widens is renamed, created again from its statement and given the old rows, then the
  old one is dropped; everything the index holds stays, and `initialize` answers
  `completed` (then `current` on the next open). The additions of 0.4.0, in their order:
  `versions.tier`, `versions.publication`, `stations.groundwater_kind`, the table
  `skipped_series`, and `series_catalogs` rebuilt with the units `week` and `hour` in its
  `time_unit` check and the new last column `months`. Those of 0.7.0 ([A-ADR-064](decisions/0064-map-extent-and-unit-outlines.md)):
  `versions.outline_pending` and `version_shapes.display`. An addition may carry `then`,
  statements run once right after it on the rows of an index written before it; that of
  `outline_pending` marks every footprint of source `header` or `unit` as pending, so the
  next full scan asks for the boundary of each such file's unit. Those of 0.14.0
  ([A-ADR-076](decisions/0076-a-renamed-key-and-one-reading-again.md)): `stations.gauge_zero_vertical_crs`, `stations.vertical_crs` and the table
  `producer_readings`; a store without a record there is read whole by its next scan.
  `IndexUnsupportedError` is raised when SQLite is older than `MIN_SQLITE_VERSION`
  (3.35.0) or lacks FTS5, R*Tree or JSON functions.
- **Tables:** `index_info` (creation date, previous version, agent
  session generation), `stores` (key = `StoreConfig.id`, state `unknown` /
  `available` / `unavailable`, `indexed_at`), `segments`, `slots`,
  `versions` (with the `tier` and `publication` its sidecar records, `NULL` for none, and
  `outline_pending`, a footprint that waits for the boundary of its file's unit, [A-ADR-064](decisions/0064-map-extent-and-unit-outlines.md))
  with 1:1 `version_sidecars` (raw sidecar) and `version_shapes`
  (footprints that are not rectangles, native footprint, and `display`, the map's copy of an
  outline of more than 200 positions simplified within 0.0005°, which `GET /map/footprints`
  draws instead of `wgs84`), `observations` (the
  publication history of an IMGW slot: not a version and not a count), `footprints`
  (R*Tree of WGS84 rectangles, only versions with a footprint), `search` (FTS5, one row per
  slot, `unicode61 remove_diacritics 2`), `issues` (origin `scan`
  or `check`), `projects` (one per directory, with `access_key`, the directory after `realpath`,
  `stable_id`, the file's `id`, with `stable_id_at`, the `scanned_at` it was read at (`PROJECT_ACCESS_KEY`
  is the `id`, or the directory without one; an older Archiwista reads `access_key` alone), the file's name,
  description, `state` and `problem`, its area, its stamp and `layout`, the names of its
  folders, read again once when an earlier index left it `NULL`; the key is kept while
  the directory holds the file, and when the project of the same `id` is found elsewhere), `project_stores` (each producer's root as the file
  writes it, an empty text `''` for an entry without `root`, which the API answers as
  `null`, [A-ADR-066](decisions/0066-default-store-and-projects-from-nogat-toml.md); and the configured store it matches), `pin_groups` (name, origin,
  calls and selections,
  `state`, `closed_at`, `closed_by`, `pins_sha256` and `digest_state`: the recorded
  digest against `pins_digest` of the pins as read) and `pins` (by group, with the
  store, version, SHA-256, `calls` and who pinned it when),
  `version_calls` (the producer's call of a stored version, or its text of a
  `command_not_rebuildable` refusal, per store, version and producer version),
  `areas`, `availability` (the last `AvailabilityReport` of each area, producer
  and product as JSON, with `checked_at` and the id of the job that asked; an
  older report never replaces a newer one), `jobs`, `job_events`, `plans` (the
  `ActionPlan` of each call of a `check` job as JSON, keyed by the job and `call`, with its store and the producer's command
  line of the run; deleted with its job), `job_claims` (the positions to download
  each running planned download claimed, one claimant per store and path; deleted
  with its job's end), `station_catalogs` (the catalog version
  each provider's stations of a store were read from), `stations` (the stations
  of that version: identity store, provider and code as text; a point, or none
  with the catalog's reason; the hydrographic code indexed for a prefix range; a
  groundwater object's `groundwater_kind`, `bore` or `spring`),
  `station_points` (R*Tree of the located stations), `series_catalogs` (the series
  version each dataset's coverage of a store was read from, with the dataset's unit
  `day`, `week`, `month`, `half_year` or `hour`, kind of years, first year and known
  periods; of a series kept as one version per month the slot and version of its
  latest month and `months`, JSON `[[month, slot, version], …]` of every month read),
  `skipped_series` (a series slot whose current version the producer refused because
  the index knows no series of its unit, with that version), `station_series` (each
  variable of each station of that version: first and last date with a value, gaps and
  the station's own periods as JSON, accumulated sums, the series file; of an hourly
  series the starts of hours as UTC times `YYYY-MM-DDTHH:MM:SSZ`) and
  `series_years` (each year of a variable in both kinds of years: units, known
  units, units with a value; deleted with its variable), `session_tokens`, and the
  own data of projects (decision 8): `own_folders` (one per project, keyed by the
  project directory after `realpath`), `own_files`, `own_file_states` (at most 200
  per file), `snapshots` (the `.versions/` or `.wersje/` of a folder, named by `folder`, with the full document)
  and `own_problems`.
  Triggers delete `footprints`, `search` and `station_points` rows together with
  the version, the slot and the station.
- **Public keys** are the store identifier from the settings and the relative
  paths of slots and versions; numeric `id`s do not leave the index.
- **Connections** (`connect`): WAL, `synchronous = NORMAL`,
  `foreign_keys = ON`, `busy_timeout` 10 s, autocommit mode with explicit
  transactions. Writer: 32 MiB of page cache and `mmap` 256 MB, and
  `IndexWriter` adds `analysis_limit = 1000`
  and `wal_autocheckpoint = 8192`. Reader (`readonly=True`):
  `query_only`, 4 MiB of page cache, no `mmap` — the server keeps one
  connection per live thread (`ThreadReaders` of `IndexQueries` and
  `JobSupervisor`: in the thread's slot of a `threading.local`, closed when
  the thread ends), and each mapping would count the same pages in process
  memory. Every connection
  has the SQL function `casefold` (Python's `str.casefold`; SQLite's `lower`
  folds ASCII letters only), with which a station search compares names.
- **Manual rebuild:** `archiwista index build [--store ID]` — a full scan in the
  foreground as a regular job (section 5.1); deleting the index file
  yields an empty index filled by the scheduler.

### 4.2 The `state.sqlite` state database

A separate file in the data directory, apart from the index in the state folder
(`state/schema.py`), that no file on disk can rebuild ([A-ADR-029](DECISIONS.md#adr-029-store-write-role-and-project-sharing)): rebuilding the index does not touch it.

- **Schema version** `STATE_SCHEMA_VERSION` = number of `MIGRATIONS`, 2: version 1 is the
  whole schema of Nogat REL-1.4 (ECO-072), version 2 adds `project_ids` ([A-ADR-071](decisions/0071-a-stable-id-of-a-project.md)). A database numbered 5 (`RENUMBERED_VERSION`), the
  number of the same schema before the renumbering, is read as version 1 (`schema_version`,
  also by `read_users`) and brought up to date when it is opened. Before a migration of a
  database that holds data, `initialize` copies it, under the write lock, to
  `state-schema-<n>.sqlite` beside it (`migration_copy`, `0600`; a copy there stays, and one of
  another state gets the UTC time in its name).
  `initialize` runs the missing migrations in a single transaction and checks foreign
  keys; a database from a newer Archiwista (higher `user_version`) raises `StateError`,
  with no changes to the file. WAL, `synchronous = FULL`.
- **Tables:** `users` (with `sessions_revoked_at`, the time before which
  the account's sessions end), `groups`, `memberships`, `roles` (`admin`,
  `store_writer`), `project_acl` (key = the project's `id`, or its directory after `realpath`
  while its file has none, `owner`, `visibility`), `project_ids` (each `id` loaded, the
  `directory` it lies in and the `former_key` its entries had until `adopted_at`), `project_acl_entries` (person or group),
  `passwords` (an Argon2id hash per account, how and by whom it was set, the end of a
  temporary one; read only through `auth/passwords.py` and copied by the backup),
  `preferences` (a JSON document per account or `local`) and `action_log` ([A-ADR-047](decisions/0047-team-shared-work.md):
  when, who with the kind of actor, the session label and the client address, what and
  about what, the outcome `ok`/`denied`/`failed`, state before and after and details in
  JSON); the trigger `action_log_append_only` refuses every `UPDATE` of an entry,
  and only `StateStore.prune_actions` deletes entries. The indexes
  `action_log_target (target, at)` and `action_log_project
  (json_extract(details, '$.project'), at)` ([A-ADR-049](decisions/0049-projects-in-archiwista.md) decision 14) serve
  `StateStore.project_activity`, which reads a project's `project.*` entries, those from
  before its `id` by `former_key` and `adopted_at`, and the
  `job.*` entries of its jobs. `feedback` keeps the reports of „Zgłoś uwagę”
  (the text, an optional contact, the page, the browser, optional diagnostics as JSON,
  whether an administrator has read it and the account that sent it, `NULL` for the
  local owner; the limits of Hydrograf's table as checks; [SPEC 4.3](SPEC.md#43-local-index)).
- **Daily copy** ([A-ADR-067](decisions/0067-local-state-under-state-dir.md)): `state/backup.py` `StateBackups`, run by the
  `ScanScheduler`'s tick, copies the file with SQLite's online backup into
  `AppPaths.backup_dir` as `state-YYYY-MM-DD.sqlite` at the server's start when the newest copy
  is more than 24 hours old and after each 04:30 local time (`0600`, `PRAGMA quick_check`,
  `fsync`, rename), and deletes its own copies dated more than 30 days before; a failed copy is
  an error record and waits for the next 04:30. `archiwista state backup [--output PLIK]`
  writes one at once (`write_copy`).
- **Export:** `archiwista state export [--output PLIK]` writes a JSON
  document `archiwista-state/1` (`export_state`: one consistent snapshot,
  `dump_state`) with the password hashes, so the file gets mode `0600`;
  `archiwista state import --input-file PLIK` (`parse_state`, `import_state`,
  `StateStore.restore`) accepts only an empty database — restoring from a backup, not
  merging — and reads a copy written as `archiwista-state/2` as `/1`, and one written
  before v0.4 (`archiwista-state/1` with `permission_log`; its log becomes `ok`
  entries). The feedback reports are not in that document: a copy of the database
  file keeps them.

---

## 5. Flows

### 5.1 Full and incremental scan

```mermaid
sequenceDiagram
  participant T as ScanScheduler, POST scan or reindex
  participant J as JobSupervisor
  participant W as run_scan worker process
  participant R as archiwista-scan pool
  participant A as KartografAdapter
  participant K as Kartograf
  participant X as IndexWriter in the calling thread
  participant F as archiwista-footprint pool
  T->>J: submit scan, mode, segment, actor
  J->>J: conflict in the jobs table, queued row
  J->>W: JobSpec as a single JSON line on stdin
  W->>A: probe and segments
  A->>K: list_segments
  W->>X: write_segments, begin_pass
  W->>X: known_versions for the segment
  W->>A: partitions, share only
  A->>K: list_partitions
  W->>R: ScanScope, heaviest parts first
  R->>A: iter_entries, one generator per thread
  A->>K: iter_store with segment, partition and skip_versions
  R-->>W: batches of entries through a bounded queue
  W->>X: write_entries, 1000 entries or 1 s per transaction
  W->>F: needs_footprint
  F->>A: footprint without network
  F-->>W: footprints
  W->>X: write_footprints
  W->>A: probe again
  W->>X: finish_pass or abandon_pass
  W->>X: scan_projects after traversing the entire store
  W-->>J: progress, notice, result as JSON Lines
  J->>J: job_events, state succeeded or failed
```

**Who requests it.** `ScanScheduler` (executor `SCHEDULER`),
`POST /api/v1/stores/{store}/scan` (`ScanRequest`: `mode`, `segment`;
executor = session principal) or `archiwista index build` (`LOCAL_OWNER`) —
always through `JobSupervisor.submit("scan", …)` and a worker process.
`run_scan` loads the plugin registry in the worker process
(`load_registry(cache_dir=spec.cache_dir)`) and for each available producer
of the store (`StoreConfig.producers()`) calls `scan_store` with the mode,
segment and `on_event=emit.scan_event`. A job with a `segment` scans only the
owners of the segment: the producers whose description of the segment the
index holds (`IndexQueries.segment_producers`, the column `segments.producer`)
and, for a name the index does not know, the producers that scan by segments
(`SegmentedAdapter`, Kartograf), so a store of Kartograf alone works as
before. A producer that reads only a whole directory (Obserwator: `iter_store`
has no scope below the directory, and a pass per dataset would read the whole
store as many times as there are datasets) refuses: the job ends with the
error `unsupported` (`job.segment_scan_unsupported`) before anything is
scanned, and the segment is only a label for it.

**Course of `scan_store`:**

1. `_reachable_segments`: `probe` of the root (a state other than `available` →
   store unavailable, with the probe's `reason` and `hint`: `no_marker`,
   `unsupported_marker`, `foreign_store` or `not_a_store`, [ADR-031](decisions/0031-judge-the-store-marker-in-the-adapter.md) for Kartograf,
   ADR 0032 for Obserwator) and
   the list of segments (`SegmentedAdapter.segments` → `list_segments`, including
   unrecognised ones); segment descriptions go to the `segments` table
   (`describe_segment`). A producer without a list of segments but with a
   description (`SegmentDescriptionAdapter`, Obserwator: the segment is a
   dataset) is read as a whole (`scan_store` rejects `segment` for it as a
   `ValueError`, and `run_scan` refuses earlier), and the descriptions of the
   segments that its entries named (`_Totals.segments_seen`) are written at the
   end of the pass, before `finish_pass`.
2. `IndexWriter.begin_pass(store, producer, segment=…, full=…)` loads once the
   known versions, slots and problems of the scope. No segments while the index
   has entries means an empty mount point, that is, an unavailable store.
3. `IndexWriter.known_versions(segment)` returns a mapping of **version
   directory → file names** for "settled" directories: every known version in them
   is present with its metadata read and no problem lies in them.
   An incremental scan passes them in `ScanScope.known_versions`, and the
   Kartograf adapter hands them to `iter_store` as the `skip_versions` mapping:
   the listed files come back as `skipped` without metadata, and their directory is
   not listed again (cost 0 instead of a listing). Link sidecars
   (standard path, `full_sheet/`) are always read, because the current version
   follows from them (`SourceEntry.version_path`); the scan never calls
   `link_target`. A full scan passes no mapping and reads everything.
4. `_scopes` arranges the `iter_entries` calls: on a share each segment of a
   `PartitionedAdapter` is split into parts (`partitions` →
   `list_partitions`), in order from the heaviest (weight: known versions of the part,
   also for a full scan); a local disk reads whole segments in a single
   thread.
5. `_stream` in the calling thread writes batches (`write_entries`: entries,
   links, problems, `search` rows; an unchanged entry costs no
   write) and passes versions without a location (`BatchResult.needs_footprint`;
   in a full scan also those still without a footprint and those whose footprint waits for
   its unit's boundary, `outline_pending`) to the footprint pool, whose results
   are written by `write_footprints` — it does not overwrite an existing footprint, except a
   pending one by a footprint that no longer waits ([A-ADR-064](decisions/0064-map-extent-and-unit-outlines.md)). A footprint
   without the network uses the adapter's local memory of unit extents
   (`UnitExtentCache`) and the store's PRG or RUIAN country package through Kartograf; a
   failed one stays pending until the next scan
   (`ScanNotice` `footprints_failed`). After the last part of a segment,
   `ScanProgress` is emitted with the segment time (sum of the parts). A reading
   thread hands over no entry of a slot that its directory lists in a tree the
   path rule places in the producer's other directory (`_placement`, `_elsewhere`;
   a problem without a slot passes): it counts them by tree in `_ReadDone.left_out`,
   and after the pass the scan gives one `ScanNotice` `unknown_tree` per directory
   and tree ([A-ADR-063](decisions/0063-obserwator-catchments-and-profiles.md)). The pass goes on: such a tree is never a failure.
6. After the pass, `probe` again (a share unmounted midway yields empty
   listings without an error), then `finish_pass`: a complete pass (without
   units) marks unseen versions in its scope as "brak pliku" (file missing)
   with a date, a `full` pass removes versions already marked so earlier and still
   absent; both clear unseen links, resolve problems
   and remove empty slots, and a pass over the whole store also removes empty
   segments and sets `indexed_at` and the `available` state. A producer
   without links whose slots have their own key (`CurrentVersionAdapter`,
   Obserwator) is asked for the current version — `current_version(root,
   slot_key)` before the transaction, once per slot — of the slots the pass
   touched (a version written, back or gone, a problem found or resolved) and
   of those without a current version although the pass saw a version of them
   (an interrupted pass leaves such slots, and nothing else will touch them);
   a scan with no changes asks for nothing. The answer is written as
   `slots.current_path` only for a version the pass saw — one published after
   the listing is seen by the next scan — and no answer (a damaged version in
   the slot) clears the current version: an older one does not take its
   place. An unavailable store
   (`SourceUnavailableError`) or a producer error
   (`ProducerError`) ends the pass with `abandon_pass` — nothing is
   marked — and an unavailable store gets the state `unavailable` with a description.
7. After a pass over the whole store of a producer with station catalogs
   (`StationCatalogAdapter`, Obserwator), outside the pass's transaction,
   `_index_stations` finds each provider's catalog among the producer's keyed
   slots (`keyed_slots`, `station_catalog(slot_key)`) and reads its current
   version with `read_stations` when it is not the version its rows came from
   (`station_catalogs`; a full scan reads every catalog again); the provider's
   rows and points are replaced in one transaction (`replace_stations`). A
   provider whose catalog has no current version has no stations
   (`drop_stations`); a version the producer refuses (`ProducerError`) leaves it
   none too, with `ScanNotice` `stations_unreadable`, and a catalog the system
   cannot read (`SourceUnavailableError`) makes the store `unavailable`.
   Then, for a producer with series of stations (`SeriesIndexAdapter`,
   Obserwator), `_index_series` finds each dataset's series the same way
   (`series_dataset(slot_key)`) and reads its current version with
   `read_series_index` (the `series.json` listing, never a series file) when it
   is not the version its rows came from (`series_catalogs`); `replace_series`
   replaces the dataset's rows in one transaction and computes each year of
   each variable on the way (`index/series.py`: in units of the series, the
   known units within the station's own periods or else the version's, those
   with a value from the gap lists). A series kept as one version per calendar month
   (Obserwator's hourly series, slots `series:<key>:<YYYY-MM>`) is one series of its
   dataset: the slots are grouped by dataset, every month is read again when the version
   of any month is new (`SeriesCatalogRecord.parts` against the current versions), and
   `_write_series` joins them with `join_months` (the union of the months' periods; a
   station's known periods its own, else its month's, and a month without the station
   known for it only when that month's stations have no periods of their own, a
   country-wide source; values, gaps across the months' boundaries, summed counts; the
   station's file of its latest month) and records the slot and version of the latest
   month with `months`. A dataset whose series has no current version has no coverage
   (`drop_series`); a refused version (`ProducerError`) leaves it none, with
   `ScanNotice` `series_unreadable`, and a refused month is left out, the dataset
   dropped only when no month is left. A series of a unit the index does not know
   (`UnsupportedError`, reason `series_unit`, raised by the adapter before it reads
   the file) has no coverage and its slots are recorded in `skipped_series`
   (`replace_skipped_series`); its versions stay listed, and the scan gives one warning
   `series_skipped` per dataset when the version of one of its slots is new to that
   record, or on a full scan (Nogat ECO-085, [A-ADR-059](decisions/0059-obserwator-3.2.0.md)).
8. After a pass over the whole store (without `segment`), `scan_projects` discovers
   `archiwista-project.json` down to depth `MAX_PROJECT_DEPTH` (4) in `project_dirs`
   (never in hidden directories or a store's directory; a file linked out of the
   project directory is an invalid project, never read), reads the new or changed
   ones (`project_stamps`: the file's time and size; a project whose store matches no
   configured one or whose area was not used is read on every pass) with
   `read_project_json` and `parse_document`, matches each producer's root by path or
   `StoreConfig.local_path`, reads the area file into `areas` through the Kartograf
   adapter as `GeoAdapter` and writes the project (`write_project`: its stores,
   groups and pins replaced; an invalid or newer file with its problem only); a file
   that is gone removes its project (`remove_projects`); a directory that cannot be
   read keeps its projects. No producer's adapter takes part.
   A file without `id` gets one before it is indexed (`give_project_id`), the state database
   then learns the `id` and its directory (`learn_projects`, `StateStore.adopt_project`), and
   last the index row names the project by it; so the access entry applies at every moment
   ([A-ADR-071](decisions/0071-a-stable-id-of-a-project.md)). `serve` runs `learn_projects` at its start too, for a state database put back from a
   copy. A project whose file cannot be written keeps its directory as its key and is
   read on every pass.

**Full daily scan.** An incremental scan trusts known version directories, so
a file removed or added inside such a directory is seen only by a full
scan. `plan_scans` chooses the `full` mode when the store has had no successful
full scan or `full_scan_interval_h` (24 h by default) has passed since the last one;
the time of the last one (`StoreIndexState.full_scan_at`) is shown by
`/health`, the "Magazyn" (Store) view and `archiwista status`.

**Scheduler (`ScanScheduler`, `plan_scans`).** Every `TICK_S` (60 s):
a store whose last scan ended more than `STARTUP_STALE` (15 min)
before the server started, or never, gets a scan immediately; then the next
interval after the end of the last scan, for any store that would not otherwise be requested —
`scan_interval_s`: 5 min on a local disk, 15 min on a share. A store
with a job writing the index is skipped. An `unavailable` store is only
probed, and scanned when the probe finds it and its directory is not
an empty mount point (`store_unreachable`). A store added or
moved in settings gets a full scan immediately. The data folders of every project
get an `own_scan` the same way (`plan_own_scan`, every `scan_interval_local_min`),
and with `preview_warm_after_scan` a store whose scan indexed new versions gets a
`preview_warm` job of them ([ADR-041](decisions/0041-preview-warm-up.md)). Once an hour
(`PRUNE_INTERVAL`) the tick prunes the job history (`JobSupervisor.prune`) and the
action log entries older than `action_log_retention_days`
(`StateStore.prune_actions`, logged as `log.prune`).

**Related jobs.** `footprints` (`POST …/footprints`, refused in offline
mode): `entries_without_footprint` (versions without a location, and those marked
`outline_pending`) → `footprint(entry, network=True)` in batches, written by
`write_footprints`, the memory of unit extents topped up from the network.
`link_check` (`POST …/link-check` with `slot`): `confirm_link` →
`link_target` (KA-5; on a share it may read the whole file and compute
SHA-256); a mismatch records a `link_mismatch` problem of origin `check`
(`record_issue`), which a scan does not remove, and only a matching result of
a later check removes it (`clear_issue`).

### 5.2 View refresh

An on-demand refresh is performed by `GET /api/v1/local-coverage?area_id&product&store[&segment]`
(`read_local_coverage`) in the server process:

1. The area from the index, the units from slots whose footprint intersects the rectangle
   of the area (`IndexQueries.slots_in_bbox`). Above
   `REFRESH_VIEW_MAX_UNITS` (500) — the answer comes from the index
   with `stale_reason` = `too_many_slots`.
2. One `IndexWriter`, for each segment `refresh_view` with the units
   and `known_slots` of the view's slots, within a total budget of `REFRESH_TIMEOUT_S`
   (10 s, passed as `timeout_s`):
   units in disjoint, contiguous batches (`_unit_batches`, one per
   thread); known version directories of the view's slots and of their neighbours from the same
   directory (`IndexWriter.slots_beside`) are neither read nor listed.
   The pass covers only the slots for which the producer returned entries:
   it adds their new versions and links and marks their unseen versions
   "brak pliku" (file missing); a slot without entries is left for the next scan.
   A timeout (`TimeoutError`, nothing written) yields
   `refresh_timeout`, an unavailable store — `store_unavailable`.
3. `IndexQueries.local_coverage` → `measure_coverage`: the area of the union of footprints
   of current versions intersected with the area, computed with shapely in the country's
   planar system (`PLANAR_CRS`: PL → EPSG:2180, CZ → EPSG:5514) after
   densifying edges and transforming with the producer's pinned operation
   (`GeoAdapter.transformer` → `pinned_transform`); a native footprint in the
   target system is not transformed. Result: `AreaCoverage` with `CountryCoverage`
   (`ratio`, `percent`, the label "lokalnie N% obszaru").

### 5.3 HTTP request lifecycle

Outside the application `serve_main` puts Nogat's `AccessLog` (`nogat_logging.py`,
[A-ADR-057](decisions/0057-nogat-server-logs.md)): it gives each request a random id it never sends and writes the request's
access record after its last byte, so the refusals of the layers below are logged too;
the interface's files and map tiles answered below 400 are not (`ACCESS_QUIET`).
The outermost layer of the application is `LanguageMiddleware` (`api/language.py`): from the
`Accept-Language` header (`language_of`: Polish when it has the highest weight,
otherwise English, also when there is no header) it sets the language of the message catalog
(`messages.language`) for the duration of the whole request, so the refusals of
`SecurityMiddleware` and the texts of the response models are also produced in this language, and
JSON responses, problems and event streams under `/api/v1` (except
`openapi.json`) get `Content-Language` and `Vary: Accept-Language`.

The order of checks in `SecurityMiddleware` (described in its docstring; this is the state
of the code):

0. **Transport of team mode** (`transport_rejection`, [ADR-046](decisions/0046-team-sign-in-sessions-and-tls.md)): without TLS in the
   server only a peer in `trusted_proxies` may connect (`403 proxy_required`); a
   request is over TLS when its connection is, or when a trusted peer's last
   `X-Forwarded-Proto` is `https` (`403 tls_required`). Local mode skips this.
1. **Response headers** computed at the start of the request: CSP from the current
   settings (`csp_header`; under `/api/v1/docs` and `/api/docs` `DOCS_CSP`), `Referrer-Policy: no-referrer`,
   `X-Content-Type-Options: nosniff`, in team mode
   `Strict-Transport-Security: max-age=31536000`, and for `/api/v1/session*` and
   `/api/v1/admin/*` `Cache-Control: no-store`; every response gets them, including a refusal.
2. **`Host`** must be one of `Transport.hosts`: in local mode `allowed_hosts(port)`
   (`127.0.0.1:<port>`, `localhost:<port>`), in team mode the host of `origin`
   (`origin_hosts`) → otherwise `403 invalid_host` (protection against DNS
   rebinding). `X-Forwarded-Host` is never read.
3. **`Origin` and `Sec-Fetch-Site`** (`origin_rejection`): a present `Origin`
   must be `http://<host>` (in team mode the team's `origin`); with `Sec-Fetch-Site` a read passes only
   from `same-origin` or `none`, or as a top-level navigation from another site
   (`Sec-Fetch-Mode: navigate`, `Sec-Fetch-Dest: document` or none) outside `/api`;
   a state change only from `same-origin`
   and with `Origin` → otherwise `403 csrf_rejected`. A client without these headers
   (curl, an agent script) passes on.
4. Paths outside `/api` (`/`, `/guide`, `/instrukcja`, `/static/…`, `/health`) and public requests
   (`POST /api/v1/session`, `POST /api/v1/session/login`, `POST /api/v1/session/proxy`,
   `GET /api/v1/session/methods`, `GET /api/v1/server`, the files and redirects of the API page `/api/v1/docs/` and of `/api/docs`) end the
   session check here.
5. **Session:** the `archiwista_session` cookie (`__Host-archiwista_session` in team
   mode) in `SessionStore` → otherwise `401 session_required`; a session signed in
   through the proxy also needs a trusted proxy naming the same person
   (`named_by_proxy`), else the session ends → `401 session_required`.
6. **CSRF token:** `X-Archiwista-CSRF` equal to the session token in **every**
   `/api` request, including a read (`csrf_rejection`, comparison with
   `hmac.compare_digest`) → otherwise `403 csrf_rejected`.
7. **Principal:** `session_principals` reads the roles
   and groups from the state database on every request (`session_principal`); a disabled or deleted account,
   a session whose credential (sign-in or one-time token, `Session.issued_at`) is older
   than its account's `sessions_revoked_at` (`StateStore.revoke_sessions`, also written
   by another process such as the command line) and an agent session from before
   `revoke_agent_sessions` (a different generation in `index_info`) end the session
   → `401 session_required`. A session of a temporary password reaches only the
   routes of `PASSWORD_CHANGE_ROUTES` → otherwise `403 password_change_required`.
   A request that has passed these checks moves the end of
   the session forward and records it as its last request (`SessionStore.extend`).
8. **Body limit** (`body_limit`, only after the header checks, so the body
   of a request without a session is not read): 4 KiB for `/api/v1/session`,
   16 KiB for `/api/v1/session/login`, 16 MiB for the pins of a set, 1 MiB for the others, `POST /api/v1/areas`
   reads the body itself with its own limit; a declared `Content-Length` over the
   limit is refused before reading → `400 request_too_large`.
9. The session and principal go into `request.state`; the route takes them through
   `require_session` / `current_principal`, and the projects visible to the
   principal through `visible_projects` (`Authorizer.visible_projects`,
   section 7), which it passes to queries and services.
10. Service errors are converted into RFC 9457 problems by `install_error_handlers`
    (`describe`: exception → `Problem` with a stable `code` from the registry;
    `problem_body` renders `title`, `detail`, `hint`, the texts in `details`
    and `errors[]` in the language of the request, `Problem.localized`).

Step 6 has two exceptions. The first ([ADR-047](decisions/0047-team-shared-work.md) decision 5, `file_link`): a `GET` or `HEAD` of a
file download (`…/versions/{version}/file`, `…/files/{file_id}/file`,
`…/snapshots/{label}/file`, a project export's `…/exports/{name}/zip`) without
`X-Archiwista-CSRF` passes with the session cookie when `Sec-Fetch-Site` is
`same-origin` (a link of the interface) or `none` (an address typed in): a link
cannot send the header, and step 3 refuses the other sites. A request with the
header, or without fetch metadata, keeps step 6. The other (`cookie_read`, [ADR-046](decisions/0046-team-sign-in-sessions-and-tls.md)
erratum 4): `GET /api/v1/openapi.json` passes with the session cookie alone, as the API page
reads it; step 3 still refuses another site.

A session starts with a one-time token: `archiwista serve` issues a
startup token (`issue_one_time_token(…, "startup", minted_by=LOCAL_OWNER)`,
128 bits, valid for 10 min), and only its SHA-256 hash stays in the index
(`session_tokens`). The address `<origin>/#token=…` (`fragment_url(origin, token)`:
`http://127.0.0.1:<port>` in local mode, the team's `origin` in team mode) carries the
token in the fragment, which does not reach the server,
the log or `Referer`; the browser opened by `archiwista serve`
gets it through the private `LaunchFile` file (`open_in_browser`), not through the
command line, and `archiwista serve` prints it only on a terminal (`isatty`), never
into a service's journal. `startSession` from `api.js` (called by `main.js`) removes the
token from the address (`history.replaceState`) and exchanges it
(`POST /api/v1/session` → `redeem_one_time_token`, once only, before
expiry). The response sets the session cookie (`HttpOnly`,
`SameSite=Strict`, `Path=/`) and returns `csrf_token`, which the interface keeps
in `sessionStorage`. A new session ends the one whose cookie the request carried
(`SessionStore.create(…, replaces=…)`), so no session id outlives a sign-in. A
`Session` keeps how it started (`method`: `startup`, `token`, `password`, `proxy`),
when its credential was issued (`issued_at`, to the microsecond), the client address,
the `User-Agent` (at most 200 characters) and its last request. Sessions live in
server memory: in local mode they end after 24 h without requests
(`SESSION_IDLE_TIMEOUT`); in team mode after 8 h without requests
(`TEAM_IDLE_TIMEOUT`) and 7 days after their start at the latest (`TEAM_MAX_AGE`); an
agent session lasts at most 12 h in both (`AGENT_SESSION_MAX_AGE`); a server restart
ends all of them.

### 5.4 Job lifecycle and SSE

1. **Submission** — `JobSupervisor.submit(kind, *, store, params, actor)`:
   unknown store → `NotFoundError` (`404`), bad parameters → `ValueError`,
   network job in offline mode → `OfflineModeError`
   (`409 offline_mode`, nothing stored), a running job writing the index
   of the store (including one from another process) → `JobConflictError` (`409 conflict`
   with `job`). Otherwise a `jobs` row (`id`, `kind`, `actor`, `actor_kind`,
   `session`, `params`, `pid` of the supervisor) and a `state` event = `queued`.
   The route answers `202` with `JobDetail` and `Location: /api/v1/jobs/{id}`.
2. **Start**, when there is room: at most `default_max_jobs()` processes
   (half of the processors, at least 2) and `MAX_NETWORK_JOBS` (2) network
   jobs, of them at most `network_jobs_per_person` of one person ([ADR-047](decisions/0047-team-shared-work.md));
   the rest wait in the queue. Before the start the supervisor reconciles
   the index stores with the settings (`sync_stores`), launches the
   worker process in its own process group, writes `encode_spec(JobSpec)` (with
   `PROTOCOL_VERSION`, the settings from the moment of the start, the path of the index
   and of the cache) and sets `running`. A `download` with `plan_job` claims, in
   the transaction that sets `running` (`BEGIN IMMEDIATE`, so two processes never
   claim one position), the positions to download of its kept plans that no live
   active job of the store holds (`job_claims`); the worker gets them as
   `JobSpec.claimed` and the others as `taken` (holder's job and actor), runs each
   plan narrowed to them (`ActionAdapter.narrow`) and ends `partial` when some were
   taken (ADR-047). The claims go when the job ends (`_finish`, `_finish_row`) and,
   at every start (`prune`), those of jobs no longer active. A `download` without
   a plan of a call a running download of this supervisor runs stays in the queue
   until that one ends, with one notice `waiting_for_job`.
3. **Progress** — the reader thread decodes lines (`decode_message`):
   `progress` (`current`, `total`; a scan also `segment`, `entries`; footprints
   `written`, `failed`) and `notice` (`level`, `code`, `message` in Polish:
   text stored at the moment of the event, `STORED_LANG`)
   are stored as numbered `job_events` (`seq` from 1) and passed to listeners;
   `result` or `error` is remembered.
4. **End** — the outcome of the process (`_outcome`): `result` → `succeeded`;
   cancellation → `cancelled`; server stop → `interrupted`; an `error`
   message → `failed` with its code; exit code 130 (`INTERRUPTED_EXIT`) or
   SIGINT → `interrupted`; any other termination → `failed` with the code
   `internal_error` and the reason `worker_crashed` (the signal or exit code
   and the log path). The job `error` (`JobError`) is described like a
   request problem: `code` from the Nogat error registry, `detail`, `hint`
   and `details` with the cause in `reason` (`worker_crashed`, `interrupted`,
   `offline_mode`, `snapshot_blocked`...); the worker reports an `ArchiwistaError`
   through `describe`, so the request problem and the job error agree on
   the cause. `detail` and `hint` keep the key and values of the message (`key`,
   `values`, `hint_key`, `hint_values` next to the Polish text), because the job
   ends in another process and may be read in another language:
   `JobError.localized` renders them in the language of the request on read
   (`JobDetail.of`, the final `state` event of the stream); texts in `details`
   and `result` stay Polish. The final `state` event carries `result`
   or `error`.
   A job row from 0.2.x (an old job code, without `details`) is read
   with the code from the registry at every read (`JobError.from_json`) and is not
   rewritten.
5. **Interruption** — cancellation (`cancel`: `POST /jobs/{job_id}/cancel` and
   `archiwista jobs cancel` through `services/jobs.py`, Ctrl+C in foreground
   commands, removing the store from the settings; a job of another
   supervisor, also of another process, through the request file
   `<jobs>/<id>.cancel` that its supervisor's thread carries out every
   `CANCEL_POLL_S`, [ADR-038](decisions/0038-job-controls.md))
   and server stop (`close`) send SIGINT (Windows:
   `CTRL_BREAK_EVENT`) and kill the process after 30 s; a scan then abandons
   the run. A worker process whose supervisor has disappeared (end of stdin)
   interrupts itself. The first interruption starts a `faulthandler`
   timer in the worker process (`_handle_interrupts`, `STOP_TIMEOUT_S` from
   `jobs/protocol.py`): after 30 s the process writes the thread stacks to the job
   log and exits with status 1, also when it waits in the exit procedure
   or nobody can kill it any more (the timer runs in C, so a
   lock held by Python code does not stop it; after an interruption at a bad moment
   `coverage` tracing leaves such a lock). The timer does not cover an interruption
   that arrives before the worker process imports the modules and sets up the handling:
   the supervisor kills such a process. A job without a live supervisor (the lock
   `owner-<pid>.lock` released by the system) gets `interrupted` at the
   nearest encounter: `recover` at supervisor start and at each tick of the
   scheduler, or `submit` of a job writing the index of the same store; `recover`
   takes the index's write lock only when it finds such a job, so a scan writing
   the index does not hold up the scheduler's planning. At supervisor start
   the upkeep that writes the index (`prune`, the stores of the settings,
   `recover`) is left for its next turn while another process holds the write
   lock past the busy timeout, so `archiwista jobs list|show|log|plan` read during
   a scan (E2-06). A running job's event that another process's write lock refuses
   past the busy timeout is tried again every `BUSY_RETRY_S` (1 s), with the
   supervisor's lock free in between, for up to `EVENT_BUSY_S` (5 min), then left
   out, while the worker's output is read on: a worker never waits on a full pipe
   for a supervisor that stopped reading it. The end of a job is tried until it is
   written, and a worker whose output can no longer be followed is killed (0.8.2).
6. **History** — `prune` at start and from the scheduler: finished jobs
   and logs of 90 days (`LOG_MAX_AGE`; the last job of each store
   and kind stays), logs together at most 1 GB, routine scans
   (incremental from the scheduler, successful, without changes) and routine
   `own_scan` runs after 48 h
   (`ROUTINE_SCAN_MAX_AGE`), the cancel requests of jobs that are not active.
7. **Retry and log** (`services/jobs.py`, [ADR-038](decisions/0038-job-controls.md)) — `retry` submits the kind,
   store and parameters of a job that did not succeed again as a new job of
   the principal (a download asks `store.write` again, with its `pin` also
   `project.write`, a snapshot `project.write`, a project's repin or restore both
   through `services/project_jobs.require`, [ADR-040](decisions/0040-project-jobs.md)); `log` reads the end of
   `<jobs>/<id>.log` (`LogTail`, the last MiB) for a principal who sees the
   whole job (`sees_whole`).

**SSE through `fetch`.** `GET /api/v1/jobs/{job_id}/events` (`job_event_stream`)
sends messages `id: <seq>`, `event: progress|notice|state`, `data:`
(JSON in one line, `sse_message`). The source is the index: the supervisor's
listener only wakes the stream, and after every second of silence
(`POLL_INTERVAL_S`) the stream reads the index itself, so jobs of another
process (`archiwista index build`) are visible too. Resumption after `Last-Event-ID`; the stream
ends with the final `state`; a job finished without new events → `204`;
a `: keepalive` comment after 15 s of silence. `JobStreams` ends the open
streams before Uvicorn starts waiting for connections on stop
(`AppServer(…, on_stop=…)`). The interface does not use `EventSource`, because it
cannot send the `X-Archiwista-CSRF` header: `watchJob` in `web/src/api.js`
reads the stream through `fetch`, parses it with the `eventMessages` generator
and after a break resumes with `Last-Event-ID`.

### 5.5 Loading an area

`POST /api/v1/areas` (`create_area`; with CSRF, response `201`
with `Location`):

- **GeoJSON in WGS84** (`application/json`, `AreaInput`: `geometry`, `name`,
  `source` = `drawn` / `view` / `sheet`) → `save_area` →
  `area_from_geometry`: validation `require_wgs84_area`, repair
  `make_valid` (never simplification), countries from `GeoAdapter.countries`, area
  in km² in the planar system of the first country in the order of `PLANAR_CRS`
  (`area_crs`), total edge length limited by `AREA_MAX_LENGTH_DEG` →
  `IndexWriter.write_area`.
- **File** (any other content type, raw bytes; parameters `name`, `layer`)
  → `save_area_file`:
  1. content over `AREA_BODY_LIMIT_BYTES` (50 MB) → `400 area_too_large`
     (`check_body_size`);
  2. `read_area_file` writes the content under a random name in
     `areas/.incoming/<random>/upload` (the client's path is never
     opened) and runs `AREA_READER_COMMAND` in the environment
     `sandbox.untrusted_env`: without GDAL/PROJ network, without proxy and credentials,
     with `GDAL_PAM_ENABLED=NO` and `GDAL_DISABLE_READDIR_ON_OPEN=EMPTY_DIR`;
     after 30 s the process is killed (`500 area_unreadable`, code `data_error`);
  3. `area_reader.read_area` recognises the format by content (GeoJSON,
     GeoPackage, ZIP with one Shapefile), checks the archive before
     unpacking (`MAX_MEMBERS` members, together ≤ `UNPACKED_LIMIT_BYTES`
     = 200 MB according to the headers, nothing outside the directory, no links or encryption),
     in GeoJSON accepts only `crs` of type `name` (GDAL would fetch `link`/`url`
     over HTTP), merges polygons (≤ `MAX_VERTICES` = 100,000, otherwise
     `400 area_too_complex`) and returns one JSON line: `geometry`, `crs`,
     `format`, `layer`, `features`, `vertices` or a refusal with `layers` to
     choose from;
  4. `area_from_file` converts the geometry to WGS84 with the pinned operation
     of the producer after densifying the edges (`SEGMENT_DEGREES`,
     `SEGMENT_METRES`), then as for GeoJSON;
  5. `keep_copy` moves the copy to `areas/<id>/` (`area.geojson`,
     `area.gpkg` or the Shapefile parts `area.*`); on error
     `discard_copy`.
- **Identifier** `area_id`: 16 characters of the SHA-256 of the canonical GeoJSON —
  the same geometry always has the same id. Copies older than
  `AREA_COPY_MAX_AGE` (7 days) are removed by `prune_area_copies` at application
  start; the area stays in the index.

### 5.6 Preview and local layers

`refs.py:ObjectResolver` turns `version:`, `file:` or `snapshot:`
into a source after checking the root, the current file identity and the visibility
of the project (`404` when not visible). `PreviewService` asks
`PreviewCache` for the object by content identity, rendering metadata
and renderer version. On a miss `RenderPool` hands the request over to the
`previews.worker` process, with limits on queue, time and memory; a
process that crashed without an answer leaves nothing in the cache.
Renderers recognise the file kind; without a preview `PreviewInfo.reason`
gives a code, a Polish description and a recommendation. Build (`POST …/preview`) creates a `preview`
job and a local COG when the source needs one; it first probes again
(`RenderPool` `retry`) a file kept as `unreadable` or `unsupported_format`.
`GET /local-layers`
(`read_local_layers`) collects versions for a year or a campaign, and
`layer_thumbnail` and `layer_tile` compose their images in the rendering
process. Images from `/api/v1` require CSRF also on read.
`version:` uses a private long HTTP cache; own files
and snapshots with `ETag` check visibility at every reuse.

### 5.7 Own scan, snapshot, comparison

`run_own_scan` → `scan_own_data` checks the project folder: by default `data/` in the
project directory (`dane/` in a project not yet migrated, else the other one when only that
exists; `project_layout.default_data_dir`), and the administrator sets an exceptional folder from `AppSettings.own_data_dirs`.
The scan reads the snapshots under `.versions/` and `.wersje/` with either document, the
project's own folder first.
`OwnReader` reads files in-process with limits,
indexes extents, content and the change state since the last snapshot; it does not modify
source files. For GeoPackage, `consistent_sqlite_read` takes a consistent
view of the data even when an editor is open and with WAL files. A scan that ends
at the limit does not mark unvisited files as missing.
`check_snapshot` gives the plan and the reason for a block without writing;
`start_snapshot` requires `project.write`, and `run_snapshot` → `make_snapshot` copies a consistent
set (SQLite backup or the files of a set) to a private
temporary directory, verifies checksums and publishes atomically by renaming
into the `.versions/` of the project's layout (`.wersje/` in a project not yet migrated; a
label free under both). The same content hash does not create a second version.
`services.compare:compare` reads two visible `ref`s and compares the metadata
and the layer schema, not object differences.

---

## 6. Security

Threat model and decisions: [SPEC 10](SPEC.md#10-security) ([`SPEC.md`](SPEC.md)), [A-ADR-012](DECISIONS.md#adr-012-protecting-local-mode)
with errata. State of the code in brief:

- **Where it listens.** `serve_main` asks `team_refusal` before it creates or binds
  anything (exit code 2, `validation_error` with a reason and a hint): local mode
  listens on `127.0.0.1` only (`host_refused`); team mode (the table `[team]`,
  [ADR-046](decisions/0046-team-sign-in-sessions-and-tls.md)) on an IP address with TLS in the server, whose files `tls_problem` loads
  as a pair (`tls_unusable`, also for an encrypted key), or else behind
  `trusted_proxies` (`tls_required` without them) on a specific address
  (`proxy_bind_wildcard`), a loopback one when every proxy is one
  (`proxy_bind_not_loopback`). The socket is created by `bind_address` (IPv4 or
  IPv6); Uvicorn runs without `proxy_headers` and without the `Server` header, and
  TLS in the server is the context of `tls_context` (TLS 1.2 or newer; in TLS 1.2
  ECDHE with AEAD ciphers only, `TLS_CIPHERS`), which `tls_problem` loads too.
  Once the state database is open, team mode also needs an enabled administrator
  who can sign in, with a password that has not expired or through the proxy of
  `proxy_user_header` (`admin_refusal`, `team_no_admin`), before the port is bound.
- **Check of every request** — `SecurityMiddleware` (section 5.3):
  `Host`, `Origin`/`Sec-Fetch-Site`, session, CSRF token in every `/api`
  request but a read of the OpenAPI document (the browser sends the cookie to every port of
  the host, so it never works alone in anything else), principal from the state database, content limit. No
  CORS headers.
- **One-time tokens** of 128 bits, only the SHA-256 hash in the index:
  startup 10 min, agent 5 min (`TOKEN_TTL`); issued by
  `archiwista token create` or `POST /api/v1/session/tokens` — not by an agent session
  (`403 permission_denied`). `archiwista token create --revoke-all`
  (`revoke_agent_sessions`) ends all agent sessions, including those of a
  running server, and invalidates unused agent tokens.
- **Response headers** — CSP from the current settings (`csp_header`):

    ```
  default-src 'self'; script-src 'self'; style-src 'self'; worker-src 'self';
  img-src 'self' data: blob: <P>; connect-src 'self' <P>; font-src 'self';
  object-src 'none'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'
  ```

  where `<P>` is `AppSettings.basemap_origins()`: the origins of the base maps the map offers
  (the allowed entries of Nogat's catalogue, a copy of `basemap_mirrors` in its entry's place,
  the own base maps of `basemap_extra`; [A-ADR-061](decisions/0061-nogat-shared-base-maps.md)), each once, none with `offline = true` and
  never a scheme source; plus `Referrer-Policy: no-referrer`
  and `X-Content-Type-Options: nosniff`. The API page's paths (`/api/v1/docs`, `/api/docs`,
  Nogat AGI-6.12) get `DOCS_CSP` instead, which names no other origin: `default-src 'self';
  object-src 'none'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'`.
- **Paths.** Files are designated by an identifier from the index, never by a path
  from the client: `resolve_indexed_path` resolves a relative path in the root
  of the store or project and rejects leaving it, including via a
  symbolic link (`PathOutsideRootError` →
  `403 path_outside_root`); `indexed_path` builds a "copyable" path without
  touching the disk.
- **Demo mode** ([A-ADR-073](decisions/0073-the-demo-mode.md)): the only mode without a session. What it may show is a list,
  never a list of exceptions: a new route, query parameter, field or index column is absent
  until `demo/shown.py` or `index/demo.py` names it, and `tests/unit/test_demo_mode.py` fails
  for a route nobody decided. `_serve_demo` starts neither supervisor nor schedulers; its
  `RenderPool` has one process and a `RenderBudget`.
- **File download** ([ADR-047](decisions/0047-team-shared-work.md) decision 5, `api/files.py`): only a file the index
  knows and the session sees, resolved as for a preview (`ObjectResolver`), never
  a listing; an attachment, never inline (a PDF neither), with `Cache-Control:
  private, no-store`; at most two streams per person at once (`FileStreams`).
- **Untrusted files:** `sandbox.untrusted_env`, explicit drivers
  (`formats.py`), `GDAL_DISABLE_READDIR_ON_OPEN=EMPTY_DIR` and
  `GDAL_PAM_ENABLED=NO` protect against the network, implicitly attached files
  and writing next to the source. Area files, previews and own data are read by
  processes with time and memory limits; `ObjectResolver` checks the root
  and the project visibility before reaching into the shared cache for content.
- **Logs** (Nogat DEV-12.4 to DEV-12.9, [A-ADR-057](decisions/0057-nogat-server-logs.md)). The access log holds no client
  address, cookie, header or body, the User-Agent only as its class (`agent`); a
  query keeps the names of credentials and personal parameters (`token`, `key`, `q`…
  of `REDACTED`) without their values, and a token in the fragment never reaches the
  server. The record `start` names the origin, never the startup token; an IP address
  in a message or a traceback is written `[ip]`. Uvicorn keeps no log of its own.
- **Local data** is private (`0700`, `umask 077`, section 4); UI libraries
  are bundled with SHA-256 checksums, and the API page's kit files are pinned by theirs (section 9).

---

## 7. Permissions

Model from [A-ADR-029](DECISIONS.md#adr-029-store-write-role-and-project-sharing) ([SPEC 10.2](SPEC.md#102-team-mode-and-permissions-model-from-v01-login-from-v04-extensions-from-v11-and-v12)): Archiwista enforces permissions only on its
own surface — the interface, API, CLI, agent sessions and previews.
Locally one person works, but the model and the state database are tested with several
identities (`tests/unit/test_authorize.py`,
`tests/integration/test_permissions_api.py`,
`tests/unit/test_project_visibility.py`; the actions of v0.4 over the services, HTTP and
the CLI: `tests/integration/test_team_permissions.py`).

- **`Principal`** (`auth/principal.py`): `id` (stored as the `actor`
  of jobs), `kind` (`local_owner`, `user`, `agent`, `scheduler`), `roles`,
  `groups`, `session` (session label). Local mode: `LOCAL_OWNER`
  and `SCHEDULER` — both with `id` = `local` and the roles `admin` and
  `store_writer`. The session holds only the `id` and kind; roles and groups are read
  anew on every request (`session_principal`), so an agent can do
  exactly as much as the principal that issued its token can now.
- **`Authorizer(state, settings)`** (`auth/authorize.py`) — the only place
  of decisions: `can(principal, action, resource)`, `require(…)`
  (`PermissionDeniedError` → `403 permission_denied`) and
  `visible_projects(principal)`. Actions (`Action`): `project.view`,
  `project.share`, `project.write` (since v0.2: snapshots of project files;
  since [A-ADR-049](decisions/0049-projects-in-archiwista.md): changing the project file (name, description, area, stores, sets
  and pins), an export and the deletion of the project, a download that pins into
  it, and a project's repin and restore, [ADR-040](decisions/0040-project-jobs.md); since v0.4: its data
  folder), `project.create` (v0.4: every principal acting for a person, not the
  scheduler), `users.manage`, `groups.manage`, `settings.write`, `store.write`,
  `store.scan` (v0.4: `admin`), `job.cancel`, `log.read` (v0.4: reading and
  exporting the action log, administrators only), `feedback.manage` (the feedback
  reports, administrators only), `schedule.manage` (adding, changing, removing, running
  and checking the download schedule's entries, administrators only; [A-ADR-065](decisions/0065-download-schedule.md)).
  `admin` manages accounts, groups, settings, the download schedule and the feedback reports, scans the stores, reads the action
  log, sees every project, manages access to it and changes it; the owner does so for
  their own (a project without an access entry is changed only by the administrator);
  in team mode the last administrator who can sign in can be neither disabled, removed
  nor deprived of the role (`keep_admin` and `proxy` of `StateStore`, `409 last_admin`);
  visibility `public` (everyone), `users` (people from the entry), `group` (members of
  the groups from the entry), `private` (owner only); a project without an entry follows
  `default_project_visibility` (`public` or `private` = administrators
  only). `store.write` = the role `store_writer` or the setting
  `store_write_for_all`; a `download` job needs it (`POST /jobs`, `archiwista jobs
  start --kind download`, and its retry, v0.3), and so do a project's repin and
  restore besides `project.write` (`POST /projects/{project}/jobs`, `archiwista
  project repin`, `project restore`, and their retry, ADR-040); a project's
  check and verification need only that the principal sees the project.
  `job.cancel` (the resource is the job's
  `actor`) is for whoever started the job and administrators (`POST
  /jobs/{job_id}/cancel`, `archiwista jobs cancel`, v0.3, [ADR-038](decisions/0038-job-controls.md)).
- **Projects of every person (v0.4).** `services/projects.py` `create_project`
  asks `project.create` where no project is yet, else `project.write`: a directory
  with an access entry is one already. After Archiwista wrote the project file
  (`archiwista-project.json`), `StateStore.add_project` gives
  an account that created it (a `user`, or an `agent` of one) the access entry
  (owner, `default_project_visibility`) and logs `project.create` in the same
  transaction; the local owner's project keeps no entry. `services/owndata.py`
  `set_data_dir` asks `project.write`; a principal without `settings.write` gets a
  folder only as an absolute subfolder of the project's directory after `realpath`
  (`own_data_dir_outside_project`); the folder is saved as its real path and a
  change is logged as `project.data_dir`. `owndata/scan.py` `check_own_folder` is
  the one check of a folder before it is read or written (every scan, a snapshot;
  `owndata/scan.py` `folder_check` gathers its stores and the other folders for
  every reader outside a scan: `ObjectResolver` before any preview, thumbnail,
  tile, build, warm-up or download of an own file or a snapshot, and a
  snapshot's plan): a
  folder whose path lies inside the project's directory, the default one too, must lie
  there after `realpath` (else `invalid`, reason `outside_project`), then the rules
  of decision 8 (`own_folder_conflict`).
  `scan_limits` is the `admit` check of `JobSupervisor.submit` for the `own_scan` of
  one project that a person asks for (`start_own_scan` and the retry): called under
  the supervisor's lock only when the request joins no waiting scan, it refuses a
  second waiting or running scan of the person (`JobSupervisor.active_of`,
  `scan_running`) and a scan of the folder asked for less than `SCAN_INTERVAL_S` ago
  (`last_started`, `scan_too_soon`); the local owner and the scheduler are not
  limited. The store jobs take the principal from the dependency `store_scanner`
  (`store.scan`).
- **Visibility — a single checkpoint.** `visible_projects` builds
  `ProjectVisibility` (`everything`, `granted`, `denied`, `unlisted`;
  `sees(key)`; the administrator gets `ALL_PROJECTS`). Routes take it as the dependency
  `api/dependencies.visible_projects` and pass it on: `IndexQueries` queries
  accept it as the required argument `visible`
  (`slots`, `slot`, `version`, `footprints`, `projects`, `project`,
  `pin_problems`, the own data's `own_folder`, `own_files` and `own_file`, and
  `warm_selection`), and services (`store_summary`, `project_detail`) pass
  it on. Routers and the CLI do not filter themselves. The store report counts
  unused versions against the pins of all projects, but lists
  only visible projects and their pin problems. Jobs (since v0.2):
  the scope of a job follows from `store` and `params` — a store or version job
  (`version:`) and a job without a project are visible to everyone, a job on project data only
  (`params.project`: `own_scan` of a project, a project's job; `file:` and
  `snapshot:` refs: `snapshot`, `preview`) is visible to
  whoever sees any of them; `get` and `events` accept `visible`, and
  `JobSupervisor.list` shows every job of the queue, one the principal does not see
  `hidden` with its kind, store, actor, state, times and progress counts only
  ([ADR-047](decisions/0047-team-shared-work.md) decision 3); a `preview` job shows only
  `refs` and `failed[]` of visible projects (counters in full).
- **Project key** is the `id` of the project file ([A-ADR-071](decisions/0071-a-stable-id-of-a-project.md)), the same
  in `project_acl` of the state database and in the `projects.stable_id` column of the index,
  so neither rebuilding the index nor moving the directory changes access. While the file
  has none, the key is the directory after `realpath` (`access_key`), which symbolic links to
  the project directory share. `StateStore` takes the directory of a known project for its
  `id` in every call, and `Authorizer.visible_projects` answers for both. The data folder
  (`own_folders.project`, `own_data_dirs`) stays keyed by the directory (`ProjectRef.directory`).
- **Responses:** an invisible project → `404 not_found`, a visible one without
  the right to act → `403 permission_denied` (`services/access.py`).
  Every change of accounts, groups and access goes to the action log
  (`action_log`) with the actor, kind, session and client address; so do the jobs
  people start, retry (`JobSupervisor`, its `record`, an `ActionRecorder`) or cancel
  (`services/jobs.py`), a change of the settings (`api/settings.py`) or of a project
  (`services/projects.py`, `services/pins.py`), a file download (`api/files.py`) and a refused request (`api/errors.py` `DenialLog`;
  `PermissionDeniedError` carries the `action` and the `target`). Administrators
  read and export it (`log.read`, `services/log.py`; the view "Dziennik",
  `views/log.js`); an export is an entry too.
- **CLI** (`reader.py`, `commands/`, `admin.py`) runs as `LOCAL_OWNER`
  through the same `Authorizer` and the same services.

---

## 8. HTTP API and CLI for people and agents

Full guide for scripts and agents: [`AGENT_API.md`](AGENT_API.md)
(agent session, filters, pagination, jobs and SSE, errors). The web interface
fetches data from the server exclusively through this API (`web/src/api.js`);
apart from it, it reads only its own static files from the server.

**HTTP** — prefix `API_PREFIX` (`/api/v1`), JSON in UTF-8:

| Router (tag) | Routes |
|---|---|
| `api/session.py` (`session`) | `GET /session/methods`, `POST /session/login`, `POST /session/proxy` and `POST /session` (without a session), `GET`/`DELETE /session`, `PUT /session/password`, `POST /session/tokens` |
| `api/sessions.py` (`session`) | `GET /sessions` (`?user=` for an administrator), `DELETE /sessions/{label}` |
| `api/health.py` (`health`) | `GET /health`, `GET /sources` |
| `api/server.py` (`health`) | `GET /server` and `HEAD` (without a session): `nogat-server/1`, what this server serves |
| `api/stores.py` (`stores`) | `GET /stores`, `GET /stores/{store}` |
| `api/slots.py` (`catalog`) | `GET /slots` (also the `project` filter), `/products`, slot and version cards, `…/sidecar`, `…/command` (the producer's call of a stored version, offline), `/requests/{parent_request}` |
| `api/map.py` (`map`) | `GET /map/footprints`, `GET /map/sheets` |
| `api/stations.py` (`stations`; `/map/stations` also `map`) | `GET /stations`, `GET /stations/datasets`, `GET /stations/timeline`, `GET /stations/compare`, `GET /stations/{code}`, `GET /stations/{code}/coverage`, `GET /stations/{code}/series`, `GET /stations/{code}/handoff` (a variable's series as a hand-off to Hydrolog, [A-ADR-052](decisions/0052-station-series-to-hydrolog.md)), `GET /map/stations` (from the index, the values of a chart, a comparison or a hand-off from the producer; `503` while Obserwator is not available) |
| `api/projects.py` (`projects`) | `GET /projects`, `POST /projects` (`201`, `Location`), `GET`/`PATCH /projects/{project}`, `PUT …/area`, `PUT …/stores/{producer}`, `POST …/groups` (`201`), `POST …/groups/{group}/pins`, `…/unpin`, `…/reopen`, `DELETE …/groups/{group}`, `…/groups/{group}/calls/{call}`, `POST …/exports` (`201`), `GET …/exports`, `GET …/exports/{name}/zip`, `GET …/activity` (a change needs `project.write`, a new project where none was `project.create`; the answer is the project's card); with `jobs`: `POST /projects/{project}/jobs` (`verify`, `check`, `repin`, `restore`; `202`; a repin and a restore need `project.write` and `store.write`), `POST …/groups/{group}/close`, `DELETE /projects/{project}` (`204`), `POST /projects/{project}/migration` (`ProjectMigration`, `project.write`) |
| `api/settings.py` (`settings`) | `GET /settings`, `PUT /settings` (`settings.write`; the read-only `derived`, [A-ADR-066](decisions/0066-default-store-and-projects-from-nogat-toml.md)) |
| `api/preferences.py` (`preferences`) | `GET /preferences`, `PUT /preferences` (any session, its own) |
| `api/areas.py` (`areas`) | `POST /areas`, `GET /areas/{area_id}`, `GET /local-coverage` |
| `api/jobs.py` (`jobs`; only when `create_app` receives `jobs`) | `POST /stores/{store}/scan`, `…/footprints`, `…/link-check` (`store.scan`), `GET /jobs`, `GET /jobs/{job_id}`, `GET /jobs/{job_id}/events`, `POST /jobs/{job_id}/cancel` (`job.cancel`), `POST /jobs/{job_id}/retry` (`202`), `GET /jobs/{job_id}/log` |
| `api/admin.py` (`permissions`) | `GET`/`POST /users`, `PATCH`/`DELETE /users/{user_id}`, `POST /users/{user_id}/password`, `DELETE /users/{user_id}/sessions`, `GET`/`POST /groups`, `PUT /groups/{group_id}/members`, `DELETE /groups/{group_id}`, `GET`/`PUT /projects/{project}/access` |
| `api/directory.py` (`permissions`) | `GET /directory` (any session) |
| `api/log.py` (`log`) | `GET /log`, `GET /log/export` (`log.read`) |
| `api/previews.py` (`previews`) | `GET`/`POST /stores/{store}/versions/{version}/preview`, `GET …/preview.png`, `…/features`, `…/members`; in `tile_router`, the page's own under `/api` ([A-ADR-070](decisions/0070-map-tiles-of-the-previews.md)): `GET /api/stores/{store}/versions/{version}/tiles/{z}/{x}/{y}.png`; with `jobs`: `POST /previews/warm` (`202` with the `preview_warm` job; any session) |
| `api/layers.py` (`layers`) | `GET /local-layers`, `/local-layers/thumbnail.png`; the page's own: `GET /api/local-layers/tiles/{z}/{x}/{y}.png` |
| `api/compare.py` (`compare`) | `GET /compare?a=<ref>&b=<ref>` |
| `api/commands.py` (`commands`) | `GET /commands`, `POST /commands/parse`, `/commands/validate`, `/commands/format`, `/commands/area` (a session; no network; only `area` writes, the area's GeoJSON in Archiwista's data) |
| `api/availability.py` (`availability`) | `GET /availability` (the kept report, no network); with `jobs`: `POST /availability` (`200` with a fresh report or `202` with the `availability` job; offline `409`) |
| `api/actions.py` (`jobs`; only with `jobs`) | `POST /jobs` (a job of `calls` of commands of a producer's catalog on a configured store: kind `check` or `download`, the latter with `store.write`, an optional `plan_job` of the same calls and an optional `pin` into a set of a project, which also needs `project.write`; `202`, refused before a job exists), `GET /jobs/{job_id}/plan` (the plans a `check` job kept, no network) |
| `api/schedule.py` (`schedule`; only with `jobs`) | `GET /schedule`, `GET /schedule/{entry}`, `POST /schedule/when` (any session), `POST /schedule` (`201`, `Location`), `PUT`/`DELETE /schedule/{entry}` (`204`), `POST /schedule/{entry}/run` and `…/check` (`202` with the job; the run also needs `store.write`), each change `schedule.manage` ([A-ADR-065](decisions/0065-download-schedule.md)) |
| `api/owndata.py` (`own data`) | `GET /projects/{project}/files`, `PUT …/data-dir`, `GET …/files/{file_id}`, `…/layers`, `…/snapshot-plan`; `POST /projects/{project}/scan`, `POST …/snapshots`; previews, features and ZIP of a file and of a snapshot; the page's own: their tiles, `/api/projects/{project}/files/{file_id}/…tiles/{z}/{x}/{y}.png` |
| `api/files.py` (`files`) | `GET`/`HEAD /stores/{store}/versions/{version}/file`, `/projects/{project}/files/{file_id}/file`, `…/snapshots/{label}/file` (`?member=`, of a version too, [A-ADR-077](decisions/0077-a-version-of-several-files.md); a link of the interface without the CSRF header, step 6 of section 5.3) |
| `api/feedback.py` (the page's own, outside `/api/v1` and the OpenAPI document) | `POST /api/feedback` (any session, „Zgłoś uwagę”; `201`), `GET /api/admin/feedback`, `PATCH`/`DELETE /api/admin/feedback/{feedback_id}` (`feedback.manage`) |

Rules in the code: Pydantic models (`api/models.py`, `models_previews.py`,
`models_layers.py`, `models_compare.py`, `models_owndata.py`, `models_commands.py`, `models_availability.py`, `models_actions.py`, `models_schedule.py`, `models_stations.py`, `models_exports.py`, `models_project_jobs.py`, `models_activity.py`, `models_handoff.py`; session
and administration next to the routers) also produce the OpenAPI schema
with examples; `operationId` = the name of the route function
(`operation_id`); `/api/v1/openapi.json` requires a session (its cookie alone), and the
API page `/api/v1/docs/` is the kit's, from `api/nogat/` (no CDN and no inline scripts). List
filters are models with `extra="forbid"` (unknown parameter → `400 validation_error`); `limit`
1–200 (`MAX_PAGE_LIMIT`, default 50); the cursor is opaque and bound
to the query (pagination by sort key); dates are ISO. Responses
from the index (`IndexAnswer`) have `stale` and `stale_stores` when a store is
unavailable — the rows are then the state as of `indexed_at`, not proof that the
files are missing. Errors are `application/problem+json` (RFC 9457) with a stable
`code` independent of the language of `detail`; plugin problems have a `source`
member with the pip requirement, a producer error has a member named after its
package (`kartograf`, `obserwator`) with the unchanged message (`<producer>_error`).

**CLI** (`archiwista`, `cli.main`):

| Commands | Module | Notes |
|---|---|---|
| `serve [--host] [--port] [--no-browser]`, `token create [--port] [--user ID] [--json] [--revoke-all]` | `server.py` | `--port 0` picks a free port; the address printed on a terminal only; `token create --user ID` issues a token for an enabled account (required in team mode) |
| `status`, `source list`, `slot find [--query ZAPYTANIE]`, `slot show --store MAGAZYN --slot SLOT`, `version show --store MAGAZYN --version-id WERSJA`, `project list`, `project show --project PROJEKT` | `reader.py` | without the server, on the local index; `--json` prints the API response model; a refusal goes to stderr as the `archiwista-error/1` document with the registry's exit code; the options of `slot find` are the parameters of `/slots` (`query_flag`; `search_filters` → `CatalogFilters`) |
| `users list\|add\|roles\|remove\|password\|disable\|enable\|end-sessions`, `groups list\|add\|members\|remove`, `project share`, `state export\|import` | `admin.py` | `users`, `groups` and `project share` with `--json` use the API model; `users password --id ID [--temporary] [--stdin]` (typed twice without echo at a terminal, or one line of standard input); `users end-sessions --id ID` ends the account's sessions, also of a running server; `state export [--output PLIK]`; `state import --input-file PLIK` accepts only an empty state database |
| `index build [--store ID]` | `jobs/reindex.py` | full scan as a `local` job in the foreground; progress on stderr, summary on stdout; exit 0, 10 (some scans did not succeed), 11 (failed), 130 (cancelled or interrupted), 4 (`conflict`), 3 (unknown store), 14 (no stores); Ctrl+C cancels |
| `doctor` | `doctor.py` | diagnostics in the person's language (`--lang`, else `lang` of `nogat.toml`, Polish by default) with a repair command for every problem; exit 0, 10 (some checks failed) or 11 (all failed) |
| `preview show --ref REF [--build] [--output PLIK.png]`, `layer list --store ID --product NAZWA [--area-id ID] [--thumbnail KLUCZ]`, `version compare --a REF --b REF` | `commands/previews.py`, `commands/layers.py`, `commands/compare.py` | the same services as the API, images saved on request |
| `file list --project PROJEKT`, `file show --project PROJEKT --file-id PLIK`, `file snapshot --project PROJEKT --file-id PLIK [--check \| --note TEKST]`, `file scan [--project PROJEKT]` | `commands/owndata.py` | list and card from the index; snapshot and scan are jobs with progress |
| `commands list [--producer ID]`, `commands parse --producer ID --line LINIA`, `commands validate --producer ID --command POLECENIE [--options JSON] [--store ID]`, `commands format --producer ID --command POLECENIE [--options JSON] [--run JSON]`, `commands area --producer ID --command POLECENIE [--options JSON] --area-id OBSZAR`, `version command --store MAGAZYN --version-id WERSJA` | `commands/producer_commands.py` | the producers' catalogs and calls through `services/commands.py`, as `/commands`, and the call of a stored version as `GET …/versions/{version}/command`; no network, no writes but the area's GeoJSON of `area`; `--options` and `--run` take a JSON object |
| `availability show --area-id OBSZAR --product PRODUKT [--producer ID]`, `availability fetch --area-id OBSZAR --product PRODUKT [--producer ID] [--force]` | `commands/availability.py` | the kept report and a check at the source through `services/availability.py`, as `/availability`; `fetch` runs the `availability` job in the foreground and prints the report it kept |
| `jobs start --kind RODZAJ --producer PRODUCENT --store ID --call JSON [--call JSON …] [--plan ZADANIE] [--pin PROJEKT --pin-group ZESTAW [--pin-add \| --pin-open]]`, `jobs retry --job ZADANIE`, `jobs list [--kind …] [--store …] [--state …] [--project …] [--limit N] [--cursor …]`, `jobs show --job ZADANIE`, `jobs cancel --job ZADANIE`, `jobs plan --job ZADANIE`, `jobs log --job ZADANIE` | `commands/jobs.py` | a job of a producer's calls through `services/actions.py`, as `POST /jobs` (`download` with `--plan` runs the plans of a `check` job of the same calls, with `--pin` pins into a set of a project), and the retry of a job, as `POST /jobs/{job_id}/retry`, run in the foreground and printed as they ended (exit 0, 10 `partial`, 11, 130); the list, a job, its cancel and the end of its log as `GET /jobs`, `GET /jobs/{job_id}`, `POST /jobs/{job_id}/cancel` and `GET /jobs/{job_id}/log`; the plans a `check` job kept, as `GET /jobs/{job_id}/plan` |
| `project init --project-dir KATALOG [--name NAZWA] [--description TEKST] [--area-id OBSZAR]`, `project edit`, `project area`, `project store`, `project export`, `project list-exports`, `project activity`, `project delete`, `project migrate`, `project pin`, `project draft`, `project unpin`, `project uncall`, `project close`, `project reopen` | `commands/projects.py` | a project's file and sets through `services/projects.py`, `services/pins.py` and `services/migration.py`, as the routes of `/projects` (`POST /projects`, `PATCH /projects/{project}`, `…/area`, `…/stores/{producer}`, `…/exports`, `…/activity`, `DELETE /projects/{project}`, `…/migration`, `…/groups`, `…/pins`, `…/unpin`, `…/calls/{call}`, `…/close`, `…/reopen`), each printing its result or the project's card; a relative `KATALOG` is taken from the current directory; no network |
| `version list-pinned` | `commands/pinned_versions.py` | the versions every project pins, from the project files through `services/pinned_versions.py`; refused when a project cannot be read |
| `project verify --project PROJEKT [--group ZESTAW ...]`, `project compare --project PROJEKT [--group ZESTAW ...]`, `project repin [--plan ZADANIE] --project PROJEKT --group ZESTAW`, `project restore [--plan ZADANIE] --project PROJEKT [--group ZESTAW ...]` | `commands/project_jobs.py` | a job over the groups of a project as `POST /projects/{project}/jobs` starts it ([A-ADR-049](decisions/0049-projects-in-archiwista.md) decision 11), run in the foreground and printed as it ended (`JobDetail`); exit 0, 10, 11 or 130 |
| `preview build [--store MAGAZYN] [--product PRODUKT] [--segment SEGMENT] [--project PROJEKT] [--area-id OBSZAR]` | `commands/preview_warm.py` | the warm-up of previews through `services/warm.py`, as `POST /previews/warm`, run in the foreground and printed as it ended (exit 0, 10 `partial`, 11, 130) |
| `stations list [--store …] [--provider …] [--dataset …] [--years …] [--year-type …] [--kind …] [--meteo-kind …] [--active \| --no-active] [--river-code …] [--river-scope …] [--variable …] [--coverage …] [--min-complete-years …] [--query …] [--sort river\|name] [--area-id … \| --bbox … --crs …] [--boundary \| --no-boundary] [--location …] [--limit N] [--cursor …]`, `stations timeline --dataset … [the options of stations list]`, `stations show --station KOD [--store …] [--provider …] [--dataset …] [--years …] [--year-type …]`, `stations series --station KOD --variable … [--variable …] [--store …] [--provider …] [--dataset …] [--resolution …] [--from …] [--to …] [--year-type …] [--max-points N] [--version …]`, `stations handoff --station KOD --variable … [--store …] [--provider …] [--dataset …] [--resolution …] [--start …] [--end …]`, `stations compare --station MAGAZYN/DOSTAWCA/KOD --station … --dataset … --variable … [--from …] [--to …] [--year-type …] [--max-points N]`, `stations datasets [--store …]` | `commands/stations.py` | the stations of the station catalogs, a page of them year by year, the card of one, the chart of its series, a hand-off of a variable's series to Hydrolog ([A-ADR-052](decisions/0052-station-series-to-hydrolog.md)), a comparison of 2 to 5 stations and the datasets with station series, from the index (the values of a chart, a hand-off or a comparison from the producer), as `GET /stations`, `GET /stations/timeline`, `GET /stations/{code}`, `GET /stations/{code}/series`, `GET /stations/{code}/handoff`, `GET /stations/compare` and `GET /stations/datasets` (every parameter an option of the same name); `missing_dependency` (exit 6) without Obserwator |
| `log list [--actor …] [--action …] [--outcome …] [--target …] [--start …] [--end …] [--limit N] [--cursor …]`, `log export [the same filters] [--format jsonl\|csv] [--output PLIK]` | `commands/log.py` | the action log as `GET /log` and `GET /log/export` (`log.read`) |

---

## 9. Web interface

Preact + htm with no build step ([A-ADR-028](DECISIONS.md#adr-028-ui-in-preact--htm-without-a-build-step)): the browser loads ES modules
directly from the Python package, without Node.js or a CDN. `app.py` serves
`web/index.html` at `/`, the user guide `web/guide/index.html` at `/guide`
(`GUIDE_PATH`, [A-ADR-048](decisions/0048-the-user-guide.md); its old path `/instrukcja`, `OLD_GUIDE_PATH`, answers `308`
with the relative `Location: guide`) and every `web/` file under `/static/…` — without a
session, but behind a `Host` and `Origin` check. Each of them carries `Cache-Control:
no-cache` with its `ETag`: the browser asks again before every reuse (`304` when
unchanged), so after an upgrade it never keeps the modules of the previous version.
`/` answers `index.html` with its line `<!-- og:address -->` replaced by
`app.preview_tags` (Nogat DEV-15.18, [A-ADR-054](decisions/0054-nogat-gui-kit.md) erratum 11): with Archiwista's own absolute
address in `[nogat.gui]` (`app.state.gui`), `og:url` (that address with the request's query)
and `og:image` (`static/nogat/og-image.png` under it, with its type, size and alt), else
nothing; the request's `Host` is never used, and the `ETag` is the filled page's.
`app.py` also answers `GET` and `HEAD /health` (`UPTIME_PATH`, Nogat AGI-6.11, standard
1.11), what uptime monitors check: without a session, outside the OpenAPI document, `200` with
`Cache-Control: no-store` and `{"status": "ok", "app": "archiwista", "version": …}` built once
at the start, so it reads no index, state database, store or producer and needs no worker
thread. The interface's polled state stays `GET /api/v1/health` (`api/health.py`); the access
log records `/health` like any request.
`api/docs.py` (`install_docs`) answers the API page (Nogat AGI-6.12, standard 1.11) in both
modes: `GET` and `HEAD` of `/api/v1/docs/`, `…/nogat-api-docs.js` and `…/nogat-api-docs.css`
give the kit's `nogat-api-docs.html`, `.js` and `.css` of kit 1.6.0 (`api/nogat/`, Nogat
`91ed444`, copied byte for byte, read once through `importlib.resources`) as `text/html`,
`text/javascript` and `text/css` with `charset=utf-8`, `Cache-Control: no-cache` and an `ETag` of
the file (`304` when it matches), without a session and outside the OpenAPI document; the
middleware gives them `DOCS_CSP`. `/api/v1/docs` answers `308` `Location: docs/`, the former
Swagger UI page `/api/docs` `308` `Location: v1/docs/`, both relative; another name under
`/api/v1/docs/` is a `404 not_found` problem. The page reads `../openapi.json` with the origin's
cookies (`cookie_read`).

**Files.** `index.html` (`<html lang="pl">`: first `theme-init.js`, which sets `data-theme` from
the browser's `nogat-theme` before the first paint, [A-ADR-068](decisions/0068-nogat-visual-identity.md); no inline scripts: the
`description` and the Open Graph tags of DEV-15.18 after the title, the icon
`/static/nogat/marks/archiwista.svg` (the kit mark, DEV-15.3), `<link>`s to `/static/nogat/tokens.css`, `/static/styles.css`,
`/static/nogat/nogat-app-menu.css` and `/static/nogat/nogat-sources.css`, `<script type="module" src="/static/src/boot.js">`
and the template `#boot-failed`, the message when the interface did not load),
`styles.css` (shell and shared components over Nogat's tokens, and the one block of the map's
data colours, each light and dark), `src/theme.js` (the theme: „Motyw”, `themeColors`), `guide/` (the user
guide in Polish: `index.html`, a page of slides without a script, `guide.css` over the
tokens, in both themes, and its WebP pictures; "Instrukcja" in the top bar opens it),
`vendor/` with pinned libraries: Preact 10.29.8 (MIT), htm 3.1.1
(Apache-2.0), MapLibre GL JS 6.14.0 (BSD-3-Clause, ESM release), glyphs of Noto
Sans Regular from openmaptiles/fonts 2.0 (OFL-1.1; ranges U+0000–U+02FF,
U+0400–U+04FF and U+2000–U+20FF). `vendor/vendor.json` lists every file
with its SHA-256 sum, source and license; `tests/unit/test_vendor_integrity.py`
rejects a file that is changed, missing or not listed. `nogat/` holds the components of
Nogat's former GUI kit (1.6.0), Archiwista's own code since [A-ADR-069](decisions/0069-the-gui-components-and-the-pages-own-routes.md)
and changed here: `nogat-app-menu.js` and `.css` (the element `<nogat-app-menu>`, the
menu „Aplikacje”), `nogat-handoff.js` (the hand-off's labels, file name and text, the
clipboard with its field, the download, the envelope check), `nogat-sources.js` and
`.css` (the element `<nogat-sources>`, the strip of the providers' lines with its dialog
„Źródła danych i warunki korzystania”, one line with „więcej” up to 860 px; `index.html`
links its stylesheet), `nogat-admin.js` and `.css` (the admin views; Archiwista uses
`<nogat-admin-feedback>` alone as its view „Zgłoszenia”, `views/feedback.js`, with
`auth="session"` and `adminFetch` of `api.js`), `nogat-basemaps.json`, `.js` and `.css` (the
base maps, A-ADR-061: the catalogue, which `basemaps.py` and the settings view read, and
the switcher `<nogat-basemaps>` with the MapLibre adapter and its base-map control
`maplibreBasemapControl`, which `map/style.js`, `map/corners.js`, `canvas.js` and
`compare.js` import and the map view and the version comparison style with
`nogat-basemaps.css`), `nogat-chart.js` and `.css` (the chart module, [A-ADR-060](decisions/0060-charts-are-nogats-kit-chart-module.md): every
chart over axes, through `chart.js` `KitChart`), `nogat-map-legend.js` and `.css` (the map legend
`<nogat-map-legend>` and its MapLibre control `maplibreLegendControl`, which `map/legend.js`
and `map/corners.js` use, [A-ADR-054](decisions/0054-nogat-gui-kit.md) erratum 13). Beside them
lie copies of Nogat's files: `tokens.css`, `marks/` (the marks of
Archiwista, Hydrograf, Hydrolog, Kartograf and Obserwator, which the menu shows; Archiwista's is the
pages' icon) and `og-image.png` (the social preview image, 1200 × 630). Every copy of Nogat's, these,
the API page, the schemas and the reference modules, is listed with its source and SHA-256 in
`schemas/nogat/README.md`, which Nogat's `sync` writes and the same test checks.
The only change in the files from npm: in `vendor/preact/hooks.mjs` the import
`"preact"` is replaced with `"./preact.mjs"` (the `modified` field in the manifest).

**Modules of `web/src/`:**

| Module | Role |
|---|---|
| `boot.js` | the page's entry module: imports `main.js`; when a module could not be fetched (Chromium cancels the requests waiting for a connection when the computer's network changes, `net::ERR_NETWORK_CHANGED`) it loads the page once more (`sessionStorage` key `archiwista_reloaded`, removed after a start), and when that load fails too it puts `#boot-failed` of `index.html` in place of the spinner, „Wczytaj ponownie” loading the page again; the same message comes when the modules are not there after 30 s, and the interface still starts when they come; a page being left (`beforeunload`) is not loaded again, since Firefox fails its imports; it imports nothing itself |
| `main.js` | starts the session from `#token=…` or from the cookie, then `Shell`; without a session (or when it ends) `SessionScreen` in local mode, the sign-in of `views/login.js` in team mode (`GET /session/methods`), the notice of `views/demo-notice.js` in demo mode at every visit ([A-ADR-074](decisions/0074-the-notice-of-the-demo.md)); a session with a temporary password gets `TemporaryPassword` before the shell |
| `api.js` | `/api/v1` client: one function per route named after the `operationId` in camelCase (`listSlots`, `getSlot`, `startScan`…), `request`, `requestEach` (a request per item, at most four in flight), `startSession`, `signIn`, `proxySignIn`, `changePassword`, `ApiError`, `onSessionLost`, `watchJob` (SSE via `fetch`), `uploadArea`, `fileAddress` (the address of a file download for a link, `<a href download>`, which passes without the CSRF header by `Sec-Fetch-Site`); CSRF token in `sessionStorage` (`TOKEN_KEY`), passed to other tabs through `BroadcastChannel` |
| `types.js` | JSDoc types of the API models (no code) |
| `router.js` | state in the address `/?view=<view>&…`: `readRoute`, `href`, `navigate`, `setParams`, `useRoute`, `Link`; `openedAnew` (the page was opened anew, navigation type `navigate`, at the address it still shows: the map then frames the data instead of an address holding only a position, [SPEC 6.1](SPEC.md#61-principles), [A-ADR-064](decisions/0064-map-extent-and-unit-outlines.md)) |
| `routes.js` | registry of views `VIEWS` and overlays `OVERLAYS`, `startView`, `findView`; a view's `count` (the number next to its name in the navigation) and `admin` (in the navigation of an administrator only) |
| `shell.js` | shell: bar (with `GuideLink`, "Instrukcja": the user guide `/guide` in a new tab, its icon alone on a phone, and `AppMenu`, „Aplikacje”: Nogat's `<nogat-app-menu>` with the session's `gui`, [A-ADR-054](decisions/0054-nogat-gui-kit.md)), navigation (on a phone an administrator's further views in a menu, `MoreViews`; it and the account's menu share `useMenu`), banner, `ViewHost` (lazy loading of a view), `OverlayHost`, each view and each overlay in a `SourcesScope` of its own (its one strip of the providers' lines, `provider-lines.js`), the downloads (`DownloadsProvider`) with the plan windows, the list and the toasts over the views; with no store in the settings it opens the wizard; in team mode the `AccountMenu` (the person, "Zmień hasło…", "Sesje…", "Token dla agenta…", "Moje ścieżki…" (`PathsDialog`: the person's path aliases, at most 20, saved with `savePreferences`), "Wyloguj") instead of the session chip |
| `downloads.js` | the session's downloads in the background ([ADR-043](decisions/0043-downloads-in-the-background.md)): a store outside Preact in one context (each reader subscribes), an event stream for each running download and at most two queued ones (the others looked up in `GET /jobs?state=queued` every 2 s), the list kept in `sessionStorage`; `useDownloads`, `useDownloadActions` (`track`, `openPlan`, `cancel`), `useDownloadEnd`, the top bar's `DownloadsIndicator`, `DownloadsPanel`, `DownloadToasts` and `PlanWindows` (the plan windows hosted by the shell) |
| `queue.js` | `useRunningJobs`: the number of the queue's running jobs next to "Zadania" (`GET /jobs?state=running` every 5 s while the page is visible; everyone's jobs, hidden ones too, [ADR-047](decisions/0047-team-shared-work.md)) |
| `context.js` | `AppContext`, `useApp`, `useAppState`: session, settings, the session's own preferences (`GET /preferences` read once; `savePreferences` sends one `PUT /preferences` after the other, each onto the last answer), `/health` every 2 s during a scan or with a waiting store, otherwise every 15 s |
| `banner.js` | `IndexBanner`: state of the index and the stores (a download of the session is left to the top bar) |
| `setup.js` | first-run wizard and the "Ustawienia" (Settings) view (`PUT /settings`), read-only without the step „Zapis” for a session without the role `admin`; its step „Tryb pracy” ticks the base maps of `basemaps` among the entries of the kit's catalogue (`nogat/nogat-basemaps.json`, with their credits), lists `basemap_extra` read only, sends the settings it read with its changes, and reloads the page after a change of a setting the CSP follows (`CSP_SETTINGS`: `offline`, `basemaps`, `basemap_mirrors`, `basemap_extra`) |
| `ui.js` | Preact and htm in one import (`html`), `Icon`, `Seg`, `CopyButton`, `Tech`, `ProblemView`, `Spinner`, `Modal` (a `<dialog>` opened with `showModal`), `loadStylesheet`, `outsideLink` (an address from the store's data as a link only when `http(s)` to another computer) |
| `product-names.js` | `useProductNames`: a product's name by its key (`GET /products`, `availability_names` of `GET /sources`), for „Zadania” and the requests of a project's set |
| `project-names.js` | `useProjectNames`: the names of the projects the session sees, by either id (`project` and the stable `id` of `GET /projects`), for „Zadania” and „Dziennik” |
| `provider-lines.js`, `provider-lines.css`, `labels/provider-lines.js` | the lines the data providers' terms require (Nogat DEV §20, DEV-20.5, [A-ADR-055](decisions/0055-provider-attribution.md) erratum 1), one strip a view or an overlay: `SourcesScope` (the shell's `ViewHost` and `OverlayHost` wrap every view and every overlay in one), `useProviderLines(answer)` (a part reports its answer's `attribution` and `terms_notice` to the scope while its data are shown, none otherwise), `SourcesStrip` (the one `<nogat-sources class="view-sources">` of the kit, with the scope's lines merged by `mergeLines`: 12 px, muted, the lines S, P, PS, PP and the short ČHMÚ line CK on screen, each once, then „Źródła i warunki”, which opens the dialog „Źródła danych i warunki korzystania” with every line and the terms; „Kopiuj atrybucję” at the dialog's end copies every line, attribution then terms, one a line; Esc in the dialog closes only the dialog; nothing without lines); the strip stands under the map (none in the Fan alone; a map beside the Katalog adds its lines to the Katalog's strip), under the Katalog's list of files and of stations, above the footer with the keys (the lines of every page read and of the map beside it; in the Timeline layout too when that map has lines), under the comparison of versions' maps, under the comparison of stations' facts, under the list of „Projekty” (the lines of the listed projects and of the chosen one's card), and at the foot of the station card (with its chart's lines) and of the file card; `mergeLines` (the lines of every page read, each once, in order), `lineColumns` and `LINE_COLUMNS` (the comparison's CSV: `attribution` and `terms_notice` last, a line a cell from the first row down, DEV-20.5), `NO_LINES`; the lines are the API's, never written in the interface |
| `panels.js`, `hooks.js`, `format.js` | panel layout (`ViewLayout`, `Resizer`, `usePanelWidths`), `useResource`, `useAction` (a control's call: busy, its answer or its problem), `useMedia`, Polish formats (`day`, `stamp`, `int`, `size`, `unitText`, `plural`, `count`) |
| `search.js` | `SearchButton`, shortcuts `Ctrl+K` and `/`, `SLOT_PARAMS` (the `/slots` parameters in the address) |
| `maplibre.js` | `loadMapLibre`, `GLYPHS`, `GLYPH_FONT` |
| `views/` | `map.js` (start), `catalog.js` with `catalog-grid.js` (draws only rows near the viewport; a kind of row, `GridRows`, gives each row's height, cells and header, so the files, `FILE_ROWS`, and the stations share it) and `catalog-filters.js` (the fields of `GET /slots`, or of `GET /stations` for a station product, with the year-type switch), `file.js` (file card — overlay), `projects.js` (a project's groups shown as "Zestawy") with `group-pins.js` (the pins of a set, however many: the first 200 of the card, "Pokaż więcej" and the search ask the server for the others), `project-exports.js` ("Eksport" of a project's card: "Eksportuj…" with "Utwórz też plik ZIP", and the list of exports with "Pobierz ZIP") `project-activity.js` ("Aktywność" of a project's card: the 20 newest entries, "Więcej"), `project-jobs.js` (the card's jobs over `POST /projects/{project}/jobs` in one `useJob`, the reasons that disable them listed once, each pin marked with what the last job found) and `project-plan.js` (the plan window of a set's "Przepnij" and "Przywróć brakujące", [ADR-042](decisions/0042-actions-in-the-interface.md) erratum 2: the set's check started through the card's job, its plan for the set, and the job confirmed with `plan_job`), `jobs.js` ("Zadania": everyone's jobs read every 2 s while one waits or runs, else every 15 s; filters in the address, cancel, retry (`retryRefusal`: disabled with the reason the server would refuse it for), the events of a job and its log, read every 2 s while the job waits or runs and once more when its state changes, kept at its newest line unless the person scrolled up, hidden jobs bare), `log.js` ("Dziennik", administrators: the action log of `GET /log` 50 entries a page through its cursors, the filters in the address, a row's state before and after, the export of `GET /log/export` through `fetch` saved as a file), `store.js`, `plan.js` (the plan window, opened by `openPlan`), shared `cards.js` (`IssueList`, `useJob` and `JobStatus` for SSE, `downloadSummary` with `TakenList`, `FileLink`, `CopyAction`, `pathToCopy` and `ServerPath`: the person's own path of a `CopyPath` first, the server's beside it, `DownloadLink`: "Pobierz plik", disabled with its reason), `login.js` (team mode: `SignIn`, `TemporaryPassword`, `PasswordChange`; the wait of a `429` counted down), `accounts.js` ("Konta" of administrators: the list of `GET /users` and an account's card), `groups.js` ("Grupy" of administrators: the list of `GET /groups`, a new group, the members editor and the removal), `sharing.js` ("Udostępnianie" of a project, opened from its card: the owner, the visibility with people and groups of `GET /directory`, the data folder) |
| `map/` | `canvas.js` (`MapCanvas`: the base map's credit in MapLibre's attribution control, compact up to 860 px (`CREDIT_FOLDS`), its toggle named by the kit's `BASEMAP_TEXTS.credit`; the note of a base map that does not answer; `fit(bbox, {framing})` and moves that say whether they are the map's first, a resize of its box or a framing (`MapMove.first`, `resize`, `framing`), so only a person's move writes the position; the button „Pokaż cały zasięg danych” above the zoom buttons, `extentControl`, [A-ADR-064](decisions/0064-map-extent-and-unit-outlines.md)), `failure.js` (`MapFailure`, the note of a map or a comparison that cannot be drawn, e.g. without WebGL2: the reason, the library's message one click away and a link to the Catalog), `draw.js`, `panel.js` (`SelectionPanel`), `coverage.js` (`LocalState`), `corners.js` (the map's corners, DEV-15.19: `useBasemapChoice`, the base map shown and a person's choice, kept by the browser or, in team mode, saved as the account's preference; `useMapCorners`, the kit's `maplibreBasemapControl` top right holding a `<nogat-basemaps>` made once (`remember="none"` in team mode, no button without an entry) and `maplibreLegendControl` bottom left holding the legend, on a map or in the comparison's stage corners over both maps; [A-ADR-054](decisions/0054-nogat-gui-kit.md) erratum 13), `legend.js` (the kit's `<nogat-map-legend storage-key="archiwista/map-legend">` rendered in a home the control moves it from, `MapLegend`; `LegendPart`, a `<section data-part>` under its `data-label`; `MapParts`, the parts `files`, `stations`, `area`, `sheets` and `offline` after the previews' `preview-version`, `preview-layer` and `own` of `previews.js` and `own.js`), `style.js` (the start style, the background with the packaged glyphs; the base map through the kit's `maplibreBasemap` under the first data layer, `showBasemap`, which also takes off the base map drawn before when an entry fails; `openingBasemap` asks a `<nogat-basemaps>` not on the page which entry a map opens on: the browser's choice, or in team mode the account's `Preferences.basemap` (`chosenOf`, `preferenceOf`), else the catalogue's default; `entryOf`; [A-ADR-061](decisions/0061-nogat-shared-base-maps.md)), `compare.js` (the two maps of the version comparison, the same base map under both sides and the map's corners on their stage), `sheets.js` (sheet grids), `geo.js`, `products.js`; the outlines' tint is one flat `fill-extrusion` layer (`footprints-tint`), so outlines over one another do not add up, and `footprints-fill` only finds and paints the one under the pointer; `shown.js`: what the map shows of the store, nothing until a person chooses (`product`, `show=all`, or a filter that names files), kept in the browser |
| `views/project-areas.js`, `map/source.js` | a project's area as a choice ([A-ADR-049](decisions/0049-projects-in-archiwista.md) erratum 5): `useProjectAreas` (the projects of `GET /projects` whose area file is in order), `projectsOfArea` (the projects whose area an area is) and `ProjectAreaSelect` ("Obszar projektu"), used by the map's step 1 (`map/panel.js`; the area's card names the project), the Katalog's area filter (`catalog-filters.js`) and "Obszar polecenia" of the pasted command (`map/source.js` `PasteCommand`: the area of step 1 or a project's, sent with the line to `POST /commands/area`, `applyCommandArea`, before the check); the plan window (`plan.js`) shows the area, its `way` and the replaced options and starts "Dodaj do projektu" at the area's project; a project's card (`projects.js`) links to the area's files in the Katalog and counts them |
| `labels/` | text dictionary (below) |
| `feedback.js`, `diagnostics.js` | „Zgłoś uwagę” ([SPEC 6.5](SPEC.md#65-views-sketches) and 9.2): `FeedbackButton` of the top bar opens the window of a report (`POST /api/feedback`, any session) with „Pokaż, co zostanie wysłane”; `diagnostics.js` keeps in the tab's memory the last 50 events (the API calls `api.js` records with `recordCall`, the page's errors), the view and the environment, which a report attaches unless the person unchecks them (`snapshot`) |
| `variant.js` | a product's variant for people ([A-ADR-017](DECISIONS.md#adr-017-grouped-variants-without-file-format)): resolution and height system in plain words (`variantName`, `layerVariantName`, `segmentVariantNames`), one name across the catalog, the file card, the map, the fan, the timeline and the set's details |
| `views/pin-dialog.js`, `views/store-commands.js`, `views/switch.js` | „Dodaj do projektu…” ([A-ADR-049](decisions/0049-projects-in-archiwista.md) decision 8: the rows of a query or the chosen versions pinned into a new set or a set in the making of a project the session may change); „Polecenia producenta” of the Store view (the producer's commands that write the store, from its catalog, checked with `POST /commands/validate`); the switch „Mapa / Wachlarz / Katalog” and the address state the map and the catalog share |
| `previews.js`, `fan/fan.js`, `fan/layout.js`, `views/catalog-timeline.js` | previews via `fetch` with CSRF and a `blob:` address, the Fan of years/snapshots, the Timeline of layers |
| `views/own.js`, `views/compare.js`, `views/set-details.js` | own file and snapshot plan, metadata comparison and the curtain (with the lines of both versions' providers in the strip under the maps, `SourcesStrip`, and in full in its CSV), details of the selected layer |
| `map/previews.js`, `map/own.js` | tiles and features of local layers, project data and snapshots on the map |
| `map/stations.js` | the stations of a product of the producer `obserwator` in place of the outlines ([ADR-045](decisions/0045-station-views.md)): the 15 images `<shape>-<state>` drawn once on a canvas (`addStationImages`), the clustered GeoJSON source and its layers (`addStationLayers`, under the drawing), `openCluster` (zoom to `getClusterExpansionZoom`, or spread up to 8 stations at one position with leader lines; `closeSpread`), the grid cells as neutral circles (`cellFeatures`), `StationTip`, `StationSymbol` and `ClusterSymbol` (SVG for the legend and lists), `stationChoice` (the dataset, "Kolor punktów", types, year type and boundary of the address, `STATION_PARAMS`), `STATION_PARAM` and `stationAddress` (the station card's `<store>/<provider>/<code>`; a click on a point opens it through `MapCanvas` `onStation`); `COMPARE_VIEW`, `COMPARE_PARAM`, `MAX_COMPARED` and `compareParams` (the address of a comparison of stations, I8.6) |
| `views/catalog-stations.js` | the stations of a product of the producer `obserwator` in the Catalog ([ADR-045](decisions/0045-station-views.md) decision 5): `CatalogStations` reads `GET /stations` page by page (200 rows, the cursor) with the filters of the address, the located stations first and "Bez położenia" last (read with `location=none` once the located ones are loaded; folded above 50 located stations, unfolded when the address has `location=none`), a row with a line per variable (`StationSymbol` with the fill of its state, the label, full years), the order switch (`sort`) and the count the coverage filters hide; with `layout=timeline` the same toolbar and filters over `GET /stations/timeline` in one cursor of the address's location group (`useStationPages` takes the reading function); `stationQuery` (the address as the parameters of `GET /stations`), `stationFamily` (whose remembered year type numbers the list), `STATION_FILTERS`; a row's button and `P` (`GridRows.pickable` of `catalog-grid.js`) choose up to five stations for the comparison, the bar "Do porównania" opens it (`compareChoice`: the dataset and variable compared; I8.6) |
| `views/variable-choice.js` | the choice of a dataset's variable by its name: chips (`VariableChips`: "Kolor punktów", "Wiersz stacji") or segments (`VariableSeg`: a chart, a comparison), a list to unfold above six |
| `views/catalog-station-timeline.js` | the Timeline tab of the stations ([ADR-045](decisions/0045-station-views.md) decision 7): `StationTimeline`, an ARIA treegrid of stations × years over the pages `CatalogStations` reads (`timelineDataset`: the address's dataset, else the product's first; `timelinePage`: 200 stations of three variables, fewer of more), a station row with the years of the `color` variable ("Wiersz stacji", the map's "Kolor punktów") that expands into a row per variable; a year's cell is the API's `cell` (`full` green, `fraction` lighter in proportion to its share with a value, `none` grey hollow, `unknown` grey dashed), the column headers name the convention ("r.h. 2024 (2023.11.01–2024.10.31)", "2024 (kalendarzowy)"), one tooltip (`role=tooltip`) gives the units, the label and the longest gap; rows of one height drawn near the view only, a roving tabindex over the cells (arrows, Page Up/Down, Home/End, Enter or Space folds) |
| `views/station.js`, `views/year-type.js` | the station card ([ADR-045](decisions/0045-station-views.md) decision 10), an overlay of `OVERLAYS` (`station=<store>/<provider>/<code>`, `parseStation`) over `GET /stations/{code}` with the address's `year_type`: the header (type, river and hydrographic code, code, provider, state, the year-type switch), the location with its source, catalog date and uncertainty or the catalog's reason, "Strona stacji IMGW" (a plain link for a water gauge of IMGW-PIB), "Pokaż na mapie" and "Kopiuj ścieżkę pliku" (`paths` of the card, the person's own path first), the coverage of each variable, the tabs "Wykres" (the default), "Metadane", "Pochodzenie" and "Szczegóły techniczne" (`station_tab`), and at the drawer's foot, outside the scrolling body, one strip with the card's lines and its chart's (`SourcesStrip`, [A-ADR-055](decisions/0055-provider-attribution.md) erratum 1; „Kopiuj atrybucję” in its dialog); "Porównaj z…" in the chart's toolbar opens the comparison; `useYearType` (the address's `year_type`, else the type the person remembers for the family; a choice remembered in the person's preferences through `savePreferences`), shared with the Catalog's filter panel |
| `views/station-chart.js` | the chart of the card's tab "Wykres" ([ADR-045](decisions/0045-station-views.md) decision 11 and erratum 1), drawn by Nogat's kit chart module through `chart.js` `KitChart` ([A-ADR-060](decisions/0060-charts-are-nogats-kit-chart-module.md)): `StationChartTab` (the series `chart_dataset` and the variables `chart_variable` of the address, "Druga zmienna"; `actions`, more buttons of its toolbar for the series shown), `GET /stations/{code}/series` with `max_points` the plot's width (`plotWidthOf`, the kit's `plotWidth()` once drawn) and the address's `year_type` (its lines reported to the card's strip, `useProviderLines`); `plotSpec` makes the kit's spec of an answer: x a `date` axis of day numbers over the extent a zoom can reach, one or two unit axes (`y2` on the right), each variable's line broken at a point without a value and in each gap of its label, the band of a simplified or monthly chart (`<key>:band`), a dot for a lone value and the provider's extremes and sums as marks; the kit's gestures, keys and bar settle a range, which `writeRange` writes to `from` and `to` in whole days (`rangeOf` reads it back); `PlotFigure` holds the kit's plot (its legend in the spec) and the line under it (`.sch-readout`: what the kit's readout cannot say, a gap or an unknown value, the extremes with their dates, an annual extreme's days and half-year); `chartNote`, `chartSummary`; „Do Hydrologa” (`HandoffPanel`, [A-ADR-052](decisions/0052-station-series-to-hydrolog.md), [A-ADR-054](decisions/0054-nogat-gui-kit.md)): `GET /stations/{code}/handoff` written through Nogat's `nogat/nogat-handoff.js` (`copyHandoff` with a field for Ctrl+C where there is no Clipboard API, `downloadHandoff`), „Otwórz Hydrologa” from the session's `gui` |
| `views/station-compare.js` | the comparison of stations ([ADR-045](decisions/0045-station-views.md) decision 13, [A-ADR-060](decisions/0060-charts-are-nogats-kit-chart-module.md) decision 7), a view outside the navigation (`station-compare`): `GET /stations/compare` for the address's `stations`, `dataset`, `variable`, `year_type`, `from` and `to` with `max_points` the plots' width; a kit chart per station (`PlotFigure`, or "brak danych") over one extent and the address's range, only the last panel writing the time axis's labels, a range settled in any panel written to the address; the facts of each station as on its card, with the answer's lines in the strip under them (`SourcesStrip`; „Kopiuj atrybucję” in its dialog), "Zmienna" and "Dodaj stację" (`GET /stations` with `q` and `dataset`, at most five stations) |

**View registration.** A view is one line in `VIEWS` (`id` = the `view`
parameter and the name key in `labels/shell.js` `nav`, `icon`, `load` = dynamic
import of the module, optionally `start`, `bottom`, `count`, `admin`, and `nav: false`
for a view opened from another one), an overlay is a line in
`OVERLAYS` (`param`, `load`). The module exports by default a component
receiving `route` (an overlay also `value` and `onClose`); it keeps its texts
in `labels/<view>.js` and loads its style through `loadStylesheet`. Nothing else
in the shell changes. Views of 0.2.0: `map` (start), `catalog`,
`projects`, `store`, `setup`; overlays `file`, `own`, `compare`. The station views add
the overlay `station` (the station card) and the view `station-compare` (the
comparison of stations, `nav: false`). Today `VIEWS` holds `map`, `catalog`,
`projects`, `jobs`, `store`, `compare` and `station-compare` (`nav: false`), `setup`
and, for administrators, `accounts`, `groups`, `feedback` and `log`; `OVERLAYS`
holds `file`, `own` and `station`.

**Dictionary.** The interface does not put texts into components
(`CLAUDE.md`, DEV-2.3): `labels/index.js` assembles the shared part
`T` (`common`, `shell`, `setup`), and each view imports its own file
`labels/<view>.js`, so views do not edit the shared file. Texts have
`{nazwa}` slots filled by `t(text, values)`, and plural forms
are arrays `[one, few, many]` for `count`. Server and CLI texts
live separately in the catalog `messages/` (`message`, keys `<area>.<name>`, English and Polish).

**CSP restrictions:**

- `script-src 'self'` without `'unsafe-inline'` and `'unsafe-eval'`: no
  inline scripts and no inline import maps, so modules import relative
  paths; htm turns tagged templates into `h` calls at run time,
  without `eval`;
- `style-src 'self'`: style sheets are files attached with `<link>`
  (`loadStylesheet`);
- `worker-src 'self'` without `blob:`: MapLibre 6 runs
  `maplibre-gl-worker.mjs` as a module worker from the same origin;
- `font-src 'self'`: map labels from glyphs in the package (`GLYPHS`);
- the base maps' origins in `img-src` and `connect-src` (MapLibre fetches a TileJSON and its
  tiles through `fetch`), exactly those of `basemap_entries`, only outside offline mode; the
  kit refuses a TileJSON whose tiles leave its entry's origin before any tile is asked; CSP
  belongs to the document, so a saved change of `offline`, `basemaps`, `basemap_mirrors` or
  `basemap_extra` reloads the page (`setup.js`).

Browser tests (`tests/e2e/`, Playwright on a real
`archiwista serve`) record CSP violations (`securitypolicyviolation`,
`Tab.csp_violations` in `tests/fixtures/browser.py`) and require that there be none
— also with a base map from another origin.

---

## 10. Extension points (v0.3+)

Release scope: [`SCOPE.md`](SCOPE.md) and [SPEC 13](SPEC.md#13-roadmap-v01--v10-mvp--v1x). Previews and own data
with snapshots are already implemented (sections 2–9); below are the boundaries of the next stages.
- **Actions (v0.3).** Downloads and project actions through the Kartograf API
  (requirements KB, KC, KD and KH in [SPEC 12](SPEC.md#12-requirements-for-kartograf-and-obserwator)) arrive as new kinds of jobs in
  worker processes (`check`, [ADR-036](decisions/0036-the-plan-of-a-run.md); `download`, [ADR-037](decisions/0037-the-run-of-a-command.md)); the protocol has the
  `cancelled` state and SIGINT interruption. `services/actions.py` asks
  `Authorizer.require(principal, "store.write")` (`store_writer` or
  `store_write_for_all`) before a `download` exists, for the API, the CLI and an
  agent token alike. The source interface has the optional capability
  `ActionAdapter` ([ADR-034](decisions/0034-producer-commands-as-data.md)): `commands`, `parse`, `validate`, `format`, `availability_products` and `availability`, `check`, `run`
  (`upgrade=True`: the update mode of a re-pin), `scope` and `narrow`, `AreaCommandAdapter` ([A-ADR-049](decisions/0049-projects-in-archiwista.md)
  erratum 5): `with_area`, a call over an area of Archiwista (as its geometry
  file, else the box that encloses it), and `VersionCommandAdapter`
  (A-ADR-049 decision 10): `command_for_version`, the call that selects a stored version
  again, which `services/commands.py` keeps in the index's `version_calls` per
  producer version. `ProjectActionAdapter` ([ADR-039](decisions/0039-project-changes.md), [ADR-040](decisions/0040-project-jobs.md)) is gone with the
  producers' manifests; the project jobs (verify, check, re-pin, restore) are
  back over Archiwista's project file (`services/project_jobs.py`).
- **Team mode (v0.4, [A-ADR-013](DECISIONS.md#adr-013-team-mode-as-a-single-server-on-the-local-network), [A-ADR-046](decisions/0046-team-sign-in-sessions-and-tls.md), [A-ADR-047](decisions/0047-team-shared-work.md)).** Built so far: the `[team]`
  settings, the refusals to start, TLS and the transport rules (section 6), the
  password table and the action log of `state.sqlite` (4.2), passwords with temporary
  ones and the last administrator (`auth/passwords.py`, section 7), sign-in over HTTP
  and through the reverse proxy with the wait after failures, the sessions of team mode
  and their revocation (`api/session.py`, `api/sessions.py`, `auth/throttle.py`, 5.3),
  the screens of sign-in, accounts, groups and sharing, projects of every person, the
  scan limits, the action log with its reading, export and screen (section 7), the
  shared queue with the limits per person and the jobs view, the file download
  (`api/files.py`), and each person's preferences and path aliases
  (`api/preferences.py`, "Moje ścieżki…"). The automated acceptance checked every route
  of the permission matrix with each kind of principal; the LAN scenario ran on one
  machine and on two computers of a LAN (SMB, TLS), and a third computer is untested. Sessions live in the
  memory of a single server (`SessionStore`).
- **Second producer: Obserwator and ČHMÚ (v0.5–v0.6, [A-ADR-019](DECISIONS.md#adr-019-two-store-producers-kartograf-and-imgwtools), [A-ADR-024](DECISIONS.md#adr-024-data-sources-as-plugins-kartograf-required-imgwtools-optional),
  ADR 0032).** The `obserwator` plugin is registered in the `archiwista.sources`
  entry points group (extra `archiwista[obserwator]`, `install_requirement`):
  `src/archiwista/adapter/obserwator/` reads the Obserwator store of both providers
  through `iter_store`, judges its raw root by the marker `obserwator-store.json` and
  its data root by `obserwator-data.json` (`DataRootAdapter`, [A-ADR-056](decisions/0056-obserwator-raw-and-data-roots.md)), and
  never imports `pyarrow`; without the package the source has the state
  `not_installed`, and the producer's errors have the reason `obserwator_error`
  (`PRODUCER_REASONS`). The test plugin `tests/fixtures/second_source/` (a flat
  store without segments, sheets and links) passes through the scanner, index
  and API with no changes in the core
  (`tests/integration/test_second_adapter.py`). A store accepts Obserwator's raw
  root (`obserwator`) and data root (`obserwator_data`) beside the `kartograf`
  directory or instead of it (`StoreConfig.directories()`, section 4). One scan pass
  reads both of Obserwator's directories, each probed by its kind, and every indexed
  path stays relative to the root of its first part (`series/`, `stations/`,
  `analyses/`, `catchments/`, `profiles/` in the data root, the rest in the raw root:
  the paths of the combined store before Obserwator's ADR-017, so the index schema and
  project pins did not change; a slot listed in a tree placed in the other root is left
  out with the warning `unknown_tree`, [A-ADR-063](decisions/0063-obserwator-catchments-and-profiles.md)). A scan indexes IMGW files
  as versions of slots (`slot_key`, `provider`, observations as the history of
  a slot, datasets as segments described by the adapter) and asks the
  producer for the current version of the slots it touched, in the root each slot
  lies in
  (`CurrentVersionAdapter`: Obserwator has no links, so its `current_version`
  chooses the current version) and keeps the stations of each provider's current
  station catalog (`StationCatalogAdapter`: `station_catalog`, `read_stations`)
  and the coverage of each dataset's current series (`SeriesIndexAdapter`:
  `series_dataset`, `read_series_index`); a station's values of a series are read
  for the chart (`SeriesValuesAdapter`: `read_values`, `characteristics_dataset`,
  `extremes_of`; [ADR-045](decisions/0045-station-views.md) decision 8); the call of a stored version is Obserwator's
  `command_for_version` (IMGW-21, `VersionCommandAdapter`), and the origin of a
  version's data, which chooses the lines its providers' terms require, its
  `data_origin` (`DataOriginAdapter`, [A-ADR-055](decisions/0055-provider-attribution.md); Kartograf has none, so its
  versions carry their sidecars' attribution).

---

## 11. Performance

Reference store: 50,000 slots, 80,000 versions, 30 projects.
Targets and v0.2 results (SSD):

| Operation | SSD target | v0.2 SSD result |
|---|---|---|
| full scan / incremental scan with no changes | ≤ 120 s / ≤ 20 s | 64.8 s / 13.2–13.6 s |
| view refresh, p95 / list, p95 | ≤ 1 s / ≤ 200 ms | 441–447 ms / ≤ 162 ms |
| map footprints, about 5000, p95 | ≤ 300 ms | 229 ms (285.6 ms under load) |
| first tile of an orthophoto map 22,528 × 24,326 px, p95 | ≤ 1 s | 222 ms |
| layer thumbnail 35 sheets / 50 SM5 | ≤ 2 s | 1306 / 1234 ms |
| year preview: pan to the last tile | ≤ 2 s | p95,528 ms |
| `own_scan` 1000 files, p95 / GeoPackage snapshot 123 MB | ≤ 2 s / ≤ 15 s | 0.89–1.07 s / 5.8–6.3 s |
| index / server peak RSS | ≤ 500 MB | 263 MB / 188–202 MiB |

Map smoothness of ≥ 30 frames/s with a GPU is **unverified**:
the test environment has no hardware WebGL; SwiftShader reached
8.4 frames/s with 4532 polygon footprints.

**What in the code accounts for these numbers:**

- the incremental scan neither reads nor lists known version directories
  (the `skip_versions` mapping, section 5.1); it always reads the link sidecars and `full_sheet`
  sidecars (the current version follows from them), without hashing content;
- parallelism only where it hides share latency: parts of
  segments, heaviest first, in `scan_threads` threads; on a local
  disk a single thread (under the GIL more threads only compete — measurement
  in the docstring of `_target`);
- writes in batches within one transaction, a bounded entry queue, a less frequent
  cyclic garbage collector during the scan (`_rare_collections`), relative paths
  by cutting the prefix instead of `Path.relative_to` (`_relative`
  in the adapter);
- SQLite connections: a writer with a large page cache and `mmap`, server readers
  without `mmap` and with small memory (RSS), `wal_autocheckpoint = 8192`;
- queries: keyset pagination instead of `OFFSET`, R*Tree for the map,
  above `MAP_FOOTPRINT_LIMIT` (5000) footprints a grid with counters
  (`grid_columns` ≤ `MAX_GRID_COLUMNS`), FTS5 with one row per slot,
  SHA-256 prefix (8–64 hexadecimal characters) through the `versions_sha256` index;
- the coverage of a page of stations: its years read in one query per year type
  as plain tuples (`SeriesYear` is a named tuple), and a year of the Timeline
  built as a record (`TimelineYear`) without validation (`GET /stations/timeline`,
  200 stations of H, Q and T over 75 years: p95 263–271 ms on the development
  machine, [SPEC 4.5](SPEC.md#45-performance) 300 ms);
- server: `TCP_NODELAY` set by each accepted connection, over TLS too (without the
  Nagle delay of about 40 ms per request; asyncio sets it only on sockets that report
  `IPPROTO_TCP`, which an accepted one on macOS does not), the interface draws only the
  catalog rows close to the view.

Performance tests (skipped by default, markers `perf` and `smb`):
`tests/perf/test_store_50k.py`, `test_scan_perf.py`, `test_index_perf.py`,
`test_api_perf.py`, `test_previews_perf.py`, `test_own_data_perf.py` and, for the
warm-up of v0.3, `test_warm_perf.py`; `test_large_set_perf.py` pins, closes, shows and
exports a generated set of 60,000 sheets. The page of the
Timeline: `tests/integration/test_station_timeline_api.py` (`-m perf`, a synthetic
index of its own).

---

## 12. Tests

The test tree (DEV §10; how to write a test: [`CLAUDE.md`](../CLAUDE.md), "Project rules"):

- `tests/unit`: the fixture `index` is an empty index over a generated store;
- `tests/integration`: real worker processes and HTTP: the scanner, the jobs, the CLI equal
  to the API, the agent flow;
- `tests/contract`: the public API of the producers, the import boundary, the error
  registry, the answers against Nogat's schemas, the README examples;
- `tests/e2e`: a real `archiwista serve` driven by Chromium (and by Firefox where the
  engine matters);
- `tests/perf`: measurements on explicit stores (section 11);
- `tests/fixtures`: `make_store.py` generates a Kartograf store, also one of 50,000 slots
  from the command line.

Markers left out by default: `live` (the network and real services; a real store in
`ARCHIWISTA_LIVE_STORE`), `perf` (the synthetic store of 50,000 slots on an SSD in
`ARCHIWISTA_PERF_STORE`) and `smb` (that store on a real SMB 3 share in
`ARCHIWISTA_SMB_STORE`, the local index directory in `ARCHIWISTA_SMB_WORK`).

Isolation (`tests/fixtures/isolation.py`, applied in `tests/conftest.py`): every test runs
as on a computer without the producers' settings. `nogat.toml` is an empty file, and
`NOGAT_*`, `KARTOGRAF_*` and `OBSERWATOR_*` lead every default root and directory into a
canary tree that must stay empty, so a test after which anything lies there fails (a
producer call that names no store root wrote into a default root). An `AppPaths` built
directly keeps the local state, the caches and the copies of the state database in its data
directory. A test that runs a real `archiwista` process (`archiwista serve`, or a command
through `subprocess`) sets `XDG_STATE_HOME` and `XDG_CACHE_HOME` beside `XDG_CONFIG_HOME` and
`XDG_DATA_HOME`, so its index, job logs and caches stay in the test's directory
([A-ADR-067](decisions/0067-local-state-under-state-dir.md)).

# PROGRESS: Archiwista

Current state only (DOC-6.1). Branch, tag and remote state: ask git (`git status`,
`git log --oneline -10`). History: the git log, [CHANGELOG](CHANGELOG.md), the plans'
Results in `docs/plans/` and the ADRs; the Polish session notes that used to live here
are in git (`docs/PROGRESS.md` before the commit that introduced this file).

## Status

0.9.0 on `develop` (2026-12-13), not released: the plan [`2026-12-13-archiwista-0.9.0.md`](plans/2026-12-13-archiwista-0.9.0.md) built in four branches, each merged after review (its Results): the index, job logs, scratch and caches under `state_dir` and `cache_dir` with the server's daily copy of the state and `archiwista state backup` ([A-ADR-067](decisions/0067-local-state-under-state-dir.md)), `GET /api/v1/server` and `--lang`, Nogat's `tokens.css` with the dark theme, „Motyw” and the kit mark ([A-ADR-068](decisions/0068-nogat-visual-identity.md)), and the kit's map corners on the map and the comparison ([A-ADR-054](decisions/0054-nogat-gui-kit.md) erratum 13). The command form (G3) moves to 0.10.0, as neither Nogat #5 nor Obserwator #20 is done. The release waits for the author's approval in Nogat's next release round.

Release 0.8.0 (2026-12-13, a minor from `develop` on `chore/release-0.8.0`; Nogat's release round v0.9.0, candidate-24, verified by verify-candidate run 49056540145, approved by the author on 2026-12-13): the download schedule ([A-ADR-065](decisions/0065-download-schedule.md)), the default store and project directory of `nogat.toml` and a project's store without `root` ([A-ADR-066](decisions/0066-default-store-and-projects-from-nogat-toml.md)), with the pin Obserwator `v3.10.0` (`>=3.9.0,<4`; `develop` pinned its commit `efda7db` while the release was pending, REL-5.3; 0.7.3 `v3.9.8`), REL-6.4; Kartograf stays `v0.12.0`. Production (`<data-dir>/archiwista-public/app`) is untouched; its deployment is the coordinator's.

Release 0.7.1 (2026-12-08, a patch from `develop`, the merge of `fix/national-providers`; approved by the author on 2026-12-08: „Poprawke do Archiwisty wdroz przed Obserwatorem”): every provider's attribution lines and name from Obserwator 3.9.0's registry (SMHI, Syke and FMI, and the lines PIG-PIB, CAMELS-PL and Copernicus Marine lacked), export folders by provider, Obserwator `v3.9.0` (`>=3.9.0,<4`). Before it, release 0.7.0 (from `develop` `05d5595`, the merge of `feature/map-extent-and-footprints`;
tag `v0.7.0` on `main` `a3be3f1`, deployed on 2026-12-07 20:20): a minor by REL-2.1, requested by the
author on 2026-12-06, merge and release approved by the author on 2026-12-06 (Archiwista map
fixes: merge and release) and by the author's delegation to Fable on 2026-12-06 („Wszystkie
pytania rozwiaz wg rekomendacji Fable.”). It holds [A-ADR-064](decisions/0064-map-extent-and-unit-outlines.md) (plan
[`2026-12-06-map-extent-and-footprints.md`](plans/2026-12-06-map-extent-and-footprints.md)): the map opens on the whole extent of the data
(`extent` in `GET /map/footprints` and `GET /map/stations`; only a person's move writes the
position; a page opened anew at an address holding nothing but a position frames the data;
the button „Pokaż cały zasięg danych”), and a file of one administrative unit (a BDOT10k
county) is drawn as its unit's boundary from Kartograf 0.11.0 (its ADR-065), with the map's
simplified copy (`version_shapes.display`) and the mark of a footprint still waiting for its
boundary (`versions.outline_pending`). The pins are Kartograf `v0.11.0` (`>=0.11.0,<0.12`)
and Obserwator `v3.7.0` ([A-ADR-024](DECISIONS.md#adr-024-data-sources-as-plugins-kartograf-required-imgwtools-optional) erratum 10: its `profiles/` listed, [A-ADR-063](decisions/0063-obserwator-catchments-and-profiles.md) erratum 1);
the e2e helper `pan_and_zoom` of `test_plan_window.py` no longer needs the drag alone to
write the position (develop's CI flake of 2026-12-07). On production (2026-12-07): the first
start completed the index in place; the full scan (20:20–20:48, 1.6 GB peak) wrote 80,369
entries, 0 new problems, and left no footprint pending: all 56 BDOT10k counties are drawn as
their PRG boundaries (rollback `~/data/deploy-2026-12-07-archiwista-070/ROLLBACK.md`). Nogat's visual identity, step 5
(`tokens.css`, the dark theme), is left to the author: it needs an Archiwista plan he
approves (Next 11); so are the author's items of [A-ADR-061](decisions/0061-nogat-shared-base-maps.md) (Next 15).
Release 0.6.0 (A-ADR-063: Obserwator's `catchments/` and `profiles/` in the data root and the
scan's warning `unknown_tree`) is tagged `v0.6.0` on `main` and merged into `develop`.

| Component | State | Note |
|---|---|---|
| v0.1 "Browser", v0.2 "Previews" | done | released as 0.1.0 and 0.2.0 on `develop`, not tagged and not merged into `main` (the author's decision); the v0.2 criterion of 30 frames per second with 5,000 footprints is unverified (blocked below) |
| v0.3 "Actions" | done | plan [`docs/plans/2026-10-25-archiwista-next.md`](plans/2026-10-25-archiwista-next.md) Part 3, A1 to A14 ([ADR-034](decisions/0034-producer-commands-as-data.md) to [ADR-044](decisions/0044-one-job-per-row.md)); report [`docs/reports/v0.3-measurements.md`](reports/v0.3-measurements.md); its project actions (A7, A8, A13) are replaced by [A-ADR-049](decisions/0049-projects-in-archiwista.md). In release 0.3.0; not built: Next 13 |
| v0.4 "Team" | done | plan [`docs/plans/2026-10-26-plan-v0.4.md`](plans/2026-10-26-plan-v0.4.md) T1 to T12 ([ADR-046](decisions/0046-team-sign-in-sessions-and-tls.md), [ADR-047](decisions/0047-team-shared-work.md)); the LAN runbook ran on 2026-10-30 on one machine and on the LAN (SMB 3.1.1 share, TLS, two computers with three people's sessions; a third computer untested; [`docs/reports/v0.4-lan-runbook.md`](reports/v0.4-lan-runbook.md), Next 8). In release 0.3.0 |
| Projects ([A-ADR-049](decisions/0049-projects-in-archiwista.md) and its errata 1 to 11, [A-ADR-062](decisions/0062-english-project-folders.md)) | done | `archiwista-project.json` (`archiwista-project/1`) with its area files in `areas/` (`obszary/` in a project of 0.5.0's names until `project-migrate`, 0.5.1); sets („Zestaw”) open or closed with their pins; the jobs verify, check, re-pin and restore; the card's „Przepnij” and „Przywróć brakujące” open the plan window of the set's check ([ADR-042](decisions/0042-actions-in-the-interface.md) erratum 2); exports in `exports/<name>/`. In release 0.3.0 |
| Data output (DEV §19, ECO-051) and `nogat.toml` | done | store markers and roots, the producers' default roots offered in the wizard, tests isolated from the producers' settings ([ADR-031](decisions/0031-judge-the-store-marker-in-the-adapter.md), [ADR-033](decisions/0033-offer-the-default-root-in-the-wizard.md)); `data_dir`, `cache_dir`, `lang` and the table `gui` of `nogat.toml` ([A-ADR-053](decisions/0053-nogat-toml.md)) |
| Obserwator source and station views | done | Obserwator stores indexed, stations, series coverage, the station map, Katalog list, Timeline, card, chart and comparison ([ADR-032](decisions/0032-imgwtools-source.md), [ADR-045](decisions/0045-station-views.md)); monthly charts and annual extremes ([A-ADR-051](decisions/0051-monthly-and-annual-charts.md)); a station's series handed to Hydrolog through Nogat's kit, with „Dane” and „Zmienna” ([A-ADR-052](decisions/0052-station-series-to-hydrolog.md), [A-ADR-054](decisions/0054-nogat-gui-kit.md)) |
| Obserwator's commands and its two roots ([A-ADR-050](decisions/0050-obserwator-commands.md), [A-ADR-056](decisions/0056-obserwator-raw-and-data-roots.md)) | done | each store names Obserwator's raw root (`obserwator`, `obserwator-store.json`) and its data root (`obserwator_data`, `obserwator-data.json`, read only), each probed by its kind (reason `wrong_root`); Archiwista runs only `store sync` into the raw root. Obserwator's catalog kind `synop` (its daily synoptic data, Obserwator ADR-022) is shown as `synoptic`, „stacja synoptyczna”; its four download-only datasets (ADR-023) are not indexed. Limits: series and station catalogs are built by Obserwator offline, so a project's pins of them are `not_checkable`; Obserwator has no run mode that keeps the stored versions (a restore takes the source's current file); `pmaxtp sync` is not in Archiwista's catalog (A-ADR-050 option C) |
| The providers' lines ([A-ADR-055](decisions/0055-provider-attribution.md) and its errata 1 to 5) | done | `attribution` and `terms_notice` on every station, map, Katalog, version and comparison answer, the CLI, `ATTRIBUTION.txt` in exports and the hand-off; one compact strip of Nogat's kit per view or overlay, the terms linked, the G and Z lines of station catalogs' sidecars, one CP without the detail of processing (ECO-071); ČHMÚ's origins `chmu_file` and `chmu_processed` (ECO-082). Not in PNG previews (Next 6) |
| Nogat's GUI kit ([A-ADR-054](decisions/0054-nogat-gui-kit.md) and its errata 1 to 13) | done | kit 1.5.0 of Nogat's tag `std-1.9` (`99dbb61`) in `web/nogat/` (byte for byte, checked against `nogat-kit.json` and `nogat.json`): the menu „Aplikacje”, the hand-off (saved as `archiwista_handoff_<subject>.json`, ECO-083), the strip `<nogat-sources>`, the base maps ([A-ADR-061](decisions/0061-nogat-shared-base-maps.md)), the chart module ([A-ADR-060](decisions/0060-charts-are-nogats-kit-chart-module.md)), „Zgłoszenia” on `<nogat-admin-feedback>`; the map legend `<nogat-map-legend>` and the base-map control `maplibreBasemapControl` hold the corners of the map and of the comparison since 0.9.0 (erratum 13); the command form is copied and unused (DEV-15.17 in `CLAUDE.md`, Deviations; G3 of the plan of 0.9.0 moves to 0.10.0) |
| User guide `/guide` ([A-ADR-048](decisions/0048-the-user-guide.md)) | done | 14 Polish slides with 13 pictures (0.8.0 added „harmonogram”, `08-schedule.webp`), served without a session, „Instrukcja” in the top bar; no link on the sign-in page; its pictures need taking again when the views they show change; from 0.5.1 at `/guide`, `/instrukcja` a permanent `308` (A-ADR-048 erratum 2); its 13 pictures were taken again in 0.9.0, in the tokens' look with the map's corners, and its slide „Orientacja” names the corners |
| Nogat standard 1.9 | done | audited on 2026-12-13 against the tag `std-1.9` (Nogat `99dbb61`) on `chore/standard-1.9`: the copies of the tag (`schemas/nogat/`: the error registry of 1.9 with `_errors.py` generated again, `result-1`, `commands-1` and the newly copied `command-list-1` with `computation_version`, `handoff-1`; kit 1.5.0), CI's audit list of the template, and every remaining deviation by its ID in `CLAUDE.md`. Earlier: 1.0's structure and tooling ([A-ADR-030](decisions/0030-adopt-the-nogat-standard-2-1.md)), 1.1 in 0.3.3, 1.7's English names and social preview in 0.5.1, 1.9's schedule and paths in 0.8.0 ([A-ADR-065](decisions/0065-download-schedule.md), [A-ADR-066](decisions/0066-default-store-and-projects-from-nogat-toml.md)); the deviations that need the author: Open questions |
| Download schedule ([A-ADR-065](decisions/0065-download-schedule.md); Nogat plan `2026-12-12-archiwista-download-schedule.md`, step A1; ECO-113) | done, in 0.8.0 | `feature/download-schedule`, merged: `[[schedule]]` and `[schedule_alert]` of `config.toml`, `jobs/oncalendar.py` (systemd's `OnCalendar` with a named zone), `DownloadScheduler` and `RunPlanner` (`jobs/downloads.py`: a run per elapse, none twice, `after`, `catch_up`), `ScheduleAlerts` (`jobs/alerts.py`), `/schedule` with `schedule.manage`, `archiwista schedule list|reload`, the doctor's checks, the tab „Harmonogram” of „Zadania”; `fix/plan-selection-last-years`: a kept plan of `store sync` stands for every option of Obserwator's rule beside a plan (`_SELECTION`, `last_years` among them). Tests: `tests/unit/test_oncalendar.py`, `test_downloads.py`, `test_schedule_alerts.py`, `tests/integration/test_schedule_api.py`, `tests/e2e/test_schedule_view.py`, `tests/contract/test_obserwator_actions.py` |
| Default store and project directory of `nogat.toml` ([A-ADR-066](decisions/0066-default-store-and-projects-from-nogat-toml.md); Nogat plan `2026-12-12-one-place-for-paths.md`, step S2; DEV-18.7) | done, in 0.8.0 | merged from `feature/download-schedule-paths` into `feature/download-schedule`: without `[[stores]]` the store `nogat` („Magazyn domyślny”) from the producers' default roots that exist with their marker, and `<data_dir>/projects` as the first project directory, derived at each start and never written (`derived` in `GET /settings`, the doctor names them); the wizard shows them read-only; a project's `stores[].root` optional within `archiwista-project/1`, none written for the default store, which Hydrograf 0.8.4 reads (its ADR-095). Test: `tests/integration/test_default_store.py` (a project without `root` opens where its store moved) |
| Test server :8090 | done | https://archiwista-test.debever.pl, user unit `archiwista-public.service`, which runs the checkout `<data-dir>/archiwista-public/app-073` at `v0.7.3`; it is retired when Archiwista on Magazyn reads its stores (Next 0). One store, `agent-tmp` („Magazyn agent-tmp”, kind share), the author's single place for downloaded data (2026-11-15): `kartograf` = `<share>/agent-tmp/kartograf` and `obserwator` = `<share>/agent-tmp/obserwator` on the NAS (CIFS), `obserwator_data` on the private host's local disk (processed, served fast). Projects `h07` (4 sets, 2909 pins) and `kaczawa` (Hydrograf :8080's Kaczawa, set `2026-1`, 205 pins) use `agent-tmp`, 0 missing; one known problem (`missing_sidecar` of an `.aux.xml`). State schema 1 and index schema 1 since `1c18fb3`. Backups in `<data-dir>/archiwista-public/backup-2026-12-12-v073/` (the newest), rollback steps in `<data-dir>/archiwista-public/backup-2026-11-13/ROLLBACK.txt` |
| Producers' pins | done, in 0.8.0 | Release 0.8.0, `chore/release-0.8.0`: Obserwator `v3.10.0` (extra `obserwator`, `>=3.9.0,<4`; `chore/candidate-24-pins` and `chore/candidate-24-pins-2` pinned its commit `efda7db`, its O1, while its release 3.10.0 was pending, REL-5.3) and Kartograf `v0.12.0` (`>=0.12.0,<0.13`) as in 0.7.3, in `pyproject.toml` and `uv.lock`. Release 0.7.3, `hotfix/0.7.3` ([A-ADR-024](DECISIONS.md#adr-024-data-sources-as-plugins-kartograf-required-imgwtools-optional) erratum 12): Obserwator `v3.9.8` (extra `obserwator`, `>=3.9.0,<4`) and Kartograf `v0.12.0` (`>=0.12.0,<0.13`) as in 0.7.2, in `pyproject.toml` and `uv.lock`. Release 0.7.2, `hotfix/0.7.2` (A-ADR-024 erratum 11, [A-ADR-001](DECISIONS.md#adr-001-separate-project-kartograf-as-a-dependency) erratum 7): Kartograf `v0.12.0` (`>=0.12.0,<0.13`) and Obserwator `v3.9.7` (extra `obserwator`, `>=3.9.0,<4`). Release 0.7.1 pinned Kartograf `v0.11.0` and Obserwator `v3.9.0` (`>=3.9.0,<4`). For 0.7.0: `feature/map-extent-and-footprints` ([A-ADR-064](decisions/0064-map-extent-and-unit-outlines.md), A-ADR-024 erratum 9): Kartograf `v0.11.0` (`>=0.11.0,<0.12`); `chore/release-0.7.0` (A-ADR-024 erratum 10, [A-ADR-063](decisions/0063-obserwator-catchments-and-profiles.md) erratum 1): Obserwator `v3.7.0` (extra `obserwator`, `>=3.2.0,<4`), which lists `profiles/`; both in `pyproject.toml` and `uv.lock`. Releases 0.5.1 and 0.6.0 pinned Kartograf `v0.10.1` (`>=0.10.0,<0.11`) and Obserwator `v3.5.1` (A-ADR-024 erratum 8); release 0.5.0 Kartograf `v0.10.0` and Obserwator `v3.5.0` (A-ADR-024 erratum 7); releases 0.4.1 to 0.4.4 Kartograf `v0.9.0` (`>=0.9.0,<0.10`) and Obserwator `v3.2.1`, `v3.3.0`, `v3.3.1`, `v3.3.2`; release 0.4.0 `v0.8.2` (`>=0.8.0,<0.9`) and `v3.2.0` |
| Obserwator 3.1.0 for Nogat's release round of 2026-11-21 | done, in 0.3.3 | `chore/obserwator-3.1.0`, merged (`58f4c5c`); Obserwator 3.1.0, Kartograf `v0.8.2`; a series version of chosen stations and years (Obserwator ADR-026) is read as any version (`tests/integration/test_obserwator_subset.py`, [SPEC 4.8.4](SPEC.md#484-coverage-and-series-labels)), ČHMÚ's snow files and variables ([SPEC 4.8.6](SPEC.md#486-čhmú-stations-cz-from-v06)); Nogat's `handoff-1.schema.json` of `263e83c` (Nogat plan `2026-11-19-hydrolog-0.9.0-consumers.md`, step 6). Full gate passed on `4d42cf7` (3,049 passed, 93.32 %, 3,249 s) |
| Obserwator 3.2.0, Archiwista's A1 (Nogat ECO-084, ECO-085; [A-ADR-059](decisions/0059-obserwator-3.2.0.md)) | done, in 0.4.0 | `feature/obserwator-3.2.0`, merged (`24a43d6`): tier and publication of a version (`Version.tier`, `Version.publication`, the CLI's version lines, the badges of the „Katalog” and the file card; downloads unchanged, signed-in people download private versions); ČHMÚ's groundwater stations (`groundwater_kind`, the diamond, the kind filter, the location sources and the variables `H_asl`, `spring_yield`); weekly and hourly series indexed with their coverage (`index/series.py`: the week of its Monday, UTC hours; `join_months` of the monthly slots, `months` in the station and dataset answers, „Miesiące szeregu”); no hourly or weekly chart (`400 no_chart`); `skipped_series` and `series_skipped` for an unknown unit; the index completed in place at schema 1 (`initialize` gives `completed`). Tests: `tests/e2e/test_version_tiers.py`, `tests/e2e/test_groundwater_stations.py`, the fixture store `tests/fixtures/obserwator_tiers.py` (`tiers_store`) |
| Providers' national names and the files Archiwista names (Nogat ECO-082, ECO-083, DEV-2.5, DEV-19.21; [A-ADR-032](decisions/0032-imgwtools-source.md) errata 3 and 4, [A-ADR-055](decisions/0055-provider-attribution.md) erratum 5) | done, in 0.3.3 | merged into `develop` (`bfd42c8`): the providers `IMGW` and `CHMU`, the keys `cz.chmu.*`, each provider's slugs and store directories `imgw_*` and `chmu_*` (`stations/versions/imgw_stations` beside `chmu_stations`; PMAXTP's product `imgw_pmaxtp`), a station's `location_source` the key of its dataset; old names are neither read nor translated, the index is rebuilt from a data root Obserwator 3.1.0 built; the files Archiwista names for a person are `archiwista_<content>_<qualifiers>.<extension>` (`file_names.py`) |
| Every format at version 1 (Nogat REL-1.4, ECO-072) | done | merged and deployed (`1c18fb3`): the state backup `archiwista-state/1` (a `/2` copy still imports), the job protocol 1, the index schema 1 (an index of another number is rebuilt) and the state schema 1 in one migration (a database numbered 5 is renumbered when it opens; schema 2 to 4 no longer opens) |
| Project files readable by the folder's group ([A-ADR-058](decisions/0058-project-files-take-the-folders-permissions.md), finding E2-01 of the scenario test of 2026-11-15) | done | merged as `800231c`: what Archiwista writes in a project's directory takes the folder's permissions instead of `umask 077`; its full gate: 3,025 passed, 2 failed only through TMPDIR in a setgid directory (E7-12, Next 14) |
| Gate | done | 2026-12-13, 0.9.0: the full gate is OOM-killed at 41 % in the agents' 3 GB scope, so every branch after `feature/server-and-lang` ran it in parts without coverage (lint, mypy, tests, e2e, commits) and CI gave the full run with coverage: `feature/server-and-lang` tests 3,274 passed, e2e 332; `feature/tokens-dark-theme` 3,278 and 336; `feature/local-state` 3,307 and 332; `feature/map-corners` 3,278 and 337. 2026-11-23, `feature/obserwator-3.2.0` (0.4.0, Obserwator `v3.2.0`): the full gate passed, 3,132 passed, 93.36 %, 3,293 s. Nogat's `set verify` of candidate-11 (Obserwator `4bf0ce3`) passed; in one of its runs `tests/integration/test_jobs.py::test_worker_logs_warnings_and_errors_as_app_records_and_deletes_nothing` failed once and passed alone 5 of 5 (a race, Next 2). 2026-11-22, `chore/copies-round` (Obserwator `4bf0ce3`): the full gate passed, 3,059 passed, 93.69 %, 4,200 s. 2026-11-22, `chore/round-integration` (`37346f1`, Obserwator `de06926`): the full gate passed, 3,059 passed, 93.69 %, 4,576 s. The gates of its merged branches had failed only under load: `feat/phone-sources-strip` 17 (preview warm-up and `serve` tests, timeouts in a run of 3 h 28 min) and `fix/national-provider-names` 2 (`test_pasted_command.py` offline, `test_jobs.py::test_second_index_job_for_store_conflicts`); each passed alone on the integration branch. |
| CI (Linux) | done | `ci.yml` runs the gate (Python 3.12, the required check, and 3.15), the suite without the extra `obserwator` and a dependency audit; every job passed on `develop` at `1c18fb3`, `7a11c76` and `747ee1f` (2026-11-14 and 2026-11-15), and on `e1ff896` (the merge of `chore/release-0.8.0`, run 49079851109) on its second attempt, after one flaky e2e test failed the first (Next 2). `live.yml` ran once, on its schedule of 2026-11-09 (`90c5ac9`), and passed (Next 9). 0.9.0: the plan's merge (run 49128893443), `feature/server-and-lang` (develop 49147012438), `feature/tokens-dark-theme` (branch 49141109714, develop 49153461587), `feature/local-state` (branch 49141107627: Python 3.12 3,611 passed, coverage 93.73 %; develop 49161661179) and `feature/map-corners` (branch 49141142899 and 49153667844) passed |
| v0.5 "IMGW stations", the rest | blocked | its built part (the Obserwator source and the station views above) is in release 0.3.0 with Obserwator 3.0.0, in 0.3.3 with Obserwator 3.1.0 and in 0.4.0 with Obserwator 3.2.0; the archive badge of the stations ([SPEC 9.2](SPEC.md#92-resources), 4.8.4) and the input archives of the station card need a producer capability the source interface lacks |
| v0.6 "PL + CZ" | blocked | Kartograf KF (merged PL + CZ surface) |
| Producer requirements behind open gaps | blocked | „U źródła” offers only NMT, NMPT and LAZ until Kartograf KD-3/KD-4 (meanwhile paste the producer's command, which „Obszar polecenia” runs on a project's area); plans show „rozmiar nieznany” until Kartograf KH; the „pobrane” badge cannot match LAZ, whose sidecar records no survey work (Kartograf `docs/PROGRESS.md` Next 30); A15 waits for Kartograf KB-7; Archiwista's later versions need KA-4, KB-1 to KB-5, KB-7, KC-1 to KC-3, KD-1 to KD-4, KH |
| GPU measurement (v0.2) | blocked | 30 frames per second or more with 5,000 footprints needs hardware WebGL; the test account has no access to `/dev/dri/renderD128` |

## Next

0. Archiwista on Magazyn, the server that holds the data (Nogat plan
   `2026-12-12-archiwista-on-magazyn.md`, decisions M1 to M8): M0 is done (Archiwista `v0.7.3`
   under the author's account on Magazyn, team mode at `https://archiwista.lan`, no store yet),
   and step M1's releases are out in Nogat's set v0.9.0 (Archiwista 0.8.0 with the schedule and
   the paths, Obserwator 3.10.0 with O1, Hydrograf 0.8.4 with S3). Next: Archiwista 0.8.0 on
   Magazyn; the stores and projects copied to `/magazyn/data/nogat/` (M2, M3); `nogat.toml` on
   both hosts and Archiwista's `config.toml` without stores, so its default store and project
   directory come from `nogat.toml` (M4, [A-ADR-066](decisions/0066-default-store-and-projects-from-nogat-toml.md)); the schedule in place of the private
   host's download timers, with Magazyn's own alert command (M5, [A-ADR-065](decisions/0065-download-schedule.md)); the old test
   server retired (M6) and a daily backup of `state.sqlite` (M7). With M4 the memory
   measurement the author asked for on 2026-12-12 („Na razie zrobimy tylko pomiar”): the
   runbook's `pomiar-pamieci.sh`, started before the restart, samples every 10 s the unit's
   cgroup and each of its processes (the server, the scan, preview builds, download jobs)
   through the first scan, the preview builds and the first scheduled night; no memory setting
   changes (the unit has `MemoryMax=3G`) until the agent has read it.
   After 0.9.0's release, its upgrade on Magazyn with the author (the plan's „Magazyn after
   0.9.0”, a runbook step): a ZFS dataset for the state and the caches outside
   `/magazyn/data/nogat`, named by `state_dir` and `cache_dir` in Magazyn's `nogat.toml`
   (question 3); Samba's `veto files` for `archiwista/` and `backup/archiwista/` on the share
   `[nogat]` (question 4); and the runbook's backup timer disabled, as the server copies the
   state itself every day.
1. Hydrograf's admin panel cannot re-process from a store; the author moved that fix to the
   release after the first joint release (2026-11-15). Kaczawa's re-processing runs from the
   command line with project `kaczawa`, set `2026-1` (Hydrograf PROGRESS).
2. Flaky tests, for the next release:
   - `tests/e2e/test_compare.py::test_fade_slider_changes_opacity` failed once on `develop`
     (CI run 49079851109, attempt 1, the gate on Python 3.12; the second attempt passed):
     `OPACITY_B` called `getComputedStyle` on a non-Element (`TypeError: … parameter 1 is not
     of type 'Element'`) right after the slider „Widoczność B” showed 50, so
     `.cmp-pane.b .maplibregl-canvas` was not in the page yet; [INFERENCE] map B had not
     created its canvas. Not fixed: the test would wait for that canvas before reading it.
   - `tests/integration/test_jobs.py::test_worker_logs_warnings_and_errors_as_app_records_and_deletes_nothing`
     failed once in Nogat's `set verify` of candidate-11 and passed alone 5 of 5: a race, not
     fixed. The earlier inference (the worker's warning „Job … interrupted” written after the
     state `cancelled`) does not hold: the supervisor sets `cancelled` only after
     `process.wait()`, and the worker writes the record synchronously (`os.write`). Likelier
     causes: the interrupt lands outside the runner's `try` in `jobs/worker.py` (about lines
     306–319) when the scan has already finished, or the 30 s `faulthandler` or the killer
     stops a stalled exit. Settling it needs the failing run's job log.
   - Still open in the page: `src/boot.js` loads the page once more when an import fails,
     and Firefox fails the imports of a page being left the same way, so leaving the page
     while its modules load reloads the page it left (probe: `page.goto` fails with
     `NS_BINDING_ABORTED`, a link ends on the old address). When the import fails the page
     cannot tell this from a network change (`pagehide` comes later); it needs a decision.
   - Still open in Chromium: with a network change (`net::ERR_NETWORK_CHANGED`) at 7 s of
     the reproduction of `test_sign_in.py::test_a_temporary_password_is_changed_before_the_shell_opens[chromium]`
     an import neither resolved nor failed in 45 s (no reload, no message); [INFERENCE]
     Chromium left a request pending. A time bound in `boot.js` would cover it, but its
     mechanism is not confirmed.
   - Fixed: `test_map_previews.py::test_year_buttons_select_layer_and_tiles` (the test
     waits for the map to frame the area, 0.3.2), the boot's reload after a failed import
     (`4704325`, 0.3.2), `Tab.settle` waiting for a request Chromium dropped
     (`test_pinning.py`, the fixture forgets the requests of a document left, 0.3.3) and
     Firefox's page errors on leaving a page (`api.js` `readBody`, the shell's stylesheets
     and a card's modules; `test_shell.py::test_loads_the_browser_stops_on_leaving_a_page_raise_no_error_of_the_page`,
     0.3.3); the causes are in the [CHANGELOG](CHANGELOG.md) and the git log.
3. The author decides: „Pobierz CSV” on the station card, through Obserwator's
   `export_series` (CSV with the provider's attribution); today a series leaves as the
   hand-off JSON, the parquet path, or a Python call of `obserwator.export_series`.
4. The author decides: a `request` to Obserwator to keep the precision of an occurrence
   date IMGW-PIB publishes without a day (`2020-03`), which the store keeps as the month's
   first (plan [`2026-11-05-monthly-annual-charts.md`](plans/2026-11-05-monthly-annual-charts.md#risks), Risks).
5. A welcome dialog for a first visit and its slide in the guide `/guide`; it shows
   the full lines and terms of the data on screen with the kit's `fillSources` (Nogat
   DEV-20.5). Until then the dialog of each view's strip is the only place for them.
6. The providers' lines ([A-ADR-055](decisions/0055-provider-attribution.md)): draw them in PNG previews (DEV-20.5; today they are
   shown only inside views that carry the lines); the regulamin of DEV-15.7 (ECO-061; its
   files are in the kit's copy, but Archiwista serves no `regulamin.html`, as it runs
   without `[nogat.operator]`).
7. A re-pin of a producer to a commit for a coming release round (REL-5.3, REL-5.6): `uv lock
   --offline` resolves a commit only from uv's git database (`~/.cache/uv/git-v1/db/`), so
   fetch the producer's branch into it, change the commit in `pyproject.toml`, `uv lock
   --offline`, `uv sync --locked --all-extras`.
8. The author: the runbook's scenario on a third computer (the LAN run of 2026-10-30 had
   two computers with three people's sessions); a full `scripts/gate.sh` on the Mac; the
   live run of `tests/integration/test_live_actions.py` (`ARCHIWISTA_LIVE_ACTIONS=1`)
   and the SMB run of v0.3 criterion 8.
9. CI: read the weekly `live.yml` runs; without `ARCHIWISTA_LIVE_STORE` and
   `ARCHIWISTA_LIVE_ACTIONS` its store and action tests skip there (Next 8 runs them).
10. Use `kartograf.testing` instead of the hand-made `tests/fixtures/make_store.py` where
    it covers the case (DEV-10.6).
11. The plan of 0.9.0, [`2026-12-13-archiwista-0.9.0.md`](plans/2026-12-13-archiwista-0.9.0.md),
    is built on `develop` (its Results) but for G3, the kit's command form, which moves to
    0.10.0 until Nogat #5 and Obserwator #20 close its gaps (DEV-15.17 stays in `CLAUDE.md`).
    0.9.0 is released with the author's approval in Nogat's next release round.
12. AGI-4.1: a top-level `schema` (`archiwista-<kind>/1`) in every API response and
    `--json` output, added with the catalog work (the author's decision of 2026-11-09);
    until then the deviation of `CLAUDE.md` (AGI-3.2, AGI-4.1, AGI-4.2) stands.
13. Known gaps of Archiwista: v0.3's units colouring on the map (A12, M7) is not built;
    "one job per row" options B (a sheet list in Kartograf's hint) and D (a longer
    `PLAN_REFRESH_TTL_S`) are open; a variant without a default format and a plan with
    conflicts are untested in the browser (the stand-in has neither). Availability rows:
    the badge does not tell height systems apart; a LAZ variant has no default format and
    no size ([ADR-017](DECISIONS.md#adr-017-grouped-variants-without-file-format) names ASC and GeoTIFF); the row details of [SPEC 6.4](SPEC.md#64-coverage-labels) are not built.
    „Pokaż wynik na mapie” does not carry the Katalog's „Wariant” filter. The project
    card follows a job it started or the one a `409` names, not a job of the project
    started elsewhere. A map layer pins at most 500 versions. The white rectangle over
    the map that the author reported was not reproduced.
14. Known problems from Nogat's integration run of candidate-5 and the scenario test of
    2026-11-15 and 2026-11-16 on the Barycz and the Bóbr (its report's section 4; "§6 B3"
    names a row of its section 6), open after 0.4.0. Fixed: C2, C6, E2-06 and E7-01 in 0.3.1;
    E3-05, E7-12, G01-1 and §6 B1 in 0.3.2, and E7-03 documented there ([USAGE](USAGE.md) mounts an
    encrypted SMB share with `rsize=wsize=1048576`; this computer's `/etc/fstab` still mounts
    `agent-tmp` with the default, the author's change); the [CHANGELOG](CHANGELOG.md) has each.
    - C3: `tests/e2e/test_station_chart.py::test_an_incomplete_year_is_a_hollow_dot_whose_tooltip_names_the_missing_half[firefox]`
      and `tests/e2e/test_stations_map.py::test_legend_counter_and_chips_stand_beside_the_map[firefox]`
      crash the page with Playwright 1.65.2 and Firefox 159, the set's version; they pass with
      the Playwright 1.64.0 of Archiwista's lock. The cause is no feature of the page (not the
      tooltip, a CSS rule or the map's canvas, which headless Firefox does not draw): Playwright
      1.65 names an element by its `aria-labelledby` through `ariaLabelledByElements`, and
      Firefox 159 crashes when an element named so in Playwright's own world is named again in
      the page's world (`evaluate_all` or `all_inner_texts` under a `get_by_role(name=...)`; a
      page of one `<section role="dialog" aria-labelledby>` crashes too). The pages pass once
      each `aria-labelledby` is an `aria-label`, but that is no small change: 50 in the
      interface, two of them in Nogat's kit, whose files are checked by their SHA-256. Marked
      known in 0.3.1: the two `[firefox]` cases are a strict `xfail` under Playwright
      1.65.2 (`FIREFOX_KNOWN_CRASH`, `tests/fixtures/browser.py`).
    - E2-05: an area's `countries` come from its bounding box, so a PL-only and a CZ-only
      area both get `["CZ","PL"]`. Not a defect of Archiwista: Kartograf's
      `countries_for_bbox` compares rectangular envelopes, which overlap along the whole PL–CZ
      border, so Archiwista waits for a Kartograf function giving the countries of a geometry by
      their real borders.
    - E2-07 (with Nogat, §6 B7): `archiwista-project/1` has no JSON Schema; only Hydrograf's
      reader validates the file.
    - E2-10 = G08-1: an export (567 pins, 2.8 GB) is one synchronous request of about
      3.5 min; the interface shows neither its size nor its progress.
    - E5a-03: no `GET /projects/{p}/groups/{g}` (405); a set is only in the project card.
    - ENV-01: `archiwista doctor` checks the port on `127.0.0.1` only and has no `--host`.
    - G08-2 (§6 C3): an export's `README.txt` and `ATTRIBUTION.txt` cannot be opened from the
      interface.
    - With Kartograf: E7-02 (§6 B3; a download from a good plan fails whole when PRG's WFS is
      down, and a `partial` run pins nothing), E7-04 (§6 B3; one team's jobs on overlapping
      positions end `partial` with nothing pinned), E2-03 (§6 B2, with Hydrograf; a plan over a
      project's area takes the BDOT10k counties of the area, Hydrograf needs those of the
      sheet mosaic), E2-04 = G08-3 (§6 C1; legacy ASCII lines in the export's
      `ATTRIBUTION.txt`, the version card and the sidecars, not the DEV §20 lines),
      E2-09 = G04-1 (the plan has no size; an unverifiable item shows "do pobrania 0"),
      E2-08 = E7-05 (`unverifiable` positions are downloaded again in one call, not in
      another), E2-02-A = E2-02-C = E7-06 (§6 B2; `no_coverage_some` lists 10 codes and "…", and
      the plan window cannot fill NMT 5 m gaps with 1 m).
    - With Obserwator: E3-02 (synoptic and climate term data are not in Obserwator's store;
      Archiwista refuses them with 400).
15. Release 0.5.0 (`chore/release-0.5.0` from `develop` `63bf73d`, Nogat's release set v0.7.0,
    candidate-19, approved by the author on 2026-12-01): the copies (kit 1.4.1, registry 1.5),
    the unified charts' step 4 ([A-ADR-060](decisions/0060-charts-are-nogats-kit-chart-module.md)), the shared base maps' step 3 ([A-ADR-061](decisions/0061-nogat-shared-base-maps.md), Nogat plan
    `2026-11-24-shared-base-maps.md`) and the pins Kartograf `v0.10.0` and Obserwator `v3.5.0`
    ([A-ADR-024](DECISIONS.md#adr-024-data-sources-as-plugins-kartograf-required-imgwtools-optional) erratum 7). Tagged `v0.5.0` and merged back into `develop`.
    The author's items of A-ADR-061: a file saved by 0.5.0 pins the base maps it allows, so an
    entry a later kit adds is offered only once ticked in „Ustawienia”, step „Tryb pracy”; the
    literal translation leaves a file that held own base maps beside the two built-in ones
    without „Ortofotomapa GUGiK” until it is ticked; a local owner's choice kept before 0.5
    only as a preference is no longer read (the browser keeps the choice now), so the map
    opens on „OpenFreeMap szary” until a new choice; the manual's picture of the map
    (`docs/reports/v0.1-screenshots/02-map.webp`, [USAGE](USAGE.md#map) "Map") still shows the select
    „Podkład” of v0.1. Nogat's visual identity, step 5 (`tokens.css`, the dark theme), waits
    for an Archiwista plan the author approves (Next 11); the favicon is the kit mark since
    0.5.1 ([A-ADR-054](decisions/0054-nogat-gui-kit.md) erratum 11). PIG-PIB's logger
    table (Nogat plan `2026-11-30-pig-logger-table.md`, A1): no code is needed, the adapter
    names no dataset (ECO-085); its contract test on Obserwator 3.5.0's `groundwater_pl`
    (`tests/contract/test_obserwator.py`) reads the capture and the hourly series as PIG-PIB's
    operational versions.
16. Release 0.5.1 (`hotfix/english-identifiers` from `v0.5.0`, step A1 of Nogat's plan
    `2026-12-02-english-identifiers.md`, approved by the author on 2026-12-02; Nogat's release
    set v0.7.1, candidate-20, approved by the author on 2026-12-03): the pins Kartograf
    `v0.10.1` and Obserwator `v3.5.1` ([A-ADR-024](DECISIONS.md#adr-024-data-sources-as-plugins-kartograf-required-imgwtools-optional) erratum 8), the CI fix `9e04bcf`, the
    guide at `/guide`, kit 1.4.2, English export categories, and the project's folders in
    English within `archiwista-project/1` with the marker `layout` and `project-migrate`
    ([A-ADR-062](decisions/0062-english-project-folders.md)). A project in the new names cannot be read by Archiwista 0.5.0 or older nor
    by Hydrograf 0.8.0 or older: Hydrograf 0.8.1 and every Archiwista on a share come first,
    and production's `h07` and `kaczawa` are migrated only at D4, after a backup. With it,
    step A1s of Nogat's plan `2026-12-02-social-preview-images.md` (DEV-15.18, ECO-102,
    DEV-15.3; [A-ADR-054](decisions/0054-nogat-gui-kit.md) erratum 11): the start page's Open Graph tags, `og:url` and
    `og:image` from the `archiwista` entry of `[nogat.gui]`, the image `og-image.png` of
    Nogat `843f8dc` with the new record `web/nogat/nogat.json`, and the kit mark as the
    favicon (`web/favicon.svg` deleted). archiwista-test stays behind Cloudflare Access (the
    author's decision 2 of that plan), so its tags are checked on a local port. Tagged
    `v0.5.1` and merged back into `develop`.

## Open questions

Decisions awaiting the author:

- The map's opening rule ([A-ADR-064](decisions/0064-map-extent-and-unit-outlines.md), chosen under the author's delegation to Fable): a link
  that holds nothing but a position, sent to someone, opens on the whole extent too, and
  Archiwista keeps no saved map view per person (a place to keep is an area, „Widok
  mapy”). Whether a shared plain position should keep its place, or a person's last view be
  remembered, is the author's call; either needs a plan.
- The providers' lines ([A-ADR-055](decisions/0055-provider-attribution.md)), choices made by the agents: the guide gained a slide
  (13, not 12) because a card could not hold the terms notice then (it no longer quotes N,
  ECO-065); the Katalog's paged station list merges its lines in the browser, so their
  order can slip across pages (every line is still in the strip's dialog).
- GitHub settings (DEV-3.6, DEV-13.6, DEV-13.7, ECO-008): rulesets for `main`, `develop`
  and `v*` tags, private vulnerability reporting, Dependabot security updates, `main` made
  the default branch. On 2026-12-13 (GitHub's API) no ruleset or branch protection exists, as
  in Nogat, Kartograf, Obserwator, Hydrolog and Hydraulik, merges are pushed after the gate,
  private vulnerability reporting (which `SECURITY.md` tells reporters to use) and Dependabot
  security updates are off, and the default branch is still `develop`; with a ruleset the
  required check would be the one job `gate (ubuntu-latest, Python 3.12)`.
- [`docs/CLA.md`](CLA.md) text and signing mechanism: the author's legal text says "comment on the
  pull request", while DEV-16.5 says checkbox plus a line in `CONTRIBUTORS.md` in the same
  pull request.
- `Approved:` lines of the executed plans v0.1 and v0.2 (DEV-17.4): approval is the
  author's statement.
- PyPI name `nogat-archiwista` and publishing (adoption phases 5 and 6); the tag `v0.3.0`
  and the pins by tags are decided (Status: releases 0.3.0 to 0.4.0).
- [PRD](PRD.md#open-decisions) "Open decisions" (merge results as Kartograf products before v0.6, the ČHMÚ
  adapter) and the mockup questions M6 to M8 and M10 ([SPEC 16](SPEC.md#16-mockup); the assistant proposal
  card for IMGW data is deferred after the MVP).
- The mockup (`mockup/`) is a clickable prototype, not production code; its working data
  directory outside the repository stays until the author decides: the consent of
  2026-11-09 was for the branch `feat/mockup` only.
- Obserwator 3.1.0's series of chosen stations and years (ADR-026): Archiwista reads such a
  version as any other (the years not chosen unknown, the stations not chosen without the
  dataset's series) but does not say that the version is a subset. Showing it (the
  `subset` of `series.json` in `SeriesListing`, `GET /stations/datasets` and the card,
  e.g. „wersja częściowa: 12 stacji, lata 2020–2024”) changes the source interface and
  the API, so it needs a plan the author approves (DEV-17.4).
- Private versions (Obserwator ADR-030 D5, Nogat ECO-084): 0.4.0 shows a version's tier and
  publication state and leaves the downloads as they were, so every signed-in person may
  download a private version (the coordinator's ruling). ECO-084's „honours `private` in its
  downloads in a later minor” is for a future public view without sign-in, which needs a
  plan the author approves.
- Hourly series in the labels of [SPEC 4.8.4](SPEC.md#484-coverage-and-series-labels): a year is known only when all its units are,
  so the label of an hourly series whose months do not fill a year is „nieznane” (the card
  still gives its first and last values and its gaps in UTC hours). Whether such a series
  should be labelled over its known months instead is the author's decision.
- Findings of step A1 left to the author ([A-ADR-062](decisions/0062-english-project-folders.md) decision 9): the index's fallback
  project key `projekt` (`index/writer.py` `_PROJECT_KEY_FALLBACK`) is a Polish word, but
  changing it changes such keys after an index rebuild; and `HEAD /guide` answers `405`
  (a GET-only route), so a `HEAD` on `/instrukcja` follows its `308` to a `405`.
- Standard 1.9's deviations that need a design (`CLAUDE.md`, Deviations; the audit of
  2026-12-13): the kit's command form for „Polecenia producenta” and the schedule's form
  (DEV-15.17, ECO-093) and the map's corners with `<nogat-map-legend>` and the base-map control
  (DEV-15.19, ECO-103), each Archiwista's step A1 of a plan of its own; `GET /api/v1/server`
  (AGI-6.7); the jobs API against `nogat-job/1` (AGI-6.10); relative `Location` headers,
  `trusted_proxies` 127.0.0.1 by default and the OpenAPI `servers` (AGI-6.9, AGI-6.2); the
  index, the job logs and scratch under `state_dir`, not `<data_dir>/archiwista` (DEV-18.2,
  DEV-18.7); `screen-lines` for LK, CM, OM and the national services' lines (DEV-20.5,
  DEV-20.12, DEV-20.14); `develop` at `X.Y.Z.devN` between releases (REL-1.1, REL-1.4); a CLI
  `--lang` (AGI-9.2).

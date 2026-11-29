# Copies of the Nogat standard

Verbatim copies (ERR-3, AGI-4.1, DEV-15.6) of the files below from the
[Nogat](https://github.com/Daldek/Nogat) repository; Nogat's
`uv run scripts/ecosystem.py drift` reports each copy as current, behind or modified.

- `error_registry.json` (Nogat `standards/error_registry.json` at commit `920603b` of
  `develop`, last changed in `14466a1`, the standard numbered 1.4, whose registry names the
  `details.reason` of a server's jobs and of a provider's credentials; SHA-256
  `c13d782958f051d3e0bb8046bacefccee835697c67d19c65030e4dd38a4237dc`): error codes, exit
  codes and HTTP statuses. `src/archiwista/_errors.py` is generated from it with
  `uv run scripts/generate_errors.py`.
- `result-1.schema.json`, `error-1.schema.json` (Nogat `schemas/agent/` at commit `cc656e7`,
  unchanged at `920603b`) and `commands-1.schema.json` (Nogat `schemas/agent/` at commit
  `920603b` of `develop`, last changed in `14466a1`, with a command's `rest` route, `long`,
  `one_of` and the form fields of its options; SHA-256
  `90f8caba19ea30ec119054546526d729ff50c25d11b0cd0b032537ea6e39c7b5`): the schemas of the
  result envelope, the error document and the command catalog. `tests/contract/` validates
  Archiwista's error documents against `error-1`; Archiwista writes no command catalog.
- `handoff-1.schema.json` (Nogat `schemas/exchange/handoff-1.schema.json` at commit
  `263e83c` of `develop`, last changed in `c47c42e`, with `node_provenance` and the optional
  `attribution` and `terms_notice` of DEV §20, whose examples link the terms (ECO-065) and
  record Hydrolog 0.9.0's result; SHA-256
  `10de3e18aafe37d413d19bd849730a2bee2b64603eb5d2c01c992f80c662c62f`): the envelope
  `nogat-handoff/1` of a station's series handed to Hydrolog (A-ADR-052, A-ADR-054,
  A-ADR-055);
  `tests/integration/test_station_statistics_api.py` validates Archiwista's hand-offs against
  it, and their payload against Hydrolog's `../hydrolog/hydrolog-series-1.schema.json`
  (Hydrolog `src/hydrolog/schemas/` at commit `35054bf` of `feature/series-handoff`; SHA-256
  `39570da20717c28b482bc66e6ede800714b6b92e810278976a8017736f9053c2`).
- `record-1.schema.json` (Nogat `schemas/log/record-1.schema.json` at commit `f370afe` of
  `develop`, the last that changed it; SHA-256
  `cac452bd338054916d7837820053b0a5ed8f5a076a33f95ed0448ded170984d0`): `nogat-log/1`, one
  record of the logs of `archiwista serve` (DEV-12.4 to DEV-12.9, A-ADR-057), written by
  Nogat's reference module `standards/reference/nogat_logging.py`, which is copied from the
  same commit, unchanged, to `src/archiwista/nogat_logging.py` (SHA-256
  `66964a5167ab8edd40f5bcae4462bf685bbe2e34456e8bead6722fe8cf0d32b7`).
  `tests/integration/test_serve.py`, `test_serve_team.py` and `test_jobs.py` validate the
  records the server and its workers write against this copy.

Nogat's GUI kit and the marks of the GUIs are copied the same way into
`src/archiwista/web/nogat/` (A-ADR-054).

Do not edit these files; copy them again when Nogat changes them.

# Copies of the Nogat standard

Verbatim copies (ERR-3, AGI-4.1, DEV-15.6) of the files below from the
[Nogat](https://github.com/Daldek/Nogat) repository at the tag `std-1.9` (commit `99dbb61`),
the standard 1.9 that Archiwista follows; Nogat's `uv run scripts/ecosystem.py drift` reports
each copy as current, behind or modified.

- `error_registry.json` (Nogat `standards/error_registry.json`, last changed in `32a36b4`;
  since the standard 1.3 only its `standard_version` changes; SHA-256
  `07fb56daca8bc5d958cb898b79853f3ea14b8ae8b22cac70a682ac708667ab6d`): error codes, exit
  codes and HTTP statuses. `src/archiwista/_errors.py` is generated from it with
  `uv run scripts/generate_errors.py`.
- Nogat's `schemas/agent/`, the schemas of the result envelope, the error document and the
  command catalog: `result-1.schema.json` (last changed in `a911119`, with the optional
  `computation_version` of CMP-2.9; SHA-256
  `31e1314083e0eebee58bfc0773a4e5478f25018bc69694214bdcdc9b761532c7`),
  `error-1.schema.json` (last changed in `f66776f`; SHA-256
  `c80ff6eb0a6d78a242a7db857dd3b49915d4990cee37137f02e50b5df0514f0a`),
  `command-list-1.schema.json` (last changed in `a911119`; SHA-256
  `9367ae3da058d249d84131ad832fac6985d26af4b61363fb605febe3cf77c8f9`) and
  `commands-1.schema.json` (last changed in `a911119`, with a command's `rest` route, `long`,
  `one_of`, `computation_version` and the form fields of its options; SHA-256
  `b1bc9fed80f28dea1ce10d5f6da873d1414b8dce70a038fd14eac013c4396585`). `tests/contract/`
  validates Archiwista's error documents against `error-1`; Archiwista writes no result
  envelope and no command catalog.
- `handoff-1.schema.json` (Nogat `schemas/exchange/handoff-1.schema.json`, last changed in
  `0eb8fef`, standard 1.10, its descriptions without references to plans; with
  `node_provenance` and the optional `attribution` and `terms_notice` of DEV §20, whose
  examples link the terms (ECO-065) and record Hydrolog's result in its English names;
  SHA-256 `f50d16d64ce45a6167b73974688ad3ab3d290385ff190f3488f973408e818586`): the
  envelope `nogat-handoff/1` of a station's series handed to Hydrolog (A-ADR-052, A-ADR-054,
  A-ADR-055);
  `tests/integration/test_station_statistics_api.py` validates Archiwista's hand-offs against
  it, and their payload against Hydrolog's `../hydrolog/hydrolog-series-1.schema.json`
  (Hydrolog `src/hydrolog/schemas/` at commit `35054bf` of `feature/series-handoff`; SHA-256
  `39570da20717c28b482bc66e6ede800714b6b92e810278976a8017736f9053c2`).
- `server-1.schema.json` (Nogat `schemas/exchange/server-1.schema.json`, last changed in
  `0eb8fef`, standard 1.10, its description without references to plans; SHA-256
  `d117bcbf0ce06ff45db274cdbcb078d347d562c3097ad7a78f4338a246d98e64`): `nogat-server/1`,
  what the server serves, the answer of `GET /api/v1/server` (AGI-6.7; A-ADR-046 erratum
  3); `tests/contract/test_server_document.py` validates Archiwista's answer against it.
- `record-1.schema.json` (Nogat `schemas/log/record-1.schema.json`, last changed in
  `f370afe`; SHA-256
  `cac452bd338054916d7837820053b0a5ed8f5a076a33f95ed0448ded170984d0`): `nogat-log/1`, one
  record of the logs of `archiwista serve` (DEV-12.4 to DEV-12.9, A-ADR-057), written by
  Nogat's reference module `standards/reference/nogat_logging.py`, which is copied from the
  same tag, unchanged since `f370afe`, to `src/archiwista/nogat_logging.py` (SHA-256
  `66964a5167ab8edd40f5bcae4462bf685bbe2e34456e8bead6722fe8cf0d32b7`).
  `tests/integration/test_serve.py`, `test_serve_team.py` and `test_jobs.py` validate the
  records the server and its workers write against this copy.
- `scripts/nogat_interface.py` (Nogat `standards/reference/nogat_interface.py`, commit
  `91251e6` of Nogat's stage-3 plan branch; SHA-256
  `bbef9d7fe5f9bcb358674259f849e40760e2490de10b61c3772135f052471ca7`): the readers and the
  writer of `interface/` (AGI-4.5) that `scripts/generate_interface.py` uses.

Nogat's GUI kit and the marks of the GUIs are copied the same way into
`src/archiwista/web/nogat/` (A-ADR-054).

Do not edit these files; copy them again from the next standard's tag.

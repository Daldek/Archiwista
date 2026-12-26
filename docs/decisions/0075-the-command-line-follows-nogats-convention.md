# ADR-075: The command line follows Nogat's convention; the old names live for one minor release

**Date:** 2026-12-24
**Status:** accepted; applies Nogat AGI §3 (ECO-134), amends [ADR-041](0041-preview-warm-up.md) (`preview-warm` is `preview build`), [ADR-047](0047-team-shared-work.md) (the lists of `users`, `groups` and `share`) and [ADR-072](0072-the-pinned-versions-from-the-project-files.md) (`pinned-versions` is `version list-pinned`)

**Context:** The command line grew one command at a time: 39 of 91 commands had no group, 56 took a value without a flag, a list was given with spaces in one command and by a repeated flag in another, and argparse took shortened flags and kept the last of a repeated option in silence. Nogat's convention gives every program of the ecosystem one form: `archiwista <group> <command> --option value`.

**Options:**
- A) Keep argparse as the parser and translate old lines into new ones before it. Rejected: its refusals are English prose without the reasons of AGI-3.3, it takes shortened flags of subcommands unless told not to in each, and it does not see a repeated option.
- B) Build the command line on Szkarpawa. Rejected: its commands come from a catalog of a `tool` with result envelopes; Archiwista is an `app` whose `--json` is the model of a route.
- C) Declare with argparse, read with a reader of its own (chosen).

**Decision:** C.

1. `src/archiwista/command_line.py` declares and reads. `Commands.add` takes the full name of a command, what it does and its examples; `LineReader` reads a call with these declarations. Help, `interface/cli.json` and the reader have one source.
2. `src/archiwista/old_names.py` is the one table of the old forms: the old name of a command, the options its values without a flag stood for, the old names of options, the lists given with spaces and the switches given `true` or `false`. An old form reads as the current one and a line on standard error names both; the help lists them and `interface/cli.json` marks them `deprecated`. `REMOVED_IN` is the release that takes them no more: the names change in 0.13.0 and go in 0.14.0. Deleting an entry ends its time.
3. `project`, `file`, `version` and `preview` were commands and are groups now. A word after them that names a command of the group is the new form; anything else is the value of the old one (`project raba` is `project show --project raba`).
4. A list whose texts may hold a comma (the names of a project's sets, pins, versions, a producer's call) takes one text per flag and is never split.
5. The parameters of the HTTP API keep their names (`q`, `bbox_crs`, `from`, `to`, `since`, `until`): an `app`'s command line has the shared names, its routes are not a catalog's. `query_flag` is the one place that names the difference.
6. A refusal of a command names the option a person typed: `error_document.running` holds the command and
   the flag of each parameter, so the models and services that the routes share keep their pointers.
7. The producers rename their commands and options in the same way, and project files and schedules keep
   their calls. The adapter's `current_call` gives a kept call today's names with the producer's own aliases
   (`write_command_line` of Kartograf, `parse_command` of Obserwator): Archiwista has no table of them. A
   file keeps the call as written until its own change.

**Consequences:** A script written for 0.12 works with 0.13 and reads the new form in the warning; `--quiet` leaves the warning out. `--end` of `log list` and `log export` counts the moment itself, where `until` of the route leaves it out.

**Erratum 1 (0.14.0):** the time of the old names is over. `old_names.py`, their reading and their marks in `interface/cli.json` are gone; point 2 describes 0.13. A later renaming brings a table back in the same place.

**Erratum 2 (0.15.0):** Archiwista has its own table of the producers' former names (`adapter/former_names.py`) and `current_call` reads it; the last sentences of point 7 no longer hold. A producer keeps an old name for one release (Kartograf forgets `bbox_crs` in 0.18.0) or until its next major one (Obserwator 4.0.0), a project file keeps its calls for years and is not rewritten, so with the producer's aliases alone an old project stopped with „unknown option”. The table holds every name renamed since Archiwista keeps calls, with the value where it changed (`min_year` and `max_year` are `years`, `update` is `upgrade` or `force`). A renaming of a producer adds an entry in the change that takes its release; no entry is deleted. A name the table lacks still reads by Obserwator's own parser, since a later 3.x may be installed.

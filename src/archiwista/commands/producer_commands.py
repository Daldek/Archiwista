"""``archiwista commands``: the producers' commands.

``commands list [--producer ID]`` prints the commands of the producers'
catalogs (``GET /commands``), ``commands parse --producer ID --line LINE`` reads a
pasted command line into a call (``POST /commands/parse``), ``commands validate
--producer ID --command COMMAND [--options JSON] [--store ID]`` checks a call without
the network (``POST /commands/validate``), ``commands format --producer ID --command
COMMAND [--options JSON] [--run JSON]`` writes the producer's command line of a call
(``POST /commands/format``) and ``commands area --producer ID --command COMMAND
[--options JSON] --area-id ID`` gives a call an area of Archiwista, e.g. a project's
(``POST /commands/area``, A-ADR-049 erratum 5). ``version command --store ID
--version-id VERSION`` prints the call that selects a stored version again and its line
(``GET /stores/{store}/versions/{version}/command``, A-ADR-049 D-10). They call
``archiwista.services.commands`` without HTTP: ``--json`` prints the route's
model, a refusal the route's problem as the ``archiwista-error/1`` document.
Nothing here uses the network or writes a store; ``version command`` keeps
the producer's answer in the local index and ``area`` writes the area's
GeoJSON in Archiwista's data.
"""

import argparse
import json
from collections.abc import Callable
from typing import Any, TextIO

from pydantic import BaseModel

from archiwista.api.models_commands import (
    CommandAreaItem,
    CommandCallItem,
    CommandLine,
    CommandList,
    VersionCommand,
)
from archiwista.command_line import CommandParser, Commands, RefusedValue
from archiwista.config import AppPaths, SettingsValidationError
from archiwista.default_store import load_settings
from archiwista.error_document import describe, exception_problem, refuse
from archiwista.errors import ArchiwistaError
from archiwista.index import IndexQueries
from archiwista.messages import message, with_detail
from archiwista.services.commands import (
    command_with_area,
    format_command,
    list_commands,
    parse_command,
    validate_command,
    version_command,
)
from archiwista.sources import CommandCall
from archiwista.sources.registry import PluginRegistry

# What an action prints: the route's model with ``--json``, else text for people.
type _Output = tuple[BaseModel, str]
type _Action = Callable[[argparse.Namespace, AppPaths, PluginRegistry], _Output]


def add_commands(commands: Commands) -> None:
    """Add ``archiwista commands`` and its actions (see the module).

    Parameters
    ----------
    commands : Commands
        The commands of the program.
    """
    sheet = '--options \'{"sheet": "N-34-130-D-d-2-4"}\''
    listing = commands.add(
        "commands list",
        "cli.commands_list_help",
        "commands list --producer kartograf",
    )
    listing.add_argument(
        "--producer",
        metavar=message("metavar.producer"),
        help=message("cli.commands_only_producer_help"),
    )
    parse = commands.add(
        "commands parse",
        "cli.commands_parse_help",
        "commands parse --producer kartograf"
        ' --line "kartograf elevation download --sheet N-34-130-D-d-2-4"',
    )
    _producer(parse)
    parse.add_argument(
        "--line",
        required=True,
        metavar=message("metavar.line"),
        help=message("cli.commands_line_help"),
    )
    validate = commands.add(
        "commands validate",
        "cli.commands_validate_help",
        "commands validate --producer kartograf --command 'elevation download'"
        f" {sheet} --store nogat",
    )
    _call(validate)
    validate.add_argument(
        "--store",
        metavar=message("metavar.store"),
        help=message("cli.commands_store_help"),
    )
    written = commands.add(
        "commands format",
        "cli.commands_format_help",
        f"commands format --producer kartograf --command 'elevation download' {sheet}",
    )
    _call(written)
    written.add_argument(
        "--run",
        type=json_object,
        default={},
        metavar="JSON",
        help=message("cli.commands_run_help"),
    )
    given = commands.add(
        "commands area",
        "cli.commands_area_help",
        "commands area --producer kartograf --command 'elevation download'"
        " --area-id 3f6c1e0a",
    )
    _call(given)
    given.add_argument(
        "--area-id",
        required=True,
        metavar=message("metavar.area"),
        help=message("cli.commands_area_id_help"),
    )
    asked = commands.add(
        "version command",
        "cli.version_command_help",
        "version command --store nogat --version-id"
        " nmt/pl_1992_1m_evrf2007/N-34-130-D-d-2-4.asc",
    )
    asked.add_argument(
        "--store",
        required=True,
        metavar=message("metavar.store"),
        help=message("cli.version_command_store_help"),
    )
    asked.add_argument(
        "--version-id",
        required=True,
        metavar=message("metavar.version"),
        help=message("cli.version_command_version_help"),
    )


def main(
    args: argparse.Namespace,
    paths: AppPaths,
    registry: PluginRegistry,
    out: TextIO,
    err: TextIO,
) -> int:
    """Run an action of ``archiwista commands``; return the exit status.

    Parameters
    ----------
    args : argparse.Namespace
        Parsed arguments of ``commands`` (``action`` names the action).
    paths : AppPaths
        Configuration file, index and areas directory: the stores of
        ``validate``, the area of ``area``.
    registry : PluginRegistry
        Producer plugins.
    out, err : TextIO
        The route's model (as JSON with ``--json``); a refusal's Polish message
        and its ``archiwista-error/1`` document go to ``err``.

    Returns
    -------
    int
        ``0`` on success; a refusal returns the exit code of its registry code.
    """
    try:
        model, text = _ACTIONS[args.command](args, paths, registry)
    except SettingsValidationError as error:
        return refuse(
            exception_problem(
                error, with_detail(message("cli.commands_failed"), str(error))
            ),
            err,
        )
    except ArchiwistaError as error:
        return refuse(describe(error), err)
    out.write((model.model_dump_json() if args.json else text) + "\n")
    return 0


def _list(
    args: argparse.Namespace, paths: AppPaths, registry: PluginRegistry
) -> _Output:
    found = CommandList.of(list_commands(registry, producer=args.producer))
    lines = [
        message(
            "cli.commands_item",
            producer=item.producer,
            command=item.command,
            summary=item.summary,
        )
        for item in found.items
    ]
    return found, "\n".join(lines) or message("cli.commands_none")


def _parse(
    args: argparse.Namespace, paths: AppPaths, registry: PluginRegistry
) -> _Output:
    call = CommandCallItem.of(parse_command(registry, args.producer, args.line))
    lines = [
        message("cli.commands_call", producer=call.producer, command=call.command),
        message("cli.commands_options", options=_json(call.options)),
    ]
    if call.run:
        lines.append(message("cli.commands_run", run=_json(call.run)))
    return call, "\n".join(lines)


def _validate(
    args: argparse.Namespace, paths: AppPaths, registry: PluginRegistry
) -> _Output:
    settings = load_settings(paths, registry)
    asked = CommandCall(args.producer, args.name, args.options)
    call = CommandCallItem.of(
        validate_command(
            registry, settings, asked, store=args.store, areas=paths.areas_dir
        )
    )
    lines = [
        message("cli.commands_valid", producer=call.producer, command=call.command),
        message("cli.commands_options", options=_json(call.options)),
    ]
    return call, "\n".join(lines)


def _format(
    args: argparse.Namespace, paths: AppPaths, registry: PluginRegistry
) -> _Output:
    call = CommandCall(args.producer, args.name, args.options, args.run)
    line = CommandLine.of(call, format_command(registry, call))
    return line, line.line


def _area(
    args: argparse.Namespace, paths: AppPaths, registry: PluginRegistry
) -> _Output:
    asked = CommandCall(args.producer, args.name, args.options)
    with IndexQueries(paths.index_file) as queries:
        found = command_with_area(
            registry, queries, asked, area_id=args.area_id, areas=paths.areas_dir
        )
    answer = CommandAreaItem.of(found)
    lines = [answer.line]
    if answer.replaced:
        replaced = ", ".join(answer.replaced)
        lines.append(message("cli.commands_area_replaced", options=replaced))
    if answer.way == "bbox":
        lines.append(message("cli.commands_area_bbox"))
    return answer, "\n".join(lines)


def _version(
    args: argparse.Namespace, paths: AppPaths, registry: PluginRegistry
) -> _Output:
    settings = load_settings(paths, registry)
    with IndexQueries(paths.index_file) as queries:
        found = version_command(
            registry, settings, queries, paths.index_file, args.store, args.version_id
        )
    answer = VersionCommand.of(found.call, found.line)
    text = answer.line or message(
        "cli.version_command_call",
        producer=answer.producer,
        command=answer.command,
        options=_json(answer.options),
    )
    return answer, text


_ACTIONS: dict[str, _Action] = {
    "commands list": _list,
    "commands parse": _parse,
    "commands validate": _validate,
    "commands format": _format,
    "commands area": _area,
    "version command": _version,
}
COMMANDS = frozenset(_ACTIONS)


def _producer(parser: CommandParser) -> None:
    """Add ``--producer``, required by every action but ``list``."""
    parser.add_argument(
        "--producer",
        required=True,
        metavar=message("metavar.producer"),
        help=message("cli.commands_producer_help"),
    )


def _call(parser: CommandParser) -> None:
    """Add the producer, the command and ``--options`` of a call."""
    _producer(parser)
    # Not ``command``: the namespace's ``command`` is Archiwista's own.
    parser.add_argument(
        "--command",
        dest="name",
        required=True,
        metavar=message("metavar.command"),
        help=message("cli.commands_command_help"),
    )
    parser.add_argument(
        "--options",
        type=json_object,
        default={},
        metavar="JSON",
        help=message("cli.commands_options_help"),
    )


def json_object(text: str) -> dict[str, Any]:
    """Read the value of ``--options``, ``--run`` or ``--call``: a JSON object.

    Anything else is a usage error.
    """
    try:
        value = json.loads(text)
    except json.JSONDecodeError as error:
        detail = with_detail(message("cli.commands_json_object"), str(error))
        raise RefusedValue("wrong_type", detail) from error
    if not isinstance(value, dict):
        raise RefusedValue("wrong_type", message("cli.commands_json_object"))
    return value


def _json(value: dict[str, Any]) -> str:
    return json.dumps(value, ensure_ascii=False)

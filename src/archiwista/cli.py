"""Command-line entry point for Archiwista.

The text for a person (help, usage errors, the output of a command and the
line before an error document) is in the language of ``--lang`` (``pl`` or
``en``, before or after the command), else ``lang`` of ``nogat.toml``, Polish
by default (A-ADR-053); ``--json`` output and the error document on the last
line of standard error are English (AGI-9.2). ``nogat.toml`` also gives the
data directory, the caches, the local state and the copies of the state database
(``AppPaths.default``), and ``archiwista serve`` the GUIs of the interface's
menu „Aplikacje” (``gui``, A-ADR-054): every command but ``archiwista
doctor``, which reports it, refuses a file that cannot be used, and first
moves an index, job logs and caches that still lie in the data folder to the
local state and the caches (``archiwista.local_state.move``, A-ADR-067). The
level of the log (``--verbose``, ``--quiet``, ``ARCHIWISTA_LOG_LEVEL``) is that
of the command's own log on standard error; ``archiwista serve`` follows it
until it serves, then keeps the server's logs
(``archiwista.logs.server_logging``).
"""

import argparse
import os
import sys
import traceback
from collections.abc import Callable, Sequence
from typing import Any, NoReturn, cast

from archiwista import local_state
from archiwista.admin import ADMIN_COMMANDS, add_admin_commands, admin_main
from archiwista.commands import (
    CommandModule,
    Commands,
    availability,
    compare,
    jobs,
    layers,
    log,
    owndata,
    pinned_versions,
    preview_warm,
    previews,
    producer_commands,
    project_jobs,
    projects,
    schedule,
    stations,
)
from archiwista.config import AppPaths
from archiwista.doctor import doctor_main
from archiwista.error_document import Problem, describe, person_language, refuse
from archiwista.errors import LocalStateError
from archiwista.jobs.reindex import reindex_main
from archiwista.logs import (
    ENV_LOG_LEVEL,
    LOG_LEVELS,
    InvalidLogLevelError,
    configure_logging,
    resolve_log_level,
)
from archiwista.messages import Lang, Message, language, message
from archiwista.reader import READ_COMMANDS, add_read_commands, read_main
from archiwista.security import LOOPBACK_HOST
from archiwista.server import open_in_browser, serve_main, token_main
from archiwista.shared_settings import CONFIG_ENV, SharedSettings
from archiwista.sources.registry import PluginRegistry, load_registry

# Modules of commands per function: one line each.
COMMAND_MODULES: tuple[CommandModule, ...] = (
    previews,
    owndata,
    compare,
    layers,
    producer_commands,
    availability,
    jobs,
    projects,
    project_jobs,
    pinned_versions,
    preview_warm,
    stations,
    log,
    schedule,
)
# The languages of ``--lang``, each its own value (A-ADR-053 erratum 2).
LANGUAGES: dict[str, Lang] = {"pl": "pl", "en": "en"}
LANG_OPTION = "--lang"


class _Parser(argparse.ArgumentParser):
    """An argument parser whose usage errors end like every refusal (ERR-4).

    Every parser, the command's too, accepts ``--verbose`` and ``--quiet``
    (DEV-12.2) and ``--lang``: they are in the namespace only when given.
    """

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        levels = self.add_mutually_exclusive_group()
        levels.add_argument(
            "--verbose",
            action="store_true",
            default=argparse.SUPPRESS,
            help=message("cli.verbose_help"),
        )
        levels.add_argument(
            "--quiet",
            action="store_true",
            default=argparse.SUPPRESS,
            help=message("cli.quiet_help"),
        )
        self.add_argument(
            LANG_OPTION,
            choices=tuple(LANGUAGES),
            default=argparse.SUPPRESS,
            help=message("cli.lang_help"),
        )

    def error(self, message: str) -> NoReturn:
        """Raise the usage error, its text in the running language."""
        raise _UsageError(self, message)


class _UsageError(Exception):
    """A usage error a parser found, ``text`` in the language it was built in."""

    def __init__(self, parser: argparse.ArgumentParser, text: str) -> None:
        super().__init__(text)
        self.parser = parser
        self.text = text


def _refuse_usage(
    parser: argparse.ArgumentParser, text: str, english: str | None = None
) -> NoReturn:
    """Print the usage and the refusal of a usage error, then exit with status 2.

    ``text`` is for the person; ``english``, the text of the same error found
    by a parser built in English, goes into the error document (AGI-9.2).
    Without it ``text`` is a catalog message, or argparse's own English text,
    and serves both.
    """
    parser.print_usage(sys.stderr)
    detail = message("cli.usage_error", prog=parser.prog, text=text)
    if english is not None and detail.lang != "en":
        # The person's line as it is, rendered again in English for the
        # document (``localize``) with the English parser's text.
        detail = Message(
            detail, detail.key, {"prog": parser.prog, "text": english}, detail.lang
        )
    problem = Problem("validation_error", detail, details={"reason": "usage"})
    raise SystemExit(refuse(problem, sys.stderr))


def _english_usage(argv: Sequence[str]) -> str | None:
    """Return the text of the usage error of ``argv`` from a parser in English.

    A parser's texts, the catalog's among them, are plain strings once
    argparse has formatted them, so the error document takes the text the
    same error has in English.
    """
    with language("en"):
        try:
            _parser().parse_args(argv)
        except _UsageError as refused:
            return refused.text
    return None


def main(
    argv: list[str] | None = None,
    *,
    registry: PluginRegistry | None = None,
    paths: AppPaths | None = None,
) -> int:
    """Run an Archiwista command.

    Parameters
    ----------
    argv : list[str] or None, optional
        Arguments to parse, or process arguments when omitted.
    registry : PluginRegistry or None, optional
        Producer plugins; loaded from the ``archiwista.sources`` entry
        points when omitted.
    paths : AppPaths or None, optional
        Configuration and local data locations; when omitted, the directories
        of ``nogat.toml``, else the per-user platform ones (``AppPaths.default``).

    Returns
    -------
    int
        Process exit status.
    """
    if os.name == "posix":
        # Local data (index, state, logs, area copies) is the user's alone; a
        # project's files take their folder's permissions (projects.files).
        os.umask(0o077)
    argv = sys.argv[1:] if argv is None else argv
    shared = SharedSettings.read()
    # Read before the parser exists, whose help is rendered in the language.
    person = _lang_option(argv) or shared.language
    # The help and the usage errors are for a person.
    with person_language(person), language(person):
        parser = _parser()
        try:
            args = parser.parse_args(argv)
        except _UsageError as refused:
            english = None if person == "en" else _english_usage(argv)
            _refuse_usage(refused.parser, refused.text, english)
    person = LANGUAGES.get(getattr(args, "lang", ""), person)
    if args.command is None:
        parser.print_help()
        return 0
    # The model of a command is printed as JSON under --json: machine output.
    output = "en" if getattr(args, "json", False) else person
    with person_language(person), language(output):
        return _run(parser, args, registry, paths, shared)


def _lang_option(argv: Sequence[str]) -> Lang | None:
    """Return the language of the last valid ``--lang`` before any ``--``.

    A value that names no language is left to the parser, which refuses it
    in the language of ``nogat.toml``.
    """
    found: Lang | None = None
    items = iter(argv)
    for item in items:
        if item == "--":
            break
        if item == LANG_OPTION:
            value = next(items, "")
        elif item.startswith(f"{LANG_OPTION}="):
            value = item.partition("=")[2]
        else:
            continue
        found = LANGUAGES.get(value, found)
    return found


def _parser() -> argparse.ArgumentParser:
    """Return the parser of the command line, its texts in the running language."""
    parser = _Parser(prog="archiwista", description=message("cli.description"))
    commands = cast(Commands, parser.add_subparsers(dest="command"))
    commands.add_parser(
        "doctor",
        help=message("cli.doctor_help"),
        description=message("cli.doctor_help"),
    )
    serve = commands.add_parser(
        "serve",
        help=message("cli.serve_help"),
        description=message("cli.serve_help"),
    )
    serve.add_argument(
        "--host", default=LOOPBACK_HOST, help=message("cli.serve_host_help")
    )
    serve.add_argument(
        "--port", type=_port_type(0), help=message("cli.serve_port_help")
    )
    serve.add_argument(
        "--no-browser",
        action="store_true",
        help=message("cli.serve_no_browser_help"),
    )
    token = commands.add_parser(
        "token",
        help=message("cli.token_help"),
        description=message("cli.token_help"),
    )
    token.add_argument(
        "--port", type=_port_type(1), help=message("cli.token_port_help")
    )
    token.add_argument("--user", metavar="ID", help=message("cli.token_user_help"))
    token_output = token.add_mutually_exclusive_group()
    token_output.add_argument(
        "--json", action="store_true", help=message("cli.token_json_help")
    )
    token_output.add_argument(
        "--revoke-all",
        action="store_true",
        help=message("cli.token_revoke_all_help"),
    )
    reindex = commands.add_parser(
        "reindex",
        help=message("cli.reindex_help"),
        description=message("cli.reindex_help"),
    )
    reindex.add_argument("--store", help=message("cli.reindex_store_help"))
    add_admin_commands(commands)
    add_read_commands(commands)
    for module in COMMAND_MODULES:
        module.add_commands(commands)
    return parser


def _run(
    parser: argparse.ArgumentParser,
    args: argparse.Namespace,
    registry: PluginRegistry | None,
    paths: AppPaths | None,
    shared: SharedSettings,
) -> int:
    """Run the parsed command and return its exit status."""
    # Given before and after the command, the options contradict each other.
    verbose, quiet = hasattr(args, "verbose"), hasattr(args, "quiet")
    if verbose and quiet:
        _refuse_usage(parser, message("cli.log_options_exclusive"))
    try:
        level = resolve_log_level(verbose=verbose, quiet=quiet)
    except InvalidLogLevelError as error:
        return refuse(_invalid_log_level(error), sys.stderr)
    configure_logging(level)
    if shared.problem is not None and args.command != "doctor":
        return refuse(_unusable_shared_settings(shared, shared.problem), sys.stderr)
    paths = paths or AppPaths.default(shared)
    if args.command != "doctor":
        # Before anything opens the index (A-ADR-067).
        try:
            local_state.move(paths)
        except LocalStateError as error:
            return refuse(describe(error), sys.stderr)
    try:
        return _dispatch(args, paths, registry, shared)
    except Exception:
        # A defect: the traceback for the maintainer, the document for agents.
        traceback.print_exc()
        problem = Problem("internal_error", message("cli.internal_error"))
        return refuse(problem, sys.stderr)


def _invalid_log_level(error: InvalidLogLevelError) -> Problem:
    """Return the refusal of an ``ARCHIWISTA_LOG_LEVEL`` that names no level."""
    text = message(
        "cli.log_level_invalid",
        variable=ENV_LOG_LEVEL,
        value=error.value,
        allowed=", ".join(LOG_LEVELS),
    )
    details = {
        "reason": "invalid_log_level",
        "option": ENV_LOG_LEVEL,
        "value": error.value,
        "allowed": list(LOG_LEVELS),
    }
    return Problem("validation_error", text, message("cli.log_level_hint"), details)


def _unusable_shared_settings(shared: SharedSettings, problem: Message) -> Problem:
    """Return the refusal of a ``nogat.toml`` that cannot be used (A-ADR-053)."""
    details: dict[str, object] = {"reason": "shared_settings", "path": str(shared.path)}
    if shared.named:
        details["option"] = CONFIG_ENV
    hint = message("fix.shared_settings", path=shared.path, variable=CONFIG_ENV)
    return Problem("validation_error", problem, hint, details)


def _dispatch(
    args: argparse.Namespace,
    paths: AppPaths,
    registry: PluginRegistry | None,
    shared: SharedSettings,
) -> int:
    """Run the command ``args`` names and return its exit status."""
    if args.command in ADMIN_COMMANDS:
        return admin_main(args, paths, sys.stdout, sys.stderr)
    if args.command == "token":
        return token_main(
            paths,
            sys.stdout,
            sys.stderr,
            port=args.port,
            as_json=args.json,
            revoke_all=args.revoke_all,
            user=args.user,
        )
    if registry is None:
        registry = load_registry(cache_dir=paths.cache_dir)
    if args.command == "serve":
        return serve_main(
            paths,
            registry,
            sys.stdout,
            sys.stderr,
            host=args.host,
            port=args.port,
            on_ready=None if args.no_browser else open_in_browser,
            gui=None if shared.gui is None else shared.gui.addresses,
        )
    if args.command in READ_COMMANDS:
        return read_main(args, paths, registry, sys.stdout, sys.stderr)
    if args.command == "reindex":
        return reindex_main(paths, registry, sys.stdout, sys.stderr, store=args.store)
    for module in COMMAND_MODULES:
        if args.command in module.COMMANDS:
            return module.main(args, paths, registry, sys.stdout, sys.stderr)
    return doctor_main(
        paths, registry, sys.stdout, shared=shared, lang=getattr(args, "lang", None)
    )


def _port_type(minimum: int) -> Callable[[str], int]:
    """Return an argparse converter for ports from ``minimum`` to 65535."""

    def port(value: str) -> int:
        try:
            number = int(value)
        except ValueError:
            number = -1
        if not minimum <= number <= 65535:
            text = message("cli.port_invalid", minimum=minimum)
            raise argparse.ArgumentTypeError(text)
        return number

    return port

"""``archiwista users``, ``groups``, ``state`` and ``project share``: permissions.

The commands act as the owner of the local installation (``LOCAL_OWNER``,
roles ``admin`` and ``store_writer``) through the same services as the HTTP
routes of ``archiwista/api/admin.py``, so ``--json`` prints exactly the
models of those routes and every change lands in the action log
(A-ADR-029, A-ADR-047). A refused action exits with the registry's exit code
and ends standard error with the ``archiwista-error/1`` document, the Polish
text before it (ERR-4). ``state export`` and ``state import`` back up and
restore the state database (``archiwista-state/1``, a secret written with
mode ``0600``; into an empty database only); ``state backup`` writes a copy
of its file at once, as the server does every day (``state.backup``,
A-ADR-067).
"""

import argparse
import getpass
import json
import sys
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from typing import TextIO

from pydantic import BaseModel

from archiwista.api.admin import Group, GroupList, ProjectAccess, User, UserList
from archiwista.auth import LOCAL_OWNER
from archiwista.auth.authorize import Authorizer
from archiwista.command_line import CommandParser, Commands
from archiwista.config import (
    AppPaths,
    ConfigStore,
    SettingsValidationError,
    write_text_atomic,
)
from archiwista.error_document import (
    describe,
    exception_problem,
    fail,
    refuse,
)
from archiwista.errors import (
    ArchiwistaError,
    InvalidChangeError,
    NotFoundError,
    StateError,
)
from archiwista.index import IndexQueries, IndexUnsupportedError
from archiwista.messages import label, message, with_detail
from archiwista.paths import private_directory
from archiwista.services import access as access_service
from archiwista.state import (
    ROLES,
    VISIBILITIES,
    StateStore,
    dump_state,
    export_state,
    import_state,
)
from archiwista.state.backup import copy_name, write_copy


@dataclass(frozen=True, slots=True)
class _Output:
    """What a command prints: the API model with ``--json``, else Polish text."""

    model: BaseModel | None
    text: str


type _Command = Callable[[argparse.Namespace, Authorizer], _Output]


def add_admin_commands(commands: Commands) -> None:
    """Add ``users``, ``groups``, ``state`` and ``project share`` to ``archiwista``.

    Parameters
    ----------
    commands : Commands
        The commands of the program.
    """
    share = commands.add(
        "project share",
        "cli.share_help",
        "project share --project raba --visibility group --group hydro",
        "project share --project raba --json",
    )
    share.add_argument(
        "--project",
        required=True,
        metavar=message("metavar.project"),
        help=message("cli.project_help"),
    )
    share.add_argument(
        "--visibility", choices=VISIBILITIES, help=message("cli.visibility_help")
    )
    share.add_argument(
        "--user",
        dest="users",
        action="append",
        default=[],
        metavar="ID",
        help=message("cli.share_user_help"),
    )
    share.add_argument(
        "--group",
        dest="groups",
        action="append",
        default=[],
        metavar="ID",
        help=message("cli.share_group_help"),
    )
    share.add_argument("--owner", metavar="ID", help=message("cli.owner_help"))

    commands.add("users list", "cli.users_list_help", "users list")
    add = commands.add(
        "users add",
        "cli.users_add_help",
        'users add --id anna.nowak --name "Anna Nowak" --role store_writer',
    )
    _id(add, "cli.user_id_help")
    _name(add)
    _roles(add)
    roles = commands.add(
        "users roles",
        "cli.users_roles_help",
        "users roles --id anna.nowak --role admin,store_writer",
        "users roles --id anna.nowak",
    )
    _id(roles, "cli.user_id_help")
    _roles(roles)
    remove = commands.add(
        "users remove", "cli.users_remove_help", "users remove --id anna.nowak --yes"
    )
    _id(remove, "cli.user_id_help")
    _confirmed(remove)
    password = commands.add(
        "users password",
        "cli.users_password_help",
        "users password --id anna.nowak",
        "users password --id anna.nowak --temporary --stdin < password.txt",
    )
    _id(password, "cli.user_id_help")
    password.add_argument(
        "--temporary",
        action=argparse.BooleanOptionalAction,
        default=False,
        help=message("cli.password_temporary_help"),
    )
    password.add_argument(
        "--stdin",
        action=argparse.BooleanOptionalAction,
        default=False,
        help=message("cli.password_stdin_help"),
    )
    disable = commands.add(
        "users disable", "cli.users_disable_help", "users disable --id anna.nowak"
    )
    _id(disable, "cli.user_id_help")
    enable = commands.add(
        "users enable", "cli.users_enable_help", "users enable --id anna.nowak"
    )
    _id(enable, "cli.user_id_help")
    end_sessions = commands.add(
        "users end-sessions", "cli.users_end_help", "users end-sessions --id anna.nowak"
    )
    _id(end_sessions, "cli.user_id_help")

    commands.add("groups list", "cli.groups_list_help", "groups list")
    add = commands.add(
        "groups add",
        "cli.groups_add_help",
        "groups add --id hydro --name Hydrologia --member anna.nowak,jan",
    )
    _id(add, "cli.group_id_help")
    _name(add)
    _members(add)
    members = commands.add(
        "groups members",
        "cli.groups_members_help",
        "groups members --id hydro --member anna.nowak,jan",
    )
    _id(members, "cli.group_id_help")
    _members(members)
    remove = commands.add(
        "groups remove", "cli.groups_remove_help", "groups remove --id hydro --yes"
    )
    _id(remove, "cli.group_id_help")
    _confirmed(remove)

    export = commands.add(
        "state export",
        "cli.state_export_help",
        "state export --output archiwista-state.json",
    )
    export.add_argument(
        "--output",
        type=Path,
        metavar=message("metavar.file"),
        help=message("cli.state_output_help"),
    )
    restore = commands.add(
        "state import",
        "cli.state_import_help",
        "state import --input-file archiwista-state.json",
    )
    restore.add_argument(
        "--input-file",
        required=True,
        type=Path,
        metavar=message("metavar.file"),
        help=message("cli.state_file_help"),
    )
    backup = commands.add("state backup", "cli.state_backup_help", "state backup")
    backup.add_argument(
        "--output",
        type=Path,
        metavar=message("metavar.file"),
        help=message("cli.state_backup_output_help"),
    )


def admin_main(
    args: argparse.Namespace, paths: AppPaths, out: TextIO, err: TextIO
) -> int:
    """Run one of the commands added by ``add_admin_commands``.

    Parameters
    ----------
    args : argparse.Namespace
        Parsed arguments (``command`` in ``ADMIN_COMMANDS``).
    paths : AppPaths
        Configuration file, local index and state database.
    out, err : TextIO
        Results (JSON with ``--json``) and Polish explanations.

    Returns
    -------
    int
        ``0`` on success, ``1`` when the action is refused or fails, ``2``
        for options that do not go together.
    """
    try:
        if args.command in _STATE:
            return _state(args, paths, out, err)
        settings = ConfigStore(paths.config_file).load()
        authorizer = Authorizer(StateStore(paths.state_file), lambda: settings)
        if args.command == "project share":
            if args.visibility is None and (args.users or args.groups or args.owner):
                return fail(
                    err,
                    "validation_error",
                    message("cli.share_needs_visibility"),
                    reason="share_needs_visibility",
                )
            output = _share(args, authorizer, paths)
        else:
            output = _ACCOUNTS[args.command](args, authorizer)
    except (SettingsValidationError, IndexUnsupportedError, StateError) as error:
        return refuse(
            exception_problem(
                error, with_detail(message("cli.admin_failed"), str(error))
            ),
            err,
        )
    except ArchiwistaError as error:
        return refuse(describe(error), err)
    if args.json:
        if output.model is not None:
            out.write(output.model.model_dump_json() + "\n")
    else:
        out.write(output.text + "\n")
    return 0


# Accounts and groups.


def _list_users(args: argparse.Namespace, authorizer: Authorizer) -> _Output:
    users = UserList(
        items=[
            User.of(user) for user in access_service.list_users(authorizer, LOCAL_OWNER)
        ]
    )
    lines = [_user_text(user) for user in users.items]
    return _Output(users, "\n".join(lines) or message("cli.no_users"))


def _add_user(args: argparse.Namespace, authorizer: Authorizer) -> _Output:
    user = User.of(
        access_service.add_user(
            authorizer, LOCAL_OWNER, args.id, name=args.name, roles=args.roles
        )
    )
    return _Output(user, _user_text(user))


def _set_roles(args: argparse.Namespace, authorizer: Authorizer) -> _Output:
    user = User.of(
        access_service.update_user(authorizer, LOCAL_OWNER, args.id, roles=args.roles)
    )
    return _Output(user, _user_text(user))


def _remove_user(args: argparse.Namespace, authorizer: Authorizer) -> _Output:
    access_service.remove_user(authorizer, LOCAL_OWNER, args.id)
    return _Output(None, message("cli.user_removed", id=args.id))


def _set_password(args: argparse.Namespace, authorizer: Authorizer) -> _Output:
    if authorizer.state.user(args.id) is None:
        raise NotFoundError(message("state.user_not_found", id=args.id))
    typed = _typed_password(args)
    user = User.of(
        access_service.set_password(
            authorizer, LOCAL_OWNER, args.id, typed, temporary=args.temporary
        )
    )
    if user.password_expires_at is None:
        return _Output(user, message("cli.password_set", id=user.id))
    expires = _time(user.password_expires_at)
    return _Output(user, message("cli.password_set_temporary", id=user.id, end=expires))


def _typed_password(args: argparse.Namespace) -> str:
    """Return one line of standard input, or the password typed twice unseen.

    Without a terminal nobody can type it: the call must say ``--stdin`` (AGI-3.5).
    """
    if args.stdin:
        return sys.stdin.readline().removesuffix("\n").removesuffix("\r")
    if not sys.stdin.isatty():
        raise InvalidChangeError(
            message("cli.password_needs_terminal"),
            reason="missing_option",
            details={"option": "stdin"},
        )
    first = getpass.getpass(message("cli.password_prompt", id=args.id))
    again = getpass.getpass(message("cli.password_again"))
    if first != again:
        raise InvalidChangeError(
            message("cli.password_mismatch"), reason="password_mismatch"
        )
    return first


def _disable_user(args: argparse.Namespace, authorizer: Authorizer) -> _Output:
    user = User.of(
        access_service.update_user(authorizer, LOCAL_OWNER, args.id, disabled=True)
    )
    return _Output(user, _user_text(user))


def _enable_user(args: argparse.Namespace, authorizer: Authorizer) -> _Output:
    user = User.of(
        access_service.update_user(authorizer, LOCAL_OWNER, args.id, disabled=False)
    )
    return _Output(user, _user_text(user))


def _end_sessions(args: argparse.Namespace, authorizer: Authorizer) -> _Output:
    user = User.of(access_service.end_sessions(authorizer, LOCAL_OWNER, args.id))
    return _Output(user, message("cli.sessions_ended", id=user.id))


def _list_groups(args: argparse.Namespace, authorizer: Authorizer) -> _Output:
    groups = GroupList(
        items=[
            Group.of(group)
            for group in access_service.list_groups(authorizer, LOCAL_OWNER)
        ]
    )
    lines = [_group_text(group) for group in groups.items]
    return _Output(groups, "\n".join(lines) or message("cli.no_groups"))


def _add_group(args: argparse.Namespace, authorizer: Authorizer) -> _Output:
    group = Group.of(
        access_service.add_group(
            authorizer, LOCAL_OWNER, args.id, name=args.name, members=args.members
        )
    )
    return _Output(group, _group_text(group))


def _set_members(args: argparse.Namespace, authorizer: Authorizer) -> _Output:
    group = Group.of(
        access_service.set_group_members(authorizer, LOCAL_OWNER, args.id, args.members)
    )
    return _Output(group, _group_text(group))


def _remove_group(args: argparse.Namespace, authorizer: Authorizer) -> _Output:
    access_service.remove_group(authorizer, LOCAL_OWNER, args.id)
    return _Output(None, message("cli.group_removed", id=args.id))


_ACCOUNTS: dict[str, _Command] = {
    "users list": _list_users,
    "users add": _add_user,
    "users roles": _set_roles,
    "users remove": _remove_user,
    "users password": _set_password,
    "users disable": _disable_user,
    "users enable": _enable_user,
    "users end-sessions": _end_sessions,
    "groups list": _list_groups,
    "groups add": _add_group,
    "groups members": _set_members,
    "groups remove": _remove_group,
}
_STATE = frozenset({"state export", "state import", "state backup"})
ADMIN_COMMANDS = _ACCOUNTS.keys() | _STATE | {"project share"}


# Project access and backups.


def _share(
    args: argparse.Namespace, authorizer: Authorizer, paths: AppPaths
) -> _Output:
    with IndexQueries(paths.index_file) as queries:
        if args.visibility is None:
            access = access_service.project_access(
                authorizer, queries, LOCAL_OWNER, args.project
            )
        else:
            access = access_service.share_project(
                authorizer,
                queries,
                LOCAL_OWNER,
                args.project,
                visibility=args.visibility,
                users=args.users,
                groups=args.groups,
                owner=args.owner,
            )
    model = ProjectAccess.of(access)
    listed = model.users if model.visibility == "users" else model.groups
    text = message(
        "cli.access_line",
        project=model.project,
        visibility=message(f"visibility.{model.visibility}"),
        entries=f": {_listing(listed)}" if listed else "",
        owner=model.owner or message("cli.none"),
    )
    return _Output(
        model, text + ("" if model.explicit else message("cli.access_default"))
    )


def _state(args: argparse.Namespace, paths: AppPaths, out: TextIO, err: TextIO) -> int:
    if args.action == "backup":
        return _backup(args, paths, err)
    store = StateStore(paths.state_file)
    if args.action == "export":
        text = dump_state(export_state(store))
        if args.output is None:
            out.write(text)
            err.write(message("cli.state_secret") + "\n")
        else:
            # Mode 0600 on POSIX (write_text_atomic): the copy holds password hashes.
            write_text_atomic(args.output, text)
            err.write(message("cli.state_exported", path=args.output) + "\n")
        return 0
    try:
        data = args.input_file.read_bytes()
    except OSError as error:
        detail = error.strerror or str(error)
        missing = isinstance(error, FileNotFoundError)
        raise StateError(
            message("cli.state_unreadable", path=args.input_file, detail=detail),
            code="not_found" if missing else "io_error",
            reason="path_missing" if missing else "backup_unreadable",
        ) from error
    restored = import_state(store, data)
    err.write(
        message(
            "cli.state_imported",
            users=len(restored.users),
            passwords=len(restored.passwords),
            groups=len(restored.groups),
            projects=len(restored.projects),
            actions=len(restored.actions),
        )
        + "\n"
    )
    return 0


def _backup(args: argparse.Namespace, paths: AppPaths, err: TextIO) -> int:
    """Write a copy of the state database: today's of the server, or ``--output``."""
    target: Path = args.output
    if target is None:
        target = paths.backup_dir / copy_name(date.today())
        try:
            private_directory(paths.backup_dir)
        except OSError as error:
            detail = error.strerror or str(error)
            raise StateError(
                message("state.copy_failed", path=target, detail=detail),
                code="io_error",
                reason="copy_failed",
            ) from error
    write_copy(paths.state_file, target)
    err.write(message("cli.state_backup_written", path=target) + "\n")
    return 0


# Text.


def _user_text(user: User) -> str:
    password = label("cli.password_state", user.password)
    if user.password == "temporary" and user.password_expires_at is not None:
        password = message("cli.password_until", end=_time(user.password_expires_at))
    text = message(
        "cli.user_line",
        id=user.id,
        name=user.name,
        roles=_listing(message(f"role.{role}") for role in user.roles),
        groups=_listing(user.groups),
        password=password,
    )
    return text + (message("cli.user_disabled") if user.disabled else "")


def _time(moment: datetime) -> str:
    return moment.astimezone().strftime("%Y-%m-%d %H:%M")


def _group_text(group: Group) -> str:
    return message(
        "cli.group_line", id=group.id, name=group.name, members=_listing(group.members)
    )


def _listing(values: Iterable[str]) -> str:
    return ", ".join(values) or message("cli.none")


def _json_line(data: dict[str, object]) -> str:
    return json.dumps(data, ensure_ascii=False) + "\n"


# Parsers.


def _id(parser: CommandParser, help_key: str) -> None:
    parser.add_argument("--id", required=True, metavar="ID", help=message(help_key))


def _confirmed(parser: CommandParser) -> None:
    parser.add_argument(
        "--yes", required=True, action="store_true", help=message("cli.remove_yes_help")
    )


def _name(parser: CommandParser) -> None:
    parser.add_argument(
        "--name", metavar=message("metavar.name"), help=message("cli.name_help")
    )


def _roles(parser: CommandParser) -> None:
    parser.add_argument(
        "--role",
        dest="roles",
        action="append",
        choices=ROLES,
        default=[],
        help=message("cli.role_help"),
    )


def _members(parser: CommandParser) -> None:
    parser.add_argument(
        "--member",
        dest="members",
        action="append",
        default=[],
        metavar=message("metavar.person"),
        help=message("cli.member_help"),
    )

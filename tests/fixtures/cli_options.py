"""The options of a command, read from the declaration of the command line."""

from collections.abc import Mapping, Sequence

from archiwista.cli import build_parser
from archiwista.command_line import choices, query_flag


def command_options(name: str) -> dict[str, list[str]]:
    """Return the flags of each option of a command, without the general ones.

    Parameters
    ----------
    name : str
        The full name of the command.

    Returns
    -------
    dict[str, list[str]]
        The flags by the option's ``dest``.
    """
    parser = build_parser()
    for word in name.split(" "):
        parser = choices(parser)[word]
    return {
        action.dest: list(action.option_strings)
        for action in parser._actions
        if action not in parser.general
    }


def route_options(params: Mapping[str, str | Sequence[str]]) -> list[str]:
    """Return the options that ask what the parameters of a route ask.

    Parameters
    ----------
    params : Mapping[str, str or Sequence[str]]
        The parameters; a list is a repeated option, ``true`` and ``false`` the flag
        ``--x`` or ``--no-x``.
    """
    options = []
    for name, value in params.items():
        flag = query_flag(name)
        for item in [value] if isinstance(value, str) else value:
            if item in ("true", "false"):
                options.append(flag if item == "true" else f"--no-{flag[2:]}")
            else:
                options.append(f"{flag}={item}")
    return options

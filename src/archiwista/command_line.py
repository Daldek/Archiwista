"""The command line, declared with argparse and read by Nogat's convention (AGI §3).

A `CommandParser` declares the program, a group or a command: its options, its
examples and its help. `Commands` puts each command under its full name
(``project pin``) into its group. `LineReader` reads the words of a call with these
declarations itself, because argparse takes shortened flags, keeps the last of a
repeated option and words its refusals in English only:

- the general flags (``-h``, ``-V``, ``--json``, ``--lang``, ``-v``, ``-q``) stand
  anywhere;
- every value follows the flag of its option; a list is given with commas, by its flag
  again or both (`TextList`: by its flag alone, as a text may hold a comma); an option
  of one value is given once;
- the forms of an earlier release (``archiwista.old_names``) are read as the current
  ones, and `LineReader.warnings` names each with what replaces it (AGI-3.20).

A line that cannot be read is a `LineError` with a ``validation_error`` whose
``details`` have the reason, the ``option`` and its ``flag`` as typed (AGI-3.3).
"""

import argparse
import difflib
import re
import shlex
from collections import deque
from collections.abc import Callable, Iterable, Mapping, Sequence
from importlib.metadata import version
from typing import Any, Final, cast

from archiwista.error_document import Problem
from archiwista.messages import Lang, Message, message
from archiwista.old_names import OLD_COMMANDS, OLD_FORMS, REMOVED_IN, OldForm

PROGRAM: Final = "archiwista"
LANG_OPTION: Final = "--lang"
# The languages of ``--lang``, each its own value (A-ADR-053 erratum 2).
LANGUAGES: Final[dict[str, Lang]] = {"pl": "pl", "en": "en"}
# The parameters of the API's queries whose option has another name.
_QUERY_FLAGS = {
    "q": "--query",
    "version": "--version-id",
    "bbox_crs": "--crs",
    "from": "--start",
    "to": "--end",
}
# What the old form of a switch took for on and off: ``--active false``.
_TRUTH = {
    **dict.fromkeys(("true", "t", "yes", "y", "on", "1"), True),
    **dict.fromkeys(("false", "f", "no", "n", "off", "0"), False),
}
# A word that begins as a negative number is a value: ``--years -2023``.
_NEGATIVE = re.compile(r"-[0-9.]")


class TextList(argparse._AppendAction):
    """A list whose texts may hold a comma: one text per flag, never split."""


class RefusedValue(argparse.ArgumentTypeError):
    """What the ``type`` of an option raises for a value it refuses.

    Parameters
    ----------
    reason : str
        ``details.reason`` of the refusal, e.g. ``out_of_range``.
    detail : str
        What the option takes.
    """

    def __init__(self, reason: str, detail: str) -> None:
        super().__init__(detail)
        self.reason = reason


class LineError(Exception):
    """A line that cannot be read: ``problem`` says why and how to repair it."""

    def __init__(self, problem: Problem) -> None:
        super().__init__(problem.detail)
        self.problem = problem


class _Formatter(argparse.HelpFormatter):
    """Mark the required options."""

    def _get_help_string(self, action: argparse.Action) -> str | None:
        if not action.required or not action.help:
            return action.help
        return f"{action.help} {message('command_line.required')}"


class CommandParser(argparse.ArgumentParser):
    """The options, the examples and the help of the program, a group or a command.

    Parameters
    ----------
    prog : str
        The words that name it, ``archiwista project pin``.
    description : str
        One sentence saying what it does.
    examples : sequence of str, optional
        Calls that end the help, the words after ``archiwista``.
    old_names : sequence of (str, str), optional
        Old names the help tells of, each with the current one.
    """

    def __init__(
        self,
        *,
        prog: str,
        description: str,
        examples: Sequence[str] = (),
        old_names: Sequence[tuple[str, str]] = (),
        **inherited: Any,
    ) -> None:
        # ``inherited``: what argparse hands on to a subparser (``color`` from 3.14).
        super().__init__(
            prog=prog,
            description=description,
            add_help=False,
            allow_abbrev=False,
            formatter_class=_Formatter,
            **inherited,
        )
        self.examples = list(examples)
        self.old_names = list(old_names)
        self._optionals.title = message("command_line.options")
        general = self.add_argument_group(message("command_line.general"))
        general.add_argument(
            "-h", "--help", action="help", help=message("command_line.help_help")
        )
        general.add_argument(
            "-V",
            "--version",
            action="version",
            version=f"{PROGRAM} {version(PROGRAM)}",
            help=message("command_line.version_help"),
        )
        general.add_argument(
            "--json",
            action="store_true",
            default=argparse.SUPPRESS,
            help=message("command_line.json_help"),
        )
        general.add_argument(
            LANG_OPTION,
            choices=tuple(LANGUAGES),
            default=argparse.SUPPRESS,
            help=message("cli.lang_help"),
        )
        general.add_argument(
            "-v",
            "--verbose",
            action="store_true",
            default=argparse.SUPPRESS,
            help=message("cli.verbose_help"),
        )
        general.add_argument(
            "-q",
            "--quiet",
            action="store_true",
            default=argparse.SUPPRESS,
            help=message("cli.quiet_help"),
        )
        self.general = frozenset(general._group_actions)

    @property
    def flags(self) -> dict[str, str]:
        """Return the flag of each option by its name, ``dest`` and query parameter."""
        flags = {}
        for action in self._actions:
            if action not in self.general and action.option_strings:
                flag = flag_of(action)
                flags[action.dest] = flags[option_name(flag)] = flag
        known = set(flags.values())
        flags |= {name: flag for name, flag in _QUERY_FLAGS.items() if flag in known}
        return flags

    def format_help(self) -> str:
        """Return the help: the sentence, the usage, the options, the examples."""
        formatter = self._get_formatter()
        formatter.add_text(self.description)
        usage = self._usage().replace("%", "%%")
        formatter.add_usage(usage, (), (), message("command_line.usage"))
        for group in self._action_groups:
            formatter.start_section(group.title)
            formatter.add_text(group.description)
            formatter.add_arguments(group._group_actions)
            formatter.end_section()
        blocks = [formatter.format_help().rstrip("\n")]
        if self.old_names:
            lines: list[str] = [message("command_line.old_names")]
            lines += [
                "  "
                + message(
                    "command_line.old_names_item", old=old, new=new, version=REMOVED_IN
                )
                for old, new in self.old_names
            ]
            blocks.append("\n".join(lines))
        if self.examples:
            lines = [message("command_line.examples")]
            lines += [f"  {PROGRAM} {example}" for example in self.examples]
            blocks.append("\n".join(lines))
        return "\n\n".join(blocks) + "\n"

    def _usage(self) -> str:
        """Return the call with what it needs: ``… --project PROJECT [options]``."""
        needed = [
            _with_value(action)
            for action in self._actions
            if action.required and action.option_strings
        ]
        needed += [
            f"({' | '.join(_with_value(action) for action in group._group_actions)})"
            for group in self._mutually_exclusive_groups
            if group.required
        ]
        if self._subparsers is not None:
            needed.append(str(message("metavar.command")))
        return " ".join([self.prog, *needed, message("command_line.options_word")])


def _with_value(action: argparse.Action) -> str:
    """Return the flag of an option with the placeholder of its value."""
    flag = flag_of(action)
    if action.nargs == 0:
        return flag
    if action.metavar is None and action.choices is not None:
        return f"{flag} {{{','.join(map(str, action.choices))}}}"
    return f"{flag} {action.metavar or action.dest.upper()}"


def flag_of(action: argparse.Action) -> str:
    """Return the long flag of an option."""
    return next(flag for flag in action.option_strings if flag.startswith("--"))


class Commands:
    """The commands of the program, each declared under its full name.

    Parameters
    ----------
    parser : CommandParser
        The program.
    """

    def __init__(self, parser: CommandParser) -> None:
        self._root = _subcommands(parser)
        self._groups: dict[
            str, tuple[CommandParser, argparse._SubParsersAction[CommandParser]]
        ] = {}

    def add(self, name: str, help_key: str, *examples: str) -> CommandParser:
        """Add a command and return its parser.

        Parameters
        ----------
        name : str
            ``<group> <command>``, or the one word of a command that runs or looks
            after the program (AGI-3.19). A group is made with its first command; its
            help is the message ``command_line.group_<group>``.
        help_key : str
            The catalog key of what the command does.
        *examples : str
            Calls that end its help, the words after ``archiwista``; the first one is
            among the examples of its group.
        """
        form = OLD_FORMS.get(name, OldForm())
        old_name = [] if form.name is None else [(form.name, name)]
        text = message(help_key)
        word, among = name, self._root
        if " " in name:
            group, word = name.split(" ")
            if group not in self._groups:
                about = message(f"command_line.group_{group}")
                parser = self._root.add_parser(group, help=about, description=about)
                self._groups[group] = parser, _subcommands(parser)
            parser, among = self._groups[group]
            if len(parser.examples) < 3:
                parser.examples += examples[:1]
            parser.old_names += old_name
        return among.add_parser(
            word,
            help=text,
            description=text,
            examples=examples,
            old_names=old_name + _old_options(form),
        )


def _subcommands(
    parser: CommandParser,
) -> "argparse._SubParsersAction[CommandParser]":
    return parser.add_subparsers(
        title=message("command_line.commands"), metavar=message("metavar.command")
    )


def _old_options(form: OldForm) -> list[tuple[str, str]]:
    """Return the old forms of a command's options, each with the current one."""
    named = list(form.options.items())
    named += [(f"{flag} false", f"--no-{flag[2:]}") for flag in form.switches]
    if form.values:
        named.append((message("command_line.bare_value"), ", ".join(form.values)))
    named += [
        (message("command_line.without", flag=flag), f"{flag} {text}".rstrip())
        for flag, text in form.implied.items()
    ]
    return named


def choices(parser: argparse.ArgumentParser) -> Mapping[str, CommandParser]:
    """Return the groups and commands right below a parser, by their word."""
    for action in parser._actions:
        if isinstance(action, argparse._SubParsersAction):
            return cast("Mapping[str, CommandParser]", action.choices)
    return {}


class LineReader:
    """Read a call of the program.

    Parameters
    ----------
    program : CommandParser
        The declaration of the program with its commands (`Commands`).

    Attributes
    ----------
    parser : CommandParser
        The program, the group or the command the words name so far.
    command : str or None
        The full name of the command, once it is known.
    warnings : list of Message
        One line for each old form of the call.
    quiet : bool
        Whether ``--quiet`` was read.
    """

    def __init__(self, program: CommandParser) -> None:
        self.parser = program
        self.command: str | None = None
        self.warnings: list[Message] = []
        self._program = program
        self._words: deque[str] = deque()
        self._given: dict[str, Any] = {}

    @property
    def quiet(self) -> bool:
        """Whether ``--quiet`` was read."""
        return bool(self._given.get("quiet"))

    def read(self, argv: Sequence[str]) -> argparse.Namespace | str:
        """Read the words after the program's name.

        Parameters
        ----------
        argv : sequence of str
            The words.

        Returns
        -------
        argparse.Namespace or str
            The options by ``dest``, with ``command`` (the full name), ``action``
            (its last word), ``json``, ``lang``, ``verbose`` and ``quiet``; or the
            text the call asks for: a help or the version.

        Raises
        ------
        LineError
            The call cannot be read.
        """
        self._words = deque(argv)
        text = self._find_command()
        if text is None and self.command is None:
            text = self.parser.format_help()
        form = OLD_FORMS.get(self.command or "", OldForm())
        if text is None:
            text = self._read_options(form)
        if text is not None:
            return text
        self._check(form)
        return self._namespace()

    # The command.

    def _find_command(self) -> str | None:
        """Take the words of the command; return the text a general flag asks for."""
        group: str | None = None
        while self._words and self.command is None:
            word = self._words[0]
            if _is_flag(word):
                if self._general(word.partition("=")[0]) is None:
                    if group in OLD_COMMANDS:  # ``preview --size 256 REF``
                        self._old_command(cast(str, group))
                        break
                    raise self._unknown_option(word.partition("=")[0])
                if (text := self._read_general()) is not None:
                    return text
                continue
            name = word if group is None else f"{group} {word}"
            below = choices(self.parser)
            if word in below:
                self._words.popleft()
                self.parser = below[word]
                if choices(self.parser):
                    group = word
                else:
                    self.command = name
            elif name in OLD_COMMANDS:
                self._words.popleft()
                self._old_command(name)
            elif group in OLD_COMMANDS:  # ``project raba``
                self._old_command(cast(str, group))
            else:
                raise self._unknown_command(name, below)
        if self.command is None and group is not None:
            current = OLD_COMMANDS.get(group)
            if current is not None and not OLD_FORMS[current].values:
                self._old_command(group)  # ``token`` alone was a whole call
        return None

    def _old_command(self, name: str) -> None:
        """Take an old name of a command as the command it is now."""
        self.command = OLD_COMMANDS[name]
        self.parser = self._program
        for word in self.command.split(" "):
            self.parser = choices(self.parser)[word]
        self._warn(name, self.command)

    # The options.

    def _general(self, flag: str) -> argparse.Action | None:
        action = self.parser._option_string_actions.get(flag)
        return action if action in self.parser.general else None

    def _read_general(self) -> str | None:
        """Take a general flag; return the text it asks for."""
        flag, equals, value = self._words.popleft().partition("=")
        action = self._general(flag)
        assert action is not None  # the caller looked it up
        if action.nargs == 0 and equals:
            raise self._takes_no_value(flag)
        if isinstance(action, argparse._HelpAction):
            return self.parser.format_help()
        if isinstance(action, argparse._VersionAction):
            return f"{action.version}\n"
        if action.nargs == 0:
            self._given[action.dest] = True
        else:
            self._store(action, flag, value if equals else self._value(flag))
        return None

    def _read_options(self, form: OldForm) -> str | None:
        """Take the options of the command; return the text a general flag asks for."""
        bare: list[str] = []
        while self._words:
            word = self._words[0]
            if word == "--":
                self._words.popleft()
                bare += self._words
                break
            if not _is_flag(word):
                bare.append(self._words.popleft())
                continue
            flag, equals, value = word.partition("=")
            new = form.options.get(flag)
            alone = not equals and (len(self._words) < 2 or _is_flag(self._words[1]))
            if alone and self._general(flag):
                new = None  # ``--version`` without a value is the program's
            if new is not None:
                self._warn(flag, new)
            elif self._general(flag) is not None:
                if flag == "--version" and not alone and not equals:
                    raise self._version_value(self._words[1])
                if (text := self._read_general()) is not None:
                    return text
                continue
            action = self.parser._option_string_actions.get(new or flag)
            if action is None:
                raise self._unknown_option(flag)
            self._words.popleft()
            if action.nargs == 0:
                if flag in form.switches:
                    flag, equals = self._old_switch(flag, equals, value)
                if equals:
                    raise self._takes_no_value(flag)
                self._switch(action, flag)
                continue
            self._store(action, flag, value if equals else self._value(flag))
            if flag in form.spaced and not equals:
                self._read_spaced(action, flag, value)
        self._read_bare(form, bare)
        return None

    def _value(self, flag: str) -> str:
        """Take the value that follows a flag."""
        if not self._words or _is_flag(self._words[0]):
            raise self._refused(
                "missing_value", message("command_line.missing_value", flag=flag), flag
            )
        return self._words.popleft()

    def _switch(self, action: argparse.Action, flag: str) -> None:
        value = not flag.startswith("--no-")
        if self._given.get(action.dest, value) != value:
            raise self._repeated(flag)
        self._given[action.dest] = value

    def _store(
        self, action: argparse.Action, flag: str, text: str, *, whole: bool = False
    ) -> None:
        """Keep the value of an option; the values of a list add up."""
        if isinstance(action, argparse._AppendAction):
            whole = whole or isinstance(action, TextList)
            parts = [text] if whole else [part.strip() for part in text.split(",")]
            values = self._given.setdefault(action.dest, [])
            values += [self._converted(action, flag, part) for part in parts if part]
        elif action.dest in self._given:
            raise self._repeated(flag)
        else:
            self._given[action.dest] = self._converted(action, flag, text)

    def _converted(self, action: argparse.Action, flag: str, text: str) -> Any:
        """Return the value of a text by the option's ``type`` and ``choices``."""
        convert = cast("Callable[[str], Any] | None", action.type)
        try:
            value = text if convert is None else convert(text)
        except argparse.ArgumentTypeError as error:
            raise self._refused(
                error.reason if isinstance(error, RefusedValue) else "wrong_type",
                message("command_line.refused_value", flag=flag, detail=error.args[0]),
                flag,
                value=text,
            ) from error
        except ValueError as error:
            raise self._refused(
                "wrong_type",
                message("command_line.not_a_number", flag=flag, value=text),
                flag,
                value=text,
            ) from error
        if action.choices is not None and value not in action.choices:
            allowed = list(action.choices)
            raise self._refused(
                "not_allowed",
                message(
                    "command_line.not_allowed",
                    flag=flag,
                    value=text,
                    allowed=", ".join(allowed),
                ),
                flag,
                value=text,
                allowed=allowed,
            )
        return value

    # The old forms of values.

    def _old_switch(self, flag: str, equals: str, value: str) -> tuple[str, str]:
        """Take ``--active false`` as ``--no-active``; return the flag and the rest."""
        given = value if equals else next(iter(self._words), "")
        on = _TRUTH.get(given.lower())
        if on is None:
            return flag, equals
        if not equals:
            self._words.popleft()
        new = flag if on else f"--no-{flag[2:]}"
        self._warn(f"{flag} {given}", new)
        return new, ""

    def _read_spaced(self, action: argparse.Action, flag: str, first: str) -> None:
        """Take the further values of ``--role admin store_writer``."""
        more = []
        while self._words and not _is_flag(self._words[0]):
            more.append(self._words.popleft())
            self._store(action, flag, more[-1], whole=True)
        if more:
            values = [str(value) for value in self._given[action.dest]]
            self._warn(
                f"{flag} {' '.join(values)}", f"{flag_of(action)} {','.join(values)}"
            )

    def _read_bare(self, form: OldForm, bare: Sequence[str]) -> None:
        """Take the values without a flag as the options they stood for."""
        taken = []
        for place, text in enumerate(bare):
            flag = form.values[min(place, len(form.values) - 1)] if form.values else ""
            action = self.parser._option_string_actions.get(flag)
            many = isinstance(action, argparse._AppendAction)
            if action is None or (place >= len(form.values) and not many):
                raise self._refused(
                    "unexpected_argument",
                    message("command_line.unexpected_argument", value=text),
                    value=text,
                )
            self._store(action, flag, text, whole=True)
            taken.append(f"{flag} {shlex.quote(text)}")
        if taken:
            self.warnings.append(
                message(
                    "command_line.old_values", new=" ".join(taken), version=REMOVED_IN
                )
            )

    def _warn(self, old: str, new: str) -> None:
        warning = message("command_line.old_name", old=old, new=new, version=REMOVED_IN)
        if warning not in self.warnings:
            self.warnings.append(warning)

    # The whole call.

    def _check(self, form: OldForm) -> None:
        """Refuse options that exclude each other and those the call lacks."""
        if self._given.get("verbose") and self._given.get("quiet"):
            raise self._exclusive(["--verbose", "--quiet"])
        missing = [
            flag_of(action)
            for action in self.parser._actions
            if action.required and action.dest not in self._given
        ]
        if self._has("--bbox") and self._has("--crs") is False:
            missing.append("--crs")  # a box names its CRS (AGI-3.14)
        for flag in [flag for flag in missing if flag in form.implied]:
            self._imply(flag, form.implied[flag])
            missing.remove(flag)
        for group in self.parser._mutually_exclusive_groups:
            actions = group._group_actions
            given = [
                flag_of(a)
                for a in actions
                if self._given.get(a.dest, False) is not False
            ]
            if len(given) > 1:
                raise self._exclusive(given)
            if group.required and not given:
                flags = [flag_of(action) for action in actions]
                raise self._refused(
                    "missing_option",
                    message("command_line.missing_one_of", flags=", ".join(flags)),
                    one_of=flags,
                )
        if missing:
            detail = message("command_line.missing_option", flags=", ".join(missing))
            raise self._refused("missing_option", detail, missing[0], missing=missing)

    def _has(self, flag: str) -> bool | None:
        """Return whether an option is given; ``None`` when the command lacks it."""
        action = self.parser._option_string_actions.get(flag)
        return None if action is None else action.dest in self._given

    def _imply(self, flag: str, text: str) -> None:
        """Take what a call without an option meant before the option was required."""
        action = self.parser._option_string_actions[flag]
        if action.nargs == 0:
            self._switch(action, flag)
        else:
            self._store(action, flag, text)
        new = f"{flag} {text}".rstrip()
        self.warnings.append(
            message("command_line.old_missing", new=new, version=REMOVED_IN)
        )

    def _namespace(self) -> argparse.Namespace:
        command = cast(str, self.command)
        args = argparse.Namespace(json=False, lang=None, verbose=False, quiet=False)
        for action in self.parser._actions:
            if argparse.SUPPRESS not in (action.dest, action.default):
                setattr(args, action.dest, action.default)
        for dest, value in self._given.items():
            setattr(args, dest, value)
        args.command = command
        args.action = command.rpartition(" ")[2]
        return args

    # The refusals.

    def _refused(
        self,
        reason: str,
        detail: Message,
        flag: str | None = None,
        *,
        hint: Message | None = None,
        **details: object,
    ) -> LineError:
        named: dict[str, object] = {"reason": reason}
        if flag is not None:
            action = self.parser._option_string_actions.get(flag)
            name = flag if action is None else flag_of(action)
            named |= {"option": option_name(name), "flag": flag}
        hint = hint or message("command_line.help_hint", command=self.parser.prog)
        return LineError(
            Problem("validation_error", detail, hint, details={**named, **details})
        )

    def _version_value(self, value: str) -> LineError:
        """Refuse a value of the program's ``--version``, meant for another option."""
        return self._refused(
            "unexpected_argument",
            message("command_line.unexpected_argument", value=value),
            hint=self._did_you_mean("--version", ["--version-id"])
            if "--version-id" in self.parser._option_string_actions
            else None,
            value=value,
        )

    def _takes_no_value(self, flag: str) -> LineError:
        detail = message("command_line.takes_no_value", flag=flag)
        return self._refused("wrong_type", detail, flag)

    def _repeated(self, flag: str) -> LineError:
        detail = message("command_line.repeated_option", flag=flag)
        return self._refused("repeated_option", detail, flag)

    def _exclusive(self, flags: list[str]) -> LineError:
        detail = message("command_line.exclusive_options", flags=", ".join(flags))
        return self._refused("exclusive_options", detail, options=flags)

    def _unknown_option(self, flag: str) -> LineError:
        known = [f for f in self.parser._option_string_actions if f.startswith("--")]
        return self._refused(
            "unknown_option",
            message("command_line.unknown_option", flag=flag, command=self.parser.prog),
            flag,
            hint=self._did_you_mean(flag, known),
        )

    def _unknown_command(self, name: str, below: Iterable[str]) -> LineError:
        words = [*name.split(" ")[:-1]]
        known = [" ".join([*words, word]) for word in below]
        return self._refused(
            "unknown_command",
            message("command_line.unknown_command", command=name),
            hint=self._did_you_mean(name, known),
            command=name,
        )

    def _did_you_mean(self, word: str, known: Sequence[str]) -> Message | None:
        close = difflib.get_close_matches(word, known, n=3)
        if not close:
            return None
        return message(
            "command_line.did_you_mean",
            names=", ".join(close),
            command=self.parser.prog,
        )


def query_flag(parameter: str) -> str:
    """Return the flag of an option made from a parameter of an API query."""
    return _QUERY_FLAGS.get(parameter, "--" + parameter.replace("_", "-"))


def option_name(flag: str) -> str:
    """Return the name of an option as documents write it: ``version_id``."""
    return flag.lstrip("-").replace("-", "_")


def _is_flag(word: str) -> bool:
    """Return whether a word is a flag, not a value such as ``-2023`` or ``-``."""
    return (
        word.startswith("-")
        and word != "-"
        and _NEGATIVE.match(word) is None
        and " " not in word.partition("=")[0]
    )

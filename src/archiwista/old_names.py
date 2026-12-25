"""The forms of the command line of an earlier release, taken for a time (AGI-3.20).

`OLD_FORMS` is the one place that names them: for each command its old name, the
options its values without a flag stood for, and the old names of its options.
``archiwista.command_line`` reads them as the current ones and warns; the help names
them, and the snapshot ``interface/cli.json`` marks them ``deprecated``. To end the
time of a name, delete it here.
"""

from collections.abc import Mapping
from dataclasses import dataclass, field
from types import MappingProxyType
from typing import Final

REMOVED_IN: Final = "0.14.0"
"""The version that takes the old forms no more."""


@dataclass(frozen=True, slots=True, kw_only=True)
class OldForm:
    """How a command was called before.

    Attributes
    ----------
    name : str or None
        Its old name; ``None`` when only its options changed.
    values : tuple of str
        The flags of the values it took without one, in their order; more values than
        flags go to the last one when that is a list.
    options : Mapping of str to str
        Each old flag and the current one.
    spaced : tuple of str
        The flags of lists that took several values after one flag, with spaces.
    switches : tuple of str
        The flags that took ``true`` or ``false``, now ``--x`` and ``--no-x``.
    implied : Mapping of str to str
        The flags a call may still leave out, each with the value it then had (empty
        for a flag without one); ``--crs`` counts beside ``--bbox`` only.
    """

    name: str | None = None
    values: tuple[str, ...] = ()
    options: Mapping[str, str] = field(default_factory=dict)
    spaced: tuple[str, ...] = ()
    switches: tuple[str, ...] = ()
    implied: Mapping[str, str] = field(default_factory=dict)


_PROJECT = ("--project",)
_GROUP = ("--project", "--group")
_VERSION = ("--store", "--version-id")
_CALL = ("--producer", "--command")
_ID = ("--id",)
_JOB = ("--job",)
_STATION = ("--station",)
_RANGE = {"--from": "--start", "--to": "--end"}
_TIME = {"--since": "--start", "--until": "--end"}
_DEGREES = {"--crs": "EPSG:4326"}
_STATIONS = OldForm(
    options={"--q": "--query", "--bbox-crs": "--crs"},
    switches=("--active", "--boundary"),
    implied=_DEGREES,
)
_REMOVED = OldForm(values=_ID, implied={"--yes": ""})

OLD_FORMS: Final[Mapping[str, OldForm]] = MappingProxyType(
    {
        "project activity": OldForm(name="project-activity", values=_PROJECT),
        "project area": OldForm(name="project-area", values=_PROJECT),
        "project close": OldForm(name="project-close", values=_GROUP),
        "project compare": OldForm(name="project-check", values=_GROUP),
        "project delete": OldForm(name="project-delete", values=_PROJECT),
        "project draft": OldForm(name="project-draft", values=_GROUP),
        "project edit": OldForm(name="project-edit", values=_PROJECT),
        "project export": OldForm(
            name="project-export", values=("--project", "--name")
        ),
        "project init": OldForm(name="project-init", values=("--project-dir",)),
        "project list": OldForm(name="projects"),
        "project list-exports": OldForm(name="project-exports", values=_PROJECT),
        "project migrate": OldForm(name="project-migrate", values=_PROJECT),
        "project pin": OldForm(
            name="project-pin", values=_GROUP, options={"--version": "--version-id"}
        ),
        "project reopen": OldForm(name="project-reopen", values=_GROUP),
        "project repin": OldForm(name="project-repin", values=_GROUP),
        "project restore": OldForm(name="project-restore", values=_GROUP),
        "project share": OldForm(
            name="share", values=_PROJECT, spaced=("--user", "--group")
        ),
        "project show": OldForm(name="project", values=_PROJECT),
        "project store": OldForm(
            name="project-store", values=("--project", "--producer")
        ),
        "project uncall": OldForm(name="project-uncall", values=_GROUP),
        "project unpin": OldForm(name="project-unpin", values=_GROUP),
        "project verify": OldForm(name="project-verify", values=_GROUP),
        "slot find": OldForm(
            name="search",
            values=("--query",),
            options={"--bbox-crs": "--crs"},
            implied=_DEGREES,
        ),
        "slot show": OldForm(name="entry", values=("--store", "--slot")),
        "layer list": OldForm(name="layers"),
        "version show": OldForm(name="version", values=_VERSION),
        "version command": OldForm(name="version-command", values=_VERSION),
        "version compare": OldForm(name="compare", values=("--a", "--b")),
        "version list-pinned": OldForm(name="pinned-versions"),
        "file list": OldForm(name="files", values=_PROJECT, options={"--q": "--query"}),
        "file show": OldForm(name="file", values=("--project", "--file-id")),
        "file snapshot": OldForm(
            name="snapshot",
            values=("--project", "--file-id"),
            options={"--plan": "--check"},
        ),
        "file scan": OldForm(name="own-scan"),
        "preview show": OldForm(name="preview", values=("--ref",)),
        "preview build": OldForm(name="preview-warm"),
        "index build": OldForm(name="reindex"),
        "source list": OldForm(name="sources"),
        "token create": OldForm(name="token"),
        "availability fetch": OldForm(name="availability check", values=("--area-id",)),
        "availability show": OldForm(values=("--area-id",)),
        "commands parse": OldForm(values=("--producer", "--line")),
        "commands validate": OldForm(values=_CALL),
        "commands format": OldForm(values=_CALL),
        "commands area": OldForm(values=_CALL),
        "jobs start": OldForm(values=("--kind", "--producer")),
        "jobs plan": OldForm(values=_JOB),
        "jobs show": OldForm(values=_JOB),
        "jobs cancel": OldForm(values=_JOB),
        "jobs retry": OldForm(values=_JOB),
        "jobs log": OldForm(values=_JOB),
        "users add": OldForm(values=_ID, spaced=("--role",)),
        "users roles": OldForm(values=("--id", "--role")),
        "users remove": _REMOVED,
        "users password": OldForm(values=_ID),
        "users disable": OldForm(values=_ID),
        "users enable": OldForm(values=_ID),
        "users end-sessions": OldForm(values=_ID),
        "groups add": OldForm(values=_ID, spaced=("--member",)),
        "groups members": OldForm(values=("--id", "--member")),
        "groups remove": _REMOVED,
        "state import": OldForm(values=("--input-file",)),
        "stations list": _STATIONS,
        "stations timeline": _STATIONS,
        "stations show": OldForm(values=_STATION),
        "stations series": OldForm(
            values=_STATION, options={"--version": "--version-id", **_RANGE}
        ),
        "stations handoff": OldForm(values=_STATION, options=_RANGE),
        "stations compare": OldForm(options=_RANGE),
        "log list": OldForm(options=_TIME),
        "log export": OldForm(options=_TIME),
    }
)
"""The old form of each command that has one, by its current name."""

OLD_COMMANDS: Final[Mapping[str, str]] = MappingProxyType(
    {form.name: name for name, form in OLD_FORMS.items() if form.name is not None}
)
"""Each old name of a command and the current one."""

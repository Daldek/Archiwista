"""Installation diagnostics shown by ``archiwista doctor``.

Besides the plugins, the stores and the settings, the report names each of
Archiwista's folders with the setting that placed it (the data folder, the
state folder, the caches and the copies of the state database with the newest
one), and checks them (A-ADR-067): an error when SQLite files would lie on an
SMB mount where SQLite cannot write, a note while files still wait in the data
folder for the move to the state folder and the caches, warnings for copies
that stopped, a folder of copies that cannot be written, and a state folder
with less room than its index.
"""

import json
import os
import shutil
import socket
import sqlite3
import stat
import sys
from collections.abc import Callable
from contextlib import suppress
from dataclasses import asdict, dataclass
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any, Literal, TextIO

from archiwista._errors import OUTCOMES
from archiwista.auth import access_key
from archiwista.auth.passwords import sign_in_administrators
from archiwista.config import (
    APP_NAME,
    BACKUP_DIR_NAME,
    MOUNTINFO_PATH,
    PROJECTS_DIR_NAME,
    AppPaths,
    AppSettings,
    ConfigStore,
    SettingsProblem,
    SettingsValidationError,
    SourceRegistryView,
    TeamSettings,
    in_effect,
    validate_settings,
    wants_default_store,
)
from archiwista.default_store import deriver
from archiwista.demo.notice import DemoNoticeError, read_notice
from archiwista.errors import ProjectFileError, StateError
from archiwista.index.projects import project_directories
from archiwista.local_state import former_paths, pending, share_problems
from archiwista.messages import (
    Lang,
    current_language,
    localize,
    message,
    with_detail,
)
from archiwista.projects import parse_document, read_project_json
from archiwista.projects.migration import LayoutReport, layout_report, plan_migration
from archiwista.security import LOOPBACK_HOST, tls_problem
from archiwista.services.schedule import schedule_problems
from archiwista.shared_settings import CONFIG_ENV, SharedSettings, SharedValue
from archiwista.sources import DefaultRoot, SourceState
from archiwista.sources.markers import field_producer
from archiwista.sources.registry import (
    PluginRegistry,
    install_requirement,
    read_default_root,
    source_fix,
)
from archiwista.state import read_users
from archiwista.state.backup import StateCopy, newest_copy

type CheckLevel = Literal["ok", "note", "warning", "error"]

# The newest copy of the state database this old is a warning.
COPY_WARNING_AGE = timedelta(days=2)

REQUIRED_PRODUCERS = frozenset({"kartograf"})

_FIX_BY_CODE = {
    "root_missing": "fix.reconnect",
    "root_not_directory": "fix.not_directory",
    "root_unreadable": "fix.permissions",
    "root_nested": "fix.nested",
    "project_dir_missing": "fix.project_dir",
    "project_dir_not_directory": "fix.not_directory",
    "project_dir_unreadable": "fix.permissions",
    "own_data_dir_missing": "fix.own_data_dir",
    "own_data_dir_not_directory": "fix.not_directory",
    "own_data_dir_unreadable": "fix.permissions",
    "own_data_dir_inside_store": "fix.own_data_dir",
    "own_data_dir_inside_app_data": "fix.own_data_dir",
    "own_data_dir_overlaps_project": "fix.own_data_dir",
}


@dataclass(frozen=True, slots=True)
class DoctorCheck:
    """One diagnostic line.

    Parameters
    ----------
    level : {"ok", "warning", "error"}
        Errors make ``archiwista doctor`` exit with a non-zero status.
    message : str
        Description of what was found.
    fix : str or None
        Instruction how to repair the problem.
    """

    level: CheckLevel
    message: str
    fix: str | None = None


@dataclass(frozen=True, slots=True)
class DoctorReport:
    """All diagnostic lines in display order."""

    checks: tuple[DoctorCheck, ...]

    @property
    def errors(self) -> int:
        """Number of errors."""
        return sum(check.level == "error" for check in self.checks)

    @property
    def warnings(self) -> int:
        """Number of warnings."""
        return sum(check.level == "warning" for check in self.checks)


def is_port_available(port: int) -> bool:
    """Return whether the server could listen on ``127.0.0.1:port`` now."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
        if sys.platform != "win32":
            probe.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            probe.bind((LOOPBACK_HOST, port))
        except OSError:
            return False
    return True


def run_doctor(
    paths: AppPaths,
    registry: PluginRegistry,
    *,
    port_available: Callable[[int], bool] = is_port_available,
    shared: SharedSettings | None = None,
    mountinfo: Path = MOUNTINFO_PATH,
    lang: Lang | None = None,
) -> DoctorReport:
    """Diagnose plugins, stores, permissions, and the port without writing.

    Parameters
    ----------
    paths : AppPaths
        Configuration file and Archiwista's folders.
    registry : PluginRegistry
        Producer plugins, their states and, for a producer that has them, its
        default store root and its default data root (A-ADR-056), of which
        the default store is made (ADR-066).
    port_available : callable, optional
        Port check, replaceable in tests.
    shared : SharedSettings or None, optional
        ``nogat.toml`` as the command read it; read now when omitted. The
        report names it and where the data folder, the state folder, the
        caches, the copies of the state database, the language and the GUIs
        of the menu „Aplikacje” come from (A-ADR-053, A-ADR-054, A-ADR-067).
    mountinfo : Path, optional
        Linux mount table, replaceable in tests (``directory_checks``).
    lang : {"en", "pl"} or None, optional
        The command line's ``--lang``, which the report names as the language
        and its source instead of ``nogat.toml``'s (A-ADR-053 erratum 2).

    Returns
    -------
    DoctorReport
        Diagnostic lines; nothing is created in stores, project directories,
        or Archiwista's folders. Each project of the project directories
        is named by the names of its folders (``project_layout_checks``),
        those that share one ``id`` are named (``project_id_checks``), and
        each entry of the download schedule is checked against its producer
        (``schedule_checks``). The stores and project directories are those
        in effect, with the default store and project directory of
        ``nogat.toml`` and where they came from.
    """
    shared = SharedSettings.read() if shared is None else shared
    checks: list[DoctorCheck] = []
    saved = _load_settings(paths, checks)
    settings = _in_effect(paths, registry, shared, saved, checks)
    checks.append(shared_file_check(shared))
    states = {state.producer: state for state in registry.states()}
    used = {
        producer: store.id
        for store in settings.stores
        for producer in store.producers()
    }
    for producer in sorted(states):
        required = producer in REQUIRED_PRODUCERS or producer in used
        checks.append(source_check(states[producer], required=required))
        root = read_default_root(registry, producer)
        if root is not None:
            checks.append(default_root_check(producer, root))
        data_root = read_default_root(registry, producer, data=True)
        if data_root is not None:
            checks.append(default_root_check(producer, data_root, data=True))
    for producer, store_id in sorted(used.items()):
        if producer not in states:
            checks.append(
                DoctorCheck(
                    "error",
                    message(
                        "doctor.source_unregistered", producer=producer, store=store_id
                    ),
                    _install_fix(producer),
                )
            )
    checks.extend(
        default_store_checks(
            settings, saved, paths.config_file, shared.value("data_dir")
        )
    )
    checks.extend(_store_checks(settings, registry))
    checks.extend(project_layout_checks(settings))
    checks.extend(project_id_checks(settings))
    checks.extend(schedule_checks(settings, registry, paths))
    checks.extend(directory_checks(paths, shared, mountinfo=mountinfo))
    checks.append(_language_check(shared, lang))
    checks.append(_gui_check(shared))
    privacy = [_privacy_check(paths.data_dir)]
    if paths.local_state != paths.data_dir:
        privacy.append(_privacy_check(paths.local_state, state=True))
    checks.extend(check for check in privacy if check is not None)
    checks.extend(team_checks(settings.team))
    demo = settings.demo
    if demo.enabled:
        text = message("demo.doctor", project=demo.project, set=demo.set)
        checks.append(DoctorCheck("ok", text))
        if demo.notice is not None:
            checks.append(_notice_check(demo.notice))
        admins = None  # Nobody signs in to a demo.
    else:
        admins = team_admin_check(settings.team, paths.state_file)
    if admins is not None:
        checks.append(admins)
    checks.append(_port_check(settings.port, port_available))
    return DoctorReport(tuple(checks))


def _load_settings(paths: AppPaths, checks: list[DoctorCheck]) -> AppSettings:
    config = ConfigStore(paths.config_file)
    fix = message("fix.config", path=paths.config_file)
    try:
        settings = config.load()
    except SettingsValidationError as error:
        checks.extend(
            DoctorCheck("error", problem.message, fix) for problem in error.problems
        )
        return AppSettings()
    if config.exists():
        text = message("doctor.config_ok", path=paths.config_file)
        checks.append(DoctorCheck("ok", text))
    else:
        text = message("doctor.config_absent", path=paths.config_file)
        checks.append(DoctorCheck("warning", text))
    for key in config.retired():
        text = message("doctor.setting_retired", path=paths.config_file, key=key)
        checks.append(DoctorCheck("warning", text, message("fix.setting_retired")))
    for key in config.translated():
        text = message("doctor.setting_translated", path=paths.config_file, key=key)
        fix = message("fix.setting_translated")
        checks.append(DoctorCheck("warning", text, fix))
    return settings


def _in_effect(
    paths: AppPaths,
    registry: PluginRegistry,
    shared: SharedSettings,
    saved: AppSettings,
    checks: list[DoctorCheck],
) -> AppSettings:
    """Return the settings in effect, or the file's with the problem that stops them."""
    try:
        return in_effect(saved, deriver(registry, shared)(saved))
    except SettingsValidationError as error:
        fix = message("fix.config", path=paths.config_file)
        checks.extend(
            DoctorCheck("error", problem.message, fix) for problem in error.problems
        )
        return saved


def default_store_checks(
    settings: AppSettings,
    saved: AppSettings,
    config_file: Path,
    data_dir: SharedValue | None,
) -> list[DoctorCheck]:
    """Describe the default store of ``nogat.toml``, or why there is none (ADR-066).

    Parameters
    ----------
    settings : AppSettings
        The settings in effect.
    saved : AppSettings
        The settings as ``config_file`` holds them.
    config_file : Path
        ``config.toml``, which never holds what ``nogat.toml`` gives.
    data_dir : SharedValue or None
        ``data_dir`` of ``nogat.toml``, the parent of its project directory.

    Returns
    -------
    list[DoctorCheck]
        An ``ok`` line: the default store in effect, made of the producers'
        default roots (each reported by its plugin's line with where it came
        from); none, as no such root exists with its marker; or none, as the
        file names stores of its own or turns it off. Another when
        ``nogat.toml`` gives a data directory without ``projects`` in it.
    """
    store = settings.derived.store
    if store is not None:
        text = message("doctor.default_store", store=store.id, path=config_file)
    elif wants_default_store(saved):
        text = message("doctor.default_store_none")
    elif saved.default_store is False:
        text = message("doctor.default_store_off", path=config_file)
    else:
        text = message("doctor.default_store_own", path=config_file)
    checks = [DoctorCheck("ok", text)]
    if data_dir is not None and settings.derived.project_dir is None:
        projects = Path(data_dir.value) / PROJECTS_DIR_NAME
        if projects not in saved.project_dirs and not projects.is_dir():
            text = message(
                "doctor.project_dir_nogat_absent", path=projects, name=data_dir.name
            )
            checks.append(DoctorCheck("ok", text))
    return checks


def source_check(state: SourceState, *, required: bool) -> DoctorCheck:
    """Describe a producer plugin's state, with a fix when needed.

    Parameters
    ----------
    state : SourceState
        The plugin's state.
    required : bool
        Whether a store or Archiwista itself needs the producer: then an
        unavailable plugin is an error, otherwise a warning.

    Returns
    -------
    DoctorCheck
        ``ok`` with the versions and schemas, or the problem and its fix.
    """
    unknown = message("doctor.unknown")
    values: dict[str, Any] = {
        "producer": state.producer,
        "version": state.package_version or unknown,
        "supported": state.supported_versions or unknown,
        "schemas": ", ".join(state.schemas) or unknown,
    }
    if state.status == "available":
        return DoctorCheck("ok", message("doctor.source_available", **values))
    level: CheckLevel = "error" if required else "warning"
    text = with_detail(message(f"doctor.source_{state.status}", **values), state.detail)
    return DoctorCheck(level, text, source_fix(state))


def default_root_check(
    producer: str, root: DefaultRoot, *, data: bool = False
) -> DoctorCheck:
    """Describe a default root of a producer; it is a report, no problem.

    Parameters
    ----------
    producer : str
        Producer id.
    root : DefaultRoot
        What the producer's adapter reports.
    data : bool, default False
        Whether it is the producer's default data root (A-ADR-056), not its
        default store root.

    Returns
    -------
    DoctorCheck
        ``ok`` with the directory, the layer of the settings that gave it and
        what is there (nothing, a directory, a root with its marker); it has
        no fix.
    """
    kind = "data_root" if data else "root"
    state = "marked" if root.marked else "unmarked" if root.exists else "absent"
    text = message(
        f"doctor.default_{kind}",
        producer=producer,
        path=root.path,
        origin=message(f"doctor.default_root_{root.source}", name=root.name),
        state=message(f"doctor.default_{kind}_{state}"),
    )
    return DoctorCheck("ok", text)


def _install_fix(producer: str) -> str:
    return message("fix.install", requirement=install_requirement(producer))


def _store_checks(
    settings: AppSettings, registry: SourceRegistryView
) -> list[DoctorCheck]:
    if not settings.stores:
        return [
            DoctorCheck("warning", message("doctor.no_stores"), message("fix.wizard"))
        ]
    problems = validate_settings(settings, registry)
    failed = {problem.field for problem in problems}
    checks = [
        DoctorCheck("error", problem.message, _fix(problem)) for problem in problems
    ]
    for index, store in enumerate(settings.stores):
        for directory in store.directories():
            if f"stores[{index}].{directory.field}" in failed:
                continue
            text = message(
                "doctor.store_ok",
                store=store.id,
                producer=directory.field,
                kind=message(f"store.kind_{store.kind}"),
                path=directory.path,
            )
            checks.append(DoctorCheck("ok", text))
    derived = settings.derived
    for index, path in enumerate(settings.project_dirs):
        if f"project_dirs[{index}]" in failed:
            continue
        if path == derived.project_dir:
            text = message("doctor.project_dir_nogat", path=path, name=derived.data_dir)
        else:
            text = message("doctor.project_dir_ok", path=path)
        checks.append(DoctorCheck("ok", text))
    return checks


def schedule_checks(
    settings: AppSettings, registry: PluginRegistry, paths: AppPaths
) -> list[DoctorCheck]:
    """Check the download schedule and its alert's command (A-ADR-065).

    Without either, no line. Each entry whose runs would be refused now (its
    producer, command, store or options, ``services.schedule``) is an error,
    and so is an alert's program that cannot be found.

    Parameters
    ----------
    settings : AppSettings
        The schedule, its alert and the stores.
    registry : PluginRegistry
        Producer plugins: each entry is checked by its producer's adapter.
    paths : AppPaths
        The configuration file the fixes name, and the areas.
    """
    if not settings.schedule and settings.schedule_alert is None:
        return []
    paused = sum(not entry.enabled for entry in settings.schedule)
    text = message("doctor.schedule_ok", count=len(settings.schedule), paused=paused)
    checks = [DoctorCheck("ok", text)]
    fix = message("fix.schedule_entry", path=paths.config_file)
    for problem in schedule_problems(registry, settings, areas=paths.areas_dir):
        text = message(
            "doctor.schedule_problem", field=problem.field, problem=problem.message
        )
        checks.append(DoctorCheck("error", text, problem.hint or fix))
    alert = settings.schedule_alert
    if alert is not None:
        program = alert.argv()[0]
        found = shutil.which(program)
        if found is None:
            text = message("doctor.schedule_alert_missing", program=program)
            fix = message("fix.schedule_alert", path=paths.config_file)
            checks.append(DoctorCheck("error", text, fix))
        else:
            text = message("doctor.schedule_alert_ok", program=found)
            checks.append(DoctorCheck("ok", text))
    return checks


def project_layout_checks(settings: AppSettings) -> list[DoctorCheck]:
    """Name each project of the project directories by its folders' names (A-ADR-062).

    Each project directory discovery finds
    (``index.projects.project_directories``) whose file Archiwista reads:
    ``ok`` for one in 0.5.0's names, which ``archiwista project migrate``
    moves, and for one in 0.5.1's, migrated or new, which only Archiwista
    0.5.1 or newer and Hydrograf 0.8.1 or newer read; a warning for a mixed
    one, with both paths of each folder found under the names that are not
    the project's (an interrupted migration, a folder moved by hand, what an
    older Archiwista wrote into a migrated project; ``layout_report``). A
    file Archiwista cannot read is left out: the list of projects shows it
    invalid. Nothing is written.
    """
    checks: list[DoctorCheck] = []
    for directory in project_directories(settings.project_dirs, settings.stores):
        try:
            data = read_project_json(directory)
            name = parse_document(data).name
        except ProjectFileError:
            continue
        setting = settings.own_data_dirs.get(access_key(directory))
        data_dir = None if setting is None else Path(setting)
        try:
            report = layout_report(plan_migration(directory, data, data_dir=data_dir))
        except OSError as error:
            text = message(
                "doctor.project_layout_unreadable", name=name, path=directory
            )
            detail = with_detail(text, error.strerror or str(error))
            checks.append(DoctorCheck("warning", detail, message("fix.permissions")))
            continue
        checks.append(_layout_check(directory, name, report))
    return checks


def project_id_checks(settings: AppSettings) -> list[DoctorCheck]:
    """Warn of the project directories that share one stable ``id`` (A-ADR-071).

    A project directory copied by hand has the ``id`` of its original, so both
    are one project to the permissions and the history. Nothing is written.
    """
    places: dict[str, list[Path]] = {}
    for directory in project_directories(settings.project_dirs, settings.stores):
        with suppress(ProjectFileError):
            project_id = parse_document(read_project_json(directory)).id
            if project_id is not None:
                places.setdefault(project_id, []).append(directory)
    return [
        DoctorCheck(
            "warning",
            message("doctor.project_id_shared", paths=", ".join(map(str, shared))),
            message("fix.project_id_shared"),
        )
        for shared in places.values()
        if len(shared) > 1
    ]


def _layout_check(directory: Path, name: str, report: LayoutReport) -> DoctorCheck:
    """Return the line of one project's layout: ``old``, ``new`` or ``mixed``."""
    if report.state != "mixed":
        text = message(
            f"doctor.project_layout_{report.state}", name=name, path=directory
        )
        return DoctorCheck("ok", text)
    pairs = "; ".join(
        message("doctor.project_layout_pair", old=old, new=new)
        for old, new in report.pairs
    )
    text = message(
        "doctor.project_layout_mixed", name=name, path=directory, pairs=pairs
    )
    return DoctorCheck("warning", text, message("fix.project_layout_mixed"))


def _fix(problem: SettingsProblem) -> str:
    if problem.hint is not None:
        return problem.hint
    if problem.code == "source_not_installed":
        producer = field_producer(problem.field.rpartition(".")[2])
        return _install_fix(producer)
    return message(_FIX_BY_CODE.get(problem.code, "fix.source"))


def shared_file_check(shared: SharedSettings) -> DoctorCheck:
    """Describe ``nogat.toml``: where it is and whether Archiwista can use it.

    Parameters
    ----------
    shared : SharedSettings
        The file as read.

    Returns
    -------
    DoctorCheck
        ``ok`` with the path, the place that named it and whether it exists,
        or the error why it cannot be used: every other command refuses to run
        then (A-ADR-053).
    """
    if shared.problem is not None:
        fix = message("fix.shared_settings", path=shared.path, variable=CONFIG_ENV)
        # Read before the command chose its language: rendered again in it.
        text = localize(shared.problem, current_language())
        return DoctorCheck("error", text, fix)
    origin = (
        message("doctor.shared_file_variable", variable=CONFIG_ENV)
        if shared.named
        else message("doctor.shared_file_platform")
    )
    state = message(
        "doctor.shared_file_read" if shared.exists else "doctor.shared_file_absent"
    )
    text = message("doctor.shared_file", path=shared.path, origin=origin, state=state)
    return DoctorCheck("ok", text)


def directory_checks(
    paths: AppPaths, shared: SharedSettings, *, mountinfo: Path = MOUNTINFO_PATH
) -> list[DoctorCheck]:
    """Describe Archiwista's folders and check them (A-ADR-067).

    Parameters
    ----------
    paths : AppPaths
        The folders.
    shared : SharedSettings
        ``nogat.toml``, whose key placed each folder, else the default.
    mountinfo : Path, optional
        Linux mount table, replaceable in tests.

    Returns
    -------
    list[DoctorCheck]
        A line per folder with the setting that placed it: the data folder
        (an error when it cannot be written), the state folder, the caches,
        and the copies of the state database with the newest one and its
        age. Then an error per folder of SQLite files on an SMB mount where
        SQLite cannot write (``archiwista serve`` refuses to start), a note
        while files wait in the data folder for the move, and warnings: the
        newest copy more than two days old, or none though the server ran on
        an earlier day (its lifecycle logs); a folder of copies that cannot
        be written; a state folder with less free space than the index.
    """
    data = shared.value("data_dir")
    copies = _origin(data, paths.backup_dir, BACKUP_DIR_NAME, APP_NAME)
    newest = newest_copy(paths.backup_dir)
    checks = [
        _data_dir_check(paths.data_dir, _origin(data, paths.data_dir, APP_NAME)),
        DoctorCheck(
            "ok",
            message(
                "doctor.state_dir_ok",
                path=paths.local_state,
                origin=_origin(shared.value("state_dir"), paths.local_state, APP_NAME),
            ),
        ),
        DoctorCheck(
            "ok",
            message(
                "doctor.caches_ok",
                path=paths.caches,
                origin=_origin(shared.value("cache_dir"), paths.caches, APP_NAME),
            ),
        ),
        _copies_check(paths.backup_dir, copies, newest),
    ]
    checks.extend(
        DoctorCheck("error", problem.text(), problem.hint())
        for problem in share_problems(paths, mountinfo=mountinfo)
    )
    waiting = pending(paths)
    if waiting:
        items = ", ".join(
            entry.name + ("/" if entry.is_dir() else "") for entry in waiting
        )
        text = message("doctor.move_pending", path=paths.data_dir, items=items)
        checks.append(DoctorCheck("note", text))
    checks.extend(_copy_warnings(paths, newest))
    space = _state_space_check(paths)
    if space is not None:
        checks.append(space)
    return checks


def _origin(given: SharedValue | None, directory: Path, *within: str) -> str:
    """Name the setting that gave ``directory``: ``nogat.toml``'s, else the default.

    ``within`` is the place of the folder under the key's directory.
    """
    if given is not None and directory == Path(given.value).joinpath(*within):
        return message("doctor.setting_file", name=given.name)
    return message("doctor.setting_default")


def _copies_check(
    directory: Path, origin: str, newest: StateCopy | None
) -> DoctorCheck:
    """Return the line of the copies of the state database, with the newest one."""
    if newest is None:
        return DoctorCheck(
            "ok", message("doctor.copies_none", path=directory, origin=origin)
        )
    text = message(
        "doctor.copies_ok",
        path=directory,
        origin=origin,
        name=newest.path.name,
        age=_age(datetime.now(UTC) - newest.written_at),
    )
    return DoctorCheck("ok", text)


def _copy_warnings(paths: AppPaths, newest: StateCopy | None) -> list[DoctorCheck]:
    """Warn of copies that stopped and of a folder of copies that cannot be written."""
    now = datetime.now(UTC)
    fix = message("fix.state_copies")
    warnings = []
    if newest is not None:
        age = now - newest.written_at
        if age > COPY_WARNING_AGE:
            text = message("doctor.copies_old", name=newest.path.name, age=_age(age))
            warnings.append(DoctorCheck("warning", text, fix))
    else:
        since = _served_since(paths.logs_dir)
        if since is not None and since < now.date():
            text = message(
                "doctor.copies_missing", path=paths.backup_dir, day=since.isoformat()
            )
            warnings.append(DoctorCheck("warning", text, fix))
    if not _writable(paths.backup_dir):
        text = message("doctor.copies_unwritable", path=paths.backup_dir)
        fix = message("fix.copies_unwritable", path=paths.backup_dir)
        warnings.append(DoctorCheck("warning", text, fix))
    return warnings


def _served_since(logs_dir: Path) -> date | None:
    """Return the oldest day of the server's lifecycle logs (UTC), if any.

    Only ``archiwista serve`` writes lifecycle records (``start``, ``stop``),
    one file ``lifecycle-YYYY-MM-DD.jsonl`` per day, kept 14 days.
    """
    days = []
    for path in logs_dir.glob("lifecycle-????-??-??.jsonl"):
        try:
            days.append(date.fromisoformat(path.stem.removeprefix("lifecycle-")))
        except ValueError:
            continue
    return min(days, default=None)


def _state_space_check(paths: AppPaths) -> DoctorCheck | None:
    """Warn when the state folder has less free space than the index.

    A rebuild of the index writes a second copy beside the first.
    """
    index = paths.index_file
    if not index.exists():
        index = former_paths(paths).index_file
    try:
        size = index.stat().st_size
        free = shutil.disk_usage(_nearest(paths.local_state)).free
    except OSError:
        return None
    if free >= size:
        return None
    text = message(
        "doctor.state_dir_space",
        path=paths.local_state,
        free=_megabytes(free),
        size=_megabytes(size),
    )
    return DoctorCheck("warning", text, message("fix.state_dir_space"))


def _age(age: timedelta) -> str:
    """Return an age in hours under two days, else in days."""
    hours = max(0, int(age.total_seconds() // 3600))
    if hours < 48:
        return message("doctor.age_hours", hours=hours)
    return message("doctor.age_days", days=hours // 24)


def _megabytes(size: int) -> str:
    return f"{-(-size // 1_000_000)} MB"


def _nearest(path: Path) -> Path:
    """Return ``path`` or the nearest of its parents that exists."""
    while not path.exists() and path.parent != path:
        path = path.parent
    return path


def _writable(directory: Path) -> bool:
    """Whether this account can create ``directory`` or write into it."""
    existing = _nearest(directory)
    return existing.is_dir() and os.access(existing, os.W_OK | os.X_OK)


def _language_check(shared: SharedSettings, lang: Lang | None) -> DoctorCheck:
    given = shared.value("lang")
    if lang is not None:
        origin = message("doctor.setting_option", option="--lang")
    elif given is None:
        origin = message("doctor.setting_default")
    else:
        origin = message("doctor.setting_file", name=given.name)
    text = message("doctor.language", language=lang or shared.language, origin=origin)
    return DoctorCheck("ok", text)


def _gui_check(shared: SharedSettings) -> DoctorCheck:
    gui = shared.gui
    if gui is None or not gui.addresses:
        origin = message("doctor.setting_default")
        return DoctorCheck("ok", message("doctor.gui_none", origin=origin))
    listed = ", ".join(f"{name} {address}" for name, address in gui.addresses.items())
    origin = message("doctor.setting_file", name=gui.name)
    return DoctorCheck("ok", message("doctor.gui", guis=listed, origin=origin))


def _data_dir_check(data_dir: Path, origin: str) -> DoctorCheck:
    if _writable(data_dir):
        text = message("doctor.data_dir_ok", path=data_dir, origin=origin)
        return DoctorCheck("ok", text)
    text = message("doctor.data_dir_unwritable", path=data_dir)
    return DoctorCheck("error", text, message("fix.data_dir"))


def _privacy_check(folder: Path, *, state: bool = False) -> DoctorCheck | None:
    """Warn when other accounts of the computer may enter a local folder (POSIX).

    The data folder (``state`` false) or the state folder.
    """
    if os.name != "posix":
        return None
    try:
        mode = stat.S_IMODE(folder.stat().st_mode)
    except OSError:
        return None
    if not mode & 0o077:
        return None
    if state:
        text = message("doctor.state_dir_open", path=folder, mode=f"{mode:04o}")
    else:
        text = message("doctor.data_dir_open", path=folder, mode=f"{mode:04o}")
    return DoctorCheck("warning", text, message("fix.data_dir_open", path=folder))


def team_checks(team: TeamSettings) -> list[DoctorCheck]:
    """Describe team mode: its address, TLS files and trusted proxies (ADR-046).

    Parameters
    ----------
    team : TeamSettings
        The table ``[team]`` of the settings.

    Returns
    -------
    list[DoctorCheck]
        Nothing in local mode. In team mode the address people open; the
        TLS files of the server loaded as a pair (an error when they cannot
        be, a warning when other accounts may read the key); an error when
        there is neither TLS in the server nor a trusted proxy; the trusted
        proxies.
    """
    if not team.enabled:
        return []
    checks = [DoctorCheck("ok", message("doctor.team_origin", origin=team.origin))]
    if team.tls_cert is not None and team.tls_key is not None:
        checks.extend(_tls_checks(team.tls_cert, team.tls_key))
    elif not team.trusted_proxies:
        text = message("serve.tls_required")
        checks.append(DoctorCheck("error", text, message("serve.hint_tls_required")))
    if team.trusted_proxies:
        proxies = ", ".join(team.trusted_proxies)
        checks.append(
            DoctorCheck("ok", message("doctor.team_proxies", proxies=proxies))
        )
    return checks


def team_admin_check(team: TeamSettings, state_file: Path) -> DoctorCheck | None:
    """Describe who can administer a team: an administrator who can sign in.

    Parameters
    ----------
    team : TeamSettings
        The table ``[team]`` of the settings.
    state_file : Path
        The state database, read without being created or changed.

    Returns
    -------
    DoctorCheck or None
        Nothing in local mode. In team mode the administrators who can sign
        in, or the error ``archiwista serve`` refuses to start with
        (``team_no_admin``); a warning when the database waits for the
        upgrade of its schema, an error when it cannot be read.
    """
    if not team.enabled:
        return None
    try:
        users = read_users(state_file)
    except (StateError, sqlite3.Error) as error:
        text = message("doctor.state_unreadable", path=state_file)
        return DoctorCheck("error", with_detail(text, str(error)))
    if users is None:
        return DoctorCheck("warning", message("doctor.state_outdated", path=state_file))
    admins = sign_in_administrators(users, proxy=team.proxy_user_header is not None)
    if not admins:
        text = message("serve.team_no_admin")
        return DoctorCheck("error", text, message("serve.hint_team_no_admin"))
    return DoctorCheck("ok", message("doctor.team_admins", ids=", ".join(admins)))


def _notice_check(path: Path) -> DoctorCheck:
    """Describe the file of the demo's notice, without which the demo does not start."""
    try:
        read_notice(path)
    except DemoNoticeError as error:
        return DoctorCheck("error", error.message, error.hint)
    return DoctorCheck("ok", message("demo.doctor_notice", path=path))


def _from_systemd(path: Path) -> bool:
    """Whether a file is a credential systemd gives the unit (``LoadCredential=``).

    One below the directory ``CREDENTIALS_DIRECTORY`` names, links resolved on both
    sides. systemd may give it mode 0440 with an ACL for the unit's user, in a
    directory only that user enters, so its mode says nothing of who reads it.
    """
    directory = os.environ.get("CREDENTIALS_DIRECTORY", "")
    if not os.path.isabs(directory):
        return False
    return path.resolve().is_relative_to(Path(directory).resolve())


def _tls_checks(cert: Path, key: Path) -> list[DoctorCheck]:
    problem = tls_problem(cert, key)
    if problem is not None:
        text = with_detail(message("serve.tls_unusable", cert=cert, key=key), problem)
        return [DoctorCheck("error", text, message("serve.hint_tls_unusable"))]
    checks = [DoctorCheck("ok", message("doctor.team_tls", cert=cert, key=key))]
    if os.name == "posix":
        mode = stat.S_IMODE(key.stat().st_mode)
        if mode & 0o077 and not _from_systemd(key):
            text = message("doctor.team_key_open", path=key, mode=f"{mode:04o}")
            fix = message("fix.team_key_open", path=key)
            checks.append(DoctorCheck("warning", text, fix))
    return checks


def _port_check(port: int, port_available: Callable[[int], bool]) -> DoctorCheck:
    if port_available(port):
        return DoctorCheck("ok", message("doctor.port_ok", port=port))
    text = message("doctor.port_busy", port=port)
    return DoctorCheck("warning", text, message("fix.port"))


def format_report(report: DoctorReport) -> str:
    """Render a report as text lines."""
    lines: list[str] = [message("doctor.title")]
    for check in report.checks:
        lines.append(f"[{message(f'doctor.level_{check.level}')}] {check.message}")
        if check.fix:
            lines.append("    " + message("doctor.fix", fix=check.fix))
    lines.append(
        message("doctor.summary", errors=report.errors, warnings=report.warnings)
    )
    return "\n".join(lines) + "\n"


def doctor_main(
    paths: AppPaths,
    registry: PluginRegistry,
    out: TextIO,
    *,
    shared: SharedSettings | None = None,
    lang: Lang | None = None,
    as_json: bool = False,
) -> int:
    """Print the diagnostics and return the process exit status.

    A failed check is an outcome, not an error (ERR §1): the report is the
    result and no error document follows it.

    Returns
    -------
    int
        ``0`` without errors, ``10`` (``partial``) when some checks failed and
        others passed, ``11`` (``failed``) when every check failed.
    """
    report = run_doctor(paths, registry, shared=shared, lang=lang)
    if as_json:
        document = {
            "checks": [asdict(check) for check in report.checks],
            "errors": report.errors,
            "warnings": report.warnings,
        }
        out.write(json.dumps(document, ensure_ascii=False) + "\n")
    else:
        out.write(format_report(report))
    if not report.errors:
        return OUTCOMES["ok"]
    everything_failed = report.errors == len(report.checks)
    return OUTCOMES["failed" if everything_failed else "partial"]

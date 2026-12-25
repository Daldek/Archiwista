"""The project file on the disk: reading it, and changing it under its lock.

Archiwista writes a project's directory only on a person's command
(A-ADR-049 decisions 3 and 4, SPEC 10.1): the project file, the area files
in ``areas/`` and the exports in ``exports/`` (``exports``, each written in
a hidden directory and swapped in), or ``obszary/`` and ``eksport/`` in a
project in 0.5.0's names (its layout, ``archiwista.project_layout``,
A-ADR-062). A share gives no reliable byte-range
locks (SPEC 4.6), so every change of the project file takes the lock
``.archiwista-project.lock``, a directory made with ``os.mkdir`` beside the
file (atomic on a local disk and on SMB), with its owner (``<host>_<pid>``
and the time) written inside for the person who finds it. A lock held by
another writer is waited for (``LOCK_WAIT_S``), then the change is refused
(``ProjectLockedError``); Archiwista removes only its own lock, never
another's. Under the lock ``change_project_file`` reads the file again,
applies one change to its JSON object (members it does not know stay),
validates the result, writes it beside the file under a name of its own,
``fsync``s it, replaces the file with ``os.replace`` and ``fsync``s the
directory where the platform allows: a failed write leaves the file whole.
The area files are written the same way, without the lock: a file of
another area has another name, and one of the same name and content is kept.
One write is not a person's command: ``give_project_id`` writes the member ``id``
into a file that has none when the project is loaded, once, and keeps the file as
it was beside it (``ID_COPY_NAME``, A-ADR-071).
``remove_project_files`` removes, under the lock, only what Archiwista wrote
in a project's directory (the file, the area files and the exports, under
both names) and the directory itself when nothing else is left in it.

What Archiwista writes in a project's directory gets the permissions of the
folder it is written in (A-ADR-058), not the ``umask 077`` of its local data:
a file the read and write bits of its folder (``0640`` in a ``0750`` folder),
a directory all of them, so whoever may read the folder (another account of
its group: Hydrograf's bootstrap) reads the project. ``folder_permissions``
and ``give_permissions`` do it, ``make_project_directories`` for a new
project's directories.

``archiwista.areas`` imports the index, which reads project files, so it is
imported where an area file is read.
"""

import errno
import hashlib
import json
import logging
import os
import re
import secrets
import shutil
import stat
import sys
import time
from collections.abc import Callable, Iterator, Mapping
from contextlib import contextmanager, suppress
from datetime import UTC, datetime
from pathlib import Path
from typing import TYPE_CHECKING, Any, Literal

from archiwista.errors import (
    PathOutsideRootError,
    ProjectAreaError,
    ProjectFileError,
    ProjectFileWriteError,
    ProjectLockedError,
)
from archiwista.messages import message, with_detail
from archiwista.project_layout import (
    AREA_FOLDERS,
    ENGLISH,
    POLISH,
    Layout,
    folder_names,
)
from archiwista.projects.document import (
    LOCK_NAME,
    MAX_PROJECT_FILE_BYTES,
    PROJECT_FILE,
    AreaRef,
    ProjectDocument,
    document_json,
    format_time,
    invalid_file,
    new_project_id,
    parse_document,
)
from archiwista.sandbox import owner_alive, process_owner
from archiwista.sources.types import GeoJSONGeometry

if TYPE_CHECKING:
    from archiwista.index.types import AreaRecord

# How long a change waits for a lock another writer holds, and how often it
# looks again.
LOCK_WAIT_S = 5.0
# A scan reads many projects: it waits less for the lock of one that has no id
# yet, which the next scan gives it.
ID_LOCK_WAIT_S = 1.0
LOCK_POLL_S = 0.1
# The file inside a lock naming who holds it.
LOCK_OWNER = "owner"
# The project file as it was before it got its ``id``, kept beside it.
ID_COPY_NAME = ".archiwista-project.before-id.json"
# An area file Archiwista writes: ``<area id>.geojson``, the id 16 hexadecimal
# digits (``archiwista.areas.AREA_ID_CHARS``; that module imports the index).
_AREA_FILE = re.compile(r"[0-9a-f]{16}\.geojson")
# How a ``plan`` group's call names its area's file (``copy_area_geojson``):
# below the area folder of either layout, as the project file records it.
_AREA_FILE_REF = re.compile(
    rf"(?:{'|'.join(map(re.escape, AREA_FOLDERS))})/[0-9a-f]{{16}}\.geojson"
)
# What a file system refusing ``chmod`` answers (a CIFS mount, ACLs, an entry
# of another account): the entry keeps the mode the file system gave.
_CHMOD_REFUSED = frozenset(
    {errno.EPERM, errno.EACCES, errno.EINVAL, errno.ENOTSUP, errno.EOPNOTSUPP}
)

type ProjectChange = Callable[[dict[str, Any]], None]
type AreaState = Literal["missing", "changed", "invalid"]

logger = logging.getLogger(__name__)


def read_project_json(directory: Path) -> dict[str, Any]:
    """Return the JSON object of a project file, before its rules are checked.

    Parameters
    ----------
    directory : Path
        The project directory.

    Raises
    ------
    ProjectFileError
        ``invalid_project_file`` with the rule ``unreadable`` (no file, no
        permission), ``too_large`` (over ``MAX_PROJECT_FILE_BYTES``),
        ``invalid_json`` (no UTF-8 JSON) or ``object`` (no JSON object).
    """
    return _json_object(_read_content(directory))


def _read_content(directory: Path) -> bytes:
    """Return the bytes of a project file, one over the limit at most."""
    try:
        with open(directory / PROJECT_FILE, "rb") as file:
            return file.read(MAX_PROJECT_FILE_BYTES + 1)
    except OSError as error:
        raise invalid_file("", "unreadable", error.strerror or str(error)) from None


def _json_object(content: bytes) -> dict[str, Any]:
    """Return the JSON object of a project file's bytes."""
    if len(content) > MAX_PROJECT_FILE_BYTES:
        raise invalid_file("", "too_large")
    try:
        data = json.loads(content.decode("utf-8"), parse_constant=_no_constant)
    except (UnicodeDecodeError, ValueError, RecursionError) as error:
        raise invalid_file("", "invalid_json", str(error)) from None
    if not isinstance(data, dict):
        raise invalid_file("", "object")
    return data


def read_project_file(directory: Path) -> ProjectDocument:
    """Read a project file by the rules of ``archiwista-project/1``.

    Parameters
    ----------
    directory : Path
        The project directory.

    Raises
    ------
    ProjectFileError
        ``invalid_project_file`` (``read_project_json``, ``parse_document``)
        or ``unsupported_project_schema``.
    """
    return parse_document(read_project_json(directory))


@contextmanager
def project_lock(directory: Path, *, wait_s: float = LOCK_WAIT_S) -> Iterator[Path]:
    """Hold the lock of a project's file while the block runs.

    Parameters
    ----------
    directory : Path
        The project directory, which holds the lock.
    wait_s : float, optional
        How long a lock held by another writer is waited for.

    Yields
    ------
    Path
        The lock, removed when the block ends.

    Raises
    ------
    ProjectLockedError
        Another writer held the lock past ``wait_s``: the lock, its owner and
        whether that owner is a process of this computer that has ended.
    ProjectFileWriteError
        The lock could not be made (a read-only share, no space).
    """
    lock = directory / LOCK_NAME
    deadline = time.monotonic() + wait_s
    while True:
        try:
            os.mkdir(lock)
            break
        except FileExistsError:
            if time.monotonic() >= deadline:
                raise _locked(lock) from None
            time.sleep(LOCK_POLL_S)
        except OSError as error:
            raise _write_failed(directory / PROJECT_FILE, error) from error
    try:
        try:
            owner = f"{process_owner()} {format_time(datetime.now(UTC))}\n"
            (lock / LOCK_OWNER).write_text(owner, encoding="utf-8")
        except OSError as error:
            raise _write_failed(directory / PROJECT_FILE, error) from error
        yield lock
    finally:
        _release(lock)


def change_project_file(
    directory: Path,
    change: ProjectChange | None = None,
    *,
    create: ProjectDocument | None = None,
    wait_s: float = LOCK_WAIT_S,
) -> ProjectDocument:
    """Apply one change to a project file under its lock; return the result.

    Parameters
    ----------
    directory : Path
        The project directory; it must exist.
    change : callable or None, optional
        Changes the file's JSON object in place; members it does not touch,
        unknown ones too, stay as they were.
    create : ProjectDocument or None, optional
        Write a new file holding this project (then ``change``, if given).
    wait_s : float, optional
        How long a lock held by another writer is waited for.

    Returns
    -------
    ProjectDocument
        The project as the file now holds it.

    Raises
    ------
    ProjectFileError
        The file is invalid (``invalid_project_file``) or of a newer format
        (``unsupported_project_schema``): Archiwista never writes over a file
        it cannot read; the result breaks a rule; or ``create`` is given and
        a project file exists (``project_exists``).
    ProjectLockedError
        Another writer held the lock past ``wait_s``.
    ProjectFileWriteError
        The lock or the file could not be written; the file stays as it was.
    """
    with project_lock(directory, wait_s=wait_s):
        return _apply_change(directory, change, create)


def change_locked_project_file(
    directory: Path, change: ProjectChange
) -> ProjectDocument:
    """Apply one change to a project file whose lock the caller holds.

    As ``change_project_file``, inside ``project_lock`` of the caller (a
    migration moves the folders and writes the file under one lock).

    Raises
    ------
    ProjectFileError, ProjectFileWriteError
        As ``change_project_file``.
    """
    return _apply_change(directory, change, None)


def _apply_change(
    directory: Path, change: ProjectChange | None, create: ProjectDocument | None
) -> ProjectDocument:
    """Read (or create), change, check and write the file; the lock is held."""
    path = directory / PROJECT_FILE
    if create is not None:
        if os.path.lexists(path):
            raise ProjectFileError(
                message("project.exists", path=directory), reason="project_exists"
            )
        data = document_json(create)
    else:
        data = read_project_json(directory)
        parse_document(data)
    if change is not None:
        change(data)
    document = parse_document(data)
    _write_atomic(path, _file_content(data))
    return document


def _file_content(data: dict[str, Any]) -> bytes:
    """Return a project file's bytes, refused over the limit."""
    content = (json.dumps(data, ensure_ascii=False, indent=2) + "\n").encode()
    if len(content) > MAX_PROJECT_FILE_BYTES:
        raise invalid_file("", "too_large")
    return content


def give_project_id(
    directory: Path, *, wait_s: float = ID_LOCK_WAIT_S
) -> tuple[ProjectDocument, os.stat_result]:
    """Write a stable ``id`` into a project file that has none (A-ADR-071).

    Under the project's lock the file is read again, so of several processes that
    load one project at once a single one writes and the others return the ``id``
    it wrote. The file as it was is kept first (``ID_COPY_NAME``; a copy kept
    before stays). Then the file is written whole or not at all, every other
    member as it was, with its earlier modification time: the project itself did
    not change. Without ``id`` again, or with the copy put back, the file is what
    it was.

    Parameters
    ----------
    directory : Path
        The project directory.
    wait_s : float, optional
        How long a lock held by another writer is waited for.

    Returns
    -------
    tuple of ProjectDocument and os.stat_result
        The project as the file now holds it and the file's stamp, taken while
        the lock is held.

    Raises
    ------
    ProjectFileError
        The file is invalid, of a newer format, or a symbolic link
        (``unreadable``): a link's target may belong to several projects.
    ProjectLockedError
        Another writer held the lock past ``wait_s``.
    ProjectFileWriteError
        The lock, the copy or the file could not be written (a directory that is
        read only); the file stays as it was.
    """
    path = directory / PROJECT_FILE
    with project_lock(directory, wait_s=wait_s):
        try:
            status = os.lstat(path)
        except OSError as error:
            raise invalid_file("", "unreadable", error.strerror or str(error)) from None
        if stat.S_ISLNK(status.st_mode):
            raise invalid_file("", "unreadable", "symbolic link")
        content = _read_content(directory)
        data = _json_object(content)
        document = parse_document(data)
        if document.id is not None:
            return document, status
        data = {
            "schema": data["schema"],
            "id": new_project_id(),
            **{name: value for name, value in data.items() if name != "id"},
        }
        document = parse_document(data)
        written = _file_content(data)
        copy = directory / ID_COPY_NAME
        if not os.path.lexists(copy):
            _write_atomic(copy, content)
        _write_atomic(path, written)
        with suppress(OSError):  # a file system that keeps no times
            os.utime(path, ns=(status.st_atime_ns, status.st_mtime_ns))
        return document, os.stat(path)


def remove_project_files(
    directory: Path, *, wait_s: float = LOCK_WAIT_S
) -> tuple[str, ...]:
    """Remove what Archiwista wrote in a project's directory; return what stays.

    Under the lock, the file is read first: Archiwista removes no file it
    cannot read, as it writes over none. Then the exports go whole
    (``exports/`` and ``eksport/``), the area files (``<area id>.geojson``)
    of ``areas/`` and ``obszary/`` go and each folder with them when nothing
    else is in it, and the project file goes last, after the copy kept when it
    got its ``id``. Any other entry stays: the
    own data (``data/`` or ``dane/`` with its snapshots) and any file a person
    put there. A symbolic link of one of those names is left as it is. After
    the lock is released, the directory itself is removed when it is empty.

    Parameters
    ----------
    directory : Path
        The project directory.
    wait_s : float, optional
        How long a lock held by another writer is waited for.

    Returns
    -------
    tuple of str
        The names of the entries left in the directory, sorted; empty when
        the directory was removed.

    Raises
    ------
    ProjectFileError
        The file is invalid (``invalid_project_file``) or of a newer format
        (``unsupported_project_schema``); nothing is removed.
    ProjectLockedError
        Another writer held the lock past ``wait_s``.
    ProjectFileWriteError
        The lock could not be made or an entry could not be removed; the
        project file stays while anything before it failed.
    """
    with project_lock(directory, wait_s=wait_s):
        read_project_file(directory)
        for names in (ENGLISH, POLISH):
            exports = directory / names.exports
            if exports.is_dir() and not exports.is_symlink():
                try:
                    shutil.rmtree(exports)
                except OSError as error:
                    raise _removal_failed(exports, error) from error
            _remove_area_files(directory / names.areas)
        path = directory / PROJECT_FILE
        try:
            (directory / ID_COPY_NAME).unlink(missing_ok=True)
            path.unlink()
        except OSError as error:
            raise _removal_failed(path, error) from error
    try:
        kept = tuple(sorted(entry.name for entry in os.scandir(directory)))
    except OSError as error:
        raise _removal_failed(directory, error) from error
    if not kept:
        try:
            directory.rmdir()
        except OSError as error:
            # Another process may have put a file there just now: it stays.
            logger.warning("cannot remove the project dir %s: %s", directory, error)
    return kept


def _remove_area_files(areas: Path) -> None:
    """Remove the area files Archiwista wrote, and the folder when it is empty."""
    if not areas.is_dir() or areas.is_symlink():
        return
    try:
        with os.scandir(areas) as entries:
            written = [
                Path(entry.path)
                for entry in entries
                if _AREA_FILE.fullmatch(entry.name)
                and entry.is_file(follow_symlinks=False)
            ]
        for path in written:
            path.unlink()
        if not any(areas.iterdir()):
            areas.rmdir()
    except OSError as error:
        raise _removal_failed(areas, error) from error


def area_file_bytes(area: "AreaRecord") -> bytes:
    """Return the GeoJSON file of an area as a project keeps it (RFC 7946).

    A ``FeatureCollection`` of one feature: the area's geometry in WGS84 with
    the properties ``name``, ``source``, ``area_km2`` and ``countries``.
    """
    collection = {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "properties": {
                    "name": area.name,
                    "source": area.source,
                    "area_km2": area.area_km2,
                    "countries": list(area.countries),
                },
                "geometry": area.geometry,
            }
        ],
    }
    return (json.dumps(collection, ensure_ascii=False) + "\n").encode()


def write_area_file(directory: Path, area: "AreaRecord", layout: Layout) -> AreaRef:
    """Write an area into the project's area folder as ``<area id>.geojson``.

    The folder is ``areas/``, ``obszary/`` in a project in 0.5.0's names
    (A-ADR-062). The file is written under a name of its own and moved into
    place; one of the same name and content is kept as it is. No other file
    is touched.

    Parameters
    ----------
    directory : Path
        The project directory.
    area : AreaRecord
        An area of the index.
    layout : {"en", "pl"}
        The project's layout (its file's member ``layout``).

    Returns
    -------
    AreaRef
        Its path relative to the project directory and the SHA-256 of its
        bytes, for the project file.

    Raises
    ------
    PathOutsideRootError
        The area folder leads out of the project directory (a symbolic link).
    ProjectFileWriteError
        The file could not be written.
    """
    content = area_file_bytes(area)
    path = f"{folder_names(layout).areas}/{area.id}.geojson"
    ref = AreaRef(path=path, sha256=hashlib.sha256(content).hexdigest())
    _write_area(directory, directory / path, content)
    return ref


def copy_area_geojson(directory: Path, source: Path, layout: Layout) -> str:
    """Put an area's GeoJSON into the project's area folder; return its path.

    The calls of a ``plan`` group name the file (A-ADR-035 erratum 2), so they
    hold with the project wherever it lies: ``areas/<area id>.geojson``
    (``obszary/`` in a project in 0.5.0's names), relative to the project
    directory, the name and format of the project's area file
    (``write_area_file``). The id is a digest of the geometry, so a file of
    that name already there (the project's area) holds the same polygon and
    is kept as it is: its bytes are what the project file records. Otherwise
    the source is written as ``write_area_file`` writes (a name of its own,
    then moved into place); no other file is touched.

    Parameters
    ----------
    directory : Path
        The project directory.
    source : Path
        The area's GeoJSON (``areas.write_area_geojson``).
    layout : {"en", "pl"}
        The project's layout (its file's member ``layout``): the folder
        written.

    Raises
    ------
    PathOutsideRootError
        The area folder leads out of the project directory (a symbolic link).
    ProjectFileWriteError
        The GeoJSON could not be read or its copy written.
    """
    folder = folder_names(layout).areas
    target = directory / folder / source.name
    try:
        content = source.read_bytes()
    except OSError as error:
        raise _write_failed(target, error) from error
    _write_area(directory, target, content, keep_any=True)
    return f"{folder}/{source.name}"


def _write_area(
    directory: Path, target: Path, content: bytes, *, keep_any: bool = False
) -> None:
    """Write an area file in the area folder; one of the same content is kept.

    ``keep_any`` keeps any regular file of that name (no link) already there.
    """
    try:
        target.parent.mkdir(exist_ok=True)
        inside = target.parent.resolve().is_relative_to(directory.resolve())
    except OSError as error:
        raise _write_failed(target, error) from error
    if not inside:
        raise PathOutsideRootError(message("ref.path_outside_root", path=target.parent))
    try:
        give_permissions(target.parent, folder_permissions(directory), directory=True)
    except OSError as error:
        raise _write_failed(target, error) from error
    with suppress(OSError):
        if keep_any and target.is_file() and not target.is_symlink():
            return
        if target.is_file() and target.read_bytes() == content:
            return
    _write_atomic(target, content)


def project_area_options(
    options: Mapping[str, object], directory: Path
) -> dict[str, object]:
    """Return a ``plan`` group's call options, its area files in ``directory``.

    An option naming ``areas/<area id>.geojson`` or ``obszary/<area
    id>.geojson`` (``copy_area_geojson``), as the project file records it,
    names that file of the project directory by its absolute path, as the
    producer reads it (under either folder name, ``area_file``); the other
    options stay as they are.

    Raises
    ------
    PathOutsideRootError
        The area folder or the file leads out of the project directory (a
        symbolic link).
    """
    resolved: dict[str, object] = {}
    for name, value in options.items():
        if isinstance(value, str) and _AREA_FILE_REF.fullmatch(value):
            path = area_file(directory, value)
            if not path.resolve().is_relative_to(directory.resolve()):
                raise PathOutsideRootError(message("ref.path_outside_root", path=path))
            resolved[name] = str(path)
        else:
            resolved[name] = value
    return resolved


def area_file(directory: Path, recorded: str) -> Path:
    """Return the area file a project file records, under either folder name.

    The recorded path when it exists, else the same file under the other
    name of the area folder (``areas/``, ``obszary/``) when that exists: a
    migration stopped between moving the folder and writing the manifest
    (A-ADR-062); else the recorded path, which is then missing.
    """
    path = directory / recorded
    folder, _, name = recorded.partition("/")
    if os.path.lexists(path) or folder not in AREA_FOLDERS:
        return path
    for other in AREA_FOLDERS:
        candidate = directory / other / name
        if other != folder and os.path.lexists(candidate):
            return candidate
    return path


def read_project_area(directory: Path, ref: AreaRef) -> GeoJSONGeometry:
    """Return the geometry of a project's area file, as the project records it.

    The file is the recorded one, under either name of the area folder
    (``area_file``). It is read as JSON only (no GDAL), at most
    ``areas.AREA_BODY_LIMIT_BYTES``, and must hold the bytes of
    ``ref.sha256``. Its polygon is checked by ``areas.area_from_geometry``.

    Parameters
    ----------
    directory : Path
        The project directory.
    ref : AreaRef
        The project file's ``area``.

    Raises
    ------
    ProjectAreaError
        State ``missing`` (no file), ``changed`` (other bytes) or
        ``invalid`` (unreadable, a link out of the project directory, over
        the limit, no ``FeatureCollection`` of one polygon feature).
    """
    from archiwista.areas import AREA_BODY_LIMIT_BYTES

    path = area_file(directory, ref.path)
    try:
        real = path.resolve(strict=True)
        if not real.is_relative_to(directory.resolve(strict=True)):
            raise _area_error(path, "invalid")
        with open(real, "rb") as file:
            content = file.read(AREA_BODY_LIMIT_BYTES + 1)
    except (FileNotFoundError, NotADirectoryError):
        raise _area_error(path, "missing") from None
    except OSError:
        raise _area_error(path, "invalid") from None
    if len(content) > AREA_BODY_LIMIT_BYTES:
        raise _area_error(path, "invalid")
    if hashlib.sha256(content).hexdigest() != ref.sha256:
        raise _area_error(path, "changed")
    try:
        data = json.loads(content.decode("utf-8"), parse_constant=_no_constant)
    except (UnicodeDecodeError, ValueError, RecursionError):
        raise _area_error(path, "invalid") from None
    features = data.get("features") if isinstance(data, dict) else None
    if (
        not isinstance(data, dict)
        or data.get("type") != "FeatureCollection"
        or not isinstance(features, list)
        or len(features) != 1
        or not isinstance(features[0], dict)
    ):
        raise _area_error(path, "invalid")
    geometry = features[0].get("geometry")
    if not isinstance(geometry, dict) or geometry.get("type") not in (
        "Polygon",
        "MultiPolygon",
    ):
        raise _area_error(path, "invalid")
    return geometry


def _no_constant(name: str) -> None:
    """Refuse ``NaN`` and the infinities, which JSON does not have."""
    raise ValueError(f"{name} is not JSON")


def _area_error(path: Path, state: AreaState) -> ProjectAreaError:
    return ProjectAreaError(message(f"project.area_{state}", path=path), state=state)


def _locked(lock: Path) -> ProjectLockedError:
    """Return the refusal of a change while another writer holds ``lock``."""
    owner = _lock_owner(lock)
    ended = owner is not None and not owner_alive(owner)
    if owner is None:
        text = message(
            "project.file_locked",
            owner=message("project.lock_owner_unknown"),
            lock=lock,
        )
    elif ended:
        text = message("project.file_locked_ended", owner=owner, lock=lock)
    else:
        text = message("project.file_locked", owner=owner, lock=lock)
    return ProjectLockedError(
        text,
        lock=str(lock),
        hint=message("fix.project_locked", lock=lock),
        owner=owner,
        owner_ended=ended,
    )


def _lock_owner(lock: Path) -> str | None:
    """Return the owner a lock names, ``None`` when it names none (yet)."""
    try:
        words = (lock / LOCK_OWNER).read_text(encoding="utf-8").split()
    except (OSError, UnicodeDecodeError):
        return None
    return words[0] if words else None


def _release(lock: Path) -> None:
    """Remove a lock this process made; one it cannot remove is left and logged."""
    with suppress(FileNotFoundError):
        (lock / LOCK_OWNER).unlink()
    try:
        os.rmdir(lock)
    except OSError as error:
        logger.warning("cannot remove the project lock %s: %s", lock, error)


def _write_atomic(path: Path, content: bytes) -> None:
    """Write ``content`` beside ``path`` under a name of its own, then move it.

    Raises
    ------
    ProjectFileWriteError
        Writing or moving failed; ``path`` is as it was and the temporary
        file is gone.
    """
    temp = path.with_name(f".{path.name}.{process_owner()}_{secrets.token_hex(4)}.tmp")
    try:
        descriptor = os.open(temp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o666)
        with os.fdopen(descriptor, "wb") as file:
            file.write(content)
            file.flush()
            os.fsync(file.fileno())
        give_permissions(temp, folder_permissions(path.parent))
        os.replace(temp, path)
    except OSError as error:
        with suppress(OSError):
            temp.unlink()
        raise _write_failed(path, error) from error
    _fsync_directory(path.parent)


def folder_permissions(directory: Path) -> int | None:
    """Return the permission bits of a folder a project's entries take from it.

    ``None`` on Windows, where the bits are no access rule.

    Raises
    ------
    OSError
        The folder cannot be read.
    """
    if sys.platform == "win32":  # pragma: no cover - no POSIX permissions
        return None
    return stat.S_IMODE(os.stat(directory).st_mode) & 0o777


def give_permissions(
    path: Path, permissions: int | None, *, directory: bool = False
) -> None:
    """Give an entry of a project the permissions of its folder (A-ADR-058).

    A file gets the folder's read and write bits (``0640`` from ``0750``), a
    directory all of them; its other bits (the set-group-ID of a directory,
    whose group the system already gave) stay. A file system that refuses
    ``chmod`` (a CIFS mount, ACLs) keeps the mode it gives.

    Parameters
    ----------
    path : Path
        A file or directory Archiwista has just written or made.
    permissions : int or None
        ``folder_permissions`` of its folder; ``None`` changes nothing.
    directory : bool, optional
        ``path`` is a directory.
    """
    if permissions is None:
        return
    wanted = permissions if directory else permissions & 0o666
    try:
        mode = stat.S_IMODE(os.stat(path).st_mode)
        if mode & 0o777 != wanted:
            os.chmod(path, (mode & ~0o777) | wanted)
    except OSError as error:
        if error.errno not in _CHMOD_REFUSED:
            raise
        logger.debug("cannot give %s the mode %04o: %s", path, wanted, error)


def make_project_directories(base: Path, directory: Path) -> None:
    """Make the missing directories from a project folder down to a project.

    Each one made gets the permissions of the one it is made in; an existing
    one is left as it is.

    Parameters
    ----------
    base : Path
        The configured project folder, which exists.
    directory : Path
        The project directory, ``base`` or below it.

    Raises
    ------
    OSError
        A directory cannot be made, or a file stands in its place.
    """
    current = base
    for part in directory.relative_to(base).parts:
        parent, current = current, current / part
        try:
            current.mkdir()
        except FileExistsError:
            if current.is_dir():
                continue
            raise
        give_permissions(current, folder_permissions(parent), directory=True)


def _fsync_directory(directory: Path) -> None:
    """Flush a directory's entries to the disk where the platform allows it."""
    if sys.platform == "win32":  # pragma: no cover - directories cannot be opened
        return
    try:
        descriptor = os.open(directory, os.O_RDONLY)
    except OSError:
        return
    try:
        with suppress(OSError):  # a share that cannot flush a directory
            os.fsync(descriptor)
    finally:
        os.close(descriptor)


def _write_failed(path: Path, error: OSError) -> ProjectFileWriteError:
    return ProjectFileWriteError(
        with_detail(
            message("project.file_write_failed", path=path),
            error.strerror or str(error),
        ),
        hint=message("fix.project_file_write_failed", path=path.parent),
    )


def _removal_failed(path: Path, error: OSError) -> ProjectFileWriteError:
    return ProjectFileWriteError(
        with_detail(
            message("project.remove_failed", path=path),
            error.strerror or str(error),
        ),
        hint=message("fix.project_file_write_failed", path=path.parent),
    )

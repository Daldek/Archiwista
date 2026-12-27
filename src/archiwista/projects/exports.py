"""A project's exports: ``exports/<name>/``, a flat copy of its pinned data.

An export (A-ADR-049 decision 13 and its erratum 1, SPEC 8.4) hands a set of
input data over to another tool (QGIS, a model): one folder per category
(``NMT``, ``BDOT``, ``ORTO``…, named by the producer's adapter) holding each
exported version's file under its original name, copied (never linked: a
recipient may write to a GeoPackage, which must not change the store), with
the companion files the store holds beside it (``.prj``, ``.tfw``,
``.aux.xml``, the parts of a Shapefile; never a ``*.meta.json`` sidecar), and
``README.txt`` (Polish) describing every file and listing each data source's
attribution once, with the lines the providers' terms require also in
``ATTRIBUTION.txt`` at the export's root (Nogat DEV-20.5, A-ADR-055). A
version stored as a ZIP that holds exactly one raster
(``archiwista.formats.raster_member``: GUGiK's NMT of 2020, one XYZ grid per
sheet) is unpacked: its raster under the member's own name, its bytes
unchanged, and ``README.txt`` names the archive with both checksums; any
other ZIP is copied as it is. An XYZ file is described with the coordinate
system to set in QGIS, as it holds none. Two files of one name in one folder
(the same sheet of two years) both get their version's label before the
extension. With ``zip`` the folder's content is also ``exports/<name>.zip``.
A project in 0.5.0's names keeps its exports in ``eksport/``; both folders
are read, and a new export goes into the project's own (A-ADR-062).

An export is written in a hidden sibling directory and then swapped with
the one of the same name, so a failed export leaves the old one whole; the
zip of an export written without ``zip`` is removed, it would describe other
data. The export folder, the export and its zip get the permissions of the
project directory (A-ADR-058), so whoever reads the project reads its
exports. ``list_exports`` tells which exports are older than the project file.
"""

import hashlib
import os
import re
import secrets
import shutil
import stat
import zipfile
from collections.abc import Callable, Iterable, Sequence
from contextlib import suppress
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path, PurePosixPath

from archiwista.attribution import Attribution, merge
from archiwista.errors import PathOutsideRootError
from archiwista.formats import file_format, raster_member
from archiwista.messages import message
from archiwista.project_layout import Layout, folder_names, other_layout
from archiwista.projects.files import (
    _write_failed,
    folder_permissions,
    give_permissions,
)
from archiwista.sandbox import owner_alive, process_owner
from archiwista.sources.types import RasterValues

README = "README.txt"
# The lines the providers' terms require, one a line (Nogat DEV-20.5).
ATTRIBUTION = "ATTRIBUTION.txt"
ZIP_SUFFIX = ".zip"
# A half-written export or ZIP, named by the process writing it (``write_export``).
_LEFTOVER = re.compile(r"\..+\.(?P<owner>[A-Za-z0-9.-]+_[0-9]+)_[0-9a-f]{8}\.tmp")
MAX_EXPORT_NAME_CHARS = 64
# An export's name: 1 to 64 letters, digits, ".", "_" and "-", not starting
# with "." (A-ADR-049 decision 13); the same rule in Python and in the API.
_NAME_RULE = r"[\w-][\w.-]{0,63}"
EXPORT_NAME_PATTERN = f"^{_NAME_RULE}$"
_NAME = re.compile(_NAME_RULE)
# A metadata sidecar of the producers, never exported.
_SIDECAR_SUFFIX = ".meta.json"
# Characters of a folder name or a label put into a file name.
_UNSAFE = re.compile(r"[^\w.-]+")
_CHUNK = 1024**2
# The GDAL driver of an XYZ grid, a file without a coordinate system.
_XYZ_DRIVER = "XYZ"


@dataclass(frozen=True, slots=True)
class ExportItem:
    """A version to export and what ``README.txt`` says of it.

    ``file`` is the version's file as the server reads it, inside its store;
    ``folder`` its category (``ExportFolderAdapter``, cleaned here);
    ``sets`` the names of the groups that pin it; ``lines`` what its data's
    providers require (``archiwista.attribution``); ``values`` the unit of a raster's
    numbers, which its copy does not name.
    """

    file: Path
    folder: str
    label: str | None
    sha256: str
    sets: tuple[str, ...]
    product: str | None
    year: int | None
    crs: str | None
    vertical_crs: str | None
    lines: Attribution
    values: RasterValues | None = None


@dataclass(frozen=True, slots=True)
class ExportResult:
    """An export just written: its directory, files, zip and when."""

    name: str
    path: Path
    files: tuple[str, ...]
    versions: int
    zip: bool
    written_at: datetime


@dataclass(frozen=True, slots=True)
class ExportListing:
    """An export found in a project's export folder (``exports/``, ``eksport/``).

    ``changed_since``: the project file changed after the export was
    written, so the export may no longer show the project's pins.
    """

    name: str
    path: Path
    files: tuple[str, ...]
    zip: bool
    written_at: datetime
    changed_since: bool


@dataclass(frozen=True, slots=True)
class _Placed:
    """An item with the names of its file and companions in its folder.

    ``member``: the one raster of the item's ZIP, written unpacked as ``name``.
    """

    item: ExportItem
    companions: tuple[Path, ...]
    name: str
    companion_names: tuple[str, ...]
    member: str | None = None


def is_export_name(name: str) -> bool:
    """Whether ``name`` keeps the rule of an export's name."""
    return _NAME.fullmatch(name) is not None


def folder_name(text: str | None, fallback: str) -> str:
    """Return a category folder's name: upper case, letters, digits, ``_-.``.

    ``fallback`` (upper-cased and cleaned as well) when ``text`` leaves no
    such name, and ``DATA`` when neither does (the names an export writes
    are English, Nogat DEV-2.6).
    """
    for candidate in (text, fallback):
        cleaned = _UNSAFE.sub("_", (candidate or "").upper()).strip("._")
        if cleaned:
            return cleaned
    return "DATA"


def companions(file: Path) -> tuple[Path, ...]:
    """Return the companion files the store holds beside a version's file.

    The regular files of its directory named after its stem (``x.prj`` and
    ``x.asc.aux.xml`` of ``x.asc``, the parts of ``x.shp``), by name; never a
    ``*.meta.json`` sidecar, a link or a directory.
    """
    prefix = f"{file.stem}."
    found = []
    try:
        entries = list(os.scandir(file.parent))
    except OSError:
        return ()
    for entry in entries:
        if (
            entry.name == file.name
            or not entry.name.startswith(prefix)
            or entry.name.endswith(_SIDECAR_SUFFIX)
            or not entry.is_file(follow_symlinks=False)
        ):
            continue
        found.append(Path(entry.path))
    return tuple(sorted(found, key=lambda path: path.name))


def write_export(
    directory: Path,
    name: str,
    items: Sequence[ExportItem],
    *,
    project: str,
    with_zip: bool,
    layout: Layout,
    on_file: Callable[[int], None] | None = None,
) -> ExportResult:
    """Write the export ``<name>/`` of a project, with ``with_zip`` ``<name>.zip``.

    In the project's export folder: ``exports/``, ``eksport/`` in a project in
    0.5.0's names (A-ADR-062); an export of that name under the other name
    stays as it is.

    Parameters
    ----------
    directory : Path
        The project directory.
    name : str
        The export's name (``is_export_name``).
    items : Sequence[ExportItem]
        The exported versions in the order of the groups and their pins,
        each once.
    project : str
        The project's name, for ``README.txt``.
    with_zip : bool
        Also write the folder's content as ``<name>.zip`` beside it.
    layout : {"en", "pl"}
        The project's layout (its file's member ``layout``).
    on_file : callable or None, optional
        Told how many versions are copied, after each.

    Returns
    -------
    ExportResult
        The export's directory, its files (``/``-separated, ``README.txt``
        last), the versions copied and the time ``README.txt`` was written.

    Raises
    ------
    ValueError
        ``name`` breaks the rule of an export's name.
    PathOutsideRootError
        The export folder leads out of the project directory (a symbolic link).
    ProjectFileWriteError
        A file could not be read or written; the export there stays as it was.
    """
    if not is_export_name(name):
        raise ValueError(f"invalid export name: {name!r}")
    base = _exports_dir(directory, layout)
    target = base / name
    archive = base / f"{name}{ZIP_SUFFIX}"
    _remove_leftovers(base)
    token = f"{process_owner()}_{secrets.token_hex(4)}"
    temp = base / f".{name}.{token}.tmp"
    temp_zip = base / f".{name}{ZIP_SUFFIX}.{token}.tmp"
    try:
        temp.mkdir()
        files = _write_tree(temp, name, project, _place(items), on_file)
        permissions = folder_permissions(base)
        _give_tree(temp, files, permissions)
        if with_zip:
            _write_zip(temp, files, temp_zip)
            give_permissions(temp_zip, permissions)
        _swap(temp, target)
        if with_zip:
            os.replace(temp_zip, archive)
        else:
            archive.unlink(missing_ok=True)
    except OSError as error:
        raise _write_failed(target, error) from error
    finally:  # nothing is left of a failed export; a written one moved away
        shutil.rmtree(temp, ignore_errors=True)
        with suppress(OSError):
            temp_zip.unlink()
    written = (target / README).stat().st_mtime
    return ExportResult(
        name=name,
        path=target,
        files=files,
        versions=len(items),
        zip=with_zip,
        written_at=datetime.fromtimestamp(written, UTC),
    )


def _remove_leftovers(base: Path) -> None:
    """Remove what exports of this host's ended processes left half-written.

    A cancelled export job is killed as it copies: its hidden copy, which may be
    as large as the store's part it was copying, goes with the next export.
    """
    for entry in list(os.scandir(base)):
        found = _LEFTOVER.fullmatch(entry.name)
        if found is None or owner_alive(found["owner"]):
            continue
        if entry.is_dir(follow_symlinks=False):
            shutil.rmtree(entry.path, ignore_errors=True)
        else:
            with suppress(OSError):
                os.unlink(entry.path)


def list_exports(
    directory: Path, project_mtime: float, layout: Layout
) -> tuple[ExportListing, ...]:
    """Return a project's exports by name: directories with a README.

    Under both names of the export folder, ``exports/`` and ``eksport/``
    (A-ADR-062), listed together; an export present under both is
    listed once, the one under the project's names (``archiwista doctor``
    and ``project migrate --check`` name the other).

    Parameters
    ----------
    directory : Path
        The project directory.
    project_mtime : float
        The modification time of the project file (``st_mtime``): an export
        written before it is ``changed_since``.
    layout : {"en", "pl"}
        The project's layout: whose names come first.

    Raises
    ------
    PathOutsideRootError
        An export folder leads out of the project directory.
    """
    found: dict[str, ExportListing] = {}
    for base in _export_folders(directory, layout):
        for entry in sorted(os.scandir(base), key=lambda item: item.name):
            if (
                entry.name in found
                or not is_export_name(entry.name)
                or not entry.is_dir(follow_symlinks=False)
            ):
                continue
            try:
                status = os.stat(Path(entry.path, README), follow_symlinks=False)
            except OSError:
                continue
            written = status.st_mtime
            found[entry.name] = ExportListing(
                name=entry.name,
                path=Path(entry.path),
                files=_tree_files(Path(entry.path)),
                zip=_zip_file(base, entry.name) is not None,
                written_at=datetime.fromtimestamp(written, UTC),
                changed_since=project_mtime > written,
            )
    return tuple(found[name] for name in sorted(found))


def export_zip(directory: Path, name: str, layout: Layout) -> Path | None:
    """Return the ZIP of a project's export, ``None`` when there is none.

    ``<name>.zip`` beside the export as ``list_exports`` finds it: under the
    project's names when the export is there, else under the other ones.

    Raises
    ------
    PathOutsideRootError
        An export folder leads out of the project directory.
    """
    if not is_export_name(name):
        return None
    for base in _export_folders(directory, layout):
        if _is_export(base, name):
            return _zip_file(base, name)
    return None


def _place(items: Sequence[ExportItem]) -> list[_Placed]:
    """Name each item's file in its folder, the colliding ones with their label.

    The file of a ZIP holding one raster is that raster, named as in the
    archive, without the ZIP's companions. A name met twice in a folder
    (case-folded, as Windows compares names) gets ``_<label>`` before its
    extension in every file of the collision; when that still collides,
    ``_<label>_<sha8>``, then the item's position. Its companions follow the
    file's new stem.
    """
    found = []
    for item in items:
        member = _packed_raster(item.file)
        found.append((item, () if member else companions(item.file), member))
    levels = [0] * len(found)
    while True:
        placed = [
            _named(item, extra, member, level, position)
            for position, ((item, extra, member), level) in enumerate(
                zip(found, levels, strict=True)
            )
        ]
        owners: dict[tuple[str, str], set[int]] = {}
        for position, place in enumerate(placed):
            for file_name in (place.name, *place.companion_names):
                key = (place.item.folder, file_name.casefold())
                owners.setdefault(key, set()).add(position)
        clashing = {
            position
            for positions in owners.values()
            if len(positions) > 1
            for position in positions
        }
        if not clashing:
            return placed
        for position in clashing:
            levels[position] += 1


def _named(
    item: ExportItem,
    extra: tuple[Path, ...],
    member: str | None,
    level: int,
    position: int,
) -> _Placed:
    """Return an item's names at a level of ``_place``."""
    base = item.file.name if member is None else PurePosixPath(member).name
    stem = PurePosixPath(base).stem
    parts = [stem]
    if level >= 1:
        parts.append(_UNSAFE.sub("_", item.label or "").strip("._") or item.sha256[:8])
    if level >= 2:
        parts.append(item.sha256[:8])
    if level >= 3:
        parts.append(str(position + 1))
    new_stem = "_".join(dict.fromkeys(parts))
    return _Placed(
        item=item,
        companions=extra,
        name=new_stem + base[len(stem) :],
        companion_names=tuple(new_stem + path.name[len(stem) :] for path in extra),
        member=member,
    )


def _packed_raster(file: Path) -> str | None:
    """Return the one raster of a version's ZIP, ``None`` for any other file.

    A file that is no readable ZIP is copied as it is.
    """
    if file_format(file).kind != "archive":
        return None
    try:
        with zipfile.ZipFile(file) as archive:
            return raster_member(archive.namelist())
    except (OSError, zipfile.BadZipFile):
        return None


def _write_tree(
    target: Path,
    name: str,
    project: str,
    placed: Sequence[_Placed],
    on_file: Callable[[int], None] | None,
) -> tuple[str, ...]:
    """Copy the files into their folders, write ``README.txt``; return the files."""
    files: list[str] = []
    sizes: list[tuple[int, str]] = []
    for copied_versions, place in enumerate(placed, start=1):
        folder = target / place.item.folder
        folder.mkdir(exist_ok=True)
        written = folder / place.name
        if place.member is None:
            sizes.append(_copy(place.item.file, written))
        else:
            sizes.append(_unpack(place.item.file, place.member, written))
        files.append(f"{place.item.folder}/{place.name}")
        for source, copied in zip(place.companions, place.companion_names, strict=True):
            shutil.copyfile(source, folder / copied)
            files.append(f"{place.item.folder}/{copied}")
        if on_file is not None:
            on_file(copied_versions)
    sources = merge(place.item.lines for place in placed)
    readme = target / README
    readme.write_bytes(_readme(name, project, placed, sizes, sources))
    files.sort()
    if sources.lines():
        (target / ATTRIBUTION).write_bytes(_text(sources.lines()))
        files.append(ATTRIBUTION)
    files.append(README)
    return tuple(files)


def _copy(source: Path, target: Path) -> tuple[int, str]:
    """Copy a file, never as a link; return its size and SHA-256."""
    digest = hashlib.sha256()
    size = 0
    with source.open("rb") as reader, target.open("xb") as writer:
        while chunk := reader.read(_CHUNK):
            digest.update(chunk)
            writer.write(chunk)
            size += len(chunk)
    return size, digest.hexdigest()


def _unpack(archive: Path, member: str, target: Path) -> tuple[int, str]:
    """Write a ZIP's member as a file, its bytes unchanged; return size, SHA-256."""
    digest = hashlib.sha256()
    size = 0
    with (
        zipfile.ZipFile(archive) as packed,
        packed.open(member) as reader,
        target.open("xb") as writer,
    ):
        while chunk := reader.read(_CHUNK):
            digest.update(chunk)
            writer.write(chunk)
            size += len(chunk)
    return size, digest.hexdigest()


def _readme(
    name: str,
    project: str,
    placed: Sequence[_Placed],
    sizes: Sequence[tuple[int, str]],
    sources: Attribution,
) -> bytes:
    """Return ``README.txt``: every file with what is known of it, the sources.

    The sources are the lines the providers' terms require, then their terms
    of use, as ``ATTRIBUTION.txt`` holds them.
    """

    def text(key: str, **values: object) -> str:
        return str(message(f"export.{key}", "pl", **values))

    written = datetime.now(UTC).astimezone().isoformat(timespec="seconds")
    lines = [text("readme_title", name=name, project=project, written=written), ""]
    lines.append(text("readme_intro") if placed else text("readme_empty"))
    for place, (size, sha256) in zip(placed, sizes, strict=True):
        item = place.item
        lines += ["", f"{item.folder}/{place.name}"]
        facts: list[tuple[str, str, object]] = [
            ("readme_product", "product", item.product),
            ("readme_year", "year", item.year),
            ("readme_label", "label", item.label),
            ("readme_crs", "crs", item.crs),
            ("readme_vertical", "crs", item.vertical_crs),
        ]
        for key, field, value in facts:
            if value is not None:
                lines.append(f"  {text(key, **{field: value})}")
        if item.values is not None:
            lines += [f"  {line}" for line in _value_lines(text, item.values)]
        lines.append(f"  {text('readme_size', size=size)}")
        lines.append(f"  {text('readme_sha256', sha256=sha256)}")
        lines.append(f"  {text('readme_sets', sets=', '.join(item.sets))}")
        if place.companion_names:
            files = ", ".join(place.companion_names)
            lines.append(f"  {text('readme_companions', files=files)}")
        if place.member is not None:
            unpacked = text(
                "readme_unpacked", archive=item.file.name, sha256=item.sha256
            )
            lines.append(f"  {unpacked}")
        elif file_format(item.file).kind == "archive":
            lines.append(f"  {text('readme_zip_kept')}")
        if file_format(place.name).driver == _XYZ_DRIVER:
            lines.append(f"  {_xyz_note(text, item)}")
    lines += ["", text("readme_sources")]
    if sources.lines():
        lines += [f"- {line}" for line in sources.lines()]
    else:
        lines.append(text("readme_no_sources"))
    return _text(lines)


def _value_lines(text: Callable[..., str], values: RasterValues) -> list[str]:
    """Return what the numbers of a raster mean."""
    lines = [text("readme_unit", unit=values.unit)]
    if values.conventional is not None and values.divisor is not None:
        converted = text(
            "readme_unit_converted",
            divisor=f"{values.divisor:g}",
            unit=values.conventional,
        )
        lines[0] += converted
    if values.zero_pixels:
        lines.append(text("readme_zero_pixels", count=values.zero_pixels))
    return lines


def _xyz_note(text: Callable[..., str], item: ExportItem) -> str:
    """Return what to set in QGIS for an XYZ file, which holds no CRS."""
    if item.crs is None:
        return text("readme_xyz_unknown")
    heights = (
        ""
        if item.vertical_crs is None
        else text("readme_xyz_heights", crs=item.vertical_crs)
    )
    return text("readme_xyz", crs=item.crs, heights=heights)


def _write_zip(source: Path, files: Iterable[str], target: Path) -> None:
    """Write the files of an export's folder as a ZIP at ``target``."""
    with zipfile.ZipFile(target, "x", compression=zipfile.ZIP_DEFLATED) as archive:
        for file in files:
            archive.write(source / file, file)
    with target.open("rb") as written:
        os.fsync(written.fileno())


def _give_tree(temp: Path, files: Iterable[str], permissions: int | None) -> None:
    """Give an export's directories and files the permissions of ``eksport/``."""
    folders = {temp}
    for file in files:
        written = temp / file
        folders.add(written.parent)
        give_permissions(written, permissions)
    for folder in folders:
        give_permissions(folder, permissions, directory=True)


def _swap(temp: Path, target: Path) -> None:
    """Put the export written in ``temp`` in place of ``target``.

    The old export moves aside first and comes back when the move fails; it
    is removed once the new one is in place.
    """
    if not os.path.lexists(target):
        os.rename(temp, target)
        return
    old = temp.with_name(f"{temp.name}.old")
    os.rename(target, old)
    try:
        os.rename(temp, target)
    except OSError:
        os.rename(old, target)
        raise
    if old.is_dir() and not old.is_symlink():
        shutil.rmtree(old, ignore_errors=True)
    else:
        old.unlink(missing_ok=True)


def _tree_files(path: Path) -> tuple[str, ...]:
    """Return an export's files as ``write_export`` does: folders' files, README."""
    files = []
    for folder in os.scandir(path):
        if not folder.is_dir(follow_symlinks=False):
            continue
        for entry in os.scandir(folder.path):
            if entry.is_file(follow_symlinks=False):
                files.append(f"{folder.name}/{entry.name}")
    files.sort()
    if os.path.isfile(path / ATTRIBUTION):
        files.append(ATTRIBUTION)
    files.append(README)
    return tuple(files)


def _zip_file(base: Path, name: str) -> Path | None:
    """Return ``<base>/<name>.zip`` when it is a regular file, else ``None``."""
    path = base / f"{name}{ZIP_SUFFIX}"
    try:
        status = os.stat(path, follow_symlinks=False)
    except OSError:
        return None
    return path if stat.S_ISREG(status.st_mode) else None


def _exports_dir(directory: Path, layout: Layout) -> Path:
    """Make the project's export folder, refused when it leads out of it."""
    base = directory / folder_names(layout).exports
    try:
        base.mkdir(exist_ok=True)
    except OSError as error:
        raise _write_failed(base, error) from error
    _require_inside(base, directory)
    try:
        give_permissions(base, folder_permissions(directory), directory=True)
    except OSError as error:
        raise _write_failed(base, error) from error
    return base


def _export_folders(directory: Path, layout: Layout) -> tuple[Path, ...]:
    """Return the project's export folders that exist, its own name first (A-ADR-062).

    Raises
    ------
    PathOutsideRootError
        A folder leads out of the project directory.
    """
    names = (layout, other_layout(layout))
    found = []
    for base in (directory / folder_names(name).exports for name in names):
        if base.is_dir():
            _require_inside(base, directory)
            found.append(base)
    return tuple(found)


def _is_export(base: Path, name: str) -> bool:
    """Whether ``base`` holds the export ``name``: its directory or its ZIP."""
    return (base / name).is_dir() or _zip_file(base, name) is not None


def _require_inside(path: Path, directory: Path) -> None:
    """Refuse ``path`` when its real path is not inside the project directory."""
    if not path.resolve().is_relative_to(directory.resolve()):
        raise PathOutsideRootError(message("ref.path_outside_root", path=path))


def _text(lines: Iterable[str]) -> bytes:
    """Return lines as a UTF-8 file with LF, each line ended."""
    return "".join(f"{line}\n" for line in lines).encode()

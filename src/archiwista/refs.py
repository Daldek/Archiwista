"""References to the objects people preview and compare (SPEC 8.5).

Every object that has a preview has a ``ref`` in the models of the API:

- ``version:<store>:<version path>`` — a version in a store;
- ``file:<project>:<path in the data folder>`` — an own-data working file;
- ``snapshot:<project>:<label>:<path in the data folder>`` — its snapshot.

Store ids (``[a-z0-9][a-z0-9_-]{0,31}``), project keys (``[a-z0-9-]+``) and
snapshot labels hold no ``:``, so whatever follows the second colon (of a
snapshot: the third) is the path. An agent copies a ``ref`` from an answer,
it never builds one; ``parse_ref`` and ``format_ref`` are each other's
inverse.

``ObjectResolver`` is the only way from a ``ref`` to a file. It decides who
sees the object first (store versions: everyone; an own-data file and its
snapshots: whoever sees its project, else ``NotFoundError`` as for an
unknown object), finds it in the index and returns its ``PreviewSource``:
``resolve`` resolves the file inside its root (``resolve_indexed_path``: a
symbolic link leaving it is ``PathOutsideRootError``), ``locate`` answers
from the index alone, so that the preview cache answers for a version with
a ``sha256`` while its store is disconnected. A version without a
``sha256`` is keyed by its path, size and modification time
(``path_key``), so it needs its file either way.

An own-data file and its snapshots come only from a data folder that may be
read now, for ``resolve`` and ``locate`` alike: the rules of every scan
(``archiwista.owndata.scan.folder_check``) find it ``ok`` and it is the
folder the last scan read. A folder breaking them (a symbolic link out of
the project put in its place, a folder in a store) is
``OwnFolderInvalidError`` (``409 own_folder_invalid``), a missing one
``missing_file`` and an unreadable one ``unreadable``
(``PreviewUnavailableError``), another folder than the scan's
``OwnFileChangedError``; neither its files nor the preview cache answer
then. An own-data working file (``file``) changes while people work: it is
keyed by the content identity of its last scan, so every use
also checks that its files are still as the scan stamped them
(``stamp_holds``), else ``OwnFileChangedError`` (``409 own_file_changed``:
refresh the project's own data), and its source is ``mutable`` with the
state a render process checks again before and after rendering. A snapshot
(``snapshot``) is read only in ``.wersje/`` of its project's folder and is
keyed by the content identity of its ``migawka.json``.

The ``preview`` job resolves its refs with ``job_resolver`` (registered in
``archiwista.previews.build.RESOLVERS`` for every kind).
"""

import os
import re
import unicodedata
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import cast

from archiwista.auth import ALL_PROJECTS, LOCAL_OWNER, Principal, ProjectVisibility
from archiwista.config import AppPaths, AppSettings
from archiwista.errors import (
    InvalidRefError,
    NotFoundError,
    OwnFileChangedError,
    OwnFolderInvalidError,
    PathOutsideRootError,
    PreviewUnavailableError,
    SourceUnavailableError,
)
from archiwista.index import (
    IndexQueries,
    OwnFileDetail,
    ProductVersion,
    SnapshotRecord,
    own_file_id,
)
from archiwista.jobs.protocol import JobSpec
from archiwista.messages import lookup, message
from archiwista.owndata.content import CONTENT_METHODS, ContentMethod
from archiwista.owndata.formats import fileset_members
from archiwista.owndata.scan import folder_check, stamp_holds
from archiwista.paths import indexed_path, resolve_indexed_path
from archiwista.previews.cache import path_key
from archiwista.previews.types import (
    CONTENT_KEY,
    Extent,
    FileStat,
    PreviewSource,
    SourceStat,
)
from archiwista.sources import GeoJSONGeometry

_STORE = re.compile(r"[a-z0-9][a-z0-9_-]{0,31}")
_PROJECT = re.compile(r"[a-z0-9-]+")
_LABEL = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")
# Only whether a version exists: no project's pins are read. Also what a
# resolver without a visibility rule sees of own data: nothing.
_NO_PROJECTS = ProjectVisibility()

type VisibleProjects = Callable[[Principal], ProjectVisibility]


@dataclass(frozen=True, slots=True)
class VersionRef:
    """A version in a store: ``version:<store>:<path>``."""

    store: str
    path: str


@dataclass(frozen=True, slots=True)
class FileRef:
    """An own-data working file: ``file:<project>:<path>``."""

    project: str
    path: str


@dataclass(frozen=True, slots=True)
class SnapshotRef:
    """A snapshot of an own-data file: ``snapshot:<project>:<label>:<path>``."""

    project: str
    label: str
    path: str


type ObjectRef = VersionRef | FileRef | SnapshotRef


def parse_ref(text: str) -> ObjectRef:
    """Read a reference.

    Parameters
    ----------
    text : str
        ``version:<store>:<path>``, ``file:<project>:<path>`` or
        ``snapshot:<project>:<label>:<path>``.

    Returns
    -------
    ObjectRef
        The reference; its path is not checked against any root here.

    Raises
    ------
    InvalidRefError
        An unknown kind, a malformed store id, project key or label, or an
        empty path (``422 invalid_ref``).
    """
    kind, _, rest = text.partition(":")
    found: ObjectRef | None = None
    if kind == "version":
        store, _, path = rest.partition(":")
        if _STORE.fullmatch(store) and _path(path):
            found = VersionRef(store, path)
    elif kind == "file":
        project, _, path = rest.partition(":")
        if _PROJECT.fullmatch(project) and _path(path):
            found = FileRef(project, path)
    elif kind == "snapshot":
        project, _, rest = rest.partition(":")
        label, _, path = rest.partition(":")
        if _PROJECT.fullmatch(project) and _LABEL.fullmatch(label) and _path(path):
            found = SnapshotRef(project, label, path)
    if found is None:
        raise InvalidRefError(message("ref.invalid", ref=text))
    return found


def format_ref(ref: ObjectRef) -> str:
    """Return the text of a reference (the inverse of ``parse_ref``)."""
    match ref:
        case VersionRef(store, path):
            return f"version:{store}:{path}"
        case FileRef(project, path):
            return f"file:{project}:{path}"
        case SnapshotRef(project, label, path):
            return f"snapshot:{project}:{label}:{path}"


def version_ref(store: str, path: str) -> str:
    """Return the ``ref`` of a store version (``version:<store>:<path>``)."""
    return format_ref(VersionRef(store, path))


class ObjectResolver:
    """From a reference to the file a render process may read (see the module).

    Parameters
    ----------
    queries : IndexQueries
        Reader of the local index.
    settings : Callable[[], AppSettings]
        The settings in effect (the stores' directories), read per call.
    visible : Callable[[Principal], ProjectVisibility] or None, optional
        The projects a principal sees (``Authorizer.visible_projects``):
        their own data and snapshots. Without it no project's are visible,
        only store versions.
    paths : AppPaths or None, optional
        The server's data directory, which no data folder may overlap: own
        data is read only from a folder ``folder_check`` lets be read now.
        Without it no project's are visible either.
    """

    def __init__(
        self,
        queries: IndexQueries,
        settings: Callable[[], AppSettings],
        *,
        visible: VisibleProjects | None = None,
        paths: AppPaths | None = None,
    ) -> None:
        self._queries = queries
        self._settings = settings
        self._visible = visible
        self._paths = paths

    def visible_projects(self, principal: Principal) -> ProjectVisibility:
        """Use the same project visibility for preview jobs as for own files."""
        if self._visible is None or self._paths is None:
            return _NO_PROJECTS
        return self._visible(principal)

    def resolve(self, ref: str | ObjectRef, *, principal: Principal) -> PreviewSource:
        """Return the object's source with its file resolved inside its root.

        Parameters
        ----------
        ref : str or ObjectRef
            The object.
        principal : Principal
            Who asks: store versions are visible to everyone, own data and
            snapshots to whoever sees their project.

        Returns
        -------
        PreviewSource
            Real paths inside the root; the content key is the version's
            ``sha256`` (else its path key), or the content identity of an
            own-data file or snapshot.

        Raises
        ------
        InvalidRefError
            Not a reference.
        NotFoundError
            The index does not know the object, or the principal does not
            see its project (``404``).
        PathOutsideRootError
            Its file resolves outside its root, e.g. through a link (``403``).
        SourceUnavailableError
            Its store cannot be reached (``503 store_unavailable``).
        OwnFileChangedError
            A working file differs from its last scan, or its project's data
            folder is another one than the last scan read (``409``).
        OwnFolderInvalidError
            Its project's data folder breaks the rules of a scan now
            (``409 own_folder_invalid``).
        PreviewUnavailableError
            ``missing_file``: its store or folder is there, its file is not
            (or a working file the last scan found gone, or a folder out of
            reach or gone); ``unreadable``: a working file without a content
            identity, a snapshot that is not valid, or a data folder that
            cannot be read.
        """
        return self._source(_parsed(ref), principal, on_disk=True)

    def locate(self, ref: str | ObjectRef, *, principal: Principal) -> PreviewSource:
        """Return the object's source from the index, for the preview cache.

        A version with a ``sha256`` and a snapshot are located without
        reading their store or folder (a snapshot's folder is only checked,
        see the module): their paths are the indexed ones, not resolved, and
        must not be rendered (``resolve`` gives the source to render). A
        version without a ``sha256`` is resolved as by ``resolve``, and a
        working file too: whether it changed since its scan decides its
        content.

        Raises
        ------
        InvalidRefError, NotFoundError, PathOutsideRootError
            As ``resolve``.
        OwnFolderInvalidError
            As ``resolve``, for a working file and a snapshot.
        SourceUnavailableError, OwnFileChangedError, PreviewUnavailableError
            As ``resolve``, only for a version without a ``sha256`` or one of
            a store no longer configured, a working file, a snapshot that is
            not valid, or a data folder that may not be read now.
        """
        return self._source(_parsed(ref), principal, on_disk=False)

    def version_source(
        self, store: str, version: ProductVersion, *, on_disk: bool
    ) -> PreviewSource:
        """Return the source of a version the index listed, without reading it again.

        As ``locate`` (``on_disk`` false) or ``resolve`` (``on_disk`` true) of
        the version's ``ref``, for many versions of one answer (the local
        layers). Its ``native`` rectangle gives the
        georeference of a header outline, so it comes from a query of a view
        (``IndexQueries.product_versions`` with ``bbox``).

        Raises
        ------
        PathOutsideRootError, SourceUnavailableError, PreviewUnavailableError
            As ``resolve``; without ``on_disk`` only for a version without a
            ``sha256``, or one of a store no longer configured.
        """
        return _version_source(
            store,
            version.path,
            self._root(store, version.producer, version.path),
            sha256=version.sha256,
            size_bytes=version.size_bytes,
            crs=version.horizontal_crs,
            georeference=_georeference(
                version.location_source, version.native_crs, version.native
            ),
            product=version.product,
            dataset_key=version.dataset_key,
            nodata=version.nodata,
            on_disk=on_disk,
        )

    def _source(
        self, ref: ObjectRef, principal: Principal, *, on_disk: bool
    ) -> PreviewSource:
        match ref:
            case VersionRef():
                return self._version(ref, on_disk=on_disk)
            case FileRef():
                return self._working(ref, self._own_file(ref, principal))
            case SnapshotRef():
                detail = self._own_file(ref, principal)
                return _snapshot_source(ref, detail, on_disk=on_disk)

    def _version(self, ref: VersionRef, *, on_disk: bool) -> PreviewSource:
        detail = self._queries.version(ref.store, ref.path, visible=_NO_PROJECTS)
        if detail is None:
            text = message("api.version_unknown", version=ref.path, store=ref.store)
            raise NotFoundError(text)
        summary = detail.summary
        root = self._root(ref.store, detail.segment.producer, ref.path)
        native = None
        if summary.location.source == "header" and detail.native_crs is not None:
            native = self._queries.native_outline(ref.store, ref.path)
        return _version_source(
            ref.store,
            ref.path,
            root,
            sha256=summary.sha256,
            size_bytes=summary.size_bytes,
            crs=summary.horizontal_crs,
            georeference=_georeference(
                summary.location.source, detail.native_crs, native
            ),
            product=detail.product,
            dataset_key=detail.dataset_key,
            nodata=detail.nodata,
            unit=None if detail.values is None else detail.values.unit,
            on_disk=on_disk,
        )

    def _root(self, store: str, producer: str, path: str) -> Path:
        """Return the directory a path of a store's producer lies in.

        The producer's store root, or its data root (A-ADR-056); an unknown
        store or a directory it no longer names is refused.
        """
        config = self._settings().store(store)
        root = None if config is None else config.root_of(producer, path)
        if root is None:
            raise SourceUnavailableError(message("preview.reason_store_unavailable"))
        return root

    def _own_file(
        self, ref: FileRef | SnapshotRef, principal: Principal
    ) -> OwnFileDetail:
        """Return the indexed working file of a reference its principal sees.

        Its data folder is checked first (``_require_folder``), so nothing of
        a folder that may not be read now is resolved or located.

        Raises
        ------
        NotFoundError
            An unknown project, file or folder never scanned, or a project
            the principal does not see.
        OwnFolderInvalidError, OwnFileChangedError, PreviewUnavailableError
            Its data folder may not be read now (``_require_folder``).
        """
        visible = self.visible_projects(principal)
        path = unicodedata.normalize("NFC", ref.path)
        detail = self._queries.own_file(ref.project, own_file_id(path), visible=visible)
        paths = self._paths
        if detail is None or paths is None or detail.file.path != path:
            text = message("own.file_not_found", project=ref.project, file_id=path)
            raise NotFoundError(text)
        self._require_folder(detail, visible, paths)
        return detail

    def _require_folder(
        self, detail: OwnFileDetail, visible: ProjectVisibility, paths: AppPaths
    ) -> None:
        """Refuse a file of a data folder that may not be read now (see the module).

        The folder is checked as a scan checks it (``folder_check``), so a
        folder replaced by a symbolic link out of its project is refused
        before any of its files is opened; only the folder the last scan read
        is read.
        """
        key = detail.folder.project
        record = self._queries.project(key, visible=visible)
        if record is None:  # it left the index meanwhile
            raise NotFoundError(message("project.not_found", project=key))
        access = record.project.directory
        folder = folder_check(self._settings(), self._queries, paths, access)
        if folder.state == "invalid":
            reason = lookup(f"own.folder_reason_{folder.reason}", str(folder.reason))
            text = message(
                "ref.folder_invalid", path=folder.path, project=key, reason=reason
            )
            raise OwnFolderInvalidError(text)
        if folder.state == "missing":
            raise PreviewUnavailableError("missing_file")
        if folder.state != "ok":
            raise PreviewUnavailableError("unreadable")
        if str(folder.path) != detail.folder.path:
            raise own_file_changed(FileRef(key, detail.file.path))

    def _working(self, ref: FileRef, detail: OwnFileDetail) -> PreviewSource:
        """Return a working file's source once it is known unchanged since its scan.

        Its state for the render process (the main file and its ``-wal``) is
        read before the scan's stamp is checked, so a change after the check
        shows to the render process as a change since the scan.
        """
        if detail.file.state == "missing":
            raise PreviewUnavailableError("missing_file")
        root = Path(os.path.realpath(detail.folder.path))
        listed = indexed_path(root, detail.disk_path)
        try:
            real = resolve_indexed_path(root, detail.disk_path)
            stat = _source_stat(real)
            members = fileset_members(real)
        except FileNotFoundError:
            if _reachable(root):
                raise own_file_changed(ref) from None
            raise PreviewUnavailableError("missing_file") from None
        except OSError as error:  # a folder out of reach, a stale share
            raise _out_of_reach(error) from None
        reals = tuple(Path(os.path.realpath(member)) for member in members)
        if not all(member.is_relative_to(root) for member in reals):
            text = message("ref.path_outside_root", path=detail.file.path)
            raise PathOutsideRootError(text)
        if not stamp_holds(listed, detail.stamp):
            raise own_file_changed(ref)
        content = (detail.content_sha256 or "").lower()
        if (
            CONTENT_KEY.fullmatch(content) is None
            or detail.content_method not in CONTENT_METHODS
        ):
            raise PreviewUnavailableError("unreadable")
        return PreviewSource(
            ref=format_ref(FileRef(ref.project, detail.file.path)),
            content_key=content,
            paths=reals,
            size_bytes=stat.main.size_bytes,
            mutable=True,
            stat=stat,
            content_method=cast(ContentMethod, detail.content_method),
        )


def own_file_changed(ref: FileRef) -> OwnFileChangedError:
    """Return the refusal of a working file that changed since its scan."""
    text = message("own.file_changed", path=ref.path, project=ref.project)
    return OwnFileChangedError(text)


def job_resolver(spec: JobSpec) -> Callable[[str], PreviewSource]:
    """Return how a ``preview`` job resolves its refs (``build.RESOLVERS``).

    The index is opened for each ref and closed again; the refs were checked
    against the principal who asked when the job was submitted, so the job
    resolves them as the owner of the installation, who sees every project.
    A data folder is checked again when its file is resolved, against
    Archiwista's own directories as the job knows them (``JobSpec.app_paths``).
    """
    settings = spec.settings
    paths = spec.app_paths

    def resolve(ref: str) -> PreviewSource:
        with IndexQueries(spec.index_path) as queries:
            resolver = ObjectResolver(
                queries, lambda: settings, visible=lambda _: ALL_PROJECTS, paths=paths
            )
            return resolver.resolve(ref, principal=LOCAL_OWNER)

    return resolve


def _parsed(ref: str | ObjectRef) -> ObjectRef:
    return parse_ref(ref) if isinstance(ref, str) else ref


def _path(path: str) -> bool:
    return bool(path) and "\x00" not in path


def _version_source(
    store: str,
    path: str,
    root: Path,
    *,
    sha256: str | None,
    size_bytes: int | None,
    crs: str | None,
    georeference: Extent | None,
    product: str | None,
    dataset_key: str | None,
    nodata: float | None,
    on_disk: bool,
    unit: str | None = None,
) -> PreviewSource:
    """Return a version's source: on disk, or located by its ``sha256``.

    The content key is the ``sha256``, else the path key of the file's size
    and modification time, which only the file gives.
    """
    content_key = sha256.lower() if sha256 else None
    if content_key is not None and CONTENT_KEY.fullmatch(content_key) is None:
        content_key = None
    found = indexed_path(root, path)
    if on_disk or content_key is None:
        found, status = _on_disk(root, path)
        size_bytes = status.st_size
        if content_key is None:
            content_key = path_key(store, path, status.st_size, status.st_mtime_ns)
    return PreviewSource(
        ref=format_ref(VersionRef(store, path)),
        content_key=content_key,
        paths=(found,),
        size_bytes=size_bytes,
        crs=crs,
        georeference=georeference,
        product=product,
        dataset_key=dataset_key,
        nodata=nodata,
        unit=unit,
    )


def _snapshot_source(
    ref: SnapshotRef, detail: OwnFileDetail, *, on_disk: bool
) -> PreviewSource:
    """Return a snapshot's source in ``.wersje/`` of its file's data folder.

    Its files are those its ``migawka.json`` names, the main file first, in
    ``<folder>/.wersje/<file>/<label>/``; on the disk each must resolve
    inside that directory. The content key is the document's content
    identity, so a snapshot shares its previews with every file of the same
    content.

    Raises
    ------
    NotFoundError
        The file has no snapshot of that label.
    PreviewUnavailableError
        ``unreadable``: the snapshot is not valid (``invalid``, ``modified``) or a
        file of it may not be read;
        ``missing_file``: its directory or a file of it is gone.
    PathOutsideRootError
        A file of it resolves outside its directory.
    """
    snapshot = next(
        (item for item in detail.snapshots if item.label == ref.label), None
    )
    if snapshot is None:
        text = message(
            "own.snapshot_not_found",
            project=ref.project,
            path=detail.file.path,
            label=ref.label,
        )
        raise NotFoundError(text)
    content = (snapshot.content_sha256 or "").lower()
    files = snapshot_files(snapshot)
    if (
        snapshot.state != "ok"
        or not files
        or CONTENT_KEY.fullmatch(content) is None
        or snapshot.content_method not in CONTENT_METHODS
    ):
        raise PreviewUnavailableError("unreadable")
    root = Path(os.path.realpath(detail.folder.path))
    place = f"{snapshot.folder}/{detail.disk_path}/{snapshot.label}"
    size_bytes = files[0][1]
    state = None
    if on_disk:
        try:
            directory = resolve_indexed_path(root, place)
            paths = tuple(resolve_indexed_path(directory, name) for name, _ in files)
            state = _source_stat(paths[0])
            size_bytes = state.main.size_bytes
        except OSError as error:  # gone, or a folder out of reach
            raise _out_of_reach(error) from None
    else:
        directory = indexed_path(root, place)
        paths = tuple(indexed_path(directory, name) for name, _ in files)
    return PreviewSource(
        ref=format_ref(SnapshotRef(ref.project, snapshot.label, detail.file.path)),
        content_key=content,
        paths=paths,
        size_bytes=size_bytes,
        mutable=on_disk,
        stat=state if on_disk else None,
        content_method=cast(ContentMethod, snapshot.content_method),
    )


def _out_of_reach(error: OSError) -> PreviewUnavailableError:
    """Return why an own file cannot be read: it may not be, or it is not there."""
    denied = isinstance(error, PermissionError)
    return PreviewUnavailableError("unreadable" if denied else "missing_file")


def snapshot_files(snapshot: SnapshotRecord) -> list[tuple[str, int]]:
    """Return the names and sizes of a snapshot's files from its document.

    The main file comes first; an invalid list of files gives none.
    """
    files = (snapshot.document or {}).get("files")
    found: list[tuple[str, int]] = []
    for item in files if isinstance(files, list) else ():
        entry = item if isinstance(item, Mapping) else {}
        name, size = entry.get("name"), entry.get("size_bytes")
        if not isinstance(name, str) or not isinstance(size, int):
            return []
        found.append((name, size))
    return found


def _source_stat(main: Path) -> SourceStat:
    """Return the main file's and SQLite companions' current identity.

    Raises
    ------
    OSError
        The file cannot be read (``FileNotFoundError``: it is gone).
    """
    found = FileStat.of(os.stat(main))
    wal = _companion_stat(main, "-wal")
    journal = _companion_stat(main, "-journal")
    return SourceStat(found, wal, journal)


def _companion_stat(main: Path, suffix: str) -> FileStat | None:
    try:
        return FileStat.of(os.stat(main.with_name(f"{main.name}{suffix}")))
    except FileNotFoundError:
        return None


def _georeference(
    location_source: str | None, native_crs: str | None, native: GeoJSONGeometry | None
) -> Extent | None:
    """Return the georeference of a header outline (a JPEG sheet), if any."""
    if location_source != "header" or native_crs is None or native is None:
        return None
    bounds = _bounds(native)
    return None if bounds is None else Extent(bounds, native_crs)


def _on_disk(root: Path, relative: str) -> tuple[Path, os.stat_result]:
    """Resolve a version's file inside its root and read its size and time.

    Raises
    ------
    PathOutsideRootError
        The file resolves outside the root.
    SourceUnavailableError
        The root cannot be reached (a disconnected share), or it is empty:
        the version is indexed, so its store has entries and an empty
        directory is the mount point of a share that is gone (SPEC 4.4).
    PreviewUnavailableError
        ``missing_file``: the root is there, the file is not.
    """
    try:
        real = resolve_indexed_path(root, relative)
        return real, real.stat()
    except FileNotFoundError:
        if _present(root):
            raise PreviewUnavailableError("missing_file") from None
        raise SourceUnavailableError(
            message("preview.reason_store_unavailable")
        ) from None
    except OSError as error:  # an unreadable root, a stale share
        if isinstance(error, PermissionError) and _present(root):
            raise PreviewUnavailableError("unreadable") from None
        raise SourceUnavailableError(
            message("preview.reason_store_unavailable")
        ) from None


def _present(root: Path) -> bool:
    """Whether a store's directory is there with entries (not an empty mount)."""
    try:
        with os.scandir(root) as entries:
            return next(entries, None) is not None
    except OSError:
        return False


def _reachable(root: Path) -> bool:
    try:
        return root.is_dir()
    except OSError:
        return False


def _bounds(outline: GeoJSONGeometry) -> tuple[float, float, float, float] | None:
    """Return the bounding rectangle of a polygon's coordinates, if any."""
    xs: list[float] = []
    ys: list[float] = []

    def walk(value: object) -> None:
        if (
            isinstance(value, list | tuple)
            and len(value) >= 2
            and all(isinstance(number, int | float) for number in value[:2])
        ):
            xs.append(float(value[0]))
            ys.append(float(value[1]))
        elif isinstance(value, list | tuple):
            for item in value:
                walk(item)

    walk(outline.get("coordinates"))
    if not xs:
        return None
    return min(xs), min(ys), max(xs), max(ys)

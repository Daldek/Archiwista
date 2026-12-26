"""The data versions the projects pin, each once (A-ADR-072).

What a copy of a store, or a removal of old versions, must keep beside the
current ones. The list is read from the project files as they are now, not from
the index, which holds them as the last scan read them, and it is whole or
refused: a project that cannot be read may pin what the list would not name
(``index.projects.read_every_project``). The index only names the datasets.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from archiwista.config import AppSettings
from archiwista.errors import ProjectsUnreadableError
from archiwista.index import IndexQueries
from archiwista.index.projects import match_store, read_every_project
from archiwista.messages import message
from archiwista.projects import Pin


@dataclass(frozen=True, slots=True)
class PinningProject:
    """A project that pins a version: its stable ``id`` and its directory."""

    id: str | None
    name: str
    path: Path


@dataclass(frozen=True, slots=True)
class PinnedVersionUse:
    """A version and the projects that pin it.

    Attributes
    ----------
    store : str or None
        The configured store the projects' store of ``producer`` matches;
        ``None``: none does.
    root : Path or None
        The producer's directory of that store the version lies in.
    dataset : str or None
        The version's dataset, ``None`` when the index does not hold it.
    pin : Pin
        A pin of it: the version's file relative to ``root``, its SHA-256.
    projects : tuple[PinningProject, ...]
        Ordered by directory.
    """

    store: str | None
    root: Path | None
    dataset: str | None
    pin: Pin
    projects: tuple[PinningProject, ...]


@dataclass(frozen=True, slots=True)
class PinnedVersionList:
    """The versions, by store, producer, dataset and path, and the projects read.

    ``listed_at`` is the moment before the first project file was read (UTC, whole
    seconds): a pin made while they were read makes the list older, never newer.
    """

    listed_at: datetime
    projects: int
    versions: tuple[PinnedVersionUse, ...]


type _Key = tuple[str | None, str, str, str]


def pinned_versions(settings: AppSettings, queries: IndexQueries) -> PinnedVersionList:
    """List every version the projects of the project directories pin.

    Two projects that pin one content of one version name it once. Pins of one
    version with different SHA-256 are two items: one of them is not what the
    store holds.

    Raises
    ------
    ProjectsUnreadableError
        A project or a project directory cannot be read, or the settings name no
        project directory (reason ``no_project_dirs``): a list of nothing would
        read as "nothing is pinned".
    """
    if not settings.project_dirs:
        raise ProjectsUnreadableError(
            message("project.no_dirs"),
            reason="no_project_dirs",
            hint=message("fix.no_project_dirs"),
        )
    listed_at = datetime.now(UTC).replace(microsecond=0)
    read = read_every_project(settings.project_dirs, settings.stores)
    uses: dict[_Key, tuple[Pin, dict[Path, PinningProject]]] = {}
    for directory, document in read:
        project = PinningProject(document.id, document.name, directory)
        stores = {
            item.producer: match_store(
                item.root,
                directory,
                item.producer,
                settings.stores,
                host_store=settings.derived.store,
            )
            for item in document.stores
        }
        for group in document.groups:
            for pin in group.pins:
                key = (stores.get(pin.producer), pin.producer, pin.version, pin.sha256)
                uses.setdefault(key, (pin, {}))[1][directory] = project
    datasets = _datasets(queries, uses)
    found = []
    for (store, producer, version, _), (pin, projects) in uses.items():
        config = None if store is None else settings.store(store)
        found.append(
            PinnedVersionUse(
                store=store,
                root=None if config is None else config.root_of(producer, version),
                dataset=None if store is None else datasets[store].get(version),
                pin=pin,
                projects=tuple(projects.values()),
            )
        )
    found.sort(key=_order)
    return PinnedVersionList(listed_at, len(read), tuple(found))


def _datasets(
    queries: IndexQueries, uses: Mapping[_Key, object]
) -> dict[str, dict[str, str]]:
    """Return the dataset of each version the index holds, by store and path."""
    paths: dict[str, set[str]] = {}
    for store, _, version, _ in uses:
        if store is not None:
            paths.setdefault(store, set()).add(version)
    return {
        store: queries.version_datasets(store, versions)
        for store, versions in paths.items()
    }


def _order(item: PinnedVersionUse) -> tuple[str, str, str, str, str]:
    pin = item.pin
    return (item.store or "", pin.producer, item.dataset or "", pin.version, pin.sha256)

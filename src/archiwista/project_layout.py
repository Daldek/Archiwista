"""The names of a project's folders: 0.5.0's Polish ones and 0.5.1's English ones.

A project of ``archiwista-project/1`` (A-ADR-049) keeps its area files, its
exports, its default data folder and the snapshots of its own data under
names Archiwista chose. Until 0.5.0 they were Polish (``obszary/``,
``eksport/``, ``dane/``, ``.wersje/`` with ``migawka.json``); from 0.5.1 a
new or migrated project has English ones (``areas/``, ``exports/``,
``data/``, ``.versions/`` with ``snapshot.json``) and the manifest's member
``layout`` with the one value ``"en"`` (A-ADR-062, Nogat plan
``2026-12-02-english-identifiers`` E7, E15). The schema stays
``archiwista-project/1``: a project without the member is in the old names.

Archiwista writes a project in its own names (``folder_names`` of its
layout), so a project not yet migrated does not become mixed, and reads
under both (E9): the area by the path the manifest records, the exports and
the snapshots under both names, the default data folder by the project's
names when it exists, else by the other ones. Only ``archiwista
project-migrate`` moves a project from the old names to the new ones
(``archiwista.projects.migration``). This module imports nothing of
Archiwista, so the settings can use it.
"""

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

__all__ = [
    "AREA_FOLDERS",
    "ENGLISH",
    "LAYOUTS",
    "LAYOUT_EN",
    "LAYOUT_MEMBER",
    "POLISH",
    "SNAPSHOT_FILES",
    "SNAPSHOT_FOLDERS",
    "FolderNames",
    "Layout",
    "default_data_dir",
    "folder_names",
    "layout_of",
    "other_layout",
]

# The project's folder names: ``en`` 0.5.1's (the marker ``layout: "en"``),
# ``pl`` 0.5.0's (no marker).
type Layout = Literal["en", "pl"]

LAYOUTS: tuple[Layout, ...] = ("en", "pl")
# The manifest's member that marks a project in the English names, and its
# one value (E15).
LAYOUT_MEMBER = "layout"
LAYOUT_EN = "en"


@dataclass(frozen=True, slots=True)
class FolderNames:
    """The names of a project's folders in one layout.

    Attributes
    ----------
    areas : str
        The folder of the area files, in the project directory.
    exports : str
        The folder of the exports and their ZIPs, in the project directory.
    data : str
        The default data folder, in the project directory (a folder of
        ``own_data_dirs`` keeps the name a person gave it).
    snapshots : str
        The folder of the snapshots, in the data folder.
    snapshot_file : str
        A snapshot's document (``archiwista-snapshot/1``) in its directory.
    """

    areas: str
    exports: str
    data: str
    snapshots: str
    snapshot_file: str


ENGLISH = FolderNames("areas", "exports", "data", ".versions", "snapshot.json")
POLISH = FolderNames("obszary", "eksport", "dane", ".wersje", "migawka.json")
# Every name of a folder or a document that is read, the English one first.
AREA_FOLDERS = (ENGLISH.areas, POLISH.areas)
SNAPSHOT_FOLDERS = (ENGLISH.snapshots, POLISH.snapshots)
SNAPSHOT_FILES = (ENGLISH.snapshot_file, POLISH.snapshot_file)


def folder_names(layout: Layout) -> FolderNames:
    """Return the folder names of a layout."""
    return ENGLISH if layout == "en" else POLISH


def other_layout(layout: Layout) -> Layout:
    """Return the other layout: the names a project of ``layout`` also reads."""
    return "pl" if layout == "en" else "en"


def layout_of(marker: object) -> Layout:
    """Return the layout of a manifest's member ``layout``: ``en`` or, absent, ``pl``.

    Any other value is the reader's to refuse (``parse_document``); here it
    counts as absent.
    """
    return "en" if marker == LAYOUT_EN else "pl"


def default_data_dir(project: Path, layout: Layout) -> Path:
    """Return a project's default data folder (A-ADR-027 decision 8, E9).

    The folder of the project's names when it exists, else the other
    layout's when that exists, else the project's (which is then
    ``missing``). With both present the project's own is used; ``archiwista
    doctor`` and ``project-migrate --check`` report the other.

    Parameters
    ----------
    project : Path
        The project directory after ``realpath`` (``access_key``).
    layout : {"en", "pl"}
        The project's layout.
    """
    own = project / folder_names(layout).data
    other = project / folder_names(other_layout(layout)).data
    if not os.path.lexists(own) and os.path.lexists(other):
        return other
    return own

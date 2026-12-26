"""``archiwista version list-pinned``: what the projects pin (A-ADR-072).

Every data version the projects of the project directories pin, once, by store
and dataset, for a script that copies a store or removes old versions: these stay
beside the current versions the producer lists (``obserwator store versions``).
It is read from the project files at that moment, as the owner of the
installation, so every project counts whoever may see it; there is no route for
it, because a list of the projects one account sees would be short. A project
that cannot be read refuses the whole list (``data_error``,
``projects_unreadable``), and so do settings without a project directory
(``no_project_dirs``). ``--json`` prints ``PinnedVersions``, without it the
versions stand under their store and dataset. Nothing uses the network, and no
project file, store or state database is opened for writing.
"""

import argparse
from datetime import datetime
from itertools import groupby
from pathlib import PurePosixPath
from typing import Self, TextIO

from pydantic import BaseModel, Field

from archiwista.command_line import Commands
from archiwista.config import AppPaths, SettingsValidationError
from archiwista.default_store import load_settings
from archiwista.error_document import describe, exception_problem, refuse
from archiwista.errors import ArchiwistaError
from archiwista.index import IndexQueries, IndexUnsupportedError
from archiwista.messages import message, with_detail
from archiwista.services.pinned_versions import (
    PinnedVersionList,
    PinnedVersionUse,
    pinned_versions,
)
from archiwista.sources.registry import PluginRegistry

COMMANDS = frozenset({"version list-pinned"})


class PinningProjectItem(BaseModel):
    """A project that pins a version."""

    id: str | None = Field(
        description="The stable `id` of the project file; null while it has none."
    )
    name: str
    path: str = Field(description="The project directory.")


class PinnedVersionItem(BaseModel):
    """A pinned version; ``version`` and ``file`` as Obserwator's current ones."""

    store: str | None = Field(
        description="The configured store; null when the project names another one."
    )
    root: str | None = Field(
        description="The producer's directory of that store `version` lies in."
    )
    producer: str
    dataset: str | None = Field(
        description="The dataset's key; null when the index does not hold the version."
    )
    version: str = Field(description="The version's directory relative to `root`.")
    file: str = Field(description="The name of the version's file in that directory.")
    sha256: str
    size_bytes: int
    projects: list[PinningProjectItem]

    @classmethod
    def of(cls, item: PinnedVersionUse) -> Self:
        """Return the model of a version and the projects that pin it."""
        path = PurePosixPath(item.pin.version)
        return cls(
            store=item.store,
            root=None if item.root is None else str(item.root),
            producer=item.pin.producer,
            dataset=item.dataset,
            version=path.parent.as_posix(),
            file=path.name,
            sha256=item.pin.sha256,
            size_bytes=item.pin.size_bytes,
            projects=[
                PinningProjectItem(
                    id=project.id, name=project.name, path=str(project.path)
                )
                for project in item.projects
            ],
        )


class PinnedVersions(BaseModel):
    """Every version the projects pin, by store, producer, dataset and path."""

    listed_at: datetime = Field(
        description="When the project files began to be read, UTC, whole seconds.",
        examples=["2026-12-25T06:30:00Z"],
    )
    projects: int = Field(
        description="The projects read, those that pin nothing included."
    )
    items: list[PinnedVersionItem]

    @classmethod
    def of(cls, found: PinnedVersionList) -> Self:
        """Return the model of the list."""
        return cls(
            listed_at=found.listed_at,
            projects=found.projects,
            items=[PinnedVersionItem.of(item) for item in found.versions],
        )


def add_commands(commands: Commands) -> None:
    """Add ``version list-pinned`` to the commands of ``archiwista``."""
    commands.add(
        "version list-pinned",
        "cli.pinned_versions_help",
        "version list-pinned --json",
    )


def main(
    args: argparse.Namespace,
    paths: AppPaths,
    registry: PluginRegistry,
    out: TextIO,
    err: TextIO,
) -> int:
    """Run ``version list-pinned``: ``0`` with the list, else the refusal's code."""
    try:
        settings = load_settings(paths, registry)
        queries = IndexQueries(paths.index_file)
    except (SettingsValidationError, IndexUnsupportedError) as error:
        return refuse(
            exception_problem(
                error, with_detail(message("cli.pinned_versions_failed"), str(error))
            ),
            err,
        )
    with queries:
        try:
            listed = PinnedVersions.of(pinned_versions(settings, queries))
        except ArchiwistaError as error:
            return refuse(describe(error), err)
    out.write((listed.model_dump_json() if args.json else _text(listed)) + "\n")
    return 0


def _text(listed: PinnedVersions) -> str:
    """Return the versions under their store and dataset, then how many."""
    lines: list[str] = []
    for (store, producer, dataset), items in groupby(
        listed.items, key=lambda item: (item.store, item.producer, item.dataset)
    ):
        lines.append(
            message(
                "cli.pinned_versions_group",
                store=store or message("cli.pinned_versions_no_store"),
                producer=producer,
                dataset=dataset or message("cli.pinned_versions_no_dataset"),
            )
        )
        lines += [
            message(
                "cli.pinned_versions_line",
                version=item.version,
                file=item.file,
                projects=", ".join(project.name for project in item.projects),
            )
            for item in items
        ]
    lines.append(
        message(
            "cli.pinned_versions_count",
            versions=len(listed.items),
            projects=listed.projects,
        )
    )
    return "\n".join(lines)

"""The trees ``catchments/`` and ``profiles/`` of Obserwator's data root in the index.

A scan of a copy of the store of ``tests/fixtures/obserwator_trees.py`` (built
offline: the ``complete`` store with Obserwator's catchments, its ADR-037, and a
month of Copernicus Marine's profiles as its ADR-047 writes them) reads both
trees in the data root, where the path rule places them (A-ADR-063): the
catchments are a version whose current version is asked of the data root, the
profiles what the producer says of them, and the profiles of a producer that
lists them are versions of one slot per month, of their dataset, never read as
a series. A slot the producer lists in a tree that Archiwista does not place in
that root is left out with a warning, and the pass goes on.
"""

import shutil
import sqlite3
from collections.abc import Callable, Iterator
from contextlib import closing
from dataclasses import dataclass, field
from pathlib import Path
from types import MappingProxyType

import pytest
from obserwator import iter_store

from archiwista.auth import ALL_PROJECTS
from archiwista.config import AppSettings, StoreConfig
from archiwista.index import IndexQueries, IndexWriter, ScanEvent, ScanNotice, SlotQuery
from archiwista.index.scanner import ScanMode, ScanSummary, scan_store
from archiwista.sources import CurrentVersionAdapter, SourceAdapter
from archiwista.sources.registry import load_registry
from tests.fixtures.obserwator_roots import data_root, raw_root, store_fields
from tests.fixtures.obserwator_trees import (
    CATCHMENTS,
    CATCHMENTS_KEY,
    PROFILES,
    PROFILES_DATASET,
    PROFILES_KEY,
    with_profiles,
)

STORE = "dane"

type Row = tuple[object, ...]


@dataclass
class _Env:
    """A copy of the trees store with an index that knows it."""

    root: Path
    index: Path
    adapter: SourceAdapter
    writer: IndexWriter
    queries: IndexQueries
    settings: AppSettings
    events: list[ScanEvent] = field(default_factory=list)
    asked: list[tuple[Path, str]] = field(default_factory=list)

    def scan(self, mode: ScanMode = "incremental") -> ScanSummary:
        self.events.clear()
        return scan_store(
            self.adapter,
            self.writer,
            self.settings,
            STORE,
            mode=mode,
            on_event=self.events.append,
        )

    def notices(self) -> list[ScanNotice]:
        return [event for event in self.events if isinstance(event, ScanNotice)]

    def versions(self) -> set[str]:
        """Return the path of every version the catalog lists."""
        found: set[str] = set()
        cursor = None
        while True:
            page = self.queries.slots(
                SlotQuery(versions="all", limit=200, cursor=cursor),
                visible=ALL_PROJECTS,
            )
            found.update(row.version.path for row in page.items if row.version)
            cursor = page.next_cursor
            if cursor is None:
                return found

    def issues(self) -> set[tuple[str, str]]:
        """Return ``(code, path)`` of every problem of the store."""
        return {(issue.code, issue.path) for issue in self.queries.issues(STORE)}

    def slot(self, path: str) -> Row | None:
        """Return the status, current version and segment of a slot, if indexed."""
        found = self.sql(
            "SELECT s.status, s.current_path, g.segment FROM slots s"
            " JOIN segments g ON g.id = s.segment_id WHERE s.path = ?",
            path,
        )
        return found[0] if found else None

    def sql(self, statement: str, *params: object) -> list[Row]:
        with closing(sqlite3.connect(self.index)) as connection:
            return [tuple(row) for row in connection.execute(statement, params)]


@pytest.fixture
def open_env(
    trees_store: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> Iterator[Callable[[], _Env]]:
    """Return ``open()``: a private copy of the trees store with its index.

    The adapter's ``current_version`` records the root and key of every slot
    the index asks about (``_Env.asked``).
    """
    envs: list[_Env] = []

    def open_() -> _Env:
        root = tmp_path / f"store-{len(envs)}"
        shutil.copytree(trees_store, root)
        index = tmp_path / f"index-{len(envs)}.sqlite"
        writer = IndexWriter(index)
        config = StoreConfig(id=STORE, name="Dane", **store_fields(root), kind="local")
        writer.sync_stores({STORE: config.directory_paths()})
        adapter = load_registry(cache_dir=tmp_path / "cache").adapter("obserwator")
        env = _Env(
            root,
            index,
            adapter,
            writer,
            IndexQueries(index),
            AppSettings(stores=(config,)),
        )
        assert isinstance(adapter, CurrentVersionAdapter)
        original = adapter.current_version

        def watched(root: Path, slot_key: str) -> Path | None:
            env.asked.append((root, slot_key))
            return original(root, slot_key)

        monkeypatch.setattr(adapter, "current_version", watched)
        envs.append(env)
        return env

    yield open_
    for env in envs:
        env.queries.close()
        env.writer.close()


def _produced(store: Path) -> tuple[set[str], set[tuple[str, str]]]:
    """Return the versions and the problems ``iter_store`` finds in both roots."""
    versions: set[str] = set()
    problems: set[tuple[str, str]] = set()
    for root in (raw_root(store), data_root(store)):
        for entry in iter_store(root):
            if entry.version is None:
                continue
            path = entry.version.relative_to(root).as_posix()
            if entry.kind == "problem":
                problems.add((entry.problem_code or "unknown", path))
            elif entry.kind != "observation":
                versions.add(path)
    return versions, problems


def test_scan_reads_the_catchments_in_the_data_root_and_asks_it_for_their_version(
    open_env: Callable[[], _Env],
) -> None:
    """The index holds what the producer lists in both roots, and nothing fails."""
    # Arrange
    env = open_env()
    versions, problems = _produced(env.root)
    (catchments,) = [path for path in versions if path.startswith(f"{CATCHMENTS}/")]

    # Act
    first = env.scan("full")
    again = env.scan()

    # Assert
    assert env.versions() == versions and env.issues() == problems
    assert env.slot(CATCHMENTS) == ("ok", catchments, "pl.imgw.catchments")
    assert (data_root(env.root), CATCHMENTS_KEY) in env.asked
    assert first.versions_written == len(versions)
    assert (again.versions_written, again.issues_added) == (0, 0)
    assert env.notices() == []


def test_scan_lists_the_profiles_of_a_month_as_versions_never_read_as_a_series(
    open_env: Callable[[], _Env], monkeypatch: pytest.MonkeyPatch
) -> None:
    """A producer of Obserwator's ADR-047 lists them: a slot per dataset and month."""
    # Arrange
    env = open_env()
    monkeypatch.setattr(
        "archiwista.adapter.obserwator.adapter.iter_store", with_profiles(iter_store)
    )

    # Act
    env.scan("full")
    profiles = sorted(path for path in env.versions() if path.startswith(PROFILES))
    again = env.scan()

    # Assert
    (version,) = profiles
    assert version.startswith(f"{PROFILES}/") and version.endswith("/profiles.json")
    slot = env.slot(PROFILES)
    assert slot is not None and slot[2] == PROFILES_DATASET
    assert (data_root(env.root), PROFILES_KEY) in env.asked
    assert not any(code == "unknown_entry" for code, _ in env.issues())
    assert (
        env.sql(
            "SELECT dataset FROM series_catalogs WHERE dataset = ?", PROFILES_DATASET
        )
        == []
    )
    assert (again.versions_written, again.issues_added) == (0, 0)
    assert env.notices() == []


def test_scan_leaves_out_a_tree_the_path_rule_places_elsewhere_with_a_warning(
    open_env: Callable[[], _Env], monkeypatch: pytest.MonkeyPatch
) -> None:
    """The next tree a producer adds: its slots skipped and named, the rest indexed.

    Archiwista 0.5.1 placed ``catchments/`` in the raw root, as a tree it did not
    know: the producer lists its version in the data root, where the rule of
    such an Archiwista never asks for it.
    """
    # Arrange
    env = open_env()
    versions, problems = _produced(env.root)
    monkeypatch.setattr(
        "archiwista.sources.markers.DATA_TREES",
        MappingProxyType(
            {"obserwator": frozenset({"series", "stations", "analyses", "profiles"})}
        ),
    )

    # Act
    full = env.scan("full")
    warned = env.notices()
    env.scan()

    # Assert
    kept = {path for path in versions if not path.startswith("catchments/")}
    assert kept != versions and env.versions() == kept
    assert env.issues() == problems
    assert env.slot(CATCHMENTS) is None
    assert all(key != CATCHMENTS_KEY for _, key in env.asked)
    assert [(notice.level, notice.code) for notice in warned] == [
        ("warning", "unknown_tree")
    ]
    assert str(data_root(env.root)) in str(warned[0].message)
    assert "catchments/" in str(warned[0].message)
    assert full.versions_written == len(kept)
    assert [notice.code for notice in env.notices()] == ["unknown_tree"]

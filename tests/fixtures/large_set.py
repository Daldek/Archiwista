"""A store of many small sheets and a project that pins them all as one set.

A large basin needs thousands of sheets of NMT: the Odra 24 587 at 5 m.
``make_sheet_store`` writes that many real versions (a small grid, its sidecar and its
link, as ``tests.fixtures.layer_store`` writes one), so pinning, closing, verifying and
exporting do what they do in a person's store.
"""

import itertools
from collections.abc import Iterator
from pathlib import Path

from tests.fixtures.layer_store import add_campaign
from tests.fixtures.make_store import PROJECTS_DIR, STORE_DIR
from tests.fixtures.store_marker import mark_store


def sheets() -> Iterator[str]:
    """Yield PL-1992 sheets of 1:10 000, neighbours after one another."""
    for million, hundred in itertools.product(("N-33", "N-34", "M-33"), range(1, 145)):
        parts = itertools.product("ABCD", "abcd", "1234", "1234")
        yield from (f"{million}-{hundred}-{'-'.join(part)}" for part in parts)


def make_sheet_store(base: Path, count: int) -> Path:
    """Write ``count`` sheets of NMT under ``base``; return the store's root."""
    root = base / STORE_DIR
    root.mkdir(parents=True)
    mark_store(root)
    (base / PROJECTS_DIR).mkdir()
    for number, sheet in enumerate(itertools.islice(sheets(), count)):
        add_campaign(
            root,
            sheet,
            "2024-05-12",
            str(10_000 + number),
            downloaded="2026-01-15",
            resolution="5m",
        )
    return root

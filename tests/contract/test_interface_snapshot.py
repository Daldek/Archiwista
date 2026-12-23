"""The committed interface snapshot is fresh (Nogat AGI-4.5).

``interface/`` is generated from Archiwista itself by ``scripts/generate_interface.py``
with Nogat's reference module ``scripts/nogat_interface.py``; it fails here while it
differs, naming the files: write it again with ``uv run scripts/generate_interface.py``.
"""

import importlib.util
from pathlib import Path
from types import ModuleType

import pytest

ROOT = Path(__file__).resolve().parents[2]


def _generator() -> ModuleType:
    """Load ``scripts/generate_interface.py``, which is not a package."""
    spec = importlib.util.spec_from_file_location(
        "generate_interface", ROOT / "scripts" / "generate_interface.py"
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_generate_interface_stale_finds_no_differing_file() -> None:
    """Every file of ``interface/`` is the one the generator writes.

    The snapshot holds the calls of Obserwator, so it needs the extra ``obserwator``.
    """
    pytest.importorskip("obserwator")
    stale = _generator().stale(ROOT / "interface")
    assert stale == [], (
        f"interface/ is stale: {', '.join(stale)}; "
        "run `uv run scripts/generate_interface.py`"
    )

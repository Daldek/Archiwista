"""Nogat's names of what the producers' documents hold (``vocabulary.json``).

The package keeps a copy of Nogat's vocabulary (DEV-15.6), so Archiwista has no
table of its own of the names a producer renamed.
"""

import json
from functools import cache
from importlib import resources

__all__ = ["height_system"]


def height_system(name: str | None) -> str | None:
    """Return the key of a system of heights a document names (Nogat DAT-5.2).

    Parameters
    ----------
    name : str or None
        A key (``EPSG:9651``) or the name a producer wrote before the keys
        (``PL-EVRF2007-NH``, ``N60``).

    Returns
    -------
    str or None
        The key; a name the vocabulary does not have, as it is.
    """
    return None if name is None else _height_systems().get(name, name)


@cache
def _height_systems() -> dict[str, str]:
    """Return the key of each earlier name of a system of heights."""
    source = resources.files("archiwista").joinpath("vocabulary.json")
    vocabulary = json.loads(source.read_text(encoding="utf-8"))
    return {
        old: str(system["key"])
        for system in vocabulary["height_systems"]
        for old in system["old"]
    }

"""The station providers the producers declare, with the lines of their data.

A producer's plugin names its providers and the lines their terms require
(``ProviderCatalogAdapter``, A-ADR-055): Obserwator's registry and attribution
give them, so a provider it adds (SMHI, Syke, FMI) is named and credited
without a change here. The registry hands each catalog over as it loads the
plugin (``declare``); every product of a provider's data comes after its
plugin was loaded, as the routes and commands of stations and versions ask
for the plugin first. Until then a provider is named by its id and its data
carry no lines (``archiwista.attribution``).
"""

import threading

from archiwista.sources import OriginLines, ProviderCatalog

_EMPTY = ProviderCatalog(
    names={}, origins={}, stations={}, series={}, order=(), terms_order=()
)
_lock = threading.Lock()
_declared = _EMPTY


def declare(catalog: ProviderCatalog) -> None:
    """Add a producer's providers and lines to those of the other producers.

    A later value of a key replaces the earlier one; the lines of the order
    keep their first place.
    """
    global _declared
    with _lock:
        known = _declared
        _declared = ProviderCatalog(
            names={**known.names, **catalog.names},
            origins={**known.origins, **catalog.origins},
            stations={**known.stations, **catalog.stations},
            series={**known.series, **catalog.series},
            order=tuple(dict.fromkeys((*known.order, *catalog.order))),
            terms_order=tuple(
                dict.fromkeys((*known.terms_order, *catalog.terms_order))
            ),
        )


def declared() -> ProviderCatalog:
    """Return every provider and line declared so far, as one catalog."""
    return _declared


def name(provider: str) -> str:
    """Return a provider's name for a person, or its id when none is declared.

    Obserwator names ``IMGW`` by its institute's acronym (Nogat ECO-082).
    """
    return _declared.names.get(provider, provider)


def lines(origin: str) -> OriginLines:
    """Return the lines of a declared origin; none for an origin nobody declared."""
    return _declared.origins.get(origin, OriginLines())

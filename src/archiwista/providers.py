"""The station providers the producers declare: names, lines and variables.

A producer's plugin names its providers and the lines their terms require
(``ProviderCatalogAdapter``, A-ADR-055): Obserwator's registry and attribution
give them, so a provider it adds (SMHI, Syke, FMI) is named and credited
without a change here. The catalog names the variables of the stations too.
The registry hands each catalog over as it loads the
plugin (``declare``); every product of a provider's data comes after its
plugin was loaded, as the routes and commands of stations and versions ask
for the plugin first. Until then a provider is named by its id and its data
carry no lines (``archiwista.attribution``).
"""

import threading

from archiwista.messages import current_language, label, localize, message
from archiwista.sources import OriginLines, ProviderCatalog

_EMPTY = ProviderCatalog(
    names={},
    origins={},
    stations={},
    series={},
    order=(),
    terms_order=(),
    variables={},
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
            variables={**known.variables, **catalog.variables},
        )


def declared() -> ProviderCatalog:
    """Return every provider and line declared so far, as one catalog."""
    return _declared


def name(provider: str) -> str:
    """Return a provider's name for a person, or its id when none is declared.

    Obserwator names ``IMGW`` by its institute's acronym (Nogat ECO-082).
    """
    return _declared.names.get(provider, provider)


def variable_name(variable: str, period: str | None = None) -> str:
    """Return a station variable's name for a person, in the language of the context.

    Parameters
    ----------
    variable : str
        Its id in the series index, e.g. ``Q_max``; it is the name itself when
        no producer declares one.
    period : str or None, optional
        The part of the year a characteristic is of (``winter``), named after it.
    """
    known = _declared.variables.get(variable, variable)
    if period is None:
        return localize(known, current_language())
    return message(
        "series.variable_of_period", name=known, period=label("series.period", period)
    )


def lines(origin: str) -> OriginLines:
    """Return the lines of a declared origin; none for an origin nobody declared."""
    return _declared.origins.get(origin, OriginLines())

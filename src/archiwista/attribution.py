"""The lines the data providers' terms require with every product (A-ADR-055).

Nogat's standard (DEV §20, ECO-060, ECO-065) lists them: each provider's
source line and, once its data were processed in any way, its mark of
processing; the lines of the products it is built on (PMAXTP's monograph,
CAMELS-PL's citation, GUGiK's and ČÚZK's borders); and the links to the
terms that apply, never a summary of them. The producer gives them: its
plugin declares the lines of each origin of its data and their order
(``archiwista.providers``, ``ProviderCatalog``), taken from its own registry
and attribution, so every provider it has (IMGW-PIB, ČHMÚ, PIG-PIB,
CAMELS-PL, Copernicus Marine, SMHI, Syke, FMI, …) is credited as the
producer credits it. A product names the origins of its data and ``of``
gives their lines in the standard's order, each once: ``attribution``
(DEV-20.4) and ``terms_notice`` (DEV-20.7).

A line may have values each product fills: G and Z (DEV-20.9, DEV-20.11),
which name the products and days of the state borders Obserwator checks
every position of its station catalogs against, and the lines the producer
declares with placeholders in angle brackets (PIG-PIB's W with ``<period>``
and ``<date>``, CAMELS-PL's L with its release). ``filled`` finds each in
the attribution of a version's sidecar by its fixed text and carries it as
written, in the place of its line in the order, and a filled line replaces
the line with placeholders. So a product that gives a station's place
carries the lines of the catalog it comes from (``station``), and a version
whose sidecar names them carries them too (``version``); Archiwista never
fills a value itself. G and Z are Archiwista's templates (the ``legal`` area
of the catalog), as Nogat's kit recognises them.

Archiwista shows a stored file as it is (a file of IMGW-PIB as published
carries S alone) and processes everything else: Obserwator's series and
station catalogs are processed forms, and Archiwista's labels, tables, charts,
annual extremes and hand-offs process them further. A file of Kartograf that
is as GUGiK or ČÚZK publishes it carries GO or ZO (DEV-20.18), a processed
one G or Z: a version shows its own line, an export holds both kinds of files
unchanged and so both lines, GO before G.

A mark of processing of an older product with words in parentheses after it
(„Dane ČHMÚ zostały przetworzone (…)”, before ECO-071) is the mark itself
(DEV-20.4): ``merge`` and ``version`` carry the canonical line instead, once.
"""

import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from functools import cache
from typing import Any

from archiwista import providers
from archiwista.errors import SourceStateError
from archiwista.messages import message
from archiwista.sources import (
    DataOrigin,
    DataOriginAdapter,
    OriginLines,
    ProviderCatalog,
)
from archiwista.sources.registry import PluginRegistry

# A value of G and Z while their patterns are built; no line holds it.
_HOLE = "\x00"
# What a value of a line may hold: products, a year or two, a day or two, a
# citation's authors, title or DOI.
_VALUE = r"[^()]+?"
# A placeholder of a line the producer declares, which each product fills.
_PLACEHOLDER = re.compile(r"<[a-z_]+>")


@cache
def _geodata() -> tuple[tuple[re.Pattern[str], re.Pattern[str]], ...]:
    """Return the patterns of GO with G and of ZO with Z, in the order of DEV-20.4.

    Each is the line's fixed text around any values, as Nogat's kit
    recognises the lines (``nogat-sources.js``).
    """
    values = {"products": _HOLE, "period": _HOLE, "date": _HOLE}

    def pattern(key: str) -> re.Pattern[str]:
        return _pattern(str(message(f"legal.{key}", **values)).split(_HOLE))

    return (
        (pattern("gugik_published"), pattern("gugik_source")),
        (pattern("cuzk_published"), pattern("cuzk_source")),
    )


def _pattern(parts: Sequence[str]) -> re.Pattern[str]:
    """Return the pattern of a line's fixed parts with any values between them."""
    return re.compile(_VALUE.join(re.escape(part) for part in parts))


@dataclass(frozen=True, slots=True)
class _Template:
    """A line with values: its place in the order, its pattern, its unfilled form.

    ``published``: the line of a file as published (GO, ZO), before the line of
    processed data in the same place.
    """

    place: int
    pattern: re.Pattern[str]
    unfilled: str | None
    published: bool = False


@dataclass(frozen=True, slots=True)
class _Order:
    """The places of the lines of a provider catalog (DEV-20.4, DEV-20.7)."""

    places: dict[str, int]
    templates: tuple[_Template, ...]
    terms: dict[str, int]
    # The place of a line outside the standard: after every other.
    others: int


# The order of the catalog it was built from: built again once another
# producer declares its lines.
_built: tuple[ProviderCatalog, _Order] | None = None


def _order() -> _Order:
    """Return the order of the lines declared so far.

    The producer's lines in its order; a line with placeholders, GO, G, ZO and
    Z are patterns, those four in the place of the producer's filled G and Z
    (else after its lines).
    """
    global _built
    catalog = providers.declared()
    if _built is not None and _built[0] is catalog:
        return _built[1]
    places: dict[str, int] = {}
    templates: list[_Template] = []
    for place, line in enumerate(catalog.order):
        if _PLACEHOLDER.search(line):
            templates.append(_Template(place, _pattern(_PLACEHOLDER.split(line)), line))
        else:
            places.setdefault(line, place)
    for index, (published, processed) in enumerate(_geodata()):
        place = next(
            (at for line, at in places.items() if processed.fullmatch(line)),
            len(catalog.order) + index,
        )
        templates.append(_Template(place, published, None, published=True))
        templates.append(_Template(place, processed, None))
    found = _Order(
        places,
        tuple(templates),
        {line: place for place, line in enumerate(catalog.terms_order)},
        len(catalog.order) + len(_geodata()),
    )
    _built = (catalog, found)
    return found


@dataclass(frozen=True, slots=True)
class Attribution:
    """The lines a product carries: ``attribution``, then ``terms_notice``.

    Both are empty for a product without data of a provider whose terms are
    known (and without a sidecar's attribution).
    """

    attribution: tuple[str, ...] = ()
    terms_notice: tuple[str, ...] = ()

    def lines(self) -> tuple[str, ...]:
        """Return every line in the order a product shows them."""
        return self.attribution + self.terms_notice

    def fields(self) -> dict[str, Any]:
        """Return the ``attribution`` and ``terms_notice`` fields of an answer."""
        return {
            "attribution": list(self.attribution),
            "terms_notice": list(self.terms_notice),
        }


def of(origins: Iterable[DataOrigin | None]) -> Attribution:
    """Return the lines of a product made of data of these origins.

    ``None`` (data no provider's terms are known for) adds nothing, and so
    does an origin no producer declared.
    """
    return merge(
        _attribution(providers.lines(origin))
        for origin in origins
        if origin is not None
    )


def merge(parts: Iterable[Attribution]) -> Attribution:
    """Return the lines of a product made of several: each line once, in order.

    The lines the producers declare keep their order, a filled line the
    place of its line with placeholders, which it replaces; any other line
    (a sidecar's attribution of another producer) follows them in the order
    first seen. An older mark of processing is the canonical one.
    """
    found = list(parts)
    order = _order()
    return Attribution(
        _ordered((line for part in found for line in part.attribution), order),
        _terms((line for part in found for line in part.terms_notice), order),
    )


def filled(text: str | None) -> Attribution:
    """Return the lines with values a producer's attribution holds, each once.

    ``text`` is the attribution of a version's sidecar (``license.attribution``),
    where Obserwator joins the lines of its station catalog: each G and Z, and
    each line the producer declares with placeholders, is found by its fixed
    text and kept as written, with the producer's values. Any other text
    stays out; the version's origin gives its lines.
    """
    order = _order()
    found = (
        match.group(0)
        for template in order.templates
        for match in template.pattern.finditer(text or "")
        if match.group(0) != template.unfilled
    )
    return Attribution(_ordered(found, order))


def station(provider: str, catalog: str | None, *, positions: bool) -> Attribution:
    """Return the lines of a product that gives a station with its place.

    The lines of the station's data (``station_origin``) and the lines with
    values of the catalog it comes from: the catalog's place of a station, a
    position or the reason it has none, is checked against the state borders
    its G and Z credit.

    Parameters
    ----------
    provider : str
        The station's provider, e.g. ``IMGW``, ``CHMU``, ``SMHI``.
    catalog : str or None
        The attribution of the sidecar of the catalog version the station
        was read from; ``None`` without one.
    positions : bool
        Whether the product shows or returns the station's position.
    """
    return merge([of([station_origin(provider, positions=positions)]), filled(catalog)])


def station_origin(provider: str, *, positions: bool) -> DataOrigin | None:
    """Return the origin of a station's data in Archiwista's tables and charts.

    Parameters
    ----------
    provider : str
        The station's provider, e.g. ``IMGW``, ``CHMU``, ``SMHI``.
    positions : bool
        Whether the product shows or returns station positions, which the
        IMGW-PIB catalog takes from the hydrological service.
    """
    catalog = providers.declared()
    if positions:
        return catalog.stations.get(provider)
    return catalog.series.get(provider)


def series_origin(provider: str) -> DataOrigin | None:
    """Return the origin of a station's series values handed off as data.

    The values the producer reads, written in another format (and, for
    annual maxima, found in the half-year characteristics).
    """
    return providers.declared().series.get(provider)


def version(origin: DataOrigin | None, sidecar: str | None) -> Attribution:
    """Return the lines of a stored version shown or copied as it is.

    The lines of its origin with the lines with values its sidecar names (a
    station catalog's G and Z, PIG-PIB's W, CAMELS-PL's L); without an
    origin, the attribution its sidecar gives (a producer whose providers'
    terms Archiwista does not know), an older mark of processing as the
    canonical one.
    """
    if origin is not None:
        return merge([of([origin]), filled(sidecar)])
    lines = [line.strip() for line in (sidecar or "").splitlines()]
    return Attribution(tuple(_canonical(line, _order()) for line in lines if line))


def text(attribution: Sequence[str], terms_notice: Sequence[str]) -> list[str]:
    """Return an answer's lines for a person on the command line.

    A title, then every line as it is (Polish in either language); nothing
    when the answer has none.
    """
    lines = [*attribution, *terms_notice]
    if not lines:
        return []
    return [str(message("cli.provider_lines")), *(f"  {line}" for line in lines)]


class Origins:
    """The origin of versions' data, by each producer's ``DataOriginAdapter``."""

    def __init__(self, registry: PluginRegistry) -> None:
        self._registry = registry
        self._adapters: dict[str, DataOriginAdapter | None] = {}

    def of(self, producer: str, path: str, segment: str | None) -> DataOrigin | None:
        """Return the origin of a version, ``None`` when its producer names none.

        A producer that is not available names none.
        """
        if producer not in self._adapters:
            try:
                found = self._registry.adapter(producer)
            except SourceStateError:
                found = None
            self._adapters[producer] = (
                found if isinstance(found, DataOriginAdapter) else None
            )
        adapter = self._adapters[producer]
        return None if adapter is None else adapter.data_origin(path, segment)


def _attribution(lines: OriginLines) -> Attribution:
    return Attribution(lines.attribution, lines.terms_notice)


def _canonical(line: str, order: _Order) -> str:
    """Return the line, or the mark of processing an older product wrote.

    The older line is a declared line with words in parentheses after it,
    which named what was done (ČHMÚ's CP before Nogat ECO-071).
    """
    if not line.endswith(")") or "\n" in line:
        return line
    start = line.find(" (")
    while start != -1:
        if line[:start] in order.places:
            return line[:start]
        start = line.find(" (", start + 1)
    return line


def _ordered(lines: Iterable[str], order: _Order) -> tuple[str, ...]:
    """Return the attribution lines once each, in the order of DEV-20.4.

    An older mark of processing counts as the canonical one, and a line with
    placeholders gives way to a filled one. The declared lines come first,
    each line with values in the place of its pattern, then any other line in
    the order first seen.
    """
    given = dict.fromkeys(_canonical(line, order) for line in lines)
    for template in order.templates:
        unfilled = template.unfilled
        if (
            unfilled is not None
            and unfilled in given
            and any(
                line != unfilled and template.pattern.fullmatch(line) for line in given
            )
        ):
            del given[unfilled]

    def place(line: str) -> tuple[int, bool]:
        if line in order.places:
            return order.places[line], True
        matched = (
            (template.place, not template.published)
            for template in order.templates
            if template.pattern.fullmatch(line)
        )
        return next(matched, (order.others, True))

    return tuple(sorted(given, key=place))


def _terms(lines: Iterable[str], order: _Order) -> tuple[str, ...]:
    """Return the terms lines once each, in the order of DEV-20.7, others after."""
    last = len(order.terms)
    return tuple(
        sorted(dict.fromkeys(lines), key=lambda line: order.terms.get(line, last))
    )

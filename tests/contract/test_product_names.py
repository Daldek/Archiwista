"""Every product of the installed producers has an English name and a Polish one.

The one table is ``archiwista.messages.product``. The products are those the producers'
own lists name: a product a producer adds fails here until it has both names, and no
view shows its key or the English name of a dataset instead. Obserwator is an optional
extra: without it Kartograf's products alone are checked.
"""

from collections.abc import Callable

import kartograf
import pytest

from archiwista.product_names import product_name

# Written by Kartograf, but of no list of its sources: computed from SoilGrids.
COMPUTED = {"hsg"}
# The trees Obserwator builds beside its datasets.
BUILT = {"stations", "analyses"}
LISTING = " list-sources"


def kartograf_products() -> set[str]:
    """Return the products of every group of Kartograf's sources."""
    commands = [command.name for command in kartograf.list_commands().commands]
    groups = [name.removesuffix(LISTING) for name in commands if name.endswith(LISTING)]
    listed = [kartograf.list_sources(group=group).sources for group in groups]
    return COMPUTED | {source.product for sources in listed for source in sources}


def obserwator_products() -> set[str]:
    """Return the families of Obserwator's datasets, as the index keys them."""
    obserwator = pytest.importorskip("obserwator")
    return BUILT | {item.kind or item.slug for item in obserwator.datasets()}


@pytest.mark.parametrize(
    ("producer", "listed"),
    [("kartograf", kartograf_products), ("obserwator", obserwator_products)],
    ids=["kartograf", "obserwator"],
)
def test_every_product_of_a_producer_has_both_names(
    producer: str, listed: Callable[[], set[str]]
) -> None:
    """None is missing, and the Polish name is not the English one."""
    products = listed()
    english = {item: product_name(producer, item, "en") for item in sorted(products)}
    polish = {item: product_name(producer, item, "pl") for item in sorted(products)}

    assert len(products) > len(BUILT)
    assert [item for item in english if not english[item] or not polish[item]] == []
    assert [item for item in english if english[item] == polish[item]] == []


def test_no_two_products_share_a_name() -> None:
    """A person tells the products of both producers apart by their names."""
    names = [
        product_name(producer, product, "pl")
        for producer, products in (
            ("kartograf", kartograf_products()),
            ("obserwator", obserwator_products()),
        )
        for product in products
    ]

    assert len(names) == len(set(names))

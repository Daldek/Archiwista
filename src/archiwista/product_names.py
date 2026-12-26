"""The names of the producers' products and variants for people, in both languages.

The one table is the catalog ``archiwista.messages.product``. Nothing here asks a
producer or reads a disk.
"""

import re

from archiwista.messages import Lang, lookup

_SEPARATOR = " · "
_NOT_KEY = re.compile(r"[^a-z0-9]+")
_DEPTH = re.compile(r"(\d+)-(\d+)cm")


def product_name(
    producer: str, product: str | None, lang: Lang | None = None
) -> str | None:
    """Return the name of a producer's product; ``None`` for one the table lacks.

    Parameters
    ----------
    producer : str
        Producer id, e.g. ``kartograf``.
    product : str or None
        Product key, e.g. ``true-orto``; ``None`` (a segment that is not
        recognised) has no name.
    lang : {"en", "pl"} or None, optional
        Language of the name; the language of the running context by default.
    """
    if product is None:
        return None
    return lookup(f"product.{producer}_{_word(product)}", "", lang) or None


def variant_words(name: str, lang: Lang | None = None) -> str:
    """Return a segment's name with the words of its variant in one language.

    ``name`` is ``<dataset> · <word> · <word>``: a word of the table (``clay``,
    ``least-permeable``) is replaced by its text, a depth ``0-5cm`` is ``0–5 cm``, any
    other word and the dataset stay.
    """
    dataset, *words = name.split(_SEPARATOR)
    shown = [
        lookup(f"product.variant_{_word(word)}", _DEPTH.sub(r"\1–\2 cm", word), lang)
        for word in words
    ]
    return _SEPARATOR.join([dataset, *shown])


def _word(text: str) -> str:
    """Return a key's part for a producer's word: ``true-orto`` is ``true_orto``."""
    return _NOT_KEY.sub("_", text.lower())

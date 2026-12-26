"""Every variable of Obserwator's stations is named for a person in both languages.

The names are Obserwator's (``label`` of ``list_variables``): a variable without one
would show its id on the page (``variable_name`` of ``archiwista.providers``).
"""

from archiwista import providers
from archiwista.messages import language
from archiwista.sources.registry import load_registry


def test_every_variable_has_an_english_name_and_a_polish_one() -> None:
    """The Polish one is neither the id nor the English one; no two share a name."""
    load_registry().adapter("obserwator")
    variables = sorted(providers.declared().variables)
    names = {}
    for lang in ("en", "pl"):
        with language(lang):
            names[lang] = [providers.variable_name(item) for item in variables]

    assert {"Q", "Q_max", "Tmin", "snow_cover", "H_asl"} <= set(variables)
    for shown in names.values():
        assert len(set(shown)) == len(shown)
    assert set(names["pl"]).isdisjoint({*names["en"], *variables})


def test_a_characteristic_is_named_with_its_part_of_the_year() -> None:
    """The half-years of one characteristic are told apart."""
    load_registry().adapter("obserwator")

    with language("pl"):
        winter = providers.variable_name("Q_max", "winter")
        summer = providers.variable_name("Q_max", "summer")

    assert winter == "największy przepływ, półrocze zimowe"
    assert summer == "największy przepływ, półrocze letnie"

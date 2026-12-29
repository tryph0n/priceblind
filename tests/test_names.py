"""A sentence is judged for the product that it names."""

import pytest

from priceblind.assistant import Conversation
from priceblind.cli import DEMO
from priceblind.demo import recorded
from priceblind.names import Names
from priceblind.shop import Shop
from tests.conftest import ScriptedModel

TITLES = {
    "P1": "French press 1 L",
    "P2": "Steel French press 1 L",
    "P3": "Tamper 51 mm",
    "P4": "Tamper 51 mm",
    "P5": "Kettle",
    "P6": "Barista’s scale",
    "P7": "Red kettle",
    "P8": "Kettle descaler",
    "P10": "Kettle for the hob",
}
DRILLS = ("search_products", {"words": "drill", "order": "cheapest_first"})  # P1 Old, P2 Corded, P3 Cordless


@pytest.mark.parametrize(
    "sentence, mixed_up",
    [
        ("The French press 1 L [P1] is light.", False),
        ("The French press 1 L [P2] is light.", True),
        ("The FRENCH press 1\u00a0L (reference P2) is light.", True),
        ("The Barista's scale [P1] is light.", True),
        ("[P2]: the French press 1 L.", True),
        ("The French press 1 L is also in steel [P2].", True),
        ("The French press 1 L is light, a press for two [P2]!", True),
        ("The French press 1 L is light, but it has no steel [P2].", True),
        ("The French press 1 L is light, and steel free [P2].", True),
        ("The French press 1 L is sold out, but we have the steel one [P2].", False),
        ("The French press 1 L is lighter than [P2] by far.", False),
        ("The Tamper 51 mm [P3], not the 58 mm one [P1].", False),
        ("The French press 1 L [P1] and the Tamper 51 mm [P3].", False),
        ("The French press 1 L [P3] and the Tamper 51 mm [P1].", True),
        ("The French press 1 L and the Tamper 51 mm (P1 and P3).", False),
        ("The Steel French press 1 L [P2] is light.", False),
        ("The Steel French press 1 L [P1] is light.", True),
        ("The Red kettle descaler [P8] is light.", False),
        ("The Tamper 51 mm [P4] is light.", False),
        ("The Kettle [P1] is light.", False),
        ("The Tamper 51 mm [P9] is light.", False),
        ("The French press 1 L is light, great for the morning [P10].", True),
    ],
    ids=[
        "its own reference",
        "another reference just after the name",
        "a no-break space, capitals, and the reference in words",
        "the other apostrophe",
        "another reference as the first word",
        "another reference as the last word, with no new part before it",
        "another reference after a new part, with words of both titles only",
        "another reference after a new part that denies",
        "another reference after a new part that says free",
        "another reference after a new part with a word of its own title",
        "another reference in the middle, away from the name",
        "a short name with its reference",
        "two names, each with its reference",
        "two names, each with the reference of the other",
        "two names, then their references together",
        "a title that holds another one",
        "a title that holds another one, with the reference of this one",
        "two titles that share a word: the longest counts",
        "the second of two products with the same title",
        "a title of one word",
        "a sign that is no reference",
        "another reference after a new part, with only small words of its title",
    ],
)
def test_a_name_with_the_reference_of_another_product_is_seen(sentence, mixed_up):
    assert Names(TITLES).is_mixed_up(sentence, set(TITLES)) is mixed_up


@pytest.mark.parametrize("claim", ["is the cheapest", "is sold out"], ids=["on the price", "on anything else"])
def test_a_sentence_with_the_name_of_one_product_and_the_reference_of_another_is_removed(talk, claim):
    """With the sentence that goes on about it: nobody can tell which product "it" is."""
    answer, _ = talk("A drill?", DRILLS, f"The Corded drill [P1] {claim}. It is light. The [P3] has a battery.")
    assert answer["text"] == "The has a battery."


@pytest.mark.parametrize(
    "after, stays",
    [
        ("This Old drill is the cheapest.", True),
        ("This Corded drill is the cheapest.", False),
        ("The Corded drill is the cheapest.", False),
        ("It is the cheapest, but the Corded drill is stronger.", True),
        ("It is the cheapest, but the Corded drill is the cheapest with a cable.", False),
        ("Cette Corded drill est la moins chère.", False),
        ("Il y a la Corded drill, la moins chère.", False),
        ("Il y a ici le modèle le moins cher.", False),
        ("Il n’y a pas plus léger, et c’est le moins cher.", False),
    ],
    ids=[
        "the product before",
        "another product after a pronoun",
        "another product with no pronoun",
        "another product in the next clause",
        "another product called the cheapest in the next clause",
        "another product after a pronoun, in French",
        "another product after il y a",
        "il y a with no name",
        "il n’y a with no name",
    ],
)
def test_after_the_cheapest_product_only_this_one_is_called_the_cheapest(talk, after, stays):
    answer, _ = talk("Cheapest drill?", DRILLS, f"The Old drill [P1] is sold out. {after}")
    assert answer["text"] == "The Old drill is sold out." + (f" {after}" if stays else "")


def test_what_il_y_a_brings_in_is_not_the_cheapest_product_of_before(talk):
    answer, _ = talk(
        "Cheapest drill?", DRILLS, "The Old drill [P1] is light. Il y a la filaire. Elle est la moins chère."
    )
    assert answer["text"] == "The Old drill is light. Il y a la filaire."


def test_il_y_a_does_not_bring_a_product_too_dear_into_the_budget(shop):
    """The Cordless drill comes from the first question: the budget was never checked for it."""
    model = ScriptedModel(
        DRILLS,
        "Look.",
        ("search_products", {"words": "drill", "max_price": 100}),
        "The Cordless drill 18V [P3] is light. Il y a deux batteries. Elle est dans votre budget.",
    )
    conversation = Conversation(shop, model)
    conversation.ask("A drill?")
    text = conversation.ask("And under 100 €?")["text"]
    assert "Il y a deux batteries." in text and "dans votre budget" not in text


def test_a_recorded_answer_with_a_full_name_and_a_short_one_stays_whole():
    question = "How much for the Steel Mill hand grinder and 1 kg of Colombia beans?"
    answer = Conversation(Shop(DEMO), recorded.ask).ask(question)
    assert answer["text"].startswith("The Steel Mill hand grinder and 1 kg of Colombia Huila beans are both in stock.")

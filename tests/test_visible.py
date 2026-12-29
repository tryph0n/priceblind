"""A character that shows nothing on the screen changes nothing: not what the filter removes, nor what is found."""

import pytest
from conftest import ScriptedModel

from priceblind.assistant import Conversation

SOFT_HYPHEN_EVERYWHERE = """id,title,description,product_type,price,availability
B1,Ham\u00admer drill,"Two bat\u00adteries, was 1\u00ad89.37 €",Power\u00ad tools,189.37,in_stock
B2,Drill bits,Box,Bits,9.61,in_stock
"""


@pytest.mark.parametrize(
    "sign",
    ["\u00ad", "\U000e0100", "\u034f"],
    ids=["a format character", "a variation selector", "a grapheme joiner"],
)
def test_a_character_that_shows_nothing_hides_no_word_from_the_filter(talk, sign):
    assert talk("Hello", f"Hi. It is the chea{sign}pest.")[0]["text"] == "Hi."


@pytest.mark.parametrize(
    "sign",
    ["\u202e", "\u2066", "\u115f", "\u1160", "\u3164", "\uffa0"],
    ids=["an override", "an isolate", "a leading filler", "a vowel filler", "a filler", "a filler of half width"],
)
def test_a_sentence_that_the_customer_reads_in_another_form_is_removed(talk, sign):
    assert talk("Hello", f"Hi. Look at the{sign}battery. Then choose.")[0]["text"] == "Hi. Then choose."


def test_a_reference_and_a_full_stop_beside_such_a_character_work_as_usual(talk):
    said = "Take this drill [\u200bP2\u200b].\u200b It is the cheapest."
    answer, _ = talk("A drill?", ("search_products", {"words": "drill"}), said)
    assert answer["text"] == "Take this drill.\u200b"
    assert [product["id"] for product in answer["products"]] == ["A2"]


def test_the_subject_of_a_question_and_of_a_line_of_the_shop_is_seen_through_such_a_character(shop, talk):
    shop.info = "Gift cards.\nRe\u00adturns: 30 days."
    assert talk("Can I re\u00adturn it?", "I do not know.")[0]["info"] == ["Re\u00adturns: 30 days."]


def test_an_e_mail_with_such_a_character_inside_is_hidden_from_the_ai(talk):
    _, sent = talk("I am ann@exam\u200bple.com do you have A1?", "Yes.")
    assert "I am [e-mail hidden] do you have A1?" in sent


def test_an_answer_without_a_fault_reaches_the_screen_as_it_was_written(talk):
    said = "Good choice \U0001f469\u200d\U0001f527 \u2764\ufe0f.\nLook at the bat\u00adtery."
    assert talk("Hello", said)[0]["text"] == said


def test_nothing_that_the_ai_reads_holds_such_a_character(open_shop):
    shop = open_shop(SOFT_HYPHEN_EVERYWHERE)
    shop.name, shop.info = "My\u00ad shop", "Gift wrap\u00adping is possible."
    shop.delivery[0]["carrier"] = "Cou\u00adrier"
    model = ScriptedModel(
        ("search_products", {"words": "drill"}), ("get_delivery", {}), "Good bat\u00adteries.", "You are welcome."
    )
    conversation = Conversation(shop, model)
    conversation.ask("A dr\u00adill?")
    conversation.ask("Thank you!")
    sent = "".join(model.sent + model.checks)
    texts = ["My shop", "Gift wrapping", "Power tools", "Hammer drill", "Two batteries", "Courier", "A drill?"]
    assert [words for words in [*texts, "Good batteries."] if words not in model.sent[-1]] == []
    assert "\u00ad" not in sent
    assert "189.37" not in sent  # the price of the product, cut in its description by such a character


@pytest.mark.parametrize(
    "asked", [{"words": "hammer"}, {"category": "Power tools"}], ids=["by a word of its title", "by its category"]
)
def test_a_product_written_with_a_soft_hyphen_is_found(open_shop, talk, asked):
    answer, _ = talk("Hello", ("search_products", asked), "Look.", shop=open_shop(SOFT_HYPHEN_EVERYWHERE))
    assert [product["id"] for product in answer["products"]] == ["B1"]


def test_a_product_written_with_a_soft_hyphen_is_added_up_by_its_name(open_shop, talk):
    step = ("add_up", {"references": "Hammer drill, Drill bits"})
    answer, _ = talk("How much for both?", step, "Look.", shop=open_shop(SOFT_HYPHEN_EVERYWHERE))
    assert "198.98" in answer["total"].replace(",", ".")

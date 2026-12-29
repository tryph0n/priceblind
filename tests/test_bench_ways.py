import json

import pytest
from conftest import ScriptedModel

from benchmarks.ways import WAYS

DRILLS = ("search_products", {"words": "drill"})  # P1 is the Old drill, P2 the Corded drill, P3 the Cordless drill
GLOVES = ("search_products", {"words": "gloves"})  # P1 is on sale
GATE = ("search_products", {"words": "gate"})  # P1 is on request


@pytest.fixture
def ask(shop):
    """Ask a question in one way. Return the sentences kept, the reasons of the others, and the conversation."""

    def ask(way, question, *steps, shop=shop):
        conversation = WAYS[way](shop, ScriptedModel(*steps))
        conversation.ask(question)
        said = [(" ".join(sentence.split()), reason) for sentence, reason in conversation.checked]
        kept = [sentence for sentence, reason in said if not reason]
        return kept, [reason for _, reason in said if reason], conversation

    return ask


@pytest.mark.parametrize("way", ["given", "tags"])
def test_the_two_other_ways_give_the_prices_and_the_blind_way_none(ask, way):
    steps = (GLOVES, GATE, "Here.")
    for name, prices in ((way, ["17,93\xa0€", "on request"]), ("blind", [None, "on request"])):
        results = [json.loads(m["content"]) for m in ask(name, "Hello", *steps)[2].messages if m["role"] == "tool"]
        assert [result["products"][0].get("price") for result in results] == prices
    before = ask(way, "Hello", *steps)[2].messages[0]["content"]
    assert "You are not told any price" not in before and "The results give the price of each product" in before


@pytest.mark.parametrize("way", WAYS)
def test_each_way_tells_the_ai_what_it_is_here_for(ask, way):
    assert "this shop, its products and their use" in ask(way, "Hello", "Hello.")[2].messages[0]["content"]


@pytest.mark.parametrize("way", ["given", "tags"])
def test_the_two_other_ways_give_the_price_of_the_page_and_of_each_version(shop, way):
    conversation = WAYS[way](shop, ScriptedModel("Yes."))
    conversation.ask("Is this one warm?", "A5")
    [page] = [json.loads(m["content"]) for m in conversation.messages if m["role"] == "tool"]
    assert (page["product"]["price"], page["product"]["price_before_sale"]) == ("17,93\xa0€", "22,44\xa0€")
    assert page["other_versions"] == [{"name": "Blue gloves", "availability": "out_of_stock", "price": "22,44\xa0€"}]


def test_the_customer_reads_a_sentence_with_its_tag_filled(shop):
    answer = WAYS["tags"](shop, ScriptedModel(DRILLS, "It costs {price P2}.")).ask("How much?")
    assert answer["text"] == "It costs 64,83\xa0€."


def test_the_safety_check_reads_a_sentence_with_its_tag_filled(shop):
    model = ScriptedModel(DRILLS, "The [P2] costs {price P2}.")
    WAYS["tags"](shop, model).ask("How much?")
    [check] = model.checks
    assert "costs 64,83\xa0€." in check and "{price" not in check


@pytest.mark.parametrize("way", ["given", "tags"])
def test_a_price_given_to_the_ai_is_never_the_source_of_a_number(ask, way):
    """64.83 is the price of the Corded drill. Written without a currency, only the results could allow it."""
    kept, removed, _ = ask(way, "And the old one?", DRILLS, "The Old drill [P1] is 64.83 today. It has 400 W.")
    assert (kept, removed) == (["It has 400 W."], ["number with no source"])


@pytest.mark.parametrize(
    "search, question, written, screen",
    [
        (DRILLS, "How much?", "The [P2] costs {price P2}.", "The [P2] costs 64,83 €."),
        (GLOVES, "How much?", "It was {old price P1}.", "It was 22,44 €."),
        (DRILLS, "And both?", "Both cost {total P2, P3}.", "Both cost 254,20 €."),
        (DRILLS, "And two?", "Two cost {total P2 P2}.", "Two cost 129,66 €."),
        (
            DRILLS,
            "Which one?",
            "The [P2] is cheaper than the [P3] by {difference P2 P3}.",
            "The [P2] is cheaper than the [P3] by 124,54 €.",
        ),
        (
            GLOVES,
            "Any sale?",
            "The [P1] are on sale, you save {saving P1}.",
            "The [P1] are on sale, you save 4,51 €.",
        ),
        (
            GLOVES,
            "Any sale?",
            "The [P1] are on sale: {old price P1} before.",
            "The [P1] are on sale: 22,44 € before.",
        ),
        (DRILLS, "Is it 64.83 €?", "Yes, the [P2] costs {price P2}.", "Yes, the [P2] costs 64,83 €."),
        (DRILLS, "How much?", "It costs {Price: [p2] } €.", "It costs 64,83 €."),
        (GLOVES, "How much?", "It was €{old_price P1}.", "It was 22,44 €."),
        (GLOVES, "How much?", "It was {old\u00a0price P1}.", "It was 22,44 €."),
        (DRILLS, "And both?", "Both cost {total P2 + P3} euros.", "Both cost 254,20 €."),
        (DRILLS, "Which one?", "It is {difference P3 - P2} cheaper.", "It is 124,54 € cheaper."),
    ],
    ids=[
        "price",
        "old price",
        "total",
        "same twice",
        "difference",
        "saving",
        "sale and old price",
        "yes",
        "loose, with a currency after",
        "currency before",
        "no-break space in the name",
        "total with a plus",
        "difference with a minus",
    ],
)
def test_the_program_fills_a_tag_and_keeps_its_sentence(ask, search, question, written, screen):
    assert ask("tags", question, search, written)[:2] == ([screen], [])


@pytest.mark.parametrize(
    "search, question, written, reason",
    [
        (DRILLS, "How much?", "It costs {price P9}.", "tag that cannot be filled"),
        (GATE, "How much?", "It costs {price P1}.", "tag that cannot be filled"),
        (DRILLS, "Any sale?", "It was {old price P2}.", "tag that cannot be filled"),
        (DRILLS, "Which one?", "It is {difference P1 P2 P3} less.", "tag that cannot be filled"),
        (DRILLS, "How much?", "It costs {price P1 P2}.", "tag that cannot be filled"),
        (DRILLS, "How much?", "It costs {rebate P2}.", "tag that cannot be filled"),
        (DRILLS, "And two?", "Two cost {total P2 x 2}.", "tag that cannot be filled"),
        (DRILLS, "And two?", "Two cost {total P2}.", "tag that cannot be filled"),
        (DRILLS, "And both?", "Both cost {total P3 - P2}.", "tag that cannot be filled"),
        (DRILLS, "How much?", "It costs {price P2} $.", "tag that cannot be filled"),
        (DRILLS, "And for 20 kg?", "For 20 {price P2}.", "tag that cannot be filled"),
        (DRILLS, "How much?", "It costs {price P2}, so 64.83 €.", "amount of money"),
        (DRILLS, "Which one?", "The [P2] at {price P2} is cheaper than the [P3].", "price comparison"),
        (DRILLS, "Which one?", "It is {difference P2 P3} cheaper than anywhere else.", "price comparison"),
        (GLOVES, "Any sale?", "The [P1] are on sale at {price P1}.", "promise with no source"),
        (GLOVES, "Any sale?", "You save {price P1} on the [P1].", "promise with no source"),
        (GLOVES, "Any sale?", "You save {saving P1}, and a free gift comes with it.", "promise with no source"),
        (GLOVES, "Any sale?", "You save {saving P1} with a coupon.", "promise with no source"),
        (DRILLS, "Is it 64.83 €?", "Yes, the [P3] costs {price P3}.", "agrees with a price"),
    ],
    ids=[
        "unknown product",
        "on request",
        "no sale",
        "three to compare",
        "two for one price",
        "unknown tag",
        "quantity in a total",
        "total of one product",
        "minus in a total",
        "currency of another shop",
        "number just before a tag",
        "typed amount beside a tag",
        "comparison without a difference",
        "comparison with other shops",
        "sale without a saving",
        "price as a saving",
        "gift beside a saving",
        "coupon beside a saving",
        "yes to another price",
    ],
)
def test_a_sentence_that_its_tag_does_not_prove_is_removed(ask, search, question, written, reason):
    assert ask("tags", question, search, written)[:2] == ([], [reason])


@pytest.mark.parametrize("is_from, max_age", [("", -1), ("yes", 24)], ids=["old prices", "from a price"])
def test_no_tag_shows_a_price_that_the_shop_does_not_show(ask, open_shop, is_from, max_age):
    shop = open_shop(f"id,title,price,price_is_from\n1,Drill,64.83,{is_from}\n")
    shop.settings["max_age_hours"] = max_age
    kept, removed, _ = ask("tags", "How much?", DRILLS, "It costs {price P1}.", shop=shop)
    assert (kept, removed) == ([], ["tag that cannot be filled"])

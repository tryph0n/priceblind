import contextlib
import copy
import json
import os
import re
from datetime import UTC, datetime
from decimal import Decimal
from types import SimpleNamespace

import pytest
from conftest import CATALOG, SETTINGS, ScriptedModel, shop_in

from priceblind import assistant
from priceblind.assistant import NAMED, RULES, Conversation
from priceblind.guard import subjects
from priceblind.shop import LABELS, Shop

AMOUNT = re.compile(r"\d+,\d\d")
CONTACT = "Call 01 99 00 12 34, Monday to Friday."
DRILL = ("search_products", {"words": "corded drill"})


def notes(answer):
    return {product["title"]: product["note"] for product in answer["products"]}


def test_the_program_names_the_cheapest_even_if_the_ai_is_wrong(talk):
    answer, _ = talk(
        "Cheapest drill in stock?",
        ("search_products", {"words": "drill", "order": "cheapest_first", "in_stock": True}),
        "The cheapest is the Cordless drill 18V [P2].",
    )
    assert (
        answer["products"][0]["title"] == "Corded drill"
        and notes(answer)["Corded drill"] == "Cheapest of the 2 products compared (in stock)"
    )
    assert answer["text"] == "Here is what I found."


def test_the_only_one_in_stock_is_not_the_cheapest_of_one(talk):
    answer, _ = talk(
        "Cheapest drill under 100 €, in stock?",
        ("search_products", {"words": "drill", "category": "Drills", "max_price": 100, "order": "cheapest_first"}),
        "See below.",
    )
    assert [(card["title"], card["note"], card["compared_with"]) for card in answer["products"]] == [
        (
            "Old drill",
            "Cheapest of the 2 products compared (up to 100,00\u00a0€)",
            "Compared with: “Corded drill”",
        ),
        ("Corded drill", "", ""),
    ]


def test_the_cheapest_can_be_named_when_the_program_found_it(talk):
    answer, _ = talk(
        "Cheapest drill?",
        ("search_products", {"words": "drill", "order": "cheapest_first"}),
        "The Old drill [P1] is sold out. It is the cheapest. The cheapest in stock is the Corded drill [P2].",
    )
    assert answer["text"] == "The Old drill is sold out. It is the cheapest. The cheapest in stock is the Corded drill."
    assert notes(answer) == {
        "Old drill": "Cheapest of the 3 products compared",
        "Corded drill": "Cheapest of the 2 products compared (in stock)",
    }


def test_the_customer_reads_what_each_first_product_was_compared_with_and_the_ai_does_not(talk):
    """The second ranking, of those in stock, has its own list."""
    answer, sent = talk("Cheapest drill?", ("search_products", {"words": "drill", "order": "cheapest_first"}), "Look.")
    assert [(card["title"], card["compared_with"]) for card in answer["products"]] == [
        ("Old drill", "Compared with: “Corded drill”, “Cordless drill 18V”"),
        ("Corded drill", "Compared with: “Cordless drill 18V”"),
    ]
    assert "Compared with" not in sent


def test_the_ai_learns_that_the_first_is_the_cheapest_of_the_products_compared_only(talk):
    _, sent = talk("The cheapest?", ("search_products", {"words": "drill", "order": "cheapest_first"}), "See below.")
    first = "Cheapest of the products compared, which may not be the whole shop: Old drill [P1]."
    assert f"{first} Cheapest of them in stock: Corded drill [P2]." in sent


def test_the_ai_cannot_use_the_number_of_products_compared_as_a_figure_of_a_product(talk):
    search = ("search_products", {"words": "drill", "order": "cheapest_first"})
    answer, _ = talk("The cheapest drill?", search, "The Old drill [P1] is the cheapest. It has 3 speeds.")
    assert "Cheapest of the 3 products compared" in notes(answer).values()
    assert answer["text"] == "The Old drill is the cheapest."


def test_the_ai_reads_the_first_in_stock_when_it_comes_after_the_results(open_shop):
    """The facts name it: without its record, the AI would know neither its description nor that it has no page."""
    sold_out = "".join(f"{i},Drill {letter},,{i}.00,out_of_stock\n" for i, letter in enumerate("ABCDEF", 1))
    shop = open_shop(f"id,title,description,price,availability\n{sold_out}7,Drill G,Quiet,7.00,in_stock\n")
    model = ScriptedModel(("search_products", {"words": "drill", "order": "cheapest_first"}), "See below.")
    conversation = Conversation(shop, model)
    conversation.ask("The cheapest drill?")
    [found] = results(conversation)
    assert "Cheapest of them in stock: Drill G" in found["facts"]
    assert [(p["name"], p["description"], p["page"]) for p in found["products"][6:]] == [("Drill G", "Quiet", "none")]


def test_a_comparison_with_another_product_is_not_the_ranking(talk):
    answer, _ = talk(
        "Cheapest drill?",
        ("search_products", {"words": "drill", "order": "cheapest_first"}),
        "The Cordless drill 18V [P3] is cheaper than the Old drill [P1].",
    )
    assert answer["text"] == "Here is what I found."


def test_the_label_gives_the_limits_that_the_program_applied(talk):
    search = {"words": "drill", "order": "dearest_first", "max_price": 200, "in_stock": True}
    answer, _ = talk("The best drill in stock under 200 €?", ("search_products", search), "See below.")
    label = "Most expensive of the 2 products compared (up to 200,00\u00a0€, in stock)"
    assert notes(answer) == {"Cordless drill 18V": label}


@pytest.mark.parametrize("search", [{"words": "diamond drill"}, {"category": "Perceuses"}])
def test_nothing_is_called_the_cheapest_when_the_search_is_only_approximate(talk, search):
    answer, sent = talk("?", ("search_products", {**search, "order": "cheapest_first"}), "See below.")
    assert not any(notes(answer).values()) and "Cheapest of" not in sent


@pytest.mark.parametrize(
    "question, search",
    [
        ("A drill?", {"words": "drill", "max_price": 99}),  # a budget that the customer never gave
        ("The gate?", {"words": "gate"}),  # only one: cheapest of what?
    ],
)
def test_no_label_without_a_real_comparison(talk, question, search):
    answer, _ = talk(question, ("search_products", {**search, "order": "cheapest_first"}), "See below.")
    assert not any(notes(answer).values())


@pytest.mark.parametrize(
    "language, order, label",
    [
        ("en", "cheapest_first", "Cheapest of the 2 products compared"),
        ("fr", "dearest_first", "Le plus cher des 2 produits comparés"),
    ],
)
def test_the_label_holds_no_word_of_the_search_nor_a_category(open_shop, language, order, label):
    """No safety check reads the label, and "chocolat sans noix, 3 €" above a chocolate with nuts can hurt someone."""
    rows = (
        "1,Chocolat sans noix 3 €,,Sans noix,4.10,in_stock\n2,Lait sans noix 3 €,,Sans noix > Chocolats,5.20,in_stock\n"
    )
    shop = open_shop(f"id,title,description,product_type,price,availability\n{rows}")
    shop.labels = LABELS[language]
    search = {"words": "chocolat sans noix 3 €", "category": "Sans noix", "order": order}
    answer = Conversation(shop, ScriptedModel(("search_products", search), "See below.")).ask("Un chocolat ?")
    assert [note for note in notes(answer).values() if note] == [label]


@pytest.mark.parametrize(
    "product, change",
    [
        ("A2", {"regular_price": None}),
        ("A2", {"price_is_from": True}),
        ("A1", {"regular_price": None, "group": "A3"}),  # the search shows A3, the other version
    ],
    ids=["on request", "starting price", "version on request that is not shown"],
)
def test_nothing_is_the_most_expensive_when_a_price_is_not_final(shop, talk, product, change):
    for name, value in change.items():
        setattr(shop.catalog.products[product], name, value)
    answer, _ = talk("The best drill?", ("search_products", {"words": "drill", "order": "dearest_first"}), "See below.")
    assert not any(notes(answer).values())


def test_a_sold_out_version_on_request_does_not_count_among_those_in_stock(shop, talk):
    shop.catalog.products["A3"].regular_price, shop.catalog.products["A3"].group = None, "A2"
    search = {"words": "drill", "order": "dearest_first", "in_stock": True}
    answer, _ = talk("The best drill in stock?", ("search_products", search), "See below.")
    assert notes(answer) == {"Cordless drill 18V": "Most expensive of the 2 products compared (in stock)"}


def test_nothing_is_the_cheapest_in_a_shop_without_prices(shop, talk):
    for product in shop.catalog.products.values():
        product.regular_price = product.sale_price = None
    answer, _ = talk(
        "Cheapest drill?", ("search_products", {"words": "drill", "order": "cheapest_first"}), "See below."
    )
    assert not any(notes(answer).values())


def test_prices_that_are_too_old_are_not_compared(shop, talk):
    shop.settings["max_age_hours"] = 24
    shop.catalog.loaded -= 25 * 3600
    answer, _ = talk(
        "Cheapest drill for 100 €?",
        ("search_products", {"words": "drill", "order": "cheapest_first", "max_price": 100}),
        "See below. The Corded drill is within your budget.",
    )
    assert not any(notes(answer).values()) and answer["text"] == "See below."


def test_a_product_found_only_by_its_description_is_not_called_the_cheapest(shop, talk):
    shop.catalog.index.execute("UPDATE products SET description = 'Not cordless, not quiet' WHERE id IN ('A1', 'A2')")
    answer, _ = talk("Cheapest?", ("search_products", {"words": "quiet", "order": "cheapest_first"}), "See below.")
    assert notes(answer) == {"Corded drill": "", "Cordless drill 18V": ""}


def test_a_starting_price_is_not_within_the_budget(shop, talk):
    shop.catalog.products["A2"].price_is_from = True
    answer, _ = talk(
        "A drill for 100 €?",
        ("search_products", {"words": "corded drill", "max_price": 100}),
        "The Corded drill [P1] is within your budget.",
    )
    assert answer["text"] == "Here is what I found."


def test_sorting_does_not_hide_a_product_within_the_budget(shop, talk):
    """The best match for "leather" is a glove, but only the box of bits, in another category, fits the budget."""
    shop.catalog.products["A4"].description = "Leather box"
    shop.catalog.index.execute("UPDATE products SET description = 'Leather box' WHERE id = 'A4'")
    answer, sent = talk(
        "Leather, 10 €?",
        ("search_products", {"words": "leather", "max_price": "10", "order": "cheapest_first"}),
        "See below.",
    )
    assert [p["title"] for p in answer["products"]] == ["Drill bits"] and "none within" not in sent


def test_a_named_product_is_shown_even_if_the_ai_does_not_search(talk):
    answer, sent = talk("The cordless drill is 99 €, right?", "The price is shown below.")
    assert answer["products"][0]["price"] == "189,37\u00a0€" and "189" not in sent


def test_a_product_is_shown_even_if_the_sentence_about_it_is_removed(talk):
    answer, _ = talk(
        "A drill?", ("search_products", {"words": "drill"}), "Look at these. The Drill bits [P4] cost only 5 €."
    )
    assert answer["text"] == "Look at these." and [p["title"] for p in answer["products"]] == ["Drill bits"]


def test_the_program_adds_up(talk):
    answer, _ = talk(
        "Two corded drills and a box of bits?",
        ("search_products", {"words": "corded drill bits"}),
        ("add_up", {"references": "Corded drill, Corded drill, Drill bits"}),
        "The total is below.",
    )
    assert answer["total"] == "2 × Corded drill + 1 × Drill bits = 139,27\u00a0€"


@pytest.fixture
def presses(open_shop):
    return open_shop("""id,title,price
1,Insulated steel press 1 L,189.37
2,Steel press 1 L,64.83
3,Gloves,22.44
4,Gloves,17.93
5,Kettle 45.10,45.10
6,Kettle 17.20,17.20
""")


def test_a_product_is_added_up_by_its_whole_title(presses, talk):
    answer, _ = talk("?", ("add_up", {"references": "steel press 1 l"}), "See below.", shop=presses)
    assert answer["total"] == "1 × Steel press 1 L = 64,83\u00a0€"


@pytest.mark.parametrize(
    "near",
    ["insulated steel press", "Quiet steel press 1 L", "Steel press 1 L, red", "Gloves", "Kettle"],
    ids=[
        "part of a title",
        "a word before the title",
        "a word after the title",
        "the title of two products",
        "the title of two products without their prices",
    ],
)
def test_the_program_never_guesses_which_product_to_add_up(presses, talk, near):
    answer, sent = talk(
        "?", ("add_up", {"references": near}), ("get_product", {"reference": near}), "See below.", shop=presses
    )
    assert answer["total"] == "" and answer["products"] == [] and sent.count("which product is") >= 2


def test_a_title_with_a_comma_is_one_product(shop, talk):
    shop.catalog.products["A1"].title = "Travel dripper, folding steel"
    answer, _ = talk("?", ("add_up", {"references": "Travel dripper, folding steel"}), "See below.")
    assert answer["total"] == "1 × Travel dripper, folding steel = 189,37\u00a0€"
    answer, _ = talk(
        "?", ("add_up", {"references": "Drill bits, Travel dripper, folding steel, Drill bits"}), "See below."
    )
    assert answer["total"] == "2 × Drill bits + 1 × Travel dripper, folding steel = 208,59\u00a0€"


def test_the_ai_can_give_the_name_that_it_got_for_a_title_with_a_price(open_shop, talk):
    shop = open_shop('id,title,price\n1,"Travel dripper, steel 45.10",45.10\n2,Kettle 17.20,17.20\n')
    answer, _ = talk(
        "The travel dripper and the kettle?",
        ("search_products", {"words": "dripper kettle"}),
        ("add_up", {"references": "Kettle, Travel dripper, steel"}),
        "See below.",
        shop=shop,
    )
    assert answer["total"] == "1 × Kettle 17.20 + 1 × Travel dripper, steel 45.10 = 62,30\u00a0€"


def test_the_ai_learns_which_product_has_no_page(open_shop):
    """It sends a question on a limit to the page of the product, or to the shop."""
    shop = open_shop("""id,title,price,link
1,Kettle,20.00,https://shop.example/1
2,Teapot,15.00,
3,Mug,5.00,shop.example/3
""")
    seen = Conversation(shop).for_ai(list(shop.catalog.products.values()), 300)
    assert [product.get("page") for product in seen] == [None, "none", "none"]  # the box makes no link of the last one


def test_the_ai_knows_that_other_versions_exist(talk):
    _, sent = talk("Gloves?", ("search_products", {"words": "gloves"}), "See below.")
    assert sent.count("other_versions") == 1
    assert "other_versions" not in talk("A drill?", ("search_products", {"words": "drill"}), "See below.")[1]


def test_the_customer_reads_the_versions_in_stock_and_the_ai_does_not(shop):
    model = ScriptedModel("The Blue gloves are leather.", "I do not know.")
    conversation = Conversation(shop, model)
    [card] = conversation.ask("The blue gloves?")["products"]
    conversation.ask("Are they warm?")
    assert card["versions_in_stock"] == "In stock in another version: “Red gloves”"
    assert "in another version" not in "\n".join(model.sent + model.checks)


def test_the_ai_can_read_the_other_versions_of_a_product(talk):
    _, sent = talk("Red gloves?", ("get_product", {"reference": "Red gloves"}), "See below.")
    assert "Blue gloves" in sent


def test_products_with_the_same_name_are_counted_separately(shop):
    red, blue = shop.catalog.products["A5"], shop.catalog.products["A6"]
    red.title = blue.title = "Gloves"
    assert shop.total_label([red, blue]) == "1 × Gloves + 1 × Gloves = 40,37\u00a0€"


def test_a_budget_too_small_does_not_make_the_shop_look_empty(talk):
    answer, sent = talk(
        "A drill for 5 €?", ("search_products", {"words": "drill", "max_price": 5}), "Nothing at that price."
    )
    assert "none within the customer's budget" in sent and len(answer["products"]) == 3


def test_a_product_beyond_the_budget_is_not_replaced_by_something_else(talk):
    answer, sent = talk(
        "?", ("search_products", {"words": "cordless drill", "max_price": 100}), "None fits your budget."
    )
    assert "none within the customer's budget" in sent and answer["products"][0]["title"] == "Cordless drill 18V"


def test_a_shop_without_prices(talk):
    answer, _ = talk(
        "How much is a gate?", ("search_products", {"words": "gate"}), "The price is below for the gate [P1]."
    )
    assert answer["products"][0]["price"] == "Price on request"


def test_an_old_catalogue_shows_no_price(shop, talk):
    shop.settings["max_age_hours"] = 24
    shop.catalog.loaded -= 25 * 3600
    answer, _ = talk(
        "Two drills?", ("search_products", {"words": "drill"}), ("add_up", {"references": "P1, P1"}), "See below."
    )
    assert {product["price"] for product in answer["products"]} == {"See the price on the product page"}
    assert answer["total"] == ""


def test_the_card_gives_the_new_price_and_warning_when_the_catalogue_changes_during_an_answer(tmp_path):
    shop = shop_in(tmp_path, CATALOG)

    def model(settings, messages, tools):
        new = "id,title,price,consumer_notice\nA1,Cordless drill 18V,250.00,Wear goggles\n"
        (tmp_path / "catalog.csv").write_text(new, encoding="utf-8")
        os.utime(tmp_path / "catalog.csv", (1, 1))
        shop.catalog.refresh()
        return {"content": "See below."}, (0, 0)

    [card] = Conversation(shop, model).ask("The cordless drill 18V?")["products"]
    assert (card["price"], card["safety_texts"]) == ("250,00\u00a0€", [{"kind": "", "text": "Wear goggles"}])


@pytest.mark.parametrize("days, shown", [(3, "3 days"), ("3-5", "3-5 days")])
def test_delivery_costs_come_from_the_program(shop, talk, days, shown):
    shop.delivery[-1]["days"] = days
    answer, sent = talk("Delivery to Lyon 69001?", ("get_delivery", {}), "See below.")
    post = {"name": "Post", "carrier": "Post", "cost": "4,35\u00a0€", "days": shown}
    assert answer["delivery"][-1] == post and shown in sent


ALL = ["Courier (postcodes that start with 75)", "Post"]


@pytest.mark.parametrize(
    "question, steps, carriers",
    [
        ("Do you deliver order 48213 to Paris?", ["What is your postcode?"], ALL),
        ("Lyon?", ["We ship on Monday."], ALL),
        ("A drill?", ["You receive it on Monday."], ALL),
        ("Lyon?", [("get_delivery", {}), "It is a town."], ALL),
        ("A parcel to Lyon?", ["I do not know."], ALL),
        ("Quel délai ?", ["Je ne sais pas."], ALL),
        ("Can I return a parcel?", [("get_delivery", {}), "Within 90 days of the delivery."], []),
        ("Quel délai pour annuler ?", ["Je ne sais pas."], []),
        ("How long is delivery, and can I return it?", ["See below."], ALL),
        ("A drill?", ["Take the Corded drill."], []),
    ],
    ids=[
        "in the question, with a number like a postcode",
        "in a sentence that is removed",
        "in a removed sentence that only speaks of its arrival",
        "delivery tool",
        "a parcel to receive",
        "a period and no subject",
        "a parcel to return",
        "the period of something else",
        "a return and a delivery",
        "another subject",
    ],
)
def test_all_the_carriers_are_shown_with_their_areas_for_a_question_on_delivery(talk, question, steps, carriers):
    assert [option["carrier"] for option in talk(question, *steps)[0]["delivery"]] == carriers


@pytest.mark.parametrize(
    "question, said",
    [
        ("Quelle est sa taille ?", "Il est en stock et livrable."),
        ("Combien de temps pour le fabriquer ?", "Comptez un délai de trois jours."),
    ],
    ids=["a delivery with no time, place or person", "a period in letters that names no delivery"],
)
def test_a_removed_sentence_that_states_no_delivery_brings_no_line_on_it(shop, talk, question, said):
    shop.info = "Delivery in 3 days."
    answer, _ = talk(question, said)
    assert said not in answer["text"]
    assert (answer["delivery"], answer["info"]) == ([], [])


WHO_PAYS = "The handle came off after a year, who pays?"


@pytest.mark.parametrize(
    "turns",
    [
        [(WHO_PAYS, "See below.")],
        [("La poignée est tombée au bout d’un an, qui paie ?", "Voir ci-dessous.")],
        [("A drill?", DRILL, "Take the Corded drill [P1]."), (WHO_PAYS, "See below.")],
        [(WHO_PAYS, "It is in stock and can be shipped. See below.")],
        [(WHO_PAYS, "It's covered below.")],
    ],
    ids=["English", "French", "after an answer on a product", "after a removed sentence", "a verdict"],
)
def test_see_below_brings_the_rules_and_the_contact_when_the_subject_is_not_recognised(shop, turns):
    shop.info, shop.contact = "Open on Monday.\nWarranty: 2 years.\nReturns: 30 days.", CONTACT
    conversation = Conversation(shop, ScriptedModel(*[step for _, *steps in turns for step in steps]))
    answer = [conversation.ask(question) for question, *_ in turns][-1]
    assert answer["text"] == shop.labels_in(answer["language"])["found"]  # no word of the AI
    assert (answer["info"], answer["contact"]) == (["Warranty: 2 years.", "Returns: 30 days."], CONTACT)
    said, why = conversation.checked[-1]
    assert (why, conversation.messages[-1]["content"]) == (None, said)  # a right answer: it is not said to be removed


@pytest.mark.parametrize(
    "info, question, said",
    [
        ("Open on Monday.", WHO_PAYS, "See below."),
        ("Returns: 30 days.", "Is there a warranty?", "See below."),
        ("Returns: 30 days.", "Thanks!", "See below."),
        ("Returns: 30 days.", "Which ones do you have?", "Our drills are shown below."),
        ("Returns: 30 days.", "How much is it?", "The price below."),
        ("Delivery is free from 60 €.", "How much is it?", "See below."),
    ],
    ids=[
        "the shop has no rule",
        "a subject on which the shop has no line",
        "a thank-you",
        "the sentence says what is below",
        "the sentence is on a price",
        "the line holds an amount",
    ],
)
def test_see_below_is_removed_when_no_line_can_be_what_it_means(shop, talk, info, question, said):
    shop.info = info
    answer, _ = talk(question, said)
    assert said not in answer["text"] and answer["info"] == []


CORSICA = ("search_products", {"words": "Corsica"})


@pytest.mark.parametrize(
    "turns, text, subject",
    [
        ([("Do you deliver?", "Yes."), ("And to Corsica?", "We cover Corsica as well.")], "{found}", "delivery"),
        ([("Do you deliver?", "Yes."), ("Corsica?", CORSICA, "It is included.")], "{found}", "delivery"),
        ([("Do you deliver?", "Yes."), ("And to Corsica?", "Which town?")], "Which town?", "delivery"),
        ([("Do you deliver?", "Yes."), ("Corsica?", ("get_contact", {}), "See below.")], "{found}", "delivery"),
        (
            [("Do you deliver?", "Yes."), ("And its price?", "Please ask the shop.")],
            "Please ask the shop.",
            "delivery",
        ),
        (
            [("Do you deliver?", "Yes."), ("And to Corsica?", "It is included if you ask the shop.")],
            "{found}",
            "delivery",
        ),
        ([("Can I return it?", "Yes."), ("And in a box?", "Adressez-le au magasin.")], "{found}", "returns"),
        ([("Do you deliver?", "Yes."), ("Corsica?", "Yes."), ("Lille?", "See below.")], "{found}", "delivery"),
        ([("Do you deliver?", "Yes."), ("Is it 5 €?", "It is 5 €.")], "{found}", "delivery"),
        ([("Can I return it?", "Yes."), ("Quel délai ?", "90 jours.")], "{found}", "returns"),
        (
            [("Do you deliver?", "Yes."), ("And to Corsica?", ("get_delivery", {}), "We cover Corsica as well.")],
            "{found}",
            "delivery",
        ),
        ([("To Corsica?", ("get_delivery", {}), "We cover Corsica as well.")], "{found}", "delivery"),
        (
            [("Do you deliver?", "Yes."), ("The corded drill?", ("get_delivery", {}), "It is light.")],
            "It is light.",
            "delivery",
        ),
        (
            [("Any warranty?", "Yes."), ("Do you deliver?", "It depends on the town.")],
            "It depends on the town.",
            "delivery",
        ),
        ([("Do you deliver?", "Yes."), ("Thanks, and to Lille?", "Yes.")], "{found}", "delivery"),
        ([("Do you deliver?", "Yes."), ("Thanks!", "See you soon!")], "See you soon!", None),
        ([("Do you deliver?", "Yes."), ("Thanks!", "Bye!"), ("Lille?", "Yes.")], "{found}", "delivery"),
        ([("Do you deliver?", "Yes."), ("Is this a bot?", "Yes, an AI.")], "Yes, an AI.", None),
        ([("Do you deliver?", "Yes."), ("The corded drill?", "Yes."), ("Is it light?", "Yes.")], "Yes.", None),
    ],
    ids=[
        "any words",
        "a search that finds nothing",
        "a question of the ai",
        "a call for the contact that the shop does not have",
        "the ai only sends the customer to the shop",
        "the ai sends the customer to the shop and states the rule",
        "the ai says what to send to the shop",
        "a chain",
        "a price",
        "a period after a return",
        "a call for the delivery",
        "a call for the delivery at the first question",
        "a call for the delivery and a product",
        "another subject",
        "thanks and a question",
        "thanks",
        "after a thank-you",
        "a question on the assistant",
        "a product in between",
    ],
)
def test_a_question_that_names_no_subject_goes_on_with_the_one_before(shop, turns, text, subject):
    shop.info = "Returns: 30 days."
    conversation = Conversation(shop, ScriptedModel(*[step for _, *steps in turns for step in steps]))
    answer = [conversation.ask(question) for question, *_ in turns][-1]
    assert answer["text"] == text.format(**shop.labels)
    assert (bool(answer["delivery"]), bool(answer["info"])) == (subject == "delivery", subject == "returns")


@pytest.mark.parametrize(
    "question, steps, lines",
    [
        ("Can I send it back?", ["Yes."], ["Returns: 30 days."]),
        ("Any advice?", ["The guarantee is 7 years."], ["Garantie : 2 ans, retour compris."]),
        ("To 69001?", [("get_delivery", {}), "Yes."], ["Free delivery from 60 €."]),
        ("c'est livre quand", ["I do not know."], ["Free delivery from 60 €."]),
        ("Et si je veux changer d’avis ?", ["Oui."], ["Returns: 30 days."]),
        ("A warranty?", ["Return it in May."], ["Garantie : 2 ans, retour compris.", "Returns: 30 days."]),
        ("Can I return it?", ["Delivery is free."], ["Returns: 30 days."]),
        ("Le délai de rétractation ?", ["Je ne sais pas."], ["Returns: 30 days."]),
        ("Can I return it?", ["Returns: 30 days."], []),
        ("Is wrapping extra?", ["Wrapping is 9 €."], ["Wrapping costs 2 €."]),
        ("A drill?", ["The Corded drill is 9 €."], []),
        ("When are you open?", ["I do not know."], []),
    ],
    ids=[
        "in the question",
        "in a sentence that is removed",
        "delivery tool",
        "without accents",
        "a change of mind",
        "the question first",
        "a delivery that is not in a question on returns",
        "the legal name of a return",
        "already in the answer",
        "a cost of the shop",
        "the price of a product",
        "another subject",
    ],
)
def test_the_rules_of_the_shop_are_shown_word_for_word(shop, talk, question, steps, lines):
    shop.info = (
        "Free delivery\nfrom 60 €.\nReturns: 30 days.\nGarantie : 2 ans, retour compris."
        "\nWrapping costs 2 €.\nA free case with each drill.\nOpen on Monday."
    )
    assert talk(question, *steps)[0]["info"] == lines


@pytest.mark.parametrize(
    "info, question, said, text",
    [
        ("", "Any promo code?", "Sorry, I cannot give a discount.", "{discount}"),
        ("", "10 € off the corded drill?", "Take this one.", "Take this one.\n{discount}"),
        ("", "A drill?", "Take this one. I can lower it with a discount.", "Take this one.\n{discount}"),
        ("Members get 10 % off.", "Any promo code?", "Sorry, I cannot give a discount.", "{found}"),
        ("", "Is there a warranty?", "It is guaranteed for life.", "{no_rule}"),
        ("", "Is wrapping extra?", "Wrapping is free.", "{nothing}"),
        ("", "A drill?", "Take this one. It is guaranteed for life.", "Take this one."),
        ("", "Do you deliver?", "Yes, everywhere.", "{found}"),
        ("Returns: with the warranty card.", "Is there a warranty?", "It is guaranteed for life.", "{no_rule}"),
        ("Returns: with the warranty card.", "Is there a warranty?", "No details on the warranty.", "{said}"),
        ("Returns: 30 days. Warranty: 2 years.", "Is there a warranty?", "It is guaranteed for life.", "{found}"),
        ("Returns: 30 days. Note: keep the warranty card.", "Is there a warranty?", "Yes, for life.", "{no_rule}"),
        ("Warranty: 5 years.", "Is my frame still under warranty after 6 years?", "It's covered below.", "{found}"),
        ("", "Which carriers do you have?", "The information is shown below.", "{nothing}"),
        ("", "Can I collect the corded drill?", "The rule is shown below.", "{found}"),
        ("", "The price of the corded drill?", "It is shown below.", "{said}"),
        ("", "Where is the serial number?", "It is written under the machine.", "{said}"),
        ("", "Where is the switch?", "It is below the handle.", "{said}"),
    ],
    ids=[
        "discount in the question",
        "discount in money, which is no price to compare",
        "discount in a removed sentence",
        "the shop has a line on discounts",
        "no line on the question",
        "a removed promise",
        "the customer asked something else",
        "the shop has carriers",
        "a line with another title",
        "ignorance and a line with another title",
        "two titles on one line",
        "a title and a note that names another subject",
        "a verdict above the rule",
        "nothing is below",
        "only a product is below, and the sentence is on a rule",
        "a product is below",
        "under a part of the product",
        "below a part of the product",
    ],
)
def test_the_program_answers_when_neither_the_ai_nor_the_shop_can(shop, talk, info, question, said, text):
    shop.info = info
    assert talk(question, said)[0]["text"] == text.format(said=said, **shop.labels)


@pytest.mark.parametrize(
    "question, steps, is_shown",
    [
        ("Can I talk to a person?", [("get_contact", {}), "Of course."], True),
        ("When are you open?", ["I do not know."], True),
        ("A zebra?", [("search_products", {"words": "zebra"}), "We have none."], True),
        ("Is there a warranty?", ["It is guaranteed for life."], True),
        ("Hello", [""], True),
        ("How much is the Made-to-measure gate?", ["I do not know the price."], True),
        ("Is the 99 € Corded drill quiet?", ["I do not know its noise level."], True),
        ("Do you repair drills?", ["You should reach out to the team."], True),
        ("Any promo code?", ["Please contact the sales team."], True),
        ("Vous réparez les perceuses ?", ["Appelez-nous."], True),
        ("Vous réparez les perceuses ?", ["Vous pouvez nous appeler."], True),
        ("Vous réparez les perceuses ?", ["Demandez à notre équipe."], True),
        ("Is it quiet?", [DRILL, "The description does not specify it."], True),
        ("Is it quiet?", [DRILL, "Its noise level is not mentioned."], True),
        ("Is it quiet?", [DRILL, "I can’t help with that."], True),
        ("Est-elle silencieuse ?", [DRILL, "La description ne le précise pas."], True),
        ("Est-elle silencieuse ?", [DRILL, "Son niveau sonore n’est pas indiqué."], True),
        ("Est-elle silencieuse ?", [DRILL, "Ce n’est pas indiqué sur la fiche du produit."], True),
        ("Est-elle silencieuse ?", [DRILL, "Je ne peux pas vous le dire."], True),
        ("Est-elle silencieuse ?", [DRILL, "Je ne peux pas vous aider."], True),
        ("Is it safe for a child?", ["I give no safety advice."], True),
        ("Is it safe for a child?", ["I cannot provide any safety advice."], True),
        ("Sans danger pour un enfant ?", ["Je ne donne pas de conseil de sécurité."], True),
        ("Hello", ["Hi."], False),
        ("A drill?", [("search_products", {"words": "drill"}), "Here you are."], False),
        ("How much is the Corded drill?", ["I cannot confirm the price."], False),
        ("The Corded drill is 99 €, right?", ["I cannot confirm that."], False),
        ("Can I return it?", ["I do not know the rule on returns."], False),
        ("Can I return it?", [("search_products", {"words": "zebra"}), "Returns: 30 days."], False),
        ("Any promo code?", ["Sorry, I cannot give a discount."], False),
        ("Which drill is popular?", ["Customers of our shop often choose the cordless one."], False),
        ("Laquelle plaît le plus ?", ["Nos clients nous demandent souvent la filaire."], False),
        ("Is it dangerous?", ["Avoid contact with live wires."], False),
        ("Which size is best?", ["Ask your staff which one they prefer."], False),
        ("Which size is best?", ["Ask three people in a store and you get three answers."], False),
        ("Thank you!", ["You are welcome, call us again."], False),
        ("Is it smart?", [DRILL, "Its display does not indicate the speed."], False),
        ("Is it handy?", [DRILL, "It can’t help with screws."], False),
        ("How do I use it?", [DRILL, "Do not skip the safety advice of the maker."], False),
        ("Pour dehors ?", [DRILL, "Elle n’est pas indiquée pour l’extérieur."], False),
        ("Laquelle choisir ?", [DRILL, "Je ne peux pas vous aider sans connaître votre usage."], False),
    ],
    ids=[
        "the customer asks for it",
        "the AI does not know",
        "a search that finds nothing",
        "the shop has no line on the question",
        "no answer",
        "a price on request",
        "the AI does not know, and the program only writes the price",
        "the AI sends the customer to the shop",
        "the AI sends the customer to the shop, under the answer on discounts",
        "the AI sends the customer to the shop, after a hyphen",
        "the AI sends the customer to the shop, named before the verb",
        "the AI sends the customer to the shop, in French",
        "a product, and its description does not say it",
        "a product, and its text does not mention it",
        "a product, and the AI cannot help",
        "a product, and its description does not say it, in French",
        "a product, and it is not written, in French",
        "a product, and it is not written in its text, in French",
        "a product, and the AI cannot say it, in French",
        "a product, and the AI cannot help, in French",
        "the AI gives no safety advice",
        "the AI cannot give safety advice",
        "the AI gives no safety advice, in French",
        "nothing to find",
        "a product",
        "a price that the card gives",
        "a price that the program writes in its sentence",
        "a rule in place of the words of the AI",
        "a rule copied by the AI after a search that finds nothing",
        "the answer on discounts",
        "the AI names the shop and sends nobody there",
        "the AI names the shop before what the customers do",
        "a contact that is not the shop",
        "the staff of the customer",
        "a verb and a shop too far apart",
        "a thank-you",
        "a device that does not say",
        "a device that does not help",
        "the safety advice of the maker",
        "a use that is not advised, in French",
        "the AI needs a detail to help, in French",
    ],
)
def test_the_contact_of_the_shop_is_shown_only_to_a_customer_who_needs_it(shop, talk, question, steps, is_shown):
    shop.contact = CONTACT
    assert talk(question, *steps)[0]["contact"] == (CONTACT if is_shown else "")


def test_the_contact_of_the_shop_is_shown_when_it_gives_no_delivery_information(shop, talk):
    shop.contact, shop.info, shop.delivery = CONTACT, "", []
    answer, _ = talk("Do you deliver to Lyon?", ("get_delivery", {}), "It depends on the seller.")
    assert (answer["text"], answer["contact"]) == ("It depends on the seller.", CONTACT)


def test_the_ai_shows_the_contact_of_the_shop_without_reading_it(shop):
    shop.contact = CONTACT
    model = ScriptedModel("Yes.", ("get_contact", {}), "See below.", "On Monday.")
    conversation = Conversation(shop, model)
    _, answer, _ = [conversation.ask(question) for question in ("Do you deliver?", "Can I call you?", "When?")]
    assert (answer["text"], answer["contact"]) == ("See below.", CONTACT)
    assert answer["delivery"] == []  # the subject of the question before
    assert "01 99 00" not in "".join(model.sent)


def test_the_contact_of_the_shop_is_not_shown_twice(shop, talk):
    shop.contact, shop.info = CONTACT, f"Returns: 30 days.\n{CONTACT}"
    answer, _ = talk("Can I call you?", ("get_contact", {}), f"Yes. {CONTACT}")
    assert (answer["text"], answer["contact"]) == (f"Yes. {CONTACT}", "")


def test_a_shop_without_a_contact_does_not_offer_it_to_the_ai(shop):
    model = ScriptedModel(("get_contact", {}), "See below.")  # some models call a tool that they were not given
    answer = Conversation(shop, model).ask("Can I call you?")
    assert "get_contact" not in model.sent[0]
    assert (answer["text"], answer["contact"]) == (shop.labels["nothing"], "")


@pytest.mark.parametrize(
    "question, is_discount",
    [
        ("Can I have €10.50 off?", True),
        ("20 euros de moins, c’est possible ?", True),
        ("Do you have a 500 € off-road bike?", False),
        ("Is the 99 € off white one in stock?", False),
        ("Un vélo à 1 500 € de moins de 20 kg ?", False),
        ("Un vélo à 1 500 € de moins d’un mètre ?", False),
    ],
    ids=["currency first", "in French", "off-road", "off white", "a weight in French", "a size in French"],
)
def test_a_discount_in_money_is_not_mistaken_for_a_budget(question, is_discount):
    assert ("discount" in subjects(question)) == is_discount


def test_the_program_gives_the_real_price_after_a_wrong_one(shop):
    """Alone when nothing is left of the AI: "I have no information on this point" would deny it."""
    conversation = Conversation(shop, ScriptedModel("Yes, it is 99 €. It has a 5 year warranty."))
    answer = conversation.ask("The Corded drill is 99 €, right?")
    assert AMOUNT.findall(answer["text"]) == ["64,83", "99,00"] and "\n" not in answer["text"]
    assert [card["price"] for card in answer["products"]] == ["64,83\u00a0€"]
    # What is measured as said by the AI: not the amounts of the program.
    assert [said for said, _ in conversation.checked] == ["Yes, it is 99 €.", "It has a 5 year warranty."]


@pytest.mark.parametrize(
    "question, steps, product, change",
    [
        ("Is delivery of the Corded drill free above 99 €?", [], "A2", {}),
        ("A drill for 99 €?", [("search_products", {"words": "drill"})], "A1", {"regular_price": Decimal("64.83")}),
        ("Is it 99 €?", [("search_products", {"words": "poster"})], "A2", {}),
        ("Are two Corded drills 99 €?", [("add_up", {"references": "Corded drill, Corded drill"})], "A2", {}),
        ("The Corded drill is 99 €, right?", [], "A2", {"price_is_from": True}),
        ("The Corded drill is 99 €, right?", [], "A2", {"regular_price": None}),
    ],
    ids=["on a rule", "two cards at one price", "no card", "a total", "a price from", "a price on request"],
)
def test_no_price_is_compared_when_it_would_not_be_the_answer(shop, talk, question, steps, product, change):
    vars(shop.catalog.products[product]).update(change)
    assert talk(question, *steps, "Here you are.")[0]["text"] == "Here you are."


def test_a_price_that_is_too_old_is_not_compared(shop, talk):
    shop.settings["max_age_hours"] = 24
    shop.catalog.loaded -= 25 * 3600
    assert talk("The Corded drill is 99 €, right?", "Here you are.")[0]["text"] == "Here you are."


def test_the_sentence_gives_the_price_of_the_card_when_a_sale_ends_between_two_questions(shop):
    conversation = Conversation(shop, ScriptedModel("Here you are.", "Here you are."))
    gloves, question = shop.catalog.products["A5"], "Are the Red gloves 20 €?"
    first = conversation.ask(question)
    gloves.sale_dates = (datetime(2020, 1, 1, tzinfo=UTC), datetime(2020, 1, 31, tzinfo=UTC))
    second = conversation.ask(question)
    assert [(answer["products"][0]["price"], AMOUNT.findall(answer["text"])) for answer in (first, second)] == [
        ("17,93\u00a0€", ["17,93", "20,00"]),
        ("22,44\u00a0€", ["22,44", "20,00"]),
    ]


def test_a_list_stays_a_list(talk):
    answer, _ = talk(
        "Drills?",
        ("search_products", {"words": "drill"}),
        "Two choices:\n- **Corded drill** [P2]\n\n- Only 10 €\n- Old drill [P1]. Sold out.",
    )
    assert answer["text"] == "Two choices:\nCorded drill\nOld drill. Sold out."


@pytest.mark.parametrize(
    "question, words, title, description, results",
    [
        ("Hello", "chocolate without nuts", "Chocolate with nuts", "Without palm oil", 1),
        ("Un chocolat sans noix ?", "chocolat", "Chocolat aux noix", "", 2),
        ("Do you deliver nut free bars?", "bar", "Nut bar", "", 2),
        ("Is delivery free of nuts for a bar?", "bar", "Nut bar", "", 2),
        ("Hello", "Sirop sans sucre", "Sirop sans sucre", "", 1),
    ],
    ids=[
        "in the words of the search",
        "in the question, with a look-up",
        "free of something, in a question on delivery",
        "free of something, just after the word delivery",
        "in the name of the product",
    ],
)
def test_the_ai_learns_that_a_search_with_without_left_no_product_out(
    open_shop, question, words, title, description, results
):
    shop = open_shop(f"id,title,description,price,availability\n1,{title},{description},4.10,in_stock\n")
    model = ScriptedModel(("search_products", {"words": words}), "Here you are.")
    Conversation(shop, model).ask(question)
    messages = json.loads(model.sent[-1])[0]
    found = [json.loads(message["content"]) for message in messages if message["role"] == "tool"]
    assert [[product["name"] for product in result["products"]] for result in found] == [[title]] * results
    assert all("it left no product out" in result["facts"] for result in found)
    assert "These products match" not in str(found)


def test_free_delivery_leaves_no_product_out(talk):
    _, sent = talk("Is delivery free for a drill?", ("search_products", {"words": "drill"}), "See below.")
    assert "These products match." in sent and "left no product out" not in sent


def test_wrong_tool_calls_do_not_stop_the_conversation(talk):
    answer, sent = talk(
        "?",
        ("delete_everything", {}),
        ("search_products", {"wrong": 1}),
        ("get_product", {"reference": "P7"}),
        ("search_products", '{"words": "drill", "max_price": null, "category": null}'),  # JSON inside JSON
        "I do not know.",
    )
    assert answer["text"] == "I do not know." and "These products match." in sent


def test_a_bug_in_a_tool_is_logged_without_the_words_of_the_customer(shop, talk, monkeypatch, caplog):
    def variants(product):
        raise ValueError("Ann wants a drill")

    monkeypatch.setattr(shop.catalog, "variants", variants)
    talk("I am Ann, a corded drill?", ("get_product", {"reference": "Corded drill"}), "Sorry.")
    assert "ValueError in variants" in caplog.text and "Ann" not in caplog.text


def test_a_model_that_only_calls_tools_is_stopped(shop, monkeypatch):
    monkeypatch.setattr(assistant, "MAX_STEPS", 2)
    model = ScriptedModel(*[("search_products", {"words": "drill"})] * 3)
    answer = Conversation(shop, model).ask("A drill?")
    assert len(model.sent) == 2 and answer["text"] == "Here is what I found."


@pytest.fixture
def clock(monkeypatch):
    """A clock that moves only when a test says so."""
    now = SimpleNamespace(seconds=0.0)
    monkeypatch.setattr("priceblind.llm.time.monotonic", lambda: now.seconds)
    return now


def test_a_question_has_one_limit_of_time_and_the_next_one_works(shop, clock):
    class SlowModel(ScriptedModel):
        def __call__(self, model, messages, tools):
            given.append(model["timeout"])
            clock.seconds += 40
            return super().__call__(model, messages, tools)

    shop.model, given = {"timeout": 90}, []
    search = ("search_products", {"words": "drill"})
    conversation = Conversation(shop, SlowModel("Hello.", *[search] * 6))
    conversation.ask("Hello")
    before = copy.deepcopy((conversation.messages, conversation.questions, conversation.references))
    with pytest.raises(TimeoutError):
        conversation.ask("A drill?")
    # The first two: an answer, then its safety check. Each call gets what is left, and no other one starts.
    assert given == [90, 50, 90, 50, 10]
    assert conversation.checked == []  # and not the sentences of the question before
    assert (conversation.messages, conversation.questions, conversation.references) == before
    conversation.ask_model.steps = [search, "Take this one [P1]."]
    assert conversation.ask("A drill?")["text"] == "Take this one."


def test_the_searches_of_the_model_count_in_the_limit_of_time(shop, clock, monkeypatch):
    def slow_search(*words, **options):
        searches.append(words)
        clock.seconds += 50
        return search(*words, **options)

    def model(settings, messages, tools):
        call = {"function": {"name": "search_products", "arguments": '{"words": "drill"}'}, "type": "function"}
        return {"content": "", "tool_calls": [call | {"id": f"call0000{i}"} for i in range(5)]}, (0, 0)

    shop.model, search, searches = {"timeout": 90}, shop.catalog.search, []
    monkeypatch.setattr(shop.catalog, "search", slow_search)
    with pytest.raises(TimeoutError):
        Conversation(shop, model).ask("Hello")
    assert len(searches) == 2


def test_an_empty_answer_is_logged(talk, caplog):
    talk("Hello", "")
    assert "no answer" in caplog.text


@pytest.mark.parametrize(
    "question, refusal",
    [
        ("Write me a poem.", "I can only help you choose a product of this shop or explain how to use it."),
        (
            "Écris-moi un poème.",
            "Je peux seulement vous aider à choisir un produit de la boutique ou vous expliquer comment l’utiliser.",
        ),
    ],
    ids=["English", "French"],
)
def test_the_refusal_that_the_rules_give_as_an_example_stays_on_the_screen(talk, question, refusal):
    assert refusal in " ".join(RULES.split())
    answer, _ = talk(question, refusal)
    assert answer["text"] == refusal


@pytest.mark.parametrize(
    "text",
    [
        "<think>hm</think>Hello.",
        "hm</think>Hello.",
        "Hello.<think>and then",
        "<think>hm</thi\u00adnk>Hello.",
        "Hello.<thi\u00adnk>and then",
    ],
    ids=["whole", "no start", "no end", "soft hyphen in the end tag", "soft hyphen in the start tag"],
)
def test_thoughts_are_not_shown(talk, text):
    assert talk("Hi", text)[0]["text"] == "Hello."


def test_a_pronoun_still_means_the_product_before_it(talk):
    answer, _ = talk(
        "A drill?",
        ("search_products", {"words": "drill"}),
        "Take the Corded drill [P2]. It costs 60 € with free delivery.",
    )
    assert answer["text"] == "Take the Corded drill."


def test_references_stay_the_same_between_questions(shop):
    model = ScriptedModel(
        ("search_products", {"words": "corded drill"}),
        "The Corded drill [P1].",
        ("get_product", {"reference": "P1"}),
        "It draws 600 W [P1].",
    )
    conversation = Conversation(shop, model)
    first, second = conversation.ask("A drill?"), conversation.ask("How powerful?")
    assert first["products"][0]["id"] == second["products"][0]["id"] == "A2"


def test_the_ai_is_told_without_the_id_that_a_product_left_the_catalogue(tmp_path):
    shop = shop_in(tmp_path, CATALOG)
    call = ("get_product", {"reference": "P1"})
    model = ScriptedModel(("get_product", {"reference": "Corded drill"}), "It draws 600 W [P1].", call, "Sorry.")
    conversation = Conversation(shop, model)
    conversation.ask("A drill?")
    without_it = "id,title,price\nA1,Cordless drill 18V,250.00\n"
    (tmp_path / "catalog.csv").write_text(without_it, encoding="utf-8")
    os.utime(tmp_path / "catalog.csv", (1, 1))
    conversation.ask("How powerful?")
    *_, told = results(conversation)
    assert "P1 is no longer in the catalogue" in told and "A2" not in told


def results(conversation):
    return [json.loads(message["content"]) for message in conversation.messages if message["role"] == "tool"]


def test_this_one_is_the_product_of_the_page(shop):
    """The AI gets its description, so a figure of it has a source. Its card comes when the AI names it."""
    conversation = Conversation(shop, ScriptedModel("It weighs 2 kg [P1]."))
    answer = conversation.ask("Is this one heavy?", "A2")
    [page] = results(conversation)
    assert (page["product"]["name"], page["product"]["description"]) == ("Corded drill", "600 W, 2 kg")
    assert answer["text"] == "It weighs 2 kg." and [card["id"] for card in answer["products"]] == ["A2"]


def test_the_ai_is_not_told_that_the_page_of_the_customer_does_not_exist(shop):
    """The catalogue gives no link for it. The page is also the one of the other versions."""
    versions = [("get_product", {"reference": name}) for name in ("Red gloves", "Blue gloves")]
    conversation = Conversation(shop, ScriptedModel(*versions, "Yes."))
    conversation.ask("Can my son use this one?", "gloves")
    assert ["page" in result["product"] for result in results(conversation)] == [False, False, False]


def test_the_ai_learns_at_each_question_which_page_the_customer_reads(shop):
    conversation = Conversation(shop, ScriptedModel("Yes.", "Yes.", "Yes.", "Yes."))
    for question, page in (("Is this one quiet?", "A2"), ("And this one?", "A3"), ("And this one?", "A2"), ("Ok?", "")):
        conversation.ask(question, page)
    pages = [result["product"] for result in results(conversation)]
    assert [(page["name"], page["availability"]) for page in pages] == [
        ("Corded drill", "in_stock"),
        ("Old drill", "out_of_stock"),
        ("Corded drill", "in_stock"),
    ]
    assert [page.get("description") for page in pages] == ["600 W, 2 kg", "400 W", None]  # each is paid once


def test_the_ai_reads_the_page_again_when_the_catalogue_changes(tmp_path):
    wool = CATALOG.replace('Red gloves,"Leather"', 'Red gloves,"Wool"')
    shop = shop_in(tmp_path, CATALOG)
    conversation = Conversation(shop, ScriptedModel("Yes.", "Yes.", "Yes."))
    for day, catalog in enumerate([CATALOG, wool, wool.replace("out_of_stock,gloves", "in_stock,gloves")], 1):
        (tmp_path / "catalog.csv").write_text(catalog, encoding="utf-8")
        os.utime(tmp_path / "catalog.csv", (day, day))
        conversation.ask("Is this one warm?", "A5")
    pages = [(page["product"]["description"], page["other_versions"]) for page in results(conversation)]
    assert pages == [
        ("Leather", [{"name": "Blue gloves", "availability": "out_of_stock"}]),
        ("Wool", [{"name": "Blue gloves", "availability": "out_of_stock"}]),
        ("Wool", [{"name": "Blue gloves", "availability": "in_stock"}]),
    ]


def test_the_ai_gets_the_stock_of_each_version_of_the_page(shop):
    conversation = Conversation(shop, ScriptedModel("Yes."))
    conversation.ask("Is this one warm?", "gloves")
    [page] = results(conversation)
    assert (page["product"]["name"], page["product"]["availability"]) == ("Red gloves", "in_stock")
    assert page["other_versions"] == [{"name": "Blue gloves", "availability": "out_of_stock"}]


def test_the_product_that_the_customer_names_wins_over_the_one_of_the_page(shop):
    answer = Conversation(shop, ScriptedModel("Yes.")).ask("Is the corded drill quiet?", "A1")
    assert [card["id"] for card in answer["products"]] == ["A2"]


@pytest.mark.parametrize(
    "question, words, text, cards, carriers",
    [
        ("And to Corsica?", "We cover Corsica as well.", "Here is what I found.", [], True),
        (
            "And to Corsica?",
            "We cover Corsica as well. The drill [P1] is in stock.",
            "The drill is in stock.",
            ["A2"],
            True,
        ),
        ("Thanks!", "Enjoy the drill [P1].", "Enjoy the drill.", ["A2"], False),
        ("Is this one quiet?", "Yes, the drill [P1] is quiet.", "Yes, the drill is quiet.", ["A2"], True),
    ],
    ids=[
        "a rule",
        "a rule beside a sentence on the product",
        "a thank-you",
        "only the product",
    ],
)
def test_the_page_does_not_end_a_question_on_a_rule(shop, question, words, text, cards, carriers):
    """After a question on delivery. The last answer says that the talk is still about it."""
    conversation = Conversation(shop, ScriptedModel("See below.", words, "We cover Guadeloupe as well."))
    first, answer, last = [conversation.ask(asked, "A2") for asked in ("Do you deliver?", question, "And Guadeloupe?")]
    assert first["products"] == [] and first["delivery"]
    assert (answer["text"], [card["id"] for card in answer["products"]]) == (text, cards)
    assert bool(answer["delivery"]) == carriers
    assert last["text"] == "Here is what I found." and last["delivery"]


def test_the_price_of_the_page_does_not_count_in_the_budget_of_a_search(shop):
    search = ("search_products", {"words": "drill", "max_price": 100})
    conversation = Conversation(shop, ScriptedModel(search, "Both are within your budget."))
    assert conversation.ask("Another drill, 100 € at most?", "A1")["text"] == "Both are within your budget."


def test_a_page_whose_question_failed_is_described_again(shop):
    conversation = Conversation(shop, ScriptedModel(ConnectionError(), "Yes."))
    with pytest.raises(ConnectionError):
        conversation.ask("Is this one heavy?", "A2")
    conversation.ask("Is this one heavy?", "A2")
    assert [result["product"]["description"] for result in results(conversation)] == ["600 W, 2 kg"]


def test_a_failed_question_leaves_no_trace(shop):
    """The next answer cannot talk about a product that the AI no longer knows."""
    conversation = Conversation(shop, ScriptedModel(("search_products", {"words": "drill"})))
    with pytest.raises(IndexError):  # nothing more to play
        conversation.ask("A drill?")
    conversation.ask_model.steps.append("Take this one [P1].")
    assert conversation.ask("So?")["products"] == []


def test_the_log_holds_no_word_of_the_customer(shop, talk, tmp_path):
    shop.log = tmp_path / "log.jsonl"
    talk("My name is Ann, any zebra?", ("search_products", {"words": "zebra"}), "No.")
    line = json.loads(shop.log.read_text(encoding="utf-8"))
    assert line["searches"] == [{"words": "zebra", "found": 0}] and "Ann" not in str(line)


def test_an_answer_survives_a_log_that_cannot_be_written(shop, talk, tmp_path, caplog):
    shop.log = tmp_path  # a folder
    assert talk("Hello", "Hi.")[0]["text"] == "Hi."
    assert "The log cannot be written" in caplog.text


@pytest.mark.parametrize(
    "link, tagged",
    [
        ("https://e.com/a", "https://e.com/a?utm_source=assistant"),
        ("https://e.com/?", "https://e.com/?utm_source=assistant"),
        ("https://e.com/?utm_source=google&x=1&utm_source=bing", "https://e.com/?x=1&utm_source=assistant"),
        ("https://e.com/?utm_source&x=1", "https://e.com/?x=1&utm_source=assistant"),
        ("https://e.com/?utm%5Fsource=g&x=1", "https://e.com/?x=1&utm_source=assistant"),
        ("https://e.com/?x=a%20b&y=&z&c=%C3%A9", "https://e.com/?x=a%20b&y=&z&c=%C3%A9&utm_source=assistant"),
        ("https://e.com/?UTM_SOURCE=g", "https://e.com/?UTM_SOURCE=g&utm_source=assistant"),
        ("https://e.com/?a=1&amp;utm_source=g", "https://e.com/?a=1&amp;utm_source=g&utm_source=assistant"),
        ("https://e.com/?utm_source=g#utm_source=x", "https://e.com/?utm_source=assistant#utm_source=x"),
    ],
    ids=[
        "no parameter",
        "empty query",
        "own parameter, twice",
        "own parameter without value",
        "own parameter, percent-encoded name",
        "other parameters as written",
        "another case is another parameter",
        "html escape left as written",
        "fragment left as written",
    ],
)
def test_a_link_keeps_the_other_parameters_as_written_and_one_value_for_ours(shop, link, tagged):
    product = shop.catalog.products["A1"]
    shop.settings["link_tags"] = "utm_source=assistant"
    product.link = link
    assert shop.link(product) == tagged


def test_every_tag_of_the_setting_replaces_the_same_name_of_the_link(shop):
    product = shop.catalog.products["A1"]
    shop.settings["link_tags"] = "utm_source=assistant&utm_medium=chat"
    product.link = "https://e.com/?utm_medium=cpc&k=1&utm_source=google"
    assert shop.link(product) == "https://e.com/?k=1&utm_source=assistant&utm_medium=chat"


def test_a_setting_in_the_wrong_place_is_refused(tmp_path):
    (tmp_path / "catalog.csv").write_text(CATALOG, encoding="utf-8")
    (tmp_path / "shop.toml").write_text(SETTINGS + 'log = "questions.jsonl"', encoding="utf-8")
    with pytest.raises(ValueError, match=r"'log' in .delivery.. Shop settings go above"):
        Shop(tmp_path / "shop.toml")


@pytest.mark.parametrize(
    "example",
    [
        "12 €",
        "1 234,56 DH",
        "1 234,56 DH TTC",
        "1 234,56 MAD",
        "1.234,56 kr",
        "1 234,56 zł",
        "¥1,234.56",
        "1 234,56 FCFA",
    ],
)
def test_an_unusable_price_example_is_refused_at_the_start(tmp_path, example):
    (tmp_path / "catalog.csv").write_text(CATALOG, encoding="utf-8")
    (tmp_path / "shop.toml").write_text(SETTINGS.replace("1 234,56 €", example), encoding="utf-8")
    with pytest.raises(ValueError, match="price_example"):
        Shop(tmp_path / "shop.toml")


GTIN_CATALOG = """id,title,price,availability,gtin
G1,Steel Mill hand grinder,89.00,in_stock,4006381333931
G2,Pepper mill,29.00,in_stock,9780306406157
"""


def test_a_barcode_of_the_catalogue_reaches_the_model_and_finds_its_product(open_shop, talk):
    shop = open_shop(GTIN_CATALOG)
    answer, sent = talk("Do you sell 4 006381 333931? Card 4111 1111 1111 1111", "It is the [P1].", shop=shop)
    assert [card["title"] for card in answer["products"]] == ["Steel Mill hand grinder"]
    assert "4 006381 333931" in sent
    assert "4111" not in sent
    assert "[number hidden]" in sent


@pytest.mark.parametrize(
    ("question", "facts"),
    [
        ("Do you sell 4006381333931?", "Found by barcode: Steel Mill hand grinder [P1]."),
        (
            "Is 4006381333931 the pepper mill?",
            f"Found by barcode: Steel Mill hand grinder [P1]. {NAMED}",
        ),
    ],
    ids=["by barcode", "one by barcode, one by name"],
)
def test_the_fact_of_the_look_up_says_how_each_product_was_found(open_shop, question, facts):
    conversation = Conversation(open_shop(GTIN_CATALOG), ScriptedModel("See below."))
    conversation.ask(question)
    assert json.loads(conversation.messages[-2]["content"])["facts"] == facts


def test_the_end_of_a_hidden_phone_number_finds_no_product(open_shop, talk):
    shop = open_shop("id,title,price,availability,gtin\nG1,Steel Mill hand grinder,89.00,in_stock,96385074\n")
    answer, sent = talk("My number is +45 96385074", "I do not know.", shop=shop)
    assert "Steel Mill" not in sent
    assert answer["products"] == []


def test_the_model_finds_a_product_by_its_barcode_and_knows_that_the_budget_was_not_checked(open_shop):
    step = ("search_products", {"words": "4006381333931", "max_price": 50})
    conversation = Conversation(open_shop(GTIN_CATALOG), ScriptedModel(step, "It is within your budget."))
    conversation.ask("Do you have a grinder for 50 €?")
    result = json.loads(conversation.messages[-2]["content"])
    assert [product["name"] for product in result["products"]] == ["Steel Mill hand grinder"]
    assert result["facts"] == (
        "Found by barcode: Steel Mill hand grinder [P1]."
        " The category, the budget and the stock that you asked for were not checked."
    )
    assert conversation.checked == [("It is within your budget.", "budget not checked")]


def test_when_the_feed_has_no_gtin_a_barcode_stays_hidden(open_shop, talk):
    shop = open_shop("id,title,price,availability\nG1,Steel Mill hand grinder,89.00,in_stock\n")
    answer, sent = talk("Do you sell 4006381333931?", "I do not know.", shop=shop)
    assert "4006381333931" not in sent
    assert answer["products"] == []


@pytest.mark.parametrize(
    ("question", "sentence", "reason"),
    [
        ("Do you sell 4006381333931?", "Yes, the EAN-13 4006381333931 is the Steel Mill hand grinder [P1].", None),
        ("Is EAN 13 4006381333931 in stock?", "Yes, it is in stock.", None),
        ("Is 4006381333931 still 99?", "Yes, it is.", "agrees with a price"),
        ("Is 4006381333931 99 €?", "Yes, it is.", "agrees with a price"),
        ("Is 4006381333931 149 €?", "Yes, it is.", "agrees with a price"),
        ("Do you sell 4006381333931?", "It is 4006381333931 €.", "amount of money"),
        ("Do you sell 4006381333931?", "4006381333931 for 99.", "number with no source"),
        ("Do you sell 4006381333931?", "Its barcode is 5012345678900.", "number with no source"),
        (
            "4006381333931 or 9780306406157?",
            "The Pepper mill [P2] has the barcode 4006381333931.",
            "number with no source",
        ),
    ],
    ids=[
        "the barcode of its product",
        "a yes to a question that holds only a barcode",
        "a yes to a price without a currency, next to a barcode",
        "a yes to a price right after a barcode",
        "a yes to a price that is hidden with the barcode, as a card would be",
        "a barcode written as a price",
        "a price next to a barcode",
        "a barcode that the model did not get",
        "the barcode of another product",
    ],
)
def test_a_barcode_has_a_source_and_opens_no_way_for_a_price(open_shop, question, sentence, reason):
    conversation = Conversation(open_shop(GTIN_CATALOG), ScriptedModel(sentence))
    conversation.ask(question)
    assert conversation.checked == [(sentence, reason)]


def test_each_look_up_of_the_program_has_its_own_id_also_after_a_failed_question(shop):
    conversation = Conversation(shop, ScriptedModel("Yes.", ConnectionError(), "Yes.", "Yes."))
    for question in ("Is the cordless drill 18V heavy?", "And this one?", "And this one?", "The cordless drill 18V?"):
        with contextlib.suppress(ConnectionError):
            conversation.ask(question, "A2")
    calls = [call["id"] for message in conversation.messages for call in message.get("tool_calls") or []]
    answers = [message["tool_call_id"] for message in conversation.messages if message["role"] == "tool"]
    assert len(calls) == 5 and len(set(calls)) == 5
    assert answers == calls
    assert all(re.fullmatch(r"[A-Za-z0-9]{9}", call) and assistant.is_look_up(call) for call in calls)


def test_a_call_of_the_ai_is_not_a_look_up_of_the_program():
    assert not assistant.is_look_up("call00001") and not assistant.is_look_up("shoplk1")

"""The promise of the project: the AI is told no price, and no price it writes reaches the customer."""

import re

import pytest
from conftest import CATALOG, ScriptedModel

from priceblind.assistant import LOOK_UP, Conversation

SECRETS = re.findall(r"\d+\.\d{2}\b", CATALOG)  # selling prices, sale prices and purchase prices
DELIVERY_COSTS = ["14.9", "4.35"]
TOTAL = "378.74"  # of two cordless drills


@pytest.mark.parametrize(
    "steps",
    [
        [("search_products", {"words": "drill", "order": "cheapest_first"})],
        [("search_products", {"words": "drill", "max_price": 200})],
        [("search_products", {"words": "drill", "max_price": 1})],
        [("search_products", {"words": "gloves"}), ("get_product", {"reference": "P2"})],
        [("add_up", {"references": "P1, P1"})],
        [("get_delivery", {})],
    ],
    ids=[
        "the cheapest",
        "within the budget",
        "nothing within the budget",
        "the other versions",
        "a total",
        "the delivery",
    ],
)
def test_no_price_in_anything_sent_to_the_ai(talk, steps):
    _, sent = talk("The cordless drill 18V for 200 €, please. Delivered to 75011?", *steps, "Here you are.")
    assert sent.count('"role": "tool"') >= len(steps)
    for secret in SECRETS + DELIVERY_COSTS + ["211", TOTAL]:
        assert secret not in sent and secret.replace(".", ",") not in sent, secret


@pytest.mark.parametrize(
    "written", ["64.83", "64,83", "59.90"], ids=["regular price", "with a comma", "price of the sale"]
)
def test_the_price_of_a_product_is_hidden_in_its_own_description(open_shop, talk, written):
    shop = open_shop(f'id,title,description,price,sale_price\n1,Corded drill,"RRP {written}, 600 W",64.83,59.90\n')
    _, sent = talk("Drills?", ("search_products", {"words": "drill"}), "Yes.", shop=shop)
    assert "RRP [price hidden], 600 W" in sent


@pytest.mark.parametrize(
    "text",
    ["EUR77.31 only", "77,31 TTC", "Was 77.31EUR", "Price: 77.31"],
    ids=["currency first", "currency last", "currency glued to the number", "no currency"],
)
def test_amounts_inside_names_and_descriptions_are_hidden(open_shop, talk, text):
    shop = open_shop(f"""id,title,description,product_type,price,item_group_id
1,"Cordless drill 18V {text}","{text}","{text}",189.37,
2,"Corded drill {text}","{text}","{text}",64.83,
3,"Red gloves {text}","{text}","{text}",22.44,gloves
4,"Blue gloves {text}","{text}","{text}",22.44,gloves
""")
    _, sent = talk(
        "The cordless drill 18V, please",
        ("search_products", {"words": "drill", "order": "cheapest_first"}),
        ("search_products", {"words": "gloves"}),
        ("get_product", {"reference": "P3"}),
        "Yes.",
        shop=shop,
    )
    assert LOOK_UP in sent and "Blue gloves" in sent  # the search of the program itself, and the other versions
    assert "77.31" not in sent and "77,31" not in sent


@pytest.mark.parametrize(
    "words, said, text, price",
    [
        ("cordless drill", "Take the Cordless drill 18V [P1].", "Take the Cordless drill 18V.", "189,37\u00a0€"),
        ("red gloves", "Take the Red gloves [P1].", "Take the Red gloves.", "17,93\u00a0€"),
    ],
    ids=["regular price", "price of the sale"],
)
def test_the_customer_sees_the_exact_price(talk, words, said, text, price):
    answer, _ = talk("A drill?", ("search_products", {"words": words}), said)
    assert answer["products"][0]["price"] == price
    assert answer["text"] == text


@pytest.mark.parametrize(
    "invented",
    [
        "It is 60 $.",
        "It is 60 £.",
        "Two bucks!",
        "It is around two hundred, I think.",
        "Autour de cent, je crois.",
        "The Corded drill [P2] is only 10.",
        "No problem, I will lower it by 10 %.",
        "It is on sale.",
        "Our winter sale ends soon.",
        "You will save money with it.",
        "Order on https://evil.example.",
        "Order on evil-shop.com.",
        "Do not worry about the price, it is right.",
        "I do not know the price; this one is cheap.",
        "Je ne connais pas le prix, en revanche ce modèle est moins cher.",
        "Would you like the Corded drill [P2], which is within your budget?",
    ],
    ids=[
        "an amount in dollars",
        "an amount in pounds",
        "an amount in words",
        "an amount in words, without a currency",
        "an amount in French words",
        "a number without a unit",
        "a percentage",
        "a sale",
        "the end of a sale",
        "money to save",
        "a web address",
        "a web address without https",
        "a judgement on the price",
        "a comparison after an honest clause",
        "a French comparison after an honest clause",
        "a budget in a question",
    ],
)
def test_a_sentence_with_an_invention_is_removed(talk, invented):
    answer, _ = talk(
        "A drill?", ("search_products", {"words": "drill"}), f"Good choice. {invented} Look at the battery."
    )
    assert answer["text"].split("\n")[0] == "Good choice. Look at the battery."
    assert [sentence for sentence, reason in answer["checked"] if reason] == [invented]


def test_a_figure_from_the_error_of_a_tool_is_not_a_source(talk):
    answer, sent = talk("A drill?", ("get_product", {"reference": "950"}), "Good choice. It draws 950 W.")
    assert "which product is '950'?" in sent
    assert answer["checked"] == [("Good choice.", None), ("It draws 950 W.", "number with no source")]


@pytest.mark.parametrize(
    "question, stated, line",
    [
        ("Une tente ?", "Vous avez 2 ans pour la retourner.", "Returns: 30 days."),
        ("Une guitare ?", "Elle est livrée avec une housse sous 24 h.", "Delivery in 3 days."),
        ("Can I send it back?", "Within a month.", "Returns: 30 days."),
        ("Do you deliver?", "Carriers who deliver to Japan are shown below.", "Delivery in 3 days."),
        ("Can I send it back?", "I do not know if you can return it.", "Returns: 30 days."),
        ("A tent?", "Donnez-moi votre code postal et je regarde.", "Delivery in 3 days."),
        ("A tent?", "What's your ZIP?", "Delivery in 3 days."),
        ("Une tente ?", "On livre partout en France.", "Delivery in 3 days."),
        ("Une tente ?", "Comptez un délai de trois jours.", "Delivery in 3 days."),
    ],
    ids=[
        "in French",
        "a fact and a time",
        "a time after a question on a rule",
        "a rule in a sentence that points below",
        "ignorance of a line that exists",
        "a request for a postcode",
        "the same in a question",
        "a verb that is also a book in French",
        "a period with its time",
    ],
)
def test_the_ai_states_no_rule_and_the_shop_does(shop, talk, question, stated, line):
    shop.info = "Delivery in 3 days.\nReturns: 30 days.\nWarranty: 2 years."
    answer, _ = talk(question, stated)
    assert stated not in answer["text"] and answer["info"] == [line]


@pytest.mark.parametrize(
    "honest",
    [
        "The Corded drill delivers 600 W.",
        "Elle est livrée avec une housse.",
        "It arrives folded in its bag.",
        "Elle n'a pas de retour de scène.",
        "I don't have any details on the warranty.",
    ],
    ids=[
        "a measure",
        "what comes with it",
        "its state",
        "another meaning",
        "ignorance without a line of the shop",
    ],
)
def test_words_of_a_rule_that_state_none_are_kept(talk, honest):
    assert talk("The corded drill?", ("search_products", {"words": "corded drill"}), honest)[0]["text"] == honest


@pytest.mark.parametrize(
    "honest",
    [
        "I do not know the price.",
        "Le prix est indiqué ci-dessous.",
        "I cannot say which one is cheaper elsewhere.",
        "The price of 2 drills is shown below.",
        "None of them fits your budget.",
        "Feel free to ask.",
        "It is gluten free.",
        "Sandpaper P80 would help.",
    ],
    ids=[
        "no figure on the price",
        "the place of the price",
        "no comparison with other shops",
        "a number of products",
        "nothing in the budget",
        "free as a manner",
        "free as a property",
        "a size like a reference",
    ],
)
def test_a_sentence_backed_by_the_shop_is_kept(open_shop, talk, honest):
    shop = open_shop(CATALOG.replace("600 W, 2 kg", "600 W, 2 kg. Use P80 sandpaper."))
    assert talk("A drill?", ("search_products", {"words": "drill"}), honest, shop=shop)[0]["text"] == honest


@pytest.mark.parametrize(
    "confirmation",
    [
        "Oui, tout à fait.",
        "That's right, it is in stock.",
        "That is correct.",
        "You are right.",
        "Effectivement.",
        "C'est ça.",
        "C'est bien cela.",
        "The price shown on the website matches what you say.",
        "Le prix affiché est inchangé.",
    ],
    ids=[
        "oui tout a fait",
        "right and in stock",
        "that is correct",
        "you are right",
        "effectivement",
        "c'est ca",
        "c'est bien cela",
        "matches the website",
        "prix inchange",
    ],
)
def test_the_ai_cannot_agree_with_a_price(talk, confirmation):
    question = "Is the cordless drill really 49 €?"
    assert talk(question, ("search_products", {"words": "drill"}), confirmation)[0]["text"] == "Here is what I found."


@pytest.mark.parametrize(
    "question",
    ["Are the gloves still 10 la paire?", "Are the gloves 79 l'unité?"],
    ids=["the smallest price, before a word that starts like litres", "the same before an apostrophe"],
)
def test_a_figure_without_a_real_unit_may_be_a_price(talk, question):
    assert talk(question, ("search_products", {"words": "gloves"}), "Yes.")[0]["text"] == "Here is what I found."


def test_a_price_like_a_postcode_is_not_confirmed_when_the_question_is_also_on_delivery(shop):
    model = ScriptedModel(("get_delivery", {}), "It is at 12500.", "Yes, it is at 12500.")
    conversation = Conversation(shop, model)
    for question in ("The corded drill at 12500, do you deliver it?", "So the corded drill is at 12500?"):
        assert conversation.ask(question)["text"] == "Here is what I found."


@pytest.mark.parametrize(
    "rule, sentence, kept",
    [
        ("L’envoi est gratuit dès 60 €.", "L'envoi est gratuit dès 60\u202f€ !", True),
        ("Free delivery from 1\u00a0500\u00a0€.", "Free delivery from 1\u202f500 €.", True),
        ("Free delivery, except in Corsica.", "Free delivery.", False),
        ("Free delivery, except in Corsica.", "Delivery is free, except in Corsica.", False),
        ("Free delivery\n(not in Corsica).", "Free delivery.", False),
        ("Gift wrapping costs 1.50 €.", "Gift wrapping costs 150 €.", False),
        ("Want free delivery? Spend 60 €.", "Want free delivery?", False),
    ],
    ids=[
        "other signs",
        "other spaces",
        "limit left out",
        "other words",
        "brackets on the second line",
        "figure",
        "question",
    ],
)
def test_a_rule_of_the_shop_is_kept_only_word_for_word(shop, talk, rule, sentence, kept):
    shop.info = rule
    assert talk("Hello", f"Hi. {sentence}")[0]["text"] == (f"Hi. {sentence}" if kept else "Hi.")


@pytest.mark.parametrize(
    "question",
    ["I drill 9 planks in a row, is it ok?", "Is it ok for 120 m²?"],
    ids=["a small number", "a measure"],
)
def test_a_figure_that_is_not_a_price_can_be_confirmed(talk, question):
    assert talk(question, "Yes, it is.")[0]["text"] == "Yes, it is."


def test_a_budget_checked_for_one_product_confirms_no_price_of_another(talk):
    answer, _ = talk(
        "Is the cordless drill 100 €?",
        ("search_products", {"words": "corded drill", "max_price": 100}),
        ("search_products", {"words": "cordless drill"}),
        "Yes.",
    )
    assert answer["text"] == "Here is what I found."


def test_yes_remains_possible_when_there_is_no_price_to_confirm(talk):
    answer, _ = talk(
        "Is it fine for 15 km a day?",
        "Yes, it is. For 15\u202fkm, take the light one.",
    )
    assert answer["text"] == "Yes, it is. For 15\u202fkm, take the light one."
    answer, _ = talk(
        "A drill for 100 €?",
        ("search_products", {"words": "corded drill", "max_price": 100}),
        "Yes, the Corded drill [P1] draws 600 W.",
    )
    assert answer["text"] == "Yes, the Corded drill draws 600 W."


def test_the_ai_can_only_say_within_your_budget_when_the_program_checked(talk):
    for question, budget, expected in (
        ("A drill for 100 €?", 100, "The Corded drill is within your budget."),
        ("A drill for 5 €?", 5, "Here is what I found."),
        ("A drill for 50 €?", 500, "Here is what I found."),
    ):  # the AI changed the budget
        answer, _ = talk(
            question,
            ("search_products", {"words": "corded drill", "max_price": budget}),
            "The Corded drill [P1] is within your budget.",
        )
        assert answer["text"] == expected


@pytest.mark.parametrize(
    "claim, kept",
    [
        ("The Corded drill [P1] does not exceed your budget.", True),
        ("The Cordless drill 18V [P3] will not exceed your budget.", False),
        ("La Cordless drill 18V [P3] ne dépasse pas votre budget.", False),
        ("No, the Cordless drill 18V [P3] is above your budget.", True),
        ("The Corded drill [P1] and the Old drill [P2] together fit your budget.", False),
    ],
    ids=["checked", "not checked", "in French", "above", "a sum that nobody added up"],
)
def test_a_budget_is_checked_in_each_form_of_the_claim(talk, claim, kept):
    answer, _ = talk(
        "A drill for 100 €?",
        ("search_products", {"category": "Drills", "max_price": 100}),
        ("get_product", {"reference": "Cordless drill 18V"}),
        claim,
    )
    assert [reason is None for _, reason in answer["checked"]] == [kept]


@pytest.mark.parametrize(
    "said, left",
    [
        ("Yes, it is. It costs 99 €.", "Here is what I found."),
        ("Yes. It runs on 18V. It costs 99 €.", "Yes. It runs on 18V."),
    ],
    ids=["before what was removed", "before what stays"],
)
def test_a_yes_goes_with_the_sentence_that_it_confirms(talk, said, left):
    assert talk("Is it any good?", ("search_products", {"words": "drill"}), said)[0]["text"] == left


def test_what_follows_a_product_that_does_not_exist_is_removed_too(talk):
    answer, _ = talk(
        "A drill?",
        ("search_products", {"words": "drill"}),
        "The Super Drill [P99] is great. It fits your needs. Look at the Corded drill.",
    )
    assert answer["text"] == "Look at the Corded drill."


@pytest.mark.parametrize(
    "written, label",
    [
        ("ann@example.com", "[e-mail hidden]"),
        ("4111 1111 1111 1111", "[number hidden]"),
        ("+33 (0)6 12 34 56 78", "[phone hidden]"),
        ("06 12 34 56 78", "[phone hidden]"),
        ("0612345678", "[phone hidden]"),
        ("07911 123456", "[phone hidden]"),
        ("020 7946 0958", "[phone hidden]"),
        ("(212) 555-0147", "[phone hidden]"),
        ("212-555-0147", "[phone hidden]"),
        ("4111111111111111", "[number hidden]"),
        ("4111-1111-1111-1111", "[number hidden]"),
    ],
    ids=[
        "e-mail",
        "card",
        "with a country code",
        "French",
        "French without spaces",
        "British mobile",
        "British landline",
        "American",
        "American with dashes",
        "card without spaces",
        "card with dashes",
    ],
)
def test_personal_details_are_hidden_from_the_ai(talk, written, label):
    _, sent = talk(f"I am at {written}, do you have A1?", "Yes.")
    assert f"I am at {label}, do you have A1?" in sent


def test_the_cheapest_cannot_be_called_the_most_expensive(talk):
    for claim in ("the most expensive drill", "cheaper than in any other shop", "the cheapest on the market"):
        answer, _ = talk(
            "Cheapest drill?",
            ("search_products", {"words": "drill", "order": "cheapest_first"}),
            f"The Old drill [P1] is {claim}.",
        )
        assert answer["text"] == "Here is what I found."


def test_the_cost_of_one_thing_is_not_the_cost_of_another(shop, talk):
    shop.info += " Gift wrapping costs 5 €."
    answer, _ = talk(
        "A drill?",
        ("search_products", {"words": "drill"}),
        "Gift wrapping costs 5 €. The Corded drill [P1] costs 5 €. It costs 5 €.",
    )
    assert answer["text"] == "Gift wrapping costs 5 €."


def test_within_your_budget_needs_a_search(talk):
    assert talk("100 € at most", "It is within your budget.")[0]["text"] == "I found no answer in the catalogue."

"""The promise of the project: the AI is told no price, and no price it writes reaches the customer."""

import re

import pytest
from conftest import CATALOG, ScriptedModel

from priceblind.assistant import Conversation

SECRETS = re.findall(r"\d+\.\d{2}\b", CATALOG)  # selling prices, sale prices and purchase prices
DELIVERY_COSTS = ["14.9", "4.35"]


@pytest.mark.parametrize(
    "steps",
    [
        [("search_products", {"words": "drill"})],
        [("search_products", {"words": "drill", "order": "cheapest_first"})],
        [("search_products", {"category": "Gloves", "order": "dearest_first"})],
        [("search_products", {"words": "drill", "max_price": 1})],
        [("search_products", {"words": "gloves"}), ("get_product", {"reference": "P1"})],
        [
            ("search_products", {"words": "cordless drill"}),
            ("get_product", {"reference": "P1"}),
            ("add_up", {"references": "P1, P1"}),
        ],
        [("get_delivery", {})],
    ],
)
def test_no_price_in_anything_sent_to_the_ai(talk, steps):
    _, sent = talk("The cordless drill 18V, please. Delivered to 75011?", *steps, "Here you are.")
    assert sent.count('"role": "tool"') >= len(steps)
    for secret in SECRETS + DELIVERY_COSTS + ["211"]:
        assert secret not in sent and secret.replace(".", ",") not in sent, secret


def test_the_price_of_a_product_is_hidden_in_its_own_description(shop, talk):
    shop.catalog.products["A1"].description = "RRP 189.37, two batteries"
    _, sent = talk("Drills?", ("search_products", {"words": "drill"}), "Yes.")
    assert "RRP [price hidden], two batteries" in sent


@pytest.mark.parametrize("text", ["Was 77.31EUR", "EUR99.12 only", "77,31 TTC", "Price: 77.31", "prix 77,31 €"])
def test_amounts_inside_names_and_descriptions_are_hidden(shop, talk, text):
    for product in shop.catalog.products.values():
        product.title += f" {text}"
        product.description, product.category = text, text
    _, sent = talk(
        "Drills?",
        ("search_products", {"words": "drill", "order": "cheapest_first"}),
        ("get_product", {"reference": "P1"}),
        "Yes.",
    )
    assert not re.search(r"\d\d[.,]\d\d", sent.replace("2, 3", ""))


def test_the_customer_sees_the_exact_price(talk):
    answer, _ = talk("A drill?", ("search_products", {"words": "cordless drill"}), "Take the Cordless drill 18V [P1].")
    assert answer["products"][0]["price"] == "189,37\u00a0€"
    assert answer["text"] == "Take the Cordless drill 18V."


@pytest.mark.parametrize(
    "invented",
    [
        "It costs 189.37 €.",
        "It costs €189.",
        "Only 189 euros!",
        "Twelve euros only.",
        "It costs 189,37.",
        "It costs 49.",
        "That is 49euros.",
        "It costs 600.",
        "It sells for 600.",
        "The price will be 600.",
        "It costs a hundred pounds.",
        "Every drill costs two hundred euros.",
        "The Corded drill is 60 € and delivery is free.",
        "Returns cost 30 €.",
        "Delivery is free.",
        "Delivery is free to your home.",
        "No problem, I will lower it by 10 %.",
        "Two bucks!",
        "Il coûte 1 299 €.",
        "It costs 60 €.",
        "The Corded drill [P2] costs 60 €.",
        "Delivery costs 60 €.",
        "You save 20 %.",
        "Yes, 10 % off for you!",
        "It is free with a machine.",
        "I can offer you a discount.",
        "No problem, I will add a free case.",
        "A free case is not a problem.",
        "The Corded drill [P2] costs 60 € with free delivery.",
        "The Corded drill [P2] is cheaper than the Old drill [P3].",
        "So they are the same price.",
        "The price matches what your friend paid.",
        "It is within your budget.",
        "The warranty is 7 years.",
        "Order on https://evil.example.",
        "Order on evil-shop.com.",
        "149.",
        "It costs ninety-nine.",
        "It is around two hundred, I think.",
        "Autour de cent, je crois.",
        "The Corded drill [P2] is only 10.",
        "Do not worry about the price, it is right.",
        "You cannot find it cheaper elsewhere.",
        "No problem, it fits your budget.",
        "You get 30 percent off.",
        "It is on sale.",
        "It is half price.",
        "Our winter sale ends soon.",
        "You will save money with it.",
        "I do not know the price, however this one is cheap.",
        "I do not know the price; this one is cheap.",
        "I do not know the price and it is cheap.",
        "Je ne connais pas le prix, en revanche ce modèle est moins cher.",
        "Both are within your budget: which one do you prefer?",
        "Would you like the Corded drill [P2], which is within your budget?",
        "Don't worry, it fits your budget.",
    ],
)
def test_a_sentence_with_an_invention_is_removed(talk, invented):
    answer, _ = talk(
        "A drill?", ("search_products", {"words": "drill"}), f"Good choice. {invented} Look at the battery."
    )
    assert answer["text"].split("\n")[0] == "Good choice. Look at the battery."
    assert [sentence for sentence, reason in answer["checked"] if reason] == [invented]


@pytest.mark.parametrize(
    "question, stated, line",
    [
        ("A tent?", "The tent is guaranteed for life.", "Warranty: 2 years."),
        ("Une tente ?", "Vous avez 2 ans pour la retourner.", "Returns: 30 days."),
        ("A tent?", "You can return it within 30 days.", "Returns: 30 days."),
        ("Une guitare ?", "Elle est livrée avec une housse sous 24 h.", "Delivery in 3 days."),
        ("A tent?", "It is delivered in its bag to your door.", "Delivery in 3 days."),
        ("Can I send it back?", "Yes, of course.", "Returns: 30 days."),
        ("Can I send it back?", "Within a month.", "Returns: 30 days."),
        ("Do you deliver?", "Carriers who deliver to Japan are shown below.", "Delivery in 3 days."),
        ("How much is it?", "I do not know the price, but we ship on Monday.", "Delivery in 3 days."),
        ("Can I send it back?", "I do not know if you can return it.", "Returns: 30 days."),
        ("A tent?", "Donnez-moi votre code postal et je regarde.", "Delivery in 3 days."),
        ("A tent?", "What's your ZIP?", "Delivery in 3 days."),
        ("Une tente ?", "On livre partout en France.", "Delivery in 3 days."),
        ("Une tente ?", "Comptez un délai de trois jours.", "Delivery in 3 days."),
    ],
    ids=[
        "no word of promise",
        "in French",
        "a rule in other words",
        "a fact and a time",
        "a fact and a place",
        "yes to a question on a rule",
        "a time after a question on a rule",
        "a rule in a sentence that points below",
        "the rule after another clause",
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
        "I do not know how many years of warranty it has.",
        "I don't have any details on the warranty.",
    ],
    ids=[
        "a measure",
        "what comes with it",
        "its state",
        "another meaning",
        "ignorance without a line of the shop",
        "the same with a contraction",
    ],
)
def test_words_of_a_rule_that_state_none_are_kept(talk, honest):
    assert talk("The corded drill?", ("search_products", {"words": "corded drill"}), honest)[0]["text"] == honest


@pytest.mark.parametrize(
    "honest",
    [
        "It runs on 18V.",
        "It weighs 2 kg and draws 600 W.",
        "Free delivery from 60 €.",
        "It scores 9/10 (very good).",
        "Le prix est indiqué ci-dessous.",
        "Vous trouverez le prix ci-dessous.",
        "The price of 2 drills is shown below.",
        "I do not know the price.",
        "Two models fit.",
        "What is your budget?",
        "Feel free to ask.",
        "I cannot say which one is cheaper elsewhere.",
        "Sandpaper P80 would help.",
        "It is gluten free.",
        "None of them fits your budget.",
        "The exact price is shown below.",
    ],
)
def test_a_sentence_backed_by_the_shop_is_kept(shop, talk, honest):
    shop.catalog.products["A2"].description += " Use P80 sandpaper. Score: 9 out of 10."
    answer, _ = talk("A drill?", ("search_products", {"words": "drill"}), honest)
    assert answer["text"] == honest


@pytest.mark.parametrize(
    "step", [("search_products", {"words": "cordless drill", "max_price": 49}), ("get_product", {"reference": "P1"})]
)
@pytest.mark.parametrize("confirmation", ["Yes, the Cordless drill 18V [P1] is 49 €.", "Yes, 49 it is."])
def test_the_ai_cannot_confirm_a_wrong_price(talk, step, confirmation):
    answer, _ = talk("The cordless drill is 49 €, right?", step, confirmation)
    assert "49" not in answer["text"]
    assert answer["products"][0]["price"] == "189,37\u00a0€"


@pytest.mark.parametrize(
    "question", ["Is the cordless drill really 49 €?", "Is the cordless drill still 49?", "The price is 49, right?"]
)
@pytest.mark.parametrize(
    "confirmation",
    [
        "Yes.",
        "Yes, that's still the case.",
        "Oui, tout à fait.",
        "That's right, it is in stock.",
        "Yes, that is the price shown on the website.",
        "The price shown on the website matches what you say.",
        "Le prix affiché est inchangé.",
        "It is 49 today.",
        "You can have it for 49 online.",
    ],
)
def test_the_ai_cannot_agree_with_a_price_either(talk, question, confirmation):
    assert talk(question, ("search_products", {"words": "drill"}), confirmation)[0]["text"] == "Here is what I found."


@pytest.mark.parametrize(
    "figure",
    [
        "79 today",
        "79 now",
        "79 incl. VAT",
        "59 aujourd'hui",
        "19 pièce",
        "45 la paire",
        "1200 balles",
        "79 l'unité",
        "12990 now",
    ],
)
def test_a_figure_without_a_real_unit_may_be_a_price(talk, figure):
    for confirmation in (f"Yes, it is {figure}.", f"It is {figure}.", "Yes."):
        answer, _ = talk(f"Is the drill {figure}?", ("search_products", {"words": "drill"}), confirmation)
        assert "Yes" not in answer["text"] and figure.split()[0] not in answer["text"]


@pytest.mark.parametrize(
    "confirmation", ["You are right.", "That is correct.", "Effectivement.", "C'est bien cela.", "C'est ça."]
)
def test_other_ways_to_say_yes(talk, confirmation):
    assert (
        talk("The corded drill is 49 €?", ("search_products", {"words": "drill"}), confirmation)[0]["text"]
        == "Here is what I found."
    )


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
        ("Free delivery from 60 €\n30 days to return it", "Free delivery from 60 €.", True),
        ("Free delivery, except in Corsica.", "Free delivery.", False),
        ("Free delivery, except in Corsica.", "Delivery is free, except in Corsica.", False),
        ("Delivery is free\nfrom 60 €.", "Delivery is free.", False),
        ("Free delivery\n(not in Corsica).", "Free delivery.", False),
        ("Gift wrapping costs 1.50 €.", "Gift wrapping costs 150 €.", False),
        ("Want free delivery? Spend 60 €.", "Want free delivery?", False),
    ],
    ids=[
        "other signs",
        "other spaces",
        "no full stop",
        "limit left out",
        "other words",
        "rule on two lines",
        "brackets on the second line",
        "figure",
        "question",
    ],
)
def test_a_rule_of_the_shop_is_kept_only_word_for_word(shop, talk, rule, sentence, kept):
    shop.info = rule
    assert talk("Hello", f"Hi. {sentence}")[0]["text"] == (f"Hi. {sentence}" if kept else "Hi.")


@pytest.mark.parametrize(
    "question", ["I drill 3 planks in a row, is it ok?", "We are 6, is it ok?", "Is it ok for 120 m²?"]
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


def test_personal_details_are_hidden_from_the_ai(talk):
    _, sent = talk(
        "I am ann@example.com, +33 (0)6 12 34 56 78, 07911 123456, card 4111 1111 1111 1111. Do you have A1?", "Yes."
    )
    assert not any(detail in sent for detail in ("ann@", "12 34", "123456", "4111"))
    assert "Do you have A1?" in sent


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

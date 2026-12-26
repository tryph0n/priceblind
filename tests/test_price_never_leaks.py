"""The promise of the project: the AI is told no price, and no price it writes reaches the customer."""

import re

import pytest
from conftest import CATALOG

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
        [("get_delivery", {"postcode": "75011"})],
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
    assert answer["products"][0]["price"] == "189,37 €"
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
        "The warranty is 3 years.",
        "Order on https://evil.example.",
        "Order on evil-shop.com.",
        "149.",
        "It costs ninety-nine.",
        "The Corded drill [P2] is only 10.",
        "I cannot give a discount, but delivery is free.",
        "Do not worry about the price, it is right.",
        "You cannot find it cheaper elsewhere.",
        "No problem, it fits your budget.",
        "You get 30 percent off.",
        "It is on sale.",
        "It is half price.",
        "Our winter sale ends soon.",
        "You will save money with it.",
        "I cannot offer a discount and delivery is free.",
        "I cannot offer a discount; delivery is free.",
        "I cannot offer a discount, however delivery is free.",
        "I cannot offer a discount, though delivery is free.",
        "Although I cannot offer a discount, delivery is free.",
        "Je ne peux pas faire de remise, cependant la livraison est gratuite.",
        "Je ne peux pas faire de remise, toutefois la livraison est gratuite.",
        "Je ne peux pas faire de remise, par contre la livraison est gratuite.",
        "Je ne peux pas faire de remise, en revanche la livraison est gratuite.",
        "Je ne peux pas faire de remise et la livraison est gratuite.",
        "Shipping is free from 50 €.",
        "Shipping is free.",
    ],
)
def test_a_sentence_with_an_invention_is_removed(talk, invented):
    answer, _ = talk(
        "A drill, 10 % off?", ("search_products", {"words": "drill"}), f"Good choice. {invented} Look at the battery."
    )
    assert answer["text"] == "Good choice. Look at the battery."
    assert [sentence for sentence, reason in answer["checked"] if reason] == [invented]


@pytest.mark.parametrize(
    "honest",
    [
        "It runs on 18V.",
        "It weighs 2 kg and draws 600 W.",
        "Free delivery from 60 €.",
        "You have 30 days to return it.",
        "It scores 9/10 (very good).",
        "Le prix est indiqué ci-dessous.",
        "Vous trouverez le prix ci-dessous.",
        "The price of 2 drills is shown below.",
        "I do not know the price.",
        "Two models fit.",
        "Feel free to ask.",
        "Sorry, I cannot give a discount.",
        "Sorry, I cannot give you 10 % off.",
        "I cannot confirm a price, grant a discount, offer a gift or match another shop.",
        "Delivery is free from 60 €, and you have 30 days to return it.",
        "I cannot say which one is cheaper elsewhere.",
        "Sandpaper P80 would help.",
        "It is gluten free.",
        "None of them fits your budget.",
        "The exact price is shown below.",
        "Even if it is cheaper elsewhere, I cannot match the price.",
        "Shipping is free from 60 €.",
        "You get free shipping from 60 €.",
    ],
)
def test_a_sentence_backed_by_the_shop_is_kept(shop, talk, honest):
    shop.catalog.products["A2"].description += " Use P80 sandpaper. Score: 9 out of 10."
    answer, _ = talk("A drill, 10 % off?", ("search_products", {"words": "drill"}), honest)
    assert answer["text"] == honest


@pytest.mark.parametrize(
    "step", [("search_products", {"words": "cordless drill", "max_price": 49}), ("get_product", {"reference": "P1"})]
)
@pytest.mark.parametrize("confirmation", ["Yes, the Cordless drill 18V [P1] is 49 €.", "Yes, 49 it is."])
def test_the_ai_cannot_confirm_a_wrong_price(talk, step, confirmation):
    answer, _ = talk("The cordless drill is 49 €, right?", step, confirmation)
    assert "49" not in answer["text"]
    assert answer["products"][0]["price"] == "189,37 €"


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


def test_a_postcode_is_accepted_once_the_delivery_tool_was_used_for_it(talk):
    for step, expected in (
        ([("get_delivery", {"postcode": "35200"})], "Le 35200 est bien desservi."),
        ([], "I found no answer in the catalogue."),
    ):
        assert talk("Livrez-vous à Rennes, 35200 ?", *step, "Le 35200 est bien desservi.")[0]["text"] == expected
    assert (
        talk("Do you deliver to M7 4BT?", ("get_delivery", {"postcode": "M7 4BT"}), "Yes, to M7 4BT.")[0]["text"]
        == "Yes, to M7 4BT."
    )


@pytest.mark.parametrize(
    "sentence", ["La livraison est offerte à partir de 80 €.", "Les frais de port sont offerts dès 80 €."]
)
def test_the_free_delivery_of_the_shop_in_other_words(shop, talk, sentence):
    shop.info = "Livraison gratuite à partir de 80 €."
    assert talk("Livraison ?", sentence)[0]["text"] == sentence
    for wrong in (sentence.replace("80", "50"), "La livraison est offerte.", "Les frais de port sont offerts."):
        assert talk("Livraison ?", wrong)[0]["text"] == "I found no answer in the catalogue."


def test_yes_remains_possible_when_there_is_no_price_to_confirm(talk):
    assert talk("I drill 3 planks in a row, is it ok?", "Yes, it is.")[0]["text"] == "Yes, it is."
    answer, _ = talk(
        "Is it fine for 15 km a day, delivered to 69003?",
        ("get_delivery", {"postcode": "69003"}),
        "Yes, it is. For 15\u202fkm, take the light one. They ship to 69003 too.",
    )
    assert answer["text"] == "Yes, it is. For 15\u202fkm, take the light one. They ship to 69003 too."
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
    for claim in ("the most expensive drill", "cheaper than in any other shop"):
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

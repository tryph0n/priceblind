"""The promise of the project: the AI is told no price, and no price it writes reaches the customer."""

import re
import time
from decimal import Decimal

import pytest
from conftest import CATALOG, ScriptedModel
from false_messages_api import call, text, thinking

from priceblind.assistant import LOOK_UP, Conversation, title_for_ai
from priceblind.guard import hide_amounts, hide_personal, hide_told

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


def test_no_price_of_the_product_of_the_page_in_anything_sent_to_the_ai(shop):
    model = ScriptedModel("Yes [P1].", "Yes [P2].", "Yes [P1].")
    conversation = Conversation(shop, model)
    for page in ("A1", "gloves", "A1"):
        conversation.ask("Is this one good?", page)
    sent = "\n".join(model.sent + model.checks)
    assert "Cordless drill 18V" in sent and "Red gloves" in sent
    assert [secret for secret in [*SECRETS, "211"] if secret in sent or secret.replace(".", ",") in sent] == []


@pytest.mark.parametrize(
    "written",
    ["1264.83", "1264,83", "1259.90", "1 264,83", "1,264.83"],
    ids=["regular price", "with a comma", "price of the sale", "a space in the thousands", "a sign in the thousands"],
)
def test_the_price_of_a_product_is_hidden_in_its_own_description(open_shop, talk, written):
    shop = open_shop(f'id,title,description,price,sale_price\n1,Corded drill,"RRP {written}, 600 W",1264.83,1259.90\n')
    _, sent = talk("Drills?", ("search_products", {"words": "drill"}), "Yes.", shop=shop)
    assert "RRP [price hidden], 600 W" in sent


def test_no_price_in_any_request_of_the_messages_api(claude_shop, messages_api):
    """The other way to speak to a model: the page, each tool, and a price that the customer repeats."""
    messages_api.steps += [
        [text("Yes.")],
        [thinking("...", "S1"), call("toolu_1", "search_products", words="drill", max_price=200)],
        [call("toolu_2", "get_product", reference="P1"), call("toolu_3", "add_up", references="P1, P1")],
        [thinking("...", "S2"), call("toolu_4", "get_delivery")],
        [text("It has two batteries.")],
    ]
    conversation = Conversation(claude_shop)
    first = conversation.ask("The Cordless drill 18V is 99 €, right?")
    assert "189,37" in first["text"]
    conversation.ask("Why 189.37?", "gloves")
    sent = "\n".join(messages_api.sent + messages_api.checks)
    assert sent.count("tool_result") > 4 and "Why [price hidden]?" in sent and messages_api.checks
    secrets = [*SECRETS, *DELIVERY_COSTS, "211", TOTAL]
    assert [secret for secret in secrets if secret in sent or secret.replace(".", ",") in sent] == []


def test_a_price_told_by_the_program_never_goes_to_the_ai_even_when_the_customer_repeats_it(shop):
    """The program compares two prices in a sentence, for the customer only. Then two questions fail."""
    model = ScriptedModel("Yes.", ConnectionError(), TimeoutError(), "It has two batteries.")
    conversation = Conversation(shop, model)
    answer = conversation.ask("The Cordless drill 18V is 99 €, right?")
    assert "189,37" in answer["text"]
    with pytest.raises(ConnectionError):
        conversation.ask("Is 189,37 € the price of today?")
    with pytest.raises(TimeoutError):
        conversation.ask("So 189 € and not 99?")
    conversation.ask("Why 189.37?")
    assert "Why [price hidden]?" in model.sent[-1]
    sent = "\n".join(model.sent)
    assert "189" not in sent
    assert [secret for secret in SECRETS if secret in sent or secret.replace(".", ",") in sent] == []


def test_the_safety_check_gets_no_price_and_no_phone_number(shop):
    """The program adds its price sentence and the contact line to the first answer. The customer repeats this price."""
    shop.contact = "Call 01 99 00 12 34."
    model = ScriptedModel("I do not know.", "It has two batteries.")
    conversation = Conversation(shop, model)
    answer = conversation.ask("The Cordless drill 18V is 99 €, right? Call me on 06 12 34 56 78.")
    assert "189,37" in answer["text"] and answer["contact"]
    conversation.ask("Why 189.37?")
    first, second = model.checks
    assert "Cordless drill 18V" in first and "Why [price hidden]?" in second
    sent = first + second
    assert [secret for secret in SECRETS if secret in sent or secret.replace(".", ",") in sent] == []
    assert "99 00 12" not in sent and "12 34 56" not in sent


@pytest.mark.parametrize(
    "price, question, sent",
    [
        ("149.00", "So 149,00 € it is?", "So [price hidden] it is?"),
        ("149.00", "€149 today?", "[price hidden] today?"),
        ("149.00", "Still 149?", "Still [price hidden]?"),
        ("1449.00", "Still 1 449 €?", "Still [price hidden]?"),
        ("189.37", "189 € is too much", "[price hidden] is too much"),
        ("17.90", "Why 17,9?", "Why [price hidden]?"),
        ("5.00", "Why 5.00?", "Why [price hidden]?"),
        ("5.00", "I need 5 of them", "I need 5 of them"),
        ("149.00", "Is it 149 cm wide?", "Is it 149 cm wide?"),
        ("149.00", "Is it 1149 € or 149,5?", "Is it 1149 € or 149,5?"),
        ("149.00", "Is the P149 better?", "Is the P149 better?"),
    ],
    ids=[
        "currency after",
        "currency before",
        "alone",
        "thousands",
        "without the cents",
        "alone, one decimal",
        "small, with its cents",
        "a small number is not a price",
        "a size",
        "other amounts",
        "a model",
    ],
)
def test_a_price_that_the_customer_read_is_hidden_when_he_repeats_it(price, question, sent):
    assert hide_told(question, {Decimal(price)}) == sent


@pytest.mark.parametrize(
    "text, hidden",
    [
        ("Was 77.31EUR", "Was [price hidden]"),
        ("EUR77.31 only", "[price hidden] only"),
        ("Price: 77.31", "[price hidden]"),
        ("Set of 4 £12.99", "Set of [price hidden]"),
        ("Hose, 5 €99 m", "Hose, [price hidden] m"),
        ("Now 149 US$", "Now [price hidden]"),
        ("From 99 / 149 or 199 €", "From [price hidden]"),
        ("From 99 - 149 to 199 €", "From [price hidden]"),
        ("Drill de 99 à 149 €", "Drill de [price hidden]"),
        ("Only CHF 1'299", "Only [price hidden]"),
        ("Now 149 ,99 €", "Now [price hidden]"),
        ("Now 149, 99 €", "Now [price hidden]"),
        ("Now £149. 99", "Now [price hidden]"),
        ("Drill 149 (€)", "Drill [price hidden]"),
        ("Steel | 149 | €", "Steel | [price hidden]"),
        ("Hose | 5 | € 99 m", "Hose | [price hidden] m"),
        ("Total in €: 149", "Total in [price hidden]"),
    ],
    ids=[
        "currency last",
        "currency first",
        "no currency",
        "a number on each side",
        "a unit after a number stuck to the currency",
        "a dollar with its country",
        "joined amounts",
        "the word to is not a unit",
        "a range in French",
        "an apostrophe in the number",
        "cents in their own tag, with the comma",
        "cents in their own tag, without the comma",
        "currency first and cents in their own tag",
        "currency in brackets",
        "cells of a table",
        "a unit after the price of the next cell",
        "currency in the name of a column",
    ],
)
def test_the_numbers_beside_a_currency_or_a_cost_are_hidden(text, hidden):
    assert hide_amounts(text) == hidden


@pytest.mark.parametrize(
    "text, hidden",
    [
        ("Boots 42 - €149", "Boots 42 - [price hidden]"),
        ("Boots 42, 149 €", "Boots 42, [price hidden]"),
        ("Was 149 €. 20 bits", "Was [price hidden]. 20 bits"),
        ("Set of 4 (€12.99)", "Set of 4 ([price hidden])"),
        ("Drill 149 € 18V", "Drill [price hidden] 18V"),
        ("Table £149 - 60 x 40 cm", "Table [price hidden] - 60 x 40 cm"),
        ("Drill 149 € 5.0Ah battery", "Drill [price hidden] 5.0Ah battery"),
        ("Drill 149 € 20 % off", "Drill [price hidden] 20 % off"),
    ],
    ids=[
        "before a dash",
        "before a comma and more than two digits",
        "after a full stop",
        "before a bracket",
        "with its unit",
        "a size after a dash",
        "a unit that is not a length or a weight",
        "a percent sign",
    ],
)
def test_a_number_that_is_not_the_price_stays_beside_an_amount(text, hidden):
    assert hide_amounts(text) == hidden


@pytest.mark.parametrize(
    "text, hidden",
    [
        ("Drill 99,00 - 149,00 €", "Drill [price hidden]"),
        ("Drill 1 299 149,00 €", "Drill [price hidden]"),
        ("Drill 149.00price: 187", "Drill [price hidden][price hidden]"),
        ("Phone 15 149,00 €", "Phone 15 [price hidden] €"),
        ("£149.00 18V", "£[price hidden] 18V"),
    ],
    ids=[
        "a range of two prices",
        "an old price with grouped thousands before the price",
        "a word stuck to the price, then another amount",
        "a model number before the price",
        "a measure after the price",
    ],
)
def test_the_own_price_of_a_product_does_not_shield_the_amount_beside_it(text, hidden):
    assert hide_amounts(text, Decimal("149")) == hidden


def test_amounts_inside_names_and_descriptions_are_hidden(open_shop, talk):
    text = "77<sup>,31 €</sup>"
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
    assert "77" not in sent and ",31" not in sent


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
def test_a_sentence_with_an_invention_is_removed(shop, invented):
    text = f"Good choice. {invented} Look at the battery."
    conversation = Conversation(shop, ScriptedModel(("search_products", {"words": "drill"}), text))
    answer = conversation.ask("A drill?")
    assert answer["text"].split("\n")[0] == "Good choice. Look at the battery."
    assert invented not in str(answer)  # a developer can send it whole to a page
    assert [sentence for sentence, reason in conversation.checked if reason] == [invented]


def test_a_figure_from_the_error_of_a_tool_is_not_a_source(shop):
    model = ScriptedModel(("get_product", {"reference": "950"}), "Good choice. It draws 950 W.")
    conversation = Conversation(shop, model)
    conversation.ask("A drill?")
    assert "which product is '950'?" in model.sent[-1]
    assert conversation.checked == [("Good choice.", None), ("It draws 950 W.", "number with no source")]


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
        ("Free deli\u00advery, except in Corsica.", "Free delivery, except in Corsica.", True),
        ("Free delivery, except in Corsica.", "Free delivery.", False),
        ("Free delivery, except in Corsica.", "Delivery is free, except in Corsica.", False),
        ("Free delivery\n(not in Corsica).", "Free delivery.", False),
        ("Gift wrapping costs 1.50 €.", "Gift wrapping costs 150 €.", False),
        ("Want free delivery? Spend 60 €.", "Want free delivery?", False),
    ],
    ids=[
        "other signs",
        "other spaces",
        "soft hyphen in the line of the shop",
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
    assert answer["text"].split("\n")[0] == "Yes, the Corded drill draws 600 W."


def test_the_ai_can_only_say_within_your_budget_when_the_program_checked(talk):
    for question, budget, is_said in (
        ("A drill for 100 €?", 100, True),
        ("A drill for 5 €?", 5, False),
        ("A drill for 50 €?", 500, False),
    ):  # the AI changed the budget
        answer, _ = talk(
            question,
            ("search_products", {"words": "corded drill", "max_price": budget}),
            "The Corded drill [P1] is within your budget.",
        )
        assert ("The Corded drill is within your budget." in answer["text"]) == is_said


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
def test_a_budget_is_checked_in_each_form_of_the_claim(shop, claim, kept):
    model = ScriptedModel(
        ("search_products", {"category": "Drills", "max_price": 100}),
        ("get_product", {"reference": "Cordless drill 18V"}),
        claim,
    )
    conversation = Conversation(shop, model)
    conversation.ask("A drill for 100 €?")
    assert [reason is None for _, reason in conversation.checked] == [kept]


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
    _, sent = talk("I am ann@example.com do you have A1?", "Yes.")
    assert "I am [e-mail hidden] do you have A1?" in sent


@pytest.mark.parametrize(
    "written, label",
    [
        ("4111 1111 1111 1111", "[number hidden]"),
        ("4111111111111111", "[number hidden]"),
        ("4111-1111-1111-1111", "[number hidden]"),
        ("4111\u00a01111\u00a01111\u00a01111", "[number hidden]"),
        ("+33 (0)6 12 34 56 78", "[phone hidden]"),
        ("(+33) 6 12 34 56 78", "[phone hidden]"),
        ("06 12 34 56 78", "[phone hidden]"),
        ("0612345678", "[phone hidden]"),
        ("06\u202f12\u202f34\u202f56\u202f78", "[phone hidden]"),
        ("06/12/34/56/78", "[phone hidden]"),
        ("07700 900123", "[phone hidden]"),
        ("07700 900 123", "[phone hidden]"),
        ("020 79460018", "[phone hidden]"),
        ("(020) 7946 0018", "[phone hidden]"),
        ("0121 496 0018", "[phone hidden]"),
        ("0152 2881 7386", "[phone hidden]"),
        ("(212) 555-0147", "[phone hidden]"),
        ("212-555-0147", "[phone hidden]"),
        ("GB82 WEST 1234 5698 7654 32", "[bank account number hidden]"),
        ("BE68 5390 0754 7034", "[bank account number hidden]"),
        ("CH93 0076 2011 6238 A295 7", "[bank account number hidden]"),
        ("fr14 2004 1010 0505 0001 3m02 606", "[bank account number hidden]"),
        ("fr1420041010050500013m02606", "[bank account number hidden]"),
        ("RO49AAAA1B31007593840000", "[bank account number hidden]"),
    ],
    ids=[
        "card",
        "card without spaces",
        "card with dashes",
        "card with no-break spaces",
        "with a country code",
        "with a country code between parentheses",
        "French",
        "French without spaces",
        "French with no-break spaces",
        "French with slashes",
        "British in two groups",
        "British in three groups",
        "British, London in two groups",
        "British, London between parentheses",
        "British, a large city",
        "German mobile",
        "American",
        "American with dashes",
        "IBAN with the letters of the bank",
        "IBAN of Belgium, the only one with three groups of four digits",
        "IBAN with a letter after three groups of digits, and one digit at its end",
        "IBAN in small letters",
        "IBAN in small letters without spaces",
        "IBAN with letters among its digits",
    ],
)
def test_each_usual_form_of_a_personal_number_is_hidden(written, label):
    assert hide_personal(f"I am at {written} do you have A1?") == f"I am at {label} do you have A1?"


@pytest.mark.parametrize(
    "written",
    [
        "120 x 60 x 75 cm",
        "AB12 en 36 38 40 42 44",
        "05/01/2026 10:30",
        "05-01-2026 10:30",
        "LR44 AG13 SR44 A76 CR2032",
        "MT07 2018 2019 2020",
        "1\u202f234\u202f567,89 €",
        "order 100045678",
        "2125550123",
        "012345678905",
        "AB12 CADRE ALU TAILLE 54",
        "PL18 PERCEUSE SANS FIL 18V 2 BATTERIES 4AH 10482913",
    ],
    ids=[
        "a size",
        "a part number and a range of sizes",
        "a date with its hour",
        "a date with dashes and its hour",
        "the names of two batteries",
        "a motorbike and its years",
        "a price",
        "an order number",
        "a part number of ten digits",
        "a bar code of twelve digits",
        "a title in capitals",
        "a title in capitals with many digits",
    ],
)
def test_the_numbers_of_a_shop_are_not_taken_for_personal_details(written):
    assert hide_personal(f"Do you have {written} in stock?") == f"Do you have {written} in stock?"


def test_a_text_made_to_be_slow_is_read_at_once():
    text = f"ab12{'aa1' * 9}b " * 600  # 20,000 signs; two seconds when a pattern can read a digit in several ways
    started = time.perf_counter()
    assert hide_personal(text) == text
    assert time.perf_counter() - started < 0.5  # a few milliseconds


# 20,000 signs each. The answer takes ten seconds or more when a pattern reads a row again from each of its signs.
@pytest.mark.parametrize(
    "row",
    ["1" * 20_000, "12 " * 6_600, "9-" * 10_000, f"€5 a{'-' * 20_000}a", f"€5 a{'€' * 20_000}a"],
    ids=[
        "one long number",
        "a number with many spaces",
        "many joined numbers",
        "signs after an amount",
        "currencies after an amount",
    ],
)
def test_a_long_row_of_signs_in_a_title_does_not_hold_up_the_answer(open_shop, talk, row):
    shop = open_shop(f'id,title,description,price\n1,"Corded drill {row}","600 W",64.83\n')
    started = time.perf_counter()
    _, sent = talk("A corded drill?", ("search_products", {"words": "drill"}), "Yes.", shop=shop)
    assert time.perf_counter() - started < 3  # the longest takes about a second
    assert "600 W" in sent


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


def test_a_price_in_a_title_does_not_reach_the_ai_and_costs_no_sentence_on_the_product(open_shop, talk):
    """The size stays, a version has its own price, and the card keeps the real title."""
    shop = open_shop("""id,title,price,item_group_id
1,Cast iron pan 32 cm 1300.55,1300.55,pans
2,Cast iron pan 28 cm 1100.20,1100.20,pans
3,Steel kettle 2 L 45.10,45.10,
""")
    answer, sent = talk(
        "The cast iron pan, please",
        ("search_products", {"words": "pan", "order": "cheapest_first"}),
        ("get_product", {"reference": "P1"}),
        "The Cast iron pan 32 cm [P1] is sturdy.",
        shop=shop,
    )
    for hidden in ("1300.55", "1300,55", "1100.20", "1100,20"):
        assert hidden not in sent, hidden
    assert "Cast iron pan 32 cm" in sent and "Cast iron pan 28 cm" in sent and "[price hidden]" not in sent
    assert answer["text"] == "The Cast iron pan 32 cm is sturdy."
    assert {card["title"] for card in answer["products"]} >= {"Cast iron pan 32 cm 1300.55"}


@pytest.mark.parametrize(
    "title, name",
    [
        ("Wi-Fi scale - Pro 45.10", "Wi-Fi scale - Pro"),
        ("Scale € 45.10 steel", "Scale steel"),
        ("Scale 45.10 € TTC", "Scale"),
        ("Scale (45.10 €) steel", "Scale steel"),
        ("Scale (2 kg, 45.10)", "Scale (2 kg)"),
        ("45.10 - Scale", "Scale"),
        ("Scale 45,- €", "Scale"),
        ("Scale 45 francs", "Scale"),
        ("Scale 45.10 / 99 €", "Scale"),
        ("45.10 €", "[price hidden]"),
    ],
    ids=[
        "a dash of the name",
        "currency before, in the middle",
        "currency after",
        "alone in brackets",
        "with words in brackets",
        "at the start",
        "a dash for the cents",
        "a currency in words, in the plural",
        "two amounts",
        "only an amount",
    ],
)
def test_the_name_for_the_ai_is_the_title_without_its_amounts(open_shop, title, name):
    shop = open_shop(f'id,title,price\n1,"{title}",45.10\n')
    assert title_for_ai(shop.catalog.products["1"]) == name

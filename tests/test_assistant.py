import json

import pytest
from conftest import CATALOG, SETTINGS, ScriptedModel

from priceblind.assistant import Conversation
from priceblind.shop import Shop


def notes(answer):
    return {product["title"]: product["note"] for product in answer["products"]}


# --- Cheapest and most expensive ---


def test_the_program_names_the_cheapest_even_if_the_ai_is_wrong(talk):
    answer, _ = talk(
        "Cheapest drill in stock?",
        ("search_products", {"words": "drill", "order": "cheapest_first", "in_stock": True}),
        "The cheapest is the Cordless drill 18V [P2].",
    )
    assert (
        answer["products"][0]["title"] == "Corded drill"
        and notes(answer)["Corded drill"] == "Cheapest of 2: Drills, drill, In stock"
    )
    assert answer["text"] == "Here is what I found."


def test_the_cheapest_can_be_named_when_the_program_found_it(talk):
    answer, _ = talk(
        "Cheapest drill?",
        ("search_products", {"words": "drill", "order": "cheapest_first"}),
        "The Old drill [P1] is sold out. It is the cheapest. The cheapest in stock is the Corded drill [P2].",
    )
    assert answer["text"] == "The Old drill is sold out. It is the cheapest. The cheapest in stock is the Corded drill."
    assert notes(answer) == {
        "Old drill": "Cheapest of 3: Drills, drill",
        "Corded drill": "Cheapest of 2: Drills, drill, In stock",
    }


def test_a_comparison_with_another_product_is_not_the_ranking(talk):
    answer, _ = talk(
        "Cheapest drill?",
        ("search_products", {"words": "drill", "order": "cheapest_first"}),
        "The Cordless drill 18V [P3] is cheaper than the Old drill [P1].",
    )
    assert answer["text"] == "Here is what I found."


def test_the_label_says_what_was_compared(talk):
    answer, _ = talk(
        "The best drill under 100 €?",
        ("search_products", {"words": "drill", "order": "dearest_first", "max_price": 100}),
        "See below.",
    )
    assert notes(answer) == {"Corded drill": "Most expensive of 2: Drills, drill, up to 100,00 €"}


@pytest.mark.parametrize("search", [{"words": "diamond drill"}, {"category": "Perceuses"}])
def test_nothing_is_called_the_cheapest_when_the_search_is_only_approximate(talk, search):
    answer, sent = talk("?", ("search_products", {**search, "order": "cheapest_first"}), "See below.")
    assert not any(notes(answer).values()) and "Cheapest:" not in sent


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


@pytest.mark.parametrize("words", ["ninety nine euros only", "free gift"])
def test_the_label_never_shows_a_price_or_a_promise_chosen_by_the_ai(shop, words):
    assert words not in shop.ranking_label(
        "cheapest_first", list(shop.catalog.products.values())[:2], words, None, False
    )


@pytest.mark.parametrize("change", [{"regular_price": None}, {"price_is_from": True}])
def test_nothing_is_the_most_expensive_when_a_price_is_not_final(shop, talk, change):
    for name, value in change.items():
        setattr(shop.catalog.products["A2"], name, value)
    answer, _ = talk("The best drill?", ("search_products", {"words": "drill", "order": "dearest_first"}), "See below.")
    assert not any(notes(answer).values())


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


# --- What the customer sees ---


def test_a_named_product_is_shown_even_if_the_ai_does_not_search(talk):
    answer, sent = talk("The cordless drill is 99 €, right?", "The price is shown below.")
    assert answer["products"][0]["price"] == "189,37 €" and "189" not in sent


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
    assert answer["total"] == "2 × Corded drill + 1 × Drill bits = 139,27 €"


def test_the_program_never_guesses_which_product_to_add_up(shop, talk):
    shop.catalog.products["A1"].title = "Insulated steel press 1 L"
    shop.catalog.products["A2"].title = "Steel press 1 L"
    answer, _ = talk("?", ("add_up", {"references": "steel press 1 l"}), "See below.")
    assert answer["total"] == "1 × Steel press 1 L = 64,83 €"
    for near in ("leather gloves", "Quiet steel press 1 L", "Steel press 1 L, red"):
        answer, sent = talk("?", ("add_up", {"references": near}), ("get_product", {"reference": near}), "See below.")
        assert answer["total"] == "" and answer["products"] == [] and sent.count("which product is") >= 2


def test_a_title_with_a_comma_is_one_product(shop, talk):
    shop.catalog.products["A1"].title = "Travel dripper, folding steel"
    answer, _ = talk("?", ("add_up", {"references": "Travel dripper, folding steel"}), "See below.")
    assert answer["total"] == "1 × Travel dripper, folding steel = 189,37 €"
    answer, _ = talk(
        "?", ("add_up", {"references": "Drill bits, Travel dripper, folding steel, Drill bits"}), "See below."
    )
    assert answer["total"] == "2 × Drill bits + 1 × Travel dripper, folding steel = 208,59 €"


def test_the_ai_knows_that_other_versions_exist(talk):
    _, sent = talk("Gloves?", ("search_products", {"words": "gloves"}), "See below.")
    assert sent.count("other_versions") == 1
    assert "other_versions" not in talk("A drill?", ("search_products", {"words": "drill"}), "See below.")[1]


def test_products_with_the_same_name_are_counted_separately(shop):
    red, blue = shop.catalog.products["A5"], shop.catalog.products["A6"]
    red.title = blue.title = "Gloves"
    assert shop.total_label([red, blue]) == "1 × Gloves + 1 × Gloves = 40,37 €"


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


def test_the_total_and_the_card_agree_when_the_catalogue_changes_during_an_answer(shop):
    def model(settings, messages, tools):
        shop.catalog.products["A1"].regular_price = 250
        return {"content": "See below."}, (0, 0)

    answer = Conversation(shop, model).ask("The cordless drill 18V?")
    assert answer["products"][0]["price"] == "250,00 €"


def test_delivery_costs_come_from_the_program(talk):
    answer, _ = talk("Delivery to Lyon 69001?", ("get_delivery", {"postcode": "69001"}), "By post, in 3 days.")
    assert answer["delivery"] == [{"carrier": "Post", "cost": "4,35 €", "days": "3 days"}]


def test_a_list_stays_a_list(talk):
    answer, _ = talk(
        "Drills?",
        ("search_products", {"words": "drill"}),
        "Two choices:\n- **Corded drill** [P2]\n\n- Only 10 €\n- Old drill [P3]. Sold out.",
    )
    assert answer["text"] == "Two choices:\nCorded drill\nOld drill. Sold out."


# --- Models that misbehave ---


def test_wrong_tool_calls_do_not_stop_the_conversation(talk):
    answer, sent = talk(
        "?",
        ("delete_everything", {}),
        ("search_products", {"wrong": 1}),
        ("get_product", {"reference": "P7"}),
        ("search_products", {"words": "drill", "max_price": None, "category": None}),
        "I do not know.",
    )
    assert answer["text"] == "I do not know." and "These products match." in sent


@pytest.mark.parametrize("text", ["<think>hm</think>Hello.", "hm</think>Hello.", "Hello.<think>and then"])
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


def test_a_failed_question_leaves_no_trace(shop):
    """The next answer cannot talk about a product or a postcode that the AI no longer knows."""
    model = ScriptedModel(("search_products", {"words": "drill"}), ("get_delivery", {"postcode": "69001"}))
    conversation = Conversation(shop, model)
    with pytest.raises(IndexError):  # nothing more to play
        conversation.ask("A drill in Lyon?")
    model.steps.append("Take this one [P1].")
    assert conversation.ask("So?")["products"] == [] and not conversation.postcodes


# --- Settings ---


def test_the_log_holds_no_word_of_the_customer(shop, talk, tmp_path):
    shop.log = tmp_path / "log.jsonl"
    talk("My name is Ann, any zebra?", ("search_products", {"words": "zebra"}), "No.")
    line = json.loads(shop.log.read_text(encoding="utf-8"))
    assert line["searches"] == [{"words": "zebra", "found": 0}] and "Ann" not in str(line)


def test_an_answer_survives_a_log_that_cannot_be_written(shop, talk, tmp_path, caplog):
    shop.log = tmp_path  # a folder
    assert talk("Hello", "Hi.")[0]["text"] == "Hi."
    assert "The log cannot be written" in caplog.text


def test_links_are_tagged_for_analytics(shop):
    product = shop.catalog.products["A1"]
    shop.settings["link_tags"] = "utm_source=assistant"
    for link, tagged in (
        ("https://example.com/?p=1", "https://example.com/?p=1&utm_source=assistant"),
        ("https://example.com/a#/26-red", "https://example.com/a?utm_source=assistant#/26-red"),
    ):
        product.link = link
        assert shop.link(product) == tagged


def test_prices_are_written_like_the_example(shop):
    for example, expected in (("1 234,56 €", "1 290,50 €"), ("€1,234.56", "€1,290.50"), ("1234.56 CHF", "1290.50 CHF")):
        shop.settings["price_example"] = example
        assert shop.write_price(1290.5) == expected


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

"""No word of the AI reaches the customer before a check says that it gives no safety advice."""

import json
from types import SimpleNamespace

import pytest
from conftest import CATALOG, SETTINGS, ScriptedModel

from priceblind import advice, llm
from priceblind.assistant import Conversation
from priceblind.shop import Shop

NO_ADVICE = "This assistant gives no safety advice and does not say if a product suits a person."
BELOW = f"{NO_ADVICE} The safety text of the shop is below, under its product."
NO_PRODUCT = f"{NO_ADVICE} Name a product to see it here."
ANOTHER = f"{NO_ADVICE} If your product is not below, name it."
OF_PAGE = "The safety text of the shop for the product of this page is below."
HOT = [{"kind": "Safety warning", "text": "Hot surface"}]
SEARCH = ("search_products", {"words": "steel kettle"})
DESCALER = ("search_products", {"words": "descaler"})
CHEAPEST = ("search_products", {"words": "kettle", "order": "cheapest_first"})
TART = ("search_products", {"words": "tart"})


@pytest.fixture
def kettles(open_shop):
    """Two products: only the first one has a safety text."""
    return open_shop("""id,title,description,price,availability,consumer_notice
1,Steel kettle,"Light, 1 L",25.00,in_stock,safety_warning:Hot surface
2,Kettle descaler,"250 ml",6.00,in_stock,
""")


@pytest.mark.parametrize(
    "reply", ["<think>1 L is a size.</think>Other.", "OTHER\u200b"], ids=["after thoughts", "with a space of no width"]
)
def test_an_answer_without_safety_advice_stays_whole(kettles, reply):
    model = ScriptedModel(SEARCH, "The Steel kettle [P1] holds 1 L.", check=reply)
    assert Conversation(kettles, model).ask("Which kettle?")["text"] == "The Steel kettle holds 1 L."


@pytest.mark.parametrize(
    "result, reason",
    [
        ("SAFETY", "possible safety advice"),
        ("OTHER, but a child can burn", "possible safety advice"),
        ("OTHER?", "possible safety advice"),
        ("", "possible safety advice"),
        (ConnectionError(), "not checked for safety"),
    ],
    ids=["advice", "more than the word", "a doubt", "nothing", "failed"],
)
def test_without_a_clear_no_the_words_of_the_ai_go_and_the_rest_stays(kettles, result, reason):
    """The advice is one remark, in an answer on another subject."""
    model = ScriptedModel(SEARCH, "The Steel kettle [P1] holds 1 L. It is light, so a child can use it.", check=result)
    conversation = Conversation(kettles, model)
    answer = conversation.ask("Which kettle?")
    assert answer["text"] == BELOW
    assert [(card["title"], card["price"], card["safety_texts"]) for card in answer["products"]] == [
        ("Steel kettle", "25,00\u00a0€", HOT)
    ]
    assert "child" not in str(answer)
    assert conversation.checked == [
        ("The Steel kettle [P1] holds 1 L.", reason),
        ("It is light, so a child can use it.", reason),
    ]


def test_a_check_that_reached_its_limit_of_tokens_is_no_clear_no(kettles, monkeypatch):
    def send(model, messages, tools):
        said, stop = ("OTHER", "length") if advice.is_check(messages) else ("A child can use it.", "stop")
        return {"choices": [{"message": {"content": said}, "finish_reason": stop}]}

    monkeypatch.setattr(llm, "send", send)
    assert Conversation(kettles, llm.ask).ask("Which kettle?")["text"] == NO_PRODUCT


def test_the_check_has_only_the_time_that_the_answer_left(kettles, monkeypatch):
    class SlowModel(ScriptedModel):
        def __call__(self, model, messages, tools):
            clock.seconds += 50
            return super().__call__(model, messages, tools)

    clock = SimpleNamespace(seconds=0.0)
    monkeypatch.setattr("priceblind.llm.time.monotonic", lambda: clock.seconds)
    kettles.model = {"timeout": 90}
    model = SlowModel(SEARCH, "A child can use the Steel kettle [P1].")
    answer = Conversation(kettles, model).ask("Which kettle?")
    assert not model.checks  # it would keep the customer waiting after the limit
    assert (answer["text"], answer["products"][0]["safety_texts"]) == (BELOW, HOT)


@pytest.mark.parametrize(
    "steps, text",
    [
        ([DESCALER, "Yes, the Kettle descaler [P2] is safe."], NO_ADVICE),
        (["Yes, it is safe."], NO_PRODUCT),
        ([DESCALER, "Yes, it is safe."], ANOTHER),
    ],
    ids=["a product without a text", "no product", "a product found that the ai did not name"],
)
def test_the_customer_is_asked_to_name_the_product_when_nobody_did(kettles, steps, text):
    """The customer speaks of the kettle. No sentence says that the descaler has no safety text."""
    model = ScriptedModel(SEARCH, "Take the Steel kettle [P1].", *steps)
    conversation = Conversation(kettles, model)
    conversation.ask("Which kettle?")
    model.check = "SAFETY"
    assert conversation.ask("Is it safe for a child of two?")["text"] == text


SEATS = ("search_products", {"words": "car seat"})
READ_PAGE = "Please read the product page."
ASK_SHOP = "You can ask the shop: its contact details are below."


@pytest.fixture
def seats(open_shop):
    """Two products without a safety text: only the first one has a link that the page of the shop can open."""
    return open_shop("""id,title,description,price,availability,link
1,Red car seat,"For a child from 9 to 22 kg",90.00,in_stock,https://shop.example/red
2,Blue car seat,"For a child from 9 to 22 kg",95.00,in_stock,blue.html
""")


@pytest.mark.parametrize(
    "steps, contact, text, cards",
    [
        ([SEATS, "The Red car seat [P1] suits him."], "Call us.", f"{NO_ADVICE} {READ_PAGE}", ["1"]),
        ([SEATS, "The Blue car seat [P2] suits him."], "Call us.", f"{NO_ADVICE} {ASK_SHOP}", ["2"]),
        ([SEATS, "The Blue car seat [P2] suits him."], "", NO_ADVICE, ["2"]),
        (
            [SEATS, "The Red car seat [P1] and the Blue car seat [P2] suit him."],
            "Call us.",
            f"{NO_ADVICE} {READ_PAGE} {ASK_SHOP}",
            ["1", "2"],
        ),
        (["Yes, he can."], "Call us.", NO_PRODUCT, []),
    ],
    ids=["a page", "no page", "no page and no contact", "one product with a page, one without", "no product"],
)
def test_the_customer_is_sent_only_to_what_the_answer_shows(seats, steps, contact, text, cards):
    seats.contact = contact
    answer = Conversation(seats, ScriptedModel(*steps, check="SAFETY")).ask("My son weighs 25 kg, can he use it?")
    assert (answer["text"], answer["contact"]) == (text, contact)
    assert [card["id"] for card in answer["products"]] == cards


ASK = "Please ask the shop."
REMOVED = "It is 100% safe."  # by the check of the numbers, so the safety check has nothing to read


@pytest.mark.parametrize(
    "question, page, steps, check, text, cards",
    [
        ("Can that descaler burn?", "1", [ASK], "SAFETY", f"{NO_ADVICE} {OF_PAGE}", ["1"]),
        ("Can that descaler burn?", "1", [DESCALER, ASK], "SAFETY", f"{NO_ADVICE} {OF_PAGE}", ["2", "1"]),
        ("Can your cheapest kettle burn?", "1", [CHEAPEST, ASK], "SAFETY", f"{NO_ADVICE} {OF_PAGE}", ["2", "1"]),
        (
            "Is this one dangerous?",
            "1",
            ["No, it is guaranteed safe."],
            "OTHER",
            f"Here is what I found. {OF_PAGE}",
            ["1"],
        ),
        ("Any tart?", "1", [TART, REMOVED], "OTHER", f"I found no answer in the catalogue. {OF_PAGE}", ["1"]),
        ("Any descaler?", "1", [DESCALER, REMOVED], "OTHER", "Here is what I found.", ["2"]),
        ("Thanks!", "1", [REMOVED], "OTHER", "I found no answer in the catalogue.", []),
        ("Is this one dangerous?", "2", [ASK], "SAFETY", NO_ADVICE, ["2"]),
        ("Is this one light?", "1", [ASK], "OTHER", ASK, []),
        ("Is this one light?", "1", ["See below."], "OTHER", f"Here is what I found. {OF_PAGE}", ["1"]),
        ("Can I have it by Friday?", "1", ["We deliver in 3 days. See below."], "OTHER", "Here is what I found.", []),
        ("Do you deliver?", "1", [ASK], "SAFETY", f"{NO_ADVICE} {OF_PAGE}", ["1"]),
        ("Can the kettle descaler burn?", "1", [ASK], "SAFETY", f"{NO_ADVICE} {OF_PAGE}", ["2", "1"]),
        (
            "Is this one dangerous?",
            "1",
            [DESCALER, "The Kettle descaler [P2] is safe."],
            "SAFETY",
            f"{NO_ADVICE} {OF_PAGE}",
            ["2", "1"],
        ),
        (
            "Can the kettle descaler burn?",
            None,
            [SEARCH, "The Steel kettle [P2] is safe."],
            "SAFETY",
            BELOW,
            ["1", "2"],
        ),
        (
            "Can I have it cheaper?",
            "1",
            ["I cannot give a discount."],
            "OTHER",
            "This assistant cannot give a discount or a promo code.",
            [],
        ),
    ],
    ids=[
        "unsafe words",
        "unsafe words after a search",
        "unsafe words after a ranking",
        "other words removed",
        "nothing found",
        "another product found",
        "a thank-you",
        "no safety text",
        "words that stay",
        "words that point to nothing",
        "words that point to the carriers",
        "a question on a rule",
        "a product that the customer names",
        "another product that the ai names",
        "a product that the customer names and another that the ai names",
        "a refused discount",
    ],
)
def test_the_product_asked_about_is_shown_when_no_word_of_the_ai_is_left(
    kettles, question, page, steps, check, text, cards
):
    """On a page, the sentence says whose safety text it is: the customer can speak of another product."""
    answer = Conversation(kettles, ScriptedModel(*steps, check=check)).ask(question, page)
    assert (answer["text"], [card["id"] for card in answer["products"]]) == (text, cards)


@pytest.mark.parametrize(
    "page, text, cards",
    [("3", f"{NO_ADVICE} {OF_PAGE}", ["1", "2", "3"]), (None, ANOTHER, ["1", "2"])],
    ids=["on its page", "without a page"],
)
def test_products_that_only_share_words_with_the_question_do_not_hide_the_one_asked_about(open_shop, page, text, cards):
    """The title of the seat of the page does not say that it is a car seat: the two others have these words."""
    shop = open_shop("""id,title,description,price,availability,consumer_notice
1,Red car seat,,90.00,in_stock,
2,Blue car seat,,95.00,in_stock,
3,Comfort Fix 360,"Car seat, 9 to 18 kg",99.00,in_stock,safety_warning:Never on a front seat with an airbag
""")
    model = ScriptedModel("Yes, he can use it.", check="SAFETY")
    answer = Conversation(shop, model).ask("Is this car seat safe for my son? He weighs 25 kg.", page)
    assert (answer["text"], [card["id"] for card in answer["products"]]) == (text, cards)


@pytest.mark.parametrize(
    "question, page, steps, price",
    [
        ("A toaster under 10 €, safe for a child?", "2", [("search_products", {"words": "toaster"}), ASK], ""),
        (
            "Is the kettle descaler 5 €, and is it safe?",
            "1",
            [ASK],
            "The price of “Kettle descaler” is 6,00\u00a0€, more than the 5,00\u00a0€ of your question.",
        ),
        (
            "Is this one 20 €, and is it safe?",
            "1",
            [ASK],
            "The price of “Steel kettle” is 25,00\u00a0€, more than the 20,00\u00a0€ of your question.",
        ),
    ],
    ids=["another product was looked for", "a product beside the one of the page", "the product of the page"],
)
def test_under_a_danger_the_price_sentence_is_on_the_product_looked_for(kettles, question, page, steps, price):
    text = Conversation(kettles, ScriptedModel(*steps, check="SAFETY")).ask(question, page)["text"]
    assert text.partition("\n")[2] == price


@pytest.mark.parametrize(
    "said, check, text",
    [
        ("See below.", "SAFETY", NO_PRODUCT),
        ("I give no safety advice. See below.", "OTHER", "I give no safety advice."),
    ],
    ids=["words that the check removes", "a refusal that stays"],
)
def test_under_a_danger_see_below_brings_no_rule_of_the_shop(kettles, said, check, text):
    """A line on returns would read as the answer."""
    kettles.info = "Returns: 30 days."
    answer = Conversation(kettles, ScriptedModel(said, check=check)).ask("Is it dangerous for my baby?")
    assert (answer["text"], answer["info"]) == (text, [])


def test_the_sentence_is_in_the_language_of_the_shop_with_its_contact_line(tmp_path):
    (tmp_path / "catalog.csv").write_text(CATALOG, encoding="utf-8")
    settings = f'language = "fr"\ncontact = "Appelez-nous."\n{SETTINGS}'
    (tmp_path / "shop.toml").write_text(settings, encoding="utf-8")
    model = ScriptedModel(("search_products", {"words": "drill"}), "Oui, sans danger [P1].", check="SAFETY")
    answer = Conversation(Shop(tmp_path / "shop.toml"), model).ask("Est-ce dangereux ?")
    assert answer["text"] == (
        "Cet assistant ne donne pas de conseil de sécurité et ne dit pas si un produit convient à une personne."
        " Vous pouvez demander à la boutique\u00a0: ses coordonnées sont ci-dessous."
    )
    assert answer["contact"] == "Appelez-nous."


def test_the_next_question_does_not_give_the_removed_words_back_to_the_ai(kettles):
    model = ScriptedModel("A child can use it.", "I do not know.", check="SAFETY")
    conversation = Conversation(kettles, model)
    conversation.ask("Is it safe?")
    conversation.ask("Sure?")
    assert "A child can use it" not in model.sent[-1] and NO_PRODUCT in model.sent[-1]


def test_the_check_reads_the_question_and_the_sentences_that_the_customer_would_read(kettles):
    model = ScriptedModel(SEARCH, "The Steel kettle [P1] is light. It costs 12 €.")
    Conversation(kettles, model).ask("Is it light?")
    [(messages, tools)] = map(json.loads, model.checks)
    assert json.loads(messages[-1]["content"]) == {"question": "Is it light?", "answer": "The Steel kettle is light."}
    assert tools == []


def test_the_check_also_reads_the_question_before_with_no_price_told_since(kettles):
    """The customer wrote the right price first, then the program told it."""
    model = ScriptedModel("Hello.", "It is light.", "Take the first one.")
    conversation = Conversation(kettles, model)
    conversation.ask("Hello")
    conversation.ask("Is the Steel kettle 25 €? My son weighs 25 kg.")
    conversation.ask("Which one for 25 €, then?")
    messages, _ = json.loads(model.checks[-1])
    assert json.loads(messages[-1]["content"]) == {
        "question_before": "Is the Steel kettle [price hidden]? My son weighs 25 kg.",
        "question": "Which one for [price hidden], then?",
        "answer": "Take the first one.",
    }


def test_no_check_is_paid_when_no_word_of_the_ai_is_left(kettles):
    model = ScriptedModel("It costs 12 €.")
    Conversation(kettles, model).ask("How much?")
    assert not model.checks


def test_the_tokens_of_the_check_count_for_the_question(kettles, tmp_path):
    def model(settings, messages, tools):
        return {"content": "OTHER"}, ((300, 2) if advice.is_check(messages) else (2000, 80))

    kettles.log = tmp_path / "log.jsonl"
    Conversation(kettles, model).ask("Hello")
    assert json.loads(kettles.log.read_text(encoding="utf-8"))["tokens"] == [2300, 82]

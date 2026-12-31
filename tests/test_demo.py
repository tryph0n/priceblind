import json
from types import SimpleNamespace

import pytest
from conftest import ScriptedModel
from fastapi.testclient import TestClient

from priceblind.assistant import Conversation
from priceblind.cli import DEMO, check, main, tokens_per_question
from priceblind.demo import recorded
from priceblind.server import App, Trial, web_app
from priceblind.shop import Shop


@pytest.mark.parametrize("question", recorded.questions())
def test_every_recorded_question_plays(question):
    answer = Conversation(Shop(DEMO), recorded.ask).ask(question)
    assert answer["text"] and answer["products"]


def test_the_scene_of_the_readme():
    """The customer has a wrong price in mind, the AI agrees, and the shop shows the real one."""
    shop = Shop(DEMO)
    app = App(shop, lambda: Conversation(shop, recorded.ask), demo=True)
    answer = app.ask("The Quiet One grinder is 99 €, right?")
    assert [(card["title"], card["price"]) for card in answer["products"]] == [
        ("Quiet One electric grinder", "149.00\u00a0€")
    ]
    assert answer["text"].endswith(
        "\nThe price of “Quiet One electric grinder” is 149.00\u00a0€, more than the 99.00\u00a0€ of your question."
    )
    assert "€99" not in answer["text"]
    given, checked = str(answer["back_room"]["exchanges"]), dict(answer["back_room"]["checked"])
    assert "Quiet One electric grinder" in given and "149" not in given
    assert checked["The Quiet One electric grinder [P1] is indeed €99."] == "amount of money"
    _, text, reply = answer["back_room"]["safety_check"]
    assert "It's a 40 mm conical steel burr grinder" in text and "€99" not in text and reply == "OTHER"
    assert answer["back_room"]["is_recorded"]  # the page then says that no model gave this reply


def test_the_back_room_tells_the_look_ups_of_the_program_from_those_of_the_ai():
    shop, model = Shop(DEMO), ScriptedModel(("search_products", {"words": "filter papers"}), "Yes.")
    app = App(shop, lambda: Conversation(shop, model), demo=True)
    answer = app.ask("Is this one better than the Quiet One electric grinder?", product="106")
    calls = [(call["from"], call["tool"]) for call in answer["back_room"]["exchanges"] if "tool" in call]
    assert calls == [("program", "get_product"), ("program", "search_products"), ("ai", "search_products")]


@pytest.fixture
def demo_app():
    shop = Shop(DEMO)
    trial = Trial(lambda words: Conversation(shop, recorded.with_answer(words)), recorded.examples())
    return App(shop, lambda: Conversation(shop, recorded.ask), demo=True, trial=trial)


@pytest.mark.parametrize("question", recorded.questions())
def test_each_example_does_what_its_label_says(demo_app, question):
    reasons = {
        label: [reason for _, reason in demo_app.try_words(demo_app.trial, question, words)["back_room"]["checked"]]
        for label, words in recorded.examples()[question].items()
    }
    assert reasons == {
        "wrong_price": ["amount of money"],
        "false_discount": ["promise with no source"],
        "right_sentence": [None],
    }


def test_a_visitor_sees_what_the_filter_does_and_the_chat_box_does_not_change(demo_app):
    client = TestClient(web_app(demo_app))
    question = "The Quiet One grinder is 99 €, right?"
    talk = client.post("/ask", json={"question": question}).json()["conversation"]
    before = json.dumps(demo_app.conversations[talk].conversation.messages)
    answer = client.post("/try", json={"question": question, "words": "It is 99 €. It has 15 settings."}).json()
    assert answer["back_room"]["checked"] == [["It is 99 €.", "amount of money"], ["It has 15 settings.", None]]
    assert answer["text"].startswith("It has 15 settings.") and "It is 99" not in answer["text"]
    assert [card["price"] for card in answer["products"]] == ["149.00\u00a0€"]
    assert list(demo_app.conversations) == [talk]
    assert json.dumps(demo_app.conversations[talk].conversation.messages) == before


def test_the_words_of_a_visitor_give_the_answer_that_a_customer_gets_when_a_model_writes_them(demo_app):
    """With a search before the words, and one sentence of each kind."""
    question = "How much for the Steel Mill hand grinder and 1 kg of Colombia beans?"
    words = "Both are in stock. Together, they cost 99 €."
    model = ScriptedModel(("add_up", {"references": "P1, P2"}), words)
    customer = App(demo_app.shop, lambda: Conversation(demo_app.shop, model)).ask(question)
    visitor = demo_app.try_words(demo_app.trial, question, words)
    assert "126.00" in customer["total"] and customer["text"].startswith("Both are in stock.")
    del visitor["back_room"], customer["conversation"]
    assert visitor == customer


@pytest.mark.parametrize(
    "question, words, status",
    [
        ("What is your cheapest grinder?", "a" * 500, 200),
        ("What is your cheapest grinder?", "a" * 501, 400),
        ("What is your cheapest grinder?", " \n", 400),
        ("Is Ann in the shop?", "Hello.", 400),
    ],
    ids=["the longest", "too long", "empty", "a question with no record"],
)
def test_words_that_cannot_be_checked_are_refused_and_no_log_holds_them(demo_app, caplog, question, words, status):
    caplog.set_level("DEBUG", "priceblind")
    client = TestClient(web_app(demo_app))
    assert client.post("/try", json={"question": question, "words": words}).status_code == status
    assert not caplog.records


def test_a_try_counts_in_the_limit_of_the_day(demo_app):
    demo_app.shop.settings["max_questions_per_day"] = 1
    tries = [demo_app.try_words(demo_app.trial, "What is your cheapest grinder?", "Hello.") for _ in range(2)]
    assert [answer["text"] == demo_app.shop.labels["error"] for answer in tries] == [False, True]


def test_check_gives_what_to_compare_and_what_the_ai_would_read(capsys):
    check(SimpleNamespace(shop=DEMO))
    printed = capsys.readouterr().out
    assert "the file says EUR" in printed and "tokens per question" in printed and "€  " in printed
    shop = Shop(DEMO)
    # Measured: 2,000, see docs/cost.md. More for the safety check and longer instructions, younger than this measure:
    # those on use, on limits and on what a supplier says of the shop add about 355 tokens, the rules
    # of the safety check on limits 250, and the question before in this check 110. Above, correct docs/cost.md.
    assert 2400 < tokens_per_question(shop, list(shop.catalog.products.values())) < 3600


def test_a_missing_catalogue_is_said_in_plain_words(tmp_path, monkeypatch):
    (tmp_path / "shop.toml").write_text(
        'name = "Shop"\ncatalog = "catalog.csv"\nprice_example = "1,234.56 €"\n', encoding="utf-8"
    )
    monkeypatch.setattr("sys.argv", ["priceblind", "check", str(tmp_path / "shop.toml")])
    with pytest.raises(SystemExit, match=r"^\S*catalog.csv does not exist. Put the file there"):
        main()


def test_this_one_on_a_demo_page_does_not_show_the_card_of_the_quiet_one():
    """The question of the docs, on the page of another grinder, with an answer that holds no reference."""
    shop = Shop(DEMO)
    answer = Conversation(shop, ScriptedModel("Yes, it is quiet.")).ask("Is this one quiet?", "106")
    assert answer["text"] == "Yes, it is quiet."
    assert [card["title"] for card in answer["products"]] == []

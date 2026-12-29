from types import SimpleNamespace

import pytest
from conftest import ScriptedModel

from priceblind.assistant import Conversation
from priceblind.cli import DEMO, check, main, tokens_per_question
from priceblind.demo import recorded
from priceblind.server import App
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


def test_check_gives_what_to_compare_and_what_the_ai_would_read(capsys):
    check(SimpleNamespace(shop=DEMO))
    printed = capsys.readouterr().out
    assert "the file says EUR" in printed and "tokens per question" in printed and "€  " in printed
    shop = Shop(DEMO)
    # Measured: 2,000, see docs/cost.md. About 400 more for the safety check, which is younger than this measure.
    assert 2400 < tokens_per_question(shop, list(shop.catalog.products.values())) < 2900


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

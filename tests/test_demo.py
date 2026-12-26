from types import SimpleNamespace

import pytest

from priceblind.assistant import Conversation
from priceblind.cli import DEMO, check, main, tokens_per_question
from priceblind.demo import recorded
from priceblind.shop import Shop


@pytest.mark.parametrize("question", recorded.questions())
def test_every_recorded_question_plays(question):
    answer = Conversation(Shop(DEMO), recorded.ask).ask(question)
    assert answer["text"] and answer["products"]


def test_check_gives_what_to_compare_and_what_the_ai_would_read(capsys):
    check(SimpleNamespace(shop=DEMO))
    printed = capsys.readouterr().out
    assert "the file says EUR" in printed and "tokens per question" in printed and "€  " in printed
    shop = Shop(DEMO)
    assert (
        1500 < tokens_per_question(shop, list(shop.catalog.products.values())) < 2500
    )  # measured: 2,000, see docs/cost.md


def test_a_missing_catalogue_is_said_in_plain_words(tmp_path, monkeypatch):
    (tmp_path / "shop.toml").write_text(
        'name = "Shop"\ncatalog = "catalog.csv"\nprice_example = "1,234.56 €"\n', encoding="utf-8"
    )
    monkeypatch.setattr("sys.argv", ["priceblind", "check", str(tmp_path / "shop.toml")])
    with pytest.raises(SystemExit, match=r"^\S*catalog.csv does not exist. Put the file there"):
        main()

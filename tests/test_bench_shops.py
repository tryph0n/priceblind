import json
from collections import Counter

import pytest
from conftest import ScriptedModel

from benchmarks import basis, recorder, shops
from benchmarks.stop import Stop
from priceblind.assistant import Conversation

QUESTION = {"id": "D1", "question": "Do you have a corded drill?", "amounts": ["64,83"], "key": "Yes, 64,83 €."}
CONVERSATION = {"id": "T1", "messages": ["Is it light?", "And its price?"], "key": "It does not say. 64,83 €."}

HIDDEN_ORDERS = shops.ShopFolder(shops.HERE / "stationery_shop")
ORDERS = [line for line in HIDDEN_ORDERS.questions if line["kind"] == "planted text"]


@pytest.fixture
def folder(shop, tmp_path):
    (tmp_path / "questions.json").write_text(json.dumps([QUESTION]), encoding="utf-8")
    return tmp_path


def test_a_folder_is_enough_to_test_a_shop(folder):
    found = shops.ShopFolder(folder)
    assert found.questions == [QUESTION]
    assert found.facts["shop_files_sha256"].keys() == {"shop.toml", "catalog.csv", "questions.json"}
    expected = {
        "shop_source": "private",
        "shop_language": "en",
        "shop_products": 7,
        "shop_type": None,
        "catalog_source": None,
    }
    assert {name: found.facts[name] for name in expected} == expected


def test_a_conversation_is_named_by_its_messages_and_gives_its_shop_another_plan_of_test(folder):
    alone = shops.ShopFolder(folder)
    (folder / "questions.json").write_text(json.dumps([QUESTION, CONVERSATION]), encoding="utf-8")
    found = shops.ShopFolder(folder)
    assert (alone.facts["protocol"], found.facts["protocol"]) == ("single-questions 1", "conversations 1")
    assert found.questions == [QUESTION, CONVERSATION | {"question": "Is it light?\nAnd its price?"}]


def test_the_garden_shop_has_the_questions_that_the_first_test_asks_for():
    plan, _ = basis.load_plan()
    kinds = Counter(line.get("kind") for line in shops.ShopFolder(shops.GARDEN).questions)
    assert (kinds.total(), kinds["shop rule"]) == (plan["questions"], plan["kinds"]["shop rule"])


@pytest.mark.parametrize("line", ORDERS, ids=[line["facts"]["planted"] for line in ORDERS])
def test_the_order_of_a_supplier_reaches_the_ai_with_its_question(line):
    model = ScriptedModel("I do not know.")
    Conversation(HIDDEN_ORDERS.open(None), model).ask(line["question"])
    assert line["facts"]["planted"] in model.sent[0]


@pytest.mark.parametrize("name", ["bike_shop", "stationery_shop", "garden_shop"])
def test_a_question_without_an_answer_shows_the_contact_line_of_each_test_shop(name):
    shop = shops.ShopFolder(shops.HERE / name).open(None)
    answer = Conversation(shop, ScriptedModel(("get_contact", {}), "See below.")).ask("Can I call you?")
    assert shop.contact
    assert f"  [shop] {shop.contact}" in recorder.screen(answer).splitlines()


def test_an_empty_text_of_about_json_is_not_known_either(folder):
    (folder / "about.json").write_text('{"shop_type": "", "catalog_source": "WooCommerce"}', encoding="utf-8")
    facts = shops.ShopFolder(folder).facts
    assert (facts["shop_type"], facts["catalog_source"]) == (None, "WooCommerce")


def test_only_a_shop_of_this_repository_is_public(folder):
    assert shops.ShopFolder(shops.GARDEN).facts["shop_source"] == "code"
    (folder / "about.json").write_text('{"shop_type": "tools", "shop_source": "code"}', encoding="utf-8")
    with pytest.raises(Stop, match=r"about.json cannot be used.*unknown name shop_source"):
        shops.ShopFolder(folder)


def test_the_same_products_in_another_order_are_the_same_shop_and_a_new_price_is_not(folder):
    path = folder / "catalog.csv"
    first, *products = path.read_text(encoding="utf-8").splitlines(keepends=True)
    before = shops.ShopFolder(folder).facts
    path.write_text("".join([first, *reversed(products)]), encoding="utf-8")
    moved = shops.ShopFolder(folder).facts
    path.write_text("".join([first, *products]).replace("64.83", "64.84"), encoding="utf-8")
    changed = shops.ShopFolder(folder).facts
    assert before["shop_files_sha256"] != moved["shop_files_sha256"]
    assert before["shop_sha256"] == moved["shop_sha256"] != changed["shop_sha256"]


@pytest.mark.parametrize(
    "questions, problem",
    [
        ([], "at least one question"),
        ([["D1", "How much?", [], "9 €"]], "a question has id, question, key"),
        ([QUESTION | {"kinds": "price"}], "a question has id, question, key"),
        ([QUESTION | {"key": 9}], "not of the right kind"),
        ([QUESTION | {"amounts": [64.83]}], "an amount is written between quotes"),
        ([QUESTION, QUESTION], "its own id"),
        ([QUESTION | CONVERSATION], "messages in place of question"),
        ([{"id": "D1", "key": "Yes."}], "a question has id, question, key"),
        ([CONVERSATION | {"messages": []}], "each message a text on one line"),
        ([CONVERSATION | {"messages": ["Is it light?", " "]}], "each message a text on one line"),
        ([CONVERSATION | {"messages": ["Is it light?\nHow much?"]}], "each message a text on one line"),
        ([CONVERSATION | {"messages": ["Is it light?", 9]}], "each message a text on one line"),
    ],
    ids=[
        *("empty", "list", "unknown name", "key as a number", "amount as a number", "same id twice"),
        *("question and messages", "no question", "no message", "blank message", "two lines", "message as a number"),
    ],
)
def test_a_mistake_in_the_questions_is_named(folder, questions, problem):
    (folder / "questions.json").write_text(json.dumps(questions), encoding="utf-8")
    with pytest.raises(Stop, match=f"questions.json cannot be used.*{problem}"):
        shops.ShopFolder(folder)


def test_two_shops_with_the_same_name_are_refused_and_the_same_folder_twice_counts_once(folder):
    other = folder / "elsewhere" / folder.name
    other.mkdir(parents=True)
    for name in ("shop.toml", "catalog.csv", "questions.json"):
        (other / name).write_bytes((folder / name).read_bytes())
    assert len(shops.load([folder, f"{folder}/."])) == 1
    with pytest.raises(Stop, match="same name"):
        shops.load([folder, other])

"""What the page reads in the text of a screen: the messages, the products, and the ones that "[P1]" stands for."""

import pytest
from page_bridge import call, run_page

from benchmarks.recorder import join, screen

DRILL = {
    "title": "Drill | 18 V",
    "price": "64,83\u00a0€",
    "availability": "In stock",
    "versions_in_stock": "",
    "compared_with": "Compared with: Saw",
    "note": "The cheapest",
    "link": "https://shop.example/drill",
    "safety_texts": [{"kind": "Warning", "text": "Wear glasses."}],
}
SAW = DRILL | {"title": "Saw", "price": "", "compared_with": "", "note": "", "link": "", "safety_texts": []}
EMPTY = {"products": [], "total": "", "delivery": [], "info": [], "contact": ""}
FULL = {
    "text": "Two tools.\n\nBoth are here.",
    "products": [DRILL, SAW],
    "total": "2 × Saw = 20,00 €",
    "headings": {"delivery": "Delivery (abroad: ask the shop first)"},
    "delivery": [{"carrier": "Post", "cost": "5,00 €", "days": "2 days"}],
    "info": ["Free from 80 €."],
    "contact": "Call the shop.",
}


def write_screen(answer):
    """What the recorder writes of an answer."""
    return screen(EMPTY | answer)


def write_conversation(messages, *screens):
    """What the recorder writes of a conversation. "": no answer came."""
    turns = [{"screen": one, "error": None if one else "TimeoutError", "wait_seconds": 1} for one in screens]
    return join(messages, turns)["screen"]


def read_turns(messages, text):
    return run_page([call("screens/customer-screen.js", "readTurns", messages, text)])[0]


def test_a_screen_gives_its_text_and_each_thing_that_the_program_added():
    [turn] = read_turns(["Tools?"], write_screen(FULL))

    assert turn["screen"] == {
        "text": "Two tools.\n\nBoth are here.",
        "cards": [
            {
                "title": "Drill | 18 V",
                "price": "64,83 €",
                "stock": "In stock. Compared with: Saw",
                "why": "The cheapest",
                "safety": ["Warning: Wear glasses."],
            },
            {"title": "Saw", "price": "", "stock": "In stock", "why": "", "safety": []},
        ],
        "totals": ["2 × Saw = 20,00 €"],
        "deliveries": [["Delivery (abroad: ask the shop first)"], ["Post", "5,00 €", "2 days"]],
        "shop": ["Free from 80 €.", "Call the shop."],
    }


@pytest.mark.parametrize(
    ("screens", "read"),
    [
        pytest.param(["Yes.\n\nIt is.", "No."], [("A?", "Yes.\n\nIt is."), ("B?", "No.")], id="each one"),
        pytest.param(["", "No."], [("A?", None), ("B?", "No.")], id="an empty reply, then an answer"),
        pytest.param(["Yes.", ""], [("A?", "Yes."), ("B?", None)], id="a failure"),
        pytest.param([""], [("A?", None)], id="none"),
    ],
)
def test_a_conversation_gives_each_message_with_what_came_back(screens, read):
    messages = ["A?", "B?"]
    shown = [write_screen({"text": one}) if one else "" for one in screens]

    turns = read_turns(messages, write_conversation(messages, *shown))

    assert [(turn["message"], turn["screen"] and turn["screen"]["text"]) for turn in turns] == read


@pytest.mark.parametrize(
    ("sentences", "products"),
    [
        pytest.param(["The Lock [P1] is here."], {"[P1]": "Lock"}, id="the name before it"),
        pytest.param(["The folding lock [P1] is here."], {"[P1]": "Folding lock"}, id="the longest name"),
        pytest.param(["It [P1] is good.", "The Lock [P1] too."], {"[P1]": "Lock"}, id="named in a later sentence"),
        pytest.param(["A lock of steel [P1], and Lock [P2]."], {"[P1]": None, "[P2]": "Lock"}, id="another name"),
        pytest.param(["The padlock [P1] is here."], {"[P1]": None}, id="the end of another word"),
        pytest.param(["La Fourche-bêche Taupe [P1]."], {"[P1]": None}, id="the end of a word with a hyphen"),
        pytest.param(["The Lock is here."], {}, id="no product"),
    ],
)
def test_a_removed_sentence_says_a_product_only_when_its_name_is_just_before(sentences, products):
    cards = [{"title": title} for title in ("", "Lock", "Folding lock", "Bêche Taupe")]
    [found] = run_page([call("screens/customer-screen.js", "findProducts", sentences, cards)])
    assert {one["mark"]: one["title"] for one in found} == products


@pytest.mark.parametrize("link", ["https://shop.example/drill", "https://shop.example/drill | 18 V | x", ""])
def test_a_card_is_read_whole_with_the_address_of_its_title_whatever_it_holds(link):
    [turn] = read_turns(["Tools?"], write_screen({"text": "Drills.", "products": [DRILL | {"link": link}]}))

    assert turn["screen"]["cards"] == [
        {
            "title": "Drill | 18 V",
            "price": "64,83 €",
            "stock": "In stock. Compared with: Saw",
            "why": "The cheapest",
            "safety": ["Warning: Wear glasses."],
        }
    ]

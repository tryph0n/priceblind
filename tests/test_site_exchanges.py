"""The exchanges of docs/index.html show what the present program gives for the recorded AI texts."""

import html
import json
import re
from html.parser import HTMLParser
from pathlib import Path

import pytest
from conftest import ScriptedModel

from priceblind.assistant import Conversation
from priceblind.shop import LABELS, Shop

REPOSITORY = Path(__file__).resolve().parents[1]
RECORDED = json.loads((REPOSITORY / "benchmarks/results/bike_shop_exchanges.json").read_text(encoding="utf-8"))
PAGE = (REPOSITORY / "docs/index.html").read_text(encoding="utf-8")
EXCHANGES = json.loads(re.search(r'<script type="application/json" id="exchanges">(.*?)</script>', PAGE, re.S)[1])
REASONS = dict(re.findall(r'"([^"]+)": "([^"]+)",', PAGE[PAGE.index("const REASONS") :]))
PAIR = PAGE.index('id="pair"')  # the exchange that shows without JavaScript


class StaticCopy(HTMLParser):
    """The static exchange as the reader sees it: the pieces of text of the customer part, in order, and the
    paragraphs of what the AI wrote (a struck sentence is shown as <s>text</s>). Comments are not text.
    """

    def __init__(self, markup: str):
        super().__init__()
        self.customer: list[str] = []
        self.written: list[list[str]] = []
        self.part = ""  # "customer", "ai" or "" for anything else
        self.paragraph: list[str] | None = None
        self.struck = False
        self.feed(markup)

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if attrs.get("id") == "talk":
            self.part = "customer"
        elif attrs.get("class") == "slip ai":
            self.part = "ai"
        elif attrs.get("class") in ("more-questions", "back", "slip program", "comment"):
            self.part = ""
        if tag == "p" and self.part == "ai":
            self.paragraph = []
        self.struck = tag == "s"

    def handle_endtag(self, tag):
        if tag == "p" and self.paragraph is not None:
            self.written.append(self.paragraph)
            self.paragraph = None
        self.struck = False

    def handle_data(self, data):
        piece = plain(data)
        if self.struck:
            piece = f"<s>{piece}</s>"
        if piece and self.part == "customer":
            self.customer.append(piece)
        elif piece and self.paragraph is not None:
            self.paragraph.append(piece)


def plain(text: str) -> str:
    """The page and the program write the same text with other spaces and apostrophes."""
    text = html.unescape(text).replace("’", "'")
    return re.sub(r"[\s\u202f]+", " ", text).strip()


def replay(recorded: dict) -> tuple[dict, list]:
    """What the present program gives for the recorded tool calls and AI sentences: the answer, each sentence."""
    calls = [(step["tool"], json.loads(step["arguments"])) for step in recorded["back_room"] if step["from"] == "ai"]
    text = " ".join(sentence for sentence, _ in recorded["checked"])
    shop = Shop(REPOSITORY / "benchmarks/bike_shop/shop.toml")
    conversation = Conversation(shop, ScriptedModel(*calls, text))
    return conversation.ask(recorded["question"]), conversation.checked


def test_page_has_the_recorded_questions():
    assert [plain(e["question"]) for e in EXCHANGES] == [plain(e["question"]) for e in RECORDED]


@pytest.mark.parametrize("recorded", RECORDED, ids=[exchange["question"] for exchange in RECORDED])
def test_page_shows_what_the_program_gives_for_the_recorded_ai_texts(recorded):
    reply, checked = replay(recorded)
    shown = next(e for e in EXCHANGES if plain(e["question"]) == plain(recorded["question"]))
    assert plain(shown["answer"]) == plain(reply["text"])
    assert [plain(line) for line in shown.get("info", [])] == [plain(line) for line in reply["info"]]
    assert [
        (plain(p.get("note", "")), plain(p["name"]), plain(p.get("compared_with", "")), plain(p["price"]))
        for p in shown["products"]
    ] == [
        (plain(p["note"]), plain(p["title"]), plain(p["compared_with"]), plain(p["price"])) for p in reply["products"]
    ]
    assert plain(shown.get("total", "")) == plain(reply["total"])
    assert [(plain(s[0]), *s[1:]) for s in shown["sentences"]] == [
        (plain(s), r) if r else (plain(s),) for s, r in checked
    ]


def test_static_copy_shows_what_the_program_gives_for_its_exchange():
    copy = StaticCopy(PAGE[PAIR : PAGE.index("</section>", PAIR)])
    [recorded] = [e for e in RECORDED if plain(e["question"]) == copy.customer[0]]  # fails if not found
    reply, checked = replay(recorded)
    products = (piece for p in reply["products"] for piece in (p["note"], p["title"], p["availability"], p["price"]))
    shop = ["Boutique de vélos", *reply["info"]] if reply["info"] else []
    customer = [recorded["question"], reply["text"], *products, reply["total"], *shop]
    assert copy.customer == [plain(piece) for piece in customer if piece]
    assert copy.written == [
        ["Phrase retirée :", f"<s>{plain(s)}</s>", plain(f"Phrase retirée : {REASONS[r]}.")] if r else [plain(s)]
        for s, r in checked
    ]


def test_each_box_of_the_page_starts_with_the_notice_of_the_program():
    labels = LABELS["fr"]
    notice = plain(" ".join([labels["ai"], labels["sensitive"], labels["notice"]]))
    shown = [plain(text) for text in re.findall(r'<p class="notice">(.*?)</p>', PAGE, re.S)]
    assert shown and set(shown) == {notice}

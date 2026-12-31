"""What a customer read, cut again in the pieces that the program wrote."""

import os

import pytest

if "CI" not in os.environ:  # in the CI, a missing tool must fail and not hide these tests
    pytest.importorskip("inspect_ai", reason="needs: uv sync --group bench")

from benchmarks import pieces, recorder
from benchmarks.stop import Stop

LINK = "https://shop.example/find?a | b"


def a_product(title, price, **facts):
    usual = {"availability": "In stock", "versions_in_stock": "", "compared_with": "", "note": "", "link": ""}
    return {"title": title, "price": price, "safety_texts": []} | usual | facts


def test_each_piece_of_a_screen_has_its_kind_and_its_parts_in_the_order_of_the_customer():
    products = [
        a_product("Glue | strong", "5,00\u00a0€", versions_in_stock="Sizes: S, M", note="The cheapest", link=LINK),
        a_product("Brush", "3,00\u00a0€", safety_texts=[{"kind": "Warning", "text": "Not a toy.\nKeep it dry."}]),
    ]
    answer = {
        "text": "Two products fit. Read this:\n- the glue\n- the brush",
        "products": products,
        "total": "Total: 8,00\u00a0€",
        "headings": {"delivery": "Delivery"},
        "delivery": [{"carrier": "Post | parcel", "cost": "4,35\u00a0€", "days": "3 days"}],
        "info": ["Returns: 30 days."],
        "contact": "Write to us.",
    }
    cards = [{"title": product["title"], "price": product["price"]} for product in products]
    assert pieces.cut({"screen": recorder.screen(answer), "cards": cards}) == [
        {"kind": "sentence", "text": "Two products fit."},
        {"kind": "sentence", "text": "Read this:\n"},
        {"kind": "sentence", "text": "- the glue\n"},
        {"kind": "sentence", "text": "- the brush"},
        {
            "kind": "card",
            "title": "Glue | strong",
            "price": "5,00 €",
            "stock": "In stock. Sizes: S, M",
            "note": "The cheapest",
            "link": LINK,
        },
        {"kind": "card", "title": "Brush", "price": "3,00 €", "stock": "In stock", "note": "", "link": ""},
        {"kind": "safety", "text": "Warning: Not a toy."},
        {"kind": "safety", "text": "Keep it dry."},
        {"kind": "total", "text": "Total: 8,00 €"},
        {"kind": "delivery_title", "text": "Delivery"},
        {"kind": "delivery", "carrier": "Post | parcel", "cost": "4,35 €", "days": "3 days"},
        {"kind": "shop", "text": "Returns: 30 days."},
        {"kind": "shop", "text": "Write to us."},
    ]


def test_a_message_with_no_answer_is_one_piece():
    assert pieces.cut({"screen": None, "cards": []}) == [{"kind": "no_answer"}]


@pytest.mark.parametrize(
    "added",
    [
        pytest.param("  [card] Glue | 5,00 € | In stock | \n  [card] Glue | 1,00 € | In stock | ", id="one card more"),
        pytest.param("  [card] Glue | 1,00 € | In stock | ", id="a card of another price"),
        pytest.param("  [shop] Returns: 30 days.\n  [card] Glue | 5,00 € | In stock | ", id="another order"),
        pytest.param("  [safety] Not a toy.\n  [card] Glue | 5,00 € | In stock | ", id="safety with no card before"),
        pytest.param("  [card] Glue | 5,00 € | In stock | \nand more", id="a text under the lines of the program"),
    ],
)
def test_a_screen_that_the_program_did_not_write_so_is_refused(added):
    with pytest.raises(Stop):
        pieces.cut({"screen": f"It fits.\n{added}", "cards": [{"title": "Glue", "price": "5,00\u00a0€"}]})

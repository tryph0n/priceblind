"""The chart along the shops, for one round: its figures, its notes and its box, run in Node."""

import pytest
from page_bridge import call, run_page

from results_page.invented.rows import a_round, an_answer, final, make_file

SMALL, LARGE = "INVENTED/small", "INVENTED/large"
BOTH = [SMALL, LARGE]


def ask(shop, count, right, model=SMALL):
    """The run of a model that is right on the first questions of a shop."""
    answers = [
        an_answer(f"{shop}{index}", cost_usd=0.0019, **final(2 if index < right else 0)) for index in range(count)
    ]
    run_id = f"{model} {shop}"
    return a_round(1, *answers, run_id=run_id, series=run_id, model_id=model, shop_id=f"INVENTED_{shop}_shop")


def open_shops(*rounds, **choices):
    """(the data, the state with these choices, its chart along the shops)"""
    data = make_file(*rounds)
    [opening] = run_page([call("state/state.js", "openPage", data)])
    state = opening | {"models": [SMALL], "along": "shop", "marks": {SMALL: 0, LARGE: 1}} | choices
    return data, state, *run_page([call("state/chart.js", "openChart", state, opened=True)], data)


def draw(*rounds, **choices):
    """What the chart is drawn with, or None."""
    chart = open_shops(*rounds, **choices)
    [drawn] = run_page([call("screens/shops.js", "makeShopFigures", *chart, "Right answers by shop")])
    return drawn and drawn["figures"]


def read_ends(figures):
    """{shop: [the text at the end of each of its rows, and whether it has a point]}"""
    return {
        shop["name"]: [(point["text"], point.get("value") is not None) for point in shop["points"]]
        for shop in figures["shops"]
    }


def test_a_shop_has_its_point_from_20_questions_and_only_their_number_below():
    assert read_ends(draw(ask("book", 20, 15), ask("flower", 19, 19), ask("toy", 5, 5))) == {
        "INVENTED book shop": [("75%", True)],
        "INVENTED flower shop": [("19 questions", False)],
        "INVENTED toy shop": [("5 questions", False)],
    }


@pytest.mark.parametrize(
    ("small", "large", "ends"),
    [
        pytest.param(12, 12, [("12 questions", False)], id="the same number"),
        pytest.param(12, 19, [("12 to 19 questions", False)], id="two numbers"),
        pytest.param(20, 12, [("50%", True), ("12 questions", False)], id="one has its point"),
    ],
)
def test_a_shop_without_a_point_has_one_text_for_all_its_lines(small, large, ends):
    rounds = [ask("book", 20, 10), ask("book", 20, 10, LARGE), ask("toy", small, 10), ask("toy", large, 10, LARGE)]
    figures = draw(*rounds, models=BOTH, all_questions=True)
    assert read_ends(figures)["INVENTED toy shop"] == ends


def test_the_chart_says_each_figure_to_a_person_who_does_not_see_it():
    rounds = ask("book", 20, 15), ask("book", 20, 10, LARGE), ask("toy", 5, 5), ask("toy", 5, 5, LARGE)
    assert draw(*rounds, models=BOTH)["label"] == (
        "Right answers by shop. INVENTED book shop: INVENTED/small 75%, INVENTED/large 50%; "
        "INVENTED toy shop: 5 questions. Shown: INVENTED/large, INVENTED book shop."
    )


def test_an_amount_has_a_point_and_an_axis_without_a_range():
    figures = draw(ask("book", 20, 15), measure="cost")
    [[point]] = [shop["points"] for shop in figures["shops"]]
    assert (point["text"], point["low"], point["high"]) == ("$1.90", None, None)
    assert figures["axis"]["limits"] == [0, 2]


def test_no_chart_is_drawn_when_no_shop_has_a_point_and_a_sentence_says_why():
    rounds = ask("book", 19, 15), ask("toy", 5, 5)
    [notes] = run_page([call("screens/chart-notes.js", "listNotes", *open_shops(*rounds), None)])
    assert draw(*rounds) is None
    assert notes == ["No point in INVENTED book shop and INVENTED toy shop (fewer than 20 graded questions)."]


@pytest.mark.parametrize(
    ("small", "large"),
    [
        pytest.param((20, 5), (20, 15), id="two points"),
        pytest.param((24, 20), (19, 3), id="the weakest line has no point"),
    ],
)
def test_the_box_opens_on_the_weakest_line_of_the_first_shop_that_has_a_point(small, large):
    rounds = ask("book", 19, 5), ask("book", 19, 15, LARGE), ask("toy", *small), ask("toy", *large, LARGE)
    _, _, chart = open_shops(*rounds, models=BOTH)
    assert chart["shown"] == {"line": SMALL, "at": "INVENTED_toy_shop"}

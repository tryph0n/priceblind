"""The title of the window: two windows, and two steps of Back, can be told apart."""

import pytest
from page_bridge import call, run_page

from results_page.invented.rows import a_round, an_answer, make_file

SMALL, LARGE = "INVENTED/small", "INVENTED/large"
DATA = make_file(
    a_round(0, an_answer("Q1")),
    a_round(1, an_answer("Q1"), an_answer("Q2", question_kind="need")),
    a_round(1, an_answer("Q1"), run_id="large", series="INVENTED-1", model_id=LARGE),
)
FIRST, LAST = (one["key"] for one in DATA["rounds"])
READING = {"tab": "answers", "model": SMALL, "round": LAST}


def name_views(*choices):
    """The title of the page after each choice from its opening, without the name of the site."""
    [opening] = run_page([call("state/state.js", "openPage", DATA)])
    states = [opening | one for one in choices]
    return run_page([call("screens/view-name.js", "describeView", DATA, one, f"{one['tab']}.title") for one in states])


@pytest.mark.parametrize(
    ("choice", "title"),
    [
        pytest.param({}, "Explore", id="nothing chosen"),
        pytest.param(
            {"models": [SMALL, LARGE], "filters": {"kind": ["price", "need"]}},
            f"{SMALL}, {LARGE}, Right answers over the rounds, Kind of question: Price and Need, Explore",
            id="models and a filter",
        ),
        pytest.param(
            {"models": [SMALL], "along": "kind", "split_by": "shop"},
            f"{SMALL}, Right answers by kind of question, one result for each shop, Explore",
            id="another way to draw",
        ),
        pytest.param(READING, f"{SMALL}, round 2, Answers", id="answers"),
    ],
)
def test_the_title_gives_the_choices_then_the_tab(choice, title):
    assert name_views(choice) == [title]


def test_each_choice_changes_the_title():
    chart = {"models": [SMALL]}
    choices = [
        chart,
        chart | {"measure": "cost"},
        chart | {"along": "shop"},
        chart | {"split_by": "program"},
        chart | {"all_questions": True},
        chart | {"point": {"line": SMALL, "at": FIRST}},
        chart | {"point": {"line": SMALL, "at": LAST}},
        chart | {"filters": {"round": [FIRST]}},
        READING,
        READING | {"answer": {"shop_id": "INVENTED_tool_shop", "question_id": "Q1", "is_against": False}},
        READING | {"round": FIRST},
        READING | {"filters": {"round": [FIRST]}},
        {"measure": "cost"},
    ]

    assert len(set(name_views(*choices))) == len(choices)

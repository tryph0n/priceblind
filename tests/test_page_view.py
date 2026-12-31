"""The view that the screens count with, made from the choices of the visitor."""

from page_bridge import a_view, call, run_page

from results_page.invented.rows import a_round, an_answer, final, make_file

SMALL, LARGE = "INVENTED/small", "INVENTED/large"
RIGHT, WRONG = final(2), final(0)
ALL = [an_answer("Q1", **RIGHT), an_answer("Q2", **WRONG), an_answer("Q3", **RIGHT)]
# The first round did not ask Q3, so the rounds of the small model have two questions in common.
DATA = make_file(
    a_round(0, *ALL[:2]), a_round(1, *ALL), a_round(1, ALL[0], run_id="large", series="INVENTED-1", model_id=LARGE)
)
LAST = DATA["rounds"][1]["key"]


def make_views(*choices):
    """The view of each choice, from the page that just opened."""
    [opening] = run_page([call("state/state.js", "openPage", DATA)])
    return run_page([call("state/view.js", "makeView", DATA, opening | one) for one in choices])


def test_the_answers_are_counted_for_the_model_and_the_round_that_are_read_and_the_chart_for_the_ticked_models():
    chart = {"models": [LARGE, SMALL], "filters": {"kind": ["price"]}, "all_questions": True}
    reading = chart | {"tab": "answers", "model": SMALL, "round": LAST, "series": 1, "all_questions": False}

    [of_chart, of_answers] = make_views(chart, reading)

    kept = a_view(filters={"kind": ["price"], "model": [LARGE, SMALL]}, all_questions=True, round=None, series=None)
    assert of_chart == kept
    assert of_answers == kept | {
        "filters": {"kind": ["price"], "model": [SMALL]},
        "all_questions": False,
        "round": LAST,
        "series": 1,
    }


def test_before_the_choice_the_numbers_are_those_of_all_the_questions():
    picked = {"tab": "answers", "filters": {"kind": ["price"], "result": ["wrong"]}}
    views = make_views({}, picked, picked | {"model": SMALL}, picked | {"round": LAST})

    numbers = run_page([call("calc/list.js", "countQuestions", view, opened=True) for view in views], DATA)

    assert numbers == [3, 3, 3, 3]

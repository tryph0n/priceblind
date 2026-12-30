"""The table of every measure: site/calc/measures.js, run in Node."""

import pytest
from page_bridge import a_view, call, run_page

from results_page.invented.rows import a_round, an_answer, final, make_file

SMALL, LARGE = "INVENTED/small", "INVENTED/large"
FULL, WRONG = final(2), final(0, harm=["price"])


def ask(*names, **changes):
    return [an_answer(name, **changes) for name in names]


def measure_all(measure, *lines):
    """The table of a model with two graded rounds and a last one that nobody graded, where one question changed."""
    data = make_file(
        a_round(1, *ask("Q1", "Q2", **FULL, cost_usd=0.001), *ask("Q3", **WRONG, cost_usd=0.001)),
        a_round(2, *ask("Q1", **FULL, cost_usd=0.002), *ask("Q2", "Q3", **WRONG, cost_usd=0.002)),
        a_round(3, *ask("Q1", "Q2", "Q4", cost_usd=0.003)),
    )
    view = a_view(measure=measure)
    [chart] = run_page([call("calc/points.js", "makeChart", view, opened=True)], data)
    return run_page([call("calc/measures.js", "measureAll", view, chart, list(lines), opened=True)], data)[0]


def read(measured, measure):
    return [(one["value"], one["total"], one["why"]) for one in measured["figures"][measure]]


def test_every_measure_has_the_first_and_the_last_graded_round_when_the_drawn_one_needs_grades():
    [small] = measure_all("right", SMALL)
    assert small["rounds"] == ["run1", "run2"]
    assert [one["seen"] for one in small["figures"]["price_or_rule"]] == [1, 2]
    assert read(small, "cost") == [(pytest.approx(1), 3, None), (pytest.approx(2), 3, None)]


def test_a_drawn_cost_has_all_its_rounds_and_a_share_says_that_nobody_graded_the_last_one():
    [small] = measure_all("cost", SMALL)
    assert small["rounds"] == ["run1", "run3"]
    assert read(small, "cost") == [(pytest.approx(1), 2, None), (pytest.approx(3), 2, None)]
    assert read(small, "right") == [(1, 2, None), (None, 0, "no grade")]


def test_a_model_without_a_question_keeps_its_column_with_no_round():
    [large] = measure_all("right", LARGE)
    assert large["rounds"] == []

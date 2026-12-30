"""Why a line of a chart has no point at a place: site/calc/gaps.js, run in Node."""

from page_bridge import a_view, call, run_page

from results_page.invented.rows import a_failure, a_round, an_answer, final, make_file, provisional

SMALL, LARGE = "INVENTED/small", "INVENTED/large"
FULL = final(2)


def ask(numbers, **changes):
    return [an_answer(f"Q{number}", **changes) for number in numbers]


def list_gaps(*rounds, model=SMALL, **view):
    """{the place: why the line of this model has no point there}"""
    data, view = make_file(*rounds), a_view(**view)
    shown = {"lines": [model], "places": [one["key"] for one in data["rounds"]]}
    [chart] = run_page([call("calc/points.js", "makeChart", view, opened=True)], data)
    [found] = run_page([call("calc/gaps.js", "listGaps", view, chart, shown, opened=True)], data)
    return {gap["at"]: gap["why"] for gap in found}


def test_each_round_without_a_point_has_its_reason():
    other = {"run_id": "alone", "model_id": LARGE}
    found = list_gaps(
        a_round(1, *ask(range(6), **FULL)),
        a_round(2, *ask(range(6), **FULL), **other),
        a_round(3, *ask(range(6), **provisional(2))),
        a_round(4, *ask(range(6))),
        a_round(5, *ask(range(6), **FULL)),
    )
    assert found == {"alone": "not asked", "run3": "other grader", "run4": "no grade"}


def test_a_round_with_fewer_than_six_questions_says_so():
    few = a_round(1, *ask(range(5), **FULL)), a_round(2, *ask(range(6), **FULL))
    assert list_gaps(*few) == {"run1": "few", "run2": "few"}
    assert list_gaps(*few, all_questions=True) == {"run1": "few"}


def test_a_round_whose_answers_all_failed_has_no_cost_and_not_a_missing_grade():
    rounds = a_round(1, *ask(range(6))), a_round(2, *ask(range(6), **a_failure()))
    assert list_gaps(*rounds, measure="cost") == {"run2": "no value"}


def test_a_model_whose_rounds_have_no_common_question_says_so_beside_the_line_of_another():
    large = {"model_id": LARGE}
    rounds = (
        a_round(1, *ask(range(6), **FULL)),
        a_round(1, *ask(range(6), **FULL), run_id="large1", **large),
        a_round(2, *ask(range(6, 12), **FULL), run_id="large2", **large),
    )
    assert list_gaps(*rounds, model=LARGE) == {"large1": "not common", "large2": "not common"}

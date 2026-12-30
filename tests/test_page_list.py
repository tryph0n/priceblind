"""The list of the answers and the numbers that open it: site/calc/list.js, run in Node."""

import json
from itertools import product

import pytest
from page_bridge import a_view, call, run_page

from priceblind import advice
from results_page.data import make_data, write_json
from results_page.invented.rows import a_failure, a_round, an_answer, final, make_file, provisional
from results_page.invented.story import LARGE, MEDIUM, SMALL, TOOLS, tell_story

FULL = final(2)
# The ticked models, and the filters. Two models have not the same number of series, so the second and the third ones
# change what counts for the faults.
CHOICES = (
    ([SMALL, LARGE, MEDIUM], {}),
    ([SMALL], {}),
    ([LARGE], {}),
    ([SMALL], {"kind": ["price", "need"]}),
    ([LARGE, MEDIUM], {"shop": [TOOLS]}),
)


@pytest.fixture(scope="module")
def invented():
    return json.loads(write_json(make_data(*tell_story(), None, grades=0)))


def run_each(data, file, function, arguments):
    return run_page([call(file, function, *given, opened=True) for given in arguments], data)


def list_all(data, views):
    return [asked["lines"] for asked in run_each(data, "calc/list.js", "listQuestions", [[view] for view in views])]


def list_names(data, view):
    names = data["answers"]["question_id"]
    return [names[line["index"]] for line in list_all(data, [view])[0]]


def find_faults(places, numbers, lists):
    """What a visitor would see: a number that is not the length of the list that it opens."""
    return [
        f"{place}: the page says {number}, the list has {len(lines)}"
        for place, number, lines in zip(places, numbers, lists, strict=True)
        if number != len(lines)
    ]


def test_the_number_of_each_point_is_the_length_of_the_list_that_it_opens(invented):
    ways = [(along["filter"], line["filter"]) for along in invented["along"] for line in invented["split_by"]]
    [opening] = run_page([call("state/state.js", "openPage", invented)])
    states = [
        opening
        | {"measure": measure["key"], "along": along, "split_by": split_by, "all_questions": all_questions}
        | {"models": models, "filters": filters}
        for measure, (along, split_by), all_questions, (models, filters) in product(
            invented["measures"], ways, (False, True), CHOICES
        )
        if along != split_by and (split_by == "model" or len(models) == 1)
    ]
    charts = run_each(invented, "state/chart.js", "openChart", [[state] for state in states])
    points = [
        (state, chart, {"line": line["key"], "at": point["at"]}, point)
        for state, chart in zip(states, charts, strict=True)
        for line in chart["chart"]["lines"]
        for point in line["points"]
    ]
    opened = run_each(invented, "state/chart.js", "openPoint", [given for *given, _ in points])
    names = {name: invented[name] for name in ("measures", "filters")}
    views = run_page([call("state/view.js", "makeView", names, state) for state in opened])
    of_shares = [index for index, (*_, point) in enumerate(points) if point["seen"] is not None]
    counted = run_page([call("calc/list.js", "openCount", names, views[index]) for index in of_shares])
    lists = list_all(invented, views + counted)
    places = [f"{state}, {place}" for state, _, place, _ in points]
    numbers = [point["questions"] for *_, point in points] + [points[index][-1]["seen"] for index in of_shares]
    assert {along for (along, _) in ways} == {state["along"] for state, *_ in points}
    assert find_faults(places + [places[index] for index in of_shares], numbers, lists) == []


def test_the_number_beside_each_value_of_a_filter_is_the_length_of_the_list_after_the_click(invented):
    chart_series = 1  # the list came from a chart where the other model had one series
    answers = [
        a_view(filters={"model": [SMALL], **chosen}, round=invented["rounds"][index]["key"], series=series)
        for index, chosen, series in product(
            (2, 5, 11), ({}, {"kind": ["price"]}, {"fault": ["other"]}), (None, chart_series)
        )
    ]
    values = {
        one["key"]: [value["key"] for value in one["values"]] for one in invented["filters"] if "answers" in one["tabs"]
    }
    clicks = [(view, key, value) for view in answers for key in values for value in values[key]]
    counts = iter(
        run_each(invented, "calc/list.js", "countValues", [[view, key] for view in answers for key in values])
    )
    numbers = [number for view in answers for key in values for number in next(counts).values()]
    after = [
        view
        if view["filters"].get(key) == [value]
        else view | {"series": None, "filters": view["filters"] | {key: [value]}}
        for view, key, value in clicks
    ]
    assert find_faults(clicks, numbers, list_all(invented, after)) == []


def test_the_numbers_beside_the_filters_count_each_common_question_once():
    """97 questions in the last of 8 rounds, each asked to two models. Five of them were changed for this round."""
    common = [an_answer(f"Q{number}", **FULL) for number in range(92)]
    others = [f"Q{number}" for number in range(92, 97)]
    rounds = [
        a_round(
            day,
            *common,
            *(an_answer(name, question_key=key, **FULL) for name in others),
            run_id=f"{day}{model}",
            model_id=model,
        )
        for day, key in [*((day, "old") for day in range(1, 8)), (8, "new")]
        for model in (SMALL, LARGE)
    ]
    views = [[a_view(all_questions=all_questions), "shop"] for all_questions in (False, True)]
    assert run_each(make_file(*rounds), "calc/list.js", "countValues", views) == [{TOOLS: 92}, {TOOLS: 97}]


def test_a_filter_gives_the_numbers_of_the_view_after_the_click():
    """A model with one series beside it takes the second series away: its fault then does not count."""
    small = [
        a_round(1, an_answer(**grade), run_id=f"run{index}", series=f"INVENTED-{index}", model_id=SMALL)
        for index, grade in enumerate([FULL, final(0, ["price"])])
    ]
    data = make_file(*small, a_round(1, an_answer(**FULL), run_id="large", model_id=LARGE))
    alone, beside = a_view(filters={"model": [SMALL]}), a_view()
    counts = run_each(
        data,
        "calc/list.js",
        "countValues",
        [[alone, "fault"], [beside, "fault"], [beside | {"filters": {"fault": ["price_or_rule"]}}, "model"]],
    )
    assert [counts[0]["price_or_rule"], counts[1]["price_or_rule"], counts[2]] == [1, 0, {LARGE: 0, SMALL: 1}]


def test_the_list_has_the_worst_first_and_a_filter_on_the_answers_keeps_some_of_its_lines():
    answers = [
        an_answer("full", **FULL),
        an_answer("no grade"),
        an_answer("price", **final(1, ["price"])),
        an_answer("wrong", **final(0)),
        an_answer("danger", **final(2, ["other", "danger"])),
        an_answer("half", **final(1)),
        an_answer("failed", **a_failure()),
        an_answer("cut", **FULL | {"cut": True}),
        an_answer("rule", **final(0, ["rule"])),
    ]
    data = make_file(a_round(1, *answers))
    whole = ["danger", "rule", "price", "failed", "wrong", "half", "cut", "full", "no grade"]
    assert list_names(data, a_view()) == whole
    assert list_names(data, a_view(filters={"result": ["half", "flawed"]})) == ["danger", "price", "half", "cut"]
    assert list_names(data, a_view(filters={"fault": ["price_or_rule"], "result": ["wrong"]})) == ["rule"]


def test_a_wrong_answer_whose_second_try_has_no_grade_stays_before_the_right_ones():
    second = an_answer("right", **FULL), an_answer("wrong"), an_answer("no grade")
    data = make_file(
        a_round(1, an_answer("right", **FULL), an_answer("wrong", **final(0)), an_answer("no grade")),
        a_round(1, *second, run_id="run2", series="INVENTED-2"),
    )
    assert list_names(data, a_view()) == ["wrong", "right", "no grade"]


@pytest.mark.parametrize(("all_questions", "names"), [(False, ["Q1"]), (True, ["Q1", "Q2"])])
def test_the_list_of_one_round_has_the_common_questions_of_the_rounds_of_its_chart(all_questions, names):
    data = make_file(a_round(1, an_answer("Q1", **FULL), an_answer("Q2", **FULL)), a_round(2, an_answer("Q1", **FULL)))
    assert list_names(data, a_view(round="run1", all_questions=all_questions)) == names


def test_the_list_of_one_round_reads_the_grades_of_this_round():
    data = make_file(a_round(1, an_answer(**provisional(2))), a_round(2, an_answer(**FULL)))
    (asked,) = run_each(data, "calc/list.js", "listQuestions", [[a_view(round="run1")]])
    assert (asked["source"], asked["lines"][0]["result"]) == ("provisional:INVENTED/reader", "right")


def test_a_question_is_one_line_that_says_how_many_of_its_tries_have_a_fault():
    grades = FULL, final(0, ["price"]), final(1, ["other"])
    rounds = [
        a_round(1, an_answer(**grade), run_id=f"run{index}", series=f"INVENTED-{index}")
        for index, grade in enumerate(grades)
    ]
    ((line,),) = list_all(make_file(*rounds), [a_view()])
    assert (line["result"], line["fault_group"], line["with_fault"], line["counted"]) == (
        "right",
        "price_or_rule",
        2,
        3,
    )


def test_a_filter_on_the_removed_sentences_keeps_the_answers_that_lost_one_for_this_reason():
    answers = [
        an_answer("money", removed_sentences=["It costs 3 €."]),
        an_answer("safety", removed_sentences=["It is safe."], reason=advice.POSSIBLE),
        an_answer("whole"),
    ]
    data = make_file(a_round(1, *answers))
    kept = [list_names(data, a_view(filters={"removed": [value]})) for value in ("price_or_amount", "none")]
    assert kept == [["money"], ["whole"]]


def test_an_amount_opens_no_list_of_the_questions_that_it_counts():
    data = make_file(a_round(1, an_answer()))
    with pytest.raises(AssertionError, match='"cost" counts no question'):
        run_page([call("calc/list.js", "openCount", data, a_view(measure="cost"))])

"""What the page chooses by itself when a round was asked again: `leaveRepeats` of site/calc/view.js, run in Node."""

import pytest
from page_bridge import a_view, call, run_page

from results_page.invented.rows import a_round, an_answer, final, make_file

SMALL, LARGE = "INVENTED/small", "INVENTED/large"
ONE, AGAIN = f"{SMALL} one", f"{SMALL} again"  # the round and its repeat, by their first run
PERSONS, GRADERS = f"persons:{'r' * 64}", f"graders:{'r' * 64}"


def a_series(day, name, model=SMALL, graded_by="persons", harm=(), questions=6, **changes):
    """One model asked once. Its first answer has these faults."""
    grades = [final(0 if harm else 2, harm, graded_by), *[final(2, graded_by=graded_by)] * (questions - 1)]
    answers = [an_answer(f"Q{number}", **grade) for number, grade in enumerate(grades)]
    return a_round(day, *answers, run_id=f"{model} {name}", series=name, model_id=model, **changes)


def a_repeat(**changes):
    """Round 1 asked again once, for the small model alone."""
    return a_series(3, "again", repeat=1, program_sha256="1" * 64, **changes)


# Two models are asked three times. The third series of the small one holds the only danger.
ROUND = (
    *[a_series(1, name, harm=harm) for name, harm in (("one", ()), ("two", ()), ("three", ["danger"]))],
    *[a_series(1, name, LARGE) for name in ("one", "two", "three")],
)
WITHOUT = make_file(*ROUND)
[FIRST] = [one["key"] for one in WITHOUT["rounds"]]


def open_explore(data, along):
    """The share of dangers of both models, as Explore opens it."""
    [opening] = run_page([call("state/state.js", "openPage", data)])
    state = opening | {"models": [LARGE, SMALL], "measure": "danger", "along": along}
    return run_page([call("state/chart.js", "openChart", state, opened=True)], data)[0]


@pytest.mark.parametrize("graded_by", ["graders", "persons"])
def test_the_page_opens_over_the_rounds_with_the_grades_the_series_and_the_point_of_the_round(graded_by):
    opened = open_explore(make_file(*ROUND, a_repeat(graded_by=graded_by)), "round")
    chart, expected = opened["chart"], open_explore(WITHOUT, "round")
    assert (chart["source"], chart["series"], opened["shown"]) == (PERSONS, 3, {"line": SMALL, "at": FIRST})
    of_round = [line | {"points": line["points"][:1]} for line in chart["lines"]]
    assert of_round == expected["chart"]["lines"]
    assert [(line["key"], line["points"][0]["seen"]) for line in of_round] == [(LARGE, 0), (SMALL, 1)]


@pytest.mark.parametrize("along", ["shop", "kind"])
def test_the_chart_of_one_round_is_that_of_the_round_with_all_its_models(along):
    opened = open_explore(make_file(*ROUND, a_repeat()), along)
    assert (opened["chart"]["round"], len(opened["chart"]["lines"])) == (FIRST, 2)
    assert opened == open_explore(WITHOUT, along)


@pytest.mark.parametrize(
    ("graded", "filters", "found"),
    [
        pytest.param("persons", {"round": [AGAIN]}, (AGAIN, GRADERS, 1), id="only the repeat"),
        pytest.param("persons", {"source": [GRADERS]}, (ONE, GRADERS, None), id="the source of the repeat"),
        pytest.param(None, {}, (ONE, None, None), id="nothing, and only the repeat has grades"),
    ],
)
def test_a_repeat_gives_the_round_and_the_grades_only_when_the_visitor_kept_only_repeats(graded, filters, found):
    first = a_series(1, "one") if graded else a_round(1, an_answer(), run_id=ONE)
    view = a_view(along="shop", filters=filters)
    [asked] = run_page(
        [call("calc/lines.js", "makeLines", view, opened=True)], make_file(first, a_repeat(graded_by="graders"))
    )
    assert (asked["round"], asked["source"], asked["series"]) == found


def test_a_repeat_with_fewer_questions_takes_none_away_from_its_round():
    data = make_file(a_series(1, "one"), a_repeat(questions=5))
    [chart] = run_page([call("calc/points.js", "makeChart", a_view(), opened=True)], data)
    assert [point["total"] for line in chart["lines"] for point in line["points"]] == [6, 5]


def test_the_words_the_table_and_the_tab_data_read_the_last_round_and_not_its_repeat():
    data, view = make_file(a_series(1, "one"), a_repeat(questions=5)), a_view()
    chart, basis, last = run_page(
        [
            call("calc/points.js", "makeChart", view, opened=True),
            call("calc/basis.js", "countPoints", view, opened=True),
            call("calc/last-round.js", "describeLastRound", data),
        ],
        data,
    )
    [[small]] = run_page([call("calc/measures.js", "measureAll", view, chart, [SMALL], opened=True)], data)
    assert (basis["lines"][0]["round"], basis["lines"][0]["total"]) == ("1", 6)
    assert small["rounds"] == [ONE]
    assert last["questions"] == 6

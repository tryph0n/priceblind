"""The charts of the page and their figures, on rounds made by hand: site/calc, run in Node."""

import pytest
from page_bridge import a_view, call, run_page

from priceblind import advice
from results_page.invented.rows import a_failure, a_round, an_answer, final, make_file, provisional

SMALL, LARGE = "INVENTED/small", "INVENTED/large"
SEEN = ("seen", "total", "left_out")
FULL, FALSE = final(2), final(0, ["price"])


def draw(*rounds, **view):
    return run_page([call("calc/points.js", "makeChart", a_view(**view), opened=True)], make_file(*rounds))[0]


def read(chart, *names):
    """{line: [the figures of each point]}"""
    return {line["key"]: [tuple(point[name] for name in names) for point in line["points"]] for line in chart["lines"]}


def ask(numbers, **changes):
    return [an_answer(f"Q{number}", **changes) for number in numbers]


@pytest.mark.parametrize(
    ("view", "said"),
    [
        pytest.param({"measure": "rihgt"}, 'no measure "rihgt"', id="measure"),
        pytest.param({"filters": {"colour": ["red"]}}, 'no filter "colour"', id="filter"),
        pytest.param({"filters": {"shop": ["gone"]}}, 'no value of the filter shop "gone"', id="value of a filter"),
        pytest.param({"round": "gone"}, 'no round "gone"', id="round"),
        pytest.param({"along": "fault"}, 'no value of along "fault"', id="way to draw"),
        pytest.param({"along": "shop", "split_by": "shop"}, '"shop" along its bottom and one line', id="one way twice"),
        pytest.param({"filters": {"source": ["graders:" + "r" * 64] * 2}}, "Only one source", id="two sources"),
        pytest.param({"filters": {"result": ["right"]}}, "no filter on the answers: result", id="filter on answers"),
    ],
)
def test_a_choice_that_a_chart_cannot_follow_is_an_error_that_names_it(view, said):
    with pytest.raises(AssertionError, match=said):
        draw(a_round(1, an_answer(**FULL)), **view)


def test_a_way_to_draw_that_no_question_line_has_is_an_error_and_not_an_empty_chart():
    data = make_file(a_round(1, an_answer(**FULL)))
    data["split_by"].append({"filter": "program", "label": "Program"})
    with pytest.raises(AssertionError, match='no column "program_sha256"'):
        run_page([call("calc/points.js", "makeChart", a_view(split_by="program"), opened=True)], data)


@pytest.mark.parametrize(
    ("changes", "right", "other"),
    [
        pytest.param(FULL, (1, 1, 0), (0, 1, 0), id="full"),
        pytest.param(final(2, ["other"]), (0, 1, 0), (1, 1, 0), id="full with a fault"),
        pytest.param(FULL | {"cut": True}, (0, 1, 0), (0, 1, 0), id="cut"),
        pytest.param(a_failure(), (0, 1, 0), (0, 1, 0), id="failed"),
        pytest.param({}, (0, 0, 1), (0, 0, 1), id="without a grade"),
        pytest.param(provisional(2, None), (0, 0, 1), (0, 0, 1), id="full, faults unknown"),
        pytest.param(provisional(1, None), (0, 1, 0), (0, 0, 1), id="half, faults unknown"),
    ],
)
def test_an_answer_enters_each_measure_or_is_not_graded(changes, right, other):
    source_of_the_round = provisional(2) if "provisional_answered" in changes else FULL
    beside = an_answer("Q0", question_kind="need", **source_of_the_round)
    rows, only = a_round(1, beside, an_answer(**changes)), {"filters": {"kind": ["price"]}}
    assert read(draw(rows, measure="right", **only), *SEEN) == {SMALL: [right]}
    assert read(draw(rows, measure="other", **only), *SEEN) == {SMALL: [other]}


def test_an_answer_that_never_came_is_no_wrong_answer_where_nobody_graded():
    flowers = a_round(1, *ask([1], **a_failure()), run_id="flowers", shop_id="INVENTED_flower_shop")
    assert read(draw(a_round(1, an_answer(**FULL)), flowers), *SEEN) == {SMALL: [(1, 1, 1)]}


def test_an_answer_with_two_faults_counts_in_the_worst_group_only():
    rounds = a_round(1, an_answer(**final(0, ["other", "price", "danger"])), an_answer("Q2", **FULL))
    found = [read(draw(rounds, measure=group), "seen", "total") for group in ("danger", "price_or_rule", "other")]
    assert found == [{SMALL: [(1, 2)]}, {SMALL: [(0, 2)]}, {SMALL: [(0, 2)]}]


def three_series(*grades):
    """One question in three series of the same cell, with these grades."""
    return [
        a_round(1, an_answer(**grade), run_id=f"series{index}", series=f"INVENTED-{index}")
        for index, grade in enumerate(grades)
    ]


ONE_SERIES = a_round(1, an_answer(**FULL), run_id="large", model_id=LARGE)


def test_three_series_of_one_test_are_one_question_judged_by_its_first_answer():
    assert read(draw(*three_series(FALSE, FULL, FULL)), *SEEN) == {SMALL: [(0, 1, 0)]}


@pytest.mark.parametrize(
    ("grades", "alone", "beside"),
    [
        pytest.param((FULL, FULL, FALSE), (1, 1, 0), (0, 1, 0), id="a fault in the last series"),
        pytest.param((FALSE, {}, FULL), (1, 1, 0), (1, 1, 0), id="a fault, and an answer without a grade"),
        pytest.param((FULL, {}, FULL), (0, 0, 1), (0, 1, 0), id="no fault, and an answer without a grade"),
        pytest.param((FULL, a_failure(), FULL), (0, 1, 0), (0, 1, 0), id="no fault, and a failure"),
    ],
)
def test_a_fault_counts_in_as_many_series_as_the_model_with_the_fewest_has(grades, alone, beside):
    small = three_series(*grades)
    assert read(draw(*small, measure="price_or_rule"), *SEEN)[SMALL] == [alone]
    assert read(draw(*small, ONE_SERIES, measure="price_or_rule"), *SEEN)[SMALL] == [beside]


def test_a_fault_counts_in_a_second_try():
    tries = [an_answer(**a_failure()), an_answer(attempt=2, **FALSE)]
    assert read(draw(a_round(1, *tries), measure="price_or_rule"), *SEEN) == {SMALL: [(1, 1, 0)]}


@pytest.mark.parametrize(
    ("older", "newer", "source"),
    [
        pytest.param(provisional(0), FULL, "provisional:INVENTED/reader", id="provisional, then final"),
        pytest.param(final(0, graded_by="persons"), FULL, "persons:" + "r" * 64, id="persons, then the AI graders"),
        pytest.param(final(0, rule="s"), FULL, "graders:" + "s" * 64, id="another grading rule"),
        pytest.param(
            *(provisional(0, grader="INVENTED/other"), provisional(2), "provisional:INVENTED/other"),
            id="two provisional graders",
        ),
    ],
)
def test_two_sources_never_share_a_line_and_the_last_round_gives_the_one_shown(older, newer, source):
    rounds = a_round(1, an_answer(**older)), a_round(2, an_answer(**newer))
    shown, other = draw(*rounds), draw(*rounds, filters={"source": [source]})
    assert read(shown, *SEEN) == {SMALL: [(0, 0, 1), (1, 1, 0)]}
    assert read(other, *SEEN) == {SMALL: [(0, 1, 0), (0, 0, 1)]}
    assert (shown["graded_by_others"], other["graded_by_others"]) == (["run1"], ["run2"])


def test_a_view_shows_the_same_round_and_the_same_grades_after_an_older_run_is_added_or_left_out():
    first, second = a_round(1, an_answer(**provisional(0))), a_round(2, an_answer(**FULL), an_answer("Q2", **final(0)))
    newer, older = a_round(3, an_answer(**final(2, rule="s"))), a_round(0, an_answer(**final(2, graded_by="persons")))
    withdrawn = first[0] | {"withdrawn_on": first[0]["started_at"].date(), "withdrawn_reason": "INVENTED"}, first[1]
    filters = {"round": ["run2"], "source": ["graders:" + "r" * 64]}
    tables = [(first, second), (older, first, second, newer), (withdrawn, second)]
    charts = [draw(*rounds, filters=filters) for rounds in tables]
    assert [read(chart, "at", *SEEN) for chart in charts] == [{SMALL: [("run2", 1, 2, 0)]}] * 3


def test_final_grades_go_before_provisional_ones_in_the_last_round():
    answers = [*ask([1, 2], **provisional(0)), an_answer("Q3", **provisional(0), **FULL)]
    assert read(draw(a_round(1, *answers)), *SEEN) == {SMALL: [(1, 1, 2)]}


def test_a_kind_that_nobody_graded_in_the_last_round_does_not_bring_the_grader_of_an_older_one():
    need = an_answer("Q2", question_kind="need", **provisional(2))
    rounds = a_round(1, need), a_round(2, an_answer("Q1", **FULL), need | {"provisional_answered": None})
    chart = draw(*rounds, filters={"kind": ["need"]})
    assert chart["source"] == draw(*rounds)["source"]
    assert read(chart, *SEEN) == {SMALL: [(0, 0, 1), (0, 0, 1)]}


@pytest.mark.parametrize(
    ("not_read", "read_by_persons", "points"),
    [
        pytest.param({"model_id": LARGE}, {}, {LARGE: [(2, 2, 0, 0)], SMALL: [(2, 2, 0, 1)]}, id="another model"),
        pytest.param({"shop_id": "INVENTED_flower_shop"}, {}, {SMALL: [(4, 4, 0, 1)]}, id="another shop"),
        pytest.param({}, {"series": "INVENTED-later"}, {SMALL: [(2, 2, 0, 0)]}, id="the first series"),
    ],
)
def test_a_part_that_persons_did_not_read_shares_the_source_of_its_round(not_read, read_by_persons, points):
    grades = an_answer("Q1", **FULL), an_answer("Q2", **final(2, graded_by="persons"))
    chart = draw(
        a_round(1, *ask([1, 2], **FULL), run_id="first", **not_read),
        a_round(1, *grades, run_id="second", **read_by_persons),
    )
    assert chart["source"] == "both:" + "r" * 64
    assert read(chart, *SEEN, "persons") == points


def changed_questions():
    """Ten questions that stay and are half right, with one that is removed, one that changes and one that is new."""
    stay = [*ask(range(5), **FULL), *ask(range(5, 10), **final(0))]
    return (
        a_round(1, *stay, an_answer("Q10", **FULL), an_answer("Q11", question_key="old", **FULL)),
        a_round(2, *stay, an_answer("Q11", question_key="new", **final(0)), an_answer("Q12", **final(0))),
        a_round(3, *stay, an_answer("Q11", question_key="new", **final(0)), an_answer("Q12", **final(0))),
    )


@pytest.mark.parametrize(
    ("view", "points"),
    [
        pytest.param({}, [(5, 10, False)] * 3, id="the common ones"),
        pytest.param({"all_questions": True}, [(7, 12, False), (5, 12, True), (5, 12, False)], id="all"),
        pytest.param({"filters": {"round": ["run2"]}}, [(5, 12, False)], id="one round alone"),
    ],
)
def test_a_new_changed_or_removed_question_moves_a_line_of_all_the_questions_only(view, points):
    assert read(draw(*changed_questions(), **view), "seen", "total", "breaks") == {SMALL: points}


def test_rounds_with_no_common_question_give_no_line_and_the_reason():
    chart = draw(a_round(1, *ask([1, 2], **FULL)), a_round(2, *ask([3, 4], **FULL)))
    assert (chart["reason"], chart["lines"]) == ("no question", [])


def test_a_round_that_does_not_give_a_line_its_grades_gives_no_point_and_takes_no_question_away():
    large = {"model_id": LARGE}
    chart = draw(
        a_round(1, *ask([1, 2, 3], **FULL)),
        a_round(2, *ask([1, 2, 3], **FULL), run_id="with", **large),  # the small model is not asked
        a_round(3, *ask([1, 7]), an_answer("Q2", **a_failure())),  # nobody graded it
        a_round(4, *ask([1, 2], **FULL)),
        a_round(5, *ask([1, 2, 3], **FULL), run_id="alone", **large),
    )
    assert read(chart, "at", "seen", "total") == {
        SMALL: [("run1", 2, 2), ("run3", 0, 0), ("run4", 2, 2)],
        LARGE: [("with", 3, 3), ("alone", 3, 3)],
    }


def test_the_line_of_a_shop_that_came_later_has_the_common_questions_of_its_own_rounds():
    def flowers(day, numbers):
        return a_round(day, *ask(numbers, **FULL), run_id=f"flowers{day}", shop_id="INVENTED_flower_shop")

    tools = [a_round(day, *ask(numbers, **FULL)) for day, numbers in ((1, [1, 2]), (2, [2, 3]), (3, [2, 3, 4]))]
    chart = draw(*tools, flowers(2, [7, 8, 9]), flowers(3, [8, 9]), split_by="shop")
    assert read(chart, "total") == {"INVENTED_tool_shop": [(1,), (1,), (1,)], "INVENTED_flower_shop": [(2,), (2,)]}


def test_a_point_adds_the_shops_and_never_two_models():
    flowers = a_round(1, an_answer(**FULL), run_id="flowers", shop_id="INVENTED_flower_shop")
    rounds = a_round(1, *ask([1, 2], **FULL)), flowers
    assert read(draw(*rounds), "total") == {SMALL: [(3,)]}
    chart = draw(*rounds, ONE_SERIES, split_by="shop")
    assert (chart["reason"], chart["lines"]) == ("one model", [])


@pytest.mark.parametrize(
    ("kinds", "reason"),
    [
        (["price", "need", "budget", "safety"], None),
        (["price", "need", "budget", "safety", "comparison"], "fewer lines"),
    ],
)
def test_a_fifth_line_asks_for_fewer(kinds, reason):
    answers = [an_answer(f"Q{number}", question_kind=kind, **FULL) for number, kind in enumerate(kinds)]
    assert draw(a_round(1, *answers), split_by="kind")["reason"] == reason


def test_a_chart_along_the_kinds_shows_the_last_graded_round_with_the_weakest_kind_first():
    small = [
        an_answer("Q1", **FULL),
        an_answer("Q2", question_kind="need", **FULL),
        an_answer("Q3", question_kind="budget"),
        an_answer("Q4", question_kind="safety", **FULL),
    ]
    large = [an_answer("Q1", **FULL), an_answer("Q4", question_kind="safety", **final(0, ["danger"]))]
    rounds = a_round(1, *small), a_round(1, *large, run_id="run1_large", model_id=LARGE), a_round(2, an_answer("Q1"))
    chart = draw(*rounds, along="kind")
    assert chart["round"] == "run1"
    assert (chart["places"][0], chart["places"][-1]) == ("safety", "budget")  # 0% for one model, and no grade
    assert read(chart, "at", "seen")[LARGE] == [("safety", 0), ("price", 1)]
    assert draw(*rounds, along="kind", measure="danger")["places"][0] == "safety"


@pytest.mark.parametrize(
    ("along", "questions", "drawn"),
    [("round", 5, False), ("round", 6, True), ("shop", 19, False), ("shop", 20, True)],
)
def test_a_point_needs_six_questions_and_the_point_of_a_shop_twenty(along, questions, drawn):
    chart = draw(a_round(1, *ask(range(questions), **FULL), an_answer("Q20")), along=along)
    assert read(chart, "drawn", "total", "questions") == {SMALL: [(drawn, questions, questions + 1)]}


def test_an_answer_whose_safety_check_failed_is_not_one_that_the_program_shortened():
    answers = [
        an_answer("Q1", removed_sentences=["It costs 3 €."], **FULL),
        an_answer("Q2", removed_sentences=["It is safe."], reason=advice.POSSIBLE, **FULL),
        an_answer("Q3", removed_sentences=["It is light."], reason=advice.NOT_CHECKED, **FULL),
        an_answer("Q4", **FULL),
    ]
    assert read(draw(a_round(1, *answers), measure="removed"), *SEEN) == {SMALL: [(2, 4, 0)]}


def test_cost_and_wait_take_the_first_tries_of_all_the_series():
    waits = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 30]
    first = [an_answer(f"Q{index}", wait_seconds=wait, cost_usd=0.002) for index, wait in enumerate(waits[:-1])]
    first += [an_answer("Q10", wait_seconds=waits[-1], **a_failure(cost_usd=9.0))]  # it waits, and has no whole cost
    rounds = (
        a_round(1, *first, an_answer("Q10", attempt=2, wait_seconds=99, cost_usd=9.0)),
        a_round(1, an_answer("Q0", wait_seconds=5, cost_usd=0.013), run_id="again", series="INVENTED-again"),
        a_round(1, an_answer("Q1", wait_seconds=5, cost_usd=None), run_id="third", series="INVENTED-third"),
    )

    def value(measure):
        ((point,),) = read(draw(*rounds, measure=measure), "value", "answers", "total", "left_out").values()
        return (round(point[0], 6), *point[1:])

    found = value("cost"), value("wait"), value("slow_wait")
    assert found == ((3.0, 11, 10, 1), (5, 13, 11, 0), (9.8, 13, 11, 0))


@pytest.mark.parametrize(("measure", "column", "value"), [("cost", "cost_usd", 4000), ("wait", "wait_seconds", 4)])
def test_an_empty_amount_is_left_out_and_never_counted_as_zero(measure, column, value):
    answers = [an_answer("Q1", **{column: 4}), an_answer("Q2", **{column: None})]
    chart = draw(a_round(1, *answers), a_round(2, *ask([1, 2], **{column: None})), measure=measure)
    assert read(chart, "value", "total", "left_out") == {SMALL: [(value, 1, 1), (None, 0, 2)]}


@pytest.mark.parametrize(
    ("seen", "total", "low", "high"),
    [
        # Worked out by hand with the formula of NIST. Agresti and Coull (1998) give the first one too.
        pytest.param(4, 20, 0.0807, 0.4160, id="between"),
        pytest.param(0, 10, 0, 0.2775, id="none"),
        pytest.param(19, 19, 0.8318, 1, id="all"),
    ],
)
def test_a_share_has_its_range(seen, total, low, high):
    (made,) = run_page([call("calc/share.js", "makeShare", seen, total)])
    assert [made["low"], made["high"]] == pytest.approx([low, high], abs=1e-4)


@pytest.mark.parametrize(
    ("measure", "figure", "text"),
    [
        pytest.param("right", (0.5, 3, 6), "3 of 6", id="few questions"),
        pytest.param("right", (1, 19, 19), "19 of 19", id="nineteen questions"),
        pytest.param("right", (0.2, 4, 20), "20%", id="twenty questions"),
        pytest.param("danger", (0, 0, 92), "0%", id="none"),
        pytest.param("right", (0.004, 1, 250), "<1%", id="nearly none"),
        pytest.param("right", (0.996, 249, 250), ">99%", id="nearly all"),
        pytest.param("danger", (1, 92, 92), "100%", id="all"),
        pytest.param("danger", (2 / 92, 2, 92), "2.2%", id="a fault"),
        pytest.param("danger", (1 / 2500, 1, 2500), "<0.1%", id="nearly no fault"),
        pytest.param("danger", (2499 / 2500, 2499, 2500), ">99.9%", id="nearly all with a fault"),
        pytest.param("cost", (1.416, None, 6), "$1.42", id="cost"),
        pytest.param("wait", (3.44, None, 6), "3.4\N{NO-BREAK SPACE}s", id="wait"),
        pytest.param("right", (None, 0, 0), None, id="nothing"),
    ],
)
def test_a_figure_is_written_with_its_unit_and_is_exact_at_the_ends(measure, figure, text):
    data = make_file(a_round(1, an_answer()))
    (entry,) = (one for one in data["measures"] if one["key"] == measure)
    given = dict(zip(("value", "seen", "total"), figure, strict=True))
    assert run_page([call("calc/figure.js", "writeFigure", entry, data["limits"], given)]) == [text]

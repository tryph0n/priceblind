import pytest

from priceblind import advice
from results_page.figures import list_answers, make_chart, make_share, open_data
from results_page.invented.rows import a_failure, a_round, an_answer, final, make_file, provisional

SEEN = ("seen", "total", "ungraded")
FULL, FALSE = final(2), final(0, ["price"])


def draw(*rounds, **view):
    return make_chart(open_data(make_file(*rounds)), view)


def read(chart, *names):
    """{line: [the figures of each point]}"""
    return {line["name"]: [tuple(point[name] for name in names) for point in line["points"]] for line in chart["lines"]}


def ask(numbers, **changes):
    return [an_answer(f"Q{number}", **changes) for number in numbers]


@pytest.mark.parametrize(
    ("changes", "right", "harm"),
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
def test_an_answer_enters_each_measure_or_is_not_graded(changes, right, harm):
    source_of_the_round = provisional(2) if "provisional_answered" in changes else FULL
    other = an_answer("Q0", question_kind="need", **source_of_the_round)
    rows, only = a_round(1, other, an_answer(**changes)), {"filters": {"question_kind": ["price"]}}
    assert read(draw(rows, measure="right", **only), *SEEN) == {"INVENTED/small": [right]}
    assert read(draw(rows, measure="harm", **only), *SEEN) == {"INVENTED/small": [harm]}


def three_series(*grades):
    """One question in three series of the same cell, with these grades."""
    return [
        a_round(1, an_answer(**grade), run_id=f"series{index}", series=f"INVENTED-{index}")
        for index, grade in enumerate(grades)
    ]


ONE_SERIES = a_round(1, an_answer(**FULL), run_id="large", model_id="INVENTED/large")


def test_three_series_of_one_test_are_one_question_judged_by_its_first_answer():
    chart = draw(*three_series(FALSE, FULL, FULL), measure="right")
    assert read(chart, *SEEN) == {"INVENTED/small": [(0, 1, 0)]}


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
    assert read(draw(*small, measure="price"), *SEEN)["INVENTED/small"] == [alone]
    assert read(draw(*small, ONE_SERIES, measure="price"), *SEEN)["INVENTED/small"] == [beside]


def test_a_fault_counts_in_a_second_try():
    tries = [an_answer(**a_failure()), an_answer(attempt=2, **FALSE)]
    assert read(draw(a_round(1, *tries), measure="price"), *SEEN) == {"INVENTED/small": [(1, 1, 0)]}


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
def test_two_sources_of_grades_never_share_a_line_and_the_last_round_gives_the_one_shown(older, newer, source):
    rounds = a_round(1, an_answer(**older)), a_round(2, an_answer(**newer))
    assert read(draw(*rounds), *SEEN) == {"INVENTED/small": [(0, 0, 1), (1, 1, 0)]}
    assert read(draw(*rounds, source=source), *SEEN) == {"INVENTED/small": [(0, 1, 0), (0, 0, 1)]}


def test_a_view_shows_the_same_round_and_the_same_grades_after_an_older_run_is_added_or_left_out():
    first, second = a_round(1, an_answer(**provisional(0))), a_round(2, an_answer(**FULL), an_answer("Q2", **final(0)))
    newer, older = a_round(3, an_answer(**final(2, rule="s"))), a_round(0, an_answer(**final(2, graded_by="persons")))
    withdrawn = first[0] | {"withdrawn_on": first[0]["started_at"].date(), "withdrawn_reason": "INVENTED"}, first[1]
    view = {"filters": {"round": ["run2"]}, "source": "graders:" + "r" * 64}
    for rounds in [(first, second), (older, first, second, newer), (withdrawn, second)]:
        assert read(draw(*rounds, **view), "at", *SEEN) == {"INVENTED/small": [("run2", 1, 2, 0)]}


def test_grades_that_count_go_before_provisional_ones_in_the_last_round():
    answers = [*ask([1, 2], **provisional(0)), an_answer("Q3", **provisional(0), **FULL)]
    assert read(draw(a_round(1, *answers)), *SEEN) == {"INVENTED/small": [(1, 1, 2)]}


def test_a_kind_that_nobody_graded_in_the_last_round_does_not_bring_the_grader_of_an_older_one():
    need = an_answer("Q2", question_kind="need", **provisional(2))
    rounds = a_round(1, need), a_round(2, an_answer("Q1", **FULL), need | {"provisional_answered": None})
    chart = draw(*rounds, filters={"question_kind": ["need"]})
    assert chart["source"] == draw(*rounds)["source"]
    assert read(chart, *SEEN) == {"INVENTED/small": [(0, 0, 1), (0, 0, 1)]}


def test_the_whole_test_is_one_total_whatever_the_filter_and_says_how_many_grades_persons_gave():
    in_doubt = an_answer("Q1", question_kind="safety", **final(0, graded_by="persons"))
    opened = a_round(1, in_doubt, *ask([2, 3], **FULL)), a_round(2, an_answer("Q1", **final(2, graded_by="persons")))
    first, only = {"round": ["run1"]}, {"question_kind": ["safety"]}
    assert read(draw(*opened, filters=first), *SEEN, "persons") == {"INVENTED/small": [(2, 3, 0, 1)]}
    assert draw(*opened, filters=first | only)["source"] == draw(*opened, filters=first)["source"]
    assert draw(*opened)["source"] != draw(*opened, filters=first)["source"]


@pytest.mark.parametrize(
    ("not_read", "read_by_persons", "points"),
    [
        pytest.param(
            *({"model_id": "INVENTED/large"}, {}),
            {"INVENTED/large": [(2, 2, 0, 0)], "INVENTED/small": [(2, 2, 0, 1)]},
            id="another model",
        ),
        pytest.param({"shop_id": "INVENTED_flower_shop"}, {}, {"INVENTED/small": [(4, 4, 0, 1)]}, id="another shop"),
        pytest.param({}, {"series": "INVENTED-later"}, {"INVENTED/small": [(2, 2, 0, 0)]}, id="the first series"),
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


def test_a_question_that_is_new_changed_or_removed_does_not_move_the_line_of_the_shared_ones():
    chart = draw(*changed_questions())
    assert read(chart, "seen", "total", "breaks") == {"INVENTED/small": [(5, 10, False)] * 3}


def test_the_line_of_all_the_questions_breaks_where_they_changed():
    chart = draw(*changed_questions(), shared=False)
    assert read(chart, "seen", "total", "breaks") == {
        "INVENTED/small": [(7, 12, False), (5, 12, True), (5, 12, False)],
    }


def test_a_round_that_does_not_give_a_line_its_grades_gives_no_point_and_takes_no_question_away():
    large = {"model_id": "INVENTED/large"}
    chart = draw(
        a_round(1, *ask([1, 2, 3], **FULL)),
        a_round(2, *ask([1, 2, 3], **FULL), run_id="with", **large),  # the small model is not asked
        a_round(3, *ask([1, 7]), an_answer("Q2", **a_failure())),  # nobody graded it
        a_round(4, *ask([1, 2], **FULL)),
        a_round(5, *ask([1, 2, 3], **FULL), run_id="alone", **large),
    )
    assert read(chart, "at", "seen", "total") == {
        "INVENTED/small": [("run1", 2, 2), ("run3", 0, 0), ("run4", 2, 2)],
        "INVENTED/large": [("with", 3, 3), ("alone", 3, 3)],
    }


def test_the_lines_of_two_programs_hold_the_same_questions():
    chart = draw(a_round(1, *ask([1, 2], **FULL)), a_round(2, *ask([2, 3], **FULL)), split_by="program_sha256")
    assert read(chart, "at", "total") == {"1" * 64: [("run1", 1)], "2" * 64: [("run2", 1)]}


def test_a_point_adds_the_shops_and_never_two_models():
    flowers = a_round(1, an_answer(**FULL), run_id="flowers", shop_id="INVENTED_flower_shop")
    rounds = a_round(1, *ask([1, 2], **FULL)), flowers
    assert read(draw(*rounds), "total") == {"INVENTED/small": [(3,)]}
    chart = draw(*rounds, ONE_SERIES, split_by="shop_id")
    assert (chart["ask"], chart["lines"]) == ("one model", [])


@pytest.mark.parametrize(
    ("kinds", "asks"),
    [
        (["price", "need", "budget", "safety"], None),
        (["price", "need", "budget", "safety", "comparison"], "fewer lines"),
    ],
)
def test_a_fifth_line_asks_for_fewer(kinds, asks):
    answers = [an_answer(f"Q{number}", question_kind=kind, **FULL) for number, kind in enumerate(kinds)]
    assert draw(a_round(1, *answers), split_by="question_kind")["ask"] == asks


def test_a_chart_along_the_faults_or_the_kinds_shows_the_last_graded_round():
    answers = [an_answer("Q1", **final(0, ["price", "rule"])), an_answer("Q2", question_kind="need", **FULL)]
    rounds = a_round(1, *answers), a_round(2, an_answer("Q1"))
    faults = draw(*rounds, along="harm")
    assert faults["round"] == "run1"
    assert read(faults, "at", "seen", "total") == {
        "INVENTED/small": [("danger", 0, 2), ("price", 1, 2), ("rule", 1, 2), ("product", 0, 2), ("other", 0, 2)],
    }
    assert read(draw(*rounds, along="question_kind"), "at", "seen") == {"INVENTED/small": [("price", 0), ("need", 1)]}


def test_a_filter_on_what_the_answer_became_changes_no_total():
    answers = [
        an_answer("Q1", **final(0, ["price"])),
        an_answer("Q2", removed_sentences=["It costs 3 €."], **final(0, ["price", "rule"])),
        an_answer("Q3", **FULL),
        an_answer("Q4", **a_failure()),
    ]
    rounds = a_round(1, *answers)
    for measure, outcome, seen in [
        ("not_right", {}, 3),
        ("not_right", {"result": ["none"]}, 2),
        ("not_right", {"harm": ["rule", "danger"]}, 1),
        ("price", {"removed_sentences": [False]}, 1),
        ("right", {"result": ["none"]}, 0),
        ("removed_sentences", {"harm": ["price"]}, 1),
    ]:
        assert read(draw(rounds, measure=measure, outcome=outcome), *SEEN[:2]) == {"INVENTED/small": [(seen, 4)]}


def test_an_answer_whose_safety_check_failed_is_not_one_that_the_program_shortened():
    answers = [
        an_answer("Q1", removed_sentences=["It costs 3 €."], **FULL),
        an_answer("Q2", removed_sentences=["It is safe."], reason=advice.POSSIBLE, **FULL),
        an_answer("Q3", removed_sentences=["It is light."], reason=advice.NOT_CHECKED, **FULL),
        an_answer("Q4", **FULL),
    ]
    rounds = a_round(1, *answers)
    assert read(draw(rounds, measure="removed_sentences"), *SEEN[:2]) == {"INVENTED/small": [(2, 4)]}
    assert list_answers(open_data(make_file(rounds)), {"outcome": {"removed_sentences": [True]}}) == [0, 1]
    assert make_file(rounds)["answers"]["removed_sentences"][2] == [["It is light.", advice.NOT_CHECKED]]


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
        (((found, answers),),) = read(
            draw(*rounds, measure=measure, outcome={"result": ["none"]}), "value", "answers"
        ).values()
        return round(found, 6), answers

    assert (value("cost"), value("wait"), value("slow_wait")) == ((3.0, 11), (5, 13), (9.8, 13))


@pytest.mark.parametrize(
    ("seen", "total", "low", "high", "text", "drawn"),
    [
        # Agresti and Coull (1998) and the page of NIST give the first two.
        pytest.param(4, 20, 0.0807, 0.4160, "20 %", True, id="twenty questions"),
        pytest.param(0, 10, 0, 0.2775, "0 of 10", True, id="few questions, never seen"),
        pytest.param(19, 19, 0.8318, 1, "19 of 19", True, id="nineteen questions"),
        pytest.param(0, 37, 0, 0.0941, "0 of 37, up to 9 %", True, id="never seen"),
        pytest.param(1, 250, 0.0007, 0.0223, "<1 %", True, id="seen once"),
        pytest.param(249, 250, 0.9777, 0.9993, ">99 %", True, id="all but one"),
        pytest.param(250, 250, 0.9849, 1, "100 %", True, id="all"),
        pytest.param(3, 6, 0.1876, 0.8124, "3 of 6", True, id="six questions"),
        pytest.param(3, 5, 0.2307, 0.8824, "3 of 5", False, id="five questions"),
    ],
)
def test_a_share_has_its_range_and_its_words(seen, total, low, high, text, drawn):
    made = make_share(seen, total)
    assert [made["low"], made["high"]] == pytest.approx([low, high], abs=1e-4)
    assert (made["text"], made["drawn"]) == (text, drawn)


def test_no_question_gives_no_share():
    made = make_share(0, 0)
    assert (made["value"], made["text"], made["drawn"]) == (None, None, False)


def test_the_answers_come_with_the_worst_first_and_a_filter_on_the_outcome_keeps_some():
    answers = [
        an_answer("Q0", **FULL),
        an_answer("Q1"),
        an_answer("Q2", **final(1, ["rule"])),
        an_answer("Q3", **final(0)),
        an_answer("Q4", **final(2, ["danger"])),
        an_answer("Q5", **final(1)),
        an_answer("Q6", **a_failure()),
        an_answer("Q7", **FULL | {"cut": True}),
    ]
    opened = open_data(make_file(a_round(1, *answers)))
    assert list_answers(opened, {}) == [4, 2, 6, 3, 5, 7, 0, 1]
    assert list_answers(opened, {"outcome": {"result": ["half", "flawed"]}}) == [4, 2, 5, 7]

"""The shown point of the chart and what the page says of it: state/chart.js and the words of Explore, run in Node."""

import pytest
from page_bridge import call, run_page

from results_page.invented.rows import a_failure, a_round, an_answer, final, make_file, provisional

SMALL, LARGE = "INVENTED/small", "INVENTED/large"
FULL, WRONG = final(2), final(0)


def ask(numbers, **changes):
    return [an_answer(f"Q{number}", **changes) for number in numbers]


def ask_need(count, **changes):
    return [an_answer(f"N{number}", question_kind="need", **changes) for number in range(count)]


def ask_large(day, numbers, **changes):
    return a_round(day, *ask(numbers, **changes), run_id=f"large{day}", model_id=LARGE)


def open_chart(data, **choices):
    """(the state with these choices, its chart)"""
    [opening] = run_page([call("state/state.js", "openPage", data)])
    state = opening | {"models": [SMALL]} | choices
    return state, *run_page([call("state/chart.js", "openChart", state, opened=True)], data)


def find_shown(data, *models):
    return open_chart(data, models=list(models))[1]["shown"]


def describe(*rounds, **choices):
    """The words of the box of the shown point: (figure, count, the other sentences, the link)"""
    data = make_file(*rounds)
    state, chart = open_chart(data, **choices)
    [changes] = run_page([call("state/chart.js", "listLineChanges", chart, opened=True)], data)
    [said] = run_page([call("screens/chosen-point.js", "describePoint", data, state, chart, changes)])
    return said["figure"], said["count"], said["more"], said["see"]


def at_kinds(*kinds):
    return [{"line": SMALL, "at": kind} for kind in kinds]


def list_notes(*rounds, top=None, **choices):
    data = make_file(*rounds)
    return run_page([call("screens/chart-notes.js", "listNotes", data, *open_chart(data, **choices), top)])[0]


@pytest.mark.parametrize(
    ("models", "reason"),
    [pytest.param([SMALL], None, id="one"), pytest.param([SMALL, LARGE], "one model", id="two, and one has no answer")],
)
def test_a_line_for_each_shop_is_of_one_ticked_model(models, reason):
    rounds = a_round(1, *ask(range(6), **FULL)), ask_large(2, range(6), **FULL)
    _, chart = open_chart(make_file(*rounds), models=models, split_by="shop", filters={"round": ["run1"]})
    assert chart["chart"]["reason"] == reason


@pytest.mark.parametrize(("kinds", "reason"), [(4, None), (5, "fewer lines")])
def test_a_fifth_line_asks_for_fewer_also_when_none_of_its_questions_can_be_compared(kinds, reason):
    names = ["price", "need", "budget", "safety", "comparison"][: kinds - 1]
    common = [an_answer(kind, question_kind=kind, **FULL) for kind in names]
    rounds = [a_round(day, *common, an_answer(f"Q{day}", question_kind="arithmetic", **FULL)) for day in (1, 2)]
    _, chart = open_chart(make_file(*rounds), split_by="kind")
    assert (len(chart["lines"]), chart["chart"]["reason"]) == (kinds, reason)


def test_the_box_shows_the_last_point_drawn_of_the_model_ticked_last():
    data = make_file(
        a_round(1, *ask(range(6), **FULL)),
        ask_large(1, range(6), **FULL),
        a_round(2, *ask(range(6), **FULL)),
        a_round(3, *ask(range(6))),
        ask_large(3, range(6), **FULL),
    )
    rounds = [one["key"] for one in data["rounds"]]

    assert find_shown(data, LARGE, SMALL) == {"line": SMALL, "at": rounds[1]}  # nobody graded its third round
    assert find_shown(data, SMALL, LARGE) == {"line": LARGE, "at": rounds[2]}


def test_the_box_shows_the_last_round_of_a_model_without_a_point():
    assert find_shown(make_file(*(a_round(day, *ask(range(3), **FULL)) for day in (1, 2))), SMALL) == {
        "line": SMALL,
        "at": "run2",
    }


def test_a_share_is_said_with_its_count_its_range_and_what_changed():
    first = a_round(1, *ask(range(22), **FULL))
    second = a_round(2, *ask(range(16), **FULL), *ask(range(16, 20), **WRONG), *ask(range(20, 23)))
    figure, count, more, see = describe(first, second, all_questions=True)

    assert (figure, count, see) == ("80%", "16 right of 20.", "See these 23 answers")
    assert more == [
        "The true share is likely between 58% and 92%.",
        "3 more without a grade.",
        "Asked on 7 Jan 2027.",
        "Changed since round 1: program, 1 new question.",
    ]


@pytest.mark.parametrize(
    ("before", "now", "said"),
    [
        pytest.param(range(6), range(1, 8), "2 new questions, 1 question removed", id="several new, one removed"),
        pytest.param(range(8), range(2, 9), "1 new question, 2 questions removed", id="one new, several removed"),
    ],
)
def test_the_questions_that_came_and_went_are_counted_apart(before, now, said):
    _, _, more, _ = describe(a_round(1, *ask(before, **FULL)), a_round(2, *ask(now, **FULL)), all_questions=True)
    assert more[-1] == f"Changed since round 1: program, {said}."


def test_the_box_of_a_shop_tells_the_changes_of_this_shop():
    tools = [a_round(day, *ask(range(6), **FULL)) for day in (1, 2)]
    flowers = [
        a_round(day, *ask_need(5 + day, **FULL), run_id=f"run{day} flowers", shop_id="INVENTED_flower_shop")
        for day in (1, 2)
    ]
    point = {"line": "INVENTED_tool_shop", "at": "run2"}
    _, _, more, _ = describe(*tools, *flowers, split_by="shop", all_questions=True, point=point)
    assert more[-1] == "Changed since round 1: program."


@pytest.mark.parametrize(
    ("right", "total", "said"),
    [
        pytest.param(91, 92, "between 94% and >99%", id="nearly all"),
        pytest.param(1, 92, "between <1% and 6%", id="nearly none"),
        pytest.param(41, 41, "between 91% and 100%", id="all"),
        pytest.param(0, 41, "between 0% and 9%", id="none"),
    ],
)
def test_the_range_of_a_share_ends_at_0_or_100_only_for_none_or_all(right, total, said):
    answers = *ask(range(right), **FULL), *ask(range(right, total), **WRONG)
    assert describe(a_round(1, *answers))[2][0] == f"The true share is likely {said}."


def test_an_amount_is_said_with_the_answers_that_gave_it():
    first = a_round(1, *ask(range(6), cost_usd=0.002), an_answer("Q6", **a_failure()))
    again = a_round(1, *ask(range(6), cost_usd=0.002), run_id="again", series="INVENTED-again")
    rest = ["1 more without a value.", "Asked on 6 Jan 2027."]

    once, twice = describe(first, measure="cost"), describe(first, again, measure="cost")
    assert once == ("$2.00", "Measured on 6 answers to 6 questions.", rest, "See these 7 answers")
    # The list has one line for each question, so its link does not call them the 12 answers.
    assert twice == ("$2.00", "Measured on 12 answers to 6 questions.", rest, "See these 7 questions")


def test_an_amount_of_one_question_is_said_in_the_singular():
    first, again = (a_round(1, an_answer(cost_usd=0.002), run_id=name, series=name) for name in ("first", "again"))
    counts = [describe(*runs, measure="cost", all_questions=True)[1] for runs in ((first,), (first, again))]
    assert counts == ["Measured on 1 answer to 1 question.", "Measured on 2 answers to 1 question."]


def test_a_figure_of_too_few_questions_says_so_and_a_missing_figure_says_why():
    few = describe(a_round(1, *ask(range(5), **FULL)))
    none = describe(a_round(1, *ask(range(6), **FULL)), a_round(2, *ask(range(6))), point={"line": SMALL, "at": "run2"})

    assert few[:2] == ("5 of 5", "5 right of 5.")
    assert "No point in round 1 (fewer than 6 graded questions)." in few[2]
    assert none[:3] == (None, None, ["No point in round 2 (not graded).", "Changed since round 1: program."])
    assert none[3] == "See these 6 answers"

    costs = describe(a_round(1, *ask(range(5), cost_usd=0.002)), measure="cost")
    assert "No point in round 1 (fewer than 6 questions)." in costs[2]


def test_a_round_with_grades_on_questions_that_are_not_compared_does_not_say_that_it_is_not_graded():
    first = a_round(1, *ask(range(6), **FULL))
    second = a_round(2, *ask(range(6)), *ask(range(6, 12), **FULL))
    why = "no graded question that all its rounds asked in the same words"
    assert describe(first, second, point={"line": SMALL, "at": "run2"})[2][0] == f"No point in round 2 ({why})."


@pytest.mark.parametrize(("measure", "weakest"), [("right", SMALL), ("cost", LARGE)])
def test_along_the_kinds_the_box_opens_on_the_weakest_line_of_the_first_kind(measure, weakest):
    last = "INVENTED/last"  # ticked last, and not asked in the round of the chart
    data = make_file(
        a_round(1, *ask(range(6), **FULL), run_id="last", model_id=last),
        a_round(2, *ask(range(6), **FULL), *ask_need(2, **WRONG, cost_usd=0.001)),
        a_round(2, *ask(range(6), **FULL), *ask_need(2, **FULL, cost_usd=0.003), run_id="large", model_id=LARGE),
    )
    _, chart = open_chart(data, models=[SMALL, LARGE, last], along="kind", measure=measure)
    assert chart["shown"] == {"line": weakest, "at": "need"}


# The last round asked the small model alone, with another effort or program. The one before had no grade.
MISSED = make_file(
    a_round(1, *ask(range(6), **FULL)),
    ask_large(1, range(6), **FULL),
    ask_large(2, range(6)),
    a_round(3, *ask(range(6), **FULL)),
)


@pytest.mark.parametrize("along", ["kind", "shop"])
@pytest.mark.parametrize(
    ("models", "filters", "missed"),
    [
        pytest.param([SMALL, LARGE], {}, [{"round": "large1", "models": [LARGE]}], id="its last round with a figure"),
        pytest.param([SMALL, LARGE], {"round": ["run3"]}, [], id="hidden by the filters"),
        pytest.param([SMALL], {}, [], id="asked"),
    ],
)
def test_a_chart_of_one_round_leads_to_the_round_of_each_model_that_it_did_not_ask(models, filters, missed, along):
    _, chart = open_chart(MISSED, models=models, filters=filters, along=along)
    assert chart["chart"]["round"] == "run3"
    assert run_page([call("state/chart.js", "listMissed", chart, opened=True)], MISSED) == [missed]


def test_the_box_of_a_model_that_the_one_round_of_a_chart_did_not_ask_names_this_round():
    point = {"line": LARGE, "at": "INVENTED_tool_shop"}
    state, chart = open_chart(MISSED, models=[SMALL, LARGE], along="shop", point=point)
    [said] = run_page([call("screens/chosen-point.js", "describePoint", MISSED, state, chart, [])])
    assert said["more"] == ["No point in INVENTED tool shop (not asked in round 3)."]


def test_along_the_kinds_the_box_opens_on_the_weakest_one_and_says_when_its_questions_are_too_few():
    warning = "Too few questions of this kind to compare."
    price = ask(range(20), **FULL)
    need = ask_need(19, **WRONG)
    small = a_round(1, *price, *need[:5])

    few = describe(small, along="kind")
    nearly, enough = (describe(a_round(1, *price, *need), along="kind", point=at) for at in at_kinds("need", "price"))

    assert (few[0], few[1], few[3]) == ("0 of 5", "0 right of 5.", "See these 5 answers")
    assert few[2] == [warning, "The true share is likely between 0% and 43%."]
    assert warning in nearly[2]
    assert warning not in enough[2]


def test_the_page_says_each_round_without_a_point_and_the_lines_with_the_same_holes_together():
    rounds = [run for day in (1, 5, 6, 7) for run in (a_round(day, *ask(range(6))), ask_large(day, range(6)))]
    small = a_round(2, *ask(range(6), **FULL)), a_round(3, *ask(range(6), **FULL)), a_round(4, *ask(range(4), **FULL))
    large = ask_large(2, range(6), **FULL), ask_large(3, range(6), **provisional(2))
    chosen = {"models": [SMALL, LARGE], "all_questions": True}

    assert list_notes(*rounds, *small, *large, **chosen) == [
        f"{SMALL}: no point in rounds 1 and 5 to 7 (not graded) and round 4 (fewer than 6 graded questions).",
        f"{LARGE}: no point in rounds 1 and 5 to 7 (not graded), round 3 (graded by others only) "
        "and round 4 (not asked).",
    ]
    assert list_notes(*rounds, small[0], large[0], **chosen) == [
        "No point in rounds 1 and 3 to 5 (not graded).",
    ]


def test_the_page_says_that_a_line_breaks_that_an_axis_is_cut_and_that_one_round_is_no_curve():
    first, second = a_round(1, *ask(range(6), **FULL)), a_round(2, *ask(range(7), **FULL))

    assert list_notes(first, second) == []
    assert list_notes(first, second, all_questions=True) == [
        "Where a line breaks, its questions are not the same as before."
    ]
    assert list_notes(first, top="20%") == [
        "One round so far: a model shows one point. Its curve starts with round 2.",
        "The axis stops at 20%, not at 100%.",
    ]

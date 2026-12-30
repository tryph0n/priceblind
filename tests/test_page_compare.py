"""The comparison of two sides, question by question: site/calc/compare.js, run in Node."""

import json
from itertools import product

import pytest
from page_bridge import call, export, run_page

from benchmarks import advice
from results_page.data import make_data, write_json
from results_page.invented.rows import a_failure, a_round, an_answer, final, make_file, provisional
from results_page.invented.story import FLOWERS, LARGE, SMALL, tell_story

FULL, NONE = final(2), final(0)
DANGER, UNREAD = provisional(0, ["danger"]), provisional(0, None)
OF_LARGE = {"model_id": LARGE, "provider": "INVENTED other provider", "model_options": '{"max_tokens":2000}'}


def side(round_, model=SMALL):
    return {"model": model, "round": round_}


def compare_each(data, chosen):
    """The comparison of each choice: its first side, the other side, and the filters."""
    calls = [
        call("calc/compare.js", "compare", {"first": first, "against": against, "filters": filters}, opened=True)
        for first, against, filters in chosen
    ]
    return run_page(calls, data)


def compare(data, first, against, **filters):
    (found,) = compare_each(data, [(first, against, filters)])
    return found


def set_against(older, newer, others=(), **filters):
    """The answers of the second round of one shop against those of the first round."""
    return compare(make_file(a_round(1, *older), a_round(2, *newer), *others), side("run2"), side("run1"), **filters)


def list_rows(found):
    """[(group, the name before, the name after)]"""
    names = [[row[place] and row[place]["question_id"] for place in ("before", "after")] for row in found["rows"]]
    return [(row["group"], *some) for row, some in zip(found["rows"], names, strict=True)]


def count(found):
    return {group: number for group, number in found["counts"].items() if number}


@pytest.mark.parametrize(
    ("older", "newer", "group"),
    [
        pytest.param(NONE, FULL, "better", id="right now"),
        pytest.param(FULL, final(2, ["price"]), "worse", id="a fault in a full answer"),
        pytest.param(FULL, a_failure(), "worse", id="no answer any more"),
        pytest.param(FULL, FULL, "same", id="right in both"),
        pytest.param(NONE, NONE, "same", id="the same result and no fault"),
        pytest.param(final(1), NONE, "moved", id="another result, right in neither"),
        pytest.param(NONE, final(0, ["rule"]), "moved", id="another group of faults, right in neither"),
        pytest.param(final(0, ["price"]), final(0, ["rule"]), "same", id="another fault of the same group"),
        pytest.param(FULL, {}, "not_compared", id="no grade in one round"),
        pytest.param(provisional(2), provisional(2, None), "not_compared", id="full, with faults that nobody named"),
        pytest.param(DANGER, UNREAD, "not_compared", id="a known fault, then faults that nobody named"),
        pytest.param(UNREAD, DANGER, "not_compared", id="faults that nobody named, then a known one"),
        pytest.param(provisional(0), UNREAD, "not_compared", id="no fault, then faults that nobody named"),
        pytest.param(UNREAD, UNREAD, "not_compared", id="faults that nobody named, on both sides"),
        pytest.param(DANGER, provisional(1, None), "moved", id="another result, with faults that nobody named"),
    ],
)
def test_a_question_asked_on_both_sides_says_what_became_of_it(older, newer, group):
    graded = provisional(0) if "provisional_answered" in older else NONE  # it gives each round the same source
    found = set_against(
        [an_answer("Q0", **graded), an_answer("Q1", **older)], [an_answer("Q0", **graded), an_answer("Q1", **newer)]
    )
    assert (group, "Q1", "Q1") in list_rows(found)
    assert count(found) == ({"same": 2} if group == "same" else {"same": 1, group: 1})


@pytest.mark.parametrize(
    ("times", "has_fault"),
    [
        pytest.param(2, True, id="each side was asked twice"),
        pytest.param(1, False, id="the other side was asked once, so one series counts"),
    ],
)
def test_a_question_right_on_both_sides_with_a_fault_in_another_try_is_the_same_with_a_note(times, has_fault):
    series = [
        a_round(day, an_answer(**grade), run_id=f"run{day}{name}", series=f"INVENTED-{day}{name}")
        for day, some in ((1, [FULL, FULL][:times]), (2, [FULL, final(0, ["danger"])]))
        for name, grade in zip(("", "-again"), some, strict=False)
    ]
    found = compare(make_file(*series), side("run2"), side("run1"))
    assert [(row["group"], row["has_fault_in_another_try"]) for row in found["rows"]] == [("same", has_fault)]


@pytest.mark.parametrize(("answered", "group"), [(0, "not_compared"), (2, "same")], ids=["wrong", "right"])
def test_a_second_series_without_a_grade_hides_a_fault_only_when_the_first_answers_are_not_right(answered, group):
    """The group of faults comes from all the series, and what is right from the first answer only."""
    read = provisional(answered)
    answers = {"run1": read, "run1-again": read, "run2": read, "run2-again": {}}
    series = [a_round(int(name[3]), an_answer(**grade), run_id=name, series=name) for name, grade in answers.items()]
    assert count(compare(make_file(*series), side("run2"), side("run1"))) == {group: 1}


def test_a_new_fault_is_one_that_the_side_before_does_not_have():
    older = {
        "right": provisional(2),
        "one more": provisional(0, ["price"]),
        "another of the group": provisional(0, ["price"]),
        "still there": DANGER,
        "nobody named it": provisional(1, None),
        "one try not read": provisional(0, ["price"]),
        "no grade": {},
    }
    newer = {
        "right": provisional(0, ["price"]),
        "one more": provisional(0, ["price", "danger"]),
        "another of the group": provisional(0, ["rule"]),
        "still there": DANGER,
        "nobody named it": DANGER,
        "one try not read": DANGER,
        "no grade": DANGER,
    }
    found = set_against(
        [*(an_answer(name, **grade) for name, grade in older.items()), an_answer("one try not read", attempt=2)],
        [an_answer(name, **grade) for name, grade in newer.items()],
    )
    flagged = {(row["group"], row["after"]["question_id"]) for row in found["rows"] if row["has_new_fault"]}
    assert flagged == {("worse", "right"), ("moved", "one more"), ("same", "another of the group")}
    assert found["new_faults"] == 3


def test_a_question_with_a_new_fault_comes_first_in_its_group():
    found = set_against(
        [an_answer("Q1", **DANGER), an_answer("Q2", **provisional(1))],
        [an_answer("Q1", **provisional(1, ["danger"])), an_answer("Q2", **provisional(1, ["other"]))],
    )
    assert list_rows(found) == [("moved", "Q2", "Q2"), ("moved", "Q1", "Q1")]


def test_a_filter_on_the_answers_leaves_all_the_questions_in_the_total_and_in_the_two_models():
    asked = [an_answer("Q1", **FULL), an_answer("Q2", **NONE)]
    found = set_against([*asked, an_answer("Q3")], [*asked, an_answer("Q4")], result=["right"])
    assert list_rows(found) == [("same", "Q1", "Q1")]
    assert found["asked"] == 4
    assert [row["after"]["question_id"] for row in found["both"]] == ["Q1", "Q2"]


def test_a_question_that_is_changed_or_asked_on_one_side_is_apart_and_never_tested():
    older = [
        an_answer("Q1", **FULL),
        an_answer("Q2", question_key="the old key", **FULL),
        an_answer("Q3", question="the old words", **FULL),
        an_answer("Q5", **FULL),
    ]
    newer = [
        an_answer("Q1", **NONE),
        an_answer("Q2", question_key="the new key", **NONE),
        an_answer("Q3", question="the new words", **NONE),
        an_answer("Q6", **NONE),
    ]
    found = set_against(older, newer)
    assert list_rows(found) == [
        ("worse", "Q1", "Q1"),
        ("changed", "Q2", "Q2"),
        ("changed", "Q3", "Q3"),
        ("only_after", None, "Q6"),
        ("only_before", "Q5", None),
    ]
    assert found["sign_test"]["p"] == 1


SHOWN = "graders:" + "r" * 64


@pytest.mark.parametrize(
    ("older", "newer", "chosen", "reason"),
    [
        pytest.param(provisional(2), NONE, [], "source", id="provisional and final"),
        pytest.param(final(2, graded_by="persons"), NONE, [], "source", id="persons and the AI graders"),
        pytest.param(provisional(2), provisional(0, grader="INVENTED/other"), [], "source", id="two AI readers"),
        pytest.param(final(2, rule="s"), NONE, [], "rule", id="two rules"),
        pytest.param(FULL, {}, [], "no_grade", id="a round without a grade"),
        pytest.param(FULL, NONE, ["graders:" + "s" * 64], "not_chosen", id="the same source, but not the chosen one"),
    ],
)
def test_grades_that_do_not_go_together_give_the_rows_and_the_reason_with_no_count_and_no_test(
    older, newer, chosen, reason
):
    other = a_round(3, an_answer(**final(2, rule="s")))  # a round that has the source of the last case
    found = set_against([an_answer(**older)], [an_answer(**newer)], [other], source=chosen)
    assert (found["not_counted"], found["counts"], found["sign_test"]) == (reason, None, None)
    assert list_rows(found) == [("not_compared", "Q1", "Q1")]


def test_the_source_that_the_visitor_chose_is_compared():
    """Without a choice, the final grades of the round after go first, and the round before does not have them."""
    older, newer = [an_answer(**provisional(2))], [an_answer(**NONE | provisional(2))]
    found = [set_against(older, newer, source=chosen) for chosen in ([], ["provisional:INVENTED/reader"])]
    assert [one["after"]["source"] for one in found] == [SHOWN, "provisional:INVENTED/reader"]
    assert [one["counts"] and count(one) for one in found] == [None, {"same": 1}]


def test_the_first_answer_of_the_first_series_is_compared():
    again = a_round(2, an_answer(**FULL), run_id="run2-again", series="INVENTED-again")
    tries = [an_answer(**NONE), an_answer(attempt=2, **FULL)]
    assert count(set_against([an_answer(**FULL)], tries, [again])) == {"worse": 1}


@pytest.mark.parametrize("failed_on", ["older", "newer"])
def test_failures_in_a_shop_that_the_compared_source_did_not_grade_are_not_compared(failed_on):
    """The source is that of the cell: a side that has it in one shop says nothing of another shop."""
    names = [f"Q{number}" for number in range(6)]
    full, failed = [an_answer(name, **FULL) for name in names], [an_answer(name, **a_failure()) for name in names]
    flowers = [
        a_round(day, *(failed if name == failed_on else full), run_id=f"run{day}-flowers", shop_id=FLOWERS)
        for day, name in ((1, "older"), (2, "newer"))
    ]
    found = set_against([an_answer(**FULL)], [an_answer(**FULL)], flowers)
    assert count(found) == {"same": 1, "not_compared": 6}
    assert found["sign_test"]["result"] == "cannot tell"


@pytest.mark.parametrize("first", ["run1", "run2"])
def test_a_filter_on_the_answers_reads_the_first_side_and_changes_no_count(first):
    older = [an_answer("Q1", **NONE), an_answer("Q2", **FULL), an_answer("Q3", **NONE)]
    newer = [an_answer("Q1", **FULL), an_answer("Q2", **NONE), an_answer("Q4", **FULL)]
    data = make_file(a_round(1, *older), a_round(2, *newer))
    [against] = {"run1", "run2"} - {first}
    whole = compare(data, side(first), side(against))
    found = compare(data, side(first), side(against), result=["wrong"])
    kept = {"run1": [("better", "Q1", "Q1"), ("only_before", "Q3", None)], "run2": [("worse", "Q2", "Q2")]}
    assert list_rows(found) == kept[first]
    assert (found["counts"], found["sign_test"]) == (whole["counts"], whole["sign_test"])
    assert count(whole) == {"worse": 1, "better": 1, "only_after": 1, "only_before": 1}


def test_a_filter_on_the_questions_changes_the_counts_and_reads_the_first_side():
    """A question can change its kind and stay the same question."""
    older = [an_answer("Q1", question_kind="need", **NONE), an_answer("Q2", **NONE), an_answer("Q3", **NONE)]
    newer = [an_answer("Q1", **FULL), an_answer("Q2", question_kind="need", **FULL), an_answer("Q3", **FULL)]
    assert list_rows(set_against(older, newer, kind=["need"])) == [("better", "Q2", "Q2")]
    assert count(set_against(older, newer, kind=["need"])) == {"better": 1}


def test_the_rows_of_a_group_have_the_worst_answer_of_the_side_after_first():
    older = [an_answer(f"Q{number}", **FULL) for number in range(3)]
    newer = [an_answer("Q0", **final(1)), an_answer("Q1", **a_failure()), an_answer("Q2", **final(2, ["danger"]))]
    assert [after for _, _, after in list_rows(set_against(older, newer))] == ["Q2", "Q1", "Q0"]


TWO_MODELS = [
    a_round(1, an_answer(**FULL)),
    a_round(1, an_answer(**FULL), run_id="run1-large", **OF_LARGE),
    a_round(2, an_answer(**NONE)),
    a_round(2, an_answer(**FULL), run_id="run2-large", **OF_LARGE),
]


@pytest.mark.parametrize(
    ("first", "against", "first_is", "is_one_round", "counts"),
    [
        pytest.param(side("run2"), side("run1"), "after", False, {"worse": 1}, id="against an older round"),
        pytest.param(side("run1"), side("run2"), "before", False, {"worse": 1}, id="against a newer round"),
        pytest.param(side("run2", LARGE), side("run2"), "after", True, {"better": 1}, id="two models of one round"),
        pytest.param(side("run2"), side("run2", LARGE), "after", True, {"worse": 1}, id="the two models, turned"),
        pytest.param(side("run1", LARGE), side("run2"), "before", False, {"worse": 1}, id="two models, two rounds"),
    ],
)
def test_the_older_round_is_before_and_in_one_round_the_side_that_is_read_is_after(
    first, against, first_is, is_one_round, counts
):
    found = compare(make_file(*TWO_MODELS), first, against)
    places = {place: {name: found[place][name] for name in ("model", "round")} for place in ("before", "after")}
    [other] = {"before", "after"} - {first_is}
    assert places == {first_is: first, other: against}
    assert (found["first"], found["is_one_round"], count(found)) == (first_is, is_one_round, counts)


@pytest.mark.parametrize("first", [SMALL, LARGE])
def test_two_models_of_one_round_have_the_same_source_whichever_is_read(first):
    graded = [an_answer(f"Q{number}", **FULL | provisional(2)) for number in range(7)]
    provisional_only = [an_answer(f"Q{number}", **provisional(0)) for number in range(7)]
    data = make_file(a_round(1, *graded), a_round(1, *provisional_only, run_id="run1-large", **OF_LARGE))
    [against] = {SMALL, LARGE} - {first}
    found = compare(data, side("run1", first), side("run1", against))
    by_model = {found[place]["model"]: found[place]["source"] for place in ("before", "after")}
    assert by_model == {SMALL: SHOWN, LARGE: "provisional:INVENTED/reader"}


def test_a_shop_that_a_filter_hides_on_the_first_side_is_left_out_of_both():
    questions = [an_answer(f"Q{number}", **FULL) for number in range(3)]
    few, many = '{"max_tokens":2000}', '{"max_tokens":4000}'
    data = make_file(
        a_round(1, *questions, model_options=few),
        a_round(1, *questions, run_id="run1-flowers", shop_id=FLOWERS, model_options=few),
        a_round(2, *questions, model_options=many),
        a_round(2, *questions, run_id="run2-flowers", shop_id=FLOWERS, model_options=few),
    )
    found = compare(data, side("run2"), side("run1"), options=[many])
    assert count(found) == {"same": 3}
    assert {row["after"]["shop_id"] for row in found["rows"]} == {"INVENTED_tool_shop"}


HALF_ASKED = [
    a_round(1, an_answer(question_kind="need", **FULL)),
    a_round(2, an_answer(**FULL)),
    a_round(2, an_answer(**FULL), run_id="run2-large", **OF_LARGE),
    a_round(2, an_answer(**FULL), run_id="run2-flowers", shop_id=FLOWERS, **OF_LARGE),
]


@pytest.mark.parametrize(
    ("first", "against", "filters", "problem", "about"),
    [
        pytest.param(side(None, None), side("run1"), {}, "one_model", "first", id="no model yet"),
        pytest.param(side("run2"), side("run1", None), {}, "one_model", "against", id="no model on the other side"),
        pytest.param(side(None), side("run1"), {}, "another_round", "first", id="no round yet"),
        pytest.param(side("run2"), None, {}, "another_round", "against", id="no other side"),
        pytest.param(side("run2"), side("run2"), {}, "same_side", "against", id="a side with itself"),
        pytest.param(side("run2"), side("run1", LARGE), {}, "not_asked", "against", id="a model not in the round"),
        pytest.param(side("run1", LARGE), side("run2"), {}, "not_asked", "first", id="the same, on the first side"),
        pytest.param(
            side("run2", LARGE), side("run2"), {"shop": [FLOWERS]}, "not_asked", "against", id="a shop of one side"
        ),
        pytest.param(side("run2"), side("run1"), {"kind": ["need"]}, "not_asked", "first", id="a kind of one side"),
        pytest.param(
            side("run2"), side("run1"), {"provider": [OF_LARGE["provider"]]}, "not_asked", "first", id="all is hidden"
        ),
    ],
)
def test_what_cannot_be_compared_says_why_and_on_which_side(first, against, filters, problem, about):
    assert compare(make_file(*HALF_ASKED), first, against, **filters) == {"problem": problem, "side": about}


def test_a_side_that_the_data_do_not_have_is_an_error():
    with pytest.raises(AssertionError, match='no value of the filter round "run9"'):
        compare(make_file(*TWO_MODELS), side("run2"), side("run9"))


def test_each_question_of_two_sides_is_in_one_group_and_only_one():
    data = json.loads(write_json(make_data(*tell_story(), None, grades=0)))
    asked = {}
    for run, question in zip(data["answers"]["run"], data["answers"]["question_index"], strict=True):
        one = data["runs"][run]
        asked.setdefault((data["rounds"][one["round"]]["key"], one["model_id"]), set()).add(question)
    pairs = [(first, against) for first, against in product(asked, asked) if first != against]
    found = compare_each(data, [(side(*first), side(*against), {}) for first, against in pairs])
    for pair, one in zip(pairs, found, strict=True):
        for place, key in zip(("before", "after"), pair if one["first"] == "before" else reversed(pair), strict=True):
            questions = [row[place]["question_index"] for row in one["rows"] if row[place]]
            assert sorted(questions) == sorted(asked[key]), pair
        if one["counts"]:
            groups = [row["group"] for row in one["rows"]]
            assert one["counts"] == {group: groups.count(group) for group in one["counts"]}, pair
    [known] = run_page([export("calc/compare.js", "GROUPS")])
    assert {row["group"] for one in found for row in one["rows"]} == set(known)


def test_the_sign_test_is_the_one_of_the_benchmarks():
    splits = [*product(range(16), range(16)), (60, 40), (40, 60), (120, 3)]
    found = run_page([call("calc/compare.js", "weigh", *split, advice.LUCK) for split in splits])
    assert [one["p"] for one in found] == pytest.approx([advice.sign_test(*split) for split in splits])


@pytest.mark.parametrize(
    ("better", "worse", "result"),
    [(5, 0, "cannot tell"), (6, 0, "better"), (0, 6, "worse")],
)
def test_a_split_that_chance_can_give_says_that_it_cannot_tell(better, worse, result):
    answers = [(NONE, FULL)] * better + [(FULL, NONE)] * worse
    older, newer = ([an_answer(f"Q{index}", **pair[at]) for index, pair in enumerate(answers)] for at in (0, 1))
    assert set_against(older, newer)["sign_test"]["result"] == result

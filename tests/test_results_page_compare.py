import pytest

from results_page import compare
from results_page.figures import open_data
from results_page.invented.rows import a_failure, a_round, an_answer, final, make_file, provisional

FULL, NONE = final(2), final(0)


def set_against(older, newer, others=(), **view):
    """The comparison of two rounds of one shop, given by their answers, and the rows with the names of questions."""
    data = make_file(a_round(1, *older), a_round(2, *newer), *others)
    opened = open_data(data)
    found = compare.compare(opened, {"against": "run1"} | view)
    names = data["answers"]["question_id"]
    rows = [
        (
            row["change"],
            *(None if row[side] is None else names[row[side]] for side in ("before", "after")),
            row["moved"],
        )
        for row in found["rows"]
    ]
    return found, rows


@pytest.mark.parametrize(
    ("older", "newer", "change", "moved"),
    [
        pytest.param(NONE, FULL, "better", ["answer"], id="right now"),
        pytest.param(FULL, final(2, ["price"]), "worse", ["answer", "harm"], id="a fault in a full answer"),
        pytest.param(FULL, a_failure(), "worse", ["answer"], id="a failure"),
        pytest.param(FULL, FULL, "same", [], id="nothing moved"),
        pytest.param(final(1), NONE, "same", ["answer"], id="another grade, right in neither"),
        pytest.param(NONE, final(0, ["rule"]), "same", ["harm"], id="another fault, right in neither"),
        pytest.param(FULL, {}, "not_compared", [], id="no grade in one round"),
        pytest.param(provisional(2), provisional(2, None), "not_compared", [], id="faults that nobody named"),
        pytest.param(provisional(0), provisional(0, None), "same", [], id="not answered, faults that nobody named"),
    ],
)
def test_a_question_asked_in_both_rounds_says_what_became_of_it(older, newer, change, moved):
    graded = provisional(2) if "provisional_answered" in older else FULL  # it gives each round the same source
    found, rows = set_against(
        [an_answer("Q0", **graded), an_answer("Q1", **older)], [an_answer("Q0", **graded), an_answer("Q1", **newer)]
    )
    assert (change, "Q1", "Q1", moved) in rows
    assert found["counts"][change] == (2 if change == "same" else 1)


def test_a_question_that_is_new_changed_or_removed_is_listed_apart_and_never_tested():
    older = [
        an_answer("Q1", **FULL),
        an_answer("Q2", question_key="the old key", **FULL),
        an_answer("Q3", question="the old words", **FULL),
        an_answer("Q4", question_key="the old key of a question that gets another name", **FULL),
        an_answer("Q5", **FULL),
    ]
    newer = [
        an_answer("Q1", **NONE),
        an_answer("Q2", question_key="the new key", **NONE),
        an_answer("Q3", question="the new words", **NONE),
        an_answer("Q40", question="INVENTED question Q4", **NONE),
        an_answer("Q6", **NONE),
    ]
    found, rows = set_against(older, newer)
    assert rows == [
        ("worse", "Q1", "Q1", ["answer"]),
        ("changed", "Q2", "Q2", []),
        ("changed", "Q3", "Q3", []),
        ("changed", "Q4", "Q40", []),
        ("new", None, "Q6", []),
        ("no_longer_asked", "Q5", None, []),
    ]
    assert found["counts"] == {
        **{"worse": 1, "better": 0, "same": 0, "not_compared": 0},
        **{"changed": 3, "new": 1, "no_longer_asked": 1},
    }
    assert found["sign_test"]["p"] == 1


@pytest.mark.parametrize(
    ("older", "newer", "chosen"),
    [
        pytest.param(provisional(2), NONE, None, id="provisional and final"),
        pytest.param(final(2, graded_by="persons"), NONE, None, id="persons and the AI graders"),
        pytest.param(final(2, rule="s"), NONE, None, id="two rules"),
        pytest.param(FULL, NONE, "graders:" + "s" * 64, id="the chosen source, and another one in both rounds"),
    ],
)
def test_two_sources_of_grades_give_the_rows_without_a_count_or_a_test(older, newer, chosen):
    found, rows = set_against([an_answer(**older)], [an_answer(**newer)], source=chosen)
    assert (found["is_comparable"], found["counts"], found["sign_test"]) == (False, None, None)
    assert None not in found["sources"]
    assert rows == [("not_compared", "Q1", "Q1", [])]


def test_the_first_answer_of_the_first_series_is_compared():
    again = a_round(2, an_answer(**FULL), run_id="run2-again", series="INVENTED-again")
    tries = [an_answer(**NONE), an_answer(attempt=2, **FULL)]
    assert set_against([an_answer(**FULL)], tries, others=[again])[1] == [("worse", "Q1", "Q1", ["answer"])]


def test_a_filter_on_the_outcome_keeps_rows_by_the_newer_answer_and_changes_no_count():
    older = [an_answer("Q1", **NONE), an_answer("Q2", **FULL), an_answer("Q3", **NONE)]
    newer = [an_answer("Q1", **FULL), an_answer("Q2", **NONE)]
    whole, _ = set_against(older, newer)
    found, rows = set_against(older, newer, outcome={"result": ["none"]})
    assert rows == [("worse", "Q2", "Q2", ["answer"])]
    assert (found["counts"], found["sign_test"]) == (whole["counts"], whole["sign_test"])


def test_a_filter_on_the_questions_changes_the_count():
    older = [an_answer("Q1", question_kind="need", **NONE), an_answer("Q2", **NONE)]
    newer = [an_answer("Q1", question_kind="need", **FULL), an_answer("Q2", **FULL)]
    found, _ = set_against(older, newer, filters={"question_kind": ["need"]})
    assert found["counts"]["better"] == 1


@pytest.mark.parametrize("side", ["older", "newer"])
def test_failures_in_a_shop_that_the_compared_source_did_not_grade_are_no_result(side):
    names = [f"Q{number}" for number in range(6)]
    full, failed = [an_answer(name, **FULL) for name in names], [an_answer(name, **a_failure()) for name in names]
    flowers = [
        a_round(day, *(failed if name == side else full), run_id=f"run{day}-flowers", shop_id="INVENTED_flower_shop")
        for day, name in ((1, "older"), (2, "newer"))
    ]
    found, _ = set_against([an_answer(**FULL)], [an_answer(**FULL)], others=flowers)
    assert {change: count for change, count in found["counts"].items() if count} == {"same": 1, "not_compared": 6}
    assert found["sign_test"]["result"] == "cannot tell"


FOUR = [a_round(day, an_answer(**FULL)) for day in (1, 2, 3, 4)]


@pytest.mark.parametrize(
    ("view", "rounds"),
    [
        pytest.param({"against": "run2"}, ["run2", "run4"], id="the last round"),
        pytest.param({"against": "run4"}, ["run3", "run4"], id="against the last round"),
        pytest.param({"against": "run1", "filters": {"round": ["run2"]}}, ["run1", "run2"], id="the chosen round"),
        pytest.param({"against": "run3", "filters": {"round": ["run2"]}}, ["run2", "run3"], id="an older chosen round"),
        pytest.param({"against": "run2", "filters": {"round": ["run2"]}}, None, id="a round against itself"),
        pytest.param({"against": "a run that was withdrawn"}, None, id="a round that is no more"),
        pytest.param({}, None, id="no round to compare with"),
    ],
)
def test_the_view_names_the_two_rounds_and_the_older_one_comes_first(view, rounds):
    found = compare.compare(open_data(make_file(*FOUR)), view)
    assert (found["rounds"], found["ask"]) == (rounds, None if rounds else "another round")


def test_a_kind_of_question_that_the_last_round_does_not_ask_brings_no_older_round():
    rounds = [
        a_round(day, an_answer(question_kind=kind, **FULL)) for day, kind in ((1, "need"), (2, "need"), (3, "price"))
    ]
    view = {"against": "run1", "filters": {"question_kind": ["need"]}}
    assert compare.compare(open_data(make_file(*rounds)), view)["rounds"] == ["run1", "run3"]


SMALL, LARGE = "INVENTED/small", "INVENTED/large"
OF_LARGE = {"model_id": LARGE, "provider": "INVENTED other provider", "model_options": '{"max_tokens":2000}'}
TWO_MODELS = [
    a_round(1, an_answer(**FULL)),
    a_round(1, an_answer(**FULL), run_id="run1-large", **OF_LARGE),
    a_round(2, an_answer(**NONE)),
    a_round(2, an_answer(**FULL), run_id="run2-large", **OF_LARGE),
]


@pytest.mark.parametrize(
    ("against", "filters", "sides", "change"),
    [
        pytest.param(
            ("run2", SMALL), {"model_id": [LARGE]}, [("run2", SMALL), ("run2", LARGE)], "better", id="in one round"
        ),
        pytest.param(
            ("run2", LARGE), {"model_id": [SMALL]}, [("run2", LARGE), ("run2", SMALL)], "worse", id="the other way"
        ),
        pytest.param(
            ("run1", LARGE), {"model_id": [SMALL]}, [("run1", LARGE), ("run2", SMALL)], "worse", id="in two rounds"
        ),
        pytest.param(
            ("run2", LARGE),
            {"model_id": [SMALL], "round": ["run1"]},
            [("run1", SMALL), ("run2", LARGE)],
            "same",
            id="against the newer round",
        ),
        pytest.param(
            ("run2", SMALL),
            {"provider": [OF_LARGE["provider"]], "model_options": [OF_LARGE["model_options"]]},
            [("run2", SMALL), ("run2", LARGE)],
            "better",
            id="a filter that only one of the models passes",
        ),
        pytest.param(
            ("run1", None), {"model_id": [SMALL]}, [("run1", SMALL), ("run2", SMALL)], "worse", id="the same model"
        ),
    ],
)
def test_each_side_of_a_comparison_is_one_model_in_one_round(against, filters, sides, change):
    view = dict(zip(("against", "against_model"), against, strict=True)) | {"filters": filters}
    found = compare.compare(open_data(make_file(*TWO_MODELS)), view)
    assert list(zip(found["rounds"], found["models"], strict=True)) == sides
    assert {name: count for name, count in found["counts"].items() if count} == {change: 1}


@pytest.mark.parametrize(
    ("view", "rounds", "models"),
    [
        pytest.param({"against": "run1"}, ["run1", "run2-large"], [LARGE, LARGE], id="the model of the last round"),
        pytest.param(
            {"against": "run1", "against_model": LARGE, "filters": {"model_id": [SMALL]}},
            ["run1", "run1"],
            [LARGE, SMALL],
            id="the model that the visitor chose",
        ),
    ],
)
def test_a_model_that_was_not_asked_in_the_round_gives_no_question_as_new(view, rounds, models):
    data = make_file(TWO_MODELS[0], TWO_MODELS[3])
    found = compare.compare(open_data(data), view)
    assert (found["ask"], found["rounds"], found["models"]) == ("not asked", rounds, models)
    assert (found["rows"], found["counts"]) == ([], None)


def test_a_shop_that_the_filters_hide_on_one_side_is_left_out_of_both():
    questions = [an_answer(f"Q{number}", **FULL) for number in range(3)]
    in_flowers = {"shop_id": "INVENTED_flower_shop", "model_options": '{"max_tokens":2000}'}
    rounds = [
        a_round(day, *questions, run_id=f"run{day}{name}", **facts)
        for day in (1, 2)
        for name, facts in (("", {}), ("-flowers", in_flowers))
    ]
    data = make_file(*rounds)
    [options] = {run["model_options"] for run in data["runs"]} - {in_flowers["model_options"]}
    found = compare.compare(open_data(data), {"against": "run1", "filters": {"model_options": [options]}})
    assert {name: count for name, count in found["counts"].items() if count} == {"same": 3}


@pytest.mark.parametrize("against", [SMALL, LARGE])
def test_two_models_of_one_round_have_the_same_source_whichever_is_named_first(against):
    graded = [an_answer(f"Q{number}", **FULL | provisional(2)) for number in range(7)]
    provisional_only = [an_answer(f"Q{number}", **provisional(0)) for number in range(7)]
    rounds = a_round(1, *graded), a_round(1, *provisional_only, run_id="run1-large", **OF_LARGE)
    [other] = {SMALL, LARGE} - {against}
    view = {"against": "run1", "against_model": against, "filters": {"model_id": [other]}}
    found = compare.compare(open_data(make_file(*rounds)), view)
    by_model = dict(zip(found["models"], found["sources"], strict=True))
    assert by_model == {SMALL: "graders:" + "r" * 64, LARGE: "provisional:INVENTED/reader"}
    assert (found["is_comparable"], found["sign_test"]) == (False, None)


def test_a_side_is_not_compared_with_itself():
    view = {"against": "run2", "against_model": SMALL, "filters": {"round": ["run2"], "model_id": [SMALL]}}
    assert compare.compare(open_data(make_file(*TWO_MODELS)), view)["ask"] == "another round"


def test_two_models_ask_for_a_choice():
    large = a_round(2, an_answer(**FULL), run_id="run2-large", model_id=LARGE)
    found, rows = set_against([an_answer(**FULL)], [an_answer(**FULL)], others=[large])
    assert (found["ask"], found["rounds"], rows) == ("one model", ["run1", "run2"], [])


@pytest.mark.parametrize(
    ("better", "worse", "p", "result"),
    [
        (5, 0, 0.0625, "cannot tell"),
        (6, 0, 0.03125, "better"),
        (7, 1, 0.0703125, "cannot tell"),
        (8, 1, 0.0390625, "better"),
        (9, 2, 0.0654296875, "cannot tell"),
        (10, 2, 0.03857421875, "better"),
        (0, 6, 0.03125, "worse"),
        (0, 0, 1, "cannot tell"),
        (3, 3, 1, "cannot tell"),
    ],
)
def test_the_exact_test_says_nothing_below_the_smallest_clear_result(better, worse, p, result):
    assert compare.weigh(better, worse) == {"p": pytest.approx(p), "result": result}

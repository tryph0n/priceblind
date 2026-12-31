"""The result marks of the kinds of question: site/calc/kinds.js, run in Node."""

import pytest
from page_bridge import a_view, call, run_page
from test_page_point import open_chart

from results_page.invented.rows import a_failure, a_round, an_answer, final, make_file

SMALL, LARGE = "INVENTED/small", "INVENTED/large"
FULL = final(2)
WEAKEST_FIRST = "The kind with the weakest figure comes first, even when few questions give it."


def list_kinds(*rounds, measure="right", places=("price",)):
    """The cells of one row, the first place."""
    data = make_file(*rounds)
    view = a_view(measure=measure, along="kind")
    [chart] = run_page([call("calc/points.js", "makeChart", view, opened=True)], data)
    shown = {"lines": [SMALL, LARGE], "places": list(places)}
    [rows] = run_page([call("calc/kinds.js", "listKinds", data, view, chart, shown)])
    return rows[0]["cells"]


def test_a_kind_has_a_mark_for_each_question_the_right_ones_first_and_the_ungraded_one_last():
    small = a_round(
        1,
        an_answer("Q1"),
        an_answer("Q2", **a_failure()),
        an_answer("Q3", **final(2, harm=["price"])),
        an_answer("Q4", **final(1)),
        an_answer("Q5", **FULL),
        an_answer("Q6", question_kind="need", **FULL),
    )
    large = a_round(1, an_answer("Q6", question_kind="need", **FULL), run_id="large", model_id=LARGE)

    ours, theirs = list_kinds(small, large)

    assert [(one["result"], one["with_fault"] > 0) for one in ours["resultMarks"]] == [
        ("right", False),
        ("half", False),
        ("failed", False),
        ("flawed", True),
        (None, False),
    ]
    assert ours["point"]["questions"] == 5
    assert theirs["resultMarks"] == []


@pytest.mark.parametrize(
    ("measure", "questions", "marks", "is_long"),
    [("right", 60, 60, False), ("right", 61, 0, True), ("cost", 60, 0, False)],
)
def test_an_amount_and_more_than_sixty_questions_have_no_mark(measure, questions, marks, is_long):
    [ours, _] = list_kinds(a_round(1, *(an_answer(f"Q{one}", **FULL) for one in range(questions))), measure=measure)
    assert (len(ours["resultMarks"]), ours["isLong"]) == (marks, is_long)


@pytest.mark.parametrize(
    ("measure", "said"),
    [
        ("right", f"Round 1. One mark for each question. {WEAKEST_FIRST}"),
        (
            "price_or_rule",
            "Round 1. One mark for each question: it shows the result of the answer, not this measure. "
            f"{WEAKEST_FIRST}",
        ),
    ],
)
def test_the_table_says_when_its_marks_show_another_thing_than_its_figures(measure, said):
    data = make_file(a_round(1, *(an_answer(f"Q{one}", **FULL) for one in range(6))))
    _, chart = open_chart(data, along="kind", measure=measure)
    assert run_page([call("screens/kinds.js", "introduceKinds", data, chart, True)]) == [said]

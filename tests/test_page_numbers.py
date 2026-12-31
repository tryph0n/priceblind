"""The rows of the view "Numbers": site/screens/numbers.js, run in Node."""

import pytest
from page_bridge import call, run_page
from test_page_point import FULL, SMALL, WRONG, ask, ask_need, open_chart

from results_page.invented.rows import a_round, an_answer, final, make_file


def list_numbers(*rounds, **choices):
    """Each row, without its place and its line: [value, why there is no point, range, questions, what changed]"""
    data = make_file(*rounds)
    state, chart = open_chart(data, **choices)
    [changes] = run_page([call("state/chart.js", "listLineChanges", chart, opened=True)], data)
    [rows] = run_page([call("screens/numbers.js", "listNumbers", data, state, chart, changes)])
    return {
        (row["at"], row["line"]): [row[name] for name in ("value", "why", "range", "questions", "changed")]
        for row in rows
    }


def test_each_round_has_the_figure_of_each_model_or_why_the_chart_has_no_point():
    rounds = [
        a_round(1, *ask(range(20), **FULL)),
        a_round(2, *ask(range(16), **FULL), *ask(range(16, 20), **WRONG)),
        a_round(3, *ask(range(20))),
        a_round(4, *ask(range(5), **FULL)),
    ]

    rows = list_numbers(*rounds, all_questions=True)

    assert list(rows) == [(f"run{number}", SMALL) for number in (1, 2, 3, 4)]
    assert list(rows.values()) == [
        ["100%", None, "84% to 100%", 20, None],
        ["80%", None, "58% to 92%", 20, "program"],
        [None, "not graded", None, None, "program"],
        ["5 of 5", "fewer than 6 graded questions", "57% to 100%", 5, "program, 15 questions"],
    ]


@pytest.mark.parametrize(
    ("grade", "changed"),
    [
        pytest.param(final(2, graded_by="persons"), "since round 1: graders", id="graded by others"),
        pytest.param(FULL, None, id="nothing changed since its round"),
    ],
)
def test_the_changes_of_a_repeat_name_the_round_that_it_asks_again(grade, changed):
    again = a_round(3, *ask(range(6), **grade), repeat=1, program_sha256="1" * 64)
    rows = list_numbers(*(a_round(day, *ask(range(6), **FULL)) for day in (1, 2)), again)
    assert rows["run3", SMALL][4] == changed


def test_an_amount_has_no_range():
    [row] = list_numbers(a_round(1, *ask(range(6), cost_usd=0.002)), measure="cost").values()
    assert row == ["$2.00", None, None, 6, None]


def test_a_kind_of_a_few_questions_has_its_count_and_misses_no_point():
    need = [an_answer(f"N{number}", question_kind="need", **WRONG) for number in range(3)]
    rows = list_numbers(a_round(1, *ask(range(6), **FULL), *need), along="kind")
    assert {at: row[:4] for (at, _), row in rows.items()} == {
        "need": ["0 of 3", None, "0% to 56%", 3],
        "price": ["6 of 6", None, "61% to 100%", 6],
    }


def test_the_line_of_a_kind_has_the_changes_of_its_own_questions():
    rounds = [a_round(day, *ask(range(6), **FULL), *ask_need(5 + day, **FULL)) for day in (1, 2)]
    rows = list_numbers(*rounds, split_by="kind", all_questions=True)
    assert {line: row[4] for (at, line), row in rows.items() if at == "run2"} == {
        "need": "program, 1 question",
        "price": "program",
    }

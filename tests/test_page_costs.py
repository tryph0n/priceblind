"""What each effort costs, side by side: site/calc/costs.js, run in Node."""

import os

import pytest
from page_bridge import call, run_page
from test_page_point import FULL, WRONG, ask

from results_page.invented.rows import a_failure, a_round, an_answer, make_file, provisional
from results_page.invented.story import THINKER, tell_effort_story

if "CI" not in os.environ:  # in the CI, a missing tool must fail and not hide these tests
    pytest.importorskip("duckdb", reason="needs: uv sync --group bench")

import duckdb
from test_page_queries import publish

SMALL, LARGE = "INVENTED/small", "INVENTED/large"


def list_sides(data, **filters):
    """(the sides that the page compares, how many older rounds it leaves out)"""
    [listed] = run_page([call("calc/costs.js", "listCostSides", filters, opened=True)], data)
    return listed["sides"], listed["left_out"]


def compare(data, **filters):
    filters = {"model": [SMALL]} | filters
    sides, _ = list_sides(data, **filters)
    return run_page([call("calc/costs.js", "compareCosts", sides, filters, opened=True)], data)[0]


def compare_rounds(*rounds, **filters):
    return compare(make_file(*rounds), **filters)


def test_only_the_questions_that_every_round_asked_count_in_the_figures():
    dear = an_answer("Q9", cost_usd=5, wait_seconds=90, **FULL)
    costs = compare_rounds(
        a_round(1, *ask((1, 2), cost_usd=0.001, wait_seconds=1, **FULL), dear),
        a_round(2, *ask((1, 2, 3), cost_usd=0.004, wait_seconds=3, **WRONG)),
        a_round(3, *ask((1, 2, 4), cost_usd=0.002, wait_seconds=2, **FULL)),
    )

    assert costs["questions"] == 2
    assert [row["bill"]["dollars"] for row in costs["rows"]] == [0.002, 0.008, 0.004]
    figures = [[row[key]["value"] for key in ("cost", "right", "wait")] for row in costs["rows"]]
    assert figures == [[1, 1, 1], [4, 0, 3], [2, 1, 2]]
    assert [row["weighed"] for row in costs["rows"]] == [
        None,
        {"times": 4, "graded": 2, "better": 0, "worse": 2},
        {"times": 2, "graded": 2, "better": 0, "worse": 0},
    ]


def test_a_try_without_a_known_cost_leaves_no_total_and_a_failed_one_with_a_cost_makes_it_a_minimum():
    answered = ask((1, 2), cost_usd=0.5)
    costs = compare_rounds(
        a_round(1, *answered, an_answer("Q3", cost_usd=None)),
        a_round(2, *answered, an_answer("Q3", **a_failure(cost_usd=0.25))),
        a_round(3, *answered, an_answer("Q3", cost_usd=0)),
    )

    assert [row["bill"] for row in costs["rows"]] == [
        {"dollars": None, "unknown": 1, "partial": 0, "again": False},
        {"dollars": 1.25, "unknown": 0, "partial": 1, "again": False},
        {"dollars": 1, "unknown": 0, "partial": 0, "again": False},
    ]
    assert [row["failed"] for row in costs["rows"]] == [0, 1, 0]


def test_a_second_try_is_in_the_total_and_in_no_other_figure():
    second = an_answer("Q1", attempt=2, cost_usd=0.25, wait_seconds=9, **FULL)
    costs = compare_rounds(
        a_round(1, an_answer("Q1", cost_usd=0.5, wait_seconds=1, **WRONG), second),
        a_round(2, an_answer("Q1", cost_usd=0.5, wait_seconds=1, **FULL)),
    )

    first = costs["rows"][0]
    assert first["bill"] == {"dollars": 0.75, "unknown": 0, "partial": 0, "again": True}
    assert [first[key]["value"] for key in ("cost", "right", "wait")] == [500, 0, 1]


def test_a_round_that_asked_three_times_counts_as_often_as_the_one_that_asked_once():
    same = {"program_sha256": "1" * 64}
    costs = compare_rounds(
        *[
            a_round(1, an_answer("Q1", cost_usd=cost, **FULL), run_id=f"series {cost}", series=f"S{cost}", **same)
            for cost in (1, 2, 4)
        ],
        a_round(5, an_answer("Q1", cost_usd=8, **FULL)),
    )

    assert (costs["series"], costs["hasMoreSeries"]) == (1, True)
    assert [row["bill"]["dollars"] for row in costs["rows"]] == [1, 8]


def test_right_answers_are_compared_only_on_grades_of_the_same_source():
    costs = compare_rounds(
        a_round(1, *ask((1, 2, 3), cost_usd=0.001, **WRONG)),
        a_round(2, an_answer("Q1", cost_usd=1, **FULL), *ask((2, 3), cost_usd=1)),
        a_round(3, *ask((1, 2, 3), cost_usd=1, **provisional(2))),
        a_round(4, *ask((1, 2, 3), cost_usd=1)),
    )

    keys = ("graded", "better", "worse")
    weighed = [[row["weighed"][key] for key in keys] for row in costs["rows"][1:]]
    assert weighed == [[1, 1, 0], [None, None, None], [0, 0, 0]]


def test_the_newest_whole_rounds_stay_when_there_are_too_many_rows():
    rounds = [
        a_round(day, *ask((1,)), run_id=f"{model} {day}", model_id=model)
        for day in range(1, 5)
        for model in (SMALL, LARGE)
    ]
    data = make_file(*rounds)

    both, left_out = list_sides(data, model=[SMALL, LARGE])
    assert [side["model"] for side in both] == [SMALL] * 3 + [LARGE] * 3
    assert left_out == 1
    assert list_sides(data, model=[SMALL])[1] == 0


def test_the_totals_of_the_page_are_the_sums_of_the_public_tables(tmp_path, monkeypatch):
    """The three efforts asked the same questions. A failure and a second try are among them."""
    data = publish(tmp_path, *tell_effort_story())
    monkeypatch.chdir(tmp_path)
    summed = duckdb.sql(f"""
        SELECT run.started_at::DATE, sum(answer.cost_usd)
        FROM 'tables/answers.parquet' answer JOIN 'tables/runs.parquet' run USING (run_id)
        WHERE run.model_id = '{THINKER}' AND run.model_options LIKE '%effort%'
        GROUP BY ALL ORDER BY 1
    """).fetchall()

    costs = compare(data, model=[THINKER], effort=["medium", "high", "xhigh"])

    assert [row["bill"]["dollars"] for row in costs["rows"]] == [pytest.approx(dollars) for _, dollars in summed]
    assert len(summed) == 3
    assert any(row["failed"] for row in costs["rows"])
    assert any(row["bill"]["again"] for row in costs["rows"])

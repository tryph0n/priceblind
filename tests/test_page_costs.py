"""What each effort costs, side by side: site/calc/costs.js and site/screens/costs.js, run in Node."""

import os

import pytest
from page_bridge import call, run_page
from test_page_efforts import an_effort
from test_page_point import FULL, WRONG, ask, open_chart

from results_page.invented.rows import a_failure, a_round, an_answer, final, make_file, provisional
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


def ask_series(day, *tries, **changes):
    """A round that asked Q1 once in each series. tries: what changes in the answer of each one."""
    same = {"program_sha256": f"{day}" * 64}
    return [
        a_round(day, an_answer("Q1", **FULL | one), run_id=f"{day}-{place}", series=f"{day}-{place}", **same)
        for place, one in enumerate(tries)
    ]


@pytest.mark.parametrize(
    ("tries", "failed"),
    [pytest.param([{}, a_failure()], 0, id="the second time"), pytest.param([a_failure(), {}], 1, id="the first time")],
)
def test_only_a_failure_of_the_first_time_is_one_of_the_right_answers(tries, failed):
    costs = compare_rounds(*ask_series(1, *tries), *ask_series(2, {}, {}))
    assert [row["failed"] for row in costs["rows"]] == [failed, 0]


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


def describe(*rounds, models=(SMALL,)):
    """The words of the table, or None when there is none. Each cell is a list: its figure, then its notes."""
    data = make_file(*rounds)
    _, chart = open_chart(data, models=list(models))
    [changes] = run_page([call("state/chart.js", "listLineChanges", chart, opened=True)], data)
    [told] = run_page([call("screens/costs.js", "describeCosts", chart, changes, opened=True)], data)
    if told is None:
        return None
    rows = [
        {"name": [row["name"], *row["notes"]]}
        | {head: [cell["figure"], *cell["notes"]] for head, cell in zip(told["heads"][1:], row["cells"], strict=True)}
        for row in told["rows"]
    ]
    return {"title": told["title"], "notes": told["notes"], "rows": rows}


def read_column(told, head):
    return [row[head] for row in told["rows"]]


def test_a_cost_that_is_not_known_is_said_and_tiny_costs_can_be_compared():
    told = describe(
        a_round(1, *ask(range(3), cost_usd=0.000012)),
        a_round(2, *ask(range(2), cost_usd=0.000015), an_answer("Q2", **a_failure(cost_usd=0.000001))),
        a_round(3, *ask(range(2), cost_usd=0.000012), an_answer("Q2", cost_usd=None)),
    )

    assert read_column(told, "Cost of these questions") == [
        ["$0.0000360"],
        ["at least $0.0000310", "1 failed try can have cost more"],
        ["not known", "1 try has no known cost"],
    ]
    assert read_column(told, "Cost of 1,000 questions") == [
        ["$0.0120", "on 2 of the 3"],
        ["$0.0150", "on 2 of the 3"],
        ["$0.0120", "on 2 of the 3"],
    ]


@pytest.mark.parametrize(
    ("costs", "written", "times"),
    [
        pytest.param((0.000012, 1.2), ["$0.0120", "$1,200.00"], "100,000 times the cost", id="thousands"),
        pytest.param((0.0005, 0.012), ["$0.500", "$12.00"], "24 times the cost", id="dollars"),
        pytest.param((0.0005, 0.0009996), ["$0.500", "$1.00"], "2.0 times the cost", id="one dollar once rounded"),
    ],
)
def test_a_tiny_cost_gives_no_decimals_to_a_large_one_in_its_column(costs, written, times):
    told = describe(*[a_round(day, *ask((1,), cost_usd=cost)) for day, cost in enumerate(costs, 1)])
    assert read_column(told, "Cost of 1,000 questions") == [[amount] for amount in written]
    assert read_column(told, "Compared with the cheapest")[1][0] == times


LEFT_OUT = (
    "The cost of 1,000 questions here counts only those whose cost is known in every row that has one."
    " The chart leaves a question out only of the round where its cost is missing."
)


@pytest.mark.parametrize(
    ("not_known", "right"),
    [
        pytest.param(a_failure(), "1 fewer right of 20: chance alone can give this", id="it failed"),
        pytest.param({"cost_usd": None}, "as many right, of 20", id="no known cost"),
    ],
)
def test_a_dear_question_without_a_known_cost_in_one_round_does_not_make_it_the_cheapest(not_known, right):
    """Each question costs 1.2 times as much in round 2, whose only dear question has no known cost."""
    told = describe(
        a_round(1, *ask(range(19), cost_usd=0.002, **FULL), an_answer("Q19", cost_usd=0.05, **FULL)),
        a_round(2, *ask(range(19), cost_usd=0.0024, **FULL), an_answer("Q19", **not_known, **FULL)),
    )

    assert read_column(told, "Compared with the cheapest") == [
        ["The cheapest", "on 19 of the 20 questions"],
        ["1.2 times the cost", "on 19 of the 20 questions", right],
    ]
    assert read_column(told, "Cost of 1,000 questions") == [["$2.00", "on 19 of the 20"], ["$2.40", "on 19 of the 20"]]
    assert LEFT_OUT in told["notes"]


def test_a_round_with_no_known_cost_leaves_the_others_compared_on_all_their_questions():
    told = describe(
        a_round(1, *ask((1, 2), cost_usd=0.002)),
        a_round(2, *ask((1, 2), cost_usd=0.003)),
        a_round(3, *ask((1, 2), cost_usd=None)),
    )
    assert read_column(told, "Compared with the cheapest") == [
        ["The cheapest of those known"],
        ["1.5 times the cost", "no question graded on both sides"],
        ["not known"],
    ]
    assert read_column(told, "Cost of 1,000 questions") == [["$2.00"], ["$3.00"], ["not known"]]
    assert LEFT_OUT not in told["notes"]


def test_rounds_whose_known_costs_are_on_other_questions_are_not_compared():
    told = describe(
        a_round(1, an_answer("Q1", cost_usd=0.001), an_answer("Q2", cost_usd=None)),
        a_round(2, an_answer("Q1", cost_usd=None), an_answer("Q2", cost_usd=0.005)),
    )
    said = ["not compared", "no question whose cost is known in every row that has one"]
    assert read_column(told, "Compared with the cheapest") == [said, said]
    assert read_column(told, "Cost of 1,000 questions") == [["not compared"], ["not compared"]]


def test_a_row_is_named_by_its_effort_and_says_what_else_changed_since_the_round_before():
    told = describe(
        an_effort(1, "medium", SMALL, api="anthropic"),
        an_effort(2, "high", SMALL, api="anthropic", program_sha256="2" * 64),
    )

    assert told["title"] == "What each effort costs, side by side"
    assert read_column(told, "name") == [
        ["Medium", "round 1, 6 Jan 2027"],
        ["High", "round 2, 7 Jan 2027", "Changed since round 1: program."],
    ]


def test_a_round_its_repeat_and_a_round_of_another_program_are_named_by_their_round():
    first = {"program_sha256": "1" * 64, "series": "S1"}
    told = describe(
        a_round(1, *ask((1,)), **first),
        a_round(2, *ask((1,)), **first | {"series": "S2", "repeat": 1}),
        a_round(3, *ask((1,))),
    )

    assert told["title"] == "What each round cost, side by side"
    assert read_column(told, "name") == [
        ["Round 1", "6 Jan 2027"],
        ["Round 2", "7 Jan 2027, a repeat of round 1"],
        ["Round 3", "8 Jan 2027", "Changed since round 1: program."],
    ]


@pytest.mark.parametrize(
    ("right_before", "right_after", "said"),
    [
        pytest.param(10, 11, "1 more right of 20: chance alone can give this", id="a few more"),
        pytest.param(0, 20, "20 more right of 20: chance alone would rarely give this", id="many more"),
        pytest.param(20, 0, "20 fewer right of 20: chance alone would rarely give this", id="many fewer"),
        pytest.param(10, 10, "as many right, of 20", id="as many"),
    ],
)
def test_next_to_its_price_a_round_says_how_many_more_right_answers_it_gave(right_before, right_after, said):
    def give(right, cost):
        right_ones = ask(range(right), cost_usd=cost, **FULL)
        return right_ones + ask(range(right, 20), cost_usd=cost, **WRONG)

    told = describe(a_round(1, *give(right_before, 0.01)), a_round(2, *give(right_after, 0.025)))

    assert read_column(told, "Compared with the cheapest") == [["The cheapest"], ["2.5 times the cost", said]]


def test_who_graded_is_said_for_each_row_when_it_differs_and_missing_grades_are_counted():
    failed = an_answer("Q3", **a_failure(cost_usd=0.001), **FULL)
    told = describe(
        a_round(1, *ask((1, 2), **FULL), failed, an_answer("Q4")),
        a_round(2, *ask((1, 2, 3, 4), cost_usd=0.002, **provisional(2))),
    )

    assert "Not all were graded in the same way, so not all the right answers can be compared." in told["notes"]
    assert read_column(told, "Right answers") == [
        ["2 of 3", "1 not graded", "1 failed, so wrong", "graded by two AI graders"],
        ["4 of 4", "graded by one AI alone, INVENTED/reader"],
    ]
    assert read_column(told, "Compared with the cheapest")[1][-1] == "right answers not compared: graded in another way"


def test_two_grading_rules_are_said_in_words_and_the_graders_once():
    told = describe(*[a_round(day, *ask((1, 2), **final(2, rule=rule))) for day, rule in ((1, "a"), (2, "b"))])

    said = "Not all were graded with the same grading rule, so not all the right answers can be compared."
    assert told["notes"][-2:] == ["Graded by two AI graders. A person read none of the 4 answers.", said]
    assert read_column(told, "Right answers") == [["2 of 2"], ["2 of 2"]]


@pytest.mark.parametrize(
    ("asked", "is_few"),
    [pytest.param(19, True, id="too few"), pytest.param(20, False, id="enough")],
)
def test_a_small_number_of_questions_is_said(asked, is_few):
    told = describe(*[a_round(day, *ask(range(asked))) for day in (1, 2)])
    assert ("So few questions decide nothing: one answer more or less can change the order." in told["notes"]) is is_few


def test_rounds_without_a_common_question_give_a_reason_and_a_round_alone_gives_no_table():
    apart = describe(a_round(1, *ask((1,))), a_round(2, *ask((2,))))
    assert (apart["notes"], apart["rows"]) == (
        ["These rounds have no question in common: choose others with the filter Round."],
        [],
    )
    assert describe(a_round(1, *ask((1,)))) is None


ALL_SERIES = "Each question was asked 2 times: the costs and the wait count them all, the right answers only the first."
FIRST_SERIES = "Where a round asked them more often, only the first 2 times count."


@pytest.mark.parametrize(
    ("times", "said"),
    [
        pytest.param((2, 2), [ALL_SERIES], id="as often"),
        pytest.param((2, 3), [ALL_SERIES, FIRST_SERIES], id="one more often"),
    ],
)
def test_questions_asked_several_times_in_each_round_are_said(times, said):
    told = describe(*[one for day, asked in enumerate(times, 1) for one in ask_series(day, *[{}] * asked)])
    assert [note for note in told["notes"] if "times" in note] == said


def test_a_ticked_model_with_fewer_rows_is_said_with_the_rounds_that_it_lacks():
    rounds = [a_round(day, *ask((1,)), run_id=f"small {day}") for day in (1, 2, 3)]
    told = describe(*rounds, a_round(1, *ask((1,)), run_id="large", model_id=LARGE), models=(SMALL, LARGE))
    assert told["notes"][-1] == "INVENTED/large has no answer here in rounds 2 and 3."

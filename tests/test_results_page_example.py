"""The example of the tab Data: what a visitor copies must run, and print what the page says."""

import os

import pytest

from results_page.invented.rows import a_failure, a_run, an_answer, final, provisional

if "CI" not in os.environ:  # in the CI, a missing tool must fail and not hide these tests
    pytest.importorskip("duckdb", reason="needs: uv sync --group bench")

import duckdb
from test_results_page_data import folder  # noqa: F401 (a fixture)

from results_page.data import make_data, read_data

A_SHOP = {"model_id": "INVENTED/small", "shop_id": "INVENTED_tool_shop"}


@pytest.fixture
def run_example(folder, monkeypatch):  # noqa: F811
    """Write the tables, run the two codes as they are written, and give (example, rows of Python, rows of SQL)."""

    def run(runs, answers):
        tables = folder(runs, answers)
        example = read_data(tables, None)["example"]
        monkeypatch.chdir(tables.parent)
        printed = []
        exec(example["python"], {"print": printed.append})
        return example, *(read_rows(table) for table in (*printed, duckdb.sql(example["sql"])))

    return run


def read_rows(table):
    return [dict(zip(table.columns, row, strict=True)) for row in table.fetchall()]


def test_the_two_codes_print_what_the_page_says_of_the_runs_that_a_figure_counts(run_example):
    runs = [
        a_run(),
        a_run("run2", 1, model_id="INVENTED/large"),
        a_run("run3", 2, finished=False),
        a_run("run4", 3, mark="INVENTED mark"),
        a_run("run5", 4, withdrawn_on="2027-02-01", withdrawn_reason="INVENTED reason"),
    ]
    answers = [
        an_answer("Q1", **provisional(2)),
        an_answer("Q1", attempt=2, **provisional(2)),
        an_answer("Q2", **provisional(2, ["other"])),
        an_answer("Q3", **a_failure()),
        an_answer("Q1", "run2", **provisional(2) | final(0)),
        *(an_answer("Q1", run_id, **final(2)) for run_id in ("run3", "run4", "run5")),
    ]
    example, *printed = run_example(runs, answers)
    assert example["grades"] == "final"
    assert example["prints"] == [
        A_SHOP | {"model_id": "INVENTED/large", "questions": 1, "graded": 1, "right_answers": 0},
        A_SHOP | {"questions": 3, "graded": 0, "right_answers": 0},
    ]
    assert printed == [example["prints"]] * 2


def test_the_two_codes_print_the_last_six_runs_with_the_provisional_grades_when_no_other_grade_is_there(run_example):
    runs = [a_run(f"run{day}", day, model_id=f"INVENTED/{day}") for day in range(7)]
    example, *printed = run_example(runs, [an_answer(run_id=run["run_id"], **provisional(2)) for run in runs])
    assert example["grades"] == "provisional"
    assert [(row["model_id"], row["right_answers"]) for row in example["prints"]] == [
        (f"INVENTED/{day}", 1) for day in (6, 5, 4, 3, 2, 1)
    ]
    assert printed == [example["prints"]] * 2


def test_the_two_codes_print_a_round_and_not_its_repeat(run_example):
    runs = [a_run(), a_run("again", 1, repeat=1)]
    example, *printed = run_example(runs, [an_answer(run_id=run["run_id"], **final(2)) for run in runs[::-1]])
    assert example["prints"] == [A_SHOP | {"questions": 1, "graded": 1, "right_answers": 1}]
    assert printed == [example["prints"]] * 2


def test_the_code_reads_the_files_of_the_commit_that_the_page_shows():
    commit = "0123456789" * 4
    example = make_data([a_run()], [an_answer()], commit, grades=0)["example"]
    files = f"hf://datasets/sam-bot/priceblind-runs@{commit}/tables"
    assert f'files = "{files}"' in example["python"]
    assert f"'{files}/runs.parquet'" in example["sql"] and f"'{files}/answers.parquet'" in example["sql"]

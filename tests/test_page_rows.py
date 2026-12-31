"""The rows that a reader takes away: site/calc/rows.js, run in Node, and the file read by Python and by DuckDB."""

import csv
import os

import pytest
from page_bridge import a_view, call, run_page
from test_page_point import FULL, SMALL, WRONG, ask, ask_need, open_chart

from results_page.invented.rows import a_failure, a_round, an_answer, final, make_file

if "CI" not in os.environ:  # in the CI, a missing tool must fail and not hide these tests
    pytest.importorskip("duckdb", reason="needs: uv sync --group bench")

import duckdb

SHOP = "INVENTED_tool_shop"


def list_figures(*rounds, **choices):
    """The table of a chart: (its columns, its rows)."""
    data = make_file(*rounds)
    _, shown = open_chart(data, **choices)
    [table] = run_page([call("calc/rows.js", "listFigures", data, shown)])
    return table["columns"], table["rows"]


def test_a_chart_over_the_rounds_has_the_exact_figure_of_each_line_in_each_round_that_has_one():
    rounds = [
        a_round(1, *ask(range(6), **FULL)),
        a_round(2, *ask(range(6))),
        a_round(3, *ask(range(4), **FULL), *ask(range(4, 6), **WRONG)),
    ]

    columns, rows = list_figures(*rounds)

    assert columns == ["round", "model_id", "measure", "value", "low", "high", "seen", "questions"]
    assert rows == [
        ["1", SMALL, "right", 1, pytest.approx(0.6097, abs=1e-4), 1, 6, 6],
        ["3", SMALL, "right", 4 / 6, pytest.approx(0.3, abs=1e-4), pytest.approx(0.9032, abs=1e-4), 4, 6],
    ]


def test_a_chart_along_the_kinds_names_the_round_the_kind_and_the_line():
    rounds = [a_round(day, *ask(range(6), wait_seconds=day), *ask_need(6, wait_seconds=4.5)) for day in (1, 2)]

    columns, rows = list_figures(*rounds, measure="wait", along="kind")

    assert columns[:3] == ["round", "question_kind", "model_id"]
    assert rows == [
        ["2", "need", SMALL, "wait", 4.5, None, None, None, 6],
        ["2", "price", SMALL, "wait", 2, None, None, None, 6],
    ]


def test_a_chart_with_a_line_for_each_shop_names_its_model():
    columns, rows = list_figures(a_round(1, *ask(range(6), **FULL)), split_by="shop")

    assert columns[:3] == ["round", "model_id", "shop_id"]
    assert [row[:5] for row in rows] == [["1", SMALL, SHOP, "right", 1]]


def test_a_list_has_a_row_for_each_question_with_its_words_and_what_became_of_it():
    wrong = an_answer("Q2", question="Un prix ?", removed_sentences=["12 €."], wait_seconds=3.25, **final(0, ["rule"]))
    data = make_file(a_round(1, an_answer("Q1", question="Une clé ?", wait_seconds=2, **FULL), wrong))
    [found] = run_page([call("calc/list.js", "listQuestions", a_view(), opened=True)], data)

    [table] = run_page([call("calc/rows.js", "listAnswers", found["lines"], opened=True)], data)

    assert table["columns"] == [
        *("round", "model_id", "shop_id", "question_id", "question_kind", "question"),
        *("result", "fault_group", "removed_reasons", "wait_seconds"),
    ]
    assert table["rows"] == [
        ["1", SMALL, SHOP, "Q2", "price", "Un prix ?", "wrong", "price_or_rule", "price_or_amount", 3.25],
        ["1", SMALL, SHOP, "Q1", "price", "Une clé ?", "right", "none", "", 2],
    ]


def test_a_comparison_names_its_sides_with_the_result_of_each_and_nothing_for_a_side_that_was_not_asked():
    older = a_round(1, an_answer("Q1", **FULL), an_answer("Q2", **FULL))
    newer = a_round(2, an_answer("Q1", **a_failure()), an_answer("Q3", **final(0, ["price"])))
    data = make_file(older, newer)
    chosen = {
        "first": {"model": SMALL, "round": "run2"},
        "against": {"model": SMALL, "round": "run1"},
        "filters": {},
    }
    [found] = run_page([call("calc/compare.js", "compare", chosen, opened=True)], data)

    [table] = run_page([call("calc/rows.js", "listCompared", data, found)])

    named = [dict(zip(table["columns"], row, strict=True)) for row in table["rows"]]
    sides = ("model_before", "round_before", "model_after", "round_after")
    assert [[row[name] for name in sides] for row in named] == [[SMALL, "1", SMALL, "2"]] * 3
    of_sides = ("result_before", "fault_group_before", "result_after", "fault_group_after")
    assert [(row["group"], row["question_id"], *(row[name] for name in of_sides)) for row in named] == [
        ("worse", "Q1", "right", "none", "failed", "none"),
        ("only_after", "Q3", None, None, "wrong", "price_or_rule"),
        ("only_before", "Q2", "right", "none", None, None),
    ]


def test_python_and_duckdb_read_each_text_of_the_file_as_it_was(tmp_path):
    texts = ["Un prix, une clé", 'La "perceuse"', "Bonjour,\nune scie\r\net un étau ?", '=HYPERLINK("x")', "+1", " 2 "]
    table = {"columns": ["question", "value"], "rows": [[text, 0.1] for text in texts] + [["none", None]]}
    [text] = run_page([call("calc/rows.js", "writeCsv", table)])
    file = tmp_path / "rows.csv"
    file.write_bytes(text.encode())

    with file.open(encoding="utf-8-sig", newline="") as opened:
        assert list(csv.reader(opened)) == [["question", "value"], *([text, "0.1"] for text in texts), ["none", ""]]
    found = duckdb.sql(f"SELECT * FROM read_csv('{file}')")
    assert found.columns == ["question", "value"]
    assert found.fetchall() == [*((text, 0.1) for text in texts), ("none", None)]

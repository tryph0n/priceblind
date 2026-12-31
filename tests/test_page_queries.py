"""The query of a view, run by DuckDB on the tables: site/calc/queries.js and site/state/take-away.js, run in Node.

The rows of the page itself are in test_page_rows.py, and the figures in the tests of each calculation.
"""

import json
import os
import subprocess
import sys
from urllib.parse import quote

import pytest
from page_bridge import call, run_page

from results_page.data import read_data, write_json
from results_page.invented.rows import a_run, an_answer, provisional
from results_page.invented.story import tell_story

if "CI" not in os.environ:  # in the CI, a missing tool must fail and not hide these tests
    pytest.importorskip("duckdb", reason="needs: uv sync --group bench")

import duckdb
from table_files import write_tables

BOTH_MODELS = "models=INVENTED/large&models=INVENTED/small"
OF_GRADERS = f"filter.source=graders:{'s' * 64}"
OF_A_PROGRAM = "filter.source=provisional:INVENTED: a program"
# A quote ends a text in SQL. Three double quotes and a backslash end or change one in Python.
HARD_NAME = 'INVENTED/it\'s """ \\\'; DROP TABLE kept; --'


def publish(place, runs, answers):
    """The tables of these rows in `place`, and the data file that the page reads from them."""
    return json.loads(write_json(read_data(write_tables(place / "tables", runs, answers), None)))


@pytest.fixture(scope="module")
def story(tmp_path_factory):
    """(the folder that holds the tables of the invented rounds, the data of the page)"""
    place = tmp_path_factory.mktemp("story")
    return place, publish(place, *tell_story())


def take(data, address):
    """(the rows of the view at this address, its query). `{3}` is the key of the fourth round."""
    address = quote(address.format(*[one["key"] for one in data["rounds"]]), safe="#?&=")
    [read] = run_page([call("state/address.js", "read", data, address)])
    assert read["problems"] == []
    [taken] = run_page([call("state/take-away.js", "takeView", read["state"], opened=True)], data)
    return taken["table"], taken["query"]


def as_the_page_writes(rows):
    """The rows of DuckDB, to compare with those of the page: the last digit of a figure can differ."""
    return [
        [pytest.approx(value, rel=1e-9, abs=1e-12) if isinstance(value, float) else value for value in row]
        for row in rows
    ]


def run_query(query, base=duckdb):
    """(the columns, the rows)"""
    found = base.sql(query)
    rows = found.fetchall()
    if found.columns[0] == "round":
        rows = [(str(number), *others) for number, *others in rows]
    return found.columns, as_the_page_writes(rows)


@pytest.mark.parametrize(
    "address",
    [
        pytest.param(f"#explore?measure=right&{BOTH_MODELS}&{OF_GRADERS}", id="final grades over the rounds"),
        pytest.param(f"#explore?measure=danger&{BOTH_MODELS}&{OF_A_PROGRAM}", id="provisional grades"),
        pytest.param(f"#explore?measure=right&along=kind&{BOTH_MODELS}", id="by kind of question"),
        pytest.param(f"#explore?measure=wait&along=shop&{BOTH_MODELS}", id="an amount along the shops"),
        pytest.param(
            "#explore?measure=cost&split_by=kind&models=INVENTED/small&filter.shop=INVENTED_flower_shop"
            "&filter.kind=price&filter.kind=need&all_questions=yes",
            id="a line for each kind, with filters and all the questions",
        ),
        pytest.param("#explore?measure=removed&split_by=shop&models=INVENTED/small", id="a line for each shop"),
        pytest.param(
            "#answers?model=INVENTED/small&round={3}&filter.kind=price&filter.kind=need&filter.result=wrong"
            "&filter.result=half&filter.result=failed&all_questions=yes",
            id="a list with filters",
        ),
        pytest.param(
            f"#answers?model=INVENTED/small&round={{8}}&measure=price_or_rule&series=1&{OF_GRADERS}"
            "&filter.fault=price_or_rule",
            id="a list from a count of faults",
        ),
        pytest.param("#answers?model=INVENTED/large&round={7}", id="a list that nobody graded"),
        pytest.param(
            "#answers?model=INVENTED/small&round={4}&filter.removed=none&filter.removed=price_or_amount",
            id="a list with a removed sentence or none",
        ),
    ],
)
def test_the_query_gives_the_rows_of_the_page_in_their_order(story, monkeypatch, address):
    place, data = story
    monkeypatch.chdir(place)

    table, query = take(data, address)

    assert table["rows"] != []
    assert run_query(query) == (table["columns"], table["rows"])


def test_a_quote_in_a_name_stays_in_the_name_in_sql_and_in_python(tmp_path, monkeypatch):
    names = {"model_id": HARD_NAME, "shop_id": HARD_NAME}
    grade = provisional(2, grader=HARD_NAME)
    answers = [an_answer(f"Q{number}", HARD_NAME, **grade) for number in range(3)]
    data = publish(tmp_path, [a_run(HARD_NAME, **names)], answers)
    monkeypatch.chdir(tmp_path)
    name = quote(HARD_NAME)

    [read] = run_page([call("state/address.js", "read", data, f"#answers?model={name}&filter.shop={name}")])
    [taken] = run_page([call("state/take-away.js", "takeView", read["state"], opened=True)], data)
    [python] = run_page([call("calc/queries.js", "writePython", taken["query"])])

    assert read["problems"] == []
    assert len(duckdb.extract_statements(taken["query"])) == 1
    _, rows = run_query(taken["query"])
    assert [(row[1], row[2], row[3], row[6]) for row in rows] == [
        (HARD_NAME, HARD_NAME, f"Q{number}", "right") for number in range(3)
    ]
    printed = subprocess.run([sys.executable, "-c", python], capture_output=True, text=True, encoding="utf-8")
    assert printed.stderr == ""
    assert printed.stdout == f"{duckdb.sql(taken['query'])}\n"

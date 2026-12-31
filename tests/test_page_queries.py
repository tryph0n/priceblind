"""The query of a view, run by DuckDB on the tables: site/calc/queries.js and site/state/take-away.js, run in Node.

The rows of the page itself are in test_page_rows.py, and the figures in the tests of each calculation.
"""

import json
import os
import subprocess
import sys
from urllib.parse import parse_qs, quote, urlsplit

import pytest
from page_bridge import call, run_page

from results_page.data import read_data, write_json
from results_page.invented.rows import a_run, an_answer, final, provisional
from results_page.invented.story import tell_story

if "CI" not in os.environ:  # in the CI, a missing tool must fail and not hide these tests
    pytest.importorskip("duckdb", reason="needs: uv sync --group bench")

import duckdb
from table_files import write_tables

COMMIT = "0123456789" * 4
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
    is_round = [name.startswith("round") for name in found.columns]  # the page writes the name of a round, a text
    rows = [[str(one) if named else one for one, named in zip(row, is_round, strict=True)] for row in found.fetchall()]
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
        pytest.param(
            "#answers?model=INVENTED/small&round={8}&against_model=INVENTED/small&against_round={3}",
            id="a comparison with renamed, changed and new questions",
        ),
        pytest.param(
            "#answers?model=INVENTED/large&round={9}&against_model=INVENTED/small&against_round={9}"
            "&filter.kind=price&filter.result=wrong",
            id="a comparison with filters",
        ),
        pytest.param(
            "#answers?model=INVENTED/small&round={7}&against_model=INVENTED/small&against_round={5}",
            id="a comparison that no grade counts for",
        ),
    ],
)
def test_the_query_gives_the_rows_of_the_page_in_their_order(story, monkeypatch, address):
    place, data = story
    monkeypatch.chdir(place)

    table, query = take(data, address)

    assert table["rows"] != []
    assert run_query(query) == (table["columns"], table["rows"])


def test_the_query_takes_no_question_away_for_a_repeat_as_the_page(tmp_path, monkeypatch):
    runs = [a_run("round"), a_run("next", 1, program_sha256="2" * 64), a_run("again", 2, repeat=1)]
    asked = {"round": ("Q1", "Q2", "Q3"), "next": ("Q1", "Q2", "Q4"), "again": ("Q1", "Q4")}
    answers = [an_answer(name, run_id, **final(2)) for run_id, names in asked.items() for name in names]
    data = publish(tmp_path, runs, answers)
    monkeypatch.chdir(tmp_path)

    table, query = take(data, "#explore?measure=right&models=INVENTED/small")

    # The rounds have Q1 and Q2 in common, and the repeat asked only Q1 of them.
    assert [row[table["columns"].index("questions")] for row in table["rows"]] == [2, 2, 1]
    assert run_query(query) == (table["columns"], table["rows"])


@pytest.mark.parametrize(
    ("address", "right_of_all"),
    [
        pytest.param("", [(2, 4), (3, 4)], id="over the rounds"),
        pytest.param("&along=kind", [(3, 4)], id="by kind, for the last round alone"),
        pytest.param("&along=kind&filter.effort=medium", [(2, 4)], id="by kind, for the chosen effort"),
    ],
)
def test_two_efforts_of_one_model_are_never_added_up(tmp_path, monkeypatch, address, right_of_all):
    """One program and the same questions: the efforts are asked in turn, shop after shop."""
    grades = {("medium", "one"): (2, 0), ("high", "one"): (2, 2), ("medium", "two"): (2, 0), ("high", "two"): (2, 0)}
    runs, answers = [], []
    for day, ((effort, shop), given) in enumerate(grades.items()):
        run_id, options = f"{effort} {shop}", f'{{"output_config":{{"effort":"{effort}"}}}}'
        runs.append(a_run(run_id, day, shop_id=f"INVENTED_{shop}", model_options=options, api="anthropic"))
        answers += [
            an_answer(name, run_id, question=f"{name} of {shop}", **final(grade))
            for name, grade in zip(("Q1", "Q2"), given, strict=True)
        ]
    data = publish(tmp_path, runs, answers)
    monkeypatch.chdir(tmp_path)

    table, query = take(data, f"#explore?measure=right&models=INVENTED/small{address}")

    assert run_query(query) == (table["columns"], table["rows"])
    seen, questions = [table["columns"].index(name) for name in ("seen", "questions")]
    assert [(row[seen], row[questions]) for row in table["rows"]] == right_of_all


def test_two_questions_with_the_same_words_keep_their_pairs_in_a_comparison(tmp_path, monkeypatch):
    twins = {"question": "Is it safe?", "question_key": "Yes"}
    older = [
        an_answer("A", "run1", **twins, **final(2)),
        an_answer("B", "run1", **twins, **final(0, ["danger"])),
        an_answer("C", "run1", **final(2)),
    ]
    newer = [
        an_answer("A", "run2", **twins, **final(0, ["price"])),
        an_answer("B", "run2", **twins, **final(2)),
        an_answer("C", "run2", attempt=2, **final(0, ["danger"])),  # its first try is after it in the table
        an_answer("C", "run2", **final(2)),
    ]
    data = publish(tmp_path, [a_run("run1"), a_run("run2", 1, program_sha256="2" * 64)], [*older, *newer])
    monkeypatch.chdir(tmp_path)

    table, query = take(data, "#answers?model=INVENTED/small&round={1}&against_model=INVENTED/small&against_round={0}")

    columns, rows = run_query(query)
    assert [[row[columns.index(name)] for name in ("group", "question_id", "result_after")] for row in rows] == [
        ["worse", "A", "wrong"],
        ["better", "B", "right"],
        ["same", "C", "right"],
    ]
    assert rows == table["rows"]


def test_a_quote_in_a_name_stays_in_the_name_and_python_prints_every_row(tmp_path, monkeypatch):
    names = {"model_id": HARD_NAME, "shop_id": HARD_NAME}
    grade = provisional(2, grader=HARD_NAME)
    names_of_questions = [f"Q{number}" for number in range(25)]  # DuckDB prints 20 rows when nobody asks for more
    answers = [an_answer(one, HARD_NAME, **grade) for one in names_of_questions]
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
        (HARD_NAME, HARD_NAME, one, "right") for one in names_of_questions
    ]
    printed = subprocess.run([sys.executable, "-c", python], capture_output=True, text=True, encoding="utf-8")
    assert printed.stderr == ""
    cells = [[cell.strip() for cell in line.split("│")] for line in printed.stdout.splitlines()]
    shown = [(row[4], row[7]) for row in cells if len(row) > 7 and row[4].startswith("Q")]
    assert shown == [(one, "right") for one in names_of_questions]


def test_the_console_gives_the_rows_of_the_page_from_its_own_names_of_the_tables_and_no_file(story, monkeypatch):
    place, data = story
    table, _ = take(data, f"#explore?measure=right&{BOTH_MODELS}&{OF_GRADERS}")
    published = data | {"dataset_commit": COMMIT}
    _, query = take(published, f"#explore?measure=right&{BOTH_MODELS}&{OF_GRADERS}")
    [link] = run_page([call("calc/queries.js", "linkConsole", published, query)])

    asked = parse_qs(urlsplit(link).query)

    assert asked["sql_console"] == ["true"]
    with duckdb.connect() as base:
        for name in ("runs", "answers"):  # the name of the subset in benchmarks/card.py, then the one of its split
            base.read_parquet(str(place / f"tables/{name}.parquet")).to_table(f"{name}_test")
        base.sql("SET enable_external_access = false")
        assert run_query(asked["sql"][0], base) == (table["columns"], table["rows"])


@pytest.mark.parametrize(
    ("commit", "query"),
    [
        pytest.param(None, "SELECT 1", id="tables of this machine only"),
        pytest.param(COMMIT, f"SELECT {'1' * 8000}", id="longer than the site takes"),
    ],
)
def test_there_is_no_link_that_the_console_would_refuse(commit, query):
    [link] = run_page([call("calc/queries.js", "linkConsole", {"dataset_commit": commit}, query)])
    assert link is None

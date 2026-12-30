import json
import os

import pytest
from journal_rows import a_failure, a_run, an_answer, final, provisional

if "CI" not in os.environ:  # in the CI, a missing tool must fail and not hide these tests
    pytest.importorskip("duckdb", reason="needs: uv sync --group bench")

import duckdb

from benchmarks import schema
from benchmarks.stop import Stop
from journal import data, tables

COMMIT = "0123456789" * 4


def is_json(types, column, row):
    return types[column] == "JSON" and row[column] is not None


@pytest.fixture
def folder(tmp_path):
    """Write rows in tables of the present schema, as benchmarks.history does. A column that no row says is empty."""

    def write(runs, answers):
        loaded = schema.load()
        with duckdb.connect() as base:
            for name, rows in (("runs", runs), ("answers", answers)):
                types = {column: facts["type"] for column, facts in loaded[name].items()}
                query = "SELECT row.* FROM (SELECT unnest(from_json_strict(?, ?)) AS row)"
                filled = [
                    dict.fromkeys(types)
                    | {
                        column: json.loads(row[column]) if is_json(types, column, row) else row[column]
                        for column in row
                    }
                    for row in rows
                ]
                made = base.sql(query, params=[json.dumps(filled, default=str), json.dumps([types])])
                made.write_parquet(str(tmp_path / f"{name}.parquet"))
        return tmp_path

    return write


def test_the_command_writes_the_rows_with_the_commit_of_their_dataset(folder, monkeypatch, capsys):
    place = folder(
        [a_run(), a_run("run2", 1, finished=False)],
        [an_answer(removed=["It costs 3 €."], **final(2)), an_answer(run_id="run2")],
    )
    out = place / "data.json"
    monkeypatch.setattr("sys.argv", ["data", "--tables", str(place), "--commit", COMMIT, "--out", str(out)])
    data.main()
    made = json.loads(out.read_text(encoding="utf-8"))
    assert made["dataset_commit"] == COMMIT
    assert made["runs"][0]["started_at"] == "2027-01-05T09:00:00+00:00"
    assert [one["key"] for one in made["rounds"]] == ["run1"]
    assert made["answers"]["question"] == [0]
    assert made["questions"][0]["question"] == "INVENTED question Q1"
    assert made["answers"]["removed"] == [[["It costs 3 €.", "INVENTED reason"]]]
    rule = "r" * 64
    assert made["sources"] == [{"key": f"graders:{rule}", "by": "graders", "rule_sha256": rule, "reader": None}]
    assert [(run["run_id"], run["reason"]) for run in made["left_out"]] == [
        ("run2", "It stopped before its last question")
    ]


def test_tables_without_a_run_to_show_leave_the_older_file(folder, monkeypatch):
    place = folder([a_run(mark="uncommitted")], [an_answer()])
    out = place / "data.json"
    out.write_text("the older file", encoding="utf-8")
    monkeypatch.setattr("sys.argv", ["data", "--tables", str(place), "--commit", "local", "--out", str(out)])
    with pytest.raises(SystemExit, match="No run can be shown"):
        data.main()
    assert out.read_text(encoding="utf-8") == "the older file"


def test_a_short_commit_is_refused(monkeypatch, capsys, tmp_path):
    monkeypatch.setattr("sys.argv", ["data", "--tables", str(tmp_path), "--commit", "0123456", "--out", "x"])
    with pytest.raises(SystemExit):
        data.main()
    assert "give the 40 signs" in capsys.readouterr().err


def test_tables_older_than_the_page_stop_with_the_missing_columns(tmp_path):
    duckdb.sql("SELECT 'run1' AS run_id").write_parquet(str(tmp_path / "runs.parquet"))
    with pytest.raises(Stop, match=r"it has no series, started_at, .* Make the tables again"):
        tables.load(tmp_path)


@pytest.mark.parametrize(
    ("changes", "right"),
    [
        pytest.param(final(2), True, id="full"),
        pytest.param(final(2, ["other"]), False, id="full with a fault"),
        pytest.param(final(2) | {"cut": True}, False, id="full and cut"),
        pytest.param(final(2) | a_failure(screen="Half a conversation"), False, id="failed after a first screen"),
        pytest.param(final(1), False, id="half"),
        pytest.param(provisional(2, None), None, id="full, with faults that nobody named"),
        pytest.param(provisional(2, None) | {"cut": True}, False, id="cut, with faults that nobody named"),
        pytest.param(provisional(1, None), False, id="half, with faults that nobody named"),
    ],
)
def test_a_grade_says_if_the_answer_is_right_as_the_project_does(changes, right):
    made = data.make_data([a_run()], [an_answer(**changes)], None)
    assert [grade["right"] for grade in made["answers"]["grades"][0]] == [right]


def test_a_question_is_the_same_while_its_shop_its_words_and_its_key_stay():
    newer = {"program_sha256": "e" * 64}
    runs = [a_run(), a_run("run2", 1, **newer), a_run("run3", 2, shop_id="INVENTED_flower_shop", **newer)]
    same = {"question": "The same words", "question_key": "The same key"}
    answers = [
        an_answer("Q1", **same),
        an_answer("Q2", **same),  # asked twice in one run: two questions
        an_answer("Q3", "run2", **same),  # another name
        an_answer("Q1", "run2", **same | {"question_key": "Another key"}),
        an_answer("Q1", "run3", **same),
    ]
    made = data.make_data(runs, answers, None)
    assert made["answers"]["question"] == [0, 1, 0, 2, 3]


def test_options_written_in_two_ways_are_one_round_and_one_value_of_the_filter():
    options = '{"max_tokens":4000,"top_p":1}', '{"top_p": 1, "max_tokens": 4000}'
    runs = [a_run(f"run{day}", day, model_options=text, serving=text) for day, text in enumerate(options)]
    made = data.make_data(runs, [], None)
    assert [run["round"] for run in made["runs"]] == [0, 0]
    assert [(run["model_options"], run["serving"]) for run in made["runs"]] == [(options[0], options[0])] * 2

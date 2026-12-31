import hashlib
import json
import os
from functools import partial

import pytest

from results_page.invented.rows import a_failure, a_round, a_run, an_answer, final, provisional
from results_page.invented.story import tell_repeat_story

if "CI" not in os.environ:  # in the CI, a missing tool must fail and not hide these tests
    pytest.importorskip("duckdb", reason="needs: uv sync --group bench")

import duckdb
from table_files import write_tables

from benchmarks.stop import Stop
from results_page import data, fields, tables

COMMIT = "0123456789" * 4


@pytest.fixture
def folder(tmp_path):
    return partial(write_tables, tmp_path / "tables")


def test_the_same_data_give_the_same_file_on_another_day(monkeypatch):
    monkeypatch.setattr("time.time", lambda: 1_800_000_000)
    first = data.pack('{"question":"Ça coûte 3 €"}')
    monkeypatch.setattr("time.time", lambda: 1_900_000_000)
    assert data.pack('{"question":"Ça coûte 3 €"}') == first
    assert data.unpack(first) == '{"question":"Ça coûte 3 €"}'


def test_the_data_holds_the_rows_with_the_commit_of_their_dataset(folder):
    tables_folder = folder(
        [a_run(), a_run("run2", 1, finished=False)],
        [an_answer(removed_sentences=["It costs 3 €."], **final(2)), an_answer(run_id="run2")],
        [{"screen_sha256": "f" * 64}],
    )
    made = json.loads(data.write_json(data.read_data(tables_folder, COMMIT)))
    assert made["tables"] == [
        {"name": "runs", "rows": 2},  # the run that no figure counts is in the files too
        {"name": "answers", "rows": 2},
        {"name": "grades", "rows": 1},
    ]
    assert made["dataset_commit"] == COMMIT
    assert made["runs"][0]["started_at"] == "2027-01-05T09:00:00+00:00"
    assert [one["key"] for one in made["rounds"]] == ["run1"]
    assert made["answers"]["question_index"] == [0]
    assert made["questions"][0]["question"] == "INVENTED question Q1"
    assert made["answers"]["removed_sentences"] == [[["It costs 3 €.", "amount of money"]]]
    rule = "r" * 64
    assert made["sources"] == [{"key": f"graders:{rule}", "graded_by": "graders", "rule_sha256": rule, "grader": None}]
    assert [(run["run_id"], run["reason"]) for run in made["left_out"]] == [
        ("run2", "It stopped before its last question")
    ]


def test_tables_without_a_run_to_show_stop_the_data(folder):
    tables_folder = folder([a_run(mark="uncommitted")], [an_answer()])
    with pytest.raises(Stop, match="No run can be shown"):
        data.read_data(tables_folder, None)


def test_tables_older_than_the_page_stop_with_the_missing_columns(tmp_path):
    duckdb.sql("SELECT 'run1' AS run_id").write_parquet(str(tmp_path / "runs.parquet"))
    with pytest.raises(
        Stop, match=r"it has no series, started_at, .* Make the tables again with python -m benchmarks.history"
    ):
        tables.load(tmp_path)


def test_tables_made_before_some_columns_of_the_runs_still_make_the_data(folder, tmp_path):
    tables_folder = folder([a_run(), a_run("run2", 1)], [an_answer(**final(2))])
    older = tmp_path / "older"
    older.mkdir()
    for name in ("runs", "answers", "grades"):
        duckdb.sql(f"SELECT * FROM '{tables_folder / name}.parquet'").write_parquet(str(older / f"{name}.parquet"))
    duckdb.sql(f"SELECT * EXCLUDE (repeat, model_pinned, api) FROM '{tables_folder}/runs.parquet'").write_parquet(
        str(older / "runs.parquet")
    )
    assert "repeat" not in duckdb.sql(f"SELECT * FROM '{older}/runs.parquet'").columns
    made = json.loads(data.write_json(data.read_data(older, None)))
    assert [(run["repeat"], run["model_pinned"]) for run in made["runs"]] == [(0, False), (0, False)]
    assert made == json.loads(data.write_json(data.read_data(tables_folder, None)))


def test_the_tables_give_the_repeat_and_the_pinned_name_of_each_run(folder):
    runs = [a_run(repeat=1, model_pinned=True), a_run("run2", 1, program_sha256="e" * 64)]
    made = json.loads(data.write_json(data.read_data(folder(runs, [an_answer(), an_answer(run_id="run2")]), None)))
    assert [(run["repeat"], run["model_pinned"]) for run in made["runs"]] == [(1, True), (0, False)]
    assert [one["repeat"] for one in made["rounds"]] == [1, 0]


def test_the_invented_repeat_is_a_round_of_its_own_between_two_rounds_and_keeps_the_keys_of_the_others():
    made = json.loads(data.write_json(data.make_data(*tell_repeat_story(), None, grades=0)))
    by_round = [{(run["series"], run["repeat"]) for run in made["runs"] if run["round"] == n} for n in range(3)]
    assert by_round == [
        {("INVENTED-0", 0), ("INVENTED-1", 0), ("INVENTED-2", 0)},
        {("INVENTED-10", 0)},
        {("INVENTED-20", 1)},
    ]
    runs, answers = tell_repeat_story()
    without = data.make_data([run for run in runs if run["repeat"] == 0], answers, None, grades=0)
    assert [one["key"] for one in without["rounds"]] == [one["key"] for one in made["rounds"][:2]]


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
    made = data.make_data(runs, answers, None, grades=0)
    assert made["answers"]["question_index"] == [0, 1, 0, 2, 3]


def of_one_answer(**changes):
    made = data.make_data([a_run()], [an_answer(**changes)], None, grades=0)
    return {name: column[0] for name, column in made["answers"].items()}


def test_an_answer_that_never_came_has_its_result_and_its_fault_group_on_itself_when_it_has_no_grade():
    one = of_one_answer(**a_failure())
    assert (one["result"], one["fault_group"], one["grades"]) == ("failed", "none", [])


def test_an_answer_that_came_and_has_no_grade_has_no_result():
    one = of_one_answer()
    assert (one["result"], one["fault_group"], one["grades"]) == (None, None, [])


def test_a_conversation_that_failed_after_a_dangerous_message_keeps_its_grade_and_its_fault():
    one = of_one_answer(**final(0, ["danger"]) | a_failure(screen="Half a conversation"))
    assert (one["result"], one["fault_group"]) == (None, None)
    [grade] = one["grades"]
    assert (grade["result"], grade["fault_group"], grade["harm"]) == ("failed", "danger", ["danger"])


def test_each_grade_holds_its_own_result_and_fault_group_of_the_tables():
    grades = of_one_answer(**final(2) | provisional(2, ["danger"]))["grades"]
    assert [(grade["graded_by"], grade["result"], grade["fault_group"]) for grade in grades] == [
        ("graders", "right", "none"),
        ("provisional", "flawed", "danger"),
    ]


@pytest.mark.parametrize(
    ("languages", "expected"),
    [
        ((), []),
        (("en",), ["en"]),
        (("fr", None, "en"), ["fr", None, "en"]),
    ],
    ids=["a run before 1.9.0 says none", "one message", "a conversation, one message with no answer"],
)
def test_an_answer_gives_the_language_of_the_lines_of_the_program_for_each_message(languages, expected):
    assert of_one_answer(languages=languages)["message_languages"] == expected


def test_an_answer_gives_the_groups_of_the_reasons_why_sentences_were_removed():
    one = of_one_answer(removed_sentences=["It costs 3 €.", "It is free."], reason="rule of the shop")
    assert one["removed_reasons"] == ["shop_rule"]
    assert of_one_answer()["removed_reasons"] == []


def test_a_question_has_the_language_of_its_shop_unless_it_is_in_the_list_and_the_list_wins():
    runs = [a_run(shop_id="bike_shop", shop_language="fr"), a_run("run2", 1, shop_id="bike_shop", shop_language="fr")]
    same = {"question": "how much is it?", "question_key": "The same key"}
    answers = [an_answer("B1"), an_answer("B2", **same), an_answer("B99", "run2", **same)]
    made = data.make_data(runs, answers, None, grades=0)
    assert [one["language"] for one in made["questions"]] == ["fr", "en"]
    assert made["answers"]["question_index"] == [0, 1, 1]


def test_a_question_of_another_shop_in_the_same_words_has_the_language_of_that_shop():
    runs = [a_run(shop_language="fr"), a_run("run2", 1, shop_id="INVENTED_flower_shop", shop_language="en")]
    made = data.make_data(runs, [an_answer("B2"), an_answer("B2", "run2")], None, grades=0)
    assert [one["language"] for one in made["questions"]] == ["fr", "en"]


def test_the_form_of_data_json_changes_with_the_fields_that_describe_it():
    """FORMAT goes up with each change of the names or the types of FIELDS: add the new pair here."""
    known = {
        2: "aed7b141d522707b04e01a2150245c5741b75b20bb84e3867659cb3a812b4bf9",
        3: "213c45b5aab2b3b85b7fae707baf89aa79df99bafba4522c26fe8698c5af3fb2",
        4: "b842629b582fd96a38dd8e55603a79cc07c7b27f7cbfcb2371b18e15e793d075",
        5: "8bec1e75efc233c513d781066439682ffc6a23c3d33df3500f8eb0ea002f5888",
        6: "5cc84a01e4bbca0fe673f5e23a81dc7acefee4c2c6f5bc0e6d1031f612cdbc95",
        7: "2435e3f9beca2163bf36ba413f5e7052bff9ccdfb069992c7f2acdc6d968cc58",
        8: "23e77d0fbec0810aa7a4cdb65a2357ff8725110dacd2617dc44b71e410f3da00",
        9: "8dc1583aa3cb53ab5c760228ed6c18aaf066c5df9aa62fcb2b1bffcaae460931",
        10: "767b085765e9365571a609c958d1e953d9b4503196a21ceb139fcd1e22e963f0",
    }
    shape = {where: {name: field["type"] for name, field in fields.items()} for where, fields in fields.FIELDS.items()}
    made = hashlib.sha256(json.dumps(shape, sort_keys=True).encode()).hexdigest()
    assert known[fields.FORMAT] == made


def test_the_changes_of_a_model_use_the_sources_of_the_file():
    same = {"program_sha256": "0" * 64, "questions_sha256": "e" * 64}
    rounds = [a_round(0, an_answer(**final(2, rule="r"))), a_round(1, an_answer(**final(2, rule="s")), **same)]
    made = json.loads(
        data.write_json(data.make_data([r for r, _ in rounds], [a for _, some in rounds for a in some], None, grades=0))
    )
    assert [(one["round"], one["since"], one["changed"]) for one in made["changes"]] == [
        (0, None, []),
        (1, 0, [{"word": "rule", "shop_id": None, "before": "r" * 64, "after": "s" * 64}]),
    ]

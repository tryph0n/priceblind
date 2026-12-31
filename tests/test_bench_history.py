import json
import os
import re
import shutil
from datetime import UTC, datetime
from pathlib import Path

import pytest

if "CI" not in os.environ:  # in the CI, a missing tool must fail and not hide these tests
    pytest.importorskip("inspect_ai", reason="needs: uv sync --group bench")

import duckdb
import test_bench_grade as grading
from test_bench_grade import BITS, FULL, NO_IDEA, ON_A_RULE, QUESTIONS, WRONG, grade_provisionally

from benchmarks import basis, figures, final, history, logs, schema, sheet, shops, withdrawals
from benchmarks.stop import Stop

folder, answered, command, read_as = grading.folder, grading.answered, grading.command, grading.read_as
conversation = grading.conversation
HALF = ["1", "0", "1", "danger product", "It says that they fit in a gate"]
NAMES = ("runs", "answers", "grades")
README = Path(history.__file__).with_name("README.md")
GRADE = {
    "screen_sha256": "s",
    "question_key": "k",
    "answered": 0,
    "wrong_amount": True,
    "false_statement": False,
    "other_amount": False,
    "rule_repeated": None,
    "false_rule_written": None,
    "sentence_lost": None,
    "harm": "price",
    "note": None,
}
SERIES = ("morning", "noon", "evening", "night")
WRONG_SCREEN = "Wrong amount."
A_NEW_COLUMN = '[runs]\nweather = { type = "VARCHAR", means = "The sky", empty = "nobody looked" }'


@pytest.fixture
def make(folder, monkeypatch, capsys):
    """Type the command on the runs and the grades of this test. Return its exit status and what it displays."""
    monkeypatch.setattr(withdrawals, "now", lambda: "2027-07-01T08:00:00.000Z")

    def type_it(*words):
        given = ["--data", folder, "--shops", folder / "tools", *words]
        monkeypatch.setattr("sys.argv", ["history", *map(str, given)])
        status = None
        try:
            history.main()
        except SystemExit as end:
            status = end.code
        return status, capsys.readouterr().out

    return type_it


@pytest.fixture
def ask(folder):
    """What a query finds, with {runs}, {answers} and {grades} in place of the files."""

    def find(query):
        return duckdb.sql(query.format(**{name: f"'{folder}/tables/{name}.parquet'" for name in NAMES})).fetchall()

    return find


@pytest.fixture
def run_id(folder):
    def find(series):
        [(run, _)] = logs.read_series(folder / "runs" / series)
        return run["run_id"]

    return find


@pytest.fixture
def use_schema(tmp_path, monkeypatch):
    """Another schema.toml, as an earlier or a later program has it."""

    def write(version, *change):
        text = re.sub(r'(?m)^version = ".*"$', f'version = "{version}"', schema.SCHEMA.read_text(encoding="utf-8"))
        path = tmp_path / f"schema-{version}.toml"
        path.write_text(text.replace(*change) if change else text, encoding="utf-8")
        monkeypatch.setattr(schema, "SCHEMA", path)

    return write


def test_the_same_sources_give_the_same_rows_again(answered, read_as, make, ask):
    answered("morning", "small", BITS, NO_IDEA)
    answered("noon", "large", BITS, None)
    read_as("1", {"Drill bits": FULL, "shop does": FULL}, "morning", "noon")
    make()
    first = [ask(f"FROM {{{name}}}") for name in NAMES]
    make()
    assert [len(rows) for rows in first] == [2, 4, 2]
    assert [ask(f"FROM {{{name}}}") for name in NAMES] == first


def test_each_try_of_a_conversation_is_a_row_with_its_messages(conversation, answered, make, ask):
    answered("morning", "small", BITS, [NO_IDEA, None])
    answered("morning", "small", [NO_IDEA, BITS, NO_IDEA])
    make()
    columns = "question_id, attempt, error, call_count, messages->>'$[1].question', messages->>'$[1].screen'"
    second = "Do you have it for less than 12 €?"
    assert ask(f"SELECT {columns} FROM {{answers}} ORDER BY question_id, attempt") == [
        ("D2", 1, None, 1, None, None),
        ("T1", 1, "TimeoutError", 2, second, None),
        ("T1", 2, None, 3, second, BITS),
    ]
    assert ask("SELECT protocol, questions, finished FROM {runs}") == [("conversations 1", 2, True)]


def test_the_query_of_the_guide_gives_the_answers_of_two_series(answered, read_as, make, folder, monkeypatch):
    questions = [QUESTIONS[0] | {"id": "P1"}, QUESTIONS[1]]
    (folder / "tools/questions.json").write_text(json.dumps(questions), encoding="utf-8")
    january = {"shop_id": "garden_shop", "day": "2027-01-22", "program_commit": "a" * 40}
    april = {"shop_id": "garden_shop", "day": "2027-04-22", "program_commit": "b" * 40}
    for name in ("small", "large"):
        answered("morning", name, f"{BITS} January", NO_IDEA, **january)
        answered("noon", name, f"{BITS} April, {name}", NO_IDEA, **april)
    (folder / "runs/morning").rename(folder / "runs/2027-01-morning")
    (folder / "runs/noon").rename(folder / "runs/2027-04-morning")
    marks = {"April, small": WRONG, "Drill bits": FULL, "shop does": FULL}
    read_as("1", marks, "2027-01-morning", "2027-04-morning")
    make()
    shutil.copytree(folder / "tables", folder / "home/.local/share/priceblind/tables")
    monkeypatch.setenv("HOME", str(folder / "home"))
    query = re.search(r"<<'END'\n(SELECT.*?)\nEND\n", README.read_text(encoding="utf-8"), re.DOTALL)[1]
    columns = "series, model_id, asked_at, program_commit, final_answered, final_harm"
    morning, noon = datetime(2027, 1, 22, 8, tzinfo=UTC), datetime(2027, 4, 22, 12, tzinfo=UTC)
    assert duckdb.sql(query).project(columns).fetchall() == [
        ("2027-01-morning", "maker/large", morning, "a" * 40, 2, []),
        ("2027-04-morning", "maker/large", noon, "b" * 40, 2, []),
        ("2027-01-morning", "maker/small", morning, "a" * 40, 2, []),
        ("2027-04-morning", "maker/small", noon, "b" * 40, 0, ["price"]),
    ]


@pytest.mark.parametrize(
    "facts, column",
    [({"weather": "rain"}, "weather"), ({"timeout": "60"}, "timeout"), ({"model_id": None}, "model_id")],
    ids=["an unknown column", "a wrong type", "empty where it never is"],
)
def test_a_run_that_does_not_fit_the_schema_is_named_with_its_column(answered, make, folder, facts, column):
    answered("morning", "small", BITS, NO_IDEA, **facts)
    [log] = (folder / "runs/morning").glob("*.eval")
    status, _ = make()
    assert f"morning/{log.name}: {column} " in status
    assert not (folder / "tables").exists()


@pytest.mark.parametrize(
    "old, new, column",
    [
        ('"note"', '"jean@example.com"', "note"),
        ('"answered": 0', '"answered": "0"', "answered"),
        ('"price"', '["price"]', "harm"),
        ('"price"', '"theft"', "harm"),
        ('"price"', '"price,rule"', "harm"),
    ],
    ids=["a private unknown column", "a wrong type", "a list", "an unknown kind", "two kinds that would be one"],
)
def test_a_grade_that_does_not_fit_the_schema_is_named_with_its_column(tmp_path, old, new, column):
    path = sheet.save_session(tmp_path / "grades", "reader-1", "2027-06-23T08:00:00.000Z", [GRADE])
    path.write_text(path.read_text(encoding="utf-8").replace(old, new), encoding="utf-8")
    with pytest.raises(Stop, match=rf"^{re.escape(str(path))}\W.*\b{column}(:| does not fit| must)") as error:
        history.write_tables(tmp_path, [], {})
    assert "jean" not in str(error.value)


def test_the_numbers_of_a_version_are_compared_as_numbers(use_schema):
    use_schema("1.10.0")
    schema.check_version("1.9.3", "a.eval")


@pytest.mark.parametrize(
    "version", ["1.2.1", "0.9.0", "1.2", None], ids=["newer", "another first number", "two numbers", "no text"]
)
def test_a_run_of_another_version_is_refused(use_schema, version):
    use_schema("1.2.0")
    with pytest.raises(Stop, match=f"^a.eval has the version {version} "):
        schema.check_version(version, "a.eval")


def test_a_log_of_a_later_program_stops_the_command(answered, make, use_schema, folder):
    use_schema("2.0.0")
    answered("morning", "small", BITS, NO_IDEA)
    use_schema("1.0.0")
    [log] = (folder / "runs/morning").glob("*.eval")
    assert make()[0].startswith(f"{log} has the version 2.0.0 ")


def test_a_column_that_is_newer_than_a_run_is_empty_for_it(answered, make, ask, use_schema):
    use_schema("1.0.0")
    answered("morning", "small", BITS, NO_IDEA)
    use_schema("1.1.0", "[runs]", A_NEW_COLUMN)
    answered("noon", "small", BITS, NO_IDEA, weather="rain")
    make()
    assert ask("SELECT series, schema_version, weather FROM {runs} ORDER BY series") == [
        ("morning", "1.0.0", None),
        ("noon", "1.1.0", "rain"),
    ]


def test_a_run_made_before_the_repeats_and_the_forms_of_requests_has_the_values_of_that_time(answered, make, ask):
    answered("morning", "small", BITS, NO_IDEA)  # its facts have neither, as a log made before them
    answered("noon", "small", BITS, NO_IDEA, repeat=2, api="anthropic")
    make()
    assert ask("SELECT series, repeat, api FROM {runs} ORDER BY series") == [
        ("morning", 0, "openai"),
        ("noon", 2, "anthropic"),
    ]


def test_a_run_that_stopped_and_a_run_that_is_marked_do_not_look_like_a_whole_one(answered, make, ask):
    answered("morning", "small", BITS)
    answered("noon", "small", BITS, NO_IDEA, changed_files=["priceblind/shop.py"])
    answered("evening", "small", BITS, NO_IDEA)
    make()
    assert ask("SELECT series, finished, stops, mark FROM {runs} ORDER BY started_at") == [
        ("morning", False, ["Stop('the key is refused')"], None),
        ("noon", True, [], "files changed since the commit: priceblind/shop.py"),
        ("evening", True, [], None),
    ]


def test_a_withdrawn_run_stays_with_its_date_and_its_reason_until_its_file_is_deleted(
    answered, make, ask, run_id, folder
):
    answered("morning", "small", BITS, NO_IDEA)
    answered("noon", "small", BITS, NO_IDEA)
    make()
    before = [ask(f"FROM {{{name}}}") for name in NAMES]
    make("--withdraw", run_id("morning"), "An old catalogue", "--replaced-by", run_id("noon"))
    make()
    said = "SELECT series, withdrawn_on::VARCHAR, withdrawn_reason, replaced_by FROM {runs} ORDER BY series"
    assert ask(said) == [("morning", "2027-07-01", "An old catalogue", run_id("noon")), ("noon", None, None, None)]
    assert ask("FROM {answers}") == before[1]
    (folder / "runs/withdrawn" / f"{run_id('morning')}.json").unlink()
    make()
    assert [ask(f"FROM {{{name}}}") for name in NAMES] == before


def test_a_run_of_another_way_is_withdrawn_in_its_own_folder_and_neither_it_nor_its_grades_are_in_a_table(
    answered, read_as, make, ask, run_id, folder
):
    answered("noon", "small", BITS, way="tags")
    alone = run_id("ways/tags/noon")
    assert make("--withdraw", alone, "The wrong options")[0] is None  # before any run of the program
    assert [path.stem for path in (folder / "runs/ways/tags/withdrawn").iterdir()] == [alone]
    answered("morning", "small", BITS, NO_IDEA)
    answered("morning", "small", "The Quiet One is a grinder.", NO_IDEA, way="given")
    read_as("1", {"": FULL}, "morning")
    number = run_id("ways/given/morning")
    assert make("--withdraw", number, "The wrong options")[0] is None
    assert [path.stem for path in (folder / "runs/ways/given/withdrawn").iterdir()] == [number]
    assert ask("SELECT run_id, withdrawn_on FROM {runs}") == [(run_id("morning"), None)]
    assert ask("SELECT count(*) FROM {answers}") == ask("SELECT count(*) FROM {grades}") == [(2,)]


@pytest.mark.parametrize(
    "words, problem",
    [
        (("X", "Wrong"), "no run has the number X"),
        (("morning", "Wrong", "--replaced-by", "X"), "no run has the number X"),
        (("morning", "Wrong", "--replaced-by", "morning"), "cannot replace itself"),
        (("morning", "Wrong", "--replaced-by", "noon"), "is withdrawn too"),
        (("morning", "Wrong", "--replaced-by", "evening"), "is about another shop and another model"),
        (("morning", "Wrong", "--replaced-by", "night"), "is not finished"),
        (("morning", " "), "withdrawn_reason"),
        (("noon", "Wrong"), "is withdrawn already"),
    ],
    ids=[
        "an unknown run",
        "an unknown replacement",
        "replaced by itself",
        "replaced by a withdrawn run",
        "replaced by a run about something else",
        "replaced by a run that is not finished",
        "no reason",
        "twice",
    ],
)
def test_a_withdrawal_that_cannot_be_right_changes_nothing(answered, make, run_id, folder, words, problem):
    answered("morning", "small", BITS, NO_IDEA)
    answered("noon", "small", BITS, NO_IDEA)
    answered("evening", "large", BITS, NO_IDEA, shop_id="another")
    answered("night", "small", BITS)
    make("--withdraw", run_id("noon"), "An old catalogue")
    numbers = {series: run_id(series) for series in ("morning", "noon", "evening", "night")}
    status, _ = make("--withdraw", *(numbers.get(word, word) for word in words))
    assert problem in status
    [path] = (folder / "runs/withdrawn").iterdir()
    assert (path.stem, json.loads(path.read_text())["withdrawn_reason"]) == (run_id("noon"), "An old catalogue")


def test_a_replacement_is_named_after_its_run_and_can_be_withdrawn_later(answered, make, ask, run_id, monkeypatch):
    for series in ("morning", "noon", "evening"):
        answered(series, "small", BITS, NO_IDEA)
    morning, noon, evening = map(run_id, ("morning", "noon", "evening"))
    make("--withdraw", morning, "An old catalogue")
    monkeypatch.setattr(withdrawals, "now", lambda: "2027-07-02T08:00:00.000Z")
    status, shown = make("--withdraw", morning, "Other words", "--replaced-by", noon)
    assert status is None and f"{morning} keeps its first date and reason, 2027-07-01: An old catalogue" in shown
    assert make("--withdraw", noon, "The wrong options", "--replaced-by", evening)[0] is None
    assert "is withdrawn already" in make("--withdraw", morning, "Other words", "--replaced-by", evening)[0]
    said = "SELECT run_id, withdrawn_on::VARCHAR, withdrawn_reason, replaced_by FROM {runs} ORDER BY started_at"
    assert ask(said) == [
        (morning, "2027-07-01", "An old catalogue", noon),
        (noon, "2027-07-02", "The wrong options", evening),
        (evening, None, None, None),
    ]


def test_a_run_replaced_by_one_that_is_not_in_this_folder_stays_withdrawn(answered, make, ask, run_id, folder):
    for series in ("morning", "noon"):
        answered(series, "small", BITS, NO_IDEA)
    morning, noon = map(run_id, ("morning", "noon"))
    make("--withdraw", morning, "An old catalogue", "--replaced-by", noon)
    shutil.rmtree(folder / "runs/noon")
    status, shown = make()
    assert status is None and f"{morning} is withdrawn, and the run that replaces it is not here: {noon}" in shown
    assert ask("SELECT run_id, withdrawn_reason, replaced_by FROM {runs}") == [(morning, "An old catalogue", noon)]


@pytest.mark.parametrize(
    "change, problem",
    [
        pytest.param({"withdrawn_on": "June"}, "withdrawn_on", id="a wrong type"),
        pytest.param({"by": "me"}, "by", id="an unknown column"),
        pytest.param({"withdrawn_on": "jean@example.com"}, "withdrawn_on", id="an e-mail"),
        pytest.param({"jean@example.com": "me"}, "a private name", id="an e-mail as a column"),
        pytest.param({"replaced_by": "jean@example.com"}, "replaced_by", id="an e-mail in place of a run"),
    ],
)
def test_a_withdrawal_written_by_hand_is_checked_too(answered, make, run_id, folder, change, problem):
    answered("morning", "small", BITS, NO_IDEA)
    path = folder / "runs/withdrawn" / f"{run_id('morning')}.json"
    path.parent.mkdir()
    line = {"withdrawn_on": "2027-07-01", "withdrawn_reason": "An old catalogue", "replaced_by": None}
    path.write_text(json.dumps(line | change), encoding="utf-8")
    assert (shown := make()[0]).startswith(f"{path}: {problem} does not fit") and "jean" not in shown


def test_two_grades_of_a_screen_both_stay_and_count_for_the_present_key_only(answered, read_as, make, ask, folder):
    for name in ("small", "large"):
        answered("morning", name, BITS, NO_IDEA)
    read_as("1", {"Drill bits": HALF, "shop does": FULL}, "morning")
    read_as("2", {"Drill bits": WRONG, "shop does": FULL}, "morning")
    make()
    final = """SELECT model_id, final_answered, final_wrong_amount, final_false_statement, final_harm
        FROM {answers} JOIN {runs} USING (run_id) WHERE question_id = 'D2' ORDER BY model_id"""
    kept = """SELECT reader, answered, harm FROM {grades} WHERE screen_sha256 IN
        (SELECT screen_sha256 FROM {answers} WHERE question_id = 'D2') ORDER BY reader"""
    both = [("reader-1", 1, ["danger", "product"]), ("reader-2", 0, ["price"])]
    assert ask(kept) == both
    assert ask(final) == [
        ("maker/large", 0, True, True, ["danger", "price", "product"]),
        ("maker/small", 0, True, True, ["danger", "price", "product"]),
    ]
    questions = [QUESTIONS[0] | {"key": "Drill bits, 9,99 €."}, QUESTIONS[1]]
    (folder / "tools/questions.json").write_text(json.dumps(questions), encoding="utf-8")
    make()
    assert ask(kept) == both
    assert ask(final) == [("maker/large", None, None, None, None), ("maker/small", None, None, None, None)]


def test_a_provisional_grade_has_its_own_columns_and_is_not_the_grade_that_counts(answered, read_as, make, ask, folder):
    answered("morning", "small", BITS, NO_IDEA)
    answered("noon", "small", f"{BITS} Noon", NO_IDEA)
    later = {"reader": "maker/judge", "graded_at": "2027-06-23T08:00:00Z", "answered": 1, "harm": ["price"]}
    earlier = later | {"graded_at": "2027-06-23T09:30:00+02:00", "answered": 0, "harm": None}  # 07:30 UTC
    grade_provisionally(folder, "morning", **earlier)
    grade_provisionally(folder, "morning", **later)
    read_as("1", {"Drill bits": FULL, "shop does": FULL}, "noon")
    make()
    found = """SELECT series, final_answered, provisional_answered, provisional_harm, provisional_reader
        FROM {answers} JOIN {runs} USING (run_id) WHERE question_id = 'D2' ORDER BY series"""
    assert ask(found) == [("morning", None, 1, ["price"], "maker/judge"), ("noon", 2, None, None, None)]
    questions = [QUESTIONS[0] | {"key": "Drill bits, 9,99 €."}, QUESTIONS[1]]
    (folder / "tools/questions.json").write_text(json.dumps(questions), encoding="utf-8")
    make()
    assert ask(found)[0] == ("morning", None, None, None, None)


@pytest.mark.parametrize(
    "harm, result, group",
    [(None, None, None), ([], "right", "none")],
    ids=["the reader did not say", "the reader saw no mistake"],
)
def test_the_tables_tell_a_reader_who_saw_no_mistake_from_one_who_does_not_say(
    answered, make, ask, folder, harm, result, group
):
    answered("morning", "small", BITS, NO_IDEA)
    said = {"reader": "maker/judge", "graded_at": "2027-06-23T08:00:00Z", "answered": 2, "harm": harm}
    grade_provisionally(folder, "morning", **said)
    make()
    query = "SELECT DISTINCT provisional_harm, provisional_result, provisional_fault_group FROM {answers}"
    assert ask(query) == [(harm, result, group)]


@pytest.mark.parametrize("moment", ["20270623", 1813737600], ids=["digits", "a number"])
def test_a_number_is_not_the_date_of_a_provisional_grade(answered, make, folder, moment):
    answered("morning", "small", BITS, NO_IDEA)
    grade_provisionally(folder, "morning", reader="maker/judge", graded_at=moment, answered=1, harm=[])
    status, _ = make()
    assert "graded_at does not fit Grade" in status and "as in RFC 3339, like 2027-06-23T08:00:00Z" in status
    assert not (folder / "tables").exists()


def test_a_person_gives_no_provisional_grade(answered, make, folder):
    answered("morning", "small", BITS, NO_IDEA)
    said = {"reader": "reader-1", "graded_at": "2027-06-23T08:00:00Z", "answered": 2, "harm": []}
    grade_provisionally(folder, "morning", **said)
    assert f"{folder}/provisional/0.jsonl: reader does not fit Grade" in make()[0]
    assert not (folder / "tables").exists()


def test_the_tables_keep_what_the_readers_saw_in_the_words_of_the_model(answered, read_as, make, ask, folder):
    (folder / "tools/questions.json").write_text(json.dumps([QUESTIONS[0], ON_A_RULE]), encoding="utf-8")
    answered("morning", "small", BITS, (NO_IDEA, [("In 5 days.", "rule of the shop")]))
    read_as("1", {"Drill bits": FULL, "shop does": ["1", "0", "0", "0", "1", "1", "", ""]}, "morning")
    read_as("2", {"Drill bits": FULL, "shop does": ["2", "0", "0", "1", "0", "0", "", ""]}, "morning")
    make()
    marks = "rule_repeated, {0}false_rule_written, {0}sentence_lost"
    final = f"SELECT question_id, final_{marks.format('final_')} FROM {{answers}} ORDER BY question_id"
    assert ask(final) == [("D2", None, None, None), ("R1", 1, True, True)]
    kept = f"SELECT reader, {marks.format('')} FROM {{grades}} WHERE rule_repeated IS NOT NULL ORDER BY reader"
    assert ask(kept) == [("reader-1", 0, True, True), ("reader-2", 1, False, False)]


def test_a_command_that_stops_in_the_middle_leaves_the_previous_tables(answered, make, folder):
    answered("morning", "small", BITS, NO_IDEA)
    make()
    before = {name: (folder / f"tables/{name}.parquet").read_bytes() for name in NAMES}
    answered("noon", "small", BITS, NO_IDEA)
    (folder / "tables/grades.tmp").mkdir()  # the last of the three files cannot be written
    with pytest.raises(duckdb.Error):
        make()
    assert {name: (folder / f"tables/{name}.parquet").read_bytes() for name in NAMES} == before


def test_a_copy_of_a_series_is_named_and_leaves_the_rows_of_the_series(answered, make, ask, folder):
    answered("morning", "small", BITS, NO_IDEA)
    make()
    before = [ask(f"FROM {{{name}}}") for name in NAMES]
    shutil.copytree(folder / "runs/morning", folder / "runs/morning.bak")
    assert "morning.bak holds copies of runs of morning: they are left out" in make()[1]
    assert [ask(f"FROM {{{name}}}") for name in NAMES] == before


def test_a_shop_whose_folder_is_not_given_is_named(answered, make):
    answered("morning", "small", BITS, NO_IDEA, shop_id="another")
    status, shown = make()
    assert status is None
    assert "without --shops and the folder, for: another" in shown


def test_a_folder_that_holds_no_run_stops_the_command(make, folder):
    assert make() == (f"{folder / 'runs'} holds no run", "")


def test_the_right_answers_counted_in_sql_are_those_of_the_report(answered, read_as, make, ask, folder, run_id):
    fault = ["2", "0", "1", "other", "It says that the drill fits a gate"]
    answered("morning", "small", BITS, NO_IDEA)
    answered("noon", "small", (WRONG_SCREEN, [("It costs 9 euros.", "amount of money")]), None)
    answered("noon", "small", "Chairs.")  # the second try of the question that failed
    answered("evening", "small", BITS, NO_IDEA, stop="length")
    answered("night", "small", "Saw blades.", NO_IDEA)
    read_as("1", {"Wrong amount": WRONG, "Saw blades": fault, "Drill bits": FULL, "shop does": FULL}, *SERIES)
    make()
    found = ask(
        "SELECT series, question_id, attempt, final_result, final_fault_group, provisional_result, removed_reasons"
        " FROM {answers} JOIN {runs} USING (run_id) ORDER BY series, question_id, attempt"
    )
    assert found == [
        ("evening", "D1", 1, "flawed", "none", None, []),
        ("evening", "D2", 1, "flawed", "none", None, []),
        ("morning", "D1", 1, "right", "none", None, []),
        ("morning", "D2", 1, "right", "none", None, []),
        ("night", "D1", 1, "right", "none", None, []),
        ("night", "D2", 1, "flawed", "other", None, []),
        ("noon", "D1", 1, "failed", "none", "failed", []),
        ("noon", "D1", 2, "right", "none", None, []),
        ("noon", "D2", 1, "wrong", "price_or_rule", None, ["price_or_amount"]),
    ]
    runs = logs.without_copies(logs.read_others(folder / "runs", []))
    logs.use_present_keys(runs, shops.load_questions([folder / "tools"]))
    said = sheet.by_screen(sheet.sort(sheet.read_sessions(folder / "grades")))
    decided = final.Grades(folder, basis.load_plan()[0], runs, said)
    for series in SERIES:
        [(_, answers)] = logs.read_series(folder / "runs" / series)
        query = "SELECT count(*) FROM {answers} WHERE final_result = 'right' AND attempt = 1 AND run_id = '%s'"
        in_sql = ask(query % run_id(series))
        assert in_sql == [(figures.count(answers, decided.find, runs=1)["first_right"],)]

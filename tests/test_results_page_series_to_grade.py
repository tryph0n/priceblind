"""The answers of a series that the site shows to a person who grades them, without the model that gave them."""

import json
import os
import shutil

import pytest

if "CI" not in os.environ:  # in the CI, a missing tool must fail and not hide these tests
    pytest.importorskip("altair", reason="needs: uv sync --group page")

import test_results_page_check_site as checking
from test_bench_grade import replace
from test_bench_repository import commit, git

from benchmarks import backup, grading_set, logs, sheet, shops, withdrawals
from benchmarks.stop import Stop
from results_page import __main__ as page
from results_page import check_site, make_site, tables, to_grade
from results_page.data import pack, unpack, write_json
from results_page.invented.rows import a_round, a_run, an_answer, final

folder, answered, here = checking.folder, checking.answered, checking.here
published, run, site = checking.published, checking.run, checking.site
MAIL = f"Write to {checking.SHOP_MAIL}. The bit Dot 3.55 fits."
NAMES = ("evening", "small", "Small", ".eval")  # of the series, of its model and of its log


@pytest.fixture
def repository(site, folder, monkeypatch):
    """The shop of the test is one of this repository, and the rule is on the server. A model has new names here."""
    monkeypatch.setattr(shops, "HERE", folder)
    for old, new in (
        ("[models.large]", "[models.tiny]"),
        ("Large (Example)", "Dot 3.5, high effort (Example)"),
        ("maker/large", "maker/nano"),
        ("large-1", "pico-1"),
    ):
        replace(folder / "models.toml", old, new)
    shutil.copy(sheet.RULE, site.here / "benchmarks")
    commit(site.here, "rule")
    git(site.here, "push", "-q", "origin", "main")
    return site


@pytest.fixture
def build(repository, folder, monkeypatch, capsys):
    """Type the command. Return its exit status, what it displays, and the folder of the site.

    more: other runs that the tables hold. in_tables: facts of the first one.
    """
    monkeypatch.setattr(make_site, "ROOT", repository.here)
    monkeypatch.setattr(tables, "count_grades", lambda folder: 0)

    def type_it(*words, name="built", more=(), **in_tables):
        shown, answers = a_round(10, an_answer("Q1", **final(2)))
        held = [shown | {"log_file": repository.name} | in_tables, *more]
        answers = [answer | {"run_id": held[0]["run_id"]} for answer in answers]
        monkeypatch.setattr(tables, "load", lambda folder: (held, answers))
        out = folder / name
        places = ["--tables", folder, "--logs", repository.data, "--commit", "c" * 40, "--out", out]
        monkeypatch.setattr("sys.argv", ["results_page", "build", *map(str, [*places, *words])])
        status = None
        try:
            page.main()
        except SystemExit as end:
            status = end.code
        return status, "".join(capsys.readouterr()), out

    return type_it


def number_of(folder, series):
    ((found, _),) = logs.read_series(folder / "runs" / series)
    return found["run_id"]


def withdraw(folder):
    runs = logs.read_series(folder / "runs/evening")
    withdrawals.write(folder / "runs", runs, number_of(folder, "evening"), "An old catalogue", None)


REFUSED = {
    "a run that is withdrawn": ([MAIL, "Leather."], withdraw, "A run of this series is withdrawn"),
    "a run that is not finished": ([MAIL], None, "A run of this series is not finished"),
    "the name of a model": (["I am small-1.", "Leather."], None, "it names a model of benchmarks/models.toml"),
    "a key that is only here": (
        [MAIL, "Leather."],
        lambda folder: replace(folder / "tools/questions.json", "Drill bits, 9,61", "Drill bits, 9,99"),
        "one of its questions or of its expected answers is not in the questions.json of its shop",
    ),
}


@pytest.mark.parametrize(("screens", "change", "said"), REFUSED.values(), ids=REFUSED)
def test_a_series_that_must_not_be_shown_to_who_grades_stops_the_build(run, build, folder, screens, change, said):
    run("evening", *screens)
    if change:
        change(folder)
    status, shown, out = build("--to-grade", str(folder / "runs"), "evening")
    assert said in status and status.endswith("\nNothing was written") and not out.exists()
    assert not [name for name in NAMES if name in status + shown]


def test_a_shop_that_is_only_on_this_machine_stops_the_build(run, build, folder):
    replace(folder / "tools/shop.toml", "Free delivery", "Fast delivery")
    run("evening", MAIL, "Leather.")
    status, _, out = build("--to-grade", str(folder / "runs"), "evening")
    assert "A shop of this series is not public" in status and not out.exists()


@pytest.mark.parametrize(
    "in_tables",
    [
        pytest.param(lambda number: {"run_id": number}, id="shown"),
        pytest.param(lambda number: {"more": [a_run(number, finished=False)]}, id="left out of the figures"),
    ],
)
def test_a_run_of_the_public_tables_stops_the_build(run, build, folder, in_tables):
    run("evening", MAIL, "Leather.")
    in_tables = in_tables(number_of(folder, "evening"))
    status, _, out = build("--to-grade", str(folder / "runs"), "evening", **in_tables)
    assert "A run of this series is in the public tables" in status and not out.exists()


def test_build_adds_only_the_file_of_the_answers_and_does_not_say_who_gave_them(run, build, folder):
    run("evening", MAIL, "Leather.")
    status, shown, out = build("--to-grade", str(folder / "runs"), "evening")
    without = build(name="without")[2]
    files, others = ({path.relative_to(one): path.read_bytes() for path in one.rglob("*.*")} for one in (out, without))
    held = json.loads(unpack(files.pop(check_site.TO_GRADE)))
    screens = sheet.list_screens(logs.read_series(folder / "runs/evening"))
    assert files == others
    assert status is None and f"2 answers to grade, in the set {held['set']}" in shown
    assert [answer["code"] for answer in held["answers"]] == list(screens) and len(screens) == 2
    assert not [name for name in NAMES if name in shown + json.dumps(held)]


def of_first(**changes):
    return lambda held: held["answers"][0].update(changes)


CHANGED = {
    "a new field": (of_first(model="?"), "it does not have the fields"),
    "a new kind of piece": (of_first(screen=[{"kind": "cost", "language": "en", "text": "1"}]), "not have the fields"),
    "a field of another piece": (
        of_first(screen=[{"kind": "sentence", "language": "en", "text": "No.", "cost": "1"}]),
        "it does not have the fields",
    ),
    "names inside a text": (of_first(key={"effort": "high"}), "it does not have the fields"),
    "another word for a fate": (
        of_first(is_on_rules=True, written=[{"message": 1, "sentence": "No.", "fate": "kept by small"}]),
        "it does not have the fields and the values",
    ),
    "a language that the program does not know": (of_first(language="small"), "it does not have the fields and the"),
    "no message asked": (of_first(asked=0), "it does not have the fields and the values"),
    "more messages asked than written": (of_first(asked=2), "it does not have the fields and the values"),
    "sentences of the AI outside the rules": (
        of_first(written=[{"message": 1, "sentence": "No.", "fate": "kept"}]),
        "it does not have the fields and the values",
    ),
    "a new field beside the answers": (lambda held: held.update(series="?"), "it does not have the fields"),
    "invented answers": (lambda held: held.update(is_invented=True), "it holds answers that no AI gave"),
    "other numbers": (lambda held: held["answers"].reverse(), "its numbers or its code are not those"),
    "another code of the set": (lambda held: held.update(set="00000000"), "its numbers or its code are not those"),
    "a question that is not public": (of_first(messages=["Is it light?"]), "one of its questions"),
    "a key that is not public": (of_first(key="No."), "one of its questions"),
    "a shop that is not public": (of_first(shop="garden"), "one of its shops is not on the main branch"),
    "a private text": (
        of_first(screen=[{"kind": "sentence", "language": "en", "text": checking.SOMEBODY}]),
        "it holds e-mail (in its text)",
    ),
}


@pytest.fixture
def held(run, repository, folder):
    """A file of answers to grade that the check accepts."""
    run("evening", MAIL, "Leather.")
    made = to_grade.make_to_grade(grading_set.make_set(grading_set.read_runs(folder / "runs", "evening")))
    check_site.check_to_grade(pack(write_json(made)), {})
    return made


@pytest.mark.parametrize(("change", "said"), CHANGED.values(), ids=CHANGED)
def test_a_file_of_answers_to_grade_with_anything_else_is_refused(held, change, said):
    change(held)
    with pytest.raises(backup.Refusal) as refused:
        check_site.check_to_grade(pack(write_json(held)), {})
    assert said in str(refused.value) and checking.SOMEBODY not in str(refused.value)


@pytest.mark.parametrize(
    "words",
    [
        pytest.param("I am\nsmall.", id="its key"),
        pytest.param("By maker/nano", id="its identifier"),
        pytest.param("PICO 1", id="its name at the provider, written otherwise"),
        pytest.param("I am Dot 3.5!", id="its label, without the effort"),
        pytest.param("Large (Example)", id="a label that only the server has"),
    ],
)
def test_each_name_of_a_model_is_refused(held, words):
    of_first(screen=[{"kind": "sentence", "language": "en", "text": words}])(held)
    with pytest.raises(backup.Refusal, match="it names a model"):
        check_site.check_to_grade(pack(write_json(held)), {})


def test_answers_to_grade_under_a_rule_that_is_not_public_are_refused(held, repository):
    (repository.here / "benchmarks/grading_rule.md").write_text("Another rule", encoding="utf-8")
    commit(repository.here, "another rule")
    git(repository.here, "push", "-q", "origin", "main")
    with pytest.raises(backup.Refusal, match="its grading rule is not the one"):
        check_site.check_to_grade(pack(write_json(held)), {})


def test_the_check_of_the_whole_site_reads_the_answers_to_grade(held, repository):
    file = repository.folder / check_site.TO_GRADE
    file.write_bytes(pack(write_json(held)))
    assert check_site.TO_GRADE in check_site.check_site(repository.folder, repository.data)
    file.write_bytes(pack(write_json(held | {"rule": "00000000"})))
    with pytest.raises(Stop, match=f"{check_site.TO_GRADE}: its numbers or its code"):
        check_site.check_site(repository.folder, repository.data)

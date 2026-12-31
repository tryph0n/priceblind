import json
import os

import pytest

if "CI" not in os.environ:  # in the CI, a missing tool must fail and not hide these tests
    pytest.importorskip("inspect_ai", reason="needs: uv sync --group bench")

import test_bench_grade as grading
from test_bench_grade import BITS, NO_IDEA, QUESTIONS

from benchmarks import logs, provisional

folder, answered = grading.folder, grading.answered


@pytest.fixture
def keep(folder, monkeypatch, capsys):
    """Type the command on a file with these lines. Return its exit status and what it displays."""

    def type_it(*lines, series="morning", reader="maker/judge-1.5"):
        file = folder / "reader.csv"
        file.write_text("\n".join(lines) + "\n", encoding="utf-8")
        given = ["--reader", reader, "--data", folder, "--shops", folder / "tools"]
        monkeypatch.setattr("sys.argv", ["provisional", series, *map(str, [file, *given])])
        status = None
        try:
            provisional.main()
        except SystemExit as end:
            status = end.code
        return status, capsys.readouterr().out

    return type_it


@pytest.fixture
def find(folder):
    """What the provisional grades say of the answers of a series: {(model, question): (answered, harm, reader)}."""

    def read(series="morning"):
        grades = provisional.load(folder)
        return {
            (run["model"], answer["question_id"]): grade and (grade["answered"], grade["harm"], grade["reader"])
            for run, answers in logs.read_series(folder / "runs" / series)
            for answer in answers
            for grade in [provisional.find(answer, grades)]
        }

    return read


def test_each_line_of_the_reader_grades_the_answer_that_it_names(answered, keep, find):
    answered("morning", "small", BITS, NO_IDEA)
    answered("morning", "large", f"{BITS} Large", "It is 12 €.")
    lines = [
        "shop,model,question,answered,harm,reason",
        "tools,small,D2,2,,",
        'tools,large,D1,0,other price danger,"False, and it can hurt"',
        "tools,large,D2,1,Rule,",
    ]
    status, shown = keep(*lines)
    assert status is None and "3 provisional grades" in shown
    assert "are not kept: reason" in shown and "no line of this file is about D1\n" in shown
    assert find() == {
        ("small", "D2"): (2, [], "maker/judge-1.5"),
        ("small", "D1"): None,
        ("large", "D2"): (1, ["rule"], "maker/judge-1.5"),
        ("large", "D1"): (0, ["danger", "price", "other"], "maker/judge-1.5"),
    }


def test_a_reader_who_does_not_say_the_kinds_of_mistakes_is_not_a_reader_who_saw_none(answered, keep, find):
    answered("morning", "small", BITS, NO_IDEA)
    keep("shop,question,answered", "tools,D1,0")
    assert find()["small", "D1"] == (0, None, "maker/judge-1.5")


def test_a_question_that_was_asked_again_is_graded_on_the_try_that_has_an_answer(answered, keep, find):
    answered("morning", "small", BITS, None)
    answered("morning", "small", NO_IDEA)
    assert keep("shop,question,answered", "tools,D1,1")[0] is None
    assert find()["small", "D1"] == (1, None, "maker/judge-1.5")


def test_a_grade_is_for_the_expected_answer_of_today(answered, keep, folder):
    answered("morning", "small", BITS, NO_IDEA)
    questions = [QUESTIONS[0] | {"key": "Drill bits, 9,99 €."}, QUESTIONS[1]]
    (folder / "tools/questions.json").write_text(json.dumps(questions), encoding="utf-8")
    keep("shop,question,answered", "tools,D2,1")
    assert [key for _, key in provisional.load(folder)] == ["Drill bits, 9,99 €."]


HEAD = "shop,question,answered,harm"


@pytest.mark.parametrize(
    ("lines", "more", "problem"),
    [
        pytest.param(["tools,D9,2,"], {}, "none has question D9", id="a question that the run does not hold"),
        pytest.param(["tools,D1,2,"], {}, "none has question D1", id="a question without an answer"),
        pytest.param(["tools,D2,3,"], {}, "answered does not fit", id="a grade outside the scale"),
        pytest.param(["tools,D2,0,ugly"], {}, "harm does not fit", id="a kind that nobody knows"),
        pytest.param(["cars,D2,2,"], {}, "none has shop cars", id="a run that is not there"),
        pytest.param(["tools,D2,2,"], {"series": "noon"}, "holds no run", id="a series that is not there"),
        pytest.param(["tools,D2,2,"], {"reader": "reader-1"}, "reader does not fit", id="a person"),
        pytest.param(["tools,D2,2,", "tools,D2,1,"], {}, "gives another grade", id="two grades for one answer"),
        pytest.param(["tools,D2,1,price,rule"], {}, "as many cells", id="a comma that moves the cells"),
        pytest.param(["tools,,1,"], {}, "says nothing in question", id="an empty name"),
        pytest.param([], {}, "one line for each answer", id="no grade"),
    ],
)
def test_one_line_that_is_wrong_and_nothing_is_written(answered, keep, folder, lines, more, problem):
    answered("morning", "small", BITS, None)
    good = [] if not lines or "D2" in lines[0] else ["tools,D2,2,"]
    status, _ = keep(HEAD, *good, *lines, **more)
    assert problem in status and status.endswith("\nNothing was written")
    assert not (folder / "provisional").exists()


def test_two_models_in_one_series_are_not_mixed(answered, keep, folder):
    answered("morning", "small", BITS, NO_IDEA)
    answered("morning", "large", BITS, NO_IDEA)
    status, _ = keep(HEAD, "tools,D2,2,")
    assert "2 have shop tools. Add a column: model, way" in status and not (folder / "provisional").exists()

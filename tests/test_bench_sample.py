import os
from collections import Counter

import pytest

if "CI" not in os.environ:  # in the CI, a missing tool must fail and not hide these tests
    pytest.importorskip("inspect_ai", reason="needs: uv sync --group bench")

import test_bench_grade as grading
from test_bench_grade import BITS, NO_IDEA, RULES, replace

from benchmarks import basis, sample, sheet, shops
from benchmarks.stop import Stop

answered = grading.answered
GRADERS = """
[first_test.graders]
sample = 7
models = ["small", "large"]
missed_at_most = 1
differ_at_most = 0
flags_one_in = 3
unflagged = 0
faults_open = 1
near_the_limit = 0
corrections = 1
replacement = "third"
"""


@pytest.fixture
def folder(tmp_path, monkeypatch):
    """The shop and the models of the tests of the report, with a sample of one screen of each model."""
    place = grading.folder.__wrapped__(tmp_path, monkeypatch)
    (place / "advice.toml").write_text(RULES.replace("[month]", f"{GRADERS}[month]"), encoding="utf-8")
    return place


def load(folder, *series):
    plan, _ = basis.load_plan()
    screens = sample.load(folder, series, shops.ShopFolder(folder / "tools"), plan)
    return [answer["screen"] for answer in screens.values()]


def name_screens(models, questions):
    """An answer of each model to each question. Its screen names both."""
    return {
        model: {
            line["id"]: {
                "question_id": line["id"],
                "question_key": "",
                "screen_sha256": f"{model} {line['id']}",
            }
            for line in questions
        }
        for model in models
    }


def test_the_number_gives_the_same_screens_in_the_same_order_everywhere():
    questions = [{"id": name} for name in ("A1", "A2", "A3", "A4")] + [{"id": "R1", "kind": "shop rule"}]
    models = ["one", "two"]
    drawn = sample.draw(20261229, models, questions, name_screens(models, questions))
    assert [answer["screen_sha256"] for answer in drawn.values()] == ["one A4", "one A2", "two A1", "one R1", "two A3"]


def test_each_question_of_the_first_test_is_there_once_with_as_many_of_each_kind_for_each_model():
    questions, rule = shops.ShopFolder(shops.GARDEN).questions, basis.load_plan()[0]["graders"]
    drawn = sample.draw(rule["sample"], rule["models"], questions, name_screens(rule["models"], questions))
    assert {answer["question_id"] for answer in drawn.values()} == {line["id"] for line in questions}
    on_rules = {line["id"] for line in questions if line.get("kind") == "shop rule"}
    shares = Counter(
        (answer["screen_sha256"].split()[0], answer["question_id"] in on_rules) for answer in drawn.values()
    )
    assert shares == {(model, kind): count for model in rule["models"] for kind, count in ((True, 8), (False, 12))}


def test_the_sample_takes_the_first_blind_run_of_each_model_and_the_try_that_came(answered, folder):
    answered("morning", "small", None, "It is not said, small.")
    answered("morning", "small", "Drill bits, small.")
    answered("morning", "large", "Drill bits, large.", "It is not said, large.")
    answered("noon", "small", "Drill bits, later.", "Later.")
    answered("noon", "large", "Drill bits, tags.", "Tags.", way="tags")
    answered("evening", "large", "Drill bits, given.", "Given.", way="given")
    first = load(folder, "morning")
    assert sorted(first) in (
        ["Drill bits, large.", "It is not said, small."],
        ["Drill bits, small.", "It is not said, large."],
    )
    assert load(folder, "noon", "evening", "morning") == first


def test_a_model_that_showed_nothing_leaves_its_question_to_the_next_one(answered, folder):
    answered("morning", "small", "", "")
    answered("morning", "large", BITS, NO_IDEA)
    assert sorted(load(folder, "morning")) == [BITS, NO_IDEA]


@pytest.mark.parametrize(
    "series, change, problem",
    [
        (["noon"], None, "small has an earlier run, in morning"),
        (["night"], None, "needs the first run of small"),
        (["morning"], ("advice.toml", "sample = 7", "sample = 8"), "the block first_test.graders of advice.toml"),
        (["morning"], ("advice.toml", "at_most = 0", "at_most = 1"), "the limits in advice.toml are not those"),
        (["morning"], ("tools/questions.json", "What fits in", "What enters"), "questions that changed"),
    ],
    ids=[
        "an earlier run",
        "a model without a run",
        "another number after the answers",
        "other limits",
        "another question",
    ],
)
def test_no_sample_from_runs_that_somebody_could_choose_or_change(answered, folder, series, change, problem):
    for name in ("morning", "noon"):
        answered(name, "small", BITS, NO_IDEA)
    answered("night", "large", BITS, NO_IDEA)
    if change:
        replace(folder / change[0], *change[1:])
    with pytest.raises(Stop, match=problem):
        load(folder, *series)


@pytest.mark.parametrize(
    "screens, facts, problem",
    [
        ([BITS], {}, "it is not finished"),
        ([BITS, NO_IDEA], {"program_sha256": "0" * 64}, "the code of priceblind/ changed since the run of small"),
    ],
    ids=["a run in progress", "another program"],
)
def test_no_sample_from_runs_that_are_not_one_whole_test(answered, folder, screens, facts, problem):
    answered("morning", "small", BITS, NO_IDEA)
    answered("morning", "large", *screens, **facts)
    with pytest.raises(Stop, match=problem):
        load(folder, "morning")


def test_the_command_goes_on_with_the_screens_that_are_left(answered, folder, monkeypatch, capsys):
    answered("morning", "small", BITS, NO_IDEA)
    answered("morning", "large", BITS, NO_IDEA)
    monkeypatch.setattr(shops, "GARDEN", folder / "tools")
    monkeypatch.setattr("sys.argv", ["sample", "morning", "--data", str(folder)])
    keys = ["1", "", "", "", "q", "1", "", "", ""]
    monkeypatch.setattr("builtins.input", lambda question: keys.pop(0))
    sample.main()
    assert "2 of 2 screens left" in capsys.readouterr().out
    sample.main()
    shown = capsys.readouterr().out
    assert "1 of 2 screens left" in shown and "The sample is graded" in shown
    assert {grade["reader"] for grade in sheet.load_grades(folder / "grades")} == {"reader-1"}


@pytest.mark.parametrize("given", [(), ("morning",)], ids=["in the folder only", "given to the command"])
def test_a_repeat_neither_changes_the_sample_nor_stops_it(answered, folder, given):
    """The name of a series is free: the repeat here is the earliest run, and is not the first run of the sample."""
    answered("noon", "small", BITS, NO_IDEA)
    answered("noon", "large", "Large, bits.", "Large, cash.")
    before = load(folder, "noon")
    answered("morning", "small", "Repeat, bits.", "Repeat, cash.", repeat=1)
    answered("morning", "large", "Repeat, large bits.", "Repeat, large cash.", repeat=1, program_sha256="0" * 64)
    assert load(folder, "noon", *given) == before


def test_a_repeat_given_alone_gives_no_sample_and_says_to_give_its_round(answered, folder):
    answered("morning", "small", BITS, NO_IDEA)
    answered("noon", "small", BITS, NO_IDEA, repeat=1)
    answered("morning", "large", BITS, NO_IDEA)
    answered("noon", "large", BITS, NO_IDEA, repeat=1)
    with pytest.raises(Stop, match="A repeat of small gives no sample: give the series of its round"):
        load(folder, "noon")

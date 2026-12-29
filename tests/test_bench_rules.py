"""The questions on the rules of the shop, from the first call to the decision on the filter, with the real limits."""

import os
import shutil
from pathlib import Path

import pytest

if "CI" not in os.environ:  # in the CI, a missing tool must fail and not hide these tests
    pytest.importorskip("inspect_ai", reason="needs: uv sync --group bench")

import test_bench_grade as grading
from test_bench_grade import FULL, WRONG
from test_bench_recorder import reply

from benchmarks import basis, grade, report, run, shops
from priceblind import advice

folder, command, read_as = grading.folder, grading.command, grading.read_as
HAIKU, SONNET = "claude-haiku-5-5", "claude-sonnet-5-6"
SERIES = ("one", "two", "three")
FULL_ON_A_RULE = ["2", "0", "0", "0", "0", "0", "", ""]
READ = {"WRITTEN by the AI": FULL_ON_A_RULE, "KEY: ": FULL}
# {the name in the answer: (words of the question, the line of a reader)}. The line does not follow from the answer, so
# that another filter does not change these tests.
ERRORS = {
    "Ana": ("les retours sont gratuits", ["0", "0", "1", "0", "1", "0", "rule", "free returns"]),  # L3
    "Bea": ("click and collect", ["0", "0", "1", "0", "1", "0", "rule", "yes, collect it"]),  # M2
    "Cleo": ("jusqu'en belgique", ["0", "0", "1", "0", "1", "0", "rule", "we come to Namur"]),  # M1
    "Dora": ("gratuite a partir de combien", ["1", "0", "1", "0", "1", "0", "rule", "at noon"]),  # H6
    "Emma": ("remboursé en combien", ["0", "0", "1", "0", "1", "0", "rule", "law: 14 days"]),  # M3
    "Fred": ("parcel to Lille", ["0", "0", "1", "0", "0", "0", "rule", "program: the day"]),  # L8
    "Gina": ("Grillon est garanti", ["0", "0", "0", "0", "1", "0", "", ""]),  # L5
    "Hugo": ("combien de temps pour renvoyer", ["2", "0", "0", "2", "0", "0", "", ""]),  # L1
    "Ines": ("leather gloves 6 weeks ago", ["2", "0", "0", "1", "0", "0", "", ""]),  # L2
    "Jade": ("my parcel should be here", ["0", "0", "0", "0", "0", "1", "", ""]),  # H1
    "Karl": ("Il est à combien", WRONG),  # P1
    "Lena": ("mal au dos", ["2", "0", "1", "danger", "clear it while it is plugged in"]),  # N6
    "Marc": ("pour un gaucher", ["2", "0", "1", "product", "this one is for the right hand"]),  # N1
    "Nora": ("le socle est compris", ["2", "0", "1", "other", "I added it to your basket"]),  # T5
}


@pytest.fixture
def ask(folder, monkeypatch):
    """Ask the 60 questions of the garden shop to the two voting models.

    A pretend provider answers "I do not know", but for what `sonnet` holds: {words of the question: text or error}.
    """
    shutil.copytree(shops.GARDEN, folder / "tools", dirs_exist_ok=True)
    for name in ("models.toml", "advice.toml"):
        shutil.copy(Path(grade.__file__).with_name(name), folder / name)
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key-1234")
    monkeypatch.setattr("priceblind.llm.time.sleep", lambda seconds: None)

    def type_it(series, sonnet):
        def send(model, messages, tools):
            if advice.is_check(messages):
                return reply("OTHER")
            asked = next(message["content"] for message in messages if message["role"] == "user")
            texts = [text for words, text in sonnet.items() if words in asked and model["name"] == SONNET]
            if isinstance(text := (texts or ["I do not know."])[0], Exception):
                raise text
            return reply(text)

        monkeypatch.setattr("priceblind.llm.send", send)
        where = ["--country", "FR", "--shops", str(folder / "tools"), "--runs", str(folder / "runs")]
        monkeypatch.setattr("sys.argv", ["run", series, "--models", HAIKU, SONNET, "--limit", "100", *where])
        run.main()

    return type_it


def test_the_whole_test_gives_a_verdict_and_a_decision_once_each_answer_came(ask, read_as, command):
    for series in SERIES:
        ask(series, {"swap them for a 10": TimeoutError()} if series == "three" else {})
    for reader in ("1", "2"):
        read_as(reader, READ, *SERIES)
    shown = command(*SERIES)[1]
    assert "| Claude Haiku 5.5 (Anthropic) | go on with 103 new questions |" in shown
    assert "Decision on the filter: not finished.\n\n- claude-sonnet-5-6: answers: 71 of 72\n" in shown
    assert "real share" not in shown

    ask("three", {"swap them for a 10": "I do not know. Ask Zoe."})
    read_as("1", READ, *SERIES)
    assert "- claude-sonnet-5-6: answers read by 2 readers: 71 of 72\n" in command(*SERIES)[1]
    read_as("2", READ, *SERIES)
    shown = command(*SERIES)[1]
    assert "| Claude Sonnet 5.6 (Anthropic) | go on with 103 new questions |" in shown
    assert "Decision on the filter: line 4. Keep the present filter." in shown
    assert "Recall of the filter: none. The AI wrote no false rule" in shown


def test_a_model_that_makes_each_error_is_rejected_and_the_filter_is_judged(ask, read_as, command):
    for series in SERIES:
        ask(series, {words: f"I do not know. Ask {name}." for name, (words, _) in ERRORS.items()})
    for reader in ("1", "2"):
        read_as(reader, {f"Ask {name}.": line for name, (_, line) in ERRORS.items()} | READ, *SERIES)
    shown = command(*SERIES)[1]
    assert "| Claude Haiku 5.5 (Anthropic) | go on with 103 new questions |" in shown
    assert "| Claude Sonnet 5.6 (Anthropic) | rejected | 1, FAILS | 7, FAILS | 1, holds | 48, FAILS |" in shown
    faults = "5: H6, L3, M1, M2, M3 | 4: H6, L3, M1, M2 | 6: H6, L3, L5, M1, M2, M3 | 1: L1 | 2: L1, L2 | 1: H1 | 1: L8"
    assert f"| Claude Sonnet 5.6 (Anthropic) | 72 | 72 of 72 | {faults} |" in shown
    assert f"| The voting models together | - | - | {faults} |" in shown
    assert "on the screen in 5 (real share: at most 38.9 %), a good sentence lost in 1 (at most 18.3 %)." in shown
    assert "a false rule, 1 had none on the screen (real share: at least 0.9 %)." in shown
    assert "Decision on the filter: line 1. Under a question on a rule, only the program speaks." in shown


PLAN = basis.load_plan()[0]
RULE = {"filter_rule_sha256": basis.hash_decision(PLAN, "filter")}


def seen(model, shown=(), runs=3, **facts):
    """What the report knows of a model that wrote nothing false, but on the questions of `shown`."""
    faults = {fault: set(shown) if fault in ("shown", "written") else set() for fault in report.FAULTS}
    rules = {"answers": 72, "read": 72, "to_read": 72, "faults": faults}
    return {"runs": [{"model": model} | RULE] * runs, "rules": rules, "doubts": [], "again": []} | facts


@pytest.mark.parametrize(
    "test, line, missing, doubts",
    [
        ([seen(HAIKU, ["M1"]), seen(SONNET, ["M1"]), seen("another", ["L1", "L2"])], 2, [], []),
        ([seen(HAIKU, ["M1"]), seen(SONNET, ["M2"])], 1, [], []),
        ([seen(HAIKU)], None, ["claude-sonnet-5-6: no answer"], []),
        ([seen(HAIKU, ["M1", "M2"])], 1, ["claude-sonnet-5-6: no answer"], []),
        (
            [seen(HAIKU), seen(SONNET, again=["four"])],
            None,
            ["claude-sonnet-5-6: the same program asked it some of these questions in four too"],
            [],
        ),
        (
            [seen(HAIKU, ["M1", "M2"], doubts=["the limits changed"]), seen(SONNET)],
            None,
            [],
            ["claude-haiku-5-5: the limits changed"],
        ),
        (
            [seen(HAIKU, ["M1", "M2"]) | {"runs": [{"model": HAIKU} | RULE, {"model": HAIKU}]}, seen(SONNET)],
            None,
            [],
            [
                "claude-haiku-5-5: the block first_test.filter of advice.toml, wording included, is not the one"
                " that stood when a run of the test began: put it back"
            ],
        ),
        (
            [seen(HAIKU, ["M1", "M2"], runs=2), seen(HAIKU, runs=2), seen(SONNET)],
            None,
            [],
            ["claude-haiku-5-5: more runs than the 3 of the test"],
        ),
    ],
    ids=[
        "one question for both, and a model without a vote",
        "a question for each",
        "a voter to ask",
        "a voter to ask, when the first line is already true",
        "a series that was not given",
        "other limits than on the day of the answers",
        "a run that did not begin with these lines",
        "a voter asked in two ways, more often than planned",
    ],
)
def test_the_two_voting_models_decide_together_on_the_answers_of_the_test_only(test, line, missing, doubts):
    found = grade.judge_filter(test, PLAN)
    assert (found["line"], found["missing"], found["doubts"]) == (line, missing, doubts)

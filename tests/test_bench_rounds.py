import json
import os
from types import SimpleNamespace

import pytest

if "CI" not in os.environ:  # in the CI, a missing tool must fail and not hide these tests
    pytest.importorskip("inspect_ai", reason="needs: uv sync --group bench")

from test_bench_graders import line_of_a_reply
from test_bench_trust import show

from benchmarks import rounds
from benchmarks.stop import Stop

RULE = {"corrections": 1, "replacement": "third"}
ON_RULES, ON_OTHERS = show("r1 r2", "rule"), show("o1 o2", "price")
NEW_RULES = show("r3 r4", "rule")
SAMPLE = show("s1 s2")
PASSED = {"failed": [], "to_correct": False, "refused": []}
FAILED = {"failed": ["rules"], "to_correct": True, "refused": []}
HASTY = {"failed": ["second"], "to_correct": True, "refused": []}
REFUSED = {"failed": ["rules"], "to_correct": False, "refused": ["rules"]}


def describe(names="first second", prompt="prompt", planted=None, shop="shop"):
    """What the command sees today. names: the graders, each one with its own hash."""
    return rounds.describe(pair(names, prompt), shop, ON_RULES | ON_OTHERS if planted is None else planted)


def pair(names="first second", prompt="prompt"):
    return [SimpleNamespace(name=name, sha256=f"{name}-1", instructions_sha256=prompt) for name in names.split()]


def start(data, today, replied="", verdict=None):
    """A command that begins this round: these graders reply, then the planted answers get this verdict."""
    kept = rounds.Rounds(data, today, RULE)
    kept.save()
    for grader in pair(replied):
        kept.note_reply(grader)
    if verdict:
        kept.settle("planted", lambda is_corrected: verdict)
    return kept


def fail(data, verdict=FAILED):
    with pytest.raises(Stop, match="The graders cannot be trusted yet"):
        start(data, describe(), "first second", verdict)


def change(name, **changes):
    """The planted answers, with this one changed."""
    planted = ON_RULES | ON_OTHERS
    return describe(planted=planted | {name: planted[name] | changes})


CHANGES = {
    "the shop": describe(shop="another shop"),
    "a grader, its model or its options": describe("first other"),
    "the prompt or the rule": describe(prompt="another prompt"),
    "a screen": change("r1", screen_sha256="another screen"),
    "a key": change("r1", question_key="another key"),
    "a fault": change("r1", planted_harm="danger"),
}


@pytest.mark.parametrize("what", CHANGES)
def test_a_change_after_the_graders_replied_stops_and_says_its_kind(tmp_path, what):
    start(tmp_path, describe(), "first second")
    said = what if what in rounds.WORDS.values() or what == "the shop" else "the planted answers"
    with pytest.raises(Stop, match=f"this changed: {said}.*Put it back"):
        rounds.Rounds(tmp_path, CHANGES[what], RULE)
    assert not rounds.Rounds(tmp_path, describe(), RULE).is_new_correction


@pytest.mark.parametrize("what", CHANGES)
def test_before_a_reply_a_round_is_written_again(tmp_path, what):
    start(tmp_path, describe())
    assert len(start(tmp_path, CHANGES[what]).rounds) == 1


def test_after_the_reply_of_one_grader_only_a_grader_can_change(tmp_path):
    start(tmp_path, describe(), "first")
    for names in ("first other", "first third"):
        start(tmp_path, describe(names))
        with pytest.raises(Stop, match=r"this changed: .*the planted answers"):
            rounds.Rounds(tmp_path, describe(names, planted=NEW_RULES | ON_OTHERS), RULE)


PROMPT = "a corrected prompt or rule, or third in the place of one grader"
ANSWERS = "2 new planted answers for the block `rules`"
THIRD = "third in the place of second"


@pytest.mark.parametrize(
    "verdict, today, needs",
    [
        (FAILED, describe(), [PROMPT, ANSWERS]),
        (FAILED, change("r1", question_key="another key"), [PROMPT, ANSWERS]),
        (FAILED, describe(planted=NEW_RULES | ON_OTHERS), [PROMPT]),
        (FAILED, describe(prompt="new"), [ANSWERS]),
        (
            FAILED,
            describe("first third", planted={f"new {name}": one for name, one in ON_RULES.items()} | ON_OTHERS),
            [ANSWERS],
        ),
        (FAILED, describe(prompt="new", planted=show("r2 r3", "rule") | ON_OTHERS), [ANSWERS]),
        (FAILED, describe("first other", planted=NEW_RULES | ON_OTHERS), [PROMPT]),
        (FAILED, describe("first third", prompt="new", planted=NEW_RULES | ON_OTHERS), [PROMPT]),
        (
            FAILED,
            describe(prompt="new", planted=NEW_RULES | show("o1 o3", "price")),
            ["the planted answers of the block `others` as they were"],
        ),
        (FAILED, describe(prompt="new", planted=NEW_RULES | ON_OTHERS, shop="new"), ["the same shop as before"]),
        (HASTY, describe(prompt="new"), [THIRD]),
        (HASTY, describe("third second"), [THIRD]),
        (
            HASTY,
            describe("first third", planted=NEW_RULES | ON_OTHERS),
            ["the planted answers of the block `rules` as they were"],
        ),
        (FAILED, describe(prompt="new", planted=NEW_RULES | ON_OTHERS), []),
        (FAILED, describe("first third", planted=NEW_RULES | ON_OTHERS), []),
        (HASTY, describe("first third"), []),
    ],
    ids=[
        "nothing changed",
        "another key",
        "new answers only",
        "a new prompt only",
        "the same answers under new names",
        "one old answer",
        "a grader that nobody chose before",
        "a prompt and a grader",
        "easier answers in the block that passed",
        "another shop",
        "false alarms, and a new prompt",
        "false alarms, and the other grader replaced",
        "false alarms, and new answers",
        "ready, with a prompt",
        "ready, with a grader",
        "ready, after false alarms",
    ],
)
def test_the_second_round_says_all_that_it_still_needs(tmp_path, verdict, today, needs):
    fail(tmp_path, verdict)
    if not needs:
        assert rounds.Rounds(tmp_path, today, RULE).is_new_correction
        return
    with pytest.raises(Stop) as stop:
        rounds.Rounds(tmp_path, today, RULE)
    said = str(stop.value).partition("It still needs:\n")[2].splitlines()
    assert said[-1] == "Then add --correct" and len(said) == len(needs) + 1
    assert all(line.startswith(f"- {need}") for line, need in zip(said, needs, strict=False))


def test_no_other_lot_when_the_new_grader_has_not_replied_and_no_third_round(tmp_path):
    fail(tmp_path)
    second = describe("first third", planted=NEW_RULES | ON_OTHERS)
    third = describe("first third", planted=show("r5 r6", "rule") | ON_OTHERS)
    start(tmp_path, second, "first")
    with pytest.raises(Stop, match="this changed: the planted answers"):
        rounds.Rounds(tmp_path, third, RULE)
    asked = []
    kept = start(tmp_path, second, "third")
    kept.settle("planted", lambda is_corrected: asked.append(is_corrected) or REFUSED)
    assert asked == [True] and not kept.is_new_correction
    with pytest.raises(Stop, match="this changed: the planted answers"):
        rounds.Rounds(tmp_path, third, RULE)


def test_a_verdict_is_given_once(tmp_path):
    start(tmp_path, describe(), "first second", REFUSED)
    assert start(tmp_path, describe(), verdict=PASSED).last["verdicts"] == {"planted": REFUSED}


@pytest.mark.parametrize("changed", ["question_key", "screen_sha256"])
def test_the_sample_that_the_graders_began_cannot_change(tmp_path, changed):
    start(tmp_path, describe()).fix_sample(SAMPLE)
    kept = rounds.Rounds(tmp_path, describe(), RULE)
    kept.check_sample(SAMPLE)
    with pytest.raises(Stop, match="The sample, or a key of its questions, changed"):
        kept.check_sample(SAMPLE | {"s1": SAMPLE["s1"] | {changed: "another one"}})


def test_without_its_file_no_round_begins_again_over_the_replies(tmp_path):
    (tmp_path / "graders").mkdir()
    (tmp_path / "graders/2027-07-01-first.jsonl").write_bytes(line_of_a_reply("e" * 64, planted="entry-7"))
    with pytest.raises(Stop, match=r"rounds.json is not there. Put it back"):
        rounds.Rounds(tmp_path, describe(), RULE)


def test_a_round_that_cannot_be_written_stops_the_command(tmp_path):
    (tmp_path / "graders").write_text("a file in the place of the folder", encoding="utf-8")
    with pytest.raises(Stop, match="cannot be written, so nothing more is asked"):
        start(tmp_path, describe())


def test_the_file_of_the_rounds_holds_no_text_of_the_shop(tmp_path):
    planted = {"r1": ON_RULES["r1"] | {"question_key": "Write to shop@example.com"}}
    start(tmp_path, describe(planted=planted))
    content = (tmp_path / "graders/rounds.json").read_text(encoding="utf-8")
    assert "shop@example.com" not in content and json.loads(content)["rounds"][0]["planted"][0][0] == "r1"

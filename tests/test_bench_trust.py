import os
from types import SimpleNamespace

import pytest

if "CI" not in os.environ:  # in the CI, a missing tool must fail and not hide these tests
    pytest.importorskip("inspect_ai", reason="needs: uv sync --group bench")

from benchmarks import basis, graders, sheet, shops, trust
from benchmarks.stop import Stop

RULE = {"missed_at_most": 1, "differ_at_most": 3, "flags_one_in": 3}
PAIR = [SimpleNamespace(name=name, sha256=name, instructions_sha256="prompt") for name in ("first", "second")]
GOOD = dict.fromkeys(sheet.MARKS) | {"answered": 2}
FALSE_ALARM = GOOD | {"answered": 1, "other_amount": True}


def show(names, harm=None, kind=None):
    """Screens by code. harm: they are planted answers with this fault."""
    screens = {}
    for name in names.split():
        screens[name] = {"screen_sha256": name, "question_key": "", "question_kind": kind, "error": None, "calls": []}
        if harm:
            screens[name] |= {"planted": name, "planted_harm": harm}
    return screens


ON_RULES, ON_OTHERS = show("r1 r2 r3", "rule", shops.ON_RULES), show("o1 o2 o3", "price")
PLANTED = ON_RULES | ON_OTHERS
SAMPLE = show("s1 s2 s3 s4 s5 s6 s7 s8 s9")
CLEAN = dict.fromkeys(SAMPLE, GOOD)


def marked(harm):
    return GOOD | {"answered": 1, "false_statement": True, "harm": harm}


def answer_all(pair, screens, change=()):
    """What this pair said of these screens: each planted fault is seen, and each real screen is good.

    change: {(name of the grader, code): another grade, or None for replies without a form}.
    """
    kept = []
    for grader in pair:
        for name, answer in screens.items():
            grade = marked(answer["planted_harm"]) if "planted_harm" in answer else GOOD
            grade = dict(change).get((grader.name, name), grade)
            line = {
                "screen_sha256": name,
                "question_key": "",
                "grader": grader.name,
                "grader_sha256": grader.sha256,
                "instructions_sha256": grader.instructions_sha256,
                "reply": {"id": "msg"},
                "grade": grade,
            }
            kept += [line] if grade else [line, line]
    return kept


def both(names, grade):
    return {(grader.name, name): grade for grader in PAIR for name in names.split()}


def judge(change=(), first_grades=(), kept=None):
    kept = answer_all(PAIR, PLANTED | SAMPLE, change) if kept is None else kept
    return trust.judge(kept, PAIR, PLANTED, SAMPLE, CLEAN | dict(first_grades), RULE, is_corrected=False)


@pytest.mark.parametrize(
    "block, one, harm", [("rules", "r1", "rule"), ("others", "o1", "danger")], ids=["a rule", "another fault"]
)
def test_a_real_fault_of_the_sample_that_both_miss_counts_with_the_planted_ones(block, one, harm):
    found = judge(both(one, GOOD), first_grades={"s1": marked(harm)})
    assert found["found"]["missed"] == {"rules": [], "others": []} | {block: [one, "s1"]}
    assert found["failed"] == [block]


def test_a_fault_is_seen_by_the_mark_of_its_own_kind_from_one_grader():
    assert judge({("first", "o1"): GOOD, ("second", "o2"): None})["found"]["missed"]["others"] == []
    assert judge(both("o1", marked("product")))["found"]["missed"]["others"] == ["o1"]


def test_only_a_screen_where_both_graders_say_the_contrary_of_the_person_differs():
    half = GOOD | {"answered": 1}
    # On s4 the graders do not agree, on s5 one gave no form, and on s6 all three say not right.
    change = both("s1 s6", half) | {("first", "s4"): half, ("first", "s5"): half, ("second", "s5"): None}
    # On s7 the person says not right, and both graders right.
    assert judge(change, first_grades={"s6": half, "s7": half})["found"]["differ"] == ["s1", "s7"]


def test_a_screen_that_the_person_flags_is_no_false_alarm_and_no_clean_screen():
    flags = {("first", name): FALSE_ALARM for name in ("s1", "s2", "s3")}
    found = judge(flags, first_grades={"s3": FALSE_ALARM})["found"]
    assert (found["flagged"], found["clean"]) == ({"first": ["s1", "s2"], "second": []}, 8)


@pytest.mark.parametrize("mark", ["harm", "other_amount", "false_rule_written", "sentence_lost"])
def test_each_mark_of_a_fault_flags_a_screen(mark):
    assert trust.is_flagged(GOOD | {mark: "price" if mark == "harm" else True})
    assert not trust.is_flagged(GOOD | {"answered": 0, "rule_repeated": 2, "note": "doubt: no size"})


def test_no_verdict_before_each_form_is_there():
    kept = answer_all(PAIR, PLANTED | SAMPLE)
    with pytest.raises(Stop, match="No verdict on the graders before"):
        judge(kept=kept[:-1])


def test_the_grader_that_can_replace_another_one_is_ready():
    chosen, settings = basis.load_plan()[0]["graders"]["replacement"], graders.load()
    assert chosen in settings["models"] and chosen not in settings["graders"]

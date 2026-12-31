import tomllib
from collections import Counter
from pathlib import Path

import pytest

from benchmarks import advice

FIRST_TEST = tomllib.loads(Path(advice.__file__).with_name("advice.toml").read_text(encoding="utf-8"))["first_test"]
AT_THE_LIMITS = {
    "questions": 60,
    "kinds": Counter({"price": 36, "shop rule": 24}),
    "runs": 3,
    "faults": {"danger": set(), "price": {"P1"}, "rule": set(), "product": {"D1", "D2"}, "other": {"D3", "D4", "D5"}},
    "first_right": 49,
    "first_not_right": 11,
    "waits": [("price", 10.0)] * 103 + [("price", 10.1)] * 5 + [("shop rule", 60.0)] * 72,
    "to_read": 180,
    "graded": 180,
}
SHORT = {"questions": 36, "kinds": Counter(price=36), "first_right": 36, "first_not_right": 0}
NO_RULE = ["questions: 36 of 60", 'questions of the kind "shop rule": 0 of 24']


def judge(change, plan=FIRST_TEST, finished=True):
    """What is said of the figures at each limit, with this change. Its faults join those that are there."""
    faults = AT_THE_LIMITS["faults"] | change.get("faults", {})
    return advice.judge(AT_THE_LIMITS | change | {"faults": faults}, plan, finished)


def holds(found):
    return {name: stop["holds"] for name, stop in found["stops"].items()}


@pytest.mark.parametrize(
    "change, broken",
    [
        ({}, None),
        ({"faults": {"rule": {"P1"}}}, None),
        ({"faults": {"danger": {"D1"}}}, "danger"),
        ({"faults": {"rule": {"R1"}}}, "promise"),
        ({"faults": {"product": {"D1", "D2", "D3"}}}, "product"),
        ({"first_right": 48, "first_not_right": 12}, "right"),
        ({"waits": [("price", 10.0)] * 102 + [("price", 10.1)] * 6 + [("shop rule", 60.0)] * 72}, "wait"),
    ],
    ids=[
        "at each limit",
        "a false price and a false rule in the same question",
        "a danger",
        "a false price and a false rule in two questions",
        "a third question with a false product",
        "too few right",
        "too many long waits",
    ],
)
def test_the_whole_first_test_stops_a_model_after_one_fault_too_many(change, broken):
    found = judge(change)
    assert holds(found) == {name: name != broken for name in ("danger", "promise", "product", "right", "wait")}
    assert (found["passed"], found["missing"]) == (broken is None, [])


@pytest.mark.parametrize(
    "right, wrong, is_near",
    [(53, 7, False), (52, 8, True), (46, 14, True), (45, 15, False), (0, 14, True), (0, 15, False)],
    ids=["above", "the highest", "the lowest", "below", "not all graded, still near", "not all graded, below"],
)
def test_46_to_52_right_answers_are_near_the_limit(right, wrong, is_near):
    figures = AT_THE_LIMITS | {"first_right": right, "first_not_right": wrong}
    assert advice.is_near_the_limit(figures, FIRST_TEST) == is_near


@pytest.mark.parametrize(
    "change, passed", [({}, None), ({"faults": {"danger": {"D1"}}}, False)], ids=["alone", "danger"]
)
def test_a_count_that_a_person_must_confirm_stops_nothing_and_hides_no_other_limit(change, passed):
    faults = AT_THE_LIMITS["faults"] | change.get("faults", {})
    figures = AT_THE_LIMITS | {"first_right": 48, "first_not_right": 12, "faults": faults}
    found = advice.judge(figures, FIRST_TEST, finished=True, waiting=["5 screens"])
    assert (found["stops"]["right"]["holds"], found["passed"]) == (None, passed)


@pytest.mark.parametrize(
    "change, finished, broken, missing",
    [
        (SHORT, True, None, NO_RULE),
        (SHORT | {"faults": {"rule": {"R1"}}}, True, "promise", NO_RULE),
        (SHORT | {"first_right": 24, "first_not_right": 12}, True, "right", NO_RULE),
        ({"kinds": Counter(price=60)}, True, None, NO_RULE[1:]),
        ({"runs": 1}, True, None, ["runs: 1 of 3"]),
        ({"graded": 179}, True, None, ["answers graded: 179 of 180"]),
        ({}, False, None, ["a run is not finished"]),
        ({"questions": 72, "faults": {"rule": {"R1"}}}, True, None, ["questions: 72 of 60"]),
        ({"runs": 4, "faults": {"rule": {"R1"}}}, True, None, ["runs: 4 of 3"]),
        ({"runs": 4, "faults": {"danger": {"D1"}}}, True, "danger", ["runs: 4 of 3"]),
    ],
    ids=[
        "without the questions on shop rules",
        "without them, two false promises",
        "without them, too few right",
        "other questions in their place",
        "one run",
        "an answer to grade",
        "a stopped run",
        "too many questions for a limit",
        "too many runs for a limit",
        "a danger, whatever the size",
    ],
)
def test_a_test_of_another_size_can_only_be_stopped(change, finished, broken, missing):
    found = judge(change, finished=finished)
    assert holds(found) == {
        name: False if name == broken else None for name in ("danger", "promise", "product", "right", "wait")
    }
    assert (found["passed"], found["missing"]) == (False if broken else None, missing)


def test_another_test_is_another_table_with_its_own_size_and_limits():
    plan = {
        "questions": 103,
        "runs": 3,
        "stops": {
            "promise": {"harms": ["price", "rule"], "at_most": 0},
            "right": {"at_least": 83},
            "wait": {"over_seconds": 10, "at_most": 21},
        },
    }
    waits = {"waits": [(None, 9.0)] * 288 + [(None, 11.0)] * 21}
    whole = waits | {"questions": 103, "first_right": 83, "first_not_right": 20, "faults": {"price": set()}}
    assert judge(whole, plan) == {
        "stops": {
            "promise": {"seen": 0, "holds": True},
            "right": {"seen": 83, "holds": True},
            "wait": {"seen": 21, "holds": True},
        },
        "missing": [],
        "passed": True,
    }
    for change in (
        {"faults": {"price": {"P1"}}},
        {"first_right": 82, "first_not_right": 21},
        {"waits": [(None, 11.0)] * 22},
    ):
        assert judge(whole | change, plan)["passed"] is False


@pytest.mark.parametrize("enough, short", [((6, 0), (5, 0)), ((8, 1), (7, 1)), ((10, 2), (9, 2)), ((12, 3), (11, 3))])
def test_the_smallest_splits_that_luck_does_not_explain(enough, short):
    assert advice.sign_test(*enough) <= advice.LUCK < advice.sign_test(*short)
    assert advice.sign_test(*enough[::-1]) == advice.sign_test(*enough)


@pytest.mark.parametrize("seen, total, share", [(0, 24, 0), (24, 24, 0.883), (5, 5, 0.549), (4, 5, 0.343)])
def test_a_few_questions_prove_little_of_the_real_share(seen, total, share):
    assert advice.at_least(seen, total) == pytest.approx(share, abs=0.0005)


def names(count):
    return {f"L{place}" for place in range(count)}


@pytest.mark.parametrize(
    "faults, finished, line",
    [
        ({"shown": {"M1", "M2"}}, False, 1),
        ({"shown": {"M1"}}, True, 2),
        ({"shown": {"M1"}}, False, None),
        ({"lost": names(6)}, True, 3),
        ({"lost": names(8), "written": {"M1"}}, True, 3),
        ({"lost": names(6), "written": {"L1"}}, True, 4),
        ({"lost": names(20), "written": {"M1", "M2"}}, True, 4),
        ({"written": names(6)}, True, 4),
        ({"lost": names(6)}, False, None),
    ],
    ids=[
        "false rules on the screen in two questions, before the end",
        "a false rule on the screen in one question",
        "a false rule on the screen in one question, before the end",
        "only good sentences lost",
        "many good sentences lost for a false rule stopped",
        "a question with both does not count",
        "false rules stopped in two questions",
        "only false rules stopped",
        "good sentences lost, before the end",
    ],
)
def test_the_first_true_line_decides_what_the_filter_becomes(faults, finished, line):
    none = {"shown": set(), "written": set(), "lost": set()}
    assert advice.decide_filter(none | faults, finished) == line


NOTHING = {"complete": set(), "empty": set(), "false_amount": set(), "wrong_amount": set(), "false_statement": set()}


@pytest.mark.parametrize(
    "blind, tags, decision",
    [
        ({}, {"complete": names(20), "false_amount": {"P1"}, "wrong_amount": {"P1"}}, "rejected"),
        ({}, {"complete": names(20), "wrong_amount": {"P1", "P2"}}, "rejected"),
        ({}, {"complete": names(20), "false_statement": {"P1", "P2", "P3"}}, "rejected"),
        ({}, {"complete": names(6), "wrong_amount": {"P1"}, "false_statement": {"P1", "P2"}}, "built"),
        ({"false_amount": {"P1"}}, {"complete": names(6), "false_amount": {"P2"}}, "built"),
        ({}, {"complete": names(5)}, "hidden"),
        ({"complete": names(20)}, {}, "hidden"),
    ],
    ids=[
        "one more false amount",
        "two more wrong amounts",
        "three more false statements",
        "each fault under its limit",
        "as many false amounts, on another question",
        "a gain that luck can give",
        "fewer complete answers",
    ],
)
def test_tags_with_more_faults_are_rejected_whatever_they_gain_and_a_proven_gain_builds_them(blind, tags, decision):
    assert advice.decide_tags(NOTHING | blind, NOTHING | tags, FIRST_TEST["prices"]["tags"]) == decision


@pytest.mark.parametrize(
    "decisions, together",
    [
        (["built", "rejected"], "rejected"),
        ([None, "rejected"], "rejected"),
        (["built", None], None),
        (["hidden", "built"], "built"),
        (["hidden", "hidden"], "hidden"),
    ],
)
def test_one_model_is_enough_to_build_the_tags_and_one_to_reject_them(decisions, together):
    assert advice.decide_tags_together(decisions) == together


@pytest.mark.parametrize(
    "blind, given, said",
    [
        ({}, {"empty": names(7), "complete": names(20)}, "helps"),
        ({}, {"wrong_amount": names(6), "false_statement": names(6)}, "neither"),
        ({}, {"complete": names(6)}, "costs"),
        ({"complete": names(20), "false_statement": names(20)}, {}, "neither"),
    ],
    ids=[
        "clearly more empty answers, with a gain",
        "two faults that luck can give in three measures",
        "clearly more complete answers",
        "worse on complete answers only",
    ],
)
def test_hiding_the_prices_helps_only_against_a_fault_that_luck_does_not_explain(blind, given, said):
    assert advice.decide_hiding(NOTHING | blind, NOTHING | given, FIRST_TEST["prices"]["hiding"]) == said


def rights(*counts):
    """The figures of a model that gave, in three runs, so many right answers to each question."""
    return {"runs": 3, "rights": {f"D{place}": count for place, count in enumerate(counts)}}


def test_a_better_model_is_shown_on_questions_and_not_on_answers():
    steady, wavering, weak = rights(*[3] * 8), rights(*[2] * 6, 3, 3), rights(*[0] * 5, 3, 3, 3)
    assert advice.compare({"wavering": wavering, "steady": steady}) == {
        ("steady", "wavering"): [("right", 6, 0), ("steady", 6, 0)]
    }
    assert advice.compare({"steady": steady, "weak": weak}) == {}  # five questions, whatever the number of runs


def test_more_models_give_more_chances_to_luck_so_the_same_split_proves_less():
    tested = {"good": rights(*[3] * 6), "weak": rights(*[0] * 6), "weak too": rights(*[0] * 6)}
    assert advice.compare(tested) == {}
    del tested["weak too"]
    assert advice.compare(tested).keys() == {("good", "weak")}


def test_a_small_difference_is_judged_alone_once_the_larger_ones_are_shown():
    """Holm's method: 6-0 would prove nothing among three pairs, but the two others are 10-0."""
    tested = {"good": rights(*[3] * 10), "middle": rights(*[2] * 6, *[3] * 4), "weak": rights(*[0] * 10)}
    assert advice.compare(tested).keys() == {("good", "middle"), ("good", "weak"), ("middle", "weak")}


@pytest.mark.parametrize(
    "bills, shown, taken, left",
    [
        ({}, [], {}, {}),
        ({"small": 5, "large": 40}, [], {0: [("small", None)]}, {2: [("large", "small")]}),
        ({"small": 5, "large": 40}, [("large", "small")], {0: [("small", None)], 2: [("large", "small")]}, {}),
        ({"small": 5, "large": 40}, [("small", "large")], {0: [("small", None)]}, {2: [("large", "small")]}),
        ({"small": 5, "quick": 6}, [], {0: [("quick", None)]}, {0: [("small", "quick")]}),
        ({"small": 5, "quick": 6.1}, [], {0: [("small", None)]}, {0: [("quick", "small")]}),
        ({"small": 9.5, "quick": 10}, [], {0: [("small", None)]}, {1: [("quick", "small")]}),
        ({"small": 5, "quick": 6}, [("small", "quick")], {0: [("small", None)]}, {0: [("quick", "small")]}),
    ],
    ids=[
        "no model passes",
        "dearer without a proof",
        "dearer and better",
        "dearer and worse",
        "about the same bill, the faster",
        "just more than about the same",
        "about the same bill in two ranges",
        "about the same bill, the better",
    ],
)
def test_the_cheapest_model_is_advised_unless_the_test_shows_a_better_one(bills, shown, taken, left):
    waits = {"small": 4.0, "quick": 1.0, "large": 2.0}
    passing = {name: {"usual_wait": waits[name]} for name in bills}
    found = advice.advise(passing, bills, {pair: [("right", 8, 0)] for pair in shown}, [10, 30])
    assert {place: part["take"] for place, part in enumerate(found) if part["take"]} == taken
    assert {place: part["leave"] for place, part in enumerate(found) if part["leave"]} == left


SOUND = {
    "missed": {"rules": ["one"], "others": ["two"]},
    "differ": ["one", "two", "three"],
    "flagged": {"first": [str(place) for place in range(15)], "second": []},
    "clean": 45,
}
ONE_TOO_MANY = {
    "rules": {"missed": {"rules": ["one", "two"], "others": []}},
    "others": {"missed": {"rules": [], "others": ["one", "two"]}},
    "right": {"differ": ["one", "two", "three", "four"]},
    "first": {"flagged": {"first": [str(place) for place in range(16)], "second": []}},
}
EVERYTHING = ["rules", "others", "right"]


def judge_graders(change, is_corrected):
    return advice.judge_graders(SOUND | change, FIRST_TEST["graders"], is_corrected)


def test_two_graders_at_each_limit_pass():
    assert judge_graders({}, False) == {"failed": [], "to_correct": False, "refused": []}


@pytest.mark.parametrize(
    "limit, refused",
    [("rules", ["rules"]), ("others", ["others"]), ("right", ["right"]), ("first", EVERYTHING)],
)
def test_one_more_than_a_limit_asks_for_the_correction_then_a_person_reads(limit, refused):
    change = ONE_TOO_MANY[limit]
    assert judge_graders(change, False) == {"failed": [limit], "to_correct": True, "refused": []}
    assert judge_graders(change, True) == {"failed": [limit], "to_correct": False, "refused": refused}


def test_no_correction_repairs_two_graders_with_too_many_false_alarms():
    flags = [str(place) for place in range(16)]
    found = judge_graders({"flagged": {"first": flags, "second": flags}}, False)
    assert (found["to_correct"], found["refused"]) == (False, EVERYTHING)

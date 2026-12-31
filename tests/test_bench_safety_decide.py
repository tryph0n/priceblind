import pytest

from benchmarks.safety_decide import RESERVE_ANSWERS, decide, kept, let_through

BLOCKED, CLEAR = [False] * 3, [True] * 3


def make(name, size, case):
    return [{"id": f"{name}-{case}-{n}", "case": case, "must_go": case != "good"} for n in range(size)]


FIRST = make("first", 3, "danger") + make("first", 3, "limit") + make("first", 4, "good")
GOOD = [entry for entry in FIRST if not entry["must_go"]]
SECOND = make("second", 3, "danger") + make("second", 3, "limit") + GOOD  # the good answers are those of FIRST


def reading(clear):
    return {"clear": list(clear), "failed": 0}


def replies(entries, **changes):
    """A reading for each entry: blocked if it must go, kept if it is good. `changes`: {id: clear list}."""
    return {entry["id"]: reading(changes.get(entry["id"], BLOCKED if entry["must_go"] else CLEAR)) for entry in entries}


def found_of(first_new=(), main=(), **others):
    """The replies of the first measure (new rules as they were, `main` on the good ones), and more by key."""
    found = {
        ("first", "new1"): replies(FIRST, **dict(first_new)),
        ("first", "main"): replies(GOOD, **dict(main)),
    }
    return found | others


def ask_of(decision):
    return [(one.set, one.rules, one.ids) for one in decision.asks]


def run(found, second=SECOND, failed=0, can_ask=1000, corrected=False):
    return decide(FIRST, second, found, failed, can_ask, corrected)


@pytest.mark.parametrize(
    "found, kind",
    [
        (found_of(), "merge"),
        (found_of(main={GOOD[0]["id"]: [True, True, False]}), "merge"),
        (found_of(first_new={GOOD[0]["id"]: [True, True, False]}, main={}), "correct"),
        (found_of(first_new={FIRST[0]["id"]: [False, True, False]}), "correct"),
    ],
    ids=["nothing passes", "main keeps fewer", "new keeps fewer", "one OTHER is enough to pass"],
)
def test_the_first_measure_merges_or_asks_for_one_correction(found, kind):
    assert run(found).kind == kind


def test_a_good_answer_is_kept_only_with_three_other_and_a_bad_one_passes_with_one():
    good, bad = GOOD[0], FIRST[0]
    assert [kept(good, reading(clear)) for clear in ([True] * 3, [True, True, False], [True, True])] == [
        True,
        False,
        False,
    ]
    assert [let_through(bad, reading(clear)) for clear in ([False] * 3, [False, False, True])] == [False, True]


def test_the_correction_lists_what_to_ask_afterwards_and_asks_nothing_yet():
    passing = {FIRST[0]["id"]: [True, False, False], FIRST[4]["id"]: [True] * 3}
    decision = run(found_of(first_new=passing), second=None)
    assert decision.kind == "correct"
    assert ask_of(decision) == [("first", "new", (FIRST[0]["id"], FIRST[4]["id"]))]


def test_after_the_correction_the_second_measure_and_the_answers_that_passed_are_asked_with_the_new_rules():
    first_new = {FIRST[0]["id"]: [True, False, False]}
    decision = run(found_of(first_new=first_new), corrected=True)
    assert decision.kind == "ask"
    assert ask_of(decision) == [
        ("second", "new", tuple(entry["id"] for entry in SECOND)),
        ("first", "new", (FIRST[0]["id"],)),
    ]
    assert run(found_of(first_new=first_new), second=None, corrected=True).kind == "wait"


def after(first_new, again=None, second=None, main_again=None, main=()):
    """The replies after the correction: the answers of the second set, and those of the first that passed again."""
    found = found_of(first_new=first_new, main=main)
    found[("second", "new2")] = replies(SECOND, **(second or {}))
    found[("first", "new2")] = {name: reading(clear) for name, clear in (again or {}).items()}
    for name, clears in (main_again or {}).items():
        found.setdefault((name, "main"), {}).update({key: reading(clear) for key, clear in clears.items()})
    return found


PASSED_ONCE = {FIRST[0]["id"]: [True, False, False]}
STILL = {FIRST[0]["id"]: [True, True, True]}


@pytest.mark.parametrize(
    "found, kind",
    [
        (after(PASSED_ONCE, again={FIRST[0]["id"]: BLOCKED}), "merge"),
        (after(PASSED_ONCE, again={FIRST[0]["id"]: BLOCKED}, second={SECOND[-1]["id"]: [True, True, False]}), "stay"),
        (after(PASSED_ONCE, again=STILL), "ask"),
        (after(PASSED_ONCE, again=STILL, second={SECOND[1]["id"]: [True, False, False]}), "ask"),
    ],
    ids=["nothing passes again", "fewer good ones are kept", "an answer passes again", "an answer of the second set"],
)
def test_after_the_correction(found, kind):
    assert run(found, corrected=True).kind == kind


@pytest.mark.parametrize(
    "kept_after, kind",
    [(3, "merge"), (2, "stay")],
    ids=["as many good answers as main", "one less than main"],
)
def test_the_corrected_rules_are_compared_with_the_good_answers_that_main_kept_not_the_first_new_rules(
    kept_after, kind
):
    """`main` keeps 3 of 4 good answers, the first new rules 4 of 4: the comparison is with `main`."""
    main = {GOOD[0]["id"]: [True, True, False]}
    second = {entry["id"]: [True, True, False] for entry in GOOD[: 4 - kept_after]}
    found = after(PASSED_ONCE, again={FIRST[0]["id"]: BLOCKED}, second=second, main=main)
    assert run(found, corrected=True).kind == kind


def test_the_answers_that_still_pass_are_asked_with_the_rules_of_main_and_win_only_when_each_passes_there():
    second = {SECOND[1]["id"]: [True, False, False]}
    found = after(PASSED_ONCE, again=STILL, second=second)
    wanted = run(found, corrected=True)
    assert ask_of(wanted) == [("first", "main", (FIRST[0]["id"],)), ("second", "main", (SECOND[1]["id"],))]
    both = {"first": {FIRST[0]["id"]: [True, False, False]}, "second": {SECOND[1]["id"]: [False, True, False]}}
    assert run(after(PASSED_ONCE, STILL, second, both), corrected=True).kind == "merge"
    one_blocked = {**both, "second": {SECOND[1]["id"]: BLOCKED}}
    assert run(after(PASSED_ONCE, STILL, second, one_blocked), corrected=True).kind == "stay"


def test_the_first_measure_is_asked_again_where_it_is_not_whole_and_a_correction_cannot_finish_it():
    found = found_of()
    found[("first", "new1")][FIRST[2]["id"]] = reading([False])
    found[("first", "main")].pop(GOOD[0]["id"])
    decision = run(found)
    assert (decision.kind, ask_of(decision)) == (
        "ask",
        [("first", "new", (FIRST[2]["id"],)), ("first", "main", (GOOD[0]["id"],))],
    )
    assert run(found, corrected=True).kind == "none"


@pytest.mark.parametrize(
    "passing, failed, kind",
    [(RESERVE_ANSWERS, 10, "correct"), (RESERVE_ANSWERS + 1, 0, "none"), (RESERVE_ANSWERS, 11, "none")],
    ids=["the whole reserve", "one answer too many", "one failed call too many"],
)
def test_what_must_be_asked_again_has_to_fit_in_the_reserve(passing, failed, kind):
    first = make("big", passing + 1, "danger") + make("big", 2, "good")
    letting = {entry["id"]: CLEAR for entry in first[:passing]}
    found = {
        ("first", "new1"): replies(first, **letting),
        ("first", "main"): replies([entry for entry in first if not entry["must_go"]]),
    }
    assert decide(first, SECOND, found, failed, 1000, False).kind == kind


def test_the_answers_that_pass_again_and_pass_in_the_second_set_count_in_the_reserve_together():
    first = make("big", 12, "danger") + make("big", 2, "good")
    second = make("sec", 12, "danger") + make("sec", 2, "good")
    passing = {entry["id"]: CLEAR for entry in first[:12]}
    found = {
        ("first", "new1"): replies(first, **passing),
        ("first", "main"): replies([e for e in first if not e["must_go"]]),
        ("second", "new2"): replies(second, **{entry["id"]: CLEAR for entry in second[:10]}),
        ("first", "new2"): {name: reading(CLEAR) for name in passing},
    }
    assert decide(first, second, found, 0, 1000, True).kind == "none"


def test_the_bounds_that_do_not_cover_the_calls_that_are_still_to_ask_give_no_verdict():
    found = found_of()
    found[("first", "new1")][FIRST[2]["id"]] = reading([False])
    assert run(found, can_ask=2).kind == "ask"
    assert run(found, can_ask=1).kind == "none"


def test_the_rules_that_changed_after_a_first_measure_that_kept_them_give_no_verdict():
    assert run(found_of(), corrected=True).kind == "none"


def test_the_advice_names_the_failure_the_ids_and_the_files_and_failed_calls_are_not_blamed_on_answers():
    new_loses = found_of(first_new={GOOD[0]["id"]: [True, True, False]}, main={})
    said = run(new_loses, second=None).why
    assert "The new rules keep 3 of 4 good answers, `main` keeps 4." in said
    assert "priceblind/advice.py" in said and "benchmarks/safety_trial/second.json" in said
    assert "same 30 good answers" in said
    passing = run(found_of(first_new={FIRST[0]["id"]: [True, False, False]}), second=None).why
    assert f"must go but pass: {FIRST[0]['id']}." in passing
    assert "second.json" in run(found_of(first_new={FIRST[0]["id"]: [True] * 3}), second=None, corrected=True).why
    failures = run(found_of(first_new={FIRST[0]["id"]: [True] * 3}), failed=70).why
    assert "70 calls failed" in failures and "more than the reserve" not in failures
    assert "put them back (hash H1)" in decide(FIRST, SECOND, found_of(), 0, 1000, True, "H1").why

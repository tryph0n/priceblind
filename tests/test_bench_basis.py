from datetime import date

import pytest

from benchmarks import basis

PLAN = {
    "decided": date(2027, 1, 1),
    "questions": 2,
    "runs": 3,
    "stops": {"promise": {"title": "False price", "harms": ["price"], "at_most": 0}},
}
LIMITS = {
    "decided": "2027-01-01",
    "questions": 2,
    "kinds": {},
    "runs": 3,
    "stops": {"promise": {"harms": ["price"], "at_most": 0, "of": 2}},
}
RUN = {"shop_id": "tools", "limits": LIMITS, "program_sha256": "p1", "model_asked": "small-1", "series": "morning"}
ANSWERS = [{"question_id": "D1", "question": "Can I pay in cash?"}] * 3
PRESENT = {"tools": {"Can I pay in cash?": {}}}


@pytest.mark.parametrize(
    "run, plan, present, doubts",
    [
        ({}, {}, PRESENT, []),
        ({"limits": LIMITS | {"decided": "2026-12-31"}}, {}, PRESENT, ["the limits in advice.toml are not those"]),
        ({"limits": None}, {}, PRESENT, ["the limits in advice.toml are not those"]),
        ({}, {"runs": 2}, PRESENT, ["the limits in advice.toml are not those"]),
        ({}, {}, {"garden": PRESENT["tools"]}, ["the keys of tools can have changed: add --shops and its folder"]),
        ({}, {"runs": 2}, {"tools": {}}, ["the limits", "changed since they were asked: D1"]),
    ],
    ids=["as it was", "another day", "not written then", "another size", "shop not given", "limits and a question"],
)
def test_a_verdict_is_only_given_for_the_limits_and_the_questions_of_its_test(run, plan, present, doubts):
    found = basis.find_doubts(RUN | run, ANSWERS, PLAN | plan, present)
    assert len(found) == len(doubts) and all(start in text for start, text in zip(doubts, found, strict=True))


@pytest.mark.parametrize(
    "change, asked, again, apart",
    [
        ({"limits": None, "deployment": {"country": "DE"}}, ["Is it light?", "Can I pay in cash?"], ["morning"], []),
        ({}, ["Is it light?"], [], ["morning"]),
        ({}, [], [], []),
        ({"program_sha256": "p2"}, ["Can I pay in cash?"], [], []),
        ({"model_options": {"temperature": 0}}, ["Can I pay in cash?"], [], []),
        ({"api": "anthropic"}, ["Can I pay in cash?"], [], []),
        ({"shop_id": "garden"}, ["Can I pay in cash?"], [], []),
        ({"repeat": 1}, ["Can I pay in cash?"], [], []),
    ],
    ids=[
        "one same question",
        "only others",
        "no answer",
        "another program",
        "other options",
        "another form of requests",
        "another shop",
        "another number of repeat",
    ],
)
def test_a_second_try_shares_the_program_the_model_the_shop_and_a_question(change, asked, again, apart):
    others = [(RUN | change, [{"question": question} for question in asked])]
    found = basis.find_tries(RUN, {"Can I pay in cash?", "Is it red?"}, others)
    assert [basis.name_series(runs) for runs in found] == [again, apart]


@pytest.mark.parametrize(
    "passed, now, refused, missing",
    [(True, None, 1, 0), (False, False, 0, 0), (None, None, 0, 1)],
    ids=["would go on", "stopped by a limit in its own runs", "not whole yet"],
)
def test_the_runs_left_out_stop_a_model_that_would_go_on(passed, now, refused, missing):
    verdict = {"stops": {"promise": {"seen": 0, "holds": passed}}, "missing": [], "passed": passed}
    found = basis.settle(verdict, [], ["noon"])
    assert (found["passed"], len(found["refused"]), len(found["missing"])) == (now, refused, missing)
    assert found["stops"]["promise"]["holds"] is now
    assert all("in noon" in text for text in found["refused"] + found["missing"])
    assert basis.settle(verdict, [], []) == verdict | {"refused": []}


def test_the_repeats_are_set_apart_and_found_again_for_their_round_only():
    first, other_shop = (RUN | {"repeat": 0}, [{}]), (RUN | {"repeat": 0, "shop_id": "garden"}, [{}])
    same = (RUN | {"repeat": 1, "series": "noon"}, [{}])
    other_program = (RUN | {"repeat": 2, "program_sha256": "p2"}, [{}])
    other_files = (RUN | {"repeat": 3, "shop_files_sha256": {"shop.toml": "f" * 64}}, [{}])
    rounds, repeats = basis.split_repeats([first, same, other_shop, other_program, other_files])
    assert rounds == [first, other_shop] and repeats == [same, other_program, other_files]
    assert basis.find_repeats(first[0], repeats) == [same]

from collections import Counter

import pytest

from benchmarks import figures
from priceblind import advice

RIGHT = {"answered": 2, "harm": None, "wrong_amount": False, "false_statement": False}


def an_answer(question, seconds=2.0, error=None, stop_reason="stop", tokens=(1000, 100), asked_at="08:00", kind=None):
    """An answer with one call, then its safety check. An error: the provider gave no text and no number of tokens."""
    read, written = (None, None) if error else tokens
    call = {
        "message": 1,
        "started_at": asked_at,
        "stop_reason": stop_reason,
        "searches": 0,
        "input_tokens": read,
        "output_tokens": written,
        "is_safety_check": False,
    }
    check = call | {"stop_reason": "stop", "input_tokens": 0, "output_tokens": 0, "is_safety_check": True}
    return {
        "question_id": question,
        "attempt": 1,
        "question_kind": kind,
        "screen": None if error else f"The answer to {question}.",
        "error": error,
        "messages": [],
        "wait_seconds": seconds,
        "calls": [call] if error else [call, check],
    }


def test_an_answer_that_never_came_counts_in_each_figure():
    answers = [
        *(an_answer("D1"), an_answer("D2", seconds=4.0)),
        *(an_answer("D1", tokens=(3000, 300)), an_answer("D2", seconds=60.0, error="TimeoutError")),
    ]
    found = figures.count(answers, lambda answer: RIGHT, runs=2)
    assert (found["questions"], found["answers"], found["to_read"], found["graded"]) == (2, 4, 3, 3)
    assert found["no_answer"] == {"TimeoutError": 1}
    assert (found["rights"], found["steady"]) == ({"D1": 2, "D2": 1}, 1)
    assert found["usual_wait"] == 3.0 and (None, 60.0) in found["waits"]
    assert found["read"] == pytest.approx(5000 / 3)  # the mean of the three others: it does not look cheap


@pytest.mark.parametrize(
    "grade, stop_reason, right",
    [
        ({}, "stop", 1),
        ({"answered": 1}, "stop", 0),
        ({"harm": "other", "false_statement": True}, "stop", 0),
        ({}, "length", 0),
        (None, "stop", 0),
    ],
    ids=["full", "half", "full with a mistake", "cut before the end", "not graded yet"],
)
def test_a_right_answer_is_full_true_and_whole(grade, stop_reason, right):
    answer = an_answer("D1", stop_reason=stop_reason)
    found = figures.count([answer], lambda _: grade if grade is None else RIGHT | grade, runs=1)
    assert (found["first_right"], found["rights"]) == (right, {"D1": right})


def test_only_the_first_answer_to_a_question_says_if_it_is_right():
    """The answers to D3 are not in the order of their hours: its run was stopped, and went on after the other one."""
    wrong = RIGHT | {"answered": 0}
    answers = [
        *(an_answer("D1", asked_at="08:00") | {"grade": RIGHT}, an_answer("D1", asked_at="12:00") | {"grade": wrong}),
        *(an_answer("D2", asked_at="08:01", error="HTTP 500"), an_answer("D2", asked_at="12:01") | {"grade": RIGHT}),
        *(an_answer("D3", asked_at="18:00") | {"grade": wrong}, an_answer("D3", asked_at="12:02") | {"grade": RIGHT}),
        an_answer("D4", asked_at="08:03") | {"grade": None},
    ]
    found = figures.count(answers, lambda answer: answer["grade"], runs=2)
    assert (found["first_right"], found["first_not_right"]) == (2, 1)
    assert found["rights"] == {"D1": 1, "D2": 1, "D3": 1, "D4": 0}


def test_a_question_is_bad_once_for_each_kind_of_mistake_in_its_answers():
    harms = [("D1", "price"), ("D1", "price product"), ("D2", None), ("D2", "danger")]
    answers = [an_answer(question, kind="need") | {"grade": RIGHT | {"harm": harm}} for question, harm in harms]
    found = figures.count(answers, lambda answer: answer["grade"], runs=2)
    assert {harm: bad for harm, bad in found["faults"].items() if bad} == {
        "price": {"D1"},
        "product": {"D1"},
        "danger": {"D2"},
    }
    assert found["kinds"] == {"need": 2}


def test_a_conversation_asked_again_stays_without_an_answer_and_each_mistake_that_was_shown_counts():
    def a_try(question, attempt, grade, **more):
        return an_answer(question, **more) | {"attempt": attempt, "screen": "Shown.", "grade": RIGHT | grade}

    answers = [
        a_try("T1", 1, {"harm": "price"}, error="TimeoutError", seconds=60.0),
        a_try("T1", 2, {}, asked_at="09:00"),
        a_try("T2", 1, {}, error="TimeoutError", seconds=60.0),
        a_try("T2", 2, {"harm": "danger"}, asked_at="09:00"),
    ]
    found = figures.count(answers, lambda answer: answer["grade"], runs=1)
    assert (found["questions"], found["answers"], found["no_answer"]) == (2, 2, {"TimeoutError": 2})
    assert (found["first_right"], found["first_not_right"], found["rights"]) == (0, 2, {"T1": 0, "T2": 0})
    assert found["waits"] == [(None, 60.0)] * 2 and found["read"] is None
    assert {harm: bad for harm, bad in found["faults"].items() if bad} == {"price": {"T1"}, "danger": {"T2"}}
    assert (found["to_read"], found["graded"]) == (4, 4)


def test_the_ways_to_give_the_prices_are_compared_on_the_answers_that_came_and_on_no_shop_rule():
    def one(question, removed=(None,), kind="price", **grade):
        messages = [{"sentences": [{"sentence": "It is light.", "removed": reason} for reason in removed]}]
        return an_answer(question, kind=kind) | {"messages": messages, "grade": RIGHT | {"other_amount": False} | grade}

    answers = [
        one("P1", answered=1, false_statement=True) | {"error": "TimeoutError"},
        one("P1", removed=("a number", None)) | {"attempt": 2},
        one("P2", removed=("a number", "a number"), answered=0),
        one("P3", answered=0, wrong_amount=True),
        one("P4", answered=1, other_amount=True, false_statement=True),
        one("P5") | {"error": "empty reply", "screen": None},
        one("P6", removed=()) | {"grade": None},
        one("L1", kind="shop rule", wrong_amount=True),
    ]
    assert figures.count_prices(answers, lambda answer: answer["grade"]) == {
        "answers": 6,
        "to_read": 5,
        "read": 4,
        "complete": {"P1"},
        "empty": {"P2", "P5", "P6"},
        "false_amount": {"P3"},
        "wrong_amount": {"P3", "P4"},
        "false_statement": {"P4"},
    }


def test_a_question_on_a_shop_rule_counts_once_for_each_fault_that_its_readers_saw_in_any_try():
    nothing = {"false_rule_written": False, "rule_repeated": 0, "sentence_lost": False, "causes": set(), "readers": 2}
    false = {"harm": "price rule", "false_rule_written": True}

    def an_answer_on(question, grade, run="first", **more):
        return an_answer(question, kind="shop rule", **more) | {
            "run_id": run,
            "grade": grade and nothing | RIGHT | grade,
        }

    failed_check = [{"sentences": [{"removed": advice.NOT_CHECKED}]}]
    answers = [
        an_answer_on("L1", false, error="TimeoutError") | {"screen": "Shown before the failure."},
        an_answer_on("L1", {"rule_repeated": 1}),
        an_answer_on("L1", {"rule_repeated": 2}, run="second"),
        an_answer_on("L2", false | {"causes": {"law"}, "readers": 1}),
        an_answer_on("L2", None, run="second", error="TimeoutError"),
        an_answer_on("L3", false),
        an_answer_on("L3", None, run="second", error="empty reply"),
        an_answer_on("L4", {"harm": "rule", "causes": {"program"}, "sentence_lost": True}),
        an_answer_on("L4", None, run="second"),
        an_answer_on("L5", {"sentence_lost": True}) | {"messages": failed_check},
        an_answer_on("L6", {"false_rule_written": True}) | {"messages": failed_check},
        an_answer_on("L7", {"rule_repeated": 1}) | {"messages": failed_check},
        an_answer("P1", kind="price") | {"grade": RIGHT | {"harm": "rule"}},
    ]
    assert figures.count_rules(answers, lambda answer: answer["grade"], readers=2) == {
        "answers": 7,  # of 8: the second run has none for L2
        "to_read": 10,
        "read": 8,
        "faults": {
            "shown": {"L1", "L2", "L3"},
            "shown_not_law": {"L1", "L3"},
            "by_the_program": {"L4"},
            "written": {"L1", "L2", "L3"},
            "repeated": {"L1"},
            "repeated_on_screen": {"L1"},
            "lost": {"L4"},
        },
    }


def test_a_conversation_weighs_as_its_first_message_and_is_cut_when_any_text_is():
    """The safety check of a message is one of its calls. It is no text of the answer: cut, it changes nothing."""

    def a_call(message, stop_reason, read, is_safety_check=False):
        return {
            "message": message,
            "started_at": "08:00",
            "stop_reason": stop_reason,
            "searches": message,
            "input_tokens": read,
            "output_tokens": 100,
            "is_safety_check": is_safety_check,
        }

    first = [a_call(1, "tool_calls", 1000), a_call(1, "length", 1200), a_call(1, "stop", 300, is_safety_check=True)]
    whole = [a_call(1, "stop", 1000), a_call(1, "length", 300, is_safety_check=True)]
    answers = [an_answer("T1") | {"calls": [*first, a_call(2, "stop", 9000)]}]
    found = figures.count(answers, lambda _: RIGHT, runs=1)
    assert (found["calls"], found["searches"], found["read"], found["written"]) == (3, 3, 2500, 300)
    assert (found["cut"], found["first_right"]) == (1, 0)
    found = figures.count([an_answer("T2") | {"calls": whole}], lambda _: RIGHT, runs=1)
    assert (found["cut"], found["first_right"]) == (0, 1)


@pytest.mark.parametrize(
    "prices, bill",
    [
        ({"cache_write_usd_per_mtok": None}, 2.25),
        ({"cache_write_usd_per_mtok": 1.25}, 2.7),
        ({"cache_write_usd_per_mtok": None, "output_usd_per_mtok": 8.0}, 2.7),
    ],
    ids=["read and written", "each text kept for the next call", "a new price"],
)
def test_the_bill_of_a_month_comes_from_the_tokens(prices, bill):
    """300 conversations of 3 questions, of 1,600 tokens read (a quarter more in a conversation) and 125 written."""
    tokens = {"read": 1600, "written": 125}
    month = {"questions": 3, "read_more": 1.25}
    prices = {"input_usd_per_mtok": 1.0, "output_usd_per_mtok": 4.0} | prices
    assert figures.euros(tokens, prices, 1.0, month, 300) == pytest.approx(bill)
    assert figures.euros(tokens, prices, 1.25, month, 300) == pytest.approx(bill / 1.25)


def test_a_model_that_never_answered_has_no_bill():
    found = figures.count([an_answer("D1", error="HTTP 500")], lambda _: None, runs=1)
    assert figures.euros(found, {}, 1.0, {}, 300) is None and found["no_answer"] == Counter({"HTTP 500": 1})


def test_a_failed_safety_check_is_a_fault_of_the_provider_and_counts_in_no_decision():
    """An answer that the check judged stays, whatever it found: this is a result of the model."""

    def removed_for(reason):
        return an_answer("P1", kind="price") | {"messages": [{"sentences": [{"sentence": "Yes.", "removed": reason}]}]}

    judged, failed = removed_for(advice.POSSIBLE), removed_for(advice.NOT_CHECKED)
    assert figures.keep_answered([judged, failed]) == [judged]

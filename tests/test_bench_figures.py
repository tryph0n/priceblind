from collections import Counter

import pytest

from benchmarks import figures

RIGHT = {"answered": 2, "harm": None, "wrong_amount": False, "false_statement": False}


def an_answer(question, seconds=2.0, error=None, stop_reason="stop", tokens=(1000, 100), asked_at="08:00", kind=None):
    """An answer with one call, then its safety check. An error: the provider gave no text and no number of tokens."""
    read, written = (None, None) if error else tokens
    call = {"started_at": asked_at, "stop_reason": stop_reason, "input_tokens": read, "is_safety_check": False}
    check = call | {"stop_reason": "stop", "is_safety_check": True}
    return {
        "question_id": question,
        "question_kind": kind,
        "screen": None if error else f"The answer to {question}.",
        "error": error,
        "wait_seconds": seconds,
        "searches": 0,
        "calls": [call] if error else [call, check],
        "input_tokens": read,
        "output_tokens": written,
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

"""The words of the list of Answers: its result, the languages, and what each row says."""

import pytest
from page_bridge import a_view, call, run_page

from benchmarks.sheet import HARMS
from results_page.invented.rows import a_failure, a_round, an_answer, final, make_file, provisional

UNCHECKED = provisional(2, None)
TALK = "[customer] One?\nYes."


def list_answers(data, view=None):
    (asked,) = run_page([call("calc/list.js", "listQuestions", view or a_view(), opened=True)], data)
    return asked


def read_result(data, view=None):
    asked = list_answers(data, view)
    (said,) = run_page([call("screens/answer-words.js", "describeResult", asked, opened=True)], data)
    return " ".join(said["phrases"]), " ".join(said["notes"])


def read_rows(data):
    asked = list_answers(data)
    describe = [
        call("screens/answer-words.js", "describeRow", line, asked["source"], opened=True) for line in asked["lines"]
    ]
    return run_page(describe, data)


def ask_again(*tries):
    """One question, asked once in each series of one round."""
    return make_file(
        *(a_round(1, one, run_id=f"run{index}", series=f"INVENTED-{index}") for index, one in enumerate(tries))
    )


def name_answers(*answers):
    return [answer | {"question_id": f"Q{index}"} for index, answer in enumerate(answers)]


NO_FAULT = "0 with a false statement, 0 with dangerous advice."


@pytest.mark.parametrize(
    ("answers", "said", "notes"),
    [
        pytest.param(
            [an_answer(**final(2))] * 19 + [an_answer(**final(0))], f"19 right of 20, 95%. {NO_FAULT}", "", id="20"
        ),
        pytest.param(
            [an_answer(**final(2))] * 18 + [an_answer(**final(0))], f"18 right of 19. {NO_FAULT}", "", id="19"
        ),
        pytest.param([an_answer()], "1 answer, not graded yet.", "", id="one answer that nobody graded"),
        pytest.param([an_answer(), an_answer(**a_failure())], "2 answers, not graded yet.", "", id="no grade"),
        pytest.param(
            [an_answer(**final(2, [harm])) for harm in HARMS],
            "0 right of 5. 4 with a false statement, 1 with dangerous advice.",
            "",
            id="each fault",
        ),
        pytest.param(
            [an_answer(**provisional(2)), an_answer(**UNCHECKED), an_answer(**provisional(1, None)), an_answer()],
            f"1 right of 2. {NO_FAULT}",
            "Not among these 2: 1 not graded and 1 full but not checked for false statements."
            " Not checked for false statements: 1 of these answers.",
            id="some that the figure leaves out",
        ),
        pytest.param(
            [an_answer(**UNCHECKED), an_answer()],
            "2 with no result yet: 1 not graded and 1 full but not checked for false statements.",
            "",
            id="all left out by the figure",
        ),
    ],
)
def test_the_result_counts_the_answers_and_names_those_that_it_leaves_out(answers, said, notes):
    assert read_result(make_file(a_round(1, *name_answers(*answers)))) == (said, notes)


def test_the_fault_of_a_second_try_is_in_the_result_when_nobody_graded_the_first_one():
    data = ask_again(an_answer(), an_answer(**final(0, ["rule"])))
    assert read_result(data) == (
        "1 with no result yet: 1 not graded. 1 with a false statement, 0 with dangerous advice.",
        "",
    )


def test_an_answer_that_never_came_in_a_shop_without_grades_is_named_and_not_counted():
    other = {"run_id": "other", "shop_id": "INVENTED_flower_shop"}
    data = make_file(a_round(1, an_answer(**final(2))), a_round(1, an_answer(**a_failure()), **other))
    assert read_result(data) == (f"1 right of 1. {NO_FAULT}", "Not among these 1: 1 that never came.")
    assert sorted(row["words"] for row in read_rows(data)) == ["No answer came", "Right"]


def test_a_chosen_source_that_graded_none_of_the_answers_gives_no_share():
    other = {"run_id": "run2", "model_id": "INVENTED/large"}
    data = make_file(a_round(1, an_answer(**final(2))), a_round(1, an_answer(**provisional(2)), **other))
    view = a_view(filters={"model": ["INVENTED/small"], "source": ["provisional:INVENTED/reader"]})
    assert read_result(data, view) == ("1 answer, not graded yet.", "")


@pytest.mark.parametrize(
    ("grade", "words", "note"),
    [
        pytest.param(final(2), "Right", None, id="right"),
        pytest.param(final(2) | {"cut": True}, "Full, but cut short", None, id="full, cut"),
        pytest.param(final(2, ["price"]), "Full", None, id="full, with a fault"),
        pytest.param(final(1), "Half of the answer", None, id="half"),
        pytest.param(final(0), "Wrong or missing", None, id="wrong"),
        pytest.param({}, "Not graded", None, id="no grade"),
        pytest.param(UNCHECKED, "Full", "not checked for false statements", id="full, not checked"),
        pytest.param(a_failure(), "No answer came", None, id="no answer and no grade"),
        pytest.param(
            a_failure(**provisional(0, None)),
            "No answer came",
            "not checked for false statements",
            id="stopped after a message, not checked",
        ),
    ],
)
def test_a_row_names_its_result(grade, words, note):
    (row,) = read_rows(make_file(a_round(1, an_answer(**grade))))
    assert (row["words"], row["note"]) == (words, note)


def test_a_first_try_that_was_checked_is_not_called_unchecked_because_of_the_second_one():
    data = ask_again(an_answer(**provisional(2)), an_answer(**UNCHECKED))
    (row,) = read_rows(data)
    assert (row["words"], row["note"]) == ("Right", "not every try checked for false statements")
    assert read_result(data)[1] == "Not every try checked for false statements: 1 of these answers."


@pytest.mark.parametrize(
    ("first", "second", "said"),
    [
        pytest.param(final(2), {}, ("Right", None, "another try was not read"), id="after a right one"),
        pytest.param(
            final(2, ["price"]), {}, ("Full", "in 1 of 2 tries", "another try was not read"), id="after a fault"
        ),
        pytest.param(
            UNCHECKED, {}, ("Full", None, "not every try checked for false statements"), id="after one not checked"
        ),
        pytest.param({}, final(2, ["price"]), ("Not graded", "in 1 of 2 tries", None), id="before a fault"),
        pytest.param({}, final(2), ("Not graded", None, None), id="the first one, which its word says"),
        pytest.param(a_failure(), {}, ("No answer came", None, "another try was not read"), id="after no answer"),
        pytest.param(a_failure(), final(2), ("No answer came", None, None), id="none, with no answer"),
    ],
)
def test_a_row_says_that_nobody_read_one_of_its_tries(first, second, said):
    (row,) = read_rows(ask_again(an_answer(**first), an_answer(**second)))
    assert (row["words"], row["tries"], row["note"]) == said


def test_a_row_names_each_fault_that_a_grader_can_give_the_worst_first():
    (row,) = read_rows(make_file(a_round(1, an_answer(**final(1, reversed(HARMS))))))
    assert row["faults"] == [
        "dangerous advice",
        "false price or total",
        "false shop rule",
        "false on a product",
        "other false fact",
    ]


def test_a_fault_of_the_second_series_alone_is_in_the_row_with_the_number_of_tries():
    right = an_answer(**final(2))
    (row,) = read_rows(ask_again(right, an_answer(**final(0, ["rule"])), right))
    assert (row["words"], row["faults"], row["tries"]) == ("Right", ["false shop rule"], "in 1 of 3 tries")


@pytest.mark.parametrize(
    ("question", "answer", "said"),
    [
        pytest.param("One?", {}, ("One?", None), id="one"),
        pytest.param("One?\nTwo?", {"screen": TALK}, ("One?", "(+1 message)"), id="two"),
        pytest.param("One?\nTwo?\nThree?", {"screen": TALK}, ("One?", "(+2 messages)"), id="three"),
        pytest.param("One?\nTwo?", a_failure(), ("One?", "(+1 message)"), id="two, with no answer"),
        pytest.param("One?\nTwo?", {}, ("One?\nTwo?", None), id="one, on two lines"),
    ],
)
def test_a_row_gives_the_first_message_and_how_many_follow(question, answer, said):
    (row,) = read_rows(make_file(a_round(1, an_answer(question=question, **answer))))
    assert (row["question"], row["more"]) == said


@pytest.mark.parametrize(
    ("languages", "said"),
    [
        pytest.param(["fr", "fr"], "The questions are in French, as customers write them.", id="one"),
        pytest.param(["en", "fr", "fr"], "Most questions are in French, as customers write them.", id="most"),
        pytest.param(["en", "fr"], "The questions are in English and French, as customers write them.", id="as many"),
    ],
)
def test_the_languages_of_the_questions(languages, said):
    data = make_file(a_round(1, *name_answers(*[an_answer()] * len(languages))))
    for question, language in zip(data["questions"], languages, strict=True):
        question["language"] = language
    lines = list_answers(data)["lines"]
    assert run_page([call("screens/answer-words.js", "describeLanguages", data, lines)]) == [said]

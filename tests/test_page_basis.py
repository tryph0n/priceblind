"""What a figure stands on, in words: the questions that it counts, and who graded their answers."""

import pytest
from page_bridge import call, run_page

from results_page.invented.rows import a_round, an_answer, final, make_file, provisional
from results_page.words.basis import WORDS as TEXTS

WORDS = [{"key": f"basis.{name}", "text": text} for name, text in TEXTS.items()]
MODELS = ["INVENTED/small", "maker/large"]
SMALL, LARGE = "INVENTED/small", "INVENTED/large"


@pytest.mark.parametrize(
    ("source", "persons", "said"),
    [
        pytest.param({"graded_by": "persons", "grader": None}, 92, "Graded by persons.", id="persons"),
        pytest.param(
            {"graded_by": "graders", "grader": None},
            0,
            "Graded by two AI graders. A person read none of these 92.",
            id="the AI graders",
        ),
        pytest.param(
            {"graded_by": "both", "grader": None},
            15,
            "Graded by two AI graders. A person read 15 of these 92.",
            id="the AI graders and a person",
        ),
        pytest.param(
            {"graded_by": "provisional", "grader": "maker/reader"},
            0,
            "Graded by one AI alone, maker/reader. Its company, maker, also made a model that is tested here."
            " No person checked these grades: they are provisional.",
            id="one AI of the company of a tested model",
        ),
        pytest.param(
            {"graded_by": "provisional", "grader": "other/reader"},
            0,
            "Graded by one AI alone, other/reader. Its company, other, made no model that is tested here."
            " No person checked these grades: they are provisional.",
            id="one AI of another company",
        ),
        pytest.param(
            {"graded_by": "provisional", "grader": "reader"},
            0,
            "Graded by one AI alone, reader. No person checked these grades: they are provisional.",
            id="one AI without a company",
        ),
    ],
)
def test_the_sentence_says_who_graded(source, persons, said):
    read = {"persons": persons, "total": 92, "isOneEach": True}
    assert run_page([call("parts/who-graded.js", "describeGraders", WORDS, source, read, MODELS)]) == [said]


# The first two rounds asked the small model, and have Q2 and Q3 in common. The third one asked the large model.
Q1, Q2, Q4, Q5 = (an_answer(name, **final(2)) for name in ("Q1", "Q2", "Q4", "Q5"))
Q3 = an_answer("Q3", **final(2, graded_by="persons"))
DATA = make_file(
    a_round(0, Q1, Q2, Q3), a_round(1, Q2, Q3, Q4, Q5), a_round(2, Q1, Q2, Q3, Q4, run_id="large", model_id=LARGE)
)
FIRST, SECOND, _ = [one["key"] for one in DATA["rounds"]]
READING = {"tab": "answers", "model": SMALL, "round": SECOND}
COMMON = "On the 2 questions that every round asked in the same words"


@pytest.mark.parametrize(
    ("choice", "questions", "other", "graders"),
    [
        pytest.param(
            {"models": [SMALL]},
            COMMON,
            "use all 4",
            "In round 2, a person read 1 of these 2.",
            id="one line over rounds",
        ),
        pytest.param(
            {"models": [SMALL], "all_questions": True},
            "On all 4 questions",
            "use the 2 asked in every round",
            "In round 2, a person read 1 of these 4.",
            id="all the questions",
        ),
        pytest.param(
            {"models": [SMALL, LARGE]},
            f"On the questions that every round asked in the same words, 2 for {SMALL} and 4 for {LARGE}",
            "use all 4",
            "In the last round of each line, a person read 2 of the 6 answers.",
            id="lines with another number of questions",
        ),
        pytest.param(
            {"models": [SMALL, LARGE], "along": "kind", "all_questions": True},
            "On all 4 questions",
            None,
            "A person read 1 of these 4.",
            id="by kind of question, in the last round",
        ),
        pytest.param(
            {"models": [SMALL], "filters": {"round": [FIRST, SECOND]}},
            "On the 2 questions that rounds 1 and 2 asked in the same words",
            "use all 4",
            "In round 2, a person read 1 of these 2.",
            id="chosen rounds",
        ),
        pytest.param(
            {"models": [SMALL], "filters": {"round": [FIRST]}},
            "On all 3 questions",
            None,
            "A person read 1 of these 3.",
            id="one round",
        ),
        pytest.param(
            READING | {"filters": {"result": ["wrong"]}},
            COMMON,
            "use all 4",
            "A person read 1 of these 2.",
            id="the answers of one round, whatever part of them is shown",
        ),
    ],
)
def test_the_sentences_give_the_questions_behind_the_figures_and_how_many_a_person_read(
    choice, questions, other, graders
):
    assert describe(choice) == [(questions, other, f"Graded by two AI graders. {graders}")]


def test_the_grades_are_named_for_a_list_and_for_a_figure_that_needs_them():
    chart, reading = describe({"models": [SMALL], "measure": "cost"}, READING | {"measure": "cost"})
    assert chart == (COMMON, "use all 4", None)
    assert reading == (COMMON, "use all 4", "Graded by two AI graders. A person read 1 of these 2.")


def test_the_company_of_an_ai_that_graded_alone_is_compared_with_the_tested_ones():
    data = make_file(a_round(0, an_answer("Q1", **provisional(2, grader="INVENTED/reader"))))
    [(_, _, graders)] = describe({"models": [SMALL]}, data=data)
    assert "Its company, INVENTED, also made a model that is tested here." in graders


def describe(*choices, data=DATA):
    """The words of the questions, of the link and of the graders, for each choice."""
    [opening] = run_page([call("state/state.js", "openPage", data)])
    seen = run_page([call("screens/basis.js", "describeBasis", opening | one, opened=True) for one in choices], data)
    return [(one["questions"], one["other"], one["graders"]) for one in seen]

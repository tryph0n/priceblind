"""What a figure stands on, in words: the questions that it counts, those that it cannot, and who graded the answers."""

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
            {"models": [SMALL], "filters": {"round": [FIRST, SECOND]}, "all_questions": True},
            "On all 4 questions",
            "use the 2 asked in rounds 1 and 2",
            "In round 2, a person read 1 of these 4.",
            id="chosen rounds, all the questions",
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
    assert describe(choice) == [(questions, other, None, f"Graded by two AI graders. {graders}")]


def test_the_grades_are_named_for_a_list_and_for_a_figure_that_needs_them():
    chart, reading = describe({"models": [SMALL], "measure": "cost"}, READING | {"measure": "cost"})
    assert chart == (COMMON, "use all 4", None, None)
    assert reading == (COMMON, "use all 4", None, "Graded by two AI graders. A person read 1 of these 2.")


def test_the_company_of_an_ai_that_graded_alone_is_compared_with_the_tested_ones():
    data = make_file(a_round(0, an_answer("Q1", **provisional(2, grader="INVENTED/reader"))))
    [(_, _, _, graders)] = describe({"models": [SMALL]}, data=data)
    assert "Its company, INVENTED, also made a model that is tested here." in graders


# Two of the questions of the small model have no grade in the second round, and one of them has no cost. Persons graded
# only the medium model, by a rule of their own.
MEDIUM = "INVENTED/medium"
FIVE = [an_answer(f"Q{number}", **final(2)) for number in range(1, 6)]
SIX = [*FIVE, an_answer("Q6", **final(2))]
GAPS = make_file(
    *(a_round(0, *FIVE, run_id=f"0 {name}", series=name, model_id=name) for name in (SMALL, LARGE)),
    a_round(0, an_answer("Q1", **final(2, graded_by="persons", rule="p")), run_id="0 medium", model_id=MEDIUM),
    a_round(1, *FIVE[:3], an_answer("Q4", cost_usd=None), an_answer("Q5"), SIX[5], run_id="1 small"),
    a_round(1, *SIX, run_id="1 large", series="large", model_id=LARGE),
)
BY_PERSONS = {"source": [f"persons:{'p' * 64}"]}
NO_PERSON = "Persons, rule ppppppp graded none of these answers."


@pytest.mark.parametrize(
    ("choice", "questions", "other", "rest"),
    [
        pytest.param(
            {"models": [SMALL]},
            "On 3 of the 5 questions that every round asked in the same words",
            "use all 6",
            "The other 2 have no grade for this yet.",
            id="the common questions",
        ),
        pytest.param(
            {"models": [SMALL], "all_questions": True},
            "On 4 of all 6 questions",
            "use the 5 asked in every round",
            "The other 2 have no grade for this yet.",
            id="all the questions",
        ),
        pytest.param(
            {"models": [SMALL, LARGE]},
            f"On the questions that every round asked in the same words, 5 for {LARGE} and 3 of 5 for {SMALL}",
            "use all 6",
            "The others have no grade for this yet.",
            id="two lines, one of them whole",
        ),
        pytest.param(
            {"models": [SMALL], "measure": "cost"},
            "On 4 of the 5 questions that every round asked in the same words",
            "use all 6",
            "The other one has no figure for this.",
            id="a measure without grades",
        ),
        pytest.param(
            {"tab": "answers", "model": SMALL, "round": GAPS["rounds"][1]["key"]},
            "On the 5 questions that every round asked in the same words",
            "use all 6",
            None,
            id="a list, whose result says itself what is not counted",
        ),
    ],
)
def test_the_questions_without_a_figure_are_counted_apart_under_a_chart_only(choice, questions, other, rest):
    [said] = describe(choice, data=GAPS)
    assert said[:3] == (questions, other, rest)


def test_a_source_that_graded_none_of_the_answers_shown_is_not_said_to_grade_them():
    chart, reading = describe(
        {"models": [SMALL], "filters": BY_PERSONS},
        {"tab": "answers", "model": SMALL, "round": GAPS["rounds"][1]["key"], "filters": BY_PERSONS},
        data=GAPS,
    )
    assert chart == (None, None, None, NO_PERSON)
    assert reading == ("On all 6 questions", None, None, NO_PERSON)


def test_a_shop_that_another_source_graded_is_not_said_to_have_the_common_questions():
    other_shop = {"run_id": "flowers", "shop_id": "INVENTED_flower_shop"}
    data = make_file(
        a_round(0, Q1, Q2), a_round(1, Q2, Q4), a_round(1, an_answer("Q5", **provisional(2)), **other_shop)
    )
    assert describe({"models": [SMALL]}, data=data) == [
        (
            "On 1 of 2 questions",
            "use all 3",
            "The other one has no grade for this from the same source.",
            "Graded by two AI graders. In round 2, no person read the answer.",
        )
    ]


# The first round has no grade, and has only Q2 in common with the graded ones, which share Q2 and Q3. The large model
# was not asked in the second round.
FEW = [an_answer(name, **final(2)) for name in ("Q2", "Q3", "Q4")]
PARTLY = make_file(
    a_round(0, an_answer("Q1"), an_answer("Q2"), run_id="0 small"),
    a_round(1, Q1, *FEW[:2], run_id="1 small"),
    a_round(2, *FEW, run_id="2 small"),
    a_round(0, an_answer("Q1"), an_answer("Q2"), run_id="0 large", series="large", model_id=LARGE),
    a_round(2, *FEW, run_id="2 large", series="large", model_id=LARGE),
)
P1, P2, P3 = [one["key"] for one in PARTLY["rounds"]]


@pytest.mark.parametrize(
    ("choice", "questions", "other"),
    [
        pytest.param(
            {"models": [SMALL]},
            "On the 2 questions that every round with these grades asked in the same words",
            "use all 3",
            id="a round without a grade",
        ),
        pytest.param(
            {"models": [SMALL], "all_questions": True},
            "On all 3 questions",
            "use the 2 asked in every round with these grades",
            id="the link to them",
        ),
        pytest.param(
            {"models": [SMALL], "measure": "cost"},
            "On the 1 question that every round asked in the same words",
            "use all 3",
            id="a measure without grades, and one question",
        ),
        pytest.param(
            {"models": [SMALL], "filters": {"round": [P1, P2, P3]}},
            "On the 2 questions that the graded rounds 2 and 3 asked in the same words",
            "use all 3",
            id="a chosen round without a grade",
        ),
        pytest.param(
            {"models": [SMALL], "filters": {"round": [P1, P3]}},
            "On the 3 questions of round 3, the only one with these grades",
            None,
            id="one graded round among the chosen ones",
        ),
        pytest.param(
            {"models": [LARGE], "measure": "cost", "filters": {"round": [P2, P3]}},
            "On the 3 questions of round 3, the only one with answers",
            None,
            id="a chosen round that did not ask the model",
        ),
        pytest.param(
            {"models": [LARGE], "measure": "cost", "filters": {"round": [P1, P2, P3]}},
            "On the 1 question that the answered rounds 1 and 3 asked in the same words",
            "use all 3",
            id="two rounds of the model among the chosen ones",
        ),
        pytest.param(
            {"models": [SMALL, LARGE], "filters": {"round": [P1, P2, P3]}},
            "On the questions that every chosen round with these grades asked in the same words,"
            f" 3 for {LARGE} and 2 for {SMALL}",
            "use all 3",
            id="other graded rounds for each model",
        ),
        pytest.param(
            {"tab": "answers", "model": SMALL, "round": P2},
            "On the 2 questions that every round with these grades asked in the same words",
            "use all 3",
            id="a list",
        ),
        pytest.param(
            {"models": [SMALL], "along": "kind", "filters": {"round": [P1]}, "measure": "cost", "all_questions": True},
            "On all 2 questions",
            None,
            id="along the kinds",
        ),
    ],
)
def test_the_sentence_names_only_the_rounds_that_give_the_questions(choice, questions, other):
    [said] = describe(choice, data=PARTLY)
    assert said[:2] == (questions, other)


# Two graded rounds without a question in common, then two whose only common question has no cost.
APART = make_file(a_round(0, Q1), a_round(1, Q2, Q4))
UNPRICED = make_file(a_round(0, an_answer("Q2", cost_usd=None)), a_round(1, an_answer("Q2", cost_usd=None), Q4))
NONE_IN_COMMON = "No question was asked in the same words in every round"


@pytest.mark.parametrize(
    ("data", "choice", "none", "every"),
    [
        pytest.param(APART, {"models": [SMALL]}, NONE_IN_COMMON, "On all 2 questions", id="a chart"),
        pytest.param(
            APART,
            {"tab": "answers", "model": SMALL, "round": APART["rounds"][1]["key"]},
            NONE_IN_COMMON,
            "On all 2 questions",
            id="a list",
        ),
        pytest.param(
            UNPRICED,
            {"models": [SMALL], "measure": "cost"},
            "None of the questions that every round asked in the same words has a figure",
            "On 1 of all 2 questions",
            id="a common question without a figure",
        ),
    ],
)
def test_without_a_common_figure_the_sentence_says_why_and_only_the_link_to_all_the_questions_is_there(
    data, choice, none, every
):
    common, whole = describe(choice, choice | {"all_questions": True}, data=data)
    assert common == (none, "use all 2", None, None)
    assert whole[:2] == (every, None)


def test_the_grades_of_the_other_questions_are_not_denied_when_the_rounds_share_none():
    data = make_file(a_round(0, Q1), a_round(1, Q2), a_round(2, an_answer("Q5")))
    assert describe({"models": [SMALL]}, data=data) == [
        (f"{NONE_IN_COMMON} with these grades", "use all the questions", None, None)
    ]


def test_one_question_is_in_the_singular():
    data = make_file(a_round(0, Q1, an_answer("Q2", question_kind="need", **final(2, graded_by="persons"))))
    said = describe(*({"models": [SMALL], "filters": {"kind": [kind]}} for kind in ("price", "need")), data=data)
    assert said == [
        ("On 1 question", None, None, "Graded by two AI graders. No person read the answer."),
        ("On 1 question", None, None, "Graded by two AI graders. A person read the answer."),
    ]


@pytest.mark.parametrize(
    ("numbers", "said"),
    [
        pytest.param(
            [(20, 20), (20, 20), (20, 20), (25, 25)], "25 for D and 20 for each of the others", id="one is different"
        ),
        pytest.param(
            [(21, 24), (24, 24), (21, 24), (30, 30)],
            "24 for B, 30 for D and 21 of 24 for each of the others",
            id="two are different, and the others have questions without a figure",
        ),
        pytest.param([(20, 20), (21, 21)], "20 for A and 21 for B", id="no two are equal"),
    ],
)
def test_the_lines_with_the_same_number_of_questions_are_named_together(numbers, said):
    totals = [
        {"name": name, "total": total, "asked": asked} for name, (total, asked) in zip("ABCD", numbers, strict=False)
    ]
    question_set = {"kind": "all", "rounds": {"numbers": None, "isChosen": False, "lack": None}}
    call_it = call("parts/question-set.js", "describeQuestions", WORDS, totals, question_set)
    assert run_page([call_it]) == [f"On all the questions, {said}"]


def describe(*choices, data=DATA):
    """For each choice, the words of the questions, of the link, of those without a figure and of the graders."""
    [opening] = run_page([call("state/state.js", "openPage", data)])
    seen = run_page([call("screens/basis.js", "describeBasis", opening | one, opened=True) for one in choices], data)
    return [(one["questions"], one["other"], one["rest"], one["graders"]) for one in seen]

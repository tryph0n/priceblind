"""The pairs of questions of two sides: site/calc/pairs.js, run in Node."""

import pytest
from page_bridge import call, run_page

# Each question of a side: its line in `questions`, and its name. The words and the shop come from QUESTIONS.
QUESTIONS = [
    {"shop_id": shop, "question": words}
    for shop, words in [
        ("tools", "How much is the drill?"),
        ("tools", "How much is the drill?"),  # the same words, with another expected answer
        ("tools", "What does the drill cost?"),
        ("flowers", "How much is the drill?"),
    ]
]


def pair(before, after):
    """[(the name before, the name after, are they the same question?)]"""
    sides = [
        [{"index": index, "question_index": line, "question_id": name} for index, (line, name) in enumerate(side)]
        for side in (before, after)
    ]
    (found,) = run_page([call("calc/pairs.js", "pairQuestions", QUESTIONS, *sides)])
    return [
        (
            one["before"] and one["before"]["question_id"],
            one["after"] and one["after"]["question_id"],
            bool(one["before"] and one["after"]) and one["before"]["question_index"] == one["after"]["question_index"],
        )
        for one in found
    ]


@pytest.mark.parametrize(
    ("before", "after", "pairs"),
    [
        pytest.param([(0, "Q1")], [(0, "Q9")], [("Q1", "Q9", True)], id="the same question under another name"),
        pytest.param([(0, "Q1")], [(1, "Q1")], [("Q1", "Q1", False)], id="another expected answer"),
        pytest.param([(0, "Q1")], [(2, "Q1")], [("Q1", "Q1", False)], id="other words, the same name"),
        pytest.param([(0, "Q1")], [(1, "Q2")], [("Q1", "Q2", False)], id="another name, the same words"),
        pytest.param(
            [(0, "Q1")], [(2, "Q2")], [(None, "Q2", False), ("Q1", None, False)], id="another name and other words"
        ),
        pytest.param(
            [(0, "Q1")], [(3, "Q1")], [(None, "Q1", False), ("Q1", None, False)], id="the same name in another shop"
        ),
        pytest.param(
            [(0, "Q1")],
            [(2, "Q1"), (0, "Q2")],
            [(None, "Q1", False), ("Q1", "Q2", True)],
            id="a name taken again by another question",
        ),
        pytest.param(
            [(0, "Q1")],
            [(1, "Q2"), (2, "Q1")],
            [(None, "Q2", False), ("Q1", "Q1", False)],
            id="old words that come back, beside a new question with the last words",
        ),
    ],
)
def test_a_question_has_one_twin_the_same_one_first_then_its_name_then_its_words(before, after, pairs):
    assert pair(before, after) == pairs

"""What the last round can show, as the tab Data says it. The range comes from `makeShare` of calc/share.js."""

import pytest
from page_bridge import call, run_page

FILE, FUNCTION = "calc/last-round.js", "describeLastRound"


def a_round_of(questions, language="en"):
    """Data with one round: one run, asked each question once."""
    return {
        "rounds": [{}],
        "runs": [{"round": 0}],
        "questions": [{"language": language}] * questions,
        "answers": {"run": [0] * questions, "question_index": list(range(questions))},
    }


@pytest.mark.parametrize(("questions", "points"), [(37, 15), (100, 10)])
def test_a_share_of_the_last_round_is_known_to_these_points_up_or_down(questions, points):
    [made] = run_page([call(FILE, FUNCTION, a_round_of(questions))])
    assert made == {"questions": questions, "points": points, "languages": ["en"]}


def test_only_the_last_round_counts_and_a_question_asked_twice_counts_once():
    data = {
        "rounds": [{}, {}],
        "runs": [{"round": 0}, {"round": 1}, {"round": 1}],
        "questions": [{"language": "de"}, {"language": "fr"}, {"language": "en"}],
        "answers": {"run": [0, 1, 1, 2], "question_index": [0, 1, 2, 1]},
    }
    [made] = run_page([call(FILE, FUNCTION, data)])
    assert (made["questions"], made["languages"]) == (2, ["en", "fr"])

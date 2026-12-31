"""The words of the page: written in Python, with holes that the page fills."""

import pytest
from page_bridge import call, run_page

from benchmarks.stop import Stop
from priceblind import llm
from results_page import rounds, words
from results_page.invented.rows import a_round, an_answer, make_file

WORDS = [{"key": "answers.count", "text": "{seen} right of {total}"}]


def say(key, values):
    return run_page([call("parts/words.js", "say", WORDS, key, values)])[0]


def test_the_page_fills_each_hole_of_a_word_also_with_zero():
    assert say("answers.count", {"seen": 0, "total": "92"}) == "0 right of 92"


def test_a_word_that_does_not_exist_is_an_error_that_names_it():
    with pytest.raises(AssertionError, match=r"Error: The page has no word answers\.cuont"):
        say("answers.cuont", {})


@pytest.mark.parametrize(
    "values",
    [
        pytest.param({"seen": 66}, id="undefined"),
        pytest.param({"seen": 66, "total": None}, id="null"),
        pytest.param({"seen": 66, "total": ""}, id="an empty text"),
    ],
)
def test_a_hole_with_no_value_is_an_error_that_names_the_word_and_the_hole(values):
    with pytest.raises(AssertionError, match=r"Error: The word answers\.count has no value for \{total\}"):
        say("answers.count", values)


@pytest.mark.parametrize(
    "text",
    [
        pytest.param("", id="empty"),
        pytest.param("{seen right", id="a hole that is not closed"),
        pytest.param("{Seen} right", id="a hole with a name that the page does not fill"),
    ],
)
def test_a_text_that_would_show_its_braces_or_nothing_stops_and_is_named(text):
    with pytest.raises(Stop, match=r"The word answers\.count is empty or has a hole"):
        words.check_text("answers.count", text)


def test_each_way_of_asking_a_provider_has_its_words_in_the_conditions():
    assert {f"conditions.api_{way}" for way in llm.WAYS} <= {word["key"] for word in words.load()}


def test_each_change_between_two_rounds_and_each_share_has_its_words_in_explore():
    measures = make_file(a_round(1, an_answer()))["measures"]
    shares = [one["key"] for one in measures if one["calculation"].startswith("share")]
    needed = {f"explore.change_{word}" for word in rounds.WORDS} | {f"explore.seen_{key}" for key in shares}

    assert len(shares) > 1
    assert needed <= {word["key"] for word in words.load()}

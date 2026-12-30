"""A view of the page as an address: it can be sent, opened again, and it says what the page cannot follow in it."""

from urllib.parse import urlencode

import pytest
from page_bridge import call, run_page

from results_page.invented.rows import a_round, an_answer, final, make_file, provisional

# A name with each character that an address writes in another way.
SMALL = "INVENTED/petit modèle & co + 1 #?%="
LARGE, *OTHERS = [f"INVENTED/{name}" for name in ("large", "medium", "tiny", "huge")]
TOOLS, FLOWERS = "INVENTED_tool_shop", "INVENTED_flower_shop"
GRADERS, READER = f"graders:{'r' * 64}", "provisional:INVENTED/reader"


def ask(day, model, shop):
    """A run that asks two questions, a price and a need. The runs of one day are one round, whose key is the first."""
    run_id = f"{day}-{model}-{shop}"
    answers = an_answer("Q1", **final(2), **provisional(2)), an_answer("Q2", question_kind="need", **final(0))
    return a_round(day, *answers, run_id=run_id, series=run_id, model_id=model, shop_id=shop)


# Eight rounds of the small model in two shops. The others were asked in the last round only.
DATA = make_file(
    *(ask(day, SMALL, shop) for day in range(8) for shop in (TOOLS, FLOWERS)),
    *(ask(7, model, TOOLS) for model in (LARGE, *OTHERS)),
)
ROUND = [one["key"] for one in DATA["rounds"]]

[OPENING] = run_page([call("state/state.js", "openPage", DATA)])
CHART = OPENING | {"models": [SMALL], "marks": {SMALL: 0}}
READING = CHART | {"tab": "answers", "model": SMALL, "round": ROUND[7]}
# No key has the value that it has when the page opens.
FULL = {
    "tab": "answers",
    "measure": "cost",
    "along": "kind",
    "split_by": "shop",
    "numbers": True,
    "models": [SMALL, LARGE],
    "marks": {TOOLS: 2, FLOWERS: 1},
    "point": {"line": FLOWERS, "at": "need"},
    "filters": {"round": [ROUND[2], ROUND[7]], "result": ["wrong", "right"], "source": [GRADERS]},
    "all_questions": True,
    "model": SMALL,
    "round": ROUND[7],
    "series": 1,
    "against": {"model": LARGE, "round": ROUND[7]},
    "answer": {"shop_id": TOOLS, "question_id": "Q2", "is_against": True},
}


def read(*addresses, data=DATA):
    """What each address gives: {state, problems}."""
    return run_page([call("state/address.js", "read", data, address) for address in addresses])


def send(*states, data=DATA):
    """What a person who gets the address of each state sees."""
    return read(*run_page([call("state/address.js", "write", data, state) for state in states]), data=data)


def link(tab, *choices):
    """An address as somebody sent it: its form must stay, or the links that are already sent stop to work."""
    return f"#{tab}?{urlencode(choices)}"


@pytest.mark.parametrize("state", [pytest.param(FULL, id="a value in every key"), pytest.param(OPENING, id="empty")])
def test_a_state_is_the_same_after_its_address(state):
    assert send(state) == [{"state": state, "problems": []}]


def test_the_state_of_the_test_has_a_value_in_every_key():
    assert [key for key in OPENING if FULL[key] == OPENING[key]] == []
    assert FULL.keys() == OPENING.keys()


def test_a_filter_that_is_only_in_the_data_is_in_the_address():
    language = {"key": "language", "label": "Language", "reads": "run", "column": "shop_language"}
    language |= {"tabs": ["explore"], "is_more": True, "values": [{"key": "en", "label": "English"}]}
    state = CHART | {"filters": {"language": ["en"]}}
    [seen] = send(state, data=DATA | {"filters": [*DATA["filters"], language]})
    assert seen == {"state": state, "problems": []}


SMALL_TICKED = ("models", SMALL)
OF_SMALL = ("model", SMALL), ("round", ROUND[7])
FOUR = [LARGE, *OTHERS]


@pytest.mark.parametrize(
    ("address", "word", "values", "state"),
    [
        pytest.param(link("nowhere", SMALL_TICKED), "tab", {}, CHART, id="tab"),
        pytest.param(link("explore", SMALL_TICKED, ("measure", "x")), "measure", {}, CHART, id="measure"),
        pytest.param(link("explore", SMALL_TICKED, ("along", "x")), "way", {}, CHART, id="way to draw"),
        pytest.param(
            link("explore", SMALL_TICKED, ("along", "shop"), ("split_by", "shop")),
            "same_way",
            {"line": "model", "along": "over the rounds"},
            CHART,
            id="the same thing in the two ways to draw",
        ),
        pytest.param(link("explore", SMALL_TICKED, ("models", "x")), "model", {}, CHART, id="one of two models"),
        pytest.param(
            link("explore", *(("models", model) for model in (*FOUR, SMALL))),
            "most_models",
            {"most": 4},
            OPENING | {"models": FOUR, "marks": {model: mark for mark, model in enumerate(FOUR)}},
            id="five models",
        ),
        pytest.param(link("explore", SMALL_TICKED, ("filter.x", "y")), "choice", {}, CHART, id="filter"),
        pytest.param(
            link("explore", SMALL_TICKED, ("filter.shop", TOOLS), ("filter.shop", "x")),
            "value",
            {"filter": "Shop"},
            CHART | {"filters": {"shop": [TOOLS]}},
            id="one of two values of a filter",
        ),
        pytest.param(
            link("explore", SMALL_TICKED, ("filter.source", READER), ("filter.source", GRADERS)),
            "one_value",
            {"filter": "Who graded"},
            CHART | {"filters": {"source": [GRADERS]}},
            id="two sources, the first one of the page",
        ),
        pytest.param(
            link("explore", SMALL_TICKED, ("measure", "right"), ("measure", "cost")),
            "choice",
            {},
            CHART,
            id="two measures",
        ),
        pytest.param(
            link("explore", SMALL_TICKED, ("filter.source", "x")), "value", {"filter": "Who graded"}, CHART, id="source"
        ),
        pytest.param(link("explore", SMALL_TICKED, ("filter.result", "right")), "choice", {}, CHART, id="other tab"),
        pytest.param(
            link("explore", SMALL_TICKED, ("point_line", LARGE), ("point_at", ROUND[7])),
            "point",
            {},
            CHART,
            id="point of a line that is not drawn",
        ),
        pytest.param(link("explore", SMALL_TICKED, ("mark.4", SMALL)), "choice", {}, CHART, id="mark"),
        pytest.param(link("explore", SMALL_TICKED, ("mark.0", "x")), "choice", {}, CHART, id="mark of no line"),
        pytest.param(
            link("explore", SMALL_TICKED, ("mark.0", SMALL), ("mark.1", SMALL)),
            "choice",
            {},
            CHART | {"marks": {SMALL: 1}},
            id="two marks of one line",
        ),
        pytest.param(link("explore", SMALL_TICKED, *OF_SMALL), "choice", {}, CHART, id="choice of Answers in Explore"),
        pytest.param(
            link("answers", SMALL_TICKED, ("model", SMALL), ("round", "x")),
            "round",
            {},
            READING | {"round": None},
            id="round",
        ),
        pytest.param(
            link("answers", SMALL_TICKED, ("model", LARGE), ("round", ROUND[0])),
            "not_asked",
            {},
            READING | {"model": LARGE},
            id="round that did not ask the model, which has only one",
        ),
        pytest.param(
            link("answers", SMALL_TICKED, *OF_SMALL, ("filter.round", ROUND[3])),
            "other_rounds",
            {},
            READING,
            id="round that is not one of the chosen rounds",
        ),
        pytest.param(link("answers", SMALL_TICKED, *OF_SMALL, ("series", "-1")), "choice", {}, READING, id="series"),
        pytest.param(
            link("answers", SMALL_TICKED, *OF_SMALL, ("series", "2")), "series", {}, READING, id="more series"
        ),
        pytest.param(
            link("answers", SMALL_TICKED, *OF_SMALL, ("answer_side", "against")), "choice", {}, READING, id="no answer"
        ),
        pytest.param(
            link("answers", SMALL_TICKED, *OF_SMALL, ("against_model", LARGE), ("against_round", ROUND[0])),
            "against",
            {},
            READING,
            id="other side of a comparison",
        ),
        pytest.param(
            link("answers", SMALL_TICKED, *OF_SMALL, ("answer_shop", TOOLS), ("answer", "Q9")),
            "answer",
            {},
            READING,
            id="open answer",
        ),
        pytest.param(
            link("answers", SMALL_TICKED, *OF_SMALL, ("answer", "Q1")), "answer", {}, READING, id="answer of no shop"
        ),
    ],
)
def test_a_choice_that_the_page_cannot_follow_says_so_and_the_rest_stays(address, word, values, state):
    assert read(address) == [{"state": state, "problems": [{"word": word, "values": values}]}]
    # `say` stops when the page has no sentence of this name, or one with another hole.
    run_page([call("parts/words.js", "say", DATA["words"], f"address.{word}", values)])


@pytest.mark.parametrize("name", ["__proto__", "constructor"])
def test_a_name_that_each_object_inherits_is_an_unknown_name(name):
    keys = "measure", "along", "split_by", "models", "mark.0", "filter.shop", f"filter.{name}", name
    [seen] = read(link(name, *((key, name) for key in keys)))
    assert seen["state"] == OPENING
    words = {problem["word"] for problem in seen["problems"]}
    assert words == {"tab", "measure", "way", "model", "value", "choice"}


def test_a_link_shows_the_same_chart_when_another_measure_or_way_comes_first():
    [address] = run_page([call("state/address.js", "write", DATA, CHART)])
    later = DATA | {key: DATA[key][::-1] for key in ("measures", "along", "split_by")}
    assert read(address, data=later) == [{"state": CHART, "problems": []}]


def test_with_more_lines_than_marks_no_line_gets_a_new_one():
    lines = ["a", "b", "c", "d", "e"]
    assert run_page([call("state/lines.js", "giveMarks", {"b": 1}, lines, 4)]) == [{"b": 1}]

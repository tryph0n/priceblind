"""A view of the page as an address: it can be sent, opened again, and it says what the page cannot follow in it."""

from urllib.parse import urlencode

import pytest
from page_bridge import a_view, call, run_page

from results_page.invented.rows import a_round, an_answer, final, make_file, provisional

# A name with each character that an address writes in another way.
SMALL = "INVENTED/petit modèle & co + 1 #?%="
LARGE, *OTHERS = [f"INVENTED/{name}" for name in ("large", "medium", "tiny", "huge")]
TOOLS, FLOWERS = "INVENTED_tool_shop", "INVENTED_flower_shop"
GRADERS, READER = f"graders:{'r' * 64}", "provisional:INVENTED/reader"


TWO = an_answer("Q1", **final(2), **provisional(2)), an_answer("Q2", question_kind="need", **final(0))


def ask(day, model, shop, *answers, **changes):
    """A run that asks a price and a need, or these. The runs of one day are one round, whose key is the first."""
    run_id = f"{day}-{model}-{shop}"
    return a_round(day, *(answers or TWO), run_id=run_id, series=run_id, model_id=model, shop_id=shop, **changes)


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
    "chart_filters": {"source": [], "shop": [FLOWERS, TOOLS]},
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


def change(state, **choice):
    return run_page([call("state/change.js", "change", DATA, state, choice)])[0]


def open_answers(state, **figure):
    return run_page([call("state/change.js", "openAnswers", DATA, state, figure)])[0]


def go_to_tab(state, tab):
    return run_page([call("state/change.js", "goToTab", DATA, state, tab)])[0]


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
    only_in_the_data = {"key": "only_in_the_data", "label": "Language", "reads": "run", "column": "shop_language"}
    only_in_the_data |= {"tabs": ["explore"], "is_more": True, "values": [{"key": "en", "label": "English"}]}
    state = CHART | {"filters": {"only_in_the_data": ["en"]}}
    [seen] = send(state, data=DATA | {"filters": [*DATA["filters"], only_in_the_data]})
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
            link("explore", SMALL_TICKED, ("split_by", "x"), ("mark.0", TOOLS)),
            "way",
            {},
            CHART,
            id="mark of a link whose way is lost",
        ),
        pytest.param(
            link("answers", SMALL_TICKED, ("model", LARGE), ("round", ROUND[1]), ("filter.round", ROUND[1])),
            "not_asked",
            {},
            READING | {"model": LARGE},
            id="round replaced",
        ),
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


def test_a_line_keeps_its_mark_when_another_goes_and_a_new_one_takes_the_first_free():
    three = change(OPENING, models=[SMALL, LARGE, OTHERS[0]])
    assert three["marks"] == {SMALL: 0, LARGE: 1, OTHERS[0]: 2}
    two = change(three, models=[LARGE, OTHERS[0]])
    assert two["marks"] == {LARGE: 1, OTHERS[0]: 2}
    assert change(two, models=[LARGE, OTHERS[0], SMALL])["marks"] == {SMALL: 0, LARGE: 1, OTHERS[0]: 2}


@pytest.mark.parametrize(
    ("chart", "figure", "filters"),
    [
        pytest.param({"point": {"line": SMALL, "at": ROUND[3]}}, {}, {}, id="a line for each model"),
        pytest.param(
            {"split_by": "shop", "point": {"line": FLOWERS, "at": ROUND[3]}},
            {},
            {"shop": [FLOWERS]},
            id="a line for each shop",
        ),
        pytest.param(
            {"split_by": "kind", "point": {"line": "need", "at": ROUND[3]}},
            {},
            {"kind": ["need"]},
            id="a line for each kind",
        ),
        pytest.param(
            {"along": "kind", "point": {"line": SMALL, "at": "need"}},
            {"round": ROUND[3]},
            {"kind": ["need"]},
            id="points along the kinds",
        ),
        pytest.param(
            {"along": "shop", "point": {"line": SMALL, "at": FLOWERS}},
            {"round": ROUND[3]},
            {"shop": [FLOWERS]},
            id="points along the shops",
        ),
    ],
)
def test_a_point_opens_the_answers_of_its_model_its_round_and_its_filter(chart, figure, filters):
    seen = open_answers(change(CHART, **chart), **figure)
    assert (seen["tab"], seen["model"], seen["round"], seen["filters"]) == ("answers", SMALL, ROUND[3], filters)


def view_of(state, models):
    """What the calculations read of a state: the models are one of the filters."""
    names = "measure", "along", "split_by", "all_questions", "round", "series"
    return a_view(**{name: state[name] for name in names}, filters={**state["filters"], "model": models})


@pytest.mark.parametrize(
    ("along", "split_by"), [("round", "model"), ("round", "shop"), ("round", "kind"), ("shop", "kind")]
)
def test_each_point_of_a_state_opens_as_many_answers_as_it_counts(along, split_by):
    """The two chosen rounds have Q2 to Q4 in common, and the three only Q3 and Q4. Another model is there too."""
    q1, q2, q3 = (an_answer(f"Q{number}", **final(grade)) for number, grade in ((1, 2), (2, 0), (3, 2)))
    q4, q5 = (an_answer(name, question_kind="need", **final(0)) for name in ("Q4", "Q5"))
    data = make_file(
        *(ask(0, model, TOOLS, q1, q2, q3, q4) for model in (SMALL, LARGE)),
        *(ask(1, model, TOOLS, q2, q3, q4, q5) for model in (SMALL, LARGE)),
        ask(1, SMALL, FLOWERS, q1, q5),
        ask(2, SMALL, TOOLS, q3, q4),
    )
    chosen = {"round": [one["key"] for one in data["rounds"][:2]]}
    choice = {"models": [SMALL], "along": along, "split_by": split_by, "filters": chosen}
    [state] = run_page([call("state/change.js", "change", data, OPENING, choice)])
    [chart] = run_page([call("calc/points.js", "makeChart", view_of(state, state["models"]), opened=True)], data)

    points = [(line["key"], point) for line in chart["lines"] for point in line["points"]]
    choices = [{"point": {"line": line, "at": point["at"]}} for line, point in points]
    with_point = run_page([call("state/change.js", "change", data, state, one) for one in choices])
    source = {"source": [chart["source"]]}
    figures = [
        {"round": chart["round"], "series": chart["series"], "filters": filters}
        for filters in (source, source | {"result": ["right"]})
    ]
    readings = run_page(
        [call("state/change.js", "openAnswers", data, one, figure) for figure in figures for one in with_point]
    )
    views = [view_of(reading, [reading["model"]]) for reading in readings]
    lists = run_page([call("calc/list.js", "listQuestions", view, opened=True) for view in views], data)

    expected = [point["questions"] for _, point in points] + [point["seen"] for _, point in points]
    assert expected
    assert [len(asked["lines"]) for asked in lists] == expected


def test_a_point_of_a_round_without_a_grade_opens_its_answers_when_it_has_fewer_series_than_the_graded_one():
    q1, ungraded = an_answer("Q1", **final(2)), an_answer("Q1")
    data = make_file(
        ask(0, SMALL, TOOLS, q1),
        a_round(0, q1, run_id="again", series="again", model_id=SMALL),
        ask(1, SMALL, TOOLS, ungraded),
    )
    graded, last = [one["key"] for one in data["rounds"]]
    costs = OPENING | {"measure": "cost", "models": [SMALL], "marks": {SMALL: 0}}
    [chart] = run_page([call("calc/points.js", "makeChart", view_of(costs, [SMALL]), opened=True)], data)
    assert [point["at"] for point in chart["lines"][0]["points"]] == [graded, last]

    states = [costs | {"point": {"line": SMALL, "at": at}} for at in (graded, last)]
    figure = {"series": chart["series"], "filters": {"source": [chart["source"]]}}
    readings = run_page([call("state/change.js", "openAnswers", data, state, figure) for state in states])

    assert [(one["model"], one["round"], one["series"]) for one in readings] == [
        (SMALL, graded, 2),
        (SMALL, last, None),
    ]


@pytest.mark.parametrize(
    ("models", "model"),
    [pytest.param([SMALL], SMALL, id="one model"), pytest.param([SMALL, LARGE], None, id="two models")],
)
def test_without_a_point_the_answers_ask_for_the_round(models, model):
    seen = open_answers(change(OPENING, models=models), series=1)
    assert (seen["model"], seen["round"]) == (model, None)
    assert seen["series"] is None


def test_the_answers_keep_the_rounds_that_gave_the_questions_also_after_the_address():
    two = {"round": [ROUND[3], ROUND[5]]}
    chart = change(CHART, filters=two, point={"line": SMALL, "at": ROUND[5]})
    reading = open_answers(chart, series=1, filters={"fault": ["danger"], "source": [GRADERS]})
    assert reading["filters"] == two | {"fault": ["danger"], "source": [GRADERS]}
    assert (reading["round"], reading["series"]) == (ROUND[5], 1)
    assert send(reading) == [{"state": reading, "problems": []}]


@pytest.mark.parametrize(
    ("choice", "changed"),
    [
        pytest.param({"model": LARGE}, {"model": LARGE, "round": ROUND[7], "filters": {}}, id="a model of one round"),
        pytest.param({"round": ROUND[5]}, {"round": ROUND[5]}, id="a round of the chosen ones"),
        pytest.param({"round": ROUND[0]}, {"round": ROUND[0], "filters": {}}, id="another round ends their choice"),
        pytest.param({"filters": {}}, {"filters": {}}, id="a filter"),
        pytest.param({"round": None}, {"round": None}, id="no round"),
    ],
)
def test_a_choice_in_answers_ends_the_number_of_series_and_what_does_not_go_with_it(choice, changed):
    before = READING | {"round": ROUND[3], "series": 1, "filters": {"round": [ROUND[3], ROUND[5]]}}
    assert change(before, **choice) == before | {"series": None} | changed


@pytest.mark.parametrize(
    ("second", "expected"),
    [
        pytest.param({}, None, id="two rounds asked it"),
        pytest.param({"repeat": 1, "program_sha256": "0" * 64}, 0, id="one round and its repeat asked it"),
    ],
)
def test_a_model_that_the_round_did_not_ask_gets_its_only_round_or_none(second, expected):
    data = make_file(ask(0, SMALL, TOOLS), ask(1, SMALL, TOOLS, **second), ask(2, LARGE, TOOLS))
    keys = [one["key"] for one in data["rounds"]]
    before = READING | {"model": LARGE, "round": keys[2]}
    [seen] = run_page([call("state/change.js", "change", data, before, {"model": SMALL})])
    assert (seen["model"], seen["round"]) == (SMALL, None if expected is None else keys[expected])


@pytest.mark.parametrize(
    ("choice", "word"),
    [
        pytest.param({"models": ["x"]}, "model", id="a name of a list"),
        pytest.param(
            {"answer": {"shop_id": TOOLS, "question_id": "Q9", "is_against": False}}, "answer", id="an open answer"
        ),
    ],
)
def test_a_choice_that_is_not_in_the_data_is_an_error(choice, word):
    with pytest.raises(AssertionError, match=f"names a {word} that is not in the data"):
        change(READING, **choice)


@pytest.mark.parametrize(
    "choice",
    [
        pytest.param({"answer": None}, id="the visitor closes it"),
        pytest.param({"model": LARGE}, id="another model, which this shop was not asked"),
    ],
)
def test_an_open_answer_closes_with_no_error(choice):
    opened = READING | {"answer": {"shop_id": FLOWERS, "question_id": "Q1", "is_against": False}}
    assert change(opened, **choice) == opened | choice | {"answer": None}


@pytest.mark.parametrize(
    ("ticked", "read_model", "models"),
    [
        pytest.param([SMALL, LARGE], LARGE, [SMALL, LARGE], id="one of the ticked models"),
        pytest.param([SMALL], LARGE, [LARGE], id="another model"),
    ],
)
def test_the_chart_opens_with_the_model_that_was_read(ticked, read_model, models):
    reading = change(READING, models=ticked, model=read_model)
    seen = go_to_tab(reading, "explore")
    assert (seen["tab"], seen["models"], seen["model"], seen["round"]) == ("explore", models, None, None)


BY_SHOP = {"split_by": "shop", "point": {"line": FLOWERS, "at": ROUND[3]}}


@pytest.mark.parametrize(
    ("chart", "figure"),
    [
        pytest.param(BY_SHOP, {}, id="a filter that the chart did not have"),
        pytest.param(BY_SHOP | {"filters": {"shop": [FLOWERS, TOOLS]}}, {}, id="one of the two shops of the chart"),
        pytest.param(BY_SHOP, {"filters": {"source": [GRADERS], "fault": ["danger"]}}, id="the filters of a figure"),
    ],
)
def test_the_return_to_the_chart_gives_it_as_it_was(chart, figure):
    before = change(CHART, **chart)
    [link_to_answers] = send(open_answers(before, **figure))
    answers = link_to_answers["state"]

    assert answers["filters"]["shop"] == [FLOWERS]
    assert go_to_tab(answers, "explore") == before
    assert go_to_tab(go_to_tab(answers, "data"), "explore") == before


@pytest.mark.parametrize(
    ("chosen", "on_chart"),
    [
        pytest.param(
            {"shop": [FLOWERS], "kind": ["need"]},
            {"shop": [FLOWERS, TOOLS], "kind": ["need"]},
            id="a filter beside that of the point",
        ),
        pytest.param({"shop": [TOOLS]}, {"shop": [TOOLS]}, id="other values in place of that of the point"),
        pytest.param({}, {}, id="no filter"),
    ],
)
def test_a_filter_that_the_visitor_chose_in_answers_stays_on_the_chart(chosen, on_chart):
    before = change(CHART, **BY_SHOP, filters={"shop": [FLOWERS, TOOLS]})
    returned = go_to_tab(change(open_answers(before), filters=chosen), "explore")
    assert returned["filters"] == on_chart


def test_the_tab_of_the_answers_leaves_out_chosen_rounds_that_did_not_ask_the_model():
    chart = change(OPENING, models=[LARGE], filters={"round": [ROUND[3], ROUND[5]]})
    reading = go_to_tab(chart, "answers")
    assert (reading["model"], reading["round"], reading["filters"]) == (LARGE, ROUND[7], {})
    # The visitor clicked and followed no link, so no sentence speaks of one.
    assert send(reading) == [{"state": reading, "problems": []}]


def test_the_answers_come_back_as_they_were_after_the_page_of_the_data():
    assert go_to_tab(go_to_tab(READING, "data"), "answers") == READING


def test_the_address_of_the_skip_link_is_no_address():
    # "#main" is where the link goes when the script has not run yet, or when it opens in a new tab.
    [skipped, opened] = read("#main", "")
    assert skipped == opened
    assert skipped["problems"] == []

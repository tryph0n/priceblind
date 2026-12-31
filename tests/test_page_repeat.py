"""What the page chooses by itself when a round was asked again, and what it says of it, run in Node."""

import pytest
from page_bridge import a_view, call, run_page

from results_page.invented.rows import a_round, an_answer, final, make_file, provisional

SMALL, LARGE, MEDIUM = "INVENTED/small", "INVENTED/large", "INVENTED/medium"
ONE, AGAIN = f"{SMALL} one", f"{SMALL} again"  # the round and its repeat, by their first run
PERSONS, GRADERS = f"persons:{'r' * 64}", f"graders:{'r' * 64}"


def a_series(day, name, model=SMALL, graded_by="persons", harm=(), questions=6, **changes):
    """One model asked once. Its first answer has these faults."""
    grades = [final(0 if harm else 2, harm, graded_by), *[final(2, graded_by=graded_by)] * (questions - 1)]
    answers = [an_answer(f"Q{number}", **grade) for number, grade in enumerate(grades)]
    return a_round(day, *answers, run_id=f"{model} {name}", series=name, model_id=model, **changes)


def a_repeat(**changes):
    """Round 1 asked again once, for the small model alone."""
    return a_series(3, "again", repeat=1, program_sha256="1" * 64, **changes)


# Two models are asked three times. The third series of the small one holds the only danger.
ROUND = (
    *[a_series(1, name, harm=harm) for name, harm in (("one", ()), ("two", ()), ("three", ["danger"]))],
    *[a_series(1, name, LARGE) for name in ("one", "two", "three")],
)
WITHOUT = make_file(*ROUND)
[FIRST] = [one["key"] for one in WITHOUT["rounds"]]


def open_explore(data, along):
    """The share of dangers of both models, as Explore opens it."""
    [opening] = run_page([call("state/state.js", "openPage", data)])
    state = opening | {"models": [LARGE, SMALL], "measure": "danger", "along": along}
    return run_page([call("state/chart.js", "openChart", state, opened=True)], data)[0]


@pytest.mark.parametrize("graded_by", ["graders", "persons"])
def test_the_page_opens_over_the_rounds_with_the_grades_the_series_and_the_point_of_the_round(graded_by):
    opened = open_explore(make_file(*ROUND, a_repeat(graded_by=graded_by)), "round")
    chart, expected = opened["chart"], open_explore(WITHOUT, "round")
    assert (chart["source"], chart["series"], opened["shown"]) == (PERSONS, 3, {"line": SMALL, "at": FIRST})
    of_round = [line | {"points": line["points"][:1]} for line in chart["lines"]]
    assert of_round == expected["chart"]["lines"]
    assert [(line["key"], line["points"][0]["seen"]) for line in of_round] == [(LARGE, 0), (SMALL, 1)]


@pytest.mark.parametrize("along", ["shop", "kind"])
def test_the_chart_of_one_round_is_that_of_the_round_with_all_its_models(along):
    opened = open_explore(make_file(*ROUND, a_repeat()), along)
    assert (opened["chart"]["round"], len(opened["chart"]["lines"])) == (FIRST, 2)
    assert opened == open_explore(WITHOUT, along)


@pytest.mark.parametrize(
    ("graded", "filters", "found"),
    [
        pytest.param("persons", {"round": [AGAIN]}, (AGAIN, GRADERS, 1), id="only the repeat"),
        pytest.param("persons", {"source": [GRADERS]}, (ONE, GRADERS, None), id="the source of the repeat"),
        pytest.param(None, {}, (ONE, None, None), id="nothing, and only the repeat has grades"),
    ],
)
def test_a_repeat_gives_the_round_and_the_grades_only_when_the_visitor_kept_only_repeats(graded, filters, found):
    first = a_series(1, "one") if graded else a_round(1, an_answer(), run_id=ONE)
    view = a_view(along="shop", filters=filters)
    [asked] = run_page(
        [call("calc/lines.js", "makeLines", view, opened=True)], make_file(first, a_repeat(graded_by="graders"))
    )
    assert (asked["round"], asked["source"], asked["series"]) == found


def test_a_repeat_with_fewer_questions_takes_none_away_from_its_round():
    data = make_file(a_series(1, "one"), a_repeat(questions=5))
    [chart] = run_page([call("calc/points.js", "makeChart", a_view(), opened=True)], data)
    assert [point["total"] for line in chart["lines"] for point in line["points"]] == [6, 5]


def test_the_words_the_table_and_the_tab_data_read_the_last_round_and_not_its_repeat():
    data, view = make_file(a_series(1, "one"), a_repeat(questions=5)), a_view()
    chart, basis, last = run_page(
        [
            call("calc/points.js", "makeChart", view, opened=True),
            call("calc/basis.js", "countPoints", view, opened=True),
            call("calc/last-round.js", "describeLastRound", data),
        ],
        data,
    )
    [[small]] = run_page([call("calc/measures.js", "measureAll", view, chart, [SMALL], opened=True)], data)
    assert (basis["lines"][0]["round"], basis["lines"][0]["total"]) == ("1", 6)
    assert small["rounds"] == [ONE]
    assert last["questions"] == 6


@pytest.mark.parametrize(
    ("graded", "harm", "found"),
    [
        pytest.param(0, (), AGAIN, id="only the repeat has a figure"),
        pytest.param(2, (), ONE, id="the round has too few questions for a point"),
        pytest.param(6, None, AGAIN, id="the grades of the round do not name the faults"),
    ],
)
def test_with_the_grader_of_the_repeat_the_box_the_sentence_and_the_table_say_the_same_round(graded, harm, found):
    """An AI graded the six answers of the repeat, and this many of the round, whose answers persons read too."""
    of_persons, of_ai = final(2, graded_by="persons"), provisional(2, harm)
    answers = [an_answer(f"Q{at}", **of_persons | (of_ai if at < graded else {})) for at in range(6)]
    again = [an_answer(f"Q{at}", **provisional(2)) for at in range(6)]
    data = make_file(
        a_round(1, *answers, run_id=ONE), a_round(3, *again, run_id=AGAIN, repeat=1, program_sha256="1" * 64)
    )
    [source] = [one["key"] for one in data["sources"] if one["graded_by"] == "provisional"]
    [opening] = run_page([call("state/state.js", "openPage", data)])
    state = opening | {"models": [SMALL], "filters": {"source": [source]}, "all_questions": True}
    [opened] = run_page([call("state/chart.js", "openChart", state, opened=True)], data)
    basis, [table] = run_page(
        [
            call("calc/basis.js", "countPoints", opened["view"], opened=True),
            call("calc/measures.js", "measureAll", opened["view"], opened["chart"], [SMALL], opened=True),
        ],
        data,
    )
    names = {"1": ONE, "2": AGAIN}
    assert (opened["shown"]["at"], names[basis["lines"][0]["round"]], table["rounds"]) == (found, found, [found])


def test_a_repeat_opens_against_its_round_with_the_counts_of_the_series_that_both_have():
    """The round was asked twice, and a round of another program is between the two."""
    full, wrong, danger = final(2), final(0), final(0, ["danger"])
    asked = {
        # The first answers, then those of the second series of the round, which the repeat does not have.
        "one": (1, {"Q1": full, "Q2": full, "Q3": wrong, "Q4": full}, {}),
        "two": (1, {"Q1": danger, "Q2": full, "Q3": wrong, "Q4": full}, {}),
        "other program": (2, {"Q1": wrong, "Q2": wrong, "Q3": wrong, "Q4": wrong}, {}),
        "again": (3, {"Q1": full, "Q2": wrong, "Q3": full, "Q4": danger}, {"repeat": 1, "program_sha256": "1" * 64}),
    }
    data = make_file(
        *[
            a_round(
                day, *[an_answer(key, **grade) for key, grade in grades.items()], run_id=name, series=name, **changes
            )
            for name, (day, grades, changes) in asked.items()
        ]
    )
    first = {"model": SMALL, "round": "again"}
    [against] = run_page([call("state/other-side.js", "findOther", first, {}, opened=True)], data)
    chosen = {"first": first, "against": against, "filters": {}}
    [found] = run_page([call("calc/compare.js", "compare", chosen, opened=True)], data)
    assert against == {"model": SMALL, "round": "one"}
    assert {group: number for group, number in found["counts"].items() if number} == {
        "same": 1,
        "worse": 2,
        "better": 1,
    }
    assert not any(row["has_fault_in_another_try"] for row in found["rows"])


@pytest.mark.parametrize(
    ("changes", "day"),
    [
        pytest.param({}, "8 Jan 2027, a repeat of round 1", id="of a round of the data"),
        pytest.param(
            {"model_options": "{}"}, "8 Jan 2027, a repeat of an older round", id="of a round not in the data"
        ),
    ],
)
def test_the_day_of_a_repeat_names_the_round_that_it_asks_again(changes, day):
    again = a_round(3, an_answer(), run_id=AGAIN, repeat=1, program_sha256="1" * 64, **changes)
    data = make_file(a_round(1, an_answer(), run_id=ONE), a_round(2, an_answer()), again)
    said = run_page([call("screens/rounds.js", "describeDay", data, key) for key in (ONE, AGAIN)])
    assert said == ["6 Jan 2027", day]


@pytest.mark.parametrize(
    ("graded_by", "changed", "under"),
    [
        pytest.param("persons", "Nothing changed on our side since round 1.", [], id="a figure"),
        pytest.param("graders", "Changed since round 1: graders.", ["since round 1", "graders"], id="no figure"),
    ],
)
def test_the_box_and_the_notes_of_the_chart_name_the_round_that_a_repeat_asks_again(graded_by, changed, under):
    data = make_file(a_series(1, "one"), a_series(2, "other program"), a_repeat(graded_by=graded_by))
    [opening] = run_page([call("state/state.js", "openPage", data)])
    state = opening | {"models": [SMALL], "marks": {SMALL: 0}, "point": {"line": SMALL, "at": AGAIN}}
    [opened] = run_page([call("state/chart.js", "openChart", state, opened=True)], data)
    [changes] = run_page([call("state/chart.js", "listLineChanges", opened, opened=True)], data)
    box, notes, drawn = run_page(
        [
            call("screens/chosen-point.js", "describePoint", data, state, opened, changes),
            call("screens/chart-notes.js", "listNotes", data, state, opened, None),
            call("screens/chart-figures.js", "makeFigures", data, state, opened, changes, "INVENTED title"),
        ]
    )
    named = "Round 3 is a repeat of round 1."
    assert (box["figure"] is None) is (graded_by == "graders")
    assert box["more"][-2:] == [named, changed]
    assert notes[-1].startswith(named)
    assert drawn["figures"]["rounds"][-1]["changes"] == under


THRICE = [a_series(3, name, repeat=1, program_sha256="1" * 64) for name in ("again", "again two", "again three")]


@pytest.mark.parametrize(
    ("measure", "runs", "is_fewer"),
    [
        pytest.param("danger", [*ROUND, a_repeat()], True, id="faults over fewer tries"),
        pytest.param("danger", [*ROUND, *THRICE], False, id="as many tries as the round"),
        pytest.param("danger", [*ROUND[:4], a_repeat()], False, id="a round read with as few, as its other model"),
        pytest.param("right", [*ROUND, a_repeat()], False, id="a share of the first tries"),
    ],
)
def test_the_chart_and_its_box_say_that_a_repeat_has_fewer_tries_only_where_its_share_is_lower_for_it(
    measure, runs, is_fewer
):
    data = make_file(*runs)
    [opening] = run_page([call("state/state.js", "openPage", data)])
    state = opening | {"models": [LARGE, SMALL], "measure": measure, "point": {"line": SMALL, "at": AGAIN}}
    [opened] = run_page([call("state/chart.js", "openChart", state, opened=True)], data)
    [note], box = run_page(
        [
            call("screens/chart-notes.js", "describeRepeats", data, state, opened),
            call("screens/chosen-point.js", "describePoint", data, state, opened, []),
        ]
    )
    fewer = f"{SMALL} had fewer tries of each question than in round 1"
    assert [fewer in said for said in (note, " ".join(box["more"]))] == [is_fewer, is_fewer]


# Round 2 asked the large model alone, with other options, and the repeat asks it with these.
OPTIONS = {"model_options": "{}", "program_sha256": "1" * 64}
TWO_ROUNDS = make_file(
    *ROUND,
    a_series(1, "one", MEDIUM),
    *[a_series(2, name, LARGE, **OPTIONS) for name in ("one more", "two more", "three more")],
    a_repeat(),
    a_series(3, "again", LARGE, repeat=1, **OPTIONS),
)
REPEATED = ((SMALL, "round 1"), (LARGE, "round 2"))


@pytest.mark.parametrize(
    ("models", "repeated"),
    [
        pytest.param([SMALL], "round 1", id="the model of the first round"),
        pytest.param([LARGE], "round 2", id="the model with other options since"),
        pytest.param([LARGE, SMALL], "round 1 and round 2", id="both"),
        pytest.param([], "round 1 and round 2", id="no model chosen"),
        pytest.param([MEDIUM], "round 1 and round 2", id="a model that the repeat did not ask"),
    ],
)
def test_a_repeat_names_the_round_of_each_model_that_the_page_shows(models, repeated):
    [said] = run_page([call("screens/rounds.js", "sayRepeat", TWO_ROUNDS, TWO_ROUNDS["rounds"][2]["key"], models)])
    assert said == [f"Round 3 is a repeat of {repeated}."]


def test_the_note_of_a_repeat_of_two_rounds_names_the_model_with_fewer_tries_than_in_each():
    [opening] = run_page([call("state/state.js", "openPage", TWO_ROUNDS)])
    state = opening | {"models": [LARGE, SMALL], "measure": "danger"}
    [opened] = run_page([call("state/chart.js", "openChart", state, opened=True)], TWO_ROUNDS)
    [notes] = run_page([call("screens/chart-notes.js", "describeRepeats", TWO_ROUNDS, state, opened)])
    [note] = notes
    assert note.startswith("Round 3 is a repeat of round 1 and round 2. ")
    fewer = [f"{model} had fewer tries of each question than in {again}" for model, again in REPEATED]
    assert [sentence in note for sentence in fewer] == [True, True]

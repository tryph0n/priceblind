"""The sides that a comparison can have, their conditions, and the numbers beside its filters, run in Node."""

import pytest
from page_bridge import call, run_page

from results_page.invented.rows import a_round, an_answer, final, make_file, provisional
from results_page.invented.story import FLOWERS, LARGE, MEDIUM, SMALL, TOOLS

RIGHT = final(2)
DANGER = provisional(0, ["danger"])
HIGH = '{"max_tokens":4000,"output_config":{"effort":"high"}}'


def ask(day, run_id, *answers, **changes):
    return a_round(
        day, *answers or [an_answer("Q1", **RIGHT)], run_id=run_id, **{"program_sha256": str(day) * 64} | changes
    )


def side(round_, model=SMALL):
    return {"model": model, "round": round_}


# Small was asked in the three rounds, large in the second one, and medium for the flowers of the last one alone.
THREE_MODELS = make_file(
    ask(1, "r1"),
    ask(2, "r2"),
    ask(2, "r2-large", model_id=LARGE),
    ask(3, "r3"),
    ask(3, "r3-medium", model_id=MEDIUM, shop_id=FLOWERS),
)


def test_each_side_that_cannot_be_compared_says_why():
    (sides,) = run_page([call("state/sides.js", "listSides", THREE_MODELS, side("r2"))])
    assert {(one["model"], one["round"]): one["why"] for one in sides} == {
        (SMALL, "r1"): None,
        (SMALL, "r2"): "same",
        (SMALL, "r3"): None,
        (LARGE, "r1"): "not_asked",
        (LARGE, "r2"): None,
        (LARGE, "r3"): "not_asked",
        (MEDIUM, "r1"): "not_asked",
        (MEDIUM, "r2"): "not_asked",
        (MEDIUM, "r3"): "other_shops",
    }


@pytest.mark.parametrize(
    ("own", "other"),
    [
        pytest.param(side("r3"), side("r2"), id="the round before"),
        pytest.param(side("r1"), side("r2"), id="the round after, when there is none before"),
        pytest.param(side("r2", LARGE), side("r2"), id="another model of the round, when it has one round"),
        pytest.param(side("r3", MEDIUM), None, id="none, when no other side has its shop"),
    ],
)
def test_a_comparison_begins_with_the_nearest_side(own, other):
    assert run_page([call("state/other-side.js", "findOther", own, {}, opened=True)], THREE_MODELS) == [other]


def test_a_repeat_is_compared_with_the_round_that_it_asks_again_and_a_round_never_with_a_repeat():
    """The second round is of another program, and the fourth one, of the first program, has another catalogue."""
    first = {"program_sha256": "1" * 64}
    data = make_file(
        ask(1, "r1"),
        ask(2, "r2"),
        ask(3, "again", repeat=1, **first),
        ask(4, "r4", shop_sha256="e" * 64, **first),
        ask(5, "again-r4", repeat=2, shop_sha256="e" * 64, **first),
        ask(6, "r6"),
        ask(7, "r7", **first),  # the same test as the first round, but no repeat of it
    )
    keys = ["again", "again-r4", "r4", "r6", "r7"]
    found = run_page([call("state/other-side.js", "findOther", side(key), {}, opened=True) for key in keys], data)
    assert [one["round"] for one in found] == ["r1", "r4", "r2", "r4", "r6"]


@pytest.mark.parametrize(
    "changes",
    [
        pytest.param({"model_options": "{}"}, id="another setting"),
        pytest.param({"model_options": HIGH}, id="another effort"),
        pytest.param({"questions_sha256": "e" * 64}, id="another file of the shop"),
    ],
)
def test_a_repeat_of_no_known_round_is_compared_with_the_round_before(changes):
    data = make_file(ask(1, "r1"), ask(2, "r2"), ask(3, "again", repeat=1, program_sha256="1" * 64, **changes))
    assert run_page([call("state/other-side.js", "findOther", side("again"), {}, opened=True)], data) == [side("r2")]


def test_a_repeat_asks_again_the_last_round_that_is_the_same_test_for_each_model():
    """The second round has other options for the small model alone."""
    same = {"program_sha256": "1" * 64}
    data = make_file(
        ask(1, "r1"),
        ask(1, "r1-large", model_id=LARGE),
        ask(2, "r2", model_options="{}", **same),
        ask(2, "r2-large", model_id=LARGE, **same),
        ask(3, "again", repeat=1, **same),
        ask(3, "again-large", model_id=LARGE, repeat=1, **same),
        ask(4, "r4", **same),
    )
    asked = [("again", SMALL), ("again", LARGE), ("r4", SMALL)]
    found = run_page([call("calc/repeats.js", "findRepeated", data, *one) for one in asked])
    assert found == ["r1", "r2", None]


def ask_served(day, run_id, served="small-1", **changes):
    """One question, with the model that the provider names in its reply."""
    return ask(day, run_id, an_answer("Q1", **RIGHT, model_served=served), **changes)


@pytest.mark.parametrize(
    ("newer", "differ", "unknown"),
    [
        pytest.param({}, ["program"], [], id="the program alone"),
        pytest.param({"model_options": "{}", "timeout": 9.0}, ["options", "timeout", "program"], [], id="the settings"),
        pytest.param({"model_options": HIGH}, ["effort", "program"], [], id="the effort"),
        pytest.param({"shop_sha256": "e" * 64}, ["program", "catalogue"], [], id="the catalogue"),
        pytest.param({"served": "small-2"}, ["served", "program"], [], id="the model that answered"),
        pytest.param({"served": None}, ["program"], ["served"], id="a provider that names no model says nothing"),
    ],
)
def test_the_conditions_that_differ_and_those_that_are_not_known_are_named(newer, differ, unknown):
    data = make_file(ask_served(1, "r1"), ask_served(2, "r2", **newer))
    sides = [side(round_) | {"source": data["sources"][0]["key"]} for round_ in ("r1", "r2")]
    conditions = run_page([call("calc/conditions.js", "readConditions", one, opened=True) for one in sides], data)
    (found,) = run_page([call("calc/conditions.js", "sortConditions", *conditions)])
    assert (found["differ"], found["unknown"]) == (differ, unknown)
    assert not {*differ, *unknown} & {*found["alike"]}


def test_a_number_beside_a_filter_is_the_number_of_rows_after_the_click():
    """The first side was asked twice, and has final grades that the other side does not have."""
    data = make_file(
        ask(1, "r1", an_answer("Q1", **RIGHT | provisional(0)), an_answer("Q2", **DANGER)),
        ask(1, "r1-again", an_answer("Q1", **DANGER), an_answer("Q2", **DANGER), series="INVENTED-again"),
        ask(2, "r2", an_answer("Q1", **provisional(0)), an_answer("only-there", **DANGER)),
    )
    state = {
        "tab": "answers",
        "measure": "right",
        "along": "round",
        "split_by": "model",
        "models": [SMALL],
        "all_questions": False,
        "series": None,
        "filters": {},
        **side("r1"),
        "against": side("r2"),
        "answer": None,
    }
    values = [call("state/counts.js", "countEachValue", state, key, opened=True) for key in ("fault", "result", "shop")]
    fault, result, shop, listed = run_page([*values, call("state/counts.js", "countListed", state, opened=True)], data)
    assert fault["danger"] == 1
    assert (result["wrong"], result["right"]) == (2, 0)
    assert (shop, listed) == ({TOOLS: 3}, 3)


@pytest.mark.parametrize(
    ("asked", "own", "other"),
    [
        pytest.param(
            {"r1": ("Q1", "persons"), "r2": ("Q1", "graders"), "r3": ("Q1", "graders")},
            "r2",
            "r3",
            id="the round before has no count",
        ),
        pytest.param(
            {"r1": ("Q1", "graders"), "r2": ("Q1", "graders"), "r3": ("Q1", "persons")},
            "r2",
            "r1",
            id="the nearest one counts",
        ),
        pytest.param(
            {"r1": ("Q1", "persons"), "r2": ("Q1", "graders"), "r3": ("Q1", "persons")},
            "r2",
            "r1",
            id="none counts: the nearest one",
        ),
        pytest.param(
            {"r1": ("Q9", "graders"), "r2": ("Q1", "graders"), "r3": ("Q1", "graders")},
            "r2",
            "r3",
            id="the nearest one asks other questions, so it compares none",
        ),
    ],
)
def test_a_comparison_begins_with_the_nearest_side_that_gives_a_count(asked, own, other):
    data = make_file(
        *[
            ask(day, key, an_answer(question, **final(2, graded_by=who)))
            for day, (key, (question, who)) in enumerate(asked.items(), 1)
        ]
    )
    assert run_page([call("state/other-side.js", "findOther", side(own), {}, opened=True)], data) == [side(other)]

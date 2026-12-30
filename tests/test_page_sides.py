"""The conditions of the sides of a comparison, run in Node."""

import pytest
from page_bridge import call, run_page

from results_page.invented.rows import a_round, an_answer, final, make_file
from results_page.invented.story import SMALL

RIGHT = final(2)


def ask(day, run_id, *answers, **changes):
    return a_round(day, *answers or [an_answer("Q1", **RIGHT)], run_id=run_id, program_sha256=str(day) * 64, **changes)


def side(round_, model=SMALL):
    return {"model": model, "round": round_}


def ask_served(day, run_id, served="small-1", **changes):
    """One question, with the model that the provider names in its reply."""
    return ask(day, run_id, an_answer("Q1", **RIGHT, model_served=served), **changes)


@pytest.mark.parametrize(
    ("newer", "names"),
    [
        pytest.param({}, ["program"], id="the program alone"),
        pytest.param({"model_options": "{}", "timeout": 9.0}, ["options", "timeout", "program"], id="the settings"),
        pytest.param({"shop_sha256": "e" * 64}, ["program", "catalogue"], id="the catalogue"),
        pytest.param({"served": "small-2"}, ["served", "program"], id="the model that answered"),
        pytest.param({"served": None}, ["program"], id="a provider that names no model says nothing"),
    ],
)
def test_the_conditions_that_differ_are_named(newer, names):
    data = make_file(ask_served(1, "r1"), ask_served(2, "r2", **newer))
    sides = [side(round_) | {"source": data["sources"][0]["key"]} for round_ in ("r1", "r2")]
    conditions = run_page([call("calc/conditions.js", "readConditions", one, opened=True) for one in sides], data)
    assert run_page([call("calc/conditions.js", "listDifferent", *conditions)]) == [names]

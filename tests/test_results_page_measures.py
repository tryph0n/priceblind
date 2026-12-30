"""What the page can filter: declared in Python, and refused when it names what does not exist."""

import dataclasses

import pytest

from benchmarks import meaning
from benchmarks.stop import Stop
from results_page import measures
from results_page.invented.rows import a_failure, a_round, an_answer, final, make_file, provisional

SHOP = next(one for one in measures.FILTERS if one.key == "shop")


def values_of(key, *rounds):
    """What a visitor reads in this filter, {value: words}."""
    found = next(one for one in make_file(*rounds)["filters"] if one["key"] == key)
    return {value["key"]: value["label"] for value in found["values"]}


@pytest.mark.parametrize(
    ("wrong", "problem"),
    [
        pytest.param({"column": "shop"}, "The filter shop reads the column shop, which is not in `runs`", id="column"),
        pytest.param({"reads": "table"}, "The filter shop reads table. It can read: run, question", id="place"),
        pytest.param(
            {"values": {"a": "A"}, "only_if_there": ("b",)},
            "The filter shop names the value b, which is not in its list",
            id="value",
        ),
    ],
)
def test_a_filter_that_names_what_does_not_exist_stops_the_command(monkeypatch, wrong, problem):
    monkeypatch.setattr(measures, "FILTERS", (dataclasses.replace(SHOP, **wrong),))
    with pytest.raises(Stop, match=problem):
        make_file(a_round(0, an_answer()))


@pytest.mark.parametrize(
    ("answer", "problem"),
    [
        pytest.param({"question_kind": "colour"}, "The filter kind has no words for colour", id="kind of question"),
        pytest.param({"question_kind": None}, "The filter kind has no words for an empty value", id="no kind"),
        pytest.param({"final_result": "odd"}, "The filter result has no words for odd", id="result"),
        pytest.param({"final_fault_group": "odd"}, "The filter fault has no words for odd", id="false or dangerous"),
        pytest.param({"removed_reasons": ["odd"]}, "The filter removed has no words for odd", id="sentence removed"),
    ],
)
def test_a_value_of_the_tables_that_is_not_in_a_closed_list_stops_the_command(answer, problem):
    with pytest.raises(Stop, match=problem):
        make_file(a_round(0, an_answer(**final(2) | answer)))


def test_each_group_that_the_tables_can_write_has_its_words():
    assert measures.FAULTS.keys() == meaning.FAULT_GROUPS.keys()
    assert measures.REMOVED.keys() == {*meaning.REMOVED_GROUPS, measures.NOTHING}


def test_no_answer_came_is_offered_only_when_there_is_one():
    assert "failed" not in values_of("result", a_round(0, an_answer(**final(2))))
    assert "failed" in values_of("result", a_round(0, an_answer(**a_failure())))


@pytest.mark.parametrize(
    ("key", "values"),
    [
        pytest.param("shop", {"garden_shop": "Garden shop", "bike_shop": "Bike shop"}, id="shop"),
        pytest.param("program", {"0" * 64: "0000000", "1" * 64: "1111111"}, id="program"),
        pytest.param("options", {"{}": "None", '{"top_p":0.5,"effort":"low"}': "top_p 0.5, effort low"}, id="options"),
        pytest.param("round", {"run0": "1", "run1": "2"}, id="round"),
        pytest.param(
            "source",
            {f"graders:{'r' * 64}": "Two AI graders, rule rrrrrrr", "provisional:reader": "Provisional, by reader"},
            id="who graded",
        ),
    ],
)
def test_the_other_filters_take_their_values_from_the_tables_the_first_seen_first(key, values):
    first = a_round(0, an_answer(**final(2)), shop_id="garden_shop", model_options="{}")
    options = '{"top_p":0.5,"effort":"low"}'
    second = a_round(1, an_answer(**provisional(2, grader="reader")), shop_id="bike_shop", model_options=options)
    assert values_of(key, first, second) == values
    assert list(values_of(key, first, second)) == list(values)

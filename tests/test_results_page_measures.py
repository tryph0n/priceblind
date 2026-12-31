"""What the page can measure, filter and draw: declared in Python, and refused when it names what does not exist."""

import dataclasses
import json

import pytest

from benchmarks import meaning
from benchmarks.stop import Stop
from results_page import measures
from results_page.invented.rows import a_failure, a_round, an_answer, final, make_file, provisional

SHOP = next(one for one in measures.FILTERS if one.key == "shop")
RIGHT, COST = (next(one for one in measures.MEASURES if one.key == key) for key in ("right", "cost"))


HAIKU = "anthropic/claude-haiku-5-5"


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
        pytest.param({"tabs": ("explor",)}, "The filter shop names the tab explor", id="tab"),
        pytest.param(
            {"reads": "question", "column": "attempt"},
            "The filter on attempt reads the column attempt, which is not in `runs`",
            id="values of the runs for a column of the answers",
        ),
    ],
)
def test_a_filter_that_names_what_does_not_exist_stops_the_command(monkeypatch, wrong, problem):
    others = [one for one in measures.FILTERS if one is not SHOP]
    monkeypatch.setattr(measures, "FILTERS", (dataclasses.replace(SHOP, **wrong), *others))
    with pytest.raises(Stop, match=problem):
        make_file(a_round(0, an_answer()))


@pytest.mark.parametrize(("entries", "kind"), [("FILTERS", "filter"), ("MEASURES", "measure")])
def test_two_entries_with_one_key_stop_the_command(monkeypatch, entries, kind):
    held = getattr(measures, entries)
    monkeypatch.setattr(measures, entries, (*held, dataclasses.replace(held[0], label="A copy")))
    with pytest.raises(Stop, match=f"The {kind} {held[0].key} is there twice"):
        make_file(a_round(0, an_answer()))


@pytest.mark.parametrize(
    ("measure", "problem"),
    [
        pytest.param(
            dataclasses.replace(RIGHT, column="odd"),
            "The measure right reads the column odd, which is not in `answers`",
            id="column",
        ),
        pytest.param(
            dataclasses.replace(RIGHT, calculation="odd"),
            "The measure right asks for the calculation odd. There are: share_of_first",
            id="calculation",
        ),
        pytest.param(
            dataclasses.replace(RIGHT, values=("right", "odd")),
            "The measure right counts the value odd, which no filter on result has",
            id="value",
        ),
        pytest.param(
            dataclasses.replace(RIGHT, values=()),
            "The measure right must name the values that count for a share",
            id="a share of no value",
        ),
        pytest.param(
            dataclasses.replace(COST, values=("right",)),
            "The measure cost must name .* none for another calculation",
            id="a mean of a value",
        ),
        pytest.param(
            dataclasses.replace(COST, column="question_kind"),
            "The measure cost asks for mean_of_1000 of question_kind, which holds no number",
            id="a mean of a text",
        ),
        pytest.param(
            dataclasses.replace(RIGHT, calculation="share_of_worst"),
            "The measure right asks for the worst value of result: only fault_group",
            id="the worst of values with no order",
        ),
        pytest.param(
            dataclasses.replace(RIGHT, better="hihger"),
            "The measure right says that hihger is better. It can be: higher, lower",
            id="direction",
        ),
    ],
)
def test_a_measure_that_names_what_does_not_exist_stops_the_command(monkeypatch, measure, problem):
    monkeypatch.setattr(measures, "MEASURES", (measure,))
    with pytest.raises(Stop, match=problem):
        make_file(a_round(0, an_answer()))


@pytest.mark.parametrize("ways", ["ALONG", "SPLIT_BY"])
def test_a_way_to_draw_that_names_no_filter_stops_the_command(monkeypatch, ways):
    monkeypatch.setattr(measures, ways, (measures.Way("odd", "by odd"),))
    with pytest.raises(Stop, match='The way to draw "by odd" names the filter odd'):
        make_file(a_round(0, an_answer()))


def test_a_measure_needs_a_grade_when_its_column_is_in_the_grade():
    needs = {one["key"]: one["needs_grade"] for one in make_file(a_round(0, an_answer()))["measures"]}
    assert (needs["right"], needs["removed"]) == (True, False)


@pytest.mark.parametrize(
    ("answer", "problem"),
    [
        pytest.param({"question_kind": "colour"}, "The filter kind has no words for colour", id="kind of question"),
        pytest.param({"final_result": "odd"}, "The filter result has no words for odd", id="result"),
        pytest.param({"final_fault_group": "odd"}, "The filter fault has no words for odd", id="false or dangerous"),
        pytest.param({"removed_reasons": ["odd"]}, "The filter removed has no words for odd", id="sentence removed"),
    ],
)
def test_a_value_of_the_tables_that_is_not_in_a_closed_list_stops_the_command(answer, problem):
    with pytest.raises(Stop, match=problem):
        make_file(a_round(0, an_answer(**final(2) | answer)))


def test_a_question_with_no_kind_stops_the_command_and_its_shop_is_named():
    rounds = a_round(0, an_answer(), shop_id="garden_shop"), a_round(1, an_answer(question_kind=None), shop_id="bike")
    with pytest.raises(Stop, match=r"reads question_kind, which is empty in answers of bike\..* see questions\.json"):
        make_file(*rounds)


def test_each_group_that_the_tables_can_write_has_its_words_and_the_faults_the_worst_first():
    assert list(measures.FAULTS) == list(meaning.FAULT_GROUPS)
    assert measures.REMOVED.keys() == {*meaning.REMOVED_GROUPS, measures.NOTHING}


def test_the_efforts_go_from_the_least_work_to_the_most_and_one_with_no_words_keeps_its_name():
    asked = ("ultra", "xhigh", "medium", None, "high", "none")
    options = [json.dumps({"output_config": {"effort": effort}} if effort else {}) for effort in asked]
    rounds = [a_round(day, an_answer(), model_options=text) for day, text in enumerate(options)]
    assert list(values_of("effort", *rounds).items()) == [
        ("not_set", "Not set by the run"),
        ("none", "None (no thinking before the answer)"),
        ("medium", "Medium"),
        ("high", "High"),
        ("xhigh", "Extra high"),
        ("ultra", "ultra"),
    ]


MEDIUM = '{"output_config":{"effort":"medium"}}'


@pytest.mark.parametrize(
    ("model", "options", "said"),
    [
        pytest.param(
            HAIKU,
            ["{}"],
            "Not set by the run: the provider then uses medium for Claude Haiku 5.5 (Anthropic).",
            id="not set, with a known default",
        ),
        pytest.param("INVENTED/small", ["{}"], "Not set by the run.", id="not set, with no known default"),
        pytest.param(HAIKU, [MEDIUM], "Medium in every round.", id="set"),
        pytest.param(
            HAIKU,
            ["{}", MEDIUM],
            "How much work the model puts into each answer. More work usually costs more and takes longer. "
            "When a run did not set it, the provider uses medium for Claude Haiku 5.5 (Anthropic).",
            id="two efforts",
        ),
    ],
)
def test_the_filter_of_the_effort_says_the_only_one_or_what_it_is_and_what_the_provider_used(model, options, said):
    rounds = [a_round(day, an_answer(), model_id=model, model_options=text) for day, text in enumerate(options)]
    [effort] = [one for one in make_file(*rounds)["filters"] if one["key"] == "effort"]
    assert effort["meaning"] == said


def test_the_options_do_not_repeat_the_effort_and_keep_the_text_that_an_older_address_has():
    set_now = '{"max_tokens":16000,"output_config":{"effort":"high"}}'
    rounds = a_round(0, an_answer()), a_round(1, an_answer(), model_options=set_now)
    assert values_of("options", *rounds) == {
        '{"max_tokens":4000}': "max_tokens 4000",
        '{"max_tokens":16000}': "max_tokens 16000",
    }


def test_no_answer_came_is_offered_only_when_there_is_one():
    assert "failed" not in values_of("result", a_round(0, an_answer(**final(2))))
    assert "failed" in values_of("result", a_round(0, an_answer(**a_failure())))


@pytest.mark.parametrize(
    ("labels", "names"),
    [
        pytest.param(["Model 1 (Maker)"], {"maker/model-1": "Model 1 (Maker)"}, id="one block"),
        pytest.param(
            ["Model 1, medium effort (Maker)", "Model 1, xhigh effort (Maker)"],
            {"maker/model-1": "Model 1 (Maker)"},
            id="a block for each effort",
        ),
        pytest.param(["Model 1 (Maker)", "Model 1 (Another host)"], {}, id="two providers"),
    ],
)
def test_the_blocks_of_a_model_give_it_one_name_that_says_no_effort(labels, names):
    assert measures.name_models({"model_id": "maker/model-1", "label": label} for label in labels) == names


def test_a_model_has_the_name_of_its_label_and_one_that_models_toml_does_not_have_keeps_its_identifier():
    unknown = "INVENTED/small"
    rounds = [a_round(day, an_answer(), model_id=model) for day, model in enumerate((HAIKU, unknown))]
    assert values_of("model", *rounds) == {HAIKU: "Claude Haiku 5.5 (Anthropic)", unknown: unknown}


@pytest.mark.parametrize(
    ("key", "values"),
    [
        pytest.param("shop", {"garden_shop": "Garden shop", "bike_shop": "Bike shop"}, id="shop"),
        pytest.param("program", {"0" * 64: "0000000", "1" * 64: "1111111"}, id="program"),
        pytest.param("options", {"{}": "None", '{"top_p":0.5,"effort":"low"}': "top_p 0.5, effort low"}, id="options"),
        pytest.param("round", {"run0": "1", "run1": "2"}, id="round"),
        pytest.param(
            "source",
            {f"graders:{'r' * 64}": "Two AI graders, rule rrrrrrr", "provisional:reader": "reader (provisional)"},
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

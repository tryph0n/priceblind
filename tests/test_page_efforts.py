"""The effort of a model, as the page reads it and says it, run in Node."""

import pytest
from page_bridge import call, run_page
from test_page_point import FULL, ask, open_chart

from results_page.invented.rows import a_round, an_answer, make_file

HAIKU, SMALL = "anthropic/claude-haiku-5-5", "INVENTED/small"
PROGRAM = {"program_sha256": "e" * 64}  # the same for each effort, as in one comparison of them
EFFORTS = make_file(
    a_round(1, an_answer(), run_id="unset", model_id=HAIKU),
    a_round(1, an_answer(), run_id="unknown default", model_id=SMALL),
    a_round(2, an_answer(), run_id="xhigh", model_id=HAIKU, model_options='{"output_config":{"effort":"xhigh"}}'),
)


@pytest.mark.parametrize(
    ("model", "round_", "said"),
    [
        pytest.param(HAIKU, 0, "Not set by the run (medium by default)", id="not set, with a known default"),
        pytest.param(SMALL, 0, "Not set by the run", id="not set, with no known default"),
        pytest.param(HAIKU, 1, "Extra high", id="set"),
    ],
)
def test_an_effort_that_a_run_did_not_set_is_never_said_as_its_choice(model, round_, said):
    [held] = run_page([call("calc/efforts.js", "readEffort", EFFORTS, model, EFFORTS["rounds"][round_]["key"])])
    assert run_page([call("screens/effort.js", "nameEffort", EFFORTS, held)]) == [said]


@pytest.mark.parametrize(
    ("efforts", "named"),
    [
        pytest.param([None, "high"], ["effort: high"], id="two efforts in the data"),
        pytest.param(["high", "high"], [], id="the same one everywhere"),
        pytest.param(["high", None], [], id="one that nobody knows"),
    ],
)
def test_the_name_of_a_round_in_a_list_has_its_effort_when_this_tells_it_from_another(efforts, named):
    options = [{"model_options": f'{{"output_config":{{"effort":"{one}"}}}}'} if one else {} for one in efforts]
    data = make_file(*(a_round(day, an_answer(), **held) for day, held in enumerate(options, 1)))
    assert run_page([call("screens/rounds.js", "tellEffort", data, data["rounds"][-1]["key"], [SMALL])], data) == [
        named
    ]


THINKER = "INVENTED/thinker"
SEVERAL = make_file(
    a_round(1, an_answer(), run_id="haiku", model_id=HAIKU, model_options='{"output_config":{"effort":"high"}}'),
    a_round(1, an_answer(), run_id="thinker", model_id=THINKER),
    a_round(1, an_answer(), run_id="small", model_id=SMALL),
)


@pytest.mark.parametrize(
    ("models", "said"),
    [
        pytest.param([HAIKU, "INVENTED/large"], "Round 1. Effort: high.", id="one model that was asked"),
        pytest.param(
            [HAIKU, THINKER],
            "Round 1. Effort: high for Claude Haiku 5.5 (Anthropic) and not set by the run (medium by default) for "
            "INVENTED/thinker.",
            id="two efforts",
        ),
        pytest.param(
            [HAIKU, SMALL], "Round 1. Effort: high for Claude Haiku 5.5 (Anthropic).", id="one that nobody knows"
        ),
        pytest.param([SMALL], "Round 1.", id="none known"),
    ],
)
def test_a_view_of_one_round_names_the_effort_of_its_models_when_it_is_known(models, said):
    [key] = [one["key"] for one in SEVERAL["rounds"]]
    assert run_page([call("screens/rounds.js", "introduceRound", SEVERAL, key, models)]) == [said]


def an_effort(day, effort, model=HAIKU, **changes):
    """A round of a model with this effort, or of a run that set none."""
    options = "{}" if effort is None else f'{{"output_config":{{"effort":"{effort}"}}}}'
    return a_round(day, *ask(range(6), **FULL), model_id=model, model_options=options, **PROGRAM | changes)


OLD = an_effort(1, None, program_sha256="1" * 64, api="openai")
IN_TURN = make_file(OLD, *[an_effort(day, effort, api="anthropic") for day, effort in ((2, "medium"), (3, "high"))])


def say_each(data, model=HAIKU):
    """For each round: (the box of its point, its texts under the chart, its cell of "What changed")"""
    state, chart = open_chart(data, models=[model], marks={model: 0})
    [changes] = run_page([call("state/chart.js", "listLineChanges", chart, opened=True)], data)
    shown = [{"line": model, "at": one["key"]} for one in data["rounds"]]
    [figures, rows, *boxes] = run_page(
        [
            call("screens/chart-figures.js", "makeFigures", data, state, chart, changes, "INVENTED title"),
            call("screens/numbers.js", "listNumbers", data, state, chart, changes),
            *[
                call("screens/chosen-point.js", "describePoint", data, state, chart | {"shown": one}, changes)
                for one in shown
            ],
        ]
    )
    under = [one["changes"] for one in figures["figures"]["rounds"]]
    return list(zip([box["more"][2:] for box in boxes], under, [row["changed"] for row in rows], strict=True))


def test_what_changed_names_both_efforts_and_the_way_of_asking_and_says_when_nothing_else_changed():
    assert say_each(IN_TURN) == [
        (["The run did not set the effort of the model: the provider then uses medium."], [], None),
        (
            [
                "Since round 1, effort: not set by the run (medium by default), then medium.",
                "Also changed: program, way of asking.",
            ],
            ["effort: medium", "program", "way of asking"],
            "effort: not set by the run (medium by default), then medium; program, way of asking",
        ),
        (
            ["Since round 2, effort: medium, then high.", "Nothing else changed on our side."],
            ["effort: high"],
            "effort: medium, then high; nothing else",
        ),
    ]


def test_an_effort_that_did_not_change_is_said_in_the_box_and_is_no_change():
    data = make_file(an_effort(1, "xhigh"), an_effort(2, "xhigh", program_sha256="f" * 64))
    of_model = "Effort of the model: extra high."
    assert say_each(data) == [
        ([of_model], [], None),
        ([of_model, "Changed since round 1: program."], ["program"], "program"),
    ]


def test_the_box_says_no_effort_when_nobody_knows_it():
    [(box, _, _)] = say_each(make_file(an_effort(1, None, SMALL)), SMALL)
    assert box == []


def test_the_effort_is_compared_with_the_round_before_that_the_filter_keeps():
    [change] = run_page(
        [call("calc/changes.js", "listChanges", {"effort": ["not_set", "high"]}, opened=True)], IN_TURN
    )[0]
    assert [change["effort"][side]["effort"] for side in ("before", "now")] == ["not_set", "high"]


@pytest.mark.parametrize(
    ("first", "model", "said"),
    [
        pytest.param("high", HAIKU, ["Effort of the model: high."], id="set"),
        pytest.param(
            None,
            HAIKU,
            ["The run did not set the effort of the model: the provider then uses medium."],
            id="not set, with a known default",
        ),
        pytest.param(
            None, SMALL, ["The run did not set the effort of the model."], id="not set, with no known default"
        ),
    ],
)
def test_answers_says_the_effort_of_its_round_when_a_run_of_the_model_set_one(first, model, said):
    data = make_file(an_effort(1, first, model), an_effort(2, "xhigh", model))
    round_ = data["rounds"][0]["key"]
    assert run_page([call("screens/effort.js", "describeRoundEffort", data, model, round_)]) == [said]


def test_answers_says_no_effort_for_a_model_whose_runs_never_set_one_nor_for_a_round_that_did_not_ask_it():
    data = make_file(an_effort(1, None), an_effort(2, "high", SMALL, program_sha256="f" * 64))
    rounds = [one["key"] for one in data["rounds"]]
    asked = [
        call("screens/effort.js", "describeRoundEffort", data, *one) for one in ((HAIKU, rounds[0]), (SMALL, rounds[0]))
    ]
    assert run_page(asked) == [[], []]


@pytest.mark.parametrize(
    ("kept", "since", "effort"),
    [
        pytest.param({}, 1, None, id="the round that it asks again"),
        pytest.param({"round": [2, 3]}, 2, ["high", "medium"], id="the last round when that one is hidden"),
    ],
)
def test_a_repeat_after_another_effort_is_compared_with_the_round_that_it_asks_again(kept, since, effort):
    asked = [an_effort(day, effort, api="anthropic") for day, effort in ((2, "medium"), (3, "high"))]
    data = make_file(OLD, *asked, an_effort(4, "medium", api="anthropic", repeat=1))
    keys = [one["key"] for one in data["rounds"]]
    filters = {name: [keys[line] for line in lines] for name, lines in kept.items()}
    [changes] = run_page([call("calc/changes.js", "listChanges", filters, opened=True)], data)
    change = changes[-1]
    compared = change["effort"] and [change["effort"][side]["effort"] for side in ("before", "now")]
    assert (change["at"], change["since"], compared, change["words"]) == (keys[3], keys[since], effort, [])

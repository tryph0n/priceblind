import pytest

from benchmarks.stop import Stop
from results_page.invented.rows import a_run, final, provisional
from results_page.rounds import find_changes, find_final_sources, make_rounds


def run(run_id, day, **changes):
    return a_run(run_id, day, **{"served": ["small-1"]} | changes)


OLD = run("old", 1)


@pytest.mark.parametrize(
    ("newer", "rounds"),
    [
        pytest.param(run("new", 2), [["old", "new"]], id="the same again"),
        pytest.param(run("new", 2, program_commit="e" * 40), [["old", "new"]], id="another commit, the same program"),
        pytest.param(run("new", 2, program_sha256="e" * 64), [["old"], ["new"]], id="another program"),
        pytest.param(run("new", 2, shop_id="INVENTED_flower_shop"), [["old", "new"]], id="one more shop"),
        pytest.param(run("new", 2, model_id="INVENTED/large", timeout=9), [["old", "new"]], id="one more model"),
        pytest.param(run("new", 2, questions_sha256="e" * 64), [["old"], ["new"]], id="other questions"),
        pytest.param(run("new", 2, model_options='{"max_tokens":2000}'), [["old"], ["new"]], id="other options"),
        pytest.param(run("new", 2, served=["small-2"]), [["old"], ["new"]], id="another model answers"),
        pytest.param(run("new", 2, served=[]), [["old", "new"]], id="a provider that names no model"),
        pytest.param(run("same", 1, repeat=1), [["old"], ["same"]], id="a repeat on the day of its round, same series"),
    ],
)
def test_a_round_is_one_program_until_a_model_is_asked_in_another_way_in_the_same_shop(newer, rounds):
    assert [[one["run_id"] for one in a_round] for a_round in make_rounds([newer, OLD])] == rounds


def test_a_series_with_one_change_begins_a_round_with_all_its_runs_and_the_next_series_joins_it():
    def series(day, catalogue):
        flowers = run(f"flowers{day}", day, shop_id="INVENTED_flower_shop")
        return [flowers, run(f"tools{day}", day, shop_sha256=catalogue * 64)]

    rounds = make_rounds([*series(1, "b"), *series(2, "e"), *series(3, "e")])
    assert [[one["run_id"] for one in a_round] for a_round in rounds] == [
        ["flowers1", "tools1"],
        ["flowers2", "tools2", "flowers3", "tools3"],
    ]


def test_the_three_series_of_a_round_and_the_three_of_its_repeat_stay_together_also_when_they_overlap():
    round_ = [run(f"round{day}", day, program_sha256="e" * 64) for day in (1, 3, 5)]
    again = [run(f"again{day}", day, program_sha256="e" * 64, repeat=1) for day in (2, 4, 6)]
    found = make_rounds([*again, *round_])
    assert [[one["run_id"] for one in a_round] for a_round in found] == [
        ["round1", "round3", "round5"],
        ["again2", "again4", "again6"],
    ]
    alone = make_rounds(round_)
    assert [a_round[0]["run_id"] for a_round in alone] == [found[0][0]["run_id"]]


def test_a_repeat_does_not_join_the_round_of_another_program_between_it_and_its_round():
    again = run("again", 3, repeat=1)
    found = make_rounds([OLD, run("between", 2, program_sha256="e" * 64), again])
    assert [[one["run_id"] for one in a_round] for a_round in found] == [["old"], ["between"], ["again"]]


def ask_with(effort, day, name, **changes):
    options = {} if effort is None else {"model_options": f'{{"output_config":{{"effort":"{effort}"}}}}'}
    return run(f"{effort}-{name}{day}", day, **options | changes)


def test_each_effort_of_a_model_has_one_round_with_its_shops_and_series_also_when_they_are_asked_in_turn():
    def series(effort, day):
        flowers = ask_with(effort, day, "flowers", shop_id="INVENTED_flower_shop", series="all in one")
        return [ask_with(effort, day, "tools", series="all in one"), flowers]

    asked = [one for day in (1, 2) for effort in (None, "medium", "high") for one in series(effort, day)]
    assert [{one["run_id"] for one in a_round} for a_round in make_rounds(asked)] == [
        {f"{effort}-{shop}{day}" for shop in ("tools", "flowers") for day in (1, 2)}
        for effort in ("None", "high", "medium")
    ]


def test_another_model_stays_in_one_round_when_the_effort_of_the_first_one_changes():
    asked = [ask_with(effort, day, "small") for day, effort in ((1, "medium"), (2, "high"))]
    large = [ask_with("medium", day, "large", model_id="INVENTED/large") for day in (1, 2)]
    assert [[one["run_id"] for one in a_round] for a_round in make_rounds([*asked, *large])] == [
        ["medium-large1", "medium-small1", "medium-large2"],
        ["high-small2"],
    ]


NO_GRADE = {"final_answered": None}


@pytest.mark.parametrize(
    ("grades", "sources"),
    [
        pytest.param([NO_GRADE, provisional(2) | NO_GRADE], {}, id="provisional"),
        pytest.param([final(2, graded_by="persons"), NO_GRADE], {"r" * 64: "persons"}, id="persons"),
        pytest.param([final(2, graded_by="graders")], {"r" * 64: "graders"}, id="graders"),
        pytest.param(
            [final(2, graded_by="graders"), final(0, graded_by="persons")], {"r" * 64: "both"}, id="the whole test"
        ),
        pytest.param(
            [final(2, graded_by="graders"), final(0, graded_by="persons"), final(2, graded_by="graders", rule="s")],
            {"r" * 64: "both", "s" * 64: "graders"},
            id="two rules",
        ),
    ],
)
def test_the_whole_round_says_who_gave_the_grades_that_count_under_each_rule(grades, sources):
    assert find_final_sources(grades) == sources


def test_a_grade_that_counts_from_nobody_known_stops():
    with pytest.raises(Stop, match="The run old has a grade that counts, by None"):
        find_final_sources([final(2, graded_by=None) | {"run_id": "old"}])


def a_source(graded_by, rule, grader=None):
    return {"key": f"{graded_by}:{rule}", "graded_by": graded_by, "rule_sha256": rule, "grader": grader}


SOURCES = [
    a_source("graders", "r" * 64),
    a_source("graders", "s" * 64),
    a_source("provisional", None, "INVENTED/reader"),
]


def shown(number, shop="tools", model="small", **changes):
    """A run as `make_data` writes it, for find_changes."""
    return {
        "round": number,
        "repeat": 0,
        "model_id": model,
        "shop_id": shop,
        "program_sha256": "a" * 64,
        "api": "openai",
        "other_options": '{"max_tokens":4000}',
        "timeout": None,
        "serving": None,
        "provider": "maker",
        "host": "api.maker.example",
        "model_asked": "small-1",
        "served": ["small-1"],
        "shop_sha256": "b" * 64,
        "input_usd_per_mtok": 0.1,
        "output_usd_per_mtok": 0.5,
        "cache_read_usd_per_mtok": None,
        "cache_write_usd_per_mtok": None,
        "sources": [0],
    } | changes


def changed_in(number, *runs):
    """What find_changes says for the model small in this round, as (word, shop, before, after)."""
    [entry] = [one for one in find_changes(list(runs), SOURCES) if (one["round"], one["model_id"]) == (number, "small")]
    return [(one["word"], one["shop_id"], one["before"], one["after"]) for one in entry["changed"]]


@pytest.mark.parametrize(
    ("word", "now", "before", "after"),
    [
        pytest.param("program", {"program_sha256": "c" * 64}, "a" * 64, "c" * 64, id="program"),
        pytest.param("api", {"api": "anthropic"}, "openai", "anthropic", id="the way of asking"),
        pytest.param(
            "options",
            {"other_options": '{"max_tokens":2000}'},
            '{"max_tokens":4000}',
            '{"max_tokens":2000}',
            id="options",
        ),
        pytest.param(
            "options", {"timeout": 30.0}, '{"max_tokens":4000}', '{"max_tokens":4000}, timeout 30 s', id="timeout"
        ),
        pytest.param(
            "options", {"serving": "eu"}, '{"max_tokens":4000}', '{"max_tokens":4000}, serving eu', id="serving"
        ),
        pytest.param(
            "provider", {"host": "other.example"}, "maker, api.maker.example", "maker, other.example", id="host"
        ),
        pytest.param("asked", {"model_asked": "small-latest"}, "small-1", "small-latest", id="asked"),
        pytest.param("serves", {"served": ["small-2"]}, "small-1", "small-2", id="serves"),
        pytest.param("catalogue", {"shop_sha256": "c" * 64}, "b" * 64, "c" * 64, id="catalogue"),
        pytest.param(
            "prices",
            {"cache_read_usd_per_mtok": 0.01},
            "0.1 in, 0.5 out",
            "0.1 in, 0.5 out, 0.01 cache read",
            id="prices",
        ),
        pytest.param("rule", {"sources": [1]}, "r" * 64, "s" * 64, id="rule"),
        pytest.param("graders", {"sources": [2]}, "graders", "provisional, INVENTED/reader", id="graders"),
    ],
)
def test_each_word_gives_its_two_values_when_it_changed_from_the_round_before(word, now, before, after):
    assert changed_in(1, shown(0), shown(1, **now)) == [(word, None, before, after)]


@pytest.mark.parametrize(
    "runs",
    [
        pytest.param([shown(0)], id="a first round"),
        pytest.param([shown(0, served=["small-2"]), shown(1, served=[])], id="a provider that names no model"),
        pytest.param([shown(0, sources=[0]), shown(1, sources=[]), shown(2, sources=[0])], id="no grade between two"),
        pytest.param([shown(0), shown(0, "flowers"), shown(1)], id="a shop that is not asked again"),
        pytest.param([shown(0), shown(1), shown(1, "flowers", other_options="{}")], id="a shop that is new"),
    ],
)
def test_no_change_when_there_is_no_earlier_value_to_differ_from(runs):
    assert changed_in(runs[-1]["round"], *runs) == []


def test_a_value_is_compared_with_the_last_earlier_one_that_exists():
    runs = [shown(0, sources=[0]), shown(1, sources=[]), shown(2, sources=[1])]
    assert changed_in(2, *runs) == [("rule", None, "r" * 64, "s" * 64)]
    [_, between, last] = find_changes(runs, SOURCES)
    assert between["changed"] == [] and last["since"] == 1


def test_nothing_is_compared_with_a_repeat_neither_the_next_round_nor_another_repeat():
    repeats = [shown(1, repeat=1, sources=[2]), shown(2, repeat=2)]
    entries = find_changes([shown(0), *repeats, shown(3)], SOURCES)
    assert [(entry["since"], [one["word"] for one in entry["changed"]]) for entry in entries] == [
        (None, []),
        (0, ["graders"]),
        (0, []),
        (0, []),
    ]


def test_a_model_that_skipped_a_round_is_compared_with_the_last_one_that_asked_it():
    [_, _, last] = find_changes([shown(0), shown(1, model="large"), shown(2, timeout=5.0)], SOURCES)
    before = '{"max_tokens":4000}'
    options = {"word": "options", "shop_id": None, "before": before, "after": f"{before}, timeout 5 s"}
    assert last == {"round": 2, "model_id": "small", "since": 0, "changed": [options]}


@pytest.mark.parametrize(
    ("second", "changed"),
    [
        pytest.param(
            [shown(1, other_options="{}"), shown(1, "flowers")],
            [("options", "tools", '{"max_tokens":4000}', "{}")],
            id="one shop of two",
        ),
        pytest.param(
            [shown(1, other_options="{}"), shown(1, "flowers", other_options="{}")],
            [("options", None, '{"max_tokens":4000}', "{}")],
            id="the same in each shop",
        ),
        pytest.param(
            [shown(1, other_options="{}"), shown(1, "flowers", other_options='{"x":1}')],
            [
                ("options", "flowers", '{"max_tokens":4000}', '{"x":1}'),
                ("options", "tools", '{"max_tokens":4000}', "{}"),
            ],
            id="another change in each shop",
        ),
    ],
)
def test_a_change_names_its_shop_unless_each_shop_asked_before_gives_the_same(second, changed):
    assert sorted(changed_in(1, shown(0), shown(0, "flowers"), *second)) == sorted(changed)

import pytest
from journal_rows import a_run, final, provisional

from benchmarks.stop import Stop
from journal.rounds import find_final_sources, make_rounds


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
        pytest.param(run("new", 2, model_options='{"max_tokens": 4000}'), [["old", "new"]], id="options written apart"),
        pytest.param(run("new", 2, served=["small-2"]), [["old"], ["new"]], id="another model answers"),
        pytest.param(run("new", 2, served=[]), [["old", "new"]], id="a provider that names no model"),
    ],
)
def test_a_round_is_one_program_until_a_model_is_asked_in_another_way_in_the_same_shop(newer, rounds):
    assert [[one["run_id"] for one in place] for place in make_rounds([newer, OLD])] == rounds


def test_a_series_with_one_change_begins_a_round_with_all_its_runs_and_the_next_series_joins_it():
    def series(day, catalogue):
        flowers = run(f"flowers{day}", day, shop_id="INVENTED_flower_shop")
        return [flowers, run(f"tools{day}", day, shop_sha256=catalogue * 64)]

    rounds = make_rounds([*series(1, "b"), *series(2, "e"), *series(3, "e")])
    assert [[one["run_id"] for one in place] for place in rounds] == [
        ["flowers1", "tools1"],
        ["flowers2", "tools2", "flowers3", "tools3"],
    ]


NO_GRADE = {"final_answered": None}


@pytest.mark.parametrize(
    ("grades", "sources"),
    [
        pytest.param([NO_GRADE, provisional(2) | NO_GRADE], {}, id="provisional"),
        pytest.param([final(2, by="persons"), NO_GRADE], {"r" * 64: "persons"}, id="persons"),
        pytest.param([final(2, by="graders")], {"r" * 64: "graders"}, id="graders"),
        pytest.param([final(2, by="graders"), final(0, by="persons")], {"r" * 64: "both"}, id="the whole test"),
        pytest.param(
            [final(2, by="graders"), final(0, by="persons"), final(2, by="graders", rule="s")],
            {"r" * 64: "both", "s" * 64: "graders"},
            id="two rules",
        ),
    ],
)
def test_the_whole_round_says_who_gave_the_grades_that_count_under_each_rule(grades, sources):
    assert find_final_sources(grades) == sources


def test_a_grade_that_counts_from_nobody_known_stops():
    with pytest.raises(Stop, match="The run old has a grade that counts, by None"):
        find_final_sources([final(2, by=None) | {"run_id": "old"}])

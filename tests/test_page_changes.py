"""What changed for a model since the round before: site/calc/changes.js, run in Node."""

import pytest
from page_bridge import call, run_page

from results_page.invented.rows import a_round, an_answer, final, make_file

SMALL, LARGE = "INVENTED/small", "INVENTED/large"
TOOLS, FLOWERS = "INVENTED_tool_shop", "INVENTED_flower_shop"
SAME = {"changed": [], "added": [], "removed": []}


def list_changes(data, **filters):
    (found,) = run_page([call("calc/changes.js", "listChanges", filters, opened=True)], data)
    return found


# The second round has other options, and the third one another provider and other prices in the shop of flowers.
OTHER_OPTIONS = {"model_options": '{"max_tokens":9}'}
OTHER_PROVIDER = OTHER_OPTIONS | {"provider": "INVENTED other provider"}
FLOWERS_RUN = {"run_id": "flowers", "shop_id": FLOWERS}
WORDS = make_file(
    a_round(1, an_answer()),
    a_round(1, an_answer("Q2"), **FLOWERS_RUN | {"run_id": "flowers1"}),
    a_round(2, an_answer(), **OTHER_OPTIONS),
    a_round(3, an_answer(), **OTHER_PROVIDER),
    a_round(3, an_answer("Q2"), shop_sha256="e" * 64, **OTHER_PROVIDER, **FLOWERS_RUN),
)
FIRST, SECOND, THIRD = (one["key"] for one in WORDS["rounds"])


@pytest.mark.parametrize(
    ("filters", "said"),
    [
        pytest.param(
            {"shop": [TOOLS]},
            [(SECOND, FIRST, ["program", "options"]), (THIRD, SECOND, ["program", "provider"])],
            id="one shop, without the change of the other",
        ),
        pytest.param(
            {"shop": [FLOWERS]},
            [(THIRD, FIRST, ["program", "options", "provider", "catalogue"])],
            id="a shop that a round left out",
        ),
        pytest.param({"round": [SECOND]}, [], id="one round"),
    ],
)
def test_the_words_are_those_since_the_round_before_that_the_filters_keep(filters, said):
    assert [(one["at"], one["since"], one["words"]) for one in list_changes(WORDS, **filters)] == said


# Both shops lose their options in the second round, and only the first one has them again in the third.
BACK = make_file(
    a_round(1, an_answer()),
    a_round(1, an_answer("Q2"), **FLOWERS_RUN | {"run_id": "flowers1"}),
    a_round(2, an_answer(), **OTHER_OPTIONS),
    a_round(2, an_answer("Q2"), **OTHER_OPTIONS, **FLOWERS_RUN | {"run_id": "flowers2"}),
    a_round(3, an_answer()),
    a_round(3, an_answer("Q2"), **OTHER_OPTIONS, **FLOWERS_RUN),
)


@pytest.mark.parametrize(
    ("shop", "words"),
    [
        pytest.param({}, ["program", "options"], id="one shop of two is not as before"),
        pytest.param({"shop": [TOOLS]}, ["program"], id="as before"),
        pytest.param({"shop": [FLOWERS]}, ["program", "options"], id="not as before"),
    ],
)
def test_what_came_back_to_its_first_value_between_two_kept_rounds_is_no_change(shop, words):
    first, _, third = (one["key"] for one in BACK["rounds"])
    [change] = list_changes(BACK, round=[first, third], **shop)
    assert (change["since"], change["words"]) == (first, words)


# The first round has a grade in the shop of tools only, and the second one has another rule in both.
GRADED_LATER = make_file(
    a_round(1, an_answer(**final(2))),
    a_round(1, an_answer("Q2"), **FLOWERS_RUN | {"run_id": "flowers1"}),
    a_round(2, an_answer(**final(2, rule="s"))),
    a_round(2, an_answer("Q2", **final(2, rule="s")), **FLOWERS_RUN),
)


@pytest.mark.parametrize(
    ("shop", "words"),
    [
        pytest.param(TOOLS, ["program", "rule"], id="graded by another rule before"),
        pytest.param(FLOWERS, ["program"], id="not graded before"),
    ],
)
def test_the_rule_changes_only_in_a_shop_that_had_a_grade_before(shop, words):
    [change] = list_changes(GRADED_LATER, shop=[shop])
    assert change["words"] == words


# The third round changes in both shops what the second one gave. The first round gave it in the shop of tools only: the
# shop of flowers had no grade there, and its provider named no model.
IN_SECOND = {"model_served": "INVENTED/a"} | final(2, graded_by="persons", rule="r")
IN_THIRD = {"model_served": "INVENTED/b"} | final(2, graded_by="graders", rule="s")
GIVEN_LATER = make_file(
    a_round(1, an_answer(**IN_SECOND)),
    a_round(1, an_answer("Q2", model_served=None), **FLOWERS_RUN | {"run_id": "flowers1"}),
    a_round(2, an_answer(**IN_SECOND)),
    a_round(2, an_answer("Q2", **IN_SECOND), **FLOWERS_RUN | {"run_id": "flowers2"}),
    a_round(3, an_answer(**IN_THIRD)),
    a_round(3, an_answer("Q2", **IN_THIRD), **FLOWERS_RUN),
)


@pytest.mark.parametrize(
    ("shop", "words"),
    [
        pytest.param(TOOLS, ["program", "serves", "rule", "graders"], id="given in the first round"),
        pytest.param(FLOWERS, ["program"], id="given later"),
    ],
)
def test_a_value_that_came_after_the_first_kept_round_is_no_change_when_it_changes_again(shop, words):
    first, _, third = (one["key"] for one in GIVEN_LATER["rounds"])
    [change] = list_changes(GIVEN_LATER, round=[first, third], shop=[shop])
    assert change["words"] == words


def test_a_shop_that_came_after_the_first_kept_round_has_no_change():
    data = make_file(
        a_round(1, an_answer()),
        a_round(2, an_answer("Q2"), **FLOWERS_RUN | {"run_id": "flowers2"}),
        a_round(3, an_answer()),
        a_round(3, an_answer("Q2"), **FLOWERS_RUN, **OTHER_OPTIONS),
    )
    first, _, third = (one["key"] for one in data["rounds"])
    [change] = list_changes(data, round=[first, third])
    assert change["words"] == ["program"]


def a_repeat(day, *answers, **changes):
    """Round 1 asked again on another day."""
    return a_round(day, *answers, **{"repeat": 1, "program_sha256": "1" * 64} | changes)


def test_a_repeat_is_compared_with_the_round_before_it_and_the_next_round_and_repeat_with_that_same_round():
    data = make_file(
        a_round(1, an_answer(**final(2, graded_by="persons")), an_answer("Q2")),
        a_repeat(2, an_answer(**final(2, graded_by="graders"))),
        a_repeat(3, an_answer(**final(2, graded_by="persons")), an_answer("Q2"), repeat=2),
        a_round(4, an_answer(**final(2, graded_by="persons")), an_answer("Q2")),
    )
    first, *later = (one["key"] for one in data["rounds"])
    found = [(one["at"], one["since"], one["words"], len(one["questions"]["removed"])) for one in list_changes(data)]
    assert found == [(later[0], first, ["graders"], 1), (later[1], first, [], 0), (later[2], first, ["program"], 0)]


def test_a_repeat_is_of_an_older_round_when_the_one_before_it_is_of_another_program():
    data = make_file(
        a_round(1, an_answer(**final(2, graded_by="persons"))),
        a_repeat(2, an_answer(**final(2, graded_by="graders"))),
        a_round(3, an_answer()),
        a_repeat(4, an_answer(), repeat=2),
    )
    changes = list_changes(data)
    asked = [call("calc/changes.js", "isRepeatOfAnother", data, change) for change in changes]
    assert run_page(asked) == [False, False, True]


def test_a_grade_that_only_a_repeat_had_before_the_first_kept_round_is_no_change_when_the_rule_changes_later():
    data = make_file(
        a_round(1, an_answer()),
        a_repeat(2, an_answer(**final(2, rule="r"))),
        a_round(3, an_answer()),
        a_round(4, an_answer(**final(2, rule="r"))),
        a_round(5, an_answer(**final(2, rule="s"))),
    )
    _, _, third, _, last = (one["key"] for one in data["rounds"])
    [change] = list_changes(data, round=[third, last])
    assert (change["since"], change["words"]) == (third, ["program"])


def test_each_model_has_the_questions_that_changed_since_its_own_last_round():
    data = make_file(
        a_round(1, *map(an_answer, ("Q1", "Q2", "Q3"))),
        a_round(2, an_answer("Q1"), run_id="large2", model_id=LARGE),
        a_round(3, an_answer("Q1"), an_answer("Q2", question_key="another key"), an_answer("Q4")),
        a_round(3, an_answer("Q1"), run_id="large3", model_id=LARGE),
    )
    names = [one["question_key"] for one in data["questions"]]

    found = {
        one["model"]: {key: [names[line] for line in lines] for key, lines in one["questions"].items()}
        for one in list_changes(data)
    }

    assert found == {
        SMALL: {"changed": ["another key"], "added": ["The key of Q4"], "removed": ["The key of Q3"]},
        LARGE: SAME,
    }

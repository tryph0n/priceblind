"""The shown point of the chart: site/state/chart.js, run in Node."""

from page_bridge import call, run_page

from results_page.invented.rows import a_round, an_answer, final, make_file

SMALL, LARGE = "INVENTED/small", "INVENTED/large"
FULL = final(2)


def ask(numbers, **changes):
    return [an_answer(f"Q{number}", **changes) for number in numbers]


def ask_large(day, numbers, **changes):
    return a_round(day, *ask(numbers, **changes), run_id=f"large{day}", model_id=LARGE)


def open_chart(data, **choices):
    """(the state with these choices, its chart)"""
    [opening] = run_page([call("state/state.js", "openPage", data)])
    state = opening | {"models": [SMALL]} | choices
    return state, *run_page([call("state/chart.js", "openChart", state, opened=True)], data)


def find_shown(data, *models):
    return open_chart(data, models=list(models))[1]["shown"]


def test_the_box_shows_the_last_point_drawn_of_the_model_ticked_last():
    data = make_file(
        a_round(1, *ask(range(6), **FULL)),
        ask_large(1, range(6), **FULL),
        a_round(2, *ask(range(6), **FULL)),
        a_round(3, *ask(range(6))),
        ask_large(3, range(6), **FULL),
    )
    rounds = [one["key"] for one in data["rounds"]]

    assert find_shown(data, LARGE, SMALL) == {"line": SMALL, "at": rounds[1]}  # nobody graded its third round
    assert find_shown(data, SMALL, LARGE) == {"line": LARGE, "at": rounds[2]}


def test_the_box_shows_the_last_round_of_a_model_without_a_point():
    assert find_shown(make_file(*(a_round(day, *ask(range(3), **FULL)) for day in (1, 2))), SMALL) == {
        "line": SMALL,
        "at": "run2",
    }

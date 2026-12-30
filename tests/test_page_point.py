"""The shown point of the chart and what the page says of it: state/chart.js and the words of Explore, run in Node."""

from page_bridge import call, run_page

from results_page.invented.rows import a_round, an_answer, final, make_file, provisional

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


def list_notes(*rounds, top=None, **choices):
    data = make_file(*rounds)
    return run_page([call("screens/chart-notes.js", "listNotes", data, *open_chart(data, **choices), top)])[0]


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


def test_the_page_says_each_round_without_a_point_and_the_lines_with_the_same_holes_together():
    rounds = [run for day in (1, 5, 6, 7) for run in (a_round(day, *ask(range(6))), ask_large(day, range(6)))]
    small = a_round(2, *ask(range(6), **FULL)), a_round(3, *ask(range(6), **FULL)), a_round(4, *ask(range(4), **FULL))
    large = ask_large(2, range(6), **FULL), ask_large(3, range(6), **provisional(2))
    chosen = {"models": [SMALL, LARGE], "all_questions": True}

    assert list_notes(*rounds, *small, *large, **chosen) == [
        f"{SMALL}: no point in rounds 1 and 5 to 7 (not graded) and round 4 (fewer than 6 questions).",
        f"{LARGE}: no point in rounds 1 and 5 to 7 (not graded), round 3 (graded by others only) "
        "and round 4 (not asked).",
    ]
    assert list_notes(*rounds, small[0], large[0], **chosen) == [
        f"{SMALL} and {LARGE}: no point in rounds 1 and 3 to 5 (not graded).",
    ]


def test_the_page_says_that_a_line_breaks_that_an_axis_is_cut_and_that_one_round_is_no_curve():
    first, second = a_round(1, *ask(range(6), **FULL)), a_round(2, *ask(range(7), **FULL))

    assert list_notes(first, second) == []
    assert list_notes(first, second, all_questions=True) == [
        "Where a line breaks, its questions are not the same as before."
    ]
    assert list_notes(first, top="20%") == [
        "One round so far: a model shows one point. Its curve starts with round 2.",
        "The axis stops at 20%, not at 100%.",
    ]

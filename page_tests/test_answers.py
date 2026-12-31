"""The list of Answers in a browser: its numbers, its rows, what stays at the top, and the ways out of it."""

import pytest
from playwright.sync_api import expect

from results_page.invented.rows import a_failure, a_round, an_answer, final, make_file, provisional

# The top of the first and of the last character of the version, "5-5", in the title.
READ_TOPS = """title => {
    const text = document.createTreeWalker(title, NodeFilter.SHOW_TEXT);
    while (!text.nextNode().data.includes("5-5")) continue;
    const start = text.currentNode.data.indexOf("5-5");
    return [start, start + 2].map(place => {
        const range = document.createRange();
        range.setStart(text.currentNode, place);
        range.setEnd(text.currentNode, place + 1);
        return range.getBoundingClientRect().top;
    });
}"""
TWO_MESSAGES = {
    "question": "Bonjour, vous avez une perceuse ?\nPour du béton.",
    "screen": "[customer] Bonjour, vous avez une perceuse ?\nOui.\n\n[customer] Pour du béton.\nCelle-ci.",
}


def ask(run, *grades):
    """A run of the round 1 in a French shop, with one question for each grade."""
    answers = [an_answer(f"Q{number}", **grade) for number, grade in enumerate(grades)]
    return a_round(0, *answers, run_id=f"run{run}", series=f"INVENTED-{run}", shop_language="fr")


RIGHT, WRONG, FALSE = final(2), final(0), final(1, ["price"])
THREE_SERIES = make_file(
    ask(0, RIGHT, RIGHT | TWO_MESSAGES, WRONG, {}, a_failure()),
    ask(1, RIGHT, FALSE | TWO_MESSAGES, WRONG, RIGHT, RIGHT),
    ask(2, RIGHT, RIGHT | TWO_MESSAGES, WRONG, RIGHT, RIGHT),
)
MANY = make_file(ask(0, WRONG, *[RIGHT] * 91))
PROVISIONAL = make_file(ask(0, provisional(2), provisional(0), provisional(1, ["rule"])))


@pytest.fixture
def open_answers(serve, visit):
    """Opens the answers of the one model in the one round of a data file, at a width."""

    def open_at(data, width=1280, choices=""):
        visitor = visit(serve(data))
        visitor.resize(width)
        round_key = data["rounds"][0]["key"]
        visitor.open(f"#answers?model=INVENTED/small&round={round_key}{choices}")
        expect(visitor.page.get_by_role("heading", level=1)).to_contain_text("the worst first")
        return visitor

    return open_at


def test_with_three_series_a_question_is_one_row_that_says_the_fault_of_the_second_series(open_answers):
    visitor = open_answers(THREE_SERIES)
    visitor.expect_total("5 questions")
    rows = visitor.find_answers()

    assert rows.count() == 5
    result = visitor.page.locator(".result")
    expect(result).to_contain_text("2 right of 4. 1 with a false statement, 0 with dangerous advice.")
    expect(result).to_contain_text("Not among these 4: 1 not graded.")
    expect(rows.nth(0)).to_contain_text("Right, false price or total in 1 of 3 tries")
    expect(rows.nth(1)).to_contain_text("No answer came")
    expect(rows.nth(4)).to_contain_text("Not graded")
    expect(result.get_by_role("listitem").filter(has_text="Not graded")).to_have_count(1)
    expect(rows.nth(0).locator("[lang=fr]")).to_have_text("Bonjour, vous avez une perceuse ?")
    expect(rows.nth(0)).to_contain_text("(+1 message)")


@pytest.mark.webkit
@pytest.mark.parametrize("width", [320, 375, 768, 1280])
def test_the_legend_stays_at_the_top_and_never_covers_the_row_with_the_focus(open_answers, width):
    visitor = open_answers(MANY, width)
    rows, focused = visitor.find_answers(), visitor.page.locator("tr:has(a:focus)")
    legend = visitor.page.get_by_role("listitem").filter(has_text="Wrong or missing").locator("..")
    heads = visitor.page.get_by_role("columnheader", name="Question")
    assert rows.count() == 22
    visitor.expect_total("92 questions")
    expect(visitor.page.locator(".result")).to_contain_text("91 right of 92, 99%.")

    visitor.page.get_by_role("button", name="Show the 70 other answers").click()

    expect(rows).to_have_count(92)
    expect(rows.nth(22).get_by_role("link")).to_be_focused()
    visitor.page.keyboard.press("End")
    expect(rows.nth(91)).to_be_in_viewport()
    assert visitor.read_place(legend)[0] == 0
    covered = []
    for index in reversed(range(92)):
        rows.nth(index).get_by_role("link").focus()
        top = max(visitor.read_place(legend)[1], visitor.read_place(heads)[1] if width == 1280 else 0)
        if visitor.read_place(focused)[0] < top - 0.5:
            covered.append(index)
    assert covered == []
    assert visitor.sideways_scroll() <= 0


def test_on_a_phone_a_screen_reader_gets_one_head_for_each_cell_of_a_row(open_answers):
    visitor = open_answers(PROVISIONAL, 375)
    cells = visitor.find_answers().first.get_by_role("cell")
    assert visitor.page.get_by_role("columnheader").count() == cells.count() == 5


def test_back_gives_the_list_again_with_all_the_rows_that_were_shown(open_answers):
    visitor = open_answers(MANY)
    visitor.page.get_by_role("button", name="Show the 70 other answers").click()
    expect(visitor.find_answers()).to_have_count(92)
    visitor.expect_number("Price", 92)
    before = visitor.read_view()

    visitor.pick("Wrong or missing")
    expect(visitor.find_answers()).to_have_count(1)
    visitor.expect_number("Price", 1)  # the page counts one list after the other, and this one is the last
    visitor.go_back()

    expect(visitor.find_answers()).to_have_count(92)
    visitor.expect_total("92 questions")
    visitor.expect_number("Price", 92)
    assert visitor.read_view() == before


def test_a_filter_on_the_answers_says_how_many_of_them_the_list_has(open_answers):
    visitor = open_answers(PROVISIONAL)

    visitor.pick("Half of the answer")

    expect(visitor.page.get_by_text("Filters: Result: Half of the answer. The list has 1 of these 3.")).to_be_visible()
    visitor.expect_total("1 question")
    expect(visitor.find_answers()).to_have_count(1)


def test_filters_that_leave_no_answer_are_named_and_a_link_clears_them(open_answers):
    visitor = open_answers(PROVISIONAL, choices="&filter.result=right&filter.fault=danger")
    sentence = "No answer for these filters: Result: Right; False or dangerous: Dangerous advice."
    expect(visitor.page.get_by_text(sentence)).to_be_visible()

    link = visitor.page.get_by_role("link", name="Clear the filters")
    link.focus()
    expect(link).not_to_have_css("outline-style", "none")
    link.press("Enter")

    expect(visitor.find_answers()).to_have_count(3)
    expect(visitor.page.get_by_role("region", name="The answers")).to_be_focused()
    expect(visitor.find_option("Round 1, 5 Jan 2027")).to_be_checked()


def test_a_round_that_shares_no_question_says_it_once_and_does_not_blame_the_filters(open_answers):
    data = make_file(ask(0, RIGHT, WRONG), a_round(1, an_answer("Q9", **RIGHT), series="INVENTED-0"))
    visitor = open_answers(data, choices="&filter.result=right")
    result = visitor.page.locator(".result")
    expect(result).to_contain_text("No question can be compared with the other rounds (use all 2).")
    expect(result).not_to_contain_text("No answer for these filters")

    visitor.page.get_by_role("link", name="use all 2").click()

    expect(visitor.find_answers()).to_have_count(1)


def test_a_title_on_a_phone_never_leaves_the_last_character_of_a_model_alone(serve, visit):
    """A model that models.toml does not name has its identifier in the title. This one can break at 412 to 428 px."""
    data = make_file(a_round(0, an_answer(), model_id="invented/model-5-5"))
    visitor = visit(serve(data))
    visitor.open(f"#answers?model=invented/model-5-5&round={data['rounds'][0]['key']}")
    title = visitor.page.get_by_role("heading", name="Answers of invented/model-5-5, round 1, 5 Jan 2027")
    tops = {}
    for width in range(320, 440, 4):
        visitor.resize(width)
        tops[width] = title.evaluate(READ_TOPS)
    assert [width for width, (first, last) in tops.items() if first != last] == []


def test_provisional_grades_are_said_above_the_first_row(open_answers):
    text = open_answers(PROVISIONAL).page.locator(".result").inner_text()
    assert 0 < text.find("No person checked these grades: they are provisional.") < text.find("INVENTED question")


def test_back_to_the_chart_gives_the_chart_with_the_filters_that_it_had(open_answers):
    visitor = open_answers(PROVISIONAL, choices="&filter.kind=price&chart.kind=")

    visitor.page.get_by_role("link", name="Back to the chart").click()

    expect(visitor.page.get_by_role("link", name="Explore")).to_have_attribute("aria-current", "page")
    assert visitor.read_address() == (
        "#explore?measure=right&along=round&split_by=model&models=INVENTED%2Fsmall&mark.0=INVENTED%2Fsmall"
    )

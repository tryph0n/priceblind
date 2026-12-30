"""The tab Explore: the chart of the ticked models, on a desk and on a phone."""

import pytest
from playwright.sync_api import expect
from visitor import READ_POINTS, READ_TEXTS, find_covered, find_outside

from results_page.invented.rows import a_round, an_answer, final, make_file

SMALL, LARGE = "INVENTED/small", "INVENTED/large"
LONG = [f"INVENTED-maker/Model-{index}-Large-Mixture-4-1T-A52B-Instruct-2703" for index in range(4)]
BLUE, GREEN = "var(--line-1)var(--page)", "var(--line-2)var(--page)"
# Notes if the lines leave the screen, even between two drawings.
WATCH_LINES = """() => {
    window.isGone = false;
    const look = () => { window.isGone ||= !document.querySelector(".lines svg"); };
    new MutationObserver(look).observe(document.body, { childList: true, subtree: true });
}"""


def ask(day, model, right, count=8):
    """The run of one model in one round, with this number of right answers."""
    grades = [final(2 if index < right else 0) for index in range(count)]
    answers = [an_answer(f"Q{index}", **grade) for index, grade in enumerate(grades)]
    return a_round(day, *answers, run_id=f"{day} {model}", series=f"{day} {model}", model_id=model)


TWO = make_file(
    *(ask(day, SMALL, right) for day, right in enumerate((2, 4, 6))),
    *(ask(day, LARGE, right) for day, right in enumerate((3, 5, 8))),
)
MANY = make_file(*(ask(day, name, 4 + (day + index) % 5) for day in range(30) for index, name in enumerate(LONG)))


@pytest.fixture
def open_page(serve, visit):
    """Opens the page of a data file, at an address."""

    def open_at(address="#explore", data=TWO):
        visitor = visit(serve(data))
        visitor.open(address)
        return visitor

    return open_at


def expect_chart(page, said):
    """Wait until the chart is drawn with these words, which name its last figures and the shown point."""
    expect(
        page.get_by_role("img", name=f"Right answers over the rounds, one line for each model. {said}")
    ).to_be_visible()


def read_heights(page, look):
    """The heights of the points with this look, from the left to the right."""
    points = sorted(page.locator(".lines").evaluate(READ_POINTS), key=lambda point: point["x"])
    return [round(point["y"]) for point in points if point["look"] == look]


@pytest.mark.webkit
def test_a_second_model_gives_a_second_line_and_the_first_one_stays_as_it_was(open_page):
    visitor = open_page()
    page = visitor.page

    visitor.pick(SMALL)
    expect_chart(page, f"{SMALL}: 6 of 8 in round 3. Shown: {SMALL}, round 3.")
    alone = read_heights(page, BLUE)
    one = visitor.read_view()
    page.evaluate(WATCH_LINES)
    visitor.pick(LARGE)
    expect_chart(page, f"{SMALL}: 6 of 8 in round 3; {LARGE}: 8 of 8 in round 3. Shown: {LARGE}, round 3.")

    first, second, third = alone
    assert first > second > third  # its share grows
    assert read_heights(page, BLUE) == alone
    assert len(read_heights(page, GREEN)) == 3
    said = {text["said"] for text in page.locator(".lines").evaluate(READ_TEXTS)}
    assert {SMALL, LARGE, "6 of 8", "8 of 8", "round 1", "5 Jan", "program"} <= said
    assert page.evaluate("isGone") is False

    visitor.pick(LARGE)
    expect_chart(page, f"{SMALL}: 6 of 8 in round 3. Shown: {SMALL}, round 3.")
    visitor.find_option(LARGE).blur()
    assert visitor.read_view() == one


def test_a_chart_without_a_common_question_says_so_and_its_link_uses_all_the_questions(open_page):
    parts = [a_round(day, *[an_answer(f"{day}-{index}", **final(2)) for index in range(6)]) for day in (1, 2)]
    visitor = open_page("#explore?models=INVENTED%2Fsmall", make_file(*parts))
    page = visitor.page
    expect(page.get_by_text("These rounds asked no question in the same words")).to_be_visible()

    page.get_by_role("link", name="Use all the questions of each round").click()

    expect_chart(page, f"{SMALL}: 6 of 6 in round 2. Shown: {SMALL}, round 2.")


@pytest.mark.webkit
@pytest.mark.parametrize("width", [320, 375])
def test_on_a_phone_thirty_rounds_and_four_long_names_fit_and_nothing_scrolls_to_the_side(open_page, width):
    visitor = open_page(data=MANY)
    page = visitor.page
    visitor.resize(width)
    for name in LONG:
        visitor.pick(name)
    expect(page.locator(f".lines [role=img][aria-label*='{LONG[3]}: ']")).to_be_visible()

    texts = page.locator(".lines").evaluate(READ_TEXTS)

    assert visitor.sideways_scroll() <= 0
    assert find_covered(texts) == []
    assert find_outside(texts, page.locator(".lines").bounding_box()) == []

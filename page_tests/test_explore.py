"""The tab Explore: the chart of the ticked models and the box of one point, with the mouse, by keyboard, on a phone."""

import re

import pytest
from playwright.sync_api import expect

from page_tests.visitor import READ_POINTS, READ_TEXTS, Visitor, find_covered, find_outside
from results_page.invented.rows import a_round, an_answer, final, make_file

SMALL, LARGE = "INVENTED/small", "INVENTED/large"
LONG = [f"INVENTED-maker/Model-{index}-Large-Mixture-4-1T-A52B-Instruct-2703" for index in range(4)]
BLUE, GREEN = "var(--line-1)var(--page)", "var(--line-2)var(--page)"
KINDS = "Right answers by kind of question, one result for each model"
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
ONE = make_file(ask(0, SMALL, 20, count=25))
SIXTY = make_file(*(ask(0, name, 30 + index, count=60) for index, name in enumerate(LONG)))
EQUAL = make_file(*(ask(day, f"INVENTED/{index}", 8) for day in range(12) for index in range(4)))
MANY = make_file(*(ask(day, name, 4 + (day + index) % 5) for day in range(30) for index, name in enumerate(LONG)))


# The share of each point that no other point covers, on a grid of quarters of a pixel.
READ_UNCOVERED = """place => {
    const points = [...place.querySelectorAll("svg .mark-symbol path")];
    return points.map(point => {
        const { left, right, top, bottom } = point.getBoundingClientRect();
        let [all, seen] = [0, 0];
        for (let x = left; x < right; x += 0.25) for (let y = top; y < bottom; y += 0.25) {
            const here = document.elementsFromPoint(x, y).filter(element => points.includes(element));
            if (here.includes(point)) all += 1;
            if (here[0] === point) seen += 1;
        }
        return seen / all;
    });
}"""
TICKED = "#explore?models=INVENTED%2Fsmall&models=INVENTED%2Flarge"


@pytest.fixture
def open_page(serve, visit):
    """Opens the page of a data file, at an address."""

    def open_at(address="#explore", data=TWO):
        visitor = visit(serve(data))
        visitor.open(address)
        return visitor

    return open_at


@pytest.mark.parametrize("width", [390, 1280])
def test_the_first_screen_says_what_is_right_that_the_shops_are_invented_and_the_name_of_the_model(open_page, width):
    data = make_file(ask(0, "anthropic/claude-haiku-5-5", 20, count=25))
    visitor = open_page("#explore", data)
    visitor.resize(width)
    page = visitor.page
    right = page.get_by_text("An answer is right when it says all that it should, and nothing false or dangerous.")
    invented = page.get_by_text("The shops, their products and their prices are invented.")

    visitor.open("#explore?models=anthropic%2Fclaude-haiku-5-5")  # the address names the model by its identifier

    expect(right).to_be_in_viewport(ratio=1)
    expect(invented).to_be_in_viewport(ratio=1)
    expect(visitor.find_option("Claude Haiku 5.5 (Anthropic)")).to_be_checked()
    expect(find_box(page)).to_contain_text("Claude Haiku 5.5 (Anthropic)")
    page.get_by_role("combobox", name="Measure").select_option(label="Dangerous advice")
    expect(right).to_have_count(0)
    expect(invented).to_be_visible()


def expect_chart(page, said):
    """Wait until the chart is drawn with these words, which name its last figures and the shown point."""
    expect(
        page.get_by_role("img", name=f"Right answers over the rounds, one line for each model. {said}")
    ).to_be_visible()


def find_box(page):
    return page.get_by_role("region", name="The point in words")


def read_heights(page, look):
    """The heights in the chart of the points with this look, from the left to the right."""
    lines = page.locator(".lines")
    points = sorted(lines.evaluate(READ_POINTS), key=lambda point: point["x"])
    top = lines.bounding_box()["y"]  # the text above the chart can take one more line
    return [round(point["y"] - top) for point in points if point["look"] == look]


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


def test_with_the_keyboard_alone_the_box_gives_each_point_and_keeps_the_focus(open_page):
    visitor = open_page(TICKED)
    page = visitor.page
    box = find_box(page)
    line, before = box.get_by_role("combobox", name="Line"), box.get_by_role("button", name="Before round")
    expect(box).to_contain_text("8 right of 8.")
    expect_chart(page, f"{SMALL}: 6 of 8 in round 3; {LARGE}: 8 of 8 in round 3. Shown: {LARGE}, round 3.")
    opening = visitor.read_view()

    line.focus()
    page.keyboard.press("Tab")
    expect(before).to_be_focused()
    said = []
    for number in (2, 1):
        page.keyboard.press("Enter")
        expect(box).to_contain_text(f"round {number}")
        expect(before).to_be_focused()
        said.append(box.locator(".said b").inner_text())
    expect(before).to_have_attribute("aria-disabled", "true")
    page.keyboard.press("Shift+Tab")
    page.keyboard.press("ArrowUp")

    expect(box).to_contain_text("2 right of 8.")
    expect(line).to_be_focused()
    expect(line).to_have_value(SMALL)
    assert said == ["5 right of 8.", "3 right of 8."]
    expect_chart(page, f"{SMALL}: 6 of 8 in round 3; {LARGE}: 8 of 8 in round 3. Shown: {SMALL}, round 1.")
    for _ in range(3):
        visitor.go_back()
    expect(box).to_contain_text("8 right of 8.")
    line.blur()
    expect_chart(page, f"{SMALL}: 6 of 8 in round 3; {LARGE}: 8 of 8 in round 3. Shown: {LARGE}, round 3.")
    assert visitor.read_view() == opening


def test_the_chosen_point_stays_when_a_model_is_ticked_or_another_measure_is_chosen(open_page):
    visitor = open_page(TICKED.partition("&")[0])
    page = visitor.page
    box = find_box(page)
    box.get_by_role("button", name="Before round 3").click()
    expect(box).to_contain_text("4 right of 8.")

    visitor.pick(LARGE)
    expect(box).to_contain_text("4 right of 8.")
    page.get_by_role("combobox", name="Measure").focus()
    page.get_by_role("combobox", name="Measure").select_option("danger")

    expect(box).to_contain_text("0 of 8 with dangerous advice.")
    expect(box).to_contain_text("round 2")
    expect(page.get_by_role("combobox", name="Measure")).to_be_focused()

    page.get_by_role("combobox", name="Measure").select_option("cost")

    expect(page.locator("p.basis").first).to_contain_text("The cost differs with the set of questions")


def test_the_box_opens_as_many_answers_as_it_says_and_back_gives_the_chart_again(open_page):
    visitor = open_page(TICKED)
    page = visitor.page
    find_box(page).get_by_role("button", name="Before round 3").click()
    expect_chart(page, f"{SMALL}: 6 of 8 in round 3; {LARGE}: 8 of 8 in round 3. Shown: {LARGE}, round 2.")
    chart = visitor.read_view()

    page.get_by_role("link", name="See these 8 answers").click()
    expect(page.get_by_role("heading", name=f"{LARGE}, round 2")).to_be_visible()
    expect(page.get_by_role("heading", name="8 questions")).to_be_visible()
    expect(page.get_by_role("heading", level=1)).to_be_focused()

    visitor.go_back()
    expect_chart(page, f"{SMALL}: 6 of 8 in round 3; {LARGE}: 8 of 8 in round 3. Shown: {LARGE}, round 2.")
    expect(page.get_by_role("heading", level=1)).to_be_focused()
    assert visitor.read_view() == chart


def test_one_round_and_one_model_give_one_point_its_sentence_and_nothing_to_compare(open_page):
    visitor = open_page("#explore?models=INVENTED%2Fsmall", ONE)
    page = visitor.page

    expect_chart(page, f"{SMALL}: 80% in round 1. Shown: {SMALL}, round 1.")

    assert len(read_heights(page, BLUE)) == 1
    expect(
        page.get_by_text("One round so far: a model shows one point. Its curve starts with round 2.")
    ).to_be_visible()
    expect(find_box(page)).to_contain_text("20 right of 25.")
    expect(find_box(page).get_by_role("button")).to_have_count(0)
    expect(find_box(page).get_by_role("link")).to_have_text(["See these 25 answers"])


def test_a_chart_that_comes_late_shows_the_newest_choice(open_page):
    visitor = open_page()
    page = visitor.page
    held = []
    page.route("**/charts/lines.json", held.append)
    visitor.pick(SMALL)
    expect(page.get_by_text("Loading the chart")).to_be_visible()
    expect(find_box(page)).to_contain_text("6 right of 8.")

    visitor.pick(LARGE)
    visitor.pick(SMALL)
    expect(find_box(page)).to_contain_text("8 right of 8.")
    held[0].continue_()

    expect_chart(page, f"{LARGE}: 8 of 8 in round 3. Shown: {LARGE}, round 3.")
    assert read_heights(page, BLUE) == []


def test_without_the_chart_library_the_box_still_gives_each_point(page, serve):
    page.route("**/vega.min.js", lambda route: route.abort())
    visitor = Visitor(page, serve(TWO))

    visitor.open(TICKED)
    expect(page.locator(".lines").get_by_role("alert")).to_contain_text("could not be drawn")
    find_box(page).get_by_role("button", name="Before round 3").click()

    expect(find_box(page)).to_contain_text("5 right of 8.")
    expect(page.locator(".lines").get_by_role("alert")).to_contain_text("could not be drawn")


def test_rounds_without_a_common_question_say_it_once_and_draw_nothing_until_all_the_questions_are_used(open_page):
    parts = [a_round(day, *[an_answer(f"{day}-{index}", **final(2)) for index in range(6)]) for day in (1, 2)]
    ungraded = a_round(3, an_answer("3-0"))  # it keeps its question, because it has no figure to compare
    visitor = open_page("#explore?models=INVENTED%2Fsmall", make_file(*parts, ungraded))
    page = visitor.page
    result = page.locator(".result p:not(.meaning)")
    expect(result).to_have_text([re.compile(r"No question can be compared between these rounds \(use all 6\)\. $")])
    expect(page.locator(".lines")).to_have_count(0)

    page.get_by_role("link", name="use all 6").click()

    expect_chart(page, f"{SMALL}: 6 of 6 in round 2. Shown: {SMALL}, round 2.")
    expect(page.get_by_role("heading", level=1)).to_be_focused()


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


def ask_two_kinds(day, model, faults):
    """Six questions on a price, the first ones with this number of false prices, then two on safety with one each."""
    wrong = final(0, harm=["price"])
    prices = [
        an_answer(f"Q{index}", question_kind="price", **(wrong if index < faults else final(2))) for index in range(6)
    ]
    others = [an_answer(f"S{index}", question_kind="safety", **wrong) for index in range(2)]
    return a_round(day, *prices, *others, run_id=f"{day} {model}", series=f"{day} {model}", model_id=model)


TWO_KINDS = make_file(ask_two_kinds(0, SMALL, 3), ask_two_kinds(0, LARGE, 1))


def test_a_count_of_faults_opens_these_answers_under_the_filters_and_back_gives_the_whole_view(open_page):
    data = make_file(*(ask_two_kinds(day, model, 5 - day) for day in (0, 1, 2) for model in (SMALL, LARGE)))
    visitor = open_page(f"{TICKED}&filter.kind=price", data)
    page = visitor.page
    visitor.expect_total("6 questions")
    expect_chart(page, f"{SMALL}: 3 of 6 in round 3; {LARGE}: 3 of 6 in round 3. Shown: {LARGE}, round 3.")
    row = page.get_by_role("row", name="False price or shop rule")
    expect(row.get_by_role("cell")).to_have_text(["5 of 6 to 3 of 6", "5 of 6 to 3 of 6"])
    none = page.get_by_role("row", name="Dangerous advice").get_by_role("cell")
    expect(none).to_have_text(["0 of 6 to 0 of 6", "0 of 6 to 0 of 6"])
    expect(none.get_by_role("link")).to_have_count(0)
    chart = visitor.read_view()

    row.get_by_role("link", name=f"3 of 6: False price or shop rule, {SMALL}, round 3").click()

    expect(visitor.find_answers()).to_have_count(3)
    visitor.expect_total("3 questions")
    expect(page.get_by_role("heading", level=1)).to_contain_text(f"{SMALL}, round 3")
    visitor.go_back()
    expect_chart(page, f"{SMALL}: 3 of 6 in round 3; {LARGE}: 3 of 6 in round 3. Shown: {LARGE}, round 3.")
    visitor.expect_total("6 questions")
    assert visitor.read_view() == chart


def test_by_kind_the_weakest_comes_first_and_the_box_gives_each_kind_with_the_keyboard_alone(open_page):
    visitor = open_page(TICKED, TWO_KINDS)
    page = visitor.page
    box = find_box(page)
    expect_chart(page, f"{SMALL}: 3 of 8 in round 1; {LARGE}: 5 of 8 in round 1. Shown: {LARGE}, round 1.")
    opening = visitor.read_view()

    ways = page.get_by_role("combobox", name="Over the rounds, by kind of question or by shop")
    ways.focus()
    page.keyboard.press("ArrowDown")
    kinds = page.get_by_role("table", name=KINDS)
    expect(kinds.get_by_role("rowheader")).to_have_text(["Safety", "Price"])
    expect(ways).to_be_focused()
    price = kinds.get_by_role("row", name="Price").get_by_role("cell")
    expect(price).to_have_text(["3 of 6", "5 of 6"])
    expect(price.nth(0).locator(".result-mark")).to_have_count(6)
    expect(box).to_contain_text("0 right of 2.")

    box.get_by_role("button", name="After Safety").focus()
    page.keyboard.press("Enter")
    expect(box).to_contain_text("5 right of 6.")
    expect(box.get_by_role("link")).to_have_text(["See these 6 answers"])

    for _ in range(2):
        visitor.go_back()
    expect_chart(page, f"{SMALL}: 3 of 8 in round 1; {LARGE}: 5 of 8 in round 1. Shown: {LARGE}, round 1.")
    page.evaluate("document.activeElement.blur()")
    assert visitor.read_view() == opening


def test_a_click_on_a_kind_shows_it_in_the_box_and_back_gives_the_whole_view_again(open_page):
    visitor = open_page(f"{TICKED}&along=kind", TWO_KINDS)
    page = visitor.page
    box = find_box(page)
    expect(box).to_contain_text("0 right of 2.")
    opening = visitor.read_view()

    page.get_by_role("table", name=KINDS).get_by_role("cell", name="3 of 6").click()
    expect(box).to_contain_text("3 right of 6.")

    visitor.go_back()
    expect(box).to_contain_text("0 right of 2.")
    assert visitor.read_view() == opening


@pytest.mark.webkit
@pytest.mark.parametrize("width", [320, 375])
@pytest.mark.parametrize(
    ("choices", "data", "last"),
    [
        pytest.param("along=kind", SIXTY, ".kinds tr:last-child td:last-child .result-mark:nth-child(60)", id="marks"),
        pytest.param("numbers=yes", MANY, ".numbers tbody:nth-of-type(30) tr:nth-child(4) .of-value", id="numbers"),
    ],
)
def test_on_a_phone_a_table_of_four_long_names_fits_and_nothing_scrolls_to_the_side(
    open_page, width, choices, data, last
):
    models = "&".join(f"models={name.replace('/', '%2F')}" for name in LONG)
    visitor = open_page(f"#explore?{models}&{choices}", data)
    visitor.resize(width)
    expect(visitor.page.locator(last)).to_be_visible()
    assert visitor.sideways_scroll() <= 0


def test_numbers_takes_the_place_of_the_chart_with_the_same_figures_and_chart_gives_the_whole_view_again(open_page):
    visitor = open_page(TICKED)
    page = visitor.page
    drawn = f"{SMALL}: 6 of 8 in round 3; {LARGE}: 8 of 8 in round 3. Shown: {LARGE}, round 3."
    expect_chart(page, drawn)
    _, *opening = visitor.read_view()
    switch = page.get_by_role("group", name="Chart or numbers")

    switch.get_by_role("link", name="Numbers").focus()
    page.keyboard.press("Enter")

    numbers = page.get_by_role("table", name="Right answers over the rounds, one line for each model")
    expect(numbers.locator("td.of-value")).to_have_text(["2 of 8", "3 of 8", "4 of 8", "5 of 8", "6 of 8", "8 of 8"])
    expect(page.locator(".lines")).to_have_count(0)
    expect(switch.get_by_role("link", name="Numbers")).to_be_focused()
    expect(find_box(page)).to_contain_text("8 right of 8.")

    switch.get_by_role("link", name="Chart").click()
    expect_chart(page, drawn)
    page.evaluate("document.activeElement.blur()")
    address, *after = visitor.read_view()
    assert after == opening
    assert "numbers" not in address


@pytest.mark.parametrize(("count", "width"), [(2, 320), (4, 375)])
def test_on_a_phone_no_point_of_models_with_equal_figures_over_12_rounds_is_hidden(open_page, count, width):
    models = "&".join(f"models=INVENTED%2F{index}" for index in range(count))
    visitor = open_page(f"#explore?{models}&measure=danger", EQUAL)
    visitor.resize(width)
    lines = visitor.page.locator(".lines")
    expect(lines.locator("svg")).to_be_visible()
    lines.scroll_into_view_if_needed()

    uncovered = lines.evaluate(READ_UNCOVERED)

    assert len(uncovered) == count * 12 + 1  # with the ring of the shown point
    assert min(uncovered) > 0.1

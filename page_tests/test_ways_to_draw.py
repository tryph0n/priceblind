"""The tab Explore: the other ways to split the chart into lines and to spread it, by shop and by kind of question."""

import re

import pytest
from playwright.sync_api import expect

from page_tests.visitor import READ_TEXTS, Visitor, find_covered, find_outside
from results_page.invented.rows import a_round, an_answer, final, make_file

SMALL, LARGE = "INVENTED/small", "INVENTED/large"
KINDS = ["price", "need", "budget", "safety", "comparison"]
QUESTIONS = {"tool": 24, "flower": 20, "book": 19, "toy": 5}
SMALL_TICKED = "#explore?models=INVENTED%2Fsmall"
SPLIT = "One line for each model, shop or kind of question"
TOOLS, FLOWERS = "INVENTED tool shop", "INVENTED flower shop"
READ_MARK = "sign => sign.innerHTML"
TICKED = f"{SMALL_TICKED}&models=INVENTED%2Flarge"


def ask(day, model, shop, wrong):
    """The run of one model in one shop, where one answer of `wrong` is not right."""
    answers = [
        an_answer(f"{shop}{index}", question_kind=KINDS[index % 5], **final(2 if index % wrong else 0))
        for index in range(QUESTIONS[shop])
    ]
    run_id = f"{day} {model} {shop}"
    return a_round(day, *answers, run_id=run_id, series=run_id, model_id=model, shop_id=f"INVENTED_{shop}_shop")


SHOPS = make_file(
    *(
        ask(day, model, shop, wrong + day)
        for day in (0, 1)
        for model, wrong in ((SMALL, 2), (LARGE, 5))
        for shop in QUESTIONS
    )
)


@pytest.fixture
def open_page(serve, visit):
    """Opens the page of a data file, at an address."""

    def open_at(address, data=SHOPS):
        visitor = visit(serve(data))
        visitor.open(address)
        return visitor

    return open_at


def find_box(page):
    return page.get_by_role("region", name="The point in words")


@pytest.mark.webkit
@pytest.mark.parametrize("width", [1280, 375])
def test_too_many_lines_lead_to_their_filter_and_four_of_them_give_the_chart(open_page, width):
    visitor = open_page(f"{SMALL_TICKED}&split_by=kind")
    page = visitor.page
    visitor.resize(width)
    expect(page.get_by_text("5 kinds of question. Choose 4 at most")).to_be_visible()

    page.get_by_role("button", name="Choose 4 at most").click()
    expect(visitor.find_option("Need")).to_be_focused()
    for kind in ("Need", "Comparison", "Budget"):
        visitor.pick(kind)
    visitor.pick("Price")
    expect(page.get_by_role("img", name="Right answers over the rounds, one line for each kind")).to_be_visible()
    visitor.pick("Safety")
    expect(page.get_by_text("5 kinds of question. Choose 4 at most")).to_be_visible()


def test_two_models_split_by_shop_ask_for_one_and_the_chart_comes_with_it(open_page):
    visitor = open_page(f"{TICKED}&split_by=shop")
    said = visitor.page.get_by_text("Choose one model: two models cannot be added in one line.")
    expect(said).to_be_visible()

    visitor.pick(SMALL)
    expect(
        visitor.page.get_by_role("img", name="Right answers over the rounds, one line for each shop")
    ).to_be_visible()
    expect(said).to_have_count(0)


def test_each_shop_has_a_line_and_its_mark_beside_its_name_also_in_a_new_browser(open_page, browser):
    visitor = open_page(SMALL_TICKED)
    page = visitor.page
    split = page.get_by_role("combobox", name=SPLIT)
    split.select_option("shop")
    visitor.pick(TOOLS)
    visitor.pick(FLOWERS)
    chart = page.get_by_role("img", name="Right answers over the rounds, one line for each shop. ")
    said = f"{FLOWERS}: 65% in round 2; {TOOLS}: 67% in round 2. Shown: {TOOLS}, round 2."
    expect(chart.and_(page.get_by_role("img", name=said))).to_be_visible()
    signs = [visitor.find_row(name).locator(".sign") for name in (SMALL, FLOWERS, TOOLS)]
    marks = [sign.evaluate(READ_MARK) for sign in signs]
    assert (marks[0], len(set(marks))) == ("", 3)
    assert find_box(page).locator(".line svg").evaluate("mark => mark.outerHTML") == marks[2]

    with browser.new_context() as context:
        other = Visitor(context.new_page(), visitor.base)
        other.open(visitor.read_address())
        expect(other.page.get_by_role("img", name=said)).to_be_visible()
        signs = [other.find_row(name).locator(".sign") for name in (SMALL, FLOWERS, TOOLS)]
        assert [sign.evaluate(READ_MARK) for sign in signs] == marks


def test_the_point_of_a_shop_opens_its_questions_and_back_gives_the_whole_view_again(open_page):
    visitor = open_page(f"{SMALL_TICKED}&split_by=shop")
    page = visitor.page
    box = find_box(page)
    box.get_by_role("combobox", name="Line").select_option(FLOWERS)
    box.get_by_role("button", name="Before round 2").click()
    expect(box).to_contain_text("10 right of 20.")
    page.evaluate("document.activeElement.blur()")
    chart = visitor.read_view()

    box.get_by_role("link", name="See these 20 answers").click()

    expect(visitor.find_answers()).to_have_count(20)
    visitor.expect_total("20 questions")
    expect(visitor.find_option(FLOWERS)).to_be_checked()
    expect(visitor.find_option(TOOLS)).not_to_be_checked()
    visitor.go_back()
    expect(box).to_contain_text("10 right of 20.")
    visitor.expect_total("68 questions")
    assert visitor.read_view() == chart


def test_a_shop_is_compared_with_the_round_before_that_asked_it_and_stays_as_a_filter(open_page):
    asked = [(0, "tool"), (0, "toy"), (1, "tool"), (2, "tool"), (2, "toy")]
    data = make_file(*(ask(day, SMALL, shop, 2) for day, shop in asked))
    visitor = open_page(
        f"{SMALL_TICKED}&split_by=shop&point_line=INVENTED_toy_shop&point_at={data['rounds'][2]['key']}", data
    )

    visitor.page.get_by_role("link", name="Compare with round 1").click()

    visitor.expect_total("5 questions")
    expect(visitor.find_option("INVENTED toy shop")).to_be_checked()
    expect(visitor.page.locator(".seen")).to_contain_text("of 5 questions.")


def test_a_point_along_the_shops_opens_its_questions_and_back_gives_the_whole_view_again(open_page):
    visitor = open_page(TICKED)
    page = visitor.page
    box = find_box(page)
    ways = page.get_by_role("combobox", name="Over the rounds, by kind of question or by shop")
    ways.focus()
    page.keyboard.press("End")
    drawn = page.get_by_role("img", name="Right answers by shop, one point for each model. ")
    expect(drawn).to_be_visible()
    taken = page.get_by_role("combobox", name=SPLIT).get_by_role("option", name="shop (already in the title)")
    expect(taken).to_be_disabled()
    box.get_by_role("combobox", name="Line").select_option(SMALL)
    box.get_by_role("button", name=f"After {FLOWERS}").focus()
    page.keyboard.press("Enter")
    expect(box).to_contain_text("16 right of 24.")
    page.evaluate("document.activeElement.blur()")
    chart = visitor.read_view()

    box.get_by_role("link", name="See these 24 answers").click()

    visitor.expect_total("24 questions")
    expect(visitor.find_option(TOOLS)).to_be_checked()
    expect(visitor.find_option(FLOWERS)).not_to_be_checked()
    visitor.go_back()
    expect(drawn.and_(page.get_by_role("img", name=f"Shown: {SMALL}, {TOOLS}."))).to_be_visible()
    assert visitor.read_view() == chart


def test_a_screen_of_the_shops_that_does_not_load_gives_a_sentence_and_the_rest_stays(page, serve):
    page.route("**/screens/shops.js", lambda route: route.abort())
    visitor = Visitor(page, serve(SHOPS))

    visitor.open(f"{TICKED}&along=shop")

    expect(page.get_by_role("alert")).to_have_text("The chart could not be drawn. Reload the page to try again.")
    expect(find_box(page)).to_contain_text("right of")


@pytest.mark.webkit
@pytest.mark.parametrize("width", [320, 375, 768, 1280])
def test_the_chart_of_the_shops_fits_and_no_name_covers_another(open_page, width):
    visitor = open_page(f"{TICKED}&along=shop")
    visitor.resize(width)
    chart = visitor.page.locator(".shops .plot")
    expect(chart.locator("svg")).to_have_attribute("width", str(chart.evaluate("place => place.clientWidth")))
    texts = chart.evaluate(READ_TEXTS)

    assert find_covered(texts) == []
    assert find_outside(texts, chart.bounding_box()) == []
    assert visitor.sideways_scroll() <= 0


def test_the_last_two_pairs_of_the_lists_give_a_chart_or_say_why_there_is_none(open_page):
    visitor = open_page(f"{SMALL_TICKED}&along=kind&split_by=shop")
    page = visitor.page
    kinds = page.get_by_role("table", name="Right answers by kind of question, one column for each shop")
    expect(kinds.get_by_role("columnheader")).to_have_count(5)
    expect(kinds.get_by_role("columnheader", name=TOOLS)).to_be_visible()

    visitor.open(f"{SMALL_TICKED}&along=shop&split_by=kind&filter.kind=price&filter.kind=need")

    expect(page.get_by_text(re.compile("^No point in .*fewer than 20 graded questions"))).to_be_visible()
    expect(page.get_by_role("img", name="Right answers")).to_have_count(0)

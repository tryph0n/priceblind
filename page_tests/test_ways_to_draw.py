"""The tab Explore: the other ways to split the chart into lines and to spread it, by shop and by kind of question."""

import pytest
from playwright.sync_api import expect

from results_page.invented.rows import a_round, an_answer, final, make_file

SMALL, LARGE = "INVENTED/small", "INVENTED/large"
KINDS = ["price", "need", "budget", "safety", "comparison"]
QUESTIONS = {"tool": 24, "flower": 20, "book": 19, "toy": 5}
SMALL_TICKED = "#explore?models=INVENTED%2Fsmall"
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

"""The page on data that hold a repeat: round 3 asks round 1 again, and another program is between the two."""

import pytest
from playwright.sync_api import expect

from results_page import make_site

AGAIN = make_site.invented_repeat_data()["rounds"][2]["key"]


@pytest.fixture(scope="module")
def repeat_site(serve):
    """The address of the site with the invented repeat."""
    return serve(make_site.invented_repeat_data())


@pytest.mark.parametrize("tab", ["Explore", "Answers", "Data"])
def test_each_tab_opens_on_data_that_hold_a_repeat(visit, repeat_site, tab):
    """`visit` fails the test at its end on any error of the console or of the page."""
    visitor = visit(repeat_site)
    visitor.open("#explore?models=INVENTED%2Fsmall")
    visitor.go_to_tab(tab)
    assert visitor.read_tab() == tab


def test_the_point_of_a_repeat_opens_its_comparison_with_the_round_that_it_asks_again(visit, repeat_site):
    visitor = visit(repeat_site)
    visitor.open(f"#explore?models=INVENTED%2Fsmall&point_line=INVENTED%2Fsmall&point_at={AGAIN}")

    visitor.page.get_by_role("link", name="Compare with round 1").click()

    table = visitor.page.get_by_role("table", name="The questions of the two sides")
    expect(table.get_by_role("columnheader")).to_contain_text(["INVENTED/small, round 1", "INVENTED/small, round 3"])


def test_a_repeat_is_told_from_its_round_in_the_list_of_rounds_and_in_an_open_answer(visit, repeat_site):
    named = "3, 25 Jan 2027, a repeat of round 1"
    visitor = visit(repeat_site)
    visitor.open("#answers?model=INVENTED%2Fsmall")

    visitor.page.get_by_role("radio", name=f"Round {named}").check()
    visitor.find_answers().first.get_by_role("cell").nth(1).click()

    expect(visitor.page.locator("#open-answer").get_by_role("definition").first).to_have_text(named)

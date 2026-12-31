"""The page on data that hold a repeat: round 3 asks round 1 again, and another program is between the two."""

from urllib.parse import quote

import pytest
from playwright.sync_api import expect

from results_page import make_site
from results_page.invented.rows import a_round, an_answer, make_file

SMALL, LARGE = "INVENTED/small", "INVENTED/large"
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
    expect(visitor.page.locator(".result")).to_contain_text("Not the same: who graded.")


def test_a_repeat_is_told_from_its_round_in_the_list_of_rounds_and_in_an_open_answer(visit, repeat_site):
    named = "3, 25 Jan 2027, a repeat of round 1"
    visitor = visit(repeat_site)
    visitor.open("#answers?model=INVENTED%2Fsmall")

    visitor.page.get_by_role("radio", name=f"Round {named}").check()
    visitor.find_answers().first.get_by_role("cell").nth(1).click()

    expect(visitor.page.locator("#open-answer").get_by_role("definition").first).to_have_text(named)


@pytest.mark.parametrize(
    "address", [pytest.param("#answers?model=", id="Answers"), pytest.param("#explore?models=", id="Explore")]
)
def test_the_list_of_rounds_names_the_round_that_the_repeat_of_the_chosen_model_asks_again(visit, serve, address):
    """Round 2 asked the large model alone, with other options, and round 3 repeats both models."""
    options = {"model_id": LARGE, "model_options": "{}", "program_sha256": "1" * 64}
    data = make_file(
        a_round(1, an_answer(), run_id="small", model_id=SMALL),
        a_round(1, an_answer(), run_id="large", model_id=LARGE),
        a_round(2, an_answer(), run_id="other options", **options),
        a_round(3, an_answer(), run_id="small again", model_id=SMALL, program_sha256="1" * 64, repeat=1),
        a_round(3, an_answer(), run_id="large again", **options, repeat=1),
    )
    visitor = visit(serve(data))
    for model, repeated in ((SMALL, "round 1"), (LARGE, "round 2")):
        visitor.open(f"{address}{quote(model, safe='')}")
        rounds = visitor.page.get_by_role("group", name="Round")
        expect(rounds.get_by_label(f"Round 3, 8 Jan 2027, a repeat of {repeated}")).to_be_visible()
        expect(rounds.get_by_text(f"Round 3 is a repeat of {repeated}.", exact=True)).to_be_visible()


def test_the_changes_of_a_repeat_in_numbers_cut_no_word_of_the_name_of_the_model(visit, repeat_site):
    visitor = visit(repeat_site)
    visitor.open("#explore?models=INVENTED%2Fsmall&numbers=yes")
    expect(visitor.page.get_by_role("cell", name="since round 2: program, graders")).to_be_visible()
    lines_of_each_part = visitor.page.locator(".numbers th .of-line").evaluate_all(
        """names => names.flatMap(name => [...name.childNodes]).filter(node => node.nodeType === Node.TEXT_NODE)
        .map(part => {
            const range = document.createRange();
            range.selectNode(part);
            return range.getClientRects().length;
        })"""
    )
    assert set(lines_of_each_part) == {1}  # of "INVENTED/" and of "small"

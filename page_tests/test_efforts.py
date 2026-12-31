"""The page on data that hold three efforts of one model, and an old round whose run set none."""

import re

import pytest
from playwright.sync_api import expect

from results_page import make_site
from results_page.invented.rows import a_round, an_answer, make_file


@pytest.fixture
def visitor(serve, visit):
    """A visitor of Explore, with the model ticked."""
    visitor = visit(serve(make_site.invented_effort_data()))
    visitor.open("#explore")
    visitor.pick("INVENTED/thinker")
    return visitor


def test_the_effort_filter_keeps_its_rounds_and_its_address_and_gives_back_the_view_of_before(visitor):
    page = visitor.page
    said = page.get_by_role("region", name="The point in words")
    expect(said).to_contain_text("Since round 3, effort: high, then extra high. Nothing else changed on our side.")
    before = visitor.read_view()

    visitor.pick("Medium")
    visitor.pick("Extra high")
    visitor.find_option("Extra high").blur()
    expect(said).to_contain_text("Since round 2, effort: medium, then extra high.")
    chosen = visitor.read_view()
    assert "filter.effort=medium&filter.effort=xhigh" in visitor.read_address()
    page.reload()
    expect(said).to_contain_text("Since round 2, effort: medium, then extra high.")
    assert visitor.read_view() == chosen

    visitor.pick("Extra high")
    visitor.pick("Medium")
    visitor.find_option("Medium").blur()
    expect(said).to_contain_text("Since round 3, effort: high, then extra high.")
    assert visitor.read_view() == before


def test_a_round_read_alone_in_answers_says_its_effort(visitor):
    visitor.page.get_by_role("link", name="See these").click()
    expect(visitor.page.locator(".basis").first).to_contain_text("Effort of the model: extra high.")


def test_the_costs_follow_the_efforts_that_are_ticked_and_come_back(visitor):
    table = visitor.page.get_by_role("table", name="What each effort costs, side by side")
    expect(table.get_by_role("rowheader")).to_have_count(4)
    before = table.inner_text()

    for effort in ("Medium", "High", "Extra high"):
        visitor.pick(effort)
    expect(table.get_by_role("rowheader")).to_have_text([re.compile(name) for name in ("Medium", "High", "Extra high")])
    assert visitor.page.get_by_role("region", name="What each effort costs").get_by_text("33 questions").is_visible()

    for effort in ("Medium", "High", "Extra high"):
        visitor.pick(effort)
    expect(table.get_by_role("rowheader")).to_have_count(4)
    assert table.inner_text() == before


def test_the_only_effort_of_the_rounds_is_a_sentence_and_an_address_that_chose_it_can_be_undone(serve, visit):
    visitor = visit(serve(make_file(a_round(1, an_answer()), a_round(2, an_answer()))))
    visitor.open("#explore")
    visitor.pick("INVENTED/small")
    effort = visitor.page.get_by_role("group", name="Effort of the model")
    expect(effort).to_contain_text("Not set by the run.")
    expect(effort.get_by_role("checkbox")).to_have_count(0)
    before = visitor.read_view()

    visitor.open(f"{before[0]}&filter.effort=not_set")
    box = effort.get_by_role("checkbox", name="Not set by the run")
    expect(box).to_be_checked()
    box.uncheck()
    box.blur()
    expect(effort.get_by_role("checkbox")).to_have_count(0)
    assert visitor.read_view() == before


def test_a_view_of_one_round_leads_to_the_round_that_asked_the_model_and_the_last_step_undoes_it(serve, visit):
    """The first round alone asked the large model, so the last one, which the view shows, has no figure for it."""
    small, large = "INVENTED/small", "INVENTED/large"
    asked = [(1, small), (1, large), (2, small)]
    rounds = [a_round(day, an_answer(), run_id=f"{day}{model}", model_id=model) for day, model in asked]
    visitor = visit(serve(make_file(*rounds)))
    visitor.open("#explore?along=shop")
    visitor.pick(small)
    visitor.pick(large)
    link = visitor.page.get_by_role("link", name="Show round 1, which did")
    expect(link).to_be_visible()
    before = visitor.read_view()
    link.click()
    expect(link).to_have_count(0)
    expect(visitor.page.get_by_text("Round 1.", exact=True)).to_be_visible()
    visitor.page.go_back()
    expect(link).to_be_visible()
    assert visitor.read_view() == before

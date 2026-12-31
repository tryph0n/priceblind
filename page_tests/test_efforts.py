"""The page on data that hold three efforts of one model, and an old round whose run set none."""

import pytest
from playwright.sync_api import expect

from results_page import make_site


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

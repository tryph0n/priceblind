"""The page opens with no error on data that hold a repeat: each tab, and the view of a model that has one."""

import pytest

from results_page import make_site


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

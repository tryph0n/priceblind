"""Journey 11, first half: a data file that the page cannot use gives its sentence, never an empty page."""

from playwright.sync_api import expect

from results_page import check_site, make_site
from results_page.fields import FORMAT


def test_a_data_file_of_another_format_gives_its_sentence(serve, visit):
    visitor = visit(serve(make_site.invented_data() | {"format": FORMAT + 1}))

    visitor.open()

    assert visitor.read_problem() == "This page and its data do not go together. Reload the page."


def test_a_data_file_that_is_cut_gives_the_dataset_in_a_new_tab(site, visit, page):
    address = f"**/{check_site.DATA}"
    page.route(address, lambda route: route.fulfill(body=route.fetch().text()[:-8]))
    visitor = visit(site)

    visitor.open()

    assert visitor.read_problem() == "The rounds came in a form that this page cannot read."
    # Its site refuses to open inside the page of a Space, so a link in place would show nothing.
    link = page.get_by_role("link", name="The same rounds are in the dataset (new tab)")
    expect(link).to_have_attribute("target", "_blank")

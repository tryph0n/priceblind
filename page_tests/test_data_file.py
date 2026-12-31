"""The data file: the page asks for it at once, and one that it cannot use gives its sentence, never an empty page."""

import pytest
from playwright.sync_api import expect

from results_page import check_site, make_site
from results_page.fields import FORMAT


@pytest.mark.webkit
def test_the_data_file_is_asked_for_before_the_code_that_reads_it_and_only_once(page, site):
    asked, held = [], []
    page.on("request", lambda request: asked.append(request.url))
    page.route("**/data/load.js", held.append)
    with page.expect_request(f"**/{check_site.DATA}"):
        page.goto(site, wait_until="commit")

    held[0].continue_()

    expect(page.get_by_role("heading", level=1)).to_be_visible()
    assert asked.count(f"{site}{check_site.DATA}") == 1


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

"""When the page asks for the chart library: long to load, so only the tab that draws a chart asks, and nobody waits."""

from playwright.sync_api import expect
from visitor import Visitor

FIRST_FILE = "**/vendor/vega.min.js"


def test_only_explore_asks_for_the_library(page, site, visit):
    asked = []
    page.on("request", lambda request: asked.append(request.url))
    visitor = visit(site)

    visitor.open("#answers")
    visitor.go_to_tab("Data")
    page.wait_for_load_state("networkidle")
    assert [address for address in asked if "/vendor/" in address or "/charts/" in address] == []

    with page.expect_request(FIRST_FILE):
        visitor.go_to_tab("Explore")


def test_explore_can_be_used_before_the_library_is_there(page, site):
    held = []
    page.route("**/vendor/**", held.append)
    visitor = Visitor(page, site)

    with page.expect_request(FIRST_FILE):
        page.goto(site, wait_until="domcontentloaded")  # the library can hold back the end of the loading

    expect(page.get_by_role("heading", level=1, name="Explore")).to_be_visible()
    visitor.go_to_tab("Answers")
    visitor.go_to_tab("Explore")
    assert held != []
    assert visitor.faults == []


def test_a_library_that_did_not_load_is_asked_for_again(page, site):
    page.route("**/vendor/**", lambda route: route.abort())
    visitor = Visitor(page, site)
    with page.expect_event("requestfailed", lambda request: request.url.endswith("vega.min.js")):
        visitor.open()
    visitor.go_to_tab("Data")
    page.unroute("**/vendor/**")

    with page.expect_request(FIRST_FILE):
        visitor.go_to_tab("Explore")

    expect(page.get_by_role("alert")).to_have_count(0)

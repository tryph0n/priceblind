"""What each tab shows comes when the tab opens: early for a link, never over a newer choice, and with a way out."""

import json
from urllib.parse import quote

import pytest
from playwright.sync_api import expect

from page_tests.visitor import Visitor
from results_page import check_site
from results_page.data import unpack

EXPLORE, ANSWERS = "#explore?models=INVENTED%2Fsmall", "#answers?model=INVENTED%2Fsmall"
READ_BOXES = """main => [...main.querySelectorAll("*:not(svg *)")].map(node => {
    const { x, y, width, height } = node.getBoundingClientRect();
    return [node.localName, node.className, x, y, width, height].join(" ");
})"""


@pytest.mark.parametrize(
    ("address", "file"), [(EXPLORE, "explore.js"), (ANSWERS, "answers.js"), ("#data", "dataset.js")]
)
def test_a_link_to_a_view_loads_its_tab_beside_the_data_and_only_this_one(page, site, address, file):
    asked = []
    page.on("request", lambda request: asked.append(request.url.split("/")[-1]))
    page.route(f"**/{check_site.DATA}", lambda route: route.abort())  # the tab does not wait for it
    page.goto(site + address, wait_until="networkidle")
    assert {"explore.js", "answers.js", "dataset.js"} & set(asked) == {file}


def test_a_tab_that_comes_late_shows_the_newest_choice_and_never_covers_another_tab(page, site):
    held = []
    page.route("**/screens/explore.js", held.append)
    visitor = Visitor(page, site)
    visitor.open()
    result = page.locator(".result")
    visitor.pick("INVENTED/small")
    expect(result).to_have_text("Loading this part of the page")
    visitor.pick("INVENTED/large")
    visitor.pick("INVENTED/small")
    expect(result).to_have_text("Loading this part of the page")
    visitor.expect_heard("INVENTED/small removed. 1 model, 10 rounds.")
    chosen = visitor.read_address()

    visitor.go_to_tab("Data")
    held[0].continue_()
    page.wait_for_load_state("networkidle")
    expect(page.get_by_role("heading", level=1)).to_have_text("Data")
    expect(page.get_by_role("combobox", name="Measure")).to_have_count(0)

    visitor.go_back()
    expect(page).to_have_title("INVENTED/large, Right answers over the rounds, Explore - priceblind tests")
    assert visitor.read_address() == chosen


def test_the_tables_that_come_late_move_nothing_and_keep_the_focus_and_the_newest_choice(page, visit, site):
    held = []
    page.route("**/screens/tables.js", held.append)
    visitor = visit(site)
    page.goto(site + EXPLORE)
    shown = page.locator(".result")
    waiting = shown.get_by_text("Loading this part of the page")
    expect(waiting).to_be_visible()
    visitor.pick("INVENTED/large")
    expect(page.get_by_role("img", name="Shown: INVENTED/large")).to_be_visible()
    waiting.scroll_into_view_if_needed()
    numbers = page.get_by_role("link", name="Numbers", exact=True)
    numbers.evaluate("link => link.focus({ preventScroll: true })")
    *before, last = shown.evaluate(READ_BOXES)
    assert last.startswith("p loading")

    held[0].continue_()

    expect(page.get_by_role("region", name="What each round cost")).to_contain_text("INVENTED/large")
    expect(page.get_by_role("region", name="Every measure")).to_contain_text("INVENTED/large")
    assert shown.evaluate(READ_BOXES)[: len(before)] == before
    expect(numbers).to_be_focused()


def test_the_tables_that_come_after_the_visitor_left_explore_change_nothing(page, visit, site):
    held = []
    page.route("**/screens/tables.js", held.append)
    visitor = visit(site)
    page.goto(site + EXPLORE)
    expect(page.get_by_text("Loading this part of the page")).to_be_visible()
    visitor.go_to_tab("Data")

    with page.expect_response("**/screens/tables.js"):
        held[0].continue_()
    page.wait_for_load_state("networkidle")

    expect(page.get_by_role("heading", level=1)).to_have_text("Data")
    expect(page.get_by_role("region", name="Every measure")).to_have_count(0)
    visitor.go_back()
    expect(page.get_by_role("region", name="Every measure")).to_be_visible()


@pytest.mark.parametrize("file", ["explore.js", "explore.css", "tables.js", "costs.css"])
def test_a_tab_that_does_not_load_says_so_and_try_again_gives_the_same_view(page, site, file):
    page.route(f"**/{file}", lambda route: route.abort())
    visitor = Visitor(page, site)
    visitor.open(EXPLORE)
    problem = page.locator(".result").get_by_role("alert")
    expect(problem).to_contain_text("This part of the page could not be loaded.")
    visitor.go_to_tab("Answers")
    expect(page.get_by_role("alert")).to_have_count(0)
    visitor.go_back()
    expect(problem).to_be_visible()
    page.unroute(f"**/{file}")

    problem.get_by_role("button", name="Try again").click()

    expect(page.get_by_role("combobox", name="Measure")).to_be_visible()
    expect(page.get_by_role("alert")).to_have_count(0)
    expect(page.get_by_role("region", name="The point in words")).to_contain_text("INVENTED/small")
    expect(page.get_by_role("region", name="Every measure")).to_be_visible()


def test_a_tab_looks_the_same_alone_and_after_each_other_tab(page, visit, site):
    visitor = visit(site)
    key = quote(json.loads(unpack(page.request.get(f"{site}{check_site.DATA}").body()))["rounds"][-1]["key"], safe="")
    answer = f"{ANSWERS}&round={key}&answer_shop=INVENTED_tool_shop&answer=Q2"
    main = page.locator("main")
    views = {
        EXPLORE: ".point",
        answer: ".other-rounds",
        "#data": "table",
    }

    def read_boxes(address):
        expect(main.locator(views[address]).first).to_be_visible()
        expect(main.locator(".loading")).to_have_count(0)
        page.evaluate("document.fonts.ready.then(() => scrollTo(0, 0))")
        return main.evaluate(READ_BOXES)

    alone = {}
    for address in views:
        page.goto("about:blank")
        visitor.open(address)
        alone[address] = read_boxes(address)
    for walk in (list(views), list(views)[::-1]):
        page.goto("about:blank")
        visitor.open(walk[0])
        for address in [*walk[1:], walk[0]]:
            page.evaluate("address => { location.hash = address; }", address)
            assert read_boxes(address) == alone[address], address

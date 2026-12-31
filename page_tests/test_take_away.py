"""Journey 9: what a reader takes away from a view. The rows of each view are in tests/test_page_rows.py,
and the query that gives them in tests/test_page_queries.py."""

import csv
import xml.etree.ElementTree as ElementTree
from urllib.parse import parse_qs, urlsplit

import pytest
from playwright.sync_api import expect

from page_tests.test_comparison import link
from page_tests.visitor import Visitor
from results_page.invented.rows import a_round, an_answer, final, make_file
from results_page.invented.story import LARGE, SMALL

COMMIT = "0123456789" * 4
RIGHT, WRONG = final(2), final(0)
WORDS = '=1+1, "une clé"\nou un étau ?'
KINDS = {"price": 14, "need": 7}


def ask(day, wrong, **changes):
    """The answers to the same questions, of which the first ones are wrong. One of them is hard to write in a file."""
    names = [(f"{kind}{number}", kind) for kind, count in KINDS.items() for number in range(count)]
    answers = [
        an_answer(name, question_kind=kind, question=WORDS if name == "price1" else name, **grade)
        for index, (name, kind) in enumerate(names)
        for grade in [WRONG if index < wrong else RIGHT]
    ]
    return a_round(day, *answers, **changes)


DATA = make_file(ask(1, 1), ask(2, 2), ask(2, 4, run_id="with-large", model_id=LARGE)) | {"dataset_commit": COMMIT}
CHART = "#explore?models=INVENTED%2Fsmall&models=INVENTED%2Flarge"
LIST = "#answers?model=INVENTED%2Fsmall&round=run2&filter.result=wrong"
COMPARISON = link(DATA, (SMALL, 2), (SMALL, 1))

READ_SHAPES = """place => [...place.querySelectorAll("svg :is(path, line, rect)")]
    .filter(shape => shape.parentElement !== place) // the ground of a picture
    .map(shape => shape.getBoundingClientRect())
    .filter(({ width, height }) => width + height > 0)
    .map(({ left, top, width, height }, _, [first]) =>
        [left - first.left, top - first.top, width, height].map(Math.round))"""


@pytest.fixture
def open_view(serve, visit):
    """Opens a view of the file, and waits until its last part is there."""

    def open_at(address, width=1280):
        visitor = visit(serve(DATA))
        visitor.resize(width)
        visitor.open(address)
        expect(visitor.page.get_by_role("region", name="Keep or share this view")).to_be_visible()
        return visitor

    return open_at


def save(page, name, folder):
    """The file that a button gives."""
    with page.expect_download() as found:
        page.get_by_role("button", name=name).click()
    file = folder / found.value.suggested_filename
    found.value.save_as(file)
    return file


def open_code(page, language):
    """The code that is closed until a reader asks for it."""
    page.get_by_text(f"Same query in {language}").click()
    code = page.get_by_role("region", name=f"Same query in {language}")
    expect(code).to_be_visible()
    return code


@pytest.mark.webkit
@pytest.mark.parametrize(
    ("address", "columns", "rows", "has_warning"),
    [
        pytest.param(
            f"{CHART}&numbers=yes",
            ["round", "model_id", "seen", "questions"],
            [["1", SMALL, "20", "21"], ["2", SMALL, "19", "21"], ["2", LARGE, "17", "21"]],
            False,
            id="a chart",
        ),
        pytest.param(
            LIST,
            ["question", "result"],
            [["price0", "wrong"], [WORDS, "wrong"]],
            True,
            id="a list with a filter",
        ),
        pytest.param(
            f"{COMPARISON}&filter.kind=price&filter.result=wrong",
            ["group", "question"],
            [["worse", WORDS], ["same", "price0"]],
            True,
            id="a comparison with filters",
        ),
    ],
)
def test_the_downloaded_rows_are_those_of_the_view_with_a_warning_when_they_hold_free_text(
    open_view, tmp_path, address, columns, rows, has_warning
):
    visitor = open_view(address)
    expect(visitor.page.get_by_text("as a formula")).to_have_count(int(has_warning))

    file = save(visitor.page, "Rows (CSV)", tmp_path)

    # The view, without the sign that a name of a file cannot have. WebKit can write "_" for a space.
    assert file.name.replace("_", " ").startswith("INVENTED-small, ")
    with file.open(encoding="utf-8-sig", newline="") as opened:
        assert [[row[name] for name in columns] for row in csv.DictReader(opened)] == rows


def test_a_copied_link_gives_the_same_view_in_a_new_browser(open_view, browser, context):
    context.grant_permissions(["clipboard-read", "clipboard-write"])
    visitor = open_view(LIST)
    view = visitor.read_view()

    visitor.page.get_by_role("button", name="Copy the link to this view").click()

    expect(visitor.page.get_by_text("The link is copied.")).to_be_visible()
    copied = visitor.page.evaluate("navigator.clipboard.readText()")
    with browser.new_context(viewport={"width": 1280, "height": 800}) as another:
        other = Visitor(another.new_page(), copied.split("#")[0])
        other.open(f"#{copied.split('#')[1]}")
        expect(other.page.get_by_role("region", name="Keep or share this view")).to_be_visible()
        assert other.read_view() == view


@pytest.mark.webkit
@pytest.mark.parametrize(
    ("way", "place", "days"),
    [
        ("round", ".lines", "6 Jan 2027 to 7 Jan 2027"),
        ("shop", ".shops", "7 Jan 2027"),
        ("kind", ".kinds", "7 Jan 2027"),
    ],
)
def test_the_picture_opens_alone_with_the_shapes_the_names_the_colours_and_the_source_of_the_chart(
    open_view, context, tmp_path, way, place, days
):
    visitor = open_view(f"{CHART}&along={way}")
    chart = visitor.page.locator(".result").locator(place)
    expect(chart.locator("svg").first).to_be_visible()

    file = save(visitor.page, "Chart (SVG)", tmp_path)

    picture = context.new_page()
    picture.goto(file.as_uri())
    drawn = picture.locator(":root").evaluate(READ_SHAPES)
    assert len(drawn) > 0
    assert drawn == chart.evaluate(READ_SHAPES)
    texts = "".join(ElementTree.parse(file).getroot().itertext())
    assert min(texts.count(name) for name in (SMALL, LARGE)) >= 2  # in the title, and beside the marks
    assert f"Asked: {days}. {visitor.base}" in texts
    assert "priceblind tests" not in texts  # the name of the window, which says nothing on a picture
    assert "var(--" not in file.read_text(encoding="utf-8")
    expect(picture.locator("[aria-hidden]")).to_have_count(0)  # on the page, the box of the chart is read in its place


@pytest.mark.parametrize("way", ["round", "shop"])
def test_without_the_chart_the_button_says_that_there_is_no_picture_to_take(page, serve, way):
    page.route("**/vendor/**", lambda route: route.abort())
    visitor = Visitor(page, serve(DATA))
    visitor.open(f"{CHART}&along={way}")
    expect(page.get_by_text("The chart could not be drawn.")).to_be_visible()

    page.get_by_role("button", name="Chart (SVG)").click()

    expect(page.get_by_text("No picture: the chart was not on the page when you asked.")).to_be_visible()


@pytest.mark.webkit
def test_the_query_of_the_view_is_under_it_with_a_link_that_runs_it(open_view):
    page = open_view(LIST).page

    sql, python = (open_code(page, language) for language in ("SQL", "Python"))

    expect(sql).to_contain_text("WHERE round = 2")
    expect(sql).to_contain_text(f"@{COMMIT}/tables/answers.parquet")
    expect(python).to_contain_text(sql.inner_text())
    link = page.get_by_role("link", name="Run it on Hugging Face")
    assert "WHERE round = 2" in parse_qs(urlsplit(link.get_attribute("href")).query)["sql"][0]


def test_a_query_that_is_too_long_for_a_link_says_so_in_its_place(serve, visit):
    visitor = visit(serve(make_file(ask(1, 1, run_id="r" * 8000)) | {"dataset_commit": COMMIT}))
    visitor.open("#answers?model=INVENTED%2Fsmall")
    page = visitor.page

    open_code(page, "SQL")

    expect(page.get_by_text("This query is too long for a link to Hugging Face: copy it.")).to_be_visible()
    expect(page.get_by_role("link", name="Run it on Hugging Face")).to_have_count(0)


@pytest.mark.webkit
@pytest.mark.parametrize("width", [320, 375])
@pytest.mark.parametrize("address", [CHART, LIST, COMPARISON], ids=["chart", "list", "comparison"])
def test_what_is_under_a_view_does_not_make_a_phone_scroll_to_the_side(open_view, address, width):
    visitor = open_view(address, width)
    for language in ("SQL", "Python"):
        open_code(visitor.page, language)
    assert visitor.sideways_scroll() <= 0

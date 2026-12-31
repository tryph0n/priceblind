"""The two forms of chart in a real browser, on the small page with invented figures (results_page/invented/charts.js).

The page draws them itself: a browser lets a script of a test do what the policy of the page refuses to the page.
"""

import pytest
from playwright.sync_api import expect

from page_tests.visitor import ChartsVisitor, find_covered, find_outside
from results_page import charts as forms

pytestmark = pytest.mark.webkit
FORMS = pytest.mark.parametrize("form", ["lines", "shops"])


@pytest.fixture
def charts(visit, site):
    """A visitor of the small page. Any error of the console fails its test, and so any refusal of the policy."""
    return visit(site, ChartsVisitor)


def points_of(points, look):
    """The heights of the points with this look, from the left to the right."""
    return [round(point["y"]) for point in sorted(points, key=lambda point: point["x"]) if point["look"] == look]


BLUE = "var(--line-1)var(--page)"
GREEN = "var(--line-2)var(--page)"
BROWN = "var(--line-3)var(--page)"
HOLLOW = "var(--page)var(--text)"


def test_lines_get_more_models_then_one_more_round_and_the_first_line_stays(charts):
    charts.open_charts(models=1, rounds=7)
    alone = points_of(charts.read_points("lines"), BLUE)

    charts.choose(models=4)
    four = charts.read_points("lines")
    charts.choose(rounds=8)
    longer = charts.read_points("lines")

    assert len(alone) == 7
    assert points_of(four, BLUE) == alone
    assert points_of(longer, BLUE)[:7] == alone
    # The third model starts at round 4.
    assert [len(points_of(four, look)) for look in (BLUE, GREEN, BROWN, HOLLOW)] == [7, 7, 4, 7]
    assert [len(points_of(longer, look)) for look in (BLUE, GREEN, BROWN, HOLLOW)] == [8, 8, 5, 8]


def test_shops_get_more_models_then_one_more_shop_and_the_first_ones_stay(charts):
    charts.open_charts(models=1)
    assert [point["look"] for point in charts.read_points("shops")] == [BLUE] * 3  # the third shop has only a count

    charts.choose(models=4)
    four = charts.read_points("shops")
    charts.choose(shops=5)
    longer = charts.read_points("shops")

    assert [point["look"] for point in four] == [BLUE, GREEN, BROWN, HOLLOW] * 3
    assert [(point["look"], point["y"]) for point in longer[:12]] == [(point["look"], point["y"]) for point in four]
    assert [point["look"] for point in longer[12:]] == [BLUE, GREEN, BROWN, HOLLOW]


def test_a_shop_with_too_few_questions_has_its_words_in_the_weight_of_a_name_and_not_of_a_figure(charts):
    charts.open_charts(models=1)
    weights = {text["said"]: text["weight"] for text in charts.read_texts("shops")}
    assert weights["12 questions"] == weights["invented tea shop"] != weights["90%"]


@pytest.mark.parametrize(
    ("chosen", "look", "colour"),
    [
        pytest.param("shown", HOLLOW, "var(--shown-band)", id="by the page"),
        pytest.param("first", BLUE, "var(--chosen-band)", id="by the visitor"),
    ],
)
def test_the_band_behind_a_shop_is_that_of_the_point_that_the_page_describes(charts, chosen, look, colour):
    charts.open_charts(chosen=chosen)
    band = charts.find_chart("shops").locator(".mark-rect path")
    box = band.bounding_box()
    behind = [one["look"] for one in charts.read_points("shops") if box["y"] < one["y"] < box["y"] + box["height"]]

    assert (behind, band.get_attribute("fill")) == ([look], colour)


@pytest.mark.parametrize("chosen", ["none", "shown", "first"])
def test_the_rounds_and_the_lines_keep_the_order_that_the_page_gives(charts, chosen):
    charts.open_charts(chosen=chosen)

    texts = sorted(charts.read_texts("lines"), key=lambda text: text["left"])
    named = [text["said"] for text in texts if text["said"].startswith("Round")]
    points = sorted(charts.read_points("lines"), key=lambda point: point["x"])
    looks = [point["look"] for point in points if point["look"] in (BLUE, GREEN, BROWN, HOLLOW)]

    assert named == [f"Round {number}" for number in range(1, 9)]
    assert looks[-4:] == [BLUE, GREEN, BROWN, HOLLOW]  # those of the last round are side by side


def test_the_shops_keep_the_order_that_the_page_gives(charts):
    charts.open_charts()

    texts = sorted(charts.read_texts("shops"), key=lambda text: text["top"])
    named = [text["said"] for text in texts if text["said"].startswith("invented")]

    assert named == [
        "invented garden shop",
        "invented shop with a very long name,",
        "invented <i>stationery</i>",
        "invented tea shop",
    ]


@pytest.mark.parametrize("width", [320, 375, 768, 1280])
@pytest.mark.parametrize(("form", "rounds"), [("lines", 8), ("lines", 30), ("shops", 8)])
def test_a_chart_fits_its_place_and_no_text_covers_another(charts, form, rounds, width):
    charts.resize(width)
    charts.open_charts(rounds=rounds, shops=5)
    charts.wait_until_it_fits(form)

    texts = charts.read_texts(form)

    assert find_covered(texts) == []
    assert find_outside(texts, charts.find_chart(form).bounding_box()) == []
    assert charts.sideways_scroll() <= 0


def test_up_to_12_rounds_have_their_words_and_more_rounds_have_marks_with_their_meaning(charts):
    charts.resize(2400)
    charts.open_charts(rounds=12)
    charts.page.locator("main").evaluate("main => { main.style.maxWidth = 'none'; }")
    charts.wait_until_it_fits("lines")
    twelve = [text["said"] for text in charts.read_texts("lines")]

    charts.choose(rounds=13)
    thirteen = [text["said"] for text in charts.read_texts("lines")]

    assert [said for said in twelve if said.startswith("Round")] == [f"Round {number}" for number in range(1, 13)]
    assert "changed since" in twelve
    assert "5 questions" in twelve
    assert [said for said in thirteen if said.startswith("Round")] == ["Round 1", "Round 13"]
    assert "A mark: a change since the model's round before" in thirteen
    assert "5 questions" not in thirteen


def test_the_rounds_keep_their_names_and_days_when_the_words_of_their_changes_do_not_fit(charts):
    charts.resize(860)  # far from the widths where the names begin to fit, and the words: they differ in each browser
    charts.open_charts(models=1, rounds=8)
    charts.wait_until_it_fits("lines")
    texts = charts.read_texts("lines")
    said = [text["said"] for text in texts]

    assert [one for one in said if one.startswith("Round")] == [f"Round {number}" for number in range(1, 9)]
    assert "8 Jan" in said
    assert "A mark: a change since the model's round before" in said
    assert "5 questions" not in said
    assert find_covered(texts) == []


@FORMS
def test_a_chart_follows_the_width_of_the_window(charts, form):
    charts.resize(1280)
    charts.open_charts()

    charts.resize(320)
    charts.wait_until_it_fits(form)
    narrow = charts.read_texts(form)
    charts.resize(768)
    charts.wait_until_it_fits(form)

    assert find_covered(narrow) == []
    assert find_covered(charts.read_texts(form)) == []


@FORMS
def test_the_colours_of_an_open_chart_change_with_the_theme(charts, form):
    charts.page.emulate_media(color_scheme="light")
    charts.open_charts(chosen="first")
    light = charts.read_colours(form)

    charts.page.emulate_media(color_scheme="dark")
    dark = charts.read_colours(form)

    # Text, quiet text, grid, page and three lines, and no black: a browser gives it to a colour that it cannot read.
    assert len(light) >= 7
    assert len(dark) == len(light)
    assert light & dark == set()
    assert "rgb(0, 0, 0)" not in light | dark


@pytest.mark.parametrize(
    ("form", "name"), [("lines", "<b>invented</b> medium"), ("shops", "invented <i>stationery</i>")]
)
def test_a_name_that_holds_html_is_written_as_it_is(charts, form, name):
    charts.open_charts()

    assert name in [text["said"] for text in charts.read_texts(form)]


def test_the_policy_refuses_the_two_charts_without_the_interpreter(page, site):
    without = "export const expressionInterpreter = undefined;"
    page.route("**/vega-interpreter.js", lambda route: route.fulfill(body=without, content_type="text/javascript"))
    visitor = ChartsVisitor(page, site)

    visitor.open("invented/charts.html")

    expect(page.get_by_role("alert")).to_have_count(2)
    assert "unsafe-eval" in " ".join(visitor.faults)


@pytest.mark.parametrize("missing", ["vega.min.js", "vega-interpreter.js", "lines.json"])
def test_a_file_that_does_not_load_gives_a_sentence_in_place_of_the_chart(page, site, missing):
    page.route(f"**/{missing}", lambda route: route.abort())
    visitor = ChartsVisitor(page, site)

    visitor.open("invented/charts.html")

    expect(visitor.find_chart("lines").get_by_role("alert")).to_contain_text("could not be drawn")


def test_a_chart_says_that_it_loads_until_it_is_drawn(page, site):
    held = []
    page.route("**/lines.json", held.append)
    visitor = ChartsVisitor(page, site)
    lines = visitor.find_chart("lines")

    visitor.open("invented/charts.html")
    expect(lines.get_by_text("Loading the chart")).to_be_visible()
    held[0].continue_()

    expect(lines.get_by_role("img", name="Invented shares")).to_be_visible()
    expect(lines.get_by_text("Loading the chart")).to_have_count(0)


def test_a_chart_that_fails_while_it_is_drawn_gives_a_sentence_that_stays(page, site):
    without_days = forms.write_form("lines").replace('"days"', '"other"')
    page.route("**/lines.json", lambda route: route.fulfill(body=without_days, content_type="application/json"))
    visitor = ChartsVisitor(page, site)
    lines = visitor.find_chart("lines")

    visitor.open("invented/charts.html")
    expect(lines.get_by_role("alert")).to_contain_text("could not be drawn")
    page.locator("select[name=models]").select_option("2")
    expect(page.get_by_role("img", name="Invented shares of 2 models in 4 shops")).to_be_visible()

    expect(lines.get_by_role("alert")).to_contain_text("could not be drawn")
    expect(lines.locator("svg")).to_have_count(0)


def test_a_form_that_fails_on_a_later_choice_never_leaves_the_old_chart(page, site):
    late = forms.write_form("lines").replace("length(rounds)", "length(rounds.length > 8 ? rounds[99].x : rounds)")
    page.route("**/lines.json", lambda route: route.fulfill(body=late, content_type="application/json"))
    visitor = ChartsVisitor(page, site)
    visitor.open_charts(rounds=8)

    page.locator("select[name=rounds]").select_option("9")

    expect(visitor.find_chart("lines").get_by_role("alert")).to_contain_text("could not be drawn")
    expect(visitor.find_chart("lines").locator("svg")).to_have_count(0)

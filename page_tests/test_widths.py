"""Journey 10, the part about widths: no tab scrolls to the side from 320 px (WCAG 2.2, 1.4.10)."""

import pytest

from results_page.invented.rows import a_round, an_answer, final, make_file

LONG = ["meta-llama/Llama-3.3-70B-Instruct-Turbo", "mistralai/Mistral-Small-3.2-24B-Instruct-2506"]
# Each name sits in a narrow column from 768 to 1100 px: the longest is the worst case.
LONG_NAMES = make_file(
    *(
        a_round(day, an_answer(**final(2)), model_id=name, run_id=f"{day} {name}", series=name)
        for day in range(2)
        for name in LONG
    )
)
READ_LINES = """node => {
    const style = getComputedStyle(node);
    const line = parseFloat(style.lineHeight) || parseFloat(style.fontSize) * 1.2;
    return Math.round(node.getBoundingClientRect().height / line);
}"""


@pytest.mark.webkit
@pytest.mark.parametrize("tab", ["Explore", "Answers", "Data"])
@pytest.mark.parametrize("width", [320, 375, 768, 1280])
def test_no_tab_scrolls_to_the_side(site, visit, tab, width):
    visitor = visit(site)
    visitor.resize(width)
    visitor.open()

    visitor.go_to_tab(tab)

    assert visitor.sideways_scroll() <= 0


@pytest.mark.parametrize("width", [768, 1024, 1100])
def test_the_sentence_of_the_chosen_point_has_a_third_of_its_box_beside_the_column(site, visit, width):
    visitor = visit(site)
    visitor.resize(width)
    visitor.open("#explore?models=INVENTED%2Fsmall")

    box, sentence = (visitor.page.locator(place).bounding_box() for place in (".point", ".point .said"))

    assert sentence["width"] >= box["width"] / 3


@pytest.mark.parametrize("width", [1024, 1100, 1199])
def test_the_two_actions_of_the_chosen_point_share_a_row_beside_the_column(site, visit, width):
    visitor = visit(site)
    visitor.resize(width)
    visitor.open("#explore?models=INVENTED%2Fsmall")

    see, compare = (visitor.page.locator(f".point .actions a >> nth={number}").bounding_box() for number in (0, 1))

    assert see["y"] == compare["y"]


@pytest.mark.parametrize("width", [768, 900, 1024, 1100, 1183, 1200])
def test_a_long_name_of_a_model_is_on_three_lines_at_most_in_the_column_and_in_the_box_of_the_point(
    serve, visit, width
):
    visitor = visit(serve(LONG_NAMES))
    visitor.resize(width)
    visitor.open("#explore?" + "&".join(f"models={name.replace('/', '%2F')}" for name in LONG))

    names = [*visitor.page.locator(".column .name").all(), visitor.page.locator(".point .pick").first]

    shown = " ".join(name.inner_text() for name in names if name.is_visible())
    assert all(name in shown for name in LONG)  # the names are read, so the count of lines is not that of an empty box
    assert max(name.evaluate(READ_LINES) for name in names) <= 3


@pytest.mark.parametrize("width", [1024, 1100])
def test_the_sentence_under_the_name_of_the_site_is_on_two_lines_at_most(site, visit, width):
    visitor = visit(site)
    visitor.resize(width)
    visitor.open()

    assert visitor.page.locator(".about").evaluate(READ_LINES) <= 2

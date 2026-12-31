"""Journey 10, the part about widths: no tab scrolls to the side from 320 px (WCAG 2.2, 1.4.10)."""

import pytest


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

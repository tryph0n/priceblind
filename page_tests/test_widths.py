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


def test_on_a_tablet_the_sentence_of_the_chosen_point_has_a_third_of_its_box_or_more(site, visit):
    visitor = visit(site)
    visitor.resize(768)
    visitor.open("#explore?models=INVENTED%2Fsmall")

    box, sentence = (visitor.page.locator(place).bounding_box() for place in (".point", ".point .said"))

    assert sentence["width"] >= box["width"] / 3

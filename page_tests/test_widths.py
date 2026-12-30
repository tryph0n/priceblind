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

"""The places of the names at the end of the lines of a chart (site/parts/names.js)."""

import pytest
from page_bridge import call, run_page


@pytest.mark.parametrize(
    ("wanted", "middles"),
    [
        pytest.param([80, 20], [80, 20], id="apart, each is where it wants"),
        pytest.param([50, 50], [40, 60], id="equal, they are round their place in the order given"),
        pytest.param([52, 50, 36], [66, 46, 26], id="one pushed on a third, all three move"),
        pytest.param([99, 2], [90, 10], id="at the two edges, they stay inside"),
    ],
)
def test_names_of_20_pixels_are_near_their_line_and_do_not_touch(wanted, middles):
    blocks = [{"wanted": place, "height": 20} for place in wanted]
    assert run_page([call("parts/names.js", "spreadBlocks", blocks, 100)]) == [middles]

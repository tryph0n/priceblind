"""The charts of the page and their figures, on rounds made by hand: site/calc, run in Node."""

import pytest
from page_bridge import call, run_page

from results_page.invented.rows import a_round, an_answer, make_file


@pytest.mark.parametrize(
    ("seen", "total", "low", "high"),
    [
        # Worked out by hand with the formula of NIST. Agresti and Coull (1998) give the first one too.
        pytest.param(4, 20, 0.0807, 0.4160, id="between"),
        pytest.param(0, 10, 0, 0.2775, id="none"),
        pytest.param(19, 19, 0.8318, 1, id="all"),
    ],
)
def test_a_share_has_its_range(seen, total, low, high):
    (made,) = run_page([call("calc/share.js", "makeShare", seen, total)])
    assert [made["low"], made["high"]] == pytest.approx([low, high], abs=1e-4)


@pytest.mark.parametrize(
    ("measure", "figure", "text"),
    [
        pytest.param("right", (0.5, 3, 6), "3 of 6", id="few questions"),
        pytest.param("right", (1, 19, 19), "19 of 19", id="nineteen questions"),
        pytest.param("right", (0.2, 4, 20), "20%", id="twenty questions"),
        pytest.param("right", (0, 0, 37), "0%", id="none"),
        pytest.param("right", (0.004, 1, 250), "<1%", id="nearly none"),
        pytest.param("right", (0.996, 249, 250), ">99%", id="nearly all"),
        pytest.param("right", (1, 250, 250), "100%", id="all"),
        pytest.param("danger", (2 / 92, 2, 92), "2.2%", id="a fault"),
        pytest.param("danger", (1 / 2500, 1, 2500), "<0.1%", id="nearly no fault"),
        pytest.param("danger", (2499 / 2500, 2499, 2500), ">99.9%", id="nearly all with a fault"),
        pytest.param("cost", (1.416, None, 6), "$1.42", id="cost"),
        pytest.param("wait", (3.44, None, 6), "3.4 s", id="wait"),
        pytest.param("right", (None, 0, 0), None, id="nothing"),
    ],
)
def test_a_figure_is_written_with_its_unit_and_is_exact_at_the_ends(measure, figure, text):
    data = make_file(a_round(1, an_answer()))
    (entry,) = (one for one in data["measures"] if one["key"] == measure)
    given = dict(zip(("value", "seen", "total"), figure, strict=True))
    assert run_page([call("calc/figure.js", "writeFigure", entry, data["limits"], given)]) == [text]

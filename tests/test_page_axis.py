"""The axis of a measure: site/calc/axis.js, run in Node."""

import pytest
from page_bridge import call, run_page

from results_page.invented.rows import a_round, an_answer, make_file

MEASURES = {one["key"]: one for one in make_file(a_round(1, an_answer()))["measures"]}


@pytest.mark.parametrize(
    ("measure", "highest", "texts", "is_cut"),
    [
        pytest.param("right", 0.31, ["0%", "25%", "50%", "75%", "100%"], False, id="a share"),
        pytest.param("other", 0.3, ["0%", "10%", "20%", "30%"], True, id="a small share, up to its end"),
        pytest.param("other", 0.018, ["0.0%", "0.5%", "1.0%", "1.5%", "2.0%"], True, id="a share with steps under 1%"),
        pytest.param("wait", 4.1, ["0 s", "1 s", "2 s", "3 s", "4 s", "5 s"], False, id="an amount"),
        pytest.param("wait", 100, ["0 s", "20 s", "40 s", "60 s", "80 s", "100 s"], False, id="a round amount"),
        pytest.param(
            "cost", 0.011, ["$0.0000", "$0.0025", "$0.0050", "$0.0075", "$0.0100", "$0.0125"], False, id="a tiny amount"
        ),
        pytest.param("cost", 0, ["$0", "$1"], False, id="only free answers"),
    ],
)
def test_the_axis_goes_from_0_to_a_round_number_over_the_highest_value(measure, highest, texts, is_cut):
    (axis,) = run_page([call("calc/axis.js", "makeAxis", MEASURES[measure], highest)])

    assert [step["text"].replace("\N{NO-BREAK SPACE}", " ") for step in axis["steps"]] == texts
    assert axis["isCut"] is is_cut
    assert axis["limits"] == [0, axis["steps"][-1]["value"]]

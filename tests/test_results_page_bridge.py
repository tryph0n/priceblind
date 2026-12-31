"""The bridge to Node says which file or function of the page is missing, and does not answer something else."""

import pytest
from page_bridge import call, run_page


@pytest.mark.parametrize(
    ("asked", "said"),
    [
        pytest.param(
            call("calc/summary.js", "describeNothing"), "calc/summary.js has no export describeNothing", id="function"
        ),
        pytest.param(call("calc/nothing.js", "describeSize"), "cannot load calc/nothing.js", id="file"),
    ],
)
def test_a_missing_function_or_file_is_named_in_the_error(asked, said):
    with pytest.raises(AssertionError, match=said):
        run_page([asked])


@pytest.mark.parametrize(
    ("asked", "said"),
    [
        pytest.param(  # no round: then no first day
            call("calc/summary.js", "summarise", {"runs": [], "rounds": []}),
            'holds undefined at "first"',
            id="undefined",
        ),
        pytest.param(  # more questions than the total: then no range
            call("calc/share.js", "makeShare", 3, 2), 'holds NaN at "low"', id="a number that is not finite"
        ),
    ],
)
def test_a_result_that_json_would_turn_into_null_is_refused(asked, said):
    with pytest.raises(AssertionError, match=said):
        run_page([asked])

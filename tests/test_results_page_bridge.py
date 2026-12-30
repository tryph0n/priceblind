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


def test_a_result_that_json_would_turn_into_null_is_refused():
    no_rounds = {"runs": [], "rounds": []}  # summarise then has no first day: undefined
    with pytest.raises(AssertionError, match='holds undefined at "first"'):
        run_page([call("calc/summary.js", "summarise", no_rounds)])

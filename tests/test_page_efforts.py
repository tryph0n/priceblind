"""The effort of a model, as the page reads it and says it, run in Node."""

import pytest
from page_bridge import call, run_page

from results_page.invented.rows import a_round, an_answer, make_file

HAIKU, SMALL = "anthropic/claude-haiku-5-5", "INVENTED/small"
EFFORTS = make_file(
    a_round(1, an_answer(), run_id="unset", model_id=HAIKU),
    a_round(1, an_answer(), run_id="unknown default", model_id=SMALL),
    a_round(2, an_answer(), run_id="xhigh", model_id=HAIKU, model_options='{"output_config":{"effort":"xhigh"}}'),
)


@pytest.mark.parametrize(
    ("model", "round_", "said"),
    [
        pytest.param(HAIKU, 0, "Not set by the run (medium by default)", id="not set, with a known default"),
        pytest.param(SMALL, 0, "Not set by the run", id="not set, with no known default"),
        pytest.param(HAIKU, 1, "Extra high", id="set"),
    ],
)
def test_an_effort_that_a_run_did_not_set_is_never_said_as_its_choice(model, round_, said):
    [held] = run_page([call("calc/efforts.js", "readEffort", EFFORTS, model, EFFORTS["rounds"][round_]["key"])])
    assert run_page([call("screens/effort.js", "nameEffort", EFFORTS, held)]) == [said]

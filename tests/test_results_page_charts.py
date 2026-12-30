"""The forms of the charts that are committed."""

import os

import pytest

if "CI" not in os.environ:  # in the CI, a missing tool must fail and not hide these tests
    pytest.importorskip("altair", reason="needs: uv sync --group page")

from results_page import charts


@pytest.mark.parametrize("name", charts.FORMS)
def test_a_committed_form_is_the_one_that_charts_py_writes(name):
    committed = (charts.COMMITTED / f"{name}.json").read_text(encoding="utf-8")
    assert committed == charts.write_form(name), "Type: uv run --group page python -m results_page charts"

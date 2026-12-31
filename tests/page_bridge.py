"""Runs functions of the files of the page with Node, through tests/page_bridge.mjs. The cases stay in the tests."""

import json
import os
import subprocess
from pathlib import Path

import pytest

from results_page import check_code

BRIDGE = Path(__file__).with_name("page_bridge.mjs")

# In the CI, a missing or old Node must fail and not hide the tests that need it (`check` sets CI too).
if "CI" not in os.environ and (problem := check_code.node_problem()):
    pytest.skip(problem, allow_module_level=True)


def call(file, function, *args, opened=False):
    """One call: `function` of `file` (a path in results_page/site). With `opened`, the prepared data go first."""
    return {"file": file, "function": function, "args": list(args), "opened": opened}


def a_view(**changes):
    """A view for the files of site/calc: the right answers of each model over the rounds, but for these changes."""
    return {"measure": "right", "along": "round", "split_by": "model", "filters": {}} | changes


def export(file, name):
    """A value that a file exports, as it is, and not the result of a call."""
    return {"file": file, "function": name}


def fetched(status, body):
    """For a function that takes `fetch`: one that answers with this status and this text."""
    return {"$fetch": {"status": status, "body": body}}


REFUSED = {"$fetch": "refused"}


def run_page(calls, data=None):
    """The result of each call, in order. All the calls are one run of Node. data: the data of the page, as JSON."""
    asked = json.dumps({"data": data, "calls": calls})
    done = subprocess.run(
        [check_code.find_node(), str(BRIDGE)], input=asked, capture_output=True, text=True, encoding="utf-8"
    )
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)["results"]

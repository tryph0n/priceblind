"""What the page does with the file data.json that a server gives, or does not give."""

import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest

from results_page import data
from results_page.invented.rows import a_round, an_answer, final

NODE = shutil.which("node")

# In the CI, a tool that is missing must fail and not hide these tests.
if "CI" not in os.environ and NODE is None:
    pytest.skip("needs Node.js", allow_module_level=True)


def load(*served):
    """{format, results, sizes}: the number that the page reads, the result of `loadData` for each answer served, and
    the sentence on the size of the data for each one that has rounds."""
    command = [NODE or "node", str(Path(__file__).with_name("page_load.mjs"))]
    done = subprocess.run(command, input=json.dumps(served), capture_output=True, text=True, encoding="utf-8")
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


def serve(body, status=200):
    return {"status": status, "body": body if isinstance(body, str) else json.dumps(body)}


def test_the_page_reads_the_format_that_python_writes():
    assert load()["format"] == data.FORMAT


def test_a_file_of_the_present_format_is_given_as_it_is():
    run, answers = a_round(0, an_answer(**final(2)))
    made = json.loads(data.write_json(data.make_data([run], answers, None)))
    assert load(serve(made))["results"] == [made]


@pytest.mark.parametrize(
    ("served", "problem"),
    [
        pytest.param(serve({"format": data.FORMAT + 1}), "mismatch", id="another format"),
        pytest.param(serve({"rounds": []}), "mismatch", id="no format, as a file from before"),
        pytest.param(serve([]), "mismatch", id="not an object"),
        pytest.param(serve("Not found", status=404), "missing", id="the server has no such file"),
        pytest.param("refused", "missing", id="the request fails"),
        pytest.param(serve("<html>"), "unreadable", id="not JSON"),
    ],
)
def test_a_file_that_the_page_cannot_use_gives_its_reason_and_never_a_half_page(served, problem):
    assert load(served)["results"] == [problem]


@pytest.mark.parametrize(
    ("days", "models", "sentence"),
    [
        pytest.param(["05"], ["a"], "One round so far, 5 Jan 2027, and 1 model.", id="one of each"),
        pytest.param(
            ["05", "09", "16"],
            ["a", "b", "a"],
            "3 rounds so far, from 5 Jan 2027 to 16 Jan 2027, and 2 models.",
            id="several, with a model asked twice",
        ),
    ],
)
def test_the_page_says_how_many_rounds_and_models_there_are(days, models, sentence):
    made = {
        "format": data.FORMAT,
        "rounds": [{"started_at": f"2027-01-{day}T09:00:00+00:00"} for day in days],
        "runs": [{"model_id": model} for model in models],
    }
    assert load(serve(made))["sizes"] == [sentence]

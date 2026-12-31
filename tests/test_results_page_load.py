"""What the page does with the data file that a server gives, or does not give."""

import json

import pytest
from page_bridge import REFUSED, call, export, fetched, run_page

from results_page import data, fields, to_grade, words
from results_page.invented.answers import tell_answers
from results_page.invented.rows import a_round, an_answer, final


def load(*served):
    """What `loadData` gives for each answer served, in order: {data} or {problem}."""
    return run_page([call("data/load.js", "loadData", answer) for answer in served])


def pack(made):
    """The data file of the site, as text."""
    return data.pack(data.write_json(made)).decode()


def change_one_sign(text):
    """The same file but for one sign in its middle, as after a fault of a disk."""
    middle = len(text) // 2
    return text[:middle] + ("A" if text[middle] != "A" else "B") + text[middle + 1 :]


def serve(body, status=200):
    return fetched(status, body if isinstance(body, str) else pack(body))


PRESENT = pack({"format": fields.FORMAT, "rounds": list(range(1000))})


def test_each_page_reads_the_format_that_python_writes():
    pages = [export("data/load.js", "FORMAT"), export("data/to-grade.js", "FORMAT")]
    assert run_page(pages) == [fields.FORMAT, to_grade.FORMAT]


def test_a_file_of_the_present_format_is_given_as_it_is():
    run, answers = a_round(0, an_answer(**final(2)))
    made = json.loads(data.write_json(data.make_data([run], answers, None, grades=0)))
    assert load(serve(made)) == [{"data": made}]


@pytest.mark.parametrize(
    ("served", "problem"),
    [
        pytest.param(serve({"format": fields.FORMAT + 1}), "mismatch", id="another format"),
        pytest.param(serve({"rounds": []}), "mismatch", id="no format, as a file from before"),
        pytest.param(serve([]), "mismatch", id="not an object"),
        pytest.param(serve("Not found", status=404), "missing", id="the server has no such file"),
        pytest.param(REFUSED, "missing", id="the request fails"),
        pytest.param(serve("<html>"), "unreadable", id="another file in its place"),
        pytest.param(serve(PRESENT[:-8]), "unreadable", id="cut"),
        pytest.param(serve(change_one_sign(PRESENT)), "unreadable", id="damaged"),
    ],
)
def test_a_file_that_the_page_cannot_use_gives_its_reason_and_never_a_half_page(served, problem):
    assert load(served) == [{"problem": problem}]


def test_the_answers_to_grade_come_as_they_are_and_a_site_without_them_is_no_failure():
    made = tell_answers()
    served = [serve(made), serve("Not found", status=404), serve("Busy", status=503)]
    loaded = run_page([call("data/to-grade.js", "loadToGrade", answer) for answer in served])
    assert loaded == [{"data": made}, {"problem": "absent"}, {"problem": "missing"}]


@pytest.mark.parametrize(
    ("days", "models", "sentence"),
    [
        pytest.param({"05": 0}, ["a"], "One round so far, 5 Jan 2027, and 1 model.", id="one of each"),
        pytest.param(
            {"05": 0, "09": 0, "16": 0},
            ["a", "b", "a"],
            "3 rounds so far, from 5 Jan 2027 to 16 Jan 2027, and 2 models.",
            id="several, with a model asked twice",
        ),
        pytest.param(
            {"05": 0, "09": 1},
            ["a"],
            "1 round and 1 repeat so far, from 5 Jan 2027 to 9 Jan 2027, and 1 model.",
            id="a round and its repeat",
        ),
        pytest.param(
            {"05": 1, "09": 2},
            ["a"],
            "2 repeats so far, from 5 Jan 2027 to 9 Jan 2027, and 1 model.",
            id="repeats alone",
        ),
    ],
)
def test_the_page_says_how_many_rounds_and_models_there_are(days, models, sentence):
    made = {
        "format": fields.FORMAT,
        "rounds": [{"started_at": f"2027-01-{day}T09:00:00+00:00", "repeat": repeat} for day, repeat in days.items()],
        "runs": [{"model_id": model} for model in models],
        "words": words.load(),
    }
    assert run_page([call("screens/frame.js", "describeSize", made)]) == [sentence]

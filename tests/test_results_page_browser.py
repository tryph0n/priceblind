"""The code of the page gives the figures of the Python reference, on the INVENTED rounds of invented/story.py."""

import json
import math
import os
import shutil
import subprocess
from itertools import product
from pathlib import Path

import pytest

from results_page import compare, figures
from results_page.data import make_data, write_json
from results_page.invented.story import FLOWERS, LARGE, MEDIUM, ROUNDS, SMALL, TOOLS, tell_story

NODE = shutil.which("node")
OLDEST = (22, 7)  # the first that reads a .js file with `import` as a module, without a package.json


def read_version(node):
    """v22.7.0 gives (22, 7)."""
    said = subprocess.run([node, "--version"], capture_output=True, text=True, check=True).stdout
    return tuple(int(number) for number in said.strip().removeprefix("v").split(".")[:2])


# In the CI, a tool that is missing or too old must fail and not hide these tests.
if "CI" not in os.environ and (NODE is None or read_version(NODE) < OLDEST):
    pytest.skip("needs Node.js 22.7 or later", allow_module_level=True)

MEASURES = ("right", "not_right", "harm", *figures.HARMS, "removed_sentences", *figures.AMOUNTS)
ALONG = ("round", "question_kind", "shop_id", "model_id", "program_sha256", "harm")
SPLIT_BY = ("model_id", "shop_id", "question_kind", "program_sha256")
# The key of each round: its first run. The first round asks nothing in the shop of flowers.
ROUND = [f"{index}-{min(line[1])}-0-{FLOWERS if index else TOOLS}" for index, line in enumerate(ROUNDS)]
FILTERS = (
    {},
    {"model_id": [SMALL]},
    {"model_id": [LARGE], "round": ROUND[2:6]},
    {"model_id": [SMALL], "round": ROUND[2:5], "program_sha256": ["3" * 64, "4" * 64]},
    {"model_id": [SMALL, MEDIUM], "shop_id": [TOOLS]},
    {"model_id": [SMALL], "shop_id": [FLOWERS], "question_kind": ["price", "need"]},
    {"provider": ["INVENTED other provider"], "model_options": ['{"max_tokens":2000}']},
    {"model_id": ["of no run"]},
)
GONE = "a source that is no more"
OUTCOMES = (
    {},
    {"result": ["none", "failed"]},
    {"harm": ["price", "danger"]},
    {"removed_sentences": [True]},
    {"result": ["flawed", "ungraded"], "harm": ["other"], "removed_sentences": [False]},
)


@pytest.fixture(scope="module")
def data():
    return json.loads(write_json(make_data(*tell_story(), None)))


def run_page(data, **asked):
    """What the code of the page answers to {charts, lists, comparisons, shares}."""
    asked = {"data": data, "charts": [], "lists": [], "comparisons": [], "shares": []} | asked
    command = [NODE or "node", str(Path(__file__).with_name("page_bridge.mjs"))]
    done = subprocess.run(command, input=json.dumps(asked), capture_output=True, text=True, encoding="utf-8")
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


def find_difference(python, page, where=""):
    """The first location where the two are not the same, or None. Two sums of decimals can differ in the last sign."""
    if isinstance(python, dict) and isinstance(page, dict) and python.keys() == page.keys():
        pairs = [(python[key], page[key], f"{where}.{key}") for key in python]
    elif isinstance(python, list) and isinstance(page, list) and len(python) == len(page):
        pairs = [(one, other, f"{where}[{index}]") for index, (one, other) in enumerate(zip(python, page, strict=True))]
    elif isinstance(python, float) and isinstance(page, int | float):
        return None if math.isclose(python, page, rel_tol=1e-9, abs_tol=1e-12) else (where, python, page)
    else:
        return None if type(python) is type(page) and python == page else (where, python, page)
    return next((found for pair in pairs if (found := find_difference(*pair))), None)


def assert_same(python, page, asked):
    for question, one, other in zip(asked, python, page, strict=True):
        assert find_difference(json.loads(json.dumps(one)), other) is None, question


def test_the_invented_rounds_hold_each_case(data):
    """Else the tests below prove less than they say."""
    assert [one["key"] for one in data["rounds"]] == ROUND
    assert {source["graded_by"] for source in data["sources"]} == {"provisional", "persons", "graders", "both"}
    assert {source["rule_sha256"] for source in data["sources"]} == {None, "r" * 64, "s" * 64}
    assert len(data["left_out"]) == 3
    opened = figures.open_data(data)
    results = {
        figures.read_result(answer, grade["source"]) for answer in opened["answers"] for grade in answer["grades"]
    }
    assert results | {"failed"} == set(figures.RESULTS)
    compared = [
        compare.compare(opened, {"filters": {"model_id": [SMALL], "round": [ROUND[after]]}, "against": ROUND[before]})
        for before, after in ((3, 5), (5, 8), (9, 11), (9, 10), (10, 11))
    ]
    assert {row["change"] for one in compared for row in one["rows"]} == set(compare.CHANGES)
    runs, answers = opened["runs"], opened["answers"]
    flowers = [row for row in compared[2]["rows"] if runs[answers[row["after"]]["run"]]["shop_id"] == FLOWERS]
    failed = [row for row in flowers if any(answers[row[side]]["error"] for side in ("before", "after"))]
    assert {row["change"] for row in failed} == {"not_compared"}  # this shop has other grades in one of the two rounds
    assert [one["sign_test"]["result"] for one in compared[1:]] == ["cannot tell", "cannot tell", "worse", "better"]
    of_large = {"filters": {"model_id": [LARGE], "round": [ROUND[11]]}, "against_model": SMALL}
    models = [compare.compare(opened, of_large | {"against": ROUND[index]}) for index in (11, 10)]
    assert [one["sign_test"]["result"] for one in models] == ["cannot tell", "better"]  # in one round, then in two
    of_one_round = [{"model_id": [model], "round": [ROUND[2]]} for model in (SMALL, LARGE)]
    small, large = (figures.find_source(opened, {"source": None, "filters": filters}) for filters in of_one_round)
    assert small != large  # the default source of each model in one round
    options = {run["model_options"] for run in runs if run["round"] == ROUND[11] and run["model_id"] == LARGE}
    assert options > set(FILTERS[6]["model_options"])  # this filter hides one shop of the last round


def test_the_invented_rounds_say_that_they_are_invented(data):
    names = [run[name] for run in data["runs"] for name in ("model_id", "shop_id", "provider", "series")]
    names += [question["question"] for question in data["questions"]]
    names += [source["grader"] for source in data["sources"] if source["grader"]]
    assert [name for name in names if "INVENTED" not in name] == []


def test_the_page_gives_each_measure_along_each_choice_and_for_each_line(data):
    views = [
        {"measure": measure, "along": along, "split_by": split_by, "shared": shared, "filters": filters}
        for measure, along, split_by, shared, filters in product(MEASURES, ALONG, SPLIT_BY, (True, False), FILTERS)
    ]
    opened = figures.open_data(data)
    page = run_page(data, charts=views)["charts"]
    assert_same([figures.make_chart(opened, view) for view in views], page, views)


def test_the_page_gives_the_figures_for_each_source_of_grades_and_each_outcome(data):
    sources = (None, GONE, *(source["key"] for source in data["sources"]))
    views = [
        {"measure": measure, "source": source, "outcome": outcome, "filters": filters}
        for measure, source, outcome, filters in product(MEASURES, sources, OUTCOMES, FILTERS[:3])
    ]
    opened = figures.open_data(data)
    page = run_page(data, charts=views, lists=views)
    assert_same([figures.make_chart(opened, view) for view in views], page["charts"], views)
    assert_same([figures.list_answers(opened, view) for view in views], page["lists"], views)


def test_the_page_compares_two_rounds_and_two_models_as_the_reference_does(data):
    whole_test = next(source["key"] for source in data["sources"] if source["graded_by"] == "both")
    sources = (None, whole_test, GONE)
    choose_rounds = ([], *([key] for key in ROUND))
    choices = product(FILTERS, OUTCOMES, sources, (None, *ROUND), choose_rounds)
    asked = [
        {"filters": filters | {"round": round_}, "outcome": outcome, "source": source, "against": against}
        for filters, outcome, source, against, round_ in choices
    ]
    asked += [
        {"filters": filters | {"round": round_}, "against": against, "against_model": model}
        for filters, against, model, round_ in product(FILTERS, ROUND, (SMALL, LARGE, "of no run"), choose_rounds)
    ]
    opened = figures.open_data(data)
    page = run_page(data, comparisons=asked)["comparisons"]
    assert_same([compare.compare(opened, view) for view in asked], page, asked)


def test_the_page_writes_a_share_as_the_reference_does_with_more_questions_than_the_rounds_have(data):
    asked = [(seen, total) for total in (0, 1, 19, 20, 250) for seen in range(total + 1)]
    assert_same([figures.make_share(*one) for one in asked], run_page(data, shares=asked)["shares"], asked)

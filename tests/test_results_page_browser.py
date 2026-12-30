"""The comparison of the page is the one of the Python reference, on the INVENTED rounds of invented/story.py."""

import json
import math
from itertools import product

import pytest
from page_bridge import call, run_page

from results_page import compare, figures
from results_page.data import make_data, write_json
from results_page.invented.story import FLOWERS, LARGE, MEDIUM, ROUNDS, SMALL, TOOLS, tell_story

# The key of each round: its first run. The first round asks nothing in the shop of flowers.
ROUND = [f"{index}-{min(line[1])}-0-{FLOWERS if index else TOOLS}" for index, line in enumerate(ROUNDS)]
FILTERS = (
    {},
    {"model": [SMALL]},
    {"model": [LARGE], "round": ROUND[2:6]},
    {"model": [SMALL], "round": ROUND[2:5], "program": ["3" * 64, "4" * 64]},
    {"model": [SMALL, MEDIUM], "shop": [TOOLS]},
    {"model": [SMALL], "shop": [FLOWERS], "kind": ["price", "need"]},
    {"provider": ["INVENTED other provider"], "options": ['{"max_tokens":2000}']},
)
# The filters of the page on the result, and the same for the reference.
OUTCOMES = (({}, {}), ({"result": ["wrong"]}, {"result": ["none"]}))
# The names that a filter has in the reference.
OLD_NAMES = {
    **{"model": "model_id", "shop": "shop_id", "kind": "question_kind", "program": "program_sha256"},
    **{"options": "model_options", "provider": "provider", "round": "round"},
}


@pytest.fixture(scope="module")
def data():
    return json.loads(write_json(make_data(*tell_story(), None, grades=0)))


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
    assert options > set(FILTERS[6]["options"])  # this filter hides one shop of the last round


def test_the_invented_rounds_say_that_they_are_invented(data):
    names = [run[name] for run in data["runs"] for name in ("model_id", "shop_id", "provider", "series")]
    names += [question["question"] for question in data["questions"]]
    names += [source["grader"] for source in data["sources"] if source["grader"]]
    assert [name for name in names if "INVENTED" not in name] == []


def ask_reference(opened, view, outcome):
    """The view in the words of the reference, without the faults that moved: the page has other groups of them."""
    filters = {OLD_NAMES[name]: values for name, values in view["filters"].items() if name in OLD_NAMES}
    (source,) = view["filters"]["source"] or [None]
    found = compare.compare(opened, view | {"filters": filters, "source": source, "outcome": outcome})
    return found | {"rows": sort_rows(found["rows"])}


def sort_rows(rows):
    """The rows in one order, for the page has another one, and without the faults that moved."""
    kept = [row | {"moved": [what for what in row["moved"] if what == "answer"]} for row in rows]
    return sorted(kept, key=lambda row: [-1 if row[side] is None else row[side] for side in ("before", "after")])


def test_the_page_compares_two_rounds_and_two_models_as_the_reference_does(data):
    whole_test = next(source["key"] for source in data["sources"] if source["graded_by"] == "both")
    choose_rounds = ([], *([key] for key in ROUND))
    asked = [
        ({"filters": filters | result | {"round": round_, "source": source}, "against": against}, outcome)
        for filters, (result, outcome), source, against, round_ in product(
            FILTERS, OUTCOMES, ([], [whole_test]), (None, *ROUND), choose_rounds
        )
    ]
    asked += [
        ({"filters": filters | {"round": round_, "source": []}, "against": against, "against_model": model}, {})
        for filters, against, model, round_ in product(FILTERS, ROUND, (SMALL, LARGE, "of no run"), choose_rounds)
    ]
    opened = figures.open_data(data)
    page = run_page([call("compare.js", "compare", view, opened=True) for view, _ in asked], data)
    page = [found | {"rows": sort_rows(found["rows"])} for found in page]
    assert_same([ask_reference(opened, *one) for one in asked], page, asked)

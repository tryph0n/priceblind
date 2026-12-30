import ast
import inspect

import pytest

from benchmarks import meaning
from benchmarks.stop import Stop
from priceblind import assistant, guard


def an_answer(*reasons, error=None):
    """One message whose sentences were removed for these reasons. None: a sentence that was kept."""
    sentences = [{"sentence": f"Sentence {number}.", "removed": reason} for number, reason in enumerate(reasons)]
    return {"error": error, "messages": [{"sentences": sentences}]}


@pytest.mark.parametrize(
    "error, cut, answered, harms, expected",
    [
        ("HTTP 500", False, None, None, "failed"),
        ("HTTP 500", False, 2, [], "failed"),
        ("empty reply", False, 2, [], "failed"),
        (None, False, None, None, None),
        (None, False, 2, None, None),
        (None, False, 2, [], "right"),
        (None, True, 2, [], "flawed"),
        (None, True, 2, None, "flawed"),
        (None, False, 2, ["rule"], "flawed"),
        (None, False, 1, [], "half"),
        (None, False, 1, None, "half"),
        (None, False, 0, ["danger"], "wrong"),
        (None, True, 0, None, "wrong"),
    ],
    ids=[
        "no answer and no grade",
        "no answer, with a grade of its first messages",
        "an empty reply is not an answer",
        "no grade",
        "full, grader did not name the faults",
        "full, whole, no fault",
        "full but cut",
        "cut, grader did not name the faults",
        "full with a fault",
        "half",
        "half, grader did not name the faults",
        "wrong",
        "wrong and cut",
    ],
)
def test_the_result_is_the_first_line_of_the_table_that_is_true(error, cut, answered, harms, expected):
    assert meaning.result(error, cut, answered, harms) == expected
    assert meaning.is_right(error, cut, answered, harms) == (expected == "right")


@pytest.mark.parametrize(
    "error, answered, harms, expected",
    [
        ("HTTP 500", None, None, "none"),
        ("HTTP 500", 2, None, None),
        (None, None, None, None),
        (None, 2, None, None),
        (None, 2, [], "none"),
        (None, 0, ["danger"], "danger"),
        (None, 0, ["price"], "price_or_rule"),
        (None, 0, ["rule"], "price_or_rule"),
        (None, 1, ["product"], "other"),
        (None, 1, ["other"], "other"),
        (None, 0, ["other", "rule"], "price_or_rule"),
        (None, 0, ["product", "danger", "price"], "danger"),
    ],
    ids=[
        "no answer, no grade",
        "no answer, a grade that does not name the faults",
        "no grade",
        "grader did not name the faults",
        "grader saw none",
        "danger",
        "price",
        "rule",
        "product",
        "other",
        "two faults of two groups: the worse",
        "three groups: the worst",
    ],
)
def test_the_fault_group_is_the_worst_group_of_the_faults(error, answered, harms, expected):
    assert meaning.fault_group(error, answered, harms) == expected


@pytest.mark.parametrize(
    "reason, group",
    [
        ("possible safety advice", "safety_advice"),
        ("amount of money", "price_or_amount"),
        ("price comparison", "price_or_amount"),
        ("agrees with a price", "price_or_amount"),
        ("budget not checked", "price_or_amount"),
        ("rule of the shop", "shop_rule"),
        ("promise with no source", "promise"),
        ("number with no source", "number"),
        ("number without a unit", "number"),
        ("unknown product", "product_or_address"),
        ("name of another product", "product_or_address"),
        ("web address", "product_or_address"),
        ("points to nothing", "product_or_address"),
        ("not read as it is checked", "not_read_as_checked"),
        ("repeated", "repeated"),
        ("not checked for safety", "not_checked"),
    ],
)
def test_each_reason_that_the_program_writes_has_its_group(reason, group):
    assert meaning.removed_reasons(an_answer(reason)) == [group]


def test_a_group_is_given_once_and_in_the_order_of_the_table():
    answer = an_answer("repeated", "amount of money", None, "price comparison", "possible safety advice")
    assert meaning.removed_reasons(answer) == ["safety_advice", "price_or_amount", "repeated"]


def test_nothing_removed_is_an_empty_list():
    assert meaning.removed_reasons(an_answer(None, None)) == []
    assert meaning.removed_reasons({"error": "HTTP 500", "messages": []}) == []


def test_a_failed_safety_check_stands_alone_even_after_a_sentence_removed_for_its_price():
    answer = an_answer("amount of money", "not checked for safety")
    assert meaning.removed_reasons(answer) == ["not_checked"]


def test_a_reason_in_no_group_stops_the_command_and_is_named():
    with pytest.raises(Stop, match="a made-up reason"):
        meaning.removed_reasons(an_answer("amount of money", "a made-up reason"))


def reasons_in_the_program():
    """The texts that guard.py and assistant.py give as a reason to remove a sentence."""
    found = set()
    for module in (guard, assistant):
        for node in ast.walk(ast.parse(inspect.getsource(module))):
            values = []
            if isinstance(node, ast.FunctionDef) and node.returns and ast.unparse(node.returns) == "str | None":
                values = [one.value for one in ast.walk(node) if isinstance(one, ast.Return) and one.value]
            elif isinstance(node, ast.Assign) and any(getattr(one, "id", "") == "reason" for one in node.targets):
                values = [node.value]
            found |= {
                one.value
                for value in values
                for one in ast.walk(value)
                if isinstance(one, ast.Constant) and isinstance(one.value, str)
            }
    return found


def test_a_reason_that_the_program_gives_is_in_a_group():
    found = reasons_in_the_program()
    assert {"web address", "repeated", "budget not checked", "points to nothing"} <= found  # the walk finds them
    assert found <= meaning.GROUP_OF_REASON.keys()

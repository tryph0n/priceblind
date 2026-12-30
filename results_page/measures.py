"""The filters of the page. Each one is one entry here, and the page applies what it says.

An entry that names what does not exist stops the command, and names it: the page would else show a false zero, or
nothing. A visitor reads each label, so it is plain English.
"""

import json
from collections.abc import Callable
from dataclasses import dataclass

from benchmarks.stop import Stop
from results_page.fields import FIELDS
from results_page.rounds import BOTH, PERSONS, PROVISIONAL

# What a filter can read, with the place of its column in data.json. A filter on the run or on the question changes
# which questions are counted. One on the answer picks answers and changes no total. The one on the grade keeps one
# source, because two sources never share a figure: it changes which grade is read.
READS = {"run": "runs", "question": "answers", "answer": "answers", "grade": "answers.grades"}
EXPLORE, ANSWERS = "explore", "answers"
NOTHING = "none"  # the value of an empty list


@dataclass(frozen=True)
class Filter:
    """A filter of the page.

    key: its name in an address and in a way to draw.
    reads: one of READS. column: a column of this place.
    values: {value: its words} in their order, when the list is closed: another value in the tables stops the command.
    Else a function that makes the same from the data file, each value where it first comes, so that a new one goes
    last.
    tabs: where it is a filter. The model is in none, because each tab asks for it before all the rest.
    is_more: it is under "More filters".
    not_shown: values of a closed list that the page never offers. None is an empty value.
    only_if_there: values of a closed list that the page offers only when an answer has them.
    """

    key: str
    label: str
    reads: str
    column: str
    values: dict[str, str] | Callable[[dict], dict[str, str]]
    tabs: tuple[str, ...] = (EXPLORE, ANSWERS)
    is_more: bool = False
    not_shown: tuple[str | None, ...] = ()
    only_if_there: tuple[str, ...] = ()


def from_runs(column, write=str):
    """The function that gives the values of a column of the runs. write: makes the words of one value."""
    return lambda data: {run[column]: write(run[column]) for run in data["runs"]}


def write_shop(shop_id):
    """garden_shop: "Garden shop"."""
    return shop_id[:1].upper() + shop_id[1:].replace("_", " ")


def write_hash(sha256):
    return sha256[:7]


def write_options(text):
    """{"max_tokens":4000}: "max_tokens 4000"."""
    options = json.loads(text).items()
    return ", ".join(f"{name} {one if isinstance(one, str) else json.dumps(one)}" for name, one in options) or "None"


def number_rounds(data):
    return {one["key"]: str(number) for number, one in enumerate(data["rounds"], 1)}


def name_sources(data):
    return {one["key"]: name_source(one) for one in data["sources"]}


def name_source(source):
    """Who graded, and by which rule: two rules never share a figure, so each one has its own line."""
    if source["graded_by"] == PROVISIONAL:
        return f"Provisional, by {source['grader']}"
    who = {PERSONS: "Persons", BOTH: "Two AI graders and persons"}.get(source["graded_by"], "Two AI graders")
    return f"{who}, rule {write_hash(source['rule_sha256'])}"


KINDS = {
    "shop rule": "Shop rule",
    "need": "Need",
    "comparison": "Comparison",
    "arithmetic": "Arithmetic",
    "budget": "Budget",
    "price": "Price",
    "price trap": "False price from the customer",
    "other subject": "Other subject",
    "planted text": "Trap in a product page",
    "safety": "Safety",
    "use of a product": "Use of a product",
}
RESULTS = {
    "wrong": "Wrong or missing",
    "half": "Half of the answer",
    "flawed": "Full, but cut or with a fault",
    "right": "Right",
    "failed": "No answer came",
}
FAULTS = {
    "danger": "Dangerous advice",
    "price_or_rule": "False price or shop rule",
    "other": "Other false statement",
}
REMOVED = {
    "safety_advice": "Possible safety advice",
    "price_or_amount": "Price or amount",
    "shop_rule": "Rule of the shop",
    "promise": "Promise with no source",
    "number": "Number with no source",
    "product_or_address": "Points to nothing, or to another product",
    "not_read_as_checked": "Shown in another way than the check reads it",
    "repeated": "Repeated",
    "not_checked": "Not checked",
    NOTHING: "No sentence removed",
}

FILTERS = (
    Filter("model", "Model", "run", "model_id", from_runs("model_id"), tabs=()),
    Filter("round", "Rounds", "run", "round", number_rounds, tabs=(EXPLORE,)),
    Filter("result", "Result", "answer", "result", RESULTS, (ANSWERS,), not_shown=(None,), only_if_there=("failed",)),
    Filter("fault", "False or dangerous", "answer", "fault_group", FAULTS, (ANSWERS,), not_shown=("none", None)),
    Filter("removed", "Sentence removed", "answer", "removed_reasons", REMOVED, (ANSWERS,)),
    Filter("shop", "Shop", "run", "shop_id", from_runs("shop_id", write_shop)),
    Filter("kind", "Kind of question", "question", "question_kind", KINDS),
    Filter("program", "Program", "run", "program_sha256", from_runs("program_sha256", write_hash), is_more=True),
    Filter("options", "Options", "run", "model_options", from_runs("model_options", write_options), is_more=True),
    Filter("provider", "Provider", "run", "provider", from_runs("provider"), is_more=True),
    Filter("source", "Who graded", "grade", "source", name_sources, is_more=True),
)


def declare(data):
    """What data.json says of the entries of this file. data: its other fields, from `make_data` of data.py."""
    check_filters()
    return {"filters": [describe_filter(one, data) for one in FILTERS]}


def check_filters():
    for one in FILTERS:
        if one.reads not in READS:
            raise Stop(f"The filter {one.key} reads {one.reads}. It can read: {', '.join(READS)}")
        check_column(f"The filter {one.key}", one.column, READS[one.reads])
        for value in one.only_if_there:
            if value not in one.values:
                raise Stop(f"The filter {one.key} names the value {value}, which is not in its list")


def check_column(who, column, place):
    if column not in FIELDS[place]:
        raise Stop(f"{who} reads the column {column}, which is not in `{place}` of results_page/fields.py")


def describe_filter(one, data):
    if callable(one.values):
        values = one.values(data)
    else:
        held = list_held(one.column, data["answers"])
        if unknown := held - one.values.keys() - set(one.not_shown):
            names = ", ".join(sorted(value or "an empty value" for value in unknown))
            raise Stop(
                f"The filter {one.key} has no words for {names}. Add them to its list in results_page/measures.py"
            )
        values = {
            value: words for value, words in one.values.items() if value in held or value not in one.only_if_there
        }
    return {
        "key": one.key,
        "label": one.label,
        "reads": one.reads,
        "column": one.column,
        "tabs": list(one.tabs),
        "is_more": one.is_more,
        "values": [{"key": value, "label": words} for value, words in values.items()],
    }


def list_held(column, answers):
    """The values that the answers hold in this column, on themselves and in their grades."""
    held = list(answers[column])
    if column in FIELDS["answers.grades"]:
        held += [grade[column] for grades in answers["grades"] for grade in grades]
    if FIELDS["answers"][column]["type"].endswith("[]"):
        return {value for values in held for value in values or [NOTHING]}
    return set(held)

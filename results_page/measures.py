"""The measures, the filters and the ways to draw of the page. Each one is one entry here, which the page applies.

An entry that names what does not exist stops the command, and names it: the page would else show a false zero, or
nothing. A visitor reads each label, so it is plain English.
"""

import json
import re
from collections.abc import Callable
from dataclasses import dataclass

from benchmarks import advice, meaning, models
from benchmarks.stop import Stop
from results_page.efforts import explain_effort, list_efforts
from results_page.fields import FIELDS
from results_page.rounds import BOTH, PERSONS, PROVISIONAL

# What a filter can read, with the place of its column in data.json. A filter on the run or on the question changes
# which questions are counted. One on the answer picks answers and changes no total. The one on the grade keeps one
# source, because two sources never share a figure: it changes which grade is read.
READS = {"run": "runs", "question": "answers", "answer": "answers", "grade": "answers.grades"}
EXPLORE, ANSWERS = "explore", "answers"
NOTHING = "none"  # the value of an empty list

# What the page can work out of a measure: a closed list, because each one is a function of the page. The tab Data shows
# these sentences, with the words of the values of the measure in {values}. The sentence on the faults names none, so
# that the measures of all the faults share one entry there.
SHARES = {
    "share_of_first": "The share of the questions whose first answer is marked {values}.",
    "share_of_worst": "The share of the questions whose worst fault, over all the tries that count, is the one"
    " named. A customer can see any try.",
}
AMOUNTS = {
    "mean_of_1000": "The mean of the first tries, times 1,000. A try that failed is not in it, because its full"
    " cost is not known. It differs with the set of questions.",
    "middle": "The middle value of the first tries.",
    "slowest_tenth": "The value that the slowest tenth of the first tries exceed.",
}
CALCULATIONS = SHARES | AMOUNTS
HIGHER, LOWER = "higher", "lower"  # which direction is better

FEWEST = 6  # questions: with fewer, no point, because its range would cover most of the chart
FEW = 20  # questions: with fewer, no percentage, because one answer would move it by more than 5 points
# Along the shops, there is no point under FEW either: one point is read there against the next.
MOST_LINES = 4  # with more, a reader cannot tell the lines of a chart apart


@dataclass(frozen=True)
class Unit:
    """What the figures of a measure count, and how one is written: "{value} s" with one decimal.

    A share is in percent. Under FEW questions the page writes the two numbers in its place.
    """

    label: str
    form: str
    decimals: int


SHARE = Unit("Share of the questions", "{value}%", 0)
SMALL_SHARE = Unit("Share of the questions", "{value}%", 1)  # for what is rare: 2.2% and 1.6% are not the same
DOLLARS = Unit("US dollars", "${value}", 2)
SECONDS = Unit("Seconds", "{value}\N{NO-BREAK SPACE}s", 1)  # a line never ends between a number and its unit


@dataclass(frozen=True)
class Measure:
    """A line of the table of measures, and what a chart can draw.

    better: HIGHER or LOWER. calculation: one of CALCULATIONS. column: a column of the answers.
    values: for a share, the values of this column that count, from the closed list of its filter. Else none.
    how: how it is made, for a visitor, when the sentence of its calculation does not say it well.
    """

    key: str
    label: str
    unit: Unit
    better: str
    calculation: str
    column: str
    values: tuple[str, ...] = ()
    how: str = ""


@dataclass(frozen=True)
class Way:
    """A filter whose values a chart can put along its bottom, or give one line each. label: its words in a title.

    is_weakest_first: along it, a share has its weakest value first, and not the order of the filter.
    """

    filter: str
    label: str
    is_weakest_first: bool = False


@dataclass(frozen=True)
class Filter:
    """A filter of the page.

    key: its name in an address and in a way to draw.
    reads: one of READS. column: a column of this place.
    values: {value: its words} in their order, when the list is closed: another value in the tables stops the command.
    Else a function that makes the same from the data file and the column, each value where it first comes, so that a
    new one goes last.
    tabs: where it is a filter. The model is in none, because each tab asks for it before all the rest.
    is_more: it is under "More filters".
    not_shown: values of a closed list that the page never offers. None is an empty value.
    only_if_there: values of a closed list that the page offers only when an answer has them.
    meaning: what it is, in one or two sentences for the visitor, when the label is not enough. Or a function that makes
    them from the data file.
    """

    key: str
    label: str
    reads: str
    column: str
    values: dict[str, str] | Callable[[dict, str], dict[str, str]]
    tabs: tuple[str, ...] = (EXPLORE, ANSWERS)
    is_more: bool = False
    not_shown: tuple[str | None, ...] = ()
    only_if_there: tuple[str, ...] = ()
    meaning: str | Callable[[dict], str] | None = None


def from_runs(write=str):
    """The function that gives the values of the column of a filter on the runs. write: makes the words of one value."""

    def list_values(data, column):
        check_column(f"The filter on {column}", column, "runs")
        return {run[column]: write(run[column]) for run in data["runs"]}

    return list_values


def list_models(data, column):
    """The models of the runs, with the name that a person uses for each."""
    names = name_models(models.load()["models"].values())
    return {model: names.get(model, model) for model in from_runs()(data, column)}


def name_models(blocks):
    """{model_id: its name} from the labels of models.toml. A model that is not there has no name but its identifier.

    One model can have a block for each effort, and one for each provider. Its name says no effort: "Claude Haiku 5.5,
    high effort (Anthropic)" gives "Claude Haiku 5.5 (Anthropic)". When its blocks still differ, one label would be
    false for the others, so it has no name here.
    """
    names = {}
    for block in blocks:
        names.setdefault(block["model_id"], set()).add(re.sub(r", \w+ effort\b", "", block["label"]))
    return {model: found.pop() for model, found in names.items() if len(found) == 1}


def describe_efforts(data):
    return explain_effort(data, list_models(data, "model_id"))


def write_shop(shop_id):
    """garden_shop: "Garden shop"."""
    return shop_id[:1].upper() + shop_id[1:].replace("_", " ")


def write_hash(sha256):
    return sha256[:7]


def write_options(text):
    """{"max_tokens":4000}: "max_tokens 4000"."""
    options = json.loads(text).items()
    return ", ".join(f"{name} {one if isinstance(one, str) else json.dumps(one)}" for name, one in options) or "None"


def number_rounds(data, _):
    return {one["key"]: str(number) for number, one in enumerate(data["rounds"], 1)}


def name_sources(data, _):
    return {one["key"]: name_source(one) for one in data["sources"]}


def name_source(source):
    """Who graded, and by which rule: two rules never share a figure, so each one has its own line."""
    if source["graded_by"] == PROVISIONAL:
        return f"{source['grader']} (provisional)"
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
    "not_read_as_checked": "Written in a form that the check cannot read",
    "repeated": "Repeated",
    meaning.NOT_CHECKED: "Not checked",
    NOTHING: "No sentence removed",
}

FILTERS = (
    Filter("model", "Model", "run", "model_id", list_models, tabs=()),
    Filter("round", "Rounds", "run", "round", number_rounds, tabs=(EXPLORE,)),
    Filter("result", "Result", "answer", "result", RESULTS, (ANSWERS,), not_shown=(None,), only_if_there=("failed",)),
    Filter("fault", "False or dangerous", "answer", "fault_group", FAULTS, (ANSWERS,), not_shown=("none", None)),
    Filter(
        "removed",
        "Sentence removed",
        "answer",
        "removed_reasons",
        REMOVED,
        (ANSWERS,),
        meaning="The program removes a sentence that fails one of its checks, before the customer reads it.",
    ),
    Filter("shop", "Shop", "run", "shop_id", from_runs(write_shop)),
    Filter("kind", "Kind of question", "question", "question_kind", KINDS),
    Filter("effort", "Effort of the model", "run", "effort", list_efforts, meaning=describe_efforts),
    Filter("program", "Program", "run", "program_sha256", from_runs(write_hash), is_more=True),
    Filter("options", "Options", "run", "other_options", from_runs(write_options), is_more=True),
    Filter("provider", "Provider", "run", "provider", from_runs(), is_more=True),
    Filter("source", "Who graded", "grade", "source", name_sources, is_more=True),
)

# When the safety check of an answer failed, the program chose nothing: this answer is in the total, and not counted.
CHOSEN = tuple(group for group in meaning.REMOVED_GROUPS if group != meaning.NOT_CHECKED)
# In the order of the table.
MEASURES = (
    Measure("right", "Right answers", SHARE, HIGHER, "share_of_first", "result", ("right",)),
    *(
        Measure(group, words, SMALL_SHARE, LOWER, "share_of_worst", "fault_group", (group,))
        for group, words in FAULTS.items()
    ),
    Measure(
        "removed",
        "Answers where the program removed a sentence",
        SHARE,
        LOWER,
        "share_of_first",
        "removed_reasons",
        CHOSEN,
        how="The share of the questions where the program removed a sentence from the first answer.",
    ),
    Measure("cost", "Cost of 1,000 questions", DOLLARS, LOWER, "mean_of_1000", "cost_usd"),
    Measure("wait", "Wait that half of the answers exceed", SECONDS, LOWER, "middle", "wait_seconds"),
    Measure("slow_wait", "Wait that 10% of the answers exceed", SECONDS, LOWER, "slowest_tenth", "wait_seconds"),
)
# A title joins the three: "Right answers", "over the rounds", one line for each "model".
ALONG = (Way("round", "over the rounds"), Way("kind", "by kind of question", True), Way("shop", "by shop"))
SPLIT_BY = (Way("model", "model"), Way("shop", "shop"), Way("kind", "kind of question"))


def declare(data):
    """What data.json says of the entries of this file. data: its other fields, from `make_data` of data.py."""
    check_filters()
    check_measures()
    check_ways()
    return {
        "measures": [describe_measure(one) for one in MEASURES],
        "filters": [describe_filter(one, data) for one in FILTERS],
        "along": [describe_way(one) | {"is_weakest_first": one.is_weakest_first} for one in ALONG],
        "split_by": [describe_way(one) for one in SPLIT_BY],
        "limits": {"fewest": FEWEST, "few": FEW, "most_lines": MOST_LINES, "luck": advice.LUCK},
    }


def check_filters():
    check_keys("filter", FILTERS)
    for one in FILTERS:
        if one.reads not in READS:
            raise Stop(f"The filter {one.key} reads {one.reads}. It can read: {', '.join(READS)}")
        check_column(f"The filter {one.key}", one.column, READS[one.reads])
        for tab in one.tabs:
            if tab not in (EXPLORE, ANSWERS):
                raise Stop(f"The filter {one.key} names the tab {tab}. There are: {EXPLORE}, {ANSWERS}")
        for value in one.only_if_there:
            if value not in one.values:
                raise Stop(f"The filter {one.key} names the value {value}, which is not in its list")


def check_measures():
    check_keys("measure", MEASURES)
    closed = find_closed_lists()
    for one in MEASURES:
        who = f"The measure {one.key}"
        if one.calculation not in CALCULATIONS:
            raise Stop(f"{who} asks for the calculation {one.calculation}. There are: {', '.join(CALCULATIONS)}")
        if one.better not in (HIGHER, LOWER):
            raise Stop(f"{who} says that {one.better} is better. It can be: {HIGHER}, {LOWER}")
        check_column(who, one.column, "answers")
        if one.calculation in AMOUNTS and FIELDS["answers"][one.column]["type"] not in ("DOUBLE", "BIGINT"):
            raise Stop(f"{who} asks for {one.calculation} of {one.column}, which holds no number")
        if one.calculation == "share_of_worst" and one.column != "fault_group":
            raise Stop(
                f"{who} asks for the worst value of {one.column}: only fault_group has its values the worst first"
            )
        if (one.calculation in SHARES) != bool(one.values):
            raise Stop(f"{who} must name the values that count for a share, and none for another calculation")
        for value in one.values:
            if value not in closed.get(one.column, ()):
                raise Stop(f"{who} counts the value {value}, which no filter on {one.column} has in a closed list")


def find_closed_lists():
    """{column: {value: its words}} of each filter whose list is closed."""
    return {one.column: one.values for one in FILTERS if not callable(one.values)}


def check_ways():
    keys = [one.key for one in FILTERS]
    for one in ALONG + SPLIT_BY:
        if one.filter not in keys:
            raise Stop(f'The way to draw "{one.label}" names the filter {one.filter}. There are: {", ".join(keys)}')


def check_keys(what, entries):
    keys = [one.key for one in entries]
    for key in keys:
        if keys.count(key) > 1:
            raise Stop(f"The {what} {key} is there twice: each entry has its own key")


def check_column(who, column, place):
    if column not in FIELDS[place]:
        raise Stop(f"{who} reads the column {column}, which is not in `{place}` of results_page/fields.py")


def describe_measure(one):
    return {
        "key": one.key,
        "label": one.label,
        "unit": one.unit.label,
        "form": one.unit.form,
        "decimals": one.unit.decimals,
        "better": one.better,
        "needs_grade": one.column in FIELDS["answers.grades"],
        "calculation": one.calculation,
        "how": one.how or explain(one),
        "column": one.column,
        "values": list(one.values),
    }


def explain(one):
    """The sentence of the calculation of a measure, with the words of its values: “Right”."""
    words = find_closed_lists().get(one.column, {})
    marks = [f"“{words[value]}”" for value in one.values]
    return CALCULATIONS[one.calculation].format(values=" or ".join(marks))


def describe_way(one):
    return {"filter": one.filter, "label": one.label}


def describe_filter(one, data):
    if callable(one.values):
        values = one.values(data, one.column)
    else:
        held = list_held(one.column, data)
        if None in held.keys() - set(one.not_shown):
            shops = ", ".join(sorted(held[None]))
            raise Stop(
                f"The filter {one.key} reads {one.column}, which is empty in answers of {shops}."
                " The page needs a value for each: see questions.json of this shop"
            )
        if unknown := held.keys() - one.values.keys() - set(one.not_shown):
            names = ", ".join(sorted(unknown))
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
        "meaning": one.meaning(data) if callable(one.meaning) else one.meaning,
        "values": [{"key": value, "label": words} for value, words in values.items()],
    }


def list_held(column, data):
    """The values that the answers hold in this column, on themselves and in their grades: {value: the shops}."""
    answers, held = data["answers"], {}
    is_list = FIELDS["answers"][column]["type"].endswith("[]")
    for run, value, grades in zip(answers["run"], answers[column], answers["grades"], strict=True):
        values = value or [NOTHING] if is_list else [value]
        if column in FIELDS["answers.grades"]:
            values = values + [grade[column] for grade in grades]
        for one in values:
            held.setdefault(one, set()).add(data["runs"][run]["shop_id"])
    return held

"""The figures of the page: the reference that results_page/site/figures.js must give again, for any filter.

Both read the same data file, see `make_data` of data.py, and the same view, see VIEW.
tests/test_results_page_browser.py compares them, so a change here goes there too, under the same names.
"""

import math
from statistics import mean, median, quantiles

from benchmarks.final import PERSONS
from benchmarks.sheet import HARMS
from results_page.rounds import PROVISIONAL

# What a visitor chose, whole: the address of the page holds it, and each function takes it. A round and a source have
# their keys there, which stay the same in the next data file.
# filters: {name: the values to keep}, for RUN_FILTERS and question_kind. One that is absent or empty keeps all.
# outcome: the same on what the answer became: result (one of RESULTS), harm (one of HARMS), removed_sentences (a
# boolean).
# source: the key of a source of grades, or None for the one of the last round.
# against, against_model: of a comparison only, the round and the model to compare with. The filters give the other
# side. No against_model: the model of the other side.
# measure, along, split_by, shared: of a chart only. along, split_by: the name of a filter. along can also be "harm".
VIEW = {
    **{"filters": {}, "outcome": {}, "source": None, "against": None, "against_model": None},
    **{"measure": "right", "along": "round", "split_by": "model_id", "shared": True},
}
RUN_FILTERS = ("round", "model_id", "shop_id", "program_sha256", "model_options", "provider")
RESULTS = ("failed", "none", "half", "flawed", "right", "ungraded")  # the worst first. flawed: full, but false or cut
AMOUNTS = ("cost", "wait", "slow_wait")  # US dollars for 1,000 questions, and seconds
UNGRADED = (
    "removed_sentences",
    *AMOUNTS,
)  # the measures that need no grade. The others: right, not_right, harm, each of HARMS
FEWEST, FEW, MOST_LINES = 6, 20, 4  # no line on fewer questions, no percentage on fewer, no chart with more lines
Z = 1.959963984540054  # 95 % of a normal distribution is within Z standard deviations


def open_data(data):
    """The data file ready for the other functions: {runs, answers, cells, rounds, sources}.

    rounds, sources: {key: its line of the data file, with its index}. runs, answers: as rows. The file names a round
    and a source by a number, to be short. Only this function reads these numbers: after it, there are only keys.

    A cell is one model in one shop in one round, asked in one or more series: the unit that a filter keeps or not.
    Its answers are by question, the first series first, then the first try first.
    """
    names, cells = list(data["answers"]), {}
    lines = {
        name: {one["key"]: one | {"index": index} for index, one in enumerate(data[name])}
        for name in ("rounds", "sources")
    }
    round_keys, source_keys = list(lines["rounds"]), list(lines["sources"])
    runs = [
        run | {"round": round_keys[run["round"]], "sources": [source_keys[one] for one in run["sources"]]}
        for run in data["runs"]
    ]
    rows = zip(*data["answers"].values(), strict=True)
    answers = [dict(zip(names, row, strict=True)) | {"index": index} for index, row in enumerate(rows)]
    for answer in answers:
        answer["grades"] = [grade | {"source": source_keys[grade["source"]]} for grade in answer["grades"]]
    for index, run in enumerate(runs):  # from the oldest to the newest in each round
        key = run["round"], run["model_id"], run["shop_id"]
        cell = cells.setdefault(key, {"run": run, "runs": [], "sources": set(), "asked": {}})
        cell["runs"].append(index)
        cell["sources"].update(run["sources"])
    for answer in sorted(answers, key=lambda one: (one["run"], one["attempt"])):
        run = runs[answer["run"]]
        cell = cells[run["round"], run["model_id"], run["shop_id"]]
        cell["asked"].setdefault(answer["question_index"], []).append(answer)
    return {"data": data, "runs": runs, "answers": answers, "cells": list(cells.values()), **lines}


def find_last_round(opened, cells):
    return max((cell["run"]["round"] for cell in cells), key=lambda key: opened["rounds"][key]["index"], default=None)


def keep_cells(opened, view):
    """The cells with the questions that the filters keep, but for the filters on what the answer became."""
    kept = []
    for cell in opened["cells"]:
        if all(is_kept(view["filters"].get(name), cell["run"][name]) for name in RUN_FILTERS):
            kinds = view["filters"].get("question_kind")
            asked = {question: some for question, some in cell["asked"].items() if is_kept(kinds, kind_of(some))}
            if asked:
                kept.append(cell | {"asked": asked})
    return kept


def is_kept(values, value):
    return not values or value in values


def kind_of(answers):
    return answers[0]["question_kind"]


def find_source(opened, view):
    """The source of the grades that the visitor chose, or the one of the last round with grades that the filters keep.

    When this round has several, grades that count go before provisional ones, then the most grades. None: no grade.
    The kind of question has no say: a kind that nobody graded in this round would else bring another grader.
    """
    if view["source"] is not None:
        return view["source"]
    runs = view | {"filters": view["filters"] | {"question_kind": []}}
    cells = [cell for cell in keep_cells(opened, runs) if cell["sources"]]
    if not cells:
        return None
    last = find_last_round(opened, cells)
    counts = {}
    for cell in cells:
        for answer in list_answers_of(cell) if cell["run"]["round"] == last else ():
            for grade in answer["grades"]:
                counts[grade["source"]] = counts.get(grade["source"], 0) + 1

    def order(key):
        source = opened["sources"][key]
        return source["graded_by"] == PROVISIONAL, -counts[key], source["index"]

    return min(counts, key=order) if counts else None


def list_answers_of(cell):
    return [answer for some in cell["asked"].values() for answer in some]


def find_grade(answer, source):
    return next((grade for grade in answer["grades"] if grade["source"] == source), None)


def read_result(answer, source):
    """What the answer became for this source of grades: one of RESULTS."""
    if answer["error"]:
        return "failed"
    grade = find_grade(answer, source)
    if grade is None or grade["right"] is None:
        return "ungraded"
    return "right" if grade["right"] else ("none", "half", "flawed")[grade["answered"]]


def read_harms(answer, source):
    """The faults that a grader named, the worst first. None: nobody read it, or its grader did not name them."""
    grade = find_grade(answer, source)
    if grade is None:
        return [] if answer["error"] else None
    return None if grade["harm"] is None else [harm for harm in HARMS if harm in grade["harm"]]


def passes(answer, view, source):
    """Do the filters on what the answer became keep it?"""
    faults = view["outcome"].get("harm")
    return (
        is_kept(view["outcome"].get("result"), read_result(answer, source))
        and (not faults or any(harm in faults for harm in read_harms(answer, source) or ()))
        and is_kept(view["outcome"].get("removed_sentences"), answer["is_shortened"])
    )


def is_graded_by(cell, source):
    """Did this source grade an answer of this cell? Else a failure there says nothing alone: the others are unknown."""
    return source in cell["sources"]


def make_chart(opened, view):
    """The lines of one measure: {name of the line, points}. A filter on the outcome never changes a total.

    ask: None, "one model" when a point would add two models, "fewer lines" above MOST_LINES. There is then no line.
    source: the one shown. series: how many series of each cell the faults count. round: the only one shown, unless
    the chart is along the rounds. A round and a source are given by their keys.
    """
    view = VIEW | view
    along, split_by, is_graded = (
        view["along"],
        view["split_by"],
        view["measure"] not in UNGRADED or view["along"] == "harm",
    )
    source, cells = find_source(opened, view), keep_cells(opened, view)

    def counts(cell):
        return not is_graded or is_graded_by(cell, source)

    chart = {"ask": None, "source": source, "series": None, "round": None, "lines": []}
    if along != "round" and cells:
        chart["round"] = find_last_round(opened, list(filter(counts, cells)) or cells)
        cells = [cell for cell in cells if cell["run"]["round"] == chart["round"]]
    counted = list(filter(counts, cells))
    chart["series"] = min((len(cell["runs"]) for cell in counted), default=None)
    shared = find_common_questions(counted, split_by) if along == "round" and view["shared"] else None
    lines, models = {}, {}
    for cell in cells:
        for question, answers in cell["asked"].items():
            name = read_name(split_by, cell, answers)
            if shared is not None and counts(cell) and question not in shared[name_group(name, split_by)]:
                continue
            at = None if along == "harm" else read_name(along, cell, answers)
            lines.setdefault(name, {}).setdefault(at, []).append((question, cell, answers))
            models.setdefault((name, at), set()).add(cell["run"]["model_id"])
    if any(len(some) > 1 for some in models.values()):
        return chart | {"ask": "one model"}
    if len(lines) > MOST_LINES:
        return chart | {"ask": "fewer lines"}
    for name, line in lines.items():
        points, before = [], None
        in_order = sorted(line, key=lambda key: opened["rounds"][key]["index"]) if along == "round" else line
        for at in in_order:
            some = line[at]
            for point_at, measure in [(harm, harm) for harm in HARMS] if along == "harm" else [(at, view["measure"])]:
                point = {"at": point_at, "questions": len(some)} | measure_point(
                    some, measure, view, source, chart["series"]
                )
                asked = {question for question, cell, _ in some if counts(cell)}
                is_shown = point["value"] is not None
                point["breaks"] = along == "round" and is_shown and before is not None and asked != before
                before = asked if is_shown else before
                points.append(point)
        chart["lines"].append({"name": name, "points": points})
    return chart


def read_name(name, cell, answers):
    return kind_of(answers) if name == "question_kind" else cell["run"][name]


def name_group(name, split_by):
    """Lines of programs all hold the same questions: each program has its own rounds, and a visitor compares them."""
    return None if split_by == "program_sha256" else name


def find_common_questions(cells, split_by):
    """{line: the questions that it has in each of its rounds}. A round without the line takes no question away."""
    rounds = {}
    for cell in cells:
        for question, answers in cell["asked"].items():
            group = rounds.setdefault(name_group(read_name(split_by, cell, answers), split_by), {})
            group.setdefault(cell["run"]["round"], set()).add(question)
    return {name: set.intersection(*some.values()) for name, some in rounds.items()}


def measure_point(some, measure, view, source, series):
    """value: None when nothing gives it. some: [(question, its cell, its answers), ...]."""
    if measure in AMOUNTS:
        first = [answer for *_, answers in some for answer in answers if answer["attempt"] == 1]
        return measure_amount(first, measure) | {"drawn": len(some) >= FEWEST}
    marks = [judge(cell, answers, measure, view, source, series) for _, cell, answers in some]
    said = [mark for mark in marks if mark is not None]
    return make_share(sum(is_so for is_so, _ in said), len(said)) | {
        "ungraded": len(marks) - len(said),
        "persons": sum(by_person for _, by_person in said),
    }


def measure_amount(first, measure):
    """answers: how many first tries it rests on, in all the series. A failure waits too, and its cost is not whole."""
    if measure == "cost":
        costs = [one["cost_usd"] for one in first if not one["error"] and one["cost_usd"] is not None]
        return {"value": 1000 * mean(costs) if costs else None, "answers": len(costs)}
    waits = [one["wait_seconds"] for one in first]
    if measure == "wait" or len(waits) == 1:
        value = median(waits) if waits else None
    else:
        value = quantiles(waits, n=10, method="inclusive")[-1] if waits else None
    return {"value": value, "answers": len(waits)}


def judge(cell, answers, measure, view, source, series):
    """(is it so for this question?, did a person grade it?), or None when no grade says it.

    The first answer says if it is right and if the program removed a sentence. A fault counts in any answer of the
    first series, because its customer saw it.
    """
    first = answers[0]
    if measure == "removed_sentences":
        return first["is_shortened"] and passes(first, view, source), False
    if not is_graded_by(cell, source):
        return None
    if measure in ("right", "not_right"):
        result = read_result(first, source)
        if result == "ungraded":
            return None
        return (result == "right") == (measure == "right") and passes(first, view, source), is_by_person(first, source)
    looked = [answer for answer in answers if answer["run"] in cell["runs"][:series]]
    harms = [read_harms(answer, source) for answer in looked]
    wanted = HARMS if measure == "harm" else (measure,)
    guilty = [one for one, seen in zip(looked, harms, strict=True) if any(harm in wanted for harm in seen or ())]
    if not guilty and None in harms:
        return None
    by_person = any(is_by_person(answer, source) for answer in looked)
    return any(passes(answer, view, source) for answer in guilty), by_person


def is_by_person(answer, source):
    grade = find_grade(answer, source)
    return grade is not None and grade["graded_by"] == PERSONS


def make_share(seen, total):
    """A share of the questions with the Wilson interval at 95 %: it stays right near 0 and near 1.

    https://www.itl.nist.gov/div898/handbook/prc/section2/prc241.htm
    """
    if not total:
        return {"value": None, "seen": 0, "total": 0, "low": None, "high": None, "text": None, "drawn": False}
    value, square = seen / total, Z * Z / total
    middle, half = value + square / 2, Z * math.sqrt(value * (1 - value) / total + square / (4 * total))
    low, high = max(0.0, (middle - half) / (1 + square)), min(1.0, (middle + half) / (1 + square))
    found = {"value": value, "seen": seen, "total": total, "low": low, "high": high}
    return found | {"text": write_share(seen, total, high), "drawn": total >= FEWEST}


def write_share(seen, total, high):
    if total < FEW:
        return f"{seen} of {total}"
    if seen == 0:
        return f"0 of {total}, up to {math.floor(100 * high + 0.5)} %"
    rounded = math.floor(100 * seen / total + 0.5)
    if rounded == 0:
        return "<1 %"
    return ">99 %" if rounded == 100 and seen < total else f"{rounded} %"


def list_answers(opened, view):
    """The indexes of the answers that all the filters keep, the worst first: each try, in each series."""
    view = VIEW | view
    source = find_source(opened, view)
    kept = [answer for cell in keep_cells(opened, view) for answer in list_answers_of(cell)]
    kept = [answer for answer in kept if passes(answer, view, source)]
    return [answer["index"] for answer in sorted(kept, key=lambda one: rank(one, source))]


def rank(answer, source):
    """To sort from the worst to the best: the worst fault, then the result, then the order of the tables."""
    harms = read_harms(answer, source)
    worst = HARMS.index(harms[0]) if harms else len(HARMS)
    return worst, RESULTS.index(read_result(answer, source)), answer["index"]

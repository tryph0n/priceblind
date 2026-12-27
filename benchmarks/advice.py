"""From figures to an advice: which models pass, which differences are not luck, which model to take for which bill.

These functions know nothing of files or tables. The values come from advice.toml, where each test is a plan: its size,
and its stops, the limits that reject a model.
"""

import bisect
import itertools
import math
from collections import defaultdict

LUCK = 0.05  # a difference that luck alone gives more often than this proves nothing
NEARLY = 1.2  # two bills this close are the same bill: take the faster model


def judge(figures, plan, finished):
    """What the test says of a model: {"stops": {name: {"seen": 1, "holds": True}}, "missing": [...], "passed": True}.

    True: the limit holds. False: it does not. None: too early to say. A fault that is seen stays seen, so a short test
    can reject a model. Only the whole test can let it go on, and `missing` says what it still needs.
    """
    missing = find_missing(figures, plan, finished)
    stops = {}
    for name, stop in plan["stops"].items():
        seen, faults, asked = count_faults(figures, stop)
        size = size_of(stop, plan)
        allowed = stop["at_most"] if "at_most" in stop else size - stop["at_least"]
        # More questions or more runs give more chances to a fault: such a test can only break a limit of zero.
        fits = asked <= size and figures["runs"] <= plan["runs"]
        rejected = faults > allowed and (fits or allowed == 0)
        stops[name] = {"seen": seen, "holds": False if rejected else None if missing else True}
    holds = {stop["holds"] for stop in stops.values()}
    return {"stops": stops, "missing": missing, "passed": False if False in holds else None if missing else True}


def count_faults(figures, stop):
    """What a stop is about: the number to show, the faults that it counts, and among how many."""
    if "harms" in stop:
        bad = len(set().union(*(figures["faults"][harm] for harm in stop["harms"])))
        return bad, bad, figures["questions"]
    if "over_seconds" in stop:
        waits = [seconds for kind, seconds in figures["waits"] if kind not in stop.get("without", ())]
        late = sum(seconds > stop["over_seconds"] for seconds in waits)
        return late, late, len(waits)
    return figures["first_right"], figures["first_not_right"], figures["questions"]


def size_of(stop, plan):
    """Among how many questions, or answers for a wait, a stop counts in the whole test."""
    if "over_seconds" not in stop:
        return plan["questions"]
    return plan["runs"] * (plan["questions"] - sum(plan["kinds"][kind] for kind in stop.get("without", ())))


def find_missing(figures, plan, finished):
    """What the test still needs before it can let a model go on. Empty: this is the whole test, and it is graded."""
    parts = [
        ("questions", figures["questions"], plan["questions"]),
        *(
            (f'questions of the kind "{kind}"', figures["kinds"][kind], count)
            for kind, count in plan.get("kinds", {}).items()
        ),
        ("runs", figures["runs"], plan["runs"]),
        ("answers graded", figures["graded"], figures["to_read"]),
    ]
    missing = [f"{what}: {seen} of {needed}" for what, seen, needed in parts if seen != needed]
    return missing if finished else [*missing, "a run is not finished"]


def sign_test(wins, losses):
    """How often luck alone gives a split at least this unequal, on one side or the other (exact, two-sided)."""
    total = wins + losses
    tail = sum(math.comb(total, k) for k in range(max(wins, losses), total + 1))
    return min(1.0, 2 * tail / 2**total)


def compare(tested):
    """The differences that luck does not explain: {(better, worse): [(measure, wins, losses), ...]}.

    The unit is the question, not the answer: the runs ask the same questions, so they are not new proofs. Many pairs
    give more chances to luck: Holm's method corrects it, for each measure.
    """
    shown = defaultdict(list)
    measures = {
        "right": lambda figures, question: figures["rights"][question],
        "steady": lambda figures, question: figures["rights"][question] == figures["runs"],
    }
    for measure, value in measures.items():
        splits = []
        for pair in itertools.combinations(tested, 2):
            first, second = (tested[name] for name in pair)
            points = [(value(first, question), value(second, question)) for question in first["rights"]]
            wins, losses = sum(one > other for one, other in points), sum(one < other for one, other in points)
            splits.append((wins, losses, pair) if wins >= losses else (losses, wins, pair[::-1]))
        splits.sort(key=lambda split: sign_test(*split[:2]))
        for place, (wins, losses, pair) in enumerate(splits):
            if sign_test(wins, losses) * (len(splits) - place) > LUCK:
                break
            shown[pair].append((measure, wins, losses))
    return dict(shown)


def advise(passing, bills, shown, ranges):
    """For each range of bills, the models to take, and those that cost more for nothing that the test shows.

    passing: the figures of the models that pass every limit. bills: euros a month. Return, for each range,
    {"take": [(name, the cheaper one that it beats, or None)], "leave": [(name, the one to keep instead)]}.
    """

    def beats(first, second):
        return (first, second) in shown and (second, first) not in shown

    def place(name):
        return bisect.bisect(ranges, bills[name])

    def same_bill(name, cheaper):
        return place(name) == place(cheaper) and bills[name] <= bills[cheaper] * NEARLY

    result = [{"take": [], "leave": []} for _ in range(len(ranges) + 1)]
    rest, last = sorted(passing, key=bills.get), None
    while better := [name for name in rest if last is None or beats(name, last)]:
        same = [name for name in better if same_bill(name, better[0])]
        unbeaten = [name for name in same if not any(beats(other, name) for other in same)]
        pick = min(unbeaten or same, key=lambda name: passing[name]["usual_wait"])
        result[place(pick)]["take"].append((pick, last))
        for name in rest:
            if name != pick and bills[name] <= bills[pick]:
                result[place(name)]["leave"].append((name, pick if name in same else last))
        rest, last = [name for name in rest if bills[name] > bills[pick]], pick
    for name in rest:
        result[place(name)]["leave"].append((name, last))
    return result

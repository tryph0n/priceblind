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


def judge(figures, plan, finished, to_confirm=0):
    """What the test says of a model: {"stops": {name: {"seen": 1, "holds": True}}, "missing": [...], "passed": True}.

    True: the limit holds. False: it does not. None: too early to say. A fault that is seen stays seen, so a short test
    can reject a model. Only the whole test can let it go on, and `missing` says what it still needs.
    to_confirm: how many first answers a person must still read, because the right ones are near their limit. The count
    of right answers says nothing before.
    """
    missing = find_missing(figures, plan, finished)
    if to_confirm:
        missing.append(f"first answers to be read by a person, because the count is near its limit: {to_confirm}")
    stops = {}
    for name, stop in plan["stops"].items():
        seen, faults, asked = count_faults(figures, stop)
        size = size_of(stop, plan)
        allowed = stop["at_most"] if "at_most" in stop else size - stop["at_least"]
        # More questions or more runs give more chances to a fault: such a test can only break a limit of zero.
        fits = asked <= size and figures["runs"] <= plan["runs"]
        rejected = faults > allowed and (fits or allowed == 0) and not (to_confirm and "at_least" in stop)
        stops[name] = {"seen": seen, "holds": False if rejected else None if missing else True}
    holds = {stop["holds"] for stop in stops.values()}
    return {"stops": stops, "missing": missing, "passed": False if False in holds else None if missing else True}


def is_near_the_limit(figures, plan):
    """Can the right answers end within `near_the_limit` of their limit? An answer without a grade can be either."""
    near = plan["graders"]["near_the_limit"]
    lowest, highest = figures["first_not_right"], figures["questions"] - figures["first_right"]
    limits = [plan["questions"] - stop["at_least"] for stop in plan["stops"].values() if "at_least" in stop]
    return any(lowest <= limit + near and highest >= limit - near for limit in limits)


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


def at_least(seen, total):
    """The lowest real share that these counts leave possible, with a risk of LUCK (exact, one-sided).

    It is the limit of Clopper and Pearson. The highest one is 1 less the lowest share of the others:
    1 - at_least(total - seen, total).
    """

    def reaches(share):
        """How often luck gives this count or a higher one, when the real share is this one."""
        return sum(math.comb(total, k) * share**k * (1 - share) ** (total - k) for k in range(seen, total + 1))

    low, high = 0.0, 1.0
    for _ in range(50):  # each step halves the interval: a float holds no more digits
        middle = (low + high) / 2
        low, high = (middle, high) if reaches(middle) < LUCK else (low, middle)
    return low


def decide_filter(faults, finished):
    """The line of the decision on the filter that applies, from 1 to 4: see advice.toml. None: too early to say.

    faults: the questions with each fault, by `count_rules` of figures.py, for the voting models together.
    """
    false = len(faults["shown"])
    if false > 1:
        return 1
    if not finished:
        return None
    if false:
        return 2
    too_strict = has_clearly_more(faults["lost"], faults["written"], LUCK)
    return 3 if too_strict and len(faults["written"]) <= 1 else 4


def has_clearly_more(first, second, luck):
    """Has the first of these two sets of questions more of them than the other, and not by luck?"""
    wins, losses = len(first - second), len(second - first)
    return wins > losses and sign_test(wins, losses) < luck


def decide_tags(blind, tags, rule):
    """What becomes of the tags for one model: "rejected", "built" or "hidden". See advice.toml.

    blind, tags: the questions with each fault, and those with a complete answer, by `count_prices` of figures.py.
    """
    if any(len(tags[fault]) - len(blind[fault]) >= limit for fault, limit in rule["more_faults"].items()):
        return "rejected"
    return "built" if has_clearly_more(tags["complete"], blind["complete"], rule["luck"]) else "hidden"


def decide_tags_together(decisions):
    """The same for the models that vote. None: too early to say. One that rejects is enough."""
    if "rejected" in decisions:
        return "rejected"
    if None in decisions:
        return None
    return "built" if "built" in decisions else "hidden"


def decide_hiding(blind, given, rule):
    """What the pages may say of hiding the prices, for one model: "helps", "costs" or "neither". See advice.toml."""
    if any(has_clearly_more(given[fault], blind[fault], rule["luck_of_a_fault"]) for fault in rule["faults"]):
        return "helps"
    return "costs" if has_clearly_more(given["complete"], blind["complete"], rule["luck"]) else "neither"


def judge_graders(found, rule, is_corrected):
    """What the counts of trust.py let the two AI graders decide. See the table `graders` of advice.toml.

    Give the limits that fail in `failed`: "rules", "others", "right", or the name of a grader with too many false
    alarms. to_correct: the one correction can still repair them. refused: "rules", "others" or "right", what a person
    reads in place of the graders.
    """
    missed = [block for block, faults in found["missed"].items() if len(faults) > rule["missed_at_most"]]
    differ = ["right"] if len(found["differ"]) > rule["differ_at_most"] else []
    hasty = [name for name, flags in found["flagged"].items() if len(flags) * rule["flags_one_in"] > found["clean"]]
    failed = [*missed, *differ, *hasty]
    if len(hasty) > 1 or (hasty and is_corrected):
        return {"failed": failed, "to_correct": False, "refused": [*found["missed"], "right"]}
    to_correct = bool(failed) and not is_corrected
    return {"failed": failed, "to_correct": to_correct, "refused": [] if to_correct else failed}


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

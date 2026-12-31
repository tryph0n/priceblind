"""The decision on hiding the prices, from the runs of the three ways to give them. Guide: benchmarks/README.md

Nothing here enters the figures of a model, which come from the runs of the program alone.
"""

from benchmarks import advice, basis, figures, logs, ways, withdrawals
from benchmarks.shops import ON_RULES

CONFIRMED = {"built", "costs"}  # the words of advice.py that need a person to read all the screens of the two ways
# What the three runs must share, so that they differ by the prices only.
SAME = [name for name in (*basis.SAME_TEST, *basis.SAME_MODEL) if name != "way_sha256"]


def load(folder):
    """The runs of the two other ways, in all the series: {way: ([(run, answers), ...], the withdrawn ones)}."""
    found = {}
    for way in (ways.GIVEN, ways.TAGS):
        place = ways.locate(folder, way)
        runs = logs.without_copies(logs.read_others(place, []))
        found[way] = runs, withdrawals.load(place, runs)
    return found


def judge(test, counted, decided, plan, present):
    """What the models of this test say of hiding the prices. None: no other way was asked to any of them.

    test: what grade.py knows of each model. counted: the runs that count of each way, {way: [(run, answers), ...]},
    with the keys of today. decided: the grades that count, see `Grades` of final.py.
    Return {"models": [see `judge_model`, or None when no other way was asked to this one], "together": the decision on
    the tags or None, "why_not": [...]}.
    """
    judged = [judge_model(found["runs"][0], counted, decided, plan, present, found["waiting"]) for found in test]
    if not any(judged):
        return None
    decisions, why_not, versions = [], [], set()
    for name in plan["prices"]["voters"]:
        mine = [model for found, model in zip(test, judged, strict=True) if model and found["runs"][0]["model"] == name]
        versions |= {model["runs"][ways.TAGS]["way_sha256"] for model in mine if ways.TAGS in model["runs"]}
        decisions.append(mine[0]["tags"] if len(mine) == 1 else None)
        if decisions[-1] is None:
            reasons = {0: "no other way was asked in these series", 1: "no decision yet"}
            why_not.append(f"{name}: {reasons.get(len(mine), 'asked with more than one set of options')}")
    if len(versions) > 1:  # two versions of the tags are two ways
        decisions = [None]
        why_not.append("ways.py changed between the runs of `tags` of these models")
    return {"models": judged, "together": advice.decide_tags_together(decisions), "why_not": why_not}


def list_runs(judged):
    """The runs that the decision rests on. judged: from `judge`."""
    return [run for model in judged["models"] if model for run in model["runs"].values()]


def judge_model(run, counted, decided, plan, present, waiting=()):
    """The first run of each way decides: another one, chosen after its result, would prove nothing.
    A repeat is not one.

    waiting: why no decision can be given yet, see `why_wait` of confirm.py, which needs `to_confirm` first.
    Return {"runs": {way: run}, "counts": {way: see `count_prices`}, "mistakes": {way: see `list_mistakes`},
    "problems": {way: why it decides nothing}, "tags", "hiding": the words of advice.py, or None, "to_confirm": the
    answers that a person must read before a decision that is in `CONFIRMED`}.
    """
    first = {}
    for way, every in counted.items():
        runs, _ = basis.split_repeats(every)  # a repeat is never the first run
        if same := [found for found in runs if all(found[0].get(name) == run.get(name) for name in SAME)]:
            first[way] = min(same, key=logs.by_start)
    if first.keys() <= {ways.BLIND}:
        return None
    counts, before = (
        {way: figures.count_prices(answers, find) for way, (_, answers) in first.items()}
        for find in (decided.find, decided.find_before)
    )
    problems = {way: ["no run"] for way in ways.WAYS} | {
        way: [
            *basis.find_doubts(*found, plan, present),
            *basis.find_decision_doubts([found[0]], plan, "prices"),
            *find_missing(counts[way], plan),
        ]
        for way, found in first.items()
    }

    to_confirm = []

    def decide(way, by, rule):
        if problems[ways.BLIND] or problems[way]:
            return None
        now, then = (by(seen[ways.BLIND], seen[way], plan["prices"][rule]) for seen in (counts, before))
        both = [*first[ways.BLIND][1], *first[way][1]]
        unread = [answer for answer in figures.keep_compared(both) if answer["screen"] and decided.is_unread(answer)]
        if CONFIRMED & {now, then}:
            to_confirm.extend(unread)
        problems[way] += waiting
        return None if waiting else now

    return {
        "runs": {way: first[way][0] for way in ways.WAYS if way in first},
        "counts": counts,
        "mistakes": {way: figures.list_mistakes(answers, decided.find) for way, (_, answers) in first.items()},
        "problems": problems,
        "tags": decide(ways.TAGS, advice.decide_tags, "tags"),
        "hiding": decide(ways.GIVEN, advice.decide_hiding, "hiding"),
        "to_confirm": to_confirm,
    }


def find_missing(counts, plan):
    needed = plan["questions"] - plan.get("kinds", {}).get(ON_RULES, 0)
    parts = [("answers", counts["answers"], needed), ("answers graded", counts["read"], counts["to_read"])]
    return [f"{what}: {seen} of {total}" for what, seen, total in parts if seen != total]

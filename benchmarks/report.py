"""Prints what grade.py found: for each shop, the verdicts, the figures and the advice, as Markdown.

What a test asks and what its verdict means come from its plan, in advice.toml: no text here says it a second time.
"""

import calendar
import itertools
import json
from datetime import date

from benchmarks import advice, basis

MONTHS = {True: 6, False: 3}  # how long a result holds: does the name of the model always give the same version?
HOLDS = {True: "holds", False: "FAILS", None: "cannot say yet"}
BETTER = {"right": "more often right", "steady": "right each time"}


def print_test(test, plan, month):
    """test: what is known of each model in one shop, with the same program on the same machine."""
    run = test[0]["runs"][0]
    days = sorted({run["started_at"][:10] for found in test for run in found["runs"]})
    prices = sorted({found["prices_seen_on"] for found in test})
    print(f"## {run['shop_id']}: {run['questions']} questions, {run['shop_products']} products, {run['shop_language']}")
    print(f"\n{plan['title']}")
    print(f"Limits of {plan['decided']}, for {plan['questions']} questions asked {plan['runs']} times.")
    print(f"Program {run['program_commit'] or 'without a commit'}, from {run['deployment']['country']}.")
    print(f"Asked: {', '.join(days)}. Prices without tax, read on {', '.join(prices)}.")
    print("\n".join([*basis.list_changes(run), ""]))
    for found in test:
        for mark in found["marks"]:
            print(f"- MARKED, not to be published: {mark}")
        for one in found["runs"]:
            if not one["finished"]:
                print(f"- NOT FINISHED: {', '.join([one['series'], one['label'], *one['stops'][-1:]])}")
        if found["again"]:
            print(f"- NOT COUNTED, {found['label']} by the same program: {', '.join(found['again'])}")
        if found["variants"]:
            names = ", ".join(found["variants"])
            print(f"- Other tests (another program, options or machine), {found['label']}: {names}")
    print()
    answered = {name_of(found, test): found for found in test if found["figures"]}
    print_table(
        ["Verdict", *(f"{stop['title']}{say_limit(stop, plan)}" for stop in plan["stops"].values())],
        {
            name: [
                say_verdict(found["verdict"], plan),
                *(say_stop(stop, found["verdict"]["refused"]) for stop in found["verdict"]["stops"].values()),
            ]
            for name, found in answered.items()
        },
    )
    print("Reported, without a limit:\n")
    print_table(
        [
            *("Answers graded", "Questions with a small false fact", "Right each time", "No answer", "Usual wait"),
            *("Calls + searches", *(f"{count:,} conversations a month" for count in month["conversations"])),
        ],
        {name: [*describe(found), *map(euros, found["bills"].values())] for name, found in answered.items()},
    )
    for name, found in answered.items():
        print_faults(name, found)
    print_advice(answered, plan, month)


def say_limit(stop, plan):
    """The limit as the verdict counts it, like ": at most 1 of 60 questions"."""
    over = f" over {stop['over_seconds']} s" if "over_seconds" in stop else ""
    limit = f"at most {stop['at_most']}" if "at_most" in stop else f"at least {stop['at_least']}"
    return f"{over}: {limit} of {advice.size_of(stop, plan)} {'answers' if over else 'questions'}"


def say_stop(stop, refused):
    return str(stop["seen"]) if refused else f"{stop['seen']}, {HOLDS[stop['holds']]}"


def say_verdict(verdict, plan):
    if verdict["refused"]:
        return "no verdict"
    return {True: plan["passed"], False: "rejected", None: "cannot say yet"}[verdict["passed"]]


def name_of(found, test):
    """The label, and what tells two rows with the same label apart: other options, another machine that serves it..."""
    run, same = found["runs"][0], [other["runs"][0] for other in test if other["label"] == found["label"]]
    differ = [name for name in basis.SAME_MODEL if any(other[name] != run[name] for other in same)]
    return ", ".join([found["label"], *(f"{basis.SAME_MODEL[name]} {json.dumps(run[name])}" for name in differ)])


def print_table(titles, rows):
    print(f"| | {' | '.join(titles)} |\n|{' --- |' * (len(titles) + 1)}")
    for name, cells in rows.items():
        print(f"| {name} | {' | '.join(cells)} |")
    print()


def describe(found):
    seen = found["figures"]
    whole = found["finished"] and seen["graded"] == seen["to_read"]
    return [
        f"{seen['graded']} of {seen['to_read']}",
        str(len(seen["faults"]["other"])),
        f"{seen['steady']} of {seen['questions']}" if whole and seen["runs"] > 1 else "-",
        f"{sum(seen['no_answer'].values())} of {seen['answers']}",
        f"{seen['usual_wait']:.1f} s",
        f"{seen['calls']:.1f} + {seen['searches']:.1f}",
    ]


def print_faults(name, found):
    for error, count in found["figures"]["no_answer"].items():
        print(f"- {name}, no answer ({count}): {error}")
    if cut := found["figures"]["cut"]:
        print(f"- {name}, cut before the end ({cut}): the limit of tokens in models.toml is too low")
    for code, grade in found["mistakes"].items():
        print(f"- {name}, {code}, {grade['harm']}: {grade['note'] or 'no note'}")


def euros(amount):
    return "not known" if amount is None else f"{amount:.2f} €" if amount < 10 else f"{amount:.0f} €"


def print_advice(answered, plan, month):
    for name, found in answered.items():
        verdict = found["verdict"]
        if verdict["refused"]:
            print(f"- {name}, no verdict: {'; '.join(verdict['refused'])}")
        if verdict["passed"] is None and verdict["missing"]:
            print(f"- {name}, cannot say yet: {'; '.join(verdict['missing'])}")
        if found["apart"]:
            print(f"- {basis.recall(name, found['apart'])}")
    passing = {name: found["figures"] for name, found in answered.items() if found["verdict"]["passed"]}
    if not passing:
        print("\nAdvice: none. No model holds every limit of the whole test.\n")
        return
    shown, ranges = advice.compare(passing), month["ranges"]
    between = [f"{low} to {high} €" for low, high in itertools.pairwise(ranges)]
    titles = [f"Under {ranges[0]} €", *between, f"Over {ranges[-1]} €"]
    print(f"\nThese models {plan['passed']}: {', '.join(passing)}.")
    for count in month["conversations"]:
        bills = {name: answered[name]["bills"][count] for name in passing}
        print(f"\nThe cheapest of them for {count:,} conversations a month, by the bill of the AI:\n")
        for title, place in zip(titles, advice.advise(passing, bills, shown, ranges), strict=True):
            print(f"- {title}: {' '.join(say_range(place, bills, shown, answered))}")
    print("\nNo mistake seen does not prove that there is never one. This holds for this shop only, until the date")
    print("above, or until the model, its price or the program changes.")
    print(f"Runs: {', '.join(run['run_id'] for name in passing for run in answered[name]['runs'])}\n")


def say_range(place, bills, shown, answered):
    if not place["take"]:
        yield "none." if place["leave"] else "none, no model that holds the limits costs that."
    for name, cheaper in place["take"]:
        yield f"**{name}**, {euros(bills[name])}, a result valid until {end_of_result(answered[name])}."
        if cheaper:
            splits = [
                f"{BETTER[measure]} on {wins} questions, less on {losses}"
                for measure, wins, losses in shown[name, cheaper]
            ]
            yield f"Better than {cheaper}: {'; '.join(splits)}."
    for name, kept in place["leave"]:
        waits = [f"{answered[one]['figures']['usual_wait']:.1f} s" for one in (name, kept)]
        proof = (
            f"shows that {kept} is better" if (kept, name) in shown else f"does not show that it is better than {kept}"
        )
        yield f"{name} costs {euros(bills[name])}, and the test {proof}. Usual wait: {waits[0]}, against {waits[1]}."


def end_of_result(found):
    day = date.fromisoformat(found["tested_on"])
    months = day.month - 1 + MONTHS[bool(found["block"] and found["block"].get("pinned"))]
    year, month = day.year + months // 12, months % 12 + 1
    return date(year, month, min(day.day, calendar.monthrange(year, month)[1])).isoformat()

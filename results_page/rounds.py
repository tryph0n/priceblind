"""Puts the runs of the tables together in rounds, and says who graded each round.

Neither depends on what a visitor filters, so the build does it once and the page only reads the result.
"""

from benchmarks.basis import SAME_MODEL
from benchmarks.final import GRADERS, PERSONS
from benchmarks.stop import Stop

# Two runs of one model in one shop are the same test when these are the same, and the model that answered.
SAME_TEST = (*SAME_MODEL, "shop_sha256", "questions_sha256")
# Who gave the grades of a round under one rule. BOTH is the whole test of benchmarks/final.py: the AI graders read each
# answer, and persons those that are flagged or drawn. It is one total, because the answers that persons read are not
# like the rest.
BOTH, PROVISIONAL = "both", "provisional"


def make_rounds(runs):
    """Give each run its round: [[run, ...], ...], the oldest round first.

    runs: each with `served`, see `list_served`, and its JSON as the tables write it, with sorted names.

    A round is the runs of one program, for all their shops and models. The program is the hash of its code and not its
    commit: a change of the documents makes a commit and no other program. A series that asks a model in a shop in
    another way than the round did begins a new round, with all its runs: the round that it leaves is over.
    """
    runs, rounds, last = sorted(runs, key=by_start), [], {}
    series = {}
    for run in runs:
        series.setdefault((run["program_sha256"], run["series"]), []).append(run)
    for (program, _), some in series.items():
        round_runs = last.get(program)
        if round_runs is None or any(is_another_test(run, round_runs) for run in some):
            rounds.append(round_runs := [])
        for run in some:
            if is_another_test(run, round_runs):
                rounds.append(round_runs := [])
            round_runs.append(run)
        last[program] = round_runs
    return sorted(
        (sorted(round_runs, key=by_start) for round_runs in rounds), key=lambda round_runs: by_start(round_runs[0])
    )


def by_start(run):
    return run["started_at"], run["run_id"]


def is_another_test(run, round_runs):
    """Does this round hold the same model in the same shop, asked in another way?"""
    same = [one for one in round_runs if (one["model_id"], one["shop_id"]) == (run["model_id"], run["shop_id"])]
    return any(describe_test(one) != describe_test(run) or is_served_by_another(one, run) for one in same)


def describe_test(run):
    return [run[name] for name in SAME_TEST]


def is_served_by_another(one, other):
    """A provider that names no model says nothing, so it is no change."""
    return bool(one["served"] and other["served"] and one["served"] != other["served"])


def list_served(answers):
    """The models that the provider named in its replies, for one run."""
    return sorted({answer["model_served"] for answer in answers if answer["model_served"]})


def why_left_out(run):
    """Why no figure counts this run, as in benchmarks/README.md, or None."""
    if run["withdrawn_on"]:
        return f"It was withdrawn on {write_date(run['withdrawn_on'])}: {run['withdrawn_reason']}"
    if not run["finished"]:
        return "It stopped before its last question"
    if run["mark"]:
        return f"Its program cannot be found again: {run['mark']}"
    return None


def write_date(day):
    return f"{day.day} {day:%B %Y}"


def find_final_sources(answers):
    """Who gave the grades that count in one round, under each rule: {hash of the rule: who}. answers: of all its runs.

    The whole round decides, before any filter. Persons read only some of the answers of the whole test, so a model, a
    shop or a series can have none of their grades: it still has the same source as the others. Only final.py gives a
    grade of the AI graders that counts, so grades of both under one rule are always its work.
    """
    graders = {}
    for answer in answers:
        if answer["final_answered"] is None:
            continue
        if answer["final_by"] not in (PERSONS, GRADERS):
            raise Stop(
                f"The run {answer['run_id']} has a grade that counts, by {answer['final_by']}. Nobody can say who gave"
                " it: make the tables again with python -m benchmarks.history"
            )
        graders.setdefault(answer["final_rule_sha256"], set()).add(answer["final_by"])
    return {rule: BOTH if len(graded_by) > 1 else min(graded_by) for rule, graded_by in graders.items()}

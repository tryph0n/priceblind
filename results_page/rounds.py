"""Puts the runs of the tables together in rounds, and says who graded each round.

Neither depends on what a visitor filters, so the build does it once and the page only reads the result.
"""

from benchmarks.basis import SAME_MODEL
from benchmarks.final import GRADERS, PERSONS
from benchmarks.stop import Stop
from results_page.efforts import read_effort

# Two runs of one model in one shop are the same test when these are the same, and the model that answered.
SAME_TEST = (*SAME_MODEL, "shop_sha256", "questions_sha256")
# Who gave the grades of a round under one rule. BOTH is the whole test of benchmarks/final.py: the AI graders read each
# answer, and persons those that are flagged or drawn. It is one total, because the answers that persons read are not
# like the rest.
BOTH, PROVISIONAL = "both", "provisional"


def make_rounds(runs):
    """Give each run its round: [[run, ...], ...], the oldest round first.

    runs: each with `served`, see `list_served`, and its JSON as the tables write it, with sorted names.

    A round is the runs of one program and one number of repeat (`repeat`, 0 for the round itself), for all their shops
    and models. The program is the hash of its code and not its commit: a change of the documents makes a commit and no
    other program. A repeat is a round of its own, also on the day of its round and while the series overlap: it must
    not count as more series of its round. Each effort of a model has a round of its own too, also when they are asked
    in turn, or in one series: a figure of a round has one line for each model, so it would else mix them. The runs of
    another model stay with the first effort. A series that asks a model in a shop in another way than the round did
    begins a new round, with all its runs: the round that it leaves is over.
    """
    runs, rounds, last = sorted(runs, key=by_start), [], {}
    series, efforts = {}, {}
    for run in runs:
        kind = find_round_kind(run)
        known = efforts.setdefault((kind, run["model_id"]), {})
        place = known.setdefault(read_effort(run), len(known))
        series.setdefault(((kind, place), run["series"]), []).append(run)
    for (kind, _), some in series.items():
        round_runs = last.get(kind)
        if round_runs is None or any(is_another_test(run, round_runs) for run in some):
            rounds.append(round_runs := [])
        for run in some:
            if is_another_test(run, round_runs):
                rounds.append(round_runs := [])
            round_runs.append(run)
        last[kind] = round_runs
    return sorted(
        (sorted(round_runs, key=by_start) for round_runs in rounds), key=lambda round_runs: by_start(round_runs[0])
    )


def find_round_kind(run):
    """What the runs of a round share: (the hash of the program, the number of repeat)."""
    return run["program_sha256"], run["repeat"]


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


# What can change for a model between two rounds, each with its short word for the chart. Together they hold all that
# begins a new round (SAME_TEST, and `served`), but the questions, which the page counts with its pairs of questions,
# and the effort, which the page reads from the runs: a model has one in each round, so it needs no entry for each shop.
# They also hold the prices and who graded, which begin none.
WORDS = ("program", "api", "options", "provider", "asked", "serves", "catalogue", "prices", "rule", "graders")
# The prices of a run, each with its word: the start of the name of its column.
PRICES = (("input", "in"), ("output", "out"), ("cache_read", "cache read"), ("cache_write", "cache write"))


def find_changes(runs, sources):
    """What changed for each model in each round, one entry for each model and each round that asked it.

    runs, sources: as `make_data` of data.py writes them. For each shop of the round and each word, the value now is
    compared with the last earlier value that this model had in this shop, also from a round before the last one when
    the value was empty there (no grade, no model named). It is a change only when both exist and differ: a model with
    no earlier value in a shop has no change there, because it was not asked the same thing before.
    When each shop of the round that was asked before gives the same change, there is one change with no shop; else one
    for each shop concerned: a shop with no grade before has no change of rule, also when the others have one.
    `since`: the last earlier round that asked this model, None for its first.
    A repeat is compared with the rounds before it, but nothing is compared with a repeat: the next round would else
    show a change, of grader for example, that comes only from the repeat.
    """
    asked = {}
    for run in runs:
        asked.setdefault((run["round"], run["model_id"]), []).append(run)
    changes, known, last = [], {}, {}
    for (number, model), some in sorted(asked.items()):
        of_shop = {}
        for run in some:
            of_shop.setdefault(run["shop_id"], []).append(run)
        now = {shop: describe_state(runs_of_shop, sources) for shop, runs_of_shop in of_shop.items()}
        changed = [change for word in WORDS for change in list_changed(word, model, now, known)]
        changes.append({"round": number, "model_id": model, "since": last.get(model), "changed": changed})
        if some[0]["repeat"]:
            continue
        last[model] = number
        for shop, state in now.items():
            known.setdefault((model, shop), {}).update({word: value for word, value in state.items() if value})
    return changes


def describe_state(runs, sources):
    """{word: its value as text, or None} for one model in one shop in one round. Two values: one text, with `; `."""
    held = [sources[index] for run in runs for index in run["sources"]]
    final = [one for one in held if one["graded_by"] != PROVISIONAL]
    return {
        "program": join(run["program_sha256"] for run in runs),
        "api": join(run["api"] for run in runs),
        "options": join(
            join_parts(
                run["other_options"],
                run["timeout"] and f"timeout {run['timeout']:g} s",
                run["serving"] and f"serving {run['serving']}",
            )
            for run in runs
        ),
        "provider": join(join_parts(run["provider"], run["host"]) for run in runs),
        "asked": join(run["model_asked"] for run in runs),
        "serves": join(name for run in runs for name in run["served"]),
        "catalogue": join(run["shop_sha256"] for run in runs),
        "prices": join(
            join_parts(
                *(
                    f"{run[f'{name}_usd_per_mtok']} {word}"
                    for name, word in PRICES
                    if run[f"{name}_usd_per_mtok"] is not None
                )
            )
            for run in runs
        ),
        "rule": join(one["rule_sha256"] for one in final),
        "graders": join(join_parts(one["graded_by"], one["grader"]) for one in final or held),
    }


def join_parts(*parts):
    """The parts that exist, in one text."""
    return ", ".join(str(part) for part in parts if part)


def join(values):
    """The values that exist, each once, in one text, or None when there is none."""
    return "; ".join(sorted({value for value in values if value})) or None


def list_changed(word, model, now, known):
    """The changes of one word for one model: one with no shop when each shop that was asked before has the same."""
    before = {shop: known[model, shop].get(word) for shop in now if (model, shop) in known}
    moved = {shop: (value, now[shop][word]) for shop, value in before.items() if value and now[shop][word]}
    moved = {shop: values for shop, values in moved.items() if values[0] != values[1]}
    if moved and len(moved) == len(before) and len(set(moved.values())) == 1:
        return [
            {"word": word, "shop_id": None} | dict(zip(("before", "after"), next(iter(moved.values())), strict=True))
        ]
    return [
        {"word": word, "shop_id": shop} | dict(zip(("before", "after"), values, strict=True))
        for shop, values in sorted(moved.items())
    ]

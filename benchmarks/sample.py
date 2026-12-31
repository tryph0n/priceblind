"""Gives the sample of real screens to the person whose grades say how far to trust the two AI graders.

uv run --group bench python -m benchmarks.sample SERIES ...

It asks no model. One screen for each question of the first test, as many of each model, from the first run of the
blind way of each model. The number in the table `graders` of advice.toml draws them, and it is there before the first
answer: nobody can choose screens that suit the graders.

The first grade that this person gives to a screen counts for the graders. Only their replies on the planted answers can
exist before the end of this sample: see graders.py.
"""

import argparse
import hashlib
import itertools

from benchmarks import basis, logs, reading, sheet, shops, ways, withdrawals
from benchmarks.stop import Stop, whole_path

READER = "reader-1"  # the person who reads the sample, then the list that the graders leave


def main():
    given = read_command()
    try:
        plan, _ = basis.load_plan()
        screens = load(given.data, given.series, shops.ShopFolder(shops.GARDEN), plan)
        left = list_left(given.data, screens)
        print(f"{len(left)} of {len(screens)} screens left")
        if left and reading.read_one_by_one(screens, given.data / "grades", READER):
            print("The sample is graded. The graders can go on")
        elif left:
            print("What you graded is kept. The same command goes on")
    except Stop as problem:
        raise SystemExit(str(problem)) from None


def read_command():
    parser = argparse.ArgumentParser(prog="python -m benchmarks.sample", description=__doc__.partition("\n")[0])
    parser.add_argument("series", nargs="+", help="names given to benchmarks.run, with the first run of each model")
    parser.add_argument("--data", type=whole_path, default=logs.DATA, help=f"runs and grades: {logs.DATA} by default")
    return parser.parse_args()


def load(data, series, folder, plan):
    """The screens of the sample, by code, in the order in which the person reads them."""
    if "graders" not in plan:
        raise Stop(f"{basis.RULES} has no table first_test.graders: it says which screens to draw")
    rule, present = plan["graders"], {folder.id: {line["question"]: line for line in folder.questions}}
    if len(folder.questions) != plan["questions"]:
        raise Stop(f"The shop has {len(folder.questions)} questions, and the test {plan['questions']}")
    runs = find_first_runs(data / "runs", series, plan, present)
    logs.use_present_keys(runs, present)
    shown = {
        run["model"]: {answer["question_id"]: answer for answer in answers if answer["screen"]} for run, answers in runs
    }
    return draw(rule["sample"], rule["models"], folder.questions, shown)


def find_first_runs(place, series, plan, present):
    """The first run of each model of the sample, blind. Stop when one is not the first or cannot count.

    present: the shop of the sample and its questions, as `find_doubts` of basis.py takes them.
    """
    folders = [place / name for name in dict.fromkeys(series)]
    # A series can hold the other ways to give the prices only. It is no mistake to give it, and it is not drawn from.
    asked = [found for one in folders for found in logs.find_series(ways.list_places(place), one.name)]
    asked = [found for found in asked if found[0]["way"] == ways.BLIND]
    every = logs.without_copies([*asked, *logs.read_others(place, folders)])
    counted = withdrawals.leave_out(every, withdrawals.load(place, every))
    mine = {run["run_id"] for run, _ in asked}
    given = [found for found in counted if found[0]["run_id"] in mine and found[0]["shop_id"] in present]
    others = [found for found in counted if found[0]["run_id"] not in mine]
    # The sample comes from the round: a repeat neither changes it nor stops it.
    repeated = {found[0]["model"] for found in given if is_repeat(found[0])}
    given = [found for found in given if not is_repeat(found[0])]
    firsts = []
    for model in plan["graders"]["models"]:
        same = [found for found in given if found[0]["model"] == model]
        if not same and model in repeated:
            raise Stop(f"A repeat of {model} gives no sample: give the series of its round, with its first run")
        if not same:
            raise Stop(f"The sample needs the first run of {model}: give its series too")
        run, answers = min(same, key=logs.by_start)
        again, _ = basis.find_tries(run, present[run["shop_id"]], others)
        if before := [found for found in again if found[0]["started_at"] < run["started_at"]]:
            raise Stop(f"{model} has an earlier run, in {', '.join(basis.name_series(before))}: give this series too")
        doubts = basis.find_doubts(run, answers, plan, present) + basis.find_decision_doubts([run], plan, "graders")
        if not run["finished"]:
            doubts.append("it is not finished")
        doubts += [f"{what} changed since the run of {firsts[0][0]['model']}" for what in find_changes(run, firsts)]
        if doubts:
            raise Stop(f"No sample from the run of {model} in {run['series']}: {', '.join(doubts)}")
        firsts.append((run, answers))
    return firsts


def find_runs(data, series, folder, models):
    """The runs of these models in this shop that count, for each way to give the prices, with the keys of today.

    series: their names, or None for all of them.
    """
    places = ways.list_places(data / "runs")
    if series is None:
        asked = logs.read_places(data / "runs").values()
    else:
        asked = [logs.find_series(places, name) for name in dict.fromkeys(series)]
    runs = logs.without_copies(itertools.chain(*asked))
    counted = withdrawals.leave_out(runs, withdrawals.load_for(places, runs))
    mine = [found for found in counted if found[0]["shop_id"] == folder.id and found[0]["model"] in models]
    logs.use_present_keys(mine, {folder.id: {line["question"]: line for line in folder.questions}})
    return mine


def find_changes(run, firsts):
    """What makes this run another test than the first one of the list."""
    return basis.find_changes(run, firsts[0][0], basis.SAME_TEST) if firsts else []


def is_repeat(run):
    """Is this run a round asked again on purpose?"""
    return run["repeat"] > 0


def draw(number, models, questions, shown):
    """One screen for each question: {code: answer}.

    Each kind of question is dealt to the models in turn, so each model has as many conversations and as many single
    questions as the others.
    shown: {model: {question_id: its answer with a screen}}. A model that showed nothing leaves its place to the next.
    """
    dealt = sorted(questions, key=lambda line: (line.get("kind") != shops.ON_RULES, chance(number, line["id"])))
    drawn = {}
    for place, line in enumerate(dealt):
        turn = place % len(models)
        found = [shown[model][line["id"]] for model in models[turn:] + models[:turn] if line["id"] in shown[model]]
        if found:  # else no model gave a screen: there is nothing to read
            drawn[sheet.code(found[0])] = found[0]
    return {name: drawn[name] for name in sorted(drawn, key=lambda name: chance(number, name))}


def chance(number, text):
    """The place of this text in a draw. A hash and not `random`: Python can change what a seed gives."""
    return hashlib.sha256(f"{number} {text}".encode()).hexdigest()


def load_first_grades(data, screens):
    """The first grade of the person for each screen that has one, by code."""
    grades = sheet.by_screen(sheet.load_grades(data / "grades"))
    found = {name: sheet.first_grade(answer, grades, READER) for name, answer in screens.items()}
    return {name: grade for name, grade in found.items() if grade}


def list_left(data, screens):
    graded = load_first_grades(data, screens)
    return [name for name in screens if name not in graded]


if __name__ == "__main__":
    main()

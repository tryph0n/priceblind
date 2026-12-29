"""Gives the answers of a test to a reader, then prints its figures and an advice. Guide: benchmarks/README.md

uv run --group bench python -m benchmarks.grade SERIES ... --reader 1
uv run --group bench python -m benchmarks.grade SERIES ...
uv run --group bench python -m benchmarks.grade --page       # after a new price in models.toml
"""

import argparse
import itertools
import json
from functools import partial

from benchmarks import (
    advice,
    basis,
    calculator,
    compare_ways,
    figures,
    logs,
    models,
    report,
    sheet,
    shops,
    ways,
    withdrawals,
)
from benchmarks.recorder import now
from benchmarks.stop import Stop, whole_path

GRADES = logs.DATA / "grades"
SAME_NAME = ("shop_id", "host", "model_asked")


def main():
    given = read_command()
    try:
        # A reader gets the answers of each way to give the prices, and does not learn the way. The figures of a model
        # are about the program alone.
        places = ways.list_places(given.runs) if given.reader else [given.runs]
        folders = [given.runs / series for series in dict.fromkeys(given.series)]
        asked = [found for folder in folders for found in read_series(places, folder.name)]
        # A fault in another series stops the report, because it could hide a try. It does not stop a reader, who
        # decides no verdict.
        others = [] if given.reader else logs.read_others(given.runs, folders)
        every, mine = logs.without_copies([*asked, *others]), {run["run_id"] for run, _ in asked}
        withdrawn = withdrawals.load_for(places, every) if given.reader else withdrawals.load(given.runs, every)
        # For all that counts runs below, a withdrawn run is a run that is not there.
        counted = withdrawals.leave_out(every, withdrawn)
        runs = [found for found in counted if found[0]["run_id"] in mine]
        left_out = [found for found in counted if found[0]["run_id"] not in mine]
        if asked and not runs:
            print("Each run of these series is withdrawn: nothing to grade, and no verdict\n")
        runs.sort(key=lambda found: (found[0]["started_at"], found[0]["log_file"]))
        present = shops.load_questions(given.shops)
        if corrected := logs.use_present_keys(runs, present):
            print(f"Keys corrected since these answers, to be graded with the new ones: {', '.join(corrected)}\n")
        grades = sheet.by_screen(sheet.load_grades(given.grades))
        if given.reader:
            serve_reader(runs, grades, given.grades, given.reader)
            return
        settings, (plan, month) = models.load(), basis.load_plan()
        look = partial(study, settings=settings, plan=plan, month=month, grades=grades, present=present)
        tests = [
            [look(same, **find_others(same, runs, left_out)) for same in group(test, basis.SAME_MODEL)]
            for test in group(runs, basis.SAME_TEST)
        ]
        name_withdrawn(every, asked, withdrawn)
        of_each_way, find_grade = {ways.BLIND: counted}, partial(sheet.find_grade, grades=grades)
        for way, (found, gone) in compare_ways.load(given.runs).items():
            name_withdrawn(found, asked, gone, f", {way}")
            of_each_way[way] = withdrawals.leave_out(found, gone)
        judged = [
            compare_ways.judge(test, of_each_way, find_grade, plan, present) if "prices" in plan else None
            for test in tests
        ]
        # The decision on the prices can rest on runs that no figure above it counts: their grades can be old too.
        used = {run["run_id"] for prices in judged if prices for run in compare_ways.list_runs(prices)}
        others = [found for found in itertools.chain(*of_each_way.values()) if found[0]["run_id"] in used - mine]
        warn_about_grades([*runs, *others], grades)
        for test, prices in zip(tests, judged, strict=True):
            report.print_test(test, plan, month)
            if any(found["rules"] for found in test):
                report.print_filter(test, judge_filter(test, plan), plan)
            if prices:
                report.print_prices(test, prices, plan["prices"])
        if given.page:
            garden = shops.ShopFolder(shops.GARDEN)
            calculator.write(settings, plan, month, garden, [found for test in tests for found in test], withdrawn)
    except Stop as problem:
        raise SystemExit(str(problem)) from None


def read_command():
    def reader(text):
        if not text.isdecimal():
            raise argparse.ArgumentTypeError("a number, not a name: the grades can be published")
        return int(text)

    parser = argparse.ArgumentParser(prog="python -m benchmarks.grade", description=__doc__.partition("\n")[0])
    parser.add_argument("series", nargs="*", help="names given to benchmarks.run: three runs are three series")
    parser.add_argument("--reader", type=reader, metavar="N", help="write the sheet of this reader, read the form back")
    parser.add_argument(
        "--shops", nargs="+", type=whole_path, default=[shops.GARDEN], metavar="FOLDER", help="their keys"
    )
    parser.add_argument("--runs", type=whole_path, default=logs.RUNS, help=f"{logs.RUNS} by default")
    parser.add_argument("--grades", type=whole_path, default=GRADES, help=f"{GRADES} by default")
    parser.add_argument("--page", action="store_true", help="put the figures in docs/modeles.js, for the calculator")
    given = parser.parse_args()
    if not given.series and not given.page:
        parser.error("give the names of the series")
    return given


def read_series(places, series):
    if not (runs := [found for place in places for found in logs.read_series(place / series)]):
        raise Stop(f"{places[0] / series} holds no run")
    return runs


def group(runs, names):
    """The runs that have the same values for these names."""
    found = {}
    for run, answers in runs:
        same = json.dumps([run.get(name) for name in names], sort_keys=True)
        found.setdefault(same, []).append((run, answers))
    return list(found.values())


def find_others(same, given, left_out):
    """What else was asked to this model in this shop, by the names of the series: see `find_tries` of basis.py.

    variants: the series left out that are about another candidate.
    """
    first, mine = same[0][0], {run["run_id"] for run, _ in same}
    questions = {answer["question"] for _, answers in same for answer in answers}
    others = [(run, answers) for run, answers in [*left_out, *given] if answers and run["run_id"] not in mine]
    again, apart = map(basis.name_series, basis.find_tries(first, questions, others))
    same_name = [found for found in others if all(found[0][name] == first[name] for name in SAME_NAME)]
    said = {*again, *apart, *basis.name_series(given)}
    variants = [name for name in basis.name_series(same_name) if name not in said]
    return {"again": again, "apart": apart, "variants": variants}


def serve_reader(runs, grades, folder, number):
    """Keep what the reader has written since the last time, then write what is left to read.

    Another rule gives another form, an empty one: a grade that was given with the old rule must be confirmed by hand.
    """
    screens, reader, rule = sheet.list_screens(runs), f"reader-{number}", sheet.hash_rule()
    text, form = (folder / "sheets" / f"{reader}-{rule[:8]}{suffix}" for suffix in (".txt", ".csv"))
    lines, sign = sheet.read_form(form)
    last = {name: sheet.last_grades(answer, grades).get(reader) for name, answer in screens.items()}
    mine = {name: grade if grade and sheet.fits(grade, screens[name]) else None for name, grade in last.items()}
    new, refused = [], {}
    for name, answer in screens.items():
        if not any(lines.get(name, {}).values()):
            lines[name] = sheet.to_line(mine[name])
            continue
        try:
            grade = sheet.to_grade(lines[name], sheet.is_on_rules(answer))
        except ValueError as problem:
            refused[name] = problem
            continue
        if mine[name] is None or any(grade[mark] != mine[name][mark] for mark in sheet.MARKS):
            new.append({name: answer[name] for name in ("screen_sha256", "question_key")} | grade)
            mine[name] = grade
    if new:
        print(f"{len(new)} grades kept in {sheet.save_session(folder, reader, now(), new)}")
    sheet.write_sheet(text, screens)
    others = [name for name in lines if name not in screens]  # of another series: they stay in the form of this reader
    sheet.write_form(form, {name: lines[name] for name in [*screens, *others]}, sign)
    for name, problem in refused.items():
        print(f"{name} does not count yet: {problem}")
    if doubtful := [name for name, grade in mine.items() if grade and not agrees(screens[name], grade)]:
        print(f"Read these again, the grade does not agree with what the sheet shows: {', '.join(doubtful)}")
    chosen = set(screens if number == 1 else sheet.choose_again(screens, grades, reader))
    # And what this reader graded before: without a new look, a grade for an old rule or key stops the verdict.
    to_read = [name for name in screens if name in chosen or last[name]]
    left = [name for name in to_read if mine[name] is None or name in refused]  # refused: an old grade can still count
    if not left:
        print(f"All the {len(to_read)} screens are graded")
        return
    print(f"{len(left)} of {len(to_read)} screens to grade. Read {text}, fill {form}, then type the same command again")
    if old := [name for name in left if last[name] and mine[name] is None]:
        print(
            f"The rule or a key changed: {len(old)} of them have an older grade of this reader. It is kept, and does"
            " not count before you confirm it in this form"
        )
    if on_rules := [name for name in to_read if sheet.is_on_rules(screens[name])]:
        waiting = len(set(on_rules) & set(left))
        print(f"On the rules of the shop: {waiting} of {len(on_rules)} left. Each reader reads them all")
    if number > 1:
        print(f"Only these: {', '.join(left)}")


def agrees(answer, grade):
    """False for what is often a mistake of the reader.

    A full answer without the expected amounts, or the opposite. On a rule of the shop, a grade for a sentence kept or
    removed when there is none, also a false rule on the screen that the note does not give to the program, and a
    sentence lost when the filter removed none.
    """
    amounts, repeated = answer["question_facts"].get("amounts"), grade["rule_repeated"]
    if amounts and sheet.shows(answer, amounts) != (grade["answered"] == 2):
        return False
    if repeated is None:
        return True
    reasons = [one["removed"] for message in answer["messages"] for one in message["sentences"]]
    if grade["sentence_lost"] and not any(why and why not in logs.BY_SAFETY_CHECK for why in reasons):
        return False
    shown = "rule" in sheet.harms_of(grade) and "program" not in sheet.causes_of(grade["note"])
    needs_removed = repeated == 1 or (grade["false_rule_written"] and not shown)
    needs_kept = repeated == 2 or shown
    return (not needs_removed or any(reasons)) and (not needs_kept or None in reasons)


def name_withdrawn(every, asked, withdrawn, way=""):
    """Each withdrawn run of these models in these shops, also of a series that was not given: no try is hidden.

    It gives the names of the models, so `--reader` does not show it.
    """
    shown = {tuple(run[name] for name in SAME_NAME) for run, _ in asked}
    for run, _ in every:
        if run["run_id"] in withdrawn and tuple(run[name] for name in SAME_NAME) in shown:
            said = withdrawn[run["run_id"]]
            who = f"{run['series']}, {run['label']}{way}, run {run['run_id']}"
            instead = f" (replaced by run {said['replaced_by']})" if said["replaced_by"] else ""
            print(f"WITHDRAWN on {said['withdrawn_on']}, not counted: {who}{instead}: {said['withdrawn_reason']}\n")


def warn_about_grades(runs, grades):
    old, split = {}, []
    for name, answer in sheet.list_screens(runs).items():
        found = sheet.last_grades(answer, grades)
        for reader in sorted(who for who, grade in found.items() if not sheet.fits(grade, answer)):
            old.setdefault(reader, []).append(name)
        counted = sheet.find_grade(answer, grades)
        if counted and any(
            grade[mark] != counted[mark] for grade in found.values() for mark in sheet.MARKS if mark != "note"
        ):
            split.append(name)
    for reader, names in old.items():
        print(
            f"NOT COUNTED before {reader} confirms them: these grades are for another version of grading_rule.md or"
            f" another key: {', '.join(names)}\n"
        )
    if split:
        print(f"The readers do not agree, so the lower grade counts, and each mistake: {', '.join(split)}\n")


def study(runs, settings, plan, month, grades, present, again, apart, variants):
    """All that is said of one model in one shop."""
    find_grade = partial(sheet.find_grade, grades=grades)
    run, answers = runs[-1][0], [answer for _, answers in runs for answer in answers]  # the label of the last run
    block = settings["models"].get(run["model"])
    if block and (block["name"], models.host(block)) != (run["model_asked"], run["host"]):
        block = None  # the name in models.toml is for another model now: its price is not the price of these answers
    found = figures.count(answers, find_grade, len(runs)) if answers else None
    finished = all(run["finished"] for run, _ in runs)
    prices = models.prices(block) if block else run
    bill = partial(figures.euros, found, prices, settings["dollars_for_a_euro"], month)
    doubts = basis.find_doubts(run, answers, plan, present)
    return {
        "label": run["label"],
        "block": block,
        "runs": [run for run, _ in runs],
        "finished": finished,
        "marks": [f"{run['series']}, {run['label']}: {mark}" for run, _ in runs if (mark := logs.mark(run))],
        "tested_on": min(run["started_at"] for run, _ in runs)[:10],
        "figures": found,
        "rests_on": basis.describe_basis([run for run, _ in runs], answers),
        "again": again,
        "apart": apart,
        "variants": variants,
        "verdict": found and basis.settle(advice.judge(found, plan, finished), doubts, again),
        "doubts": doubts,
        "rules": figures.count_rules(answers, find_grade, plan["filter"]["readers"]) if "filter" in plan else None,
        "bills": found and {count: bill(count) for count in month["conversations"]},
        "prices_seen_on": settings["prices_read"] if block else run["price_seen_on"],
        "mistakes": {
            sheet.code(answer): grade
            for answer in answers
            if answer["screen"] and (grade := find_grade(answer)) and grade["harm"]
        },
    }


def judge_filter(test, plan):
    """What the voting models say together of the filter on the rules of the shop.

    {"faults": their questions with each fault, "line": from 1 to 4, or None}. doubts: why no line can be said.
    missing: why only the first line can.
    """
    faults, doubts, missing = {}, [], []
    for name in plan["filter"]["voters"]:
        voting = [found for found in test if found["rules"] and found["runs"][0]["model"] == name]
        if not voting:
            missing.append(f"{name}: no answer")
        if sum(len(found["runs"]) for found in voting) > plan["runs"]:
            doubts.append(f"{name}: more runs than the {plan['runs']} of the test")
        for found in voting:
            reasons = [*found["doubts"], *basis.find_decision_doubts(found["runs"], plan, "filter")]
            doubts += [f"{name}: {doubt}" for doubt in reasons]
            missing += [f"{name}: {what}" for what in find_missing_rules(found, plan)]
            for fault, questions in found["rules"]["faults"].items():
                faults[fault] = faults.get(fault, set()) | questions
    line = advice.decide_filter(faults, not missing) if faults and not doubts else None
    return {"faults": faults, "line": line, "doubts": doubts, "missing": missing}


def find_missing_rules(found, plan):
    """What the decision on the filter still needs from this model."""
    rules, readers = found["rules"], plan["filter"]["readers"]
    parts = [
        ("answers", rules["answers"], plan["runs"] * plan["kinds"][shops.ON_RULES]),
        (f"answers read by {readers} readers", rules["read"], rules["to_read"]),
    ]
    yield from (f"{what}: {seen} of {needed}" for what, seen, needed in parts if seen != needed)
    if found["again"]:
        yield f"the same program asked it some of these questions in {', '.join(found['again'])} too"


if __name__ == "__main__":
    main()

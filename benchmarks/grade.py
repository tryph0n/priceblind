"""Gives the answers of a test to a reader, then prints its figures and an advice. Guide: benchmarks/README.md

uv run --group bench python -m benchmarks.grade SERIES ... --reader 1
uv run --group bench python -m benchmarks.grade SERIES ...
uv run --group bench python -m benchmarks.grade --page       # after a new price in models.toml
"""

import argparse
import itertools
from functools import partial
from types import SimpleNamespace

from benchmarks import (
    advice,
    basis,
    calculator,
    compare_ways,
    confirm,
    figures,
    final,
    logs,
    models,
    reading,
    report,
    second_look,
    sheet,
    shops,
    ways,
    whole_test,
    withdrawals,
)
from benchmarks.recorder import now
from benchmarks.stop import Stop, whole_path

GRADES = logs.DATA / "grades"
SAME_NAME = ("shop_id", "host", "model_asked")
DANGER = sheet.HARMS[0]  # the worst kind of mistake: following the answer can hurt someone


def main():
    given = read_command()
    data = given.grades.parent
    try:
        # Before anything is read: a file that changes during the report is then not in its result.
        rests_on = None if given.reader else whole_test.hash_files(data)
        # A reader gets the answers of each way to give the prices, and does not learn the way. The figures of a model
        # are about the program alone.
        places = ways.list_places(given.runs) if given.reader else [given.runs]
        folders = [given.runs / series for series in dict.fromkeys(given.series)]
        asked = [found for folder in folders for found in logs.find_series(places, folder.name)]
        # A fault in another series stops the report, because it could hide a try. It does not stop a reader, who
        # decides no verdict.
        others = [] if given.reader else logs.read_others(given.runs, folders)
        every, mine = logs.without_copies([*asked, *others]), {run["run_id"] for run, _ in asked}
        withdrawn = withdrawals.load_for(places, every) if given.reader else withdrawals.load(given.runs, every)
        # For all that counts runs below, a withdrawn run is a run that is not there.
        counted = withdrawals.leave_out(every, withdrawn)
        named = [found for found in counted if found[0]["run_id"] in mine]
        if asked and not named:
            print("Each run of these series is withdrawn: nothing to grade, and no verdict\n")
        # The repeats are set apart here, once, before anything counts the runs: they decide nothing. `repeats` is what
        # the report says of them, given or only in the folder.
        rounds, repeats = basis.split_repeats(counted)
        runs = [found for found in rounds if found[0]["run_id"] in mine]
        left_out = [found for found in rounds if found[0]["run_id"] not in mine]
        runs.sort(key=logs.by_start)
        present = shops.load_questions(given.shops)
        if corrected := logs.use_present_keys(named, present):
            print(f"Keys corrected since these answers, to be graded with the new ones: {', '.join(corrected)}\n")
        grades = sheet.by_screen(sheet.load_grades(given.grades))
        if given.reader:
            serve_reader(sorted(named, key=logs.by_start), grades, given.grades, given.reader)
            return
        if named and not runs:
            print(
                "Only repeats are left: they give no verdict and no decision."
                " Give the series of their round, or ask it again if it is withdrawn\n"
            )
        settings, (plan, month) = models.load(), basis.load_plan()
        other_ways = compare_ways.load(given.runs)
        of_each_way = {ways.BLIND: rounds}
        split = {
            way: basis.split_repeats(withdrawals.leave_out(found, gone)) for way, (found, gone) in other_ways.items()
        }
        of_each_way |= {way: found[0] for way, found in split.items()}
        repeats += [found for _, again in split.values() for found in again]
        # A repeat only in the folder has its old keys, and its grades go by them.
        logs.use_present_keys(repeats, present)
        # The replies of the AI graders are beside the grades of the persons.
        shown = list(itertools.chain(*of_each_way.values()))
        logs.use_present_keys(shown, present)  # a run that no figure counts can decide what a person must read
        decided = final.Grades(data, plan, [*shown, *repeats], grades)
        left = confirm.list_left(decided, plan, present)  # before any result, because it can change them
        look = partial(study, settings=settings, plan=plan, month=month, decided=decided, present=present)
        own = partial(study_repeat, settings=settings, month=month, decided=decided, given_runs=mine)
        tests = [
            [
                look(
                    same,
                    waiting=confirm.why_wait(left, decided, same[0][0]),
                    repeats=find_repeats_of(same[0][0], repeats, own),
                    **find_others(same, runs, left_out),
                )
                for same in basis.group(test, basis.SAME_MODEL)
            ]
            for test in basis.group(runs, basis.SAME_TEST)
        ]
        given_repeats = sorted((found for found in repeats if found[0]["run_id"] in mine), key=logs.by_start)
        alone = [
            own(one) for one in basis.group(given_repeats, ("repeat", "shop_id", *basis.SAME_TEST, *basis.SAME_MODEL))
        ]
        name_withdrawn(every, asked, withdrawn)
        for way, (found, gone) in other_ways.items():
            name_withdrawn(found, asked, gone, f", {way}")
        judged = [
            compare_ways.judge(test, of_each_way, decided, plan, present) if "prices" in plan else None
            for test in tests
        ]
        filters = [judge_filter(test, plan) if any(found["rules"] for found in test) else None for test in tests]
        # The decision on the prices can rest on runs that no figure above it counts: their grades can be old too.
        used = {run["run_id"] for prices in judged if prices for run in compare_ways.list_runs(prices)}
        others = [found for found in shown if found[0]["run_id"] in used - mine]
        warn_about_grades([*runs, *others, *given_repeats], grades)
        if tests or alone:
            report.print_who_grades(decided)
        if decided.graders:
            report.print_reading(decided, left)
            if decided.voting and not left:
                print(f"{second_look.describe(data, decided, shown)}\n")
        for test, of_filter, prices in zip(tests, filters, judged, strict=True):
            report.print_test(test, plan, month)
            if of_filter:
                report.print_filter(test, of_filter, plan)
            if prices:
                report.print_prices(test, prices, plan["prices"])
        for found in alone:
            report.print_repeat(found)
        if tests and decided.graders:
            # Only what this report judged: a repeat, or a run of another test, is not settled by its result.
            settled = whole_test.list_settled(decided, [found for found in shown if found[0]["run_id"] in mine | used])
            open_parts = [*whole_test.list_unsettled(tests, filters, judged, settled, plan)]
            if again := len(second_look.list_left(data, decided, shown)):
                open_parts.append(f"screens to look at again, by benchmarks.second_look: {again}")
            names = {folder.name for folder in folders}
            to_read = [
                found for found in [*shown, *repeats] if found[0]["series"] in names or found[0]["run_id"] in used
            ]
            open_parts += list_other_readers(to_read, grades, given.grades)
            if (given.runs, given.grades) != (data / "runs", data / "grades"):
                open_parts.append("the runs and the grades are not in one folder of data")
            results = [whole_test.sum_up(*one) for one in zip(tests, filters, judged, strict=True)]
            keep_final_result(data, rests_on, settled, results, open_parts)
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


def keep_final_result(data, rests_on, settled, results, open_parts):
    """Keep it when nothing is open, and say if a public copy can leave now. See whole_test.py."""
    if not open_parts and whole_test.keep(data, rests_on, settled, results):
        print("The final result of the whole test is kept. A public copy can leave while no run, grade or withdrawal")
        print("changes. After a change, type this command again")
        return
    if whole_test.load_settled(data) is None:
        print("The final result of the whole test is not kept, and no public copy can leave. What is still open:")
    else:
        print("The final result that was kept before still stands, and a public copy can leave, but this report has")
        print("something open:")
    print("\n".join(f"- {part}" for part in open_parts or ["a file changed during this report: type it again"]))


def list_other_readers(runs, grades, folder):
    """One line for each reader after the first who began and has not finished: they must see no result before.

    A form that exists says that they began, whatever the number of readers in advice.toml. runs: what they read.
    """
    screens, series = sheet.list_screens(runs), " ".join(sorted({run["series"] for run, _ in runs}))
    for number, forms in sheet.list_other_forms(folder).items():
        found = judge_form(screens, grades, number, sheet.read_form(sheet.locate_form(folder, number))[0])
        if left := len({*found.left, *found.new}):  # new: in the form, and not in the grades yet
            yield (
                f"screens that reader {number} has not graded: {left}. Type benchmarks.grade {series}"
                f" --reader {number}, or delete {' and '.join(map(str, forms))}"
            )


def serve_reader(runs, grades, folder, number):
    """Keep what the reader has written since the last time, then write what is left to read.

    Another rule gives another form, an empty one: a grade that was given with the old rule must be confirmed by hand.
    """
    screens, form = sheet.list_screens(runs), sheet.locate_form(folder, number)
    text = form.with_suffix(".txt")
    lines, sign = sheet.read_form(form)
    found = judge_form(screens, grades, number, lines)
    last, mine, refused, to_read, left = found.last, found.mine, found.refused, found.to_read, found.left
    if found.new:
        path = sheet.save_session(folder, f"reader-{number}", now(), list(found.new.values()))
        print(f"{len(found.new)} grades kept in {path}")
    lines |= {name: sheet.to_line(mine[name]) for name in screens if not any(lines.get(name, {}).values())}
    sheet.write_sheet(text, screens)
    others = [name for name in lines if name not in screens]  # of another series: they stay in the form of this reader
    sheet.write_form(form, {name: lines[name] for name in [*screens, *others]}, sign)
    for name, problem in refused.items():
        print(f"{name} does not count yet: {problem}")
    if doubtful := [name for name, grade in mine.items() if grade and not reading.agrees(screens[name], grade)]:
        print(f"Read these again, the grade does not agree with what the sheet shows: {', '.join(doubtful)}")
    if not left:
        print(f"All the {len(to_read)} screens are graded. The answers are in {text}")
        return
    print(f"{len(left)} of {len(to_read)} screens to grade. Read {text}, fill {form}, then type the same command again")
    if old := [name for name in left if last[name] and mine[name] is None]:
        print(
            f"The rule or a key changed: {len(old)} of them have an older grade of this reader. It is kept, and does"
            " not count before you confirm it in this form"
        )
    if on_rules := [name for name in to_read if sheet.is_on_rules(screens[name])]:
        waiting = len(set(on_rules) & set(left))
        print(f"On the rules of the shop: {waiting} of {len(on_rules)} left")
    if number > 1:
        print(f"Only these: {', '.join(left)}")


def judge_form(screens, grades, number, lines):
    """What a reader has graded of these screens, and what is left. It writes nothing.

    lines: those of their form, see `read_form` of sheet.py. Return, by code: last, their last grade, also for an old
    rule or key; mine, the one that counts, the form included; new, what the form adds to the grades that are kept;
    refused, why a line does not count yet. Then the codes to_read, and those of them that are left.
    """
    reader = f"reader-{number}"
    last = {name: sheet.last_grades(answer, grades).get(reader) for name, answer in screens.items()}
    mine = {name: grade if grade and sheet.fits(grade, screens[name]) else None for name, grade in last.items()}
    new, refused = {}, {}
    for name, answer in screens.items():
        if not any(lines.get(name, {}).values()):
            continue
        try:
            grade = sheet.to_grade(lines[name], sheet.is_on_rules(answer))
        except ValueError as problem:
            refused[name] = problem
            continue
        if mine[name] is None or any(grade[mark] != mine[name][mark] for mark in sheet.MARKS):
            new[name] = {field: answer[field] for field in ("screen_sha256", "question_key")} | grade
            mine[name] = grade
    chosen = set(screens if number == 1 else sheet.choose_again(screens, grades, reader))
    # And what this reader graded before: without a new look, a grade for an old rule or key stops the verdict.
    to_read = [name for name in screens if name in chosen or last[name]]
    left = [name for name in to_read if mine[name] is None or name in refused]  # refused: an old grade can still count
    return SimpleNamespace(last=last, mine=mine, new=new, refused=refused, to_read=to_read, left=left)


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
        counted = sheet.find_grade_of_persons(answer, grades)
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


def measure(runs, settings, month, decided):
    """What a round and a repeat share: the figures of the answers of these runs, and their bills.

    decided: the grades that count, see `Grades` of final.py. runs: [(run, answers), ...] of one model in one shop.
    """
    run, answers = runs[-1][0], [answer for _, answers in runs for answer in answers]  # the label of the last run
    block = settings["models"].get(run["model"])
    if block and (block["name"], models.host(block)) != (run["model_asked"], run["host"]):
        block = None  # the name in models.toml is for another model now: its price is not the price of these answers
    found = figures.count(answers, decided.find, len(runs)) if answers else None
    prices = models.prices(block) if block else run
    bill = partial(figures.euros, found, prices, settings["dollars_for_a_euro"], month)
    return {
        "label": run["label"],
        "block": block,
        "runs": [run for run, _ in runs],
        "finished": all(run["finished"] for run, _ in runs),
        "marks": [f"{run['series']}, {run['label']}: {mark}" for run, _ in runs if (mark := logs.mark(run))],
        "tested_on": min(run["started_at"] for run, _ in runs)[:10],
        "figures": found,
        "bills": found and {count: bill(count) for count in month["conversations"]},
        "prices_seen_on": settings["prices_read"] if block else run["price_seen_on"],
        "mistakes": figures.list_mistakes(answers, decided.find),
    }


def study(runs, settings, plan, month, decided, present, waiting, repeats, again, apart, variants):
    """All that is said of one model in one shop. decided: the grades that count, see `Grades` of final.py.

    waiting: why no result can be given yet, see `why_wait` of confirm.py. repeats: what `study_repeat` says of each
    repeat of this round: nothing else below is worked out from them.
    """
    run, answers = runs[-1][0], [answer for _, answers in runs for answer in answers]
    seen = measure(runs, settings, month, decided)
    found, finished = seen["figures"], seen["finished"]
    doubts = basis.find_doubts(run, answers, plan, present)
    return seen | {
        "repeats": repeats,
        "rests_on": basis.describe_basis([run for run, _ in runs], answers),
        "again": again,
        "apart": apart,
        "variants": variants,
        "waiting": waiting,
        "verdict": found and basis.settle(advice.judge(found, plan, finished, waiting), doubts, again),
        "doubts": doubts,
        "rules": figures.count_rules(answers, decided.find, plan["filter"]["readers"]) if "filter" in plan else None,
        "without_a_grade": len(decided.list_without_a_grade(answers)),
    }


def find_repeats_of(run, repeats, study_one):
    """What is said of each repeat of the round of this run, whatever way it gave the prices, by number."""
    found = basis.find_repeats(run, repeats, any_way=True)
    return sorted(map(study_one, basis.group(found, ("repeat", "way"))), key=lambda one: one["number"])


def study_repeat(runs, settings, month, decided, given_runs):
    """All that is said of one repeat of one model in one shop: its figures, never a verdict.

    runs: the series of one number of repeat. given_runs: the numbers of the runs that the command was given.
    danger: its questions with a mistake of the worst kind. ungraded: its answers that no grade counts for yet.
    """
    seen = measure(runs, settings, month, decided)
    found = seen["figures"]
    return seen | {
        "number": runs[0][0]["repeat"],
        "given": [run["run_id"] for run, _ in runs if run["run_id"] in given_runs],
        "danger": sorted(found["faults"][DANGER]) if found else [],
        "ungraded": found["to_read"] - found["graded"] if found else 0,
        "waiting": [],  # nobody has to read a repeat
    }


def judge_filter(test, plan):
    """What the voting models say together of the filter on the rules of the shop.

    {"faults": their questions with each fault, "line": from 1 to 4, or None}. doubts: why no line can be said.
    missing: why only the first line can.
    """
    faults, doubts, missing = {}, [], [*test[0]["waiting"]]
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
        (f"answers with {report.say_grades(readers)}", rules["read"], rules["to_read"]),
    ]
    yield from (f"{what}: {seen} of {needed}" for what, seen, needed in parts if seen != needed)
    if found["again"]:
        yield f"the same program asked it some of these questions in {', '.join(found['again'])} too"


if __name__ == "__main__":
    main()

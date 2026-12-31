"""Gives a person the screens that wait for their grade, in one list, one screen at a time.

uv run --group bench python -m benchmarks.waiting SERIES ...

It asks no model. final.py chooses the screens. The person must not know why a screen is there, nor what anybody said of
it, because an opinion read before changes the grade. So this command says how many screens are left and nothing else,
and the order comes from a hash. What the person reads can add screens to the list: it is finished when none is left.

The answers that only a repeat shows are in the list only with --read-repeats. The person then grades them blind, in the
same order of hashes, and their grade is the final one. No other command asks for them: a repeat gives no verdict.
"""

import argparse
import hashlib

from benchmarks import basis, confirm, final, logs, reading, sample, sheet, shops, ways
from benchmarks.stop import Stop, whole_path


def main():
    given = read_command()
    try:
        while screens := load(given):
            print(f"Screens left: {len(screens)}")
            if not reading.read_one_by_one(screens, given.data / "grades", sample.READER):
                print("What you graded is kept. The same command goes on")
                return
        print("Screens left: 0\nThe list is finished")
    except Stop as problem:
        raise SystemExit(str(problem)) from None


def read_command():
    parser = argparse.ArgumentParser(prog="python -m benchmarks.waiting", description=__doc__.partition("\n")[0])
    parser.add_argument("series", nargs="+", help="names given to benchmarks.run: all those of the test")
    parser.add_argument(
        "--take-the-rest",
        action="store_true",
        help="read also what the graders have not read, when they stop before the end, for example at their limit",
    )
    parser.add_argument(
        "--read-repeats",
        action="store_true",
        help="read also the answers that only a repeat shows, which nobody has to read, and grade them yourself",
    )
    parser.add_argument("--data", type=whole_path, default=logs.DATA, help=f"runs and grades: {logs.DATA} by default")
    return parser.parse_args()


def load(given):
    """The screens that this person still has to read, by code, in the order in which they read them."""
    grades, _, left = load_grades(given)
    if not given.take_the_rest and grades.has_forms_to_ask():
        raise Stop(
            "The graders have not read all their screens. Go on with benchmarks.graders, or add --take-the-rest to read"
            " these screens in their place"
        )
    final.keep_hashes(given.data, final.DRAWN, grades.drawn)
    if given.read_repeats:
        left |= {name: one for name, one in grades.list_of_repeats().items() if not grades.find_first(one)}
    # Only those that are left: a list that began at a place after 1 would say that the sample is a part of it.
    return {name: left[name] for name in sorted(left, key=lambda name: hashlib.sha256(name.encode()).hexdigest())}


def load_grades(given):
    """The grades that count, the runs that they are about, and the screens that still wait for the person, by code."""
    plan, _ = basis.load_plan()
    if "graders" not in plan:
        raise Stop(f"{basis.RULES} has no table first_test.graders: it says whose answers the graders read")
    places = ways.list_places(given.data / "runs")
    named = {run["run_id"] for name in given.series for run, _ in logs.find_series(places, name)}
    runs = sample.find_runs(given.data, None, shops.ShopFolder(shops.GARDEN), plan["graders"]["models"])
    present = shops.load_questions([shops.GARDEN])
    said = sheet.by_screen(sheet.load_grades(given.data / "grades"))
    grades = final.Grades(given.data, plan, runs, said)
    if not grades.graders:
        raise Stop("No list before the last verdict on the graders. Go on with benchmarks.graders")
    if not grades.voting:
        raise Stop("No list: no run of a voting model is about the shop that the graders read. Put this shop back")
    if left_out := [found for found in grades.voting if found[0]["run_id"] not in named]:
        raise Stop(f"The list needs each run of the voting models: give {', '.join(basis.name_series(left_out))} too")
    return grades, runs, confirm.list_left(grades, plan, present)


if __name__ == "__main__":
    main()

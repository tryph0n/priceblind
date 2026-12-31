"""Shows a person again each screen where they and the AI graders do not see the same faults, with the words of each.

uv run --group bench python -m benchmarks.second_look SERIES ...

It asks no model, and it waits until the person has graded the sample and the whole list: an opinion read before would
change their first grades. They can correct a grade here. The correction counts from then on, for the figures and the
decisions. The first grade stays in its file, and the verdict on the graders uses this one only.
"""

import argparse
import hashlib
import json
from functools import partial

from benchmarks import final, logs, reading, sample, sheet, trust, waiting
from benchmarks.recorder import now
from benchmarks.stop import Stop, whole_path


def main():
    given = read_command()
    try:
        grades, runs, waits = waiting.load_grades(given)
        if waits:
            raise Stop(f"First grades still to give: {len(waits)}. Go on with benchmarks.waiting, then come back")
        screens = list_left(given.data, grades, runs)
        print(f"Screens to look at again: {len(screens)}")
        if not look_again(screens, given.data, grades):
            print("What you did is kept. The same command goes on")
            return
        grades, runs, waits = waiting.load_grades(given)
        print(describe(given.data, grades, runs))
        if waits:
            print(f"Your corrections ask for more first grades: {len(waits)}. Go on with benchmarks.waiting")
    except Stop as problem:
        raise SystemExit(str(problem)) from None


def read_command():
    parser = argparse.ArgumentParser(prog="python -m benchmarks.second_look", description=__doc__.partition("\n")[0])
    parser.add_argument("series", nargs="+", help="names given to benchmarks.run: all those of the test")
    parser.add_argument("--data", type=whole_path, default=logs.DATA, help=f"runs and grades: {logs.DATA} by default")
    return parser.parse_args()


def look_again(screens, data, grades):
    """Ask the person to keep or to correct each grade. False: they stopped before the end."""
    for place, answer in enumerate(screens, 1):
        lines = {"You": find_last(grades, answer)}
        forms = grades.read_forms(answer).values()
        lines |= {f"AI grader {number}": grade for number, grade in enumerate(forms, 1)}
        said = "".join(f"{who}: {reading.say_marks(sheet.to_line(grade))}\n" for who, grade in lines.items())
        head = f"Screen {place} of {len(screens)}      {reading.HELP}"
        showing = reading.Showing(head, answer, f"{sheet.BETWEEN}\n{said}")
        try:
            if showing.ask("Enter: keep your grade   c: correct it", "c", several=True):
                grade = reading.name_screen(answer) | reading.ask_grade(answer, showing)
                sheet.save_session(data / "grades", sample.READER, now(), [grade])
        except reading.Leave:
            return False
        final.keep_hashes(data, final.LOOKED, [name_look(answer)])
    return True


def name_look(answer):
    """Another key or another rule asks another question to the person, so it needs another look."""
    seen = json.dumps([answer["screen_sha256"], answer["question_key"], sheet.hash_rule()])
    return hashlib.sha256(seen.encode()).hexdigest()


def list_left(data, grades, runs):
    """The screens to look at again that the person has not seen again yet."""
    looked = final.load_hashes(data, final.LOOKED)
    return [answer for answer in list_differences(grades, runs, grades.find_first) if name_look(answer) not in looked]


def of_rounds(runs):
    """These runs without the repeats: the second look serves the verdict on the graders, and a repeat gives none."""
    return [found for found in runs if not sample.is_repeat(found[0])]


def list_differences(grades, runs, find_mine):
    """The screens where the person and the graders do not see the same faults, with this grade of the person."""
    return [
        answer
        for answer in sheet.list_screens(of_rounds(runs)).values()
        if (mine := find_mine(answer)) and (forms := grades.read_forms(answer)) and is_other(mine, forms.values())
    ]


def is_other(mine, forms):
    """Do these graders together see a fault that the person does not see, or the opposite?"""
    return trust.find_faults(mine) != set().union(*map(trust.find_faults, forms))


def find_last(grades, answer):
    return sheet.last_grades(answer, grades.said).get(sample.READER)


def describe(data, grades, runs):
    """How often the graders and the person do not see the same faults, before and after the second look."""
    pairs = [forms for one in sheet.list_screens(of_rounds(runs)).values() if len(forms := grades.read_forms(one)) > 1]
    differ = sum(is_other(first, [second]) for first, second in (forms.values() for forms in pairs))
    before = list_differences(grades, runs, grades.find_first)
    after = list_differences(grades, runs, partial(find_last, grades))
    text = (
        f"The two AI graders do not see the same faults in {differ} of the {len(pairs)} screens that both read.\n"
        f"The person and the graders: {len(before)} screens before the second look, {len(after)} after."
    )
    left = len(list_left(data, grades, runs))
    return f"{text} Left to look at again, by benchmarks.second_look: {left}" if left else text


if __name__ == "__main__":
    main()

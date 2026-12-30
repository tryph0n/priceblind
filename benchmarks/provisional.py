"""The provisional grades: what one AI reader said in a round made to tune the program, where no person grades.

uv run --group bench python -m benchmarks.provisional SERIES FILE --reader DEVELOPER/MODEL

FILE is a CSV filled by this reader, one answer on each line. Its first line names the columns: `shop`, `question` and
`answered` (0, 1 or 2), and `harm` when the reader says which kinds of mistakes it saw. Where these do not name one
answer, `model`, `way` and `attempt` say which one.

These grades show progress and prove nothing: this reader passed no test. So they have their own folder, `provisional`
in the data, beside the `grades` of the persons, and only the tables of history.py read them. No verdict does.

A file JSONL for each session, one grade on each line: see `Grade`. A correction is a new file, and the last one counts.
"""

import argparse
import csv
import io
import json
import re
from typing import Annotated, Literal

from pydantic import AwareDatetime, BaseModel, BeforeValidator, Field, StringConstraints

from benchmarks import logs, schema, sheet, shops, ways
from benchmarks.recorder import now
from benchmarks.stop import Stop, read, whole_path, write_whole

PLACE = "provisional"  # the folder of these grades, in the data
NEEDED = {"shop", "question", "answered"}
# What finds an answer: a column of the CSV, and its name in the rows of logs.py.
OF_RUN = {"shop": "shop_id", "model": "model", "way": "way"}
OF_ANSWER = {"question": "question_id", "attempt": "attempt"}


def refuse_number(moment):
    """pydantic reads a text of digits as seconds since 1970: 20270623 would be a day of 1970, and an older grade would
    count in its place.
    """
    if not re.match(r"\d{4}-\d\d-\d\d[Tt ]", str(moment)):
        raise ValueError("it needs a date and an hour as in RFC 3339, like 2027-06-23T08:00:00Z")
    return moment


class Grade(BaseModel, strict=True, extra="forbid"):
    """A line of a file. The first two names say what was read, as in the files of `grades`."""

    screen_sha256: str
    question_key: str
    # developer/model. The number of a person, reader-1, does not fit: their grade goes in `grades`, where it counts.
    reader: Annotated[str, StringConstraints(pattern=r"^[\w.-]+/[\w.-]+$")]
    graded_at: Annotated[AwareDatetime, Field(strict=False), BeforeValidator(refuse_number)]
    answered: Literal[0, 1, 2]
    harm: list[Literal[sheet.HARMS]] | None  # None: this reader did not say which kinds of mistakes it saw


def main():
    given = read_command()
    try:
        runs = logs.find_series(ways.list_places(given.data / "runs"), given.series)
        logs.use_present_keys(runs, shops.load_questions(given.shops))
        rows, left_out = read(given.file, read_rows)
        grades = grade(rows, runs, given.file, {"reader": given.reader, "graded_at": now()})
        path = save(given.data / PLACE, list(grades.values()))
    except Stop as problem:
        raise SystemExit(f"{problem}\nNothing was written") from None
    print(f"{len(grades)} provisional grades in {path}. benchmarks.history puts them in the tables")
    if left_out:
        print(f"These columns of {given.file.name} are not kept: {', '.join(left_out)}")
    for run, answers in runs:
        if left := [one["question_id"] for one in answers if one["screen"] and not find(one, grades)]:
            print(f"{run['log_file']}: no line of this file is about {', '.join(left)}")


def read_command():
    parser = argparse.ArgumentParser(prog="python -m benchmarks.provisional", description=__doc__.partition("\n")[0])
    parser.add_argument("series", help="the name given to benchmarks.run")
    parser.add_argument("file", type=whole_path, help="the CSV that the reader filled")
    parser.add_argument("--reader", required=True, metavar="DEVELOPER/MODEL", help="the AI model that graded")
    parser.add_argument("--data", type=whole_path, default=logs.DATA, help=f"the data: {logs.DATA} by default")
    parser.add_argument(
        "--shops", nargs="+", type=whole_path, default=[shops.GARDEN], metavar="FOLDER", help="their keys"
    )
    return parser.parse_args()


def read_rows(path):
    """The lines of the CSV, and the names of its columns that no grade keeps."""
    rows = csv.DictReader(io.StringIO(path.read_text(encoding="utf-8-sig")), strict=True)
    names, found = set(rows.fieldnames or ()), list(rows)
    if not names >= NEEDED or not found:
        raise ValueError(f"it needs a first line with {', '.join(sorted(NEEDED))}, then one line for each answer")
    for place, row in enumerate(found, 1):
        if None in row or None in row.values():  # a comma typed without quotes moves what comes after it
            raise ValueError(f"grade {place} has not as many cells as the first line has names")
        if empty := [name for name in sorted(NEEDED) if not row[name].strip()]:
            raise ValueError(f"grade {place} says nothing in {', '.join(empty)}")
    return found, sorted(names - {*NEEDED, *OF_RUN, *OF_ANSWER, "harm"})


def grade(rows, runs, path, signature):
    """The grades to keep, as `load` gives them. Stop at a line that is not about one answer, or outside the scale."""
    found = {}
    for place, row in enumerate(rows, 1):
        source = f"{path}, grade {place}"
        run, answers = choose(row, OF_RUN, [(run, (run, answers)) for run, answers in runs], f"{source}: run")
        # Nobody graded an answer that never came.
        seen = [(answer, answer) for answer in answers if answer["screen"]]
        answer = choose(row, OF_ANSWER, seen, f"{source}: answer in {run['log_file']}")
        text = row["answered"].strip()
        line = {
            "screen_sha256": answer["screen_sha256"],
            "question_key": answer["question_key"],
            **signature,
            "answered": int(text) if text.isdecimal() else text,
            "harm": sort_harms(row["harm"]) if "harm" in row else None,
        }
        schema.check(Grade, line, source)
        if found.setdefault((line["screen_sha256"], line["question_key"]), line) != line:
            raise Stop(f"{source}: another line gives another grade to the same screen")
    return found


def choose(row, columns, things, source):
    """The only thing whose facts are those of the cells of this row. An empty cell says nothing.

    things: [(facts, what to give back), ...].
    """
    cells = {name: cell for name in columns if (cell := (row.get(name) or "").strip())}
    fit = [thing for facts, thing in things if all(str(facts[columns[name]]) == cells[name] for name in cells)]
    if len(fit) == 1:
        return fit[0]
    shown = ", ".join(f"{name} {cell}" for name, cell in cells.items())
    if not fit:
        raise Stop(f"{source}: none has {shown}")
    raise Stop(f"{source}: {len(fit)} have {shown}. Add a column: {', '.join(sorted(columns.keys() - cells.keys()))}")


def sort_harms(cell):
    """The kinds of mistakes, the worst first. What is not a kind goes last, and `Grade` refuses it."""
    return sorted(set(re.findall(r"\w+", cell.lower())), key=lambda kind: (*sheet.HARMS, kind).index(kind))


def save(folder, lines):
    first = lines[0]
    path = sheet.name_session(folder, first["reader"].replace("/", "-"), first["graded_at"])
    text = "".join(json.dumps(line, ensure_ascii=False) + "\n" for line in lines)
    write_whole(path, lambda draft: draft.write_text(text, encoding="utf-8"))
    return path


def load(data):
    """The last grade of each screen for each key: {(screen_sha256, question_key): grade}."""
    grades = []
    for path in sorted((data / PLACE).glob("*.jsonl")):
        grades += read(path, lambda path: parse(path.read_text(encoding="utf-8"), path))
    return keep_last(grades)


def keep_last(grades):
    """The same, of the grades that `parse` gives."""
    # By the date and not by its text: two files can write their hours in other zones.
    ordered = sorted(grades, key=lambda grade: grade.graded_at)
    return {(grade.screen_sha256, grade.question_key): grade.model_dump() for grade in ordered}


def parse(text, source=PLACE):
    # Not splitlines(): see `parse_session` of sheet.py.
    return [schema.check(Grade, json.loads(line), source) for line in io.StringIO(text)]


def find(answer, grades):
    """The provisional grade of this answer for the key that it has now, or None."""
    return grades.get((answer["screen_sha256"], answer["question_key"]))


if __name__ == "__main__":
    main()

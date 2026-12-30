"""Makes one table of all the runs, one of their answers and one of their grades. Guide: benchmarks/README.md

uv run --group bench python -m benchmarks.history
uv run --group bench python -m benchmarks.history --withdraw RUN "REASON" --replaced-by RUN

The logs, the grades and the withdrawals are the truth. The tables are made again from all of them each time: a table
that is changed by hand cannot be checked.
"""

import argparse
import os

import duckdb

from benchmarks import (
    basis,
    compare_ways,
    figures,
    final,
    logs,
    meaning,
    provisional,
    schema,
    sheet,
    shops,
    withdrawals,
)
from benchmarks.stop import Stop, whole_path

TABLES = ("runs", "answers", "grades")


def main():
    given = read_command()
    try:
        folder = given.data / "runs"
        runs = logs.without_copies(logs.read_others(folder, []))
        present = shops.load_questions(given.shops)  # a wrong folder stops here, before the withdrawal
        if given.withdraw:
            withdrawals.write(*find_place(folder, runs, given.withdraw[0]), *given.withdraw, given.replaced_by)
        if not runs and given.withdraw:  # a run of another way, asked before those of the program
            print(f"{given.withdraw[0]} is withdrawn. {folder} holds no run of the program, so there is no table")
            return
        if not runs:
            raise Stop(f"{folder} holds no run")
        other_ways = compare_ways.load(folder).values()
        others = [found for some, gone in other_ways for found in withdrawals.leave_out(some, gone)]
        logs.use_present_keys([*runs, *others], present)
        if left := sorted({run["shop_id"] for run, _ in runs} - present.keys()):
            print(f"The keys are those of the day of each run, without --shops and the folder, for: {', '.join(left)}")
        withdrawn = withdrawals.load(folder, runs)
        tables = write_tables(given.data, runs, withdrawn, others)
        print(f"{', '.join(f'{len(table.rows)} {table.name}' for table in tables)} in {given.data / 'tables'}")
    except Stop as problem:
        raise SystemExit(str(problem)) from None


def read_command():
    parser = argparse.ArgumentParser(prog="python -m benchmarks.history", description=__doc__.partition("\n")[0])
    parser.add_argument(
        "--data", type=whole_path, default=logs.DATA, help=f"runs, grades, tables: {logs.DATA} by default"
    )
    parser.add_argument(
        "--shops", nargs="+", type=whole_path, default=[shops.GARDEN], metavar="FOLDER", help="their keys"
    )
    parser.add_argument("--withdraw", nargs=2, metavar=("RUN", "REASON"), help="say that this run is wrong. It stays")
    parser.add_argument("--replaced-by", metavar="RUN", help="the run to use in its place")
    given = parser.parse_args()
    if given.replaced_by and not given.withdraw:
        parser.error("--replaced-by goes with --withdraw")
    return given


def find_place(folder, runs, run_id):
    """The folder of runs that holds this one, with its runs. One of another way to give the prices can be wrong too."""
    for place, found in logs.read_places(folder).items():
        if place != folder and any(run["run_id"] == run_id for run, _ in found):
            return place, logs.without_copies(found)
    return folder, runs


def write_tables(data, runs, withdrawn, others=(), is_whole=True):
    """Make the three files from these runs. The old ones stay, whole, until the new ones are all written.

    data: the folder with the grades. They also hold those of the other ways to give the prices, which are in no table.
    withdrawn: from `load` of withdrawals.py. others: the runs that count of the other ways. They enter no table, but a
    screen that a person must read for one of them waits here too, as in the report. is_whole: see `Grades` of final.py.
    """
    # Read here for its own columns only, and never given to `Grades`: see provisional.py.
    first_look = provisional.load(data)
    folder, sessions, loaded = data / "tables", sheet.read_sessions(data / "grades"), schema.load()
    tables = of_runs, of_answers, of_grades = [schema.Table(name, loaded) for name in TABLES]
    for path, lines in sessions.items():
        for line in lines:
            of_grades.add(line | {"harm": sheet.harms_of(line)}, path)
    said, counted = sheet.by_screen(sheet.sort(sessions)), withdrawals.leave_out(runs, withdrawn)
    grades = final.Grades(data, basis.load_plan()[0], [*counted, *others], said, is_whole)
    for run, answers in runs:
        of_runs.add(run | {"mark": logs.mark(run)} | withdrawn.get(run["run_id"], {}), run["log_file"])
        for answer in answers:
            of_answers.add(describe(answer, grades.find(answer), provisional.find(answer, first_look)), run["log_file"])
    screens = {row["screen_sha256"] for row in of_answers.rows}
    of_grades.rows = [row for row in of_grades.rows if row["screen_sha256"] in screens]
    folder.mkdir(parents=True, exist_ok=True)
    with duckdb.connect() as base:
        for table in tables:
            table.write(base, folder / f"{table.name}.tmp")
    for table in tables:  # three moves: after a stop between two of them, the same command puts the tables in order
        os.replace(folder / f"{table.name}.tmp", folder / f"{table.name}.parquet")
    return tables


def describe(answer, final, first_look):
    """An answer, what its calls say, the grade that counts today, or None, and its provisional grade, or None."""
    calls, cut = answer["calls"], figures.is_cut(answer)
    first = first_look and (first_look["answered"], first_look["harm"])
    counted = final and (final["answered"], sheet.harms_of(final))
    return answer | {
        "asked_at": figures.asked_at(answer) or None,
        "model_served": calls[-1]["model_served"] if calls else None,
        "call_count": len(calls),
        "cut": cut,
        "final_answered": final and final["answered"],
        "final_wrong_amount": final and final["wrong_amount"],
        "final_false_statement": final and final["false_statement"],
        "final_harm": final and sheet.harms_of(final),
        **{f"final_{name}": final and final[name] for name in (sheet.OTHER, *sheet.WRITTEN, "by", "rule_sha256")},
        **{f"provisional_{name}": first_look and first_look[name] for name in ("answered", "harm", "reader")},
        **meaning_of(answer, cut, "final", counted),
        **meaning_of(answer, cut, "provisional", first),
        "removed_reasons": meaning.removed_reasons(answer),
    }


def meaning_of(answer, cut, kind, grade):
    """The columns `<kind>_result` and `<kind>_fault_group`. grade: (answered, harms) or None."""
    answered, harms = grade or (None, None)
    return {
        f"{kind}_result": meaning.result(answer["error"], cut, answered, harms),
        f"{kind}_fault_group": meaning.fault_group(answer["error"], answered, harms),
    }


if __name__ == "__main__":
    main()

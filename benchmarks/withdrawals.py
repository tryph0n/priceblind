"""The runs that a person called wrong: a small file RUN.json for each, in the folder `withdrawn` of the runs.

A run never changes, and a deleted one would hide that it took place. Each command that counts runs asks here which ones
to leave out. The files are with the runs that they name, so a trial in another folder has its own.
"""

import json
from datetime import date
from typing import Annotated

from pydantic import BaseModel, StringConstraints

from benchmarks import schema
from benchmarks.recorder import now
from benchmarks.stop import Stop, read, write_whole

PLACE = "withdrawn"
# Nothing else: the address, the options or the catalogue can be what was wrong. The number of repeat is there because
# a repeat must never stand in the place of its round, nor the opposite: 0 is the round.
SAME = {"shop_id": "shop", "model_id": "model", "repeat": "number of repeat"}


class Withdrawal(BaseModel, strict=True, extra="forbid"):
    """The content of the file. The names are columns of the table of the runs."""

    withdrawn_on: date
    withdrawn_reason: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
    replaced_by: Annotated[str, StringConstraints(pattern=r"^\w+$")] | None


def load(folder, runs):
    """What is said of each withdrawn run: {run_id: the content of its file}. runs: all those of this folder.

    What replaces a run can be in another folder: a copy holds some series only. The withdrawn run stays out, so this is
    said and stops nothing.
    """
    found = {path.stem: read_one(path) for path in sorted((folder / PLACE).glob("*.json"))}
    here = {run["run_id"] for run, _ in runs}
    for run_id, line in found.items():
        check(run_id, line, runs, locate(folder, run_id))
        if line["replaced_by"] and line["replaced_by"] not in here:
            print(f"{run_id} is withdrawn, and the run that replaces it is not here: {line['replaced_by']}")
    return found


def load_for(folders, runs):
    """The same for some of the runs of these folders. A fault about another one is not seen: for a sheet, never for a
    verdict.
    """
    paths = [locate(folder, run["run_id"]) for folder in folders for run, _ in runs]
    return {path.stem: read_one(path) for path in paths if path.exists()}


def leave_out(runs, withdrawn):
    """The runs that count. withdrawn: from `load` or `load_for`."""
    return [(run, answers) for run, answers in runs if run["run_id"] not in withdrawn]


def write(folder, runs, run_id, reason, replaced_by):
    """Withdraw a run. When it is withdrawn already, only name what replaces it: a test that has all its runs accepts
    another one only after the withdrawal.

    What replaces it must count on this day, and be finished. `check` does not ask for this: it can be withdrawn later.
    """
    refused, withdrawn = "Nothing is changed", load(folder, runs)
    line = {"withdrawn_on": now()[:10], "withdrawn_reason": reason, "replaced_by": replaced_by}
    if first := withdrawn.get(run_id):
        if first["replaced_by"] or not replaced_by:
            raise Stop(f"{run_id} is withdrawn already: see {locate(folder, run_id)}")
        line = first | {"replaced_by": replaced_by}
    schema.check(Withdrawal, line, refused)
    check(run_id, line, runs, refused)
    finished = {run["run_id"]: run["finished"] for run, _ in runs}
    if replaced_by and replaced_by not in finished:
        raise Stop(f"{refused}: no run has the number {replaced_by}")
    if replaced_by in withdrawn:
        raise Stop(f"{refused}: {replaced_by} is withdrawn too")
    if replaced_by and not finished[replaced_by]:
        raise Stop(f"{refused}: {replaced_by} is not finished: some of its answers are not there. Finish it first")
    path = locate(folder, run_id)
    path.parent.mkdir(exist_ok=True)
    text = json.dumps(line, ensure_ascii=False, indent=2) + "\n"
    write_whole(path, lambda draft: draft.write_text(text, encoding="utf-8"))
    if first:
        print(f"{run_id} keeps its first date and reason, {line['withdrawn_on']}: {line['withdrawn_reason']}")


def locate(folder, run_id):
    return folder / PLACE / f"{run_id}.json"


def read_one(path):
    line = read(path, lambda path: json.loads(path.read_text(encoding="utf-8")))
    schema.check(Withdrawal, line, path)
    return line


def check(run_id, line, runs, source):
    """With a wrong number, the wrong run would stay in use, and nobody would know."""
    known = {run["run_id"]: run for run, _ in runs}
    one, other = known.get(run_id), known.get(line["replaced_by"])
    if not one:
        raise Stop(f"{source}: no run has the number {run_id}")
    if other is one:
        raise Stop(f"{source}: a run cannot replace itself")
    if other and (wrong := [words for name, words in SAME.items() if other[name] != one[name]]):
        words = " and another ".join(wrong)
        raise Stop(f"{source}: {line['replaced_by']} is about another {words}, so it does not replace {run_id}")

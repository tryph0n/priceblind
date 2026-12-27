"""What the dataset of all the runs holds after a copy. It has the same folders as the data of this machine.

Its tables are made from its own files, never from the local tables: those can hold a run that must stay here.
"""

from benchmarks import history, logs, sheet, withdrawals
from benchmarks.stop import Stop

GRADES = "grades/"
TABLES = {name: f"tables/{name}.parquet" for name in history.TABLES}
CARD = "README.md"
SUBSETS = "\n".join(f"- config_name: {name}\n  data_files: {path}" for name, path in TABLES.items())
CARD_TEXT = f"""---
configs:
{SUBSETS}
---
# Answers of language models to the customers of a shop

- `runs`: one row for each test of a model in a shop.
- `answers`: one row for each question of a run, with the screen that the customer would see.
- `grades`: what a person said of a screen. One screen can have several grades.

A run with a date in `withdrawn_on` is wrong: leave it out of each count. The keys of the questions are those of the day
of each run. `program_commit` is the commit of the program that made the run, and `benchmarks/schema.toml` in this
program says what each column means.

The folders `runs` and `grades` hold the files that the tables are made from. Each copy writes the tables and this page
again: a change made here by hand is lost.
"""


def compare(held, files, data):
    """Stop when this copy would hide a difference between the dataset and this machine. held: the names of its files.

    The program does not choose which side is right.
    """
    if there := [name for name in files if name in held and name.endswith(".eval")]:
        shown = "\n".join(there)
        raise Stop(
            f"{shown}\n\nThe dataset holds these runs already. Name only series that it does not hold. With no name,"
            " --send sends the grades and the withdrawals that you wrote since"
        )
    made = {".gitattributes", CARD, *TABLES.values()}
    if absent := [name for name in held if name not in made and not (data / name).is_file()]:
        shown = "\n".join(absent)
        raise Stop(
            f"{shown}\n\nThe dataset holds these files, and this machine does not. Get them from the dataset, or delete"
            " them there by hand if they must not come back: benchmarks/README.md gives the two commands"
        )


def compare_logs(folder, data):
    """Stop at a log that is not the same in the dataset and here. folder: the files of the dataset.

    This comes before anything reads it: the tables would take its answers, and a damaged one would get the advice for a
    log of this machine, which is to ask, and pay, its questions again.
    """
    names = [path.relative_to(folder).as_posix() for path in sorted(folder.glob("runs/*/*.eval"))]
    if other := [name for name in names if (folder / name).read_bytes() != (data / name).read_bytes()]:
        shown = "\n".join(other)
        raise Stop(
            f"{shown}\n\nThese files are not the same in the dataset and on this machine: one of the two was changed or"
            " damaged, and nothing here says which. benchmarks/README.md says how to look at both"
        )


def read_held(folder, name):
    """What the dataset holds under this name: nothing, when it has no such file. folder: its files."""
    path = folder / name
    return path.read_bytes() if path.exists() else b""


def merge(name, held, content):
    """The file to send in place of the one that the dataset holds. held: its bytes, or none.

    A file of grades has the name of a session, not of a series: another copy can have sent other lines of it.
    """
    if not name.startswith(GRADES):
        return content
    lines = dict.fromkeys([*held.splitlines(), *content.splitlines()])
    return b"".join(line + b"\n" for line in lines)


def fill(folder, files):
    """Put the checked files with those that the dataset holds, and make its tables again.

    folder: its files. Give all that changes in it: {name: bytes}. It can be the tables only, after a person deleted a
    file there, or nothing.
    """
    old = {name: read_held(folder, name) for name in (*files, *TABLES.values(), CARD)}
    new = {name: merge(name, old[name], content) for name, content in files.items()}
    for name, content in new.items():
        (folder / name).parent.mkdir(parents=True, exist_ok=True)
        (folder / name).write_bytes(content)
    every = logs.read_others(folder / "runs", [])
    if not every:
        raise Stop("The dataset holds no run yet. Name a series")
    runs = logs.without_copies(every)
    if len(runs) < len(every):
        raise Stop("The dataset would hold the same run twice. Name only series that it does not hold")
    withdrawn = withdrawals.load(folder / "runs", runs)
    history.write_tables(folder / "tables", runs, withdrawn, sheet.read_sessions(folder / GRADES))
    new |= {path: (folder / path).read_bytes() for path in TABLES.values()} | {CARD: CARD_TEXT.encode()}
    return {name: content for name, content in new.items() if content != old[name]}

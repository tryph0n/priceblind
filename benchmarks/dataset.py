"""What the dataset of all the runs holds after a copy. It has the same folders as the data of this machine.

Its tables are made from its own files, never from the local tables: those can hold a run that must stay here.
"""

from benchmarks import history, logs, replies, withdrawals
from benchmarks.stop import Stop

REPLIES = f"{replies.PLACE}/"
TABLES = {name: f"tables/{name}.parquet" for name in history.TABLES}
CARD = "README.md"
SUBSETS = "\n".join(f"- config_name: {name}\n  data_files: {path}" for name, path in TABLES.items())
CARD_TEXT = f"""---
configs:
{SUBSETS}
---
# Answers of language models to the customers of a shop

- `runs`: one row for each test of a model in a shop.
- `answers`: one row for each question of a run, and for each new try, with the screen that the customer would see.
- `grades`: what a person said of a screen. One screen can have several grades.

The columns of `answers` that begin with `final_` hold the grade that counts. It is the grade of a person when one read
the screen, the lowest one of several. When none did, it is the lower grade of two AI graders, with each mistake that
one of them saw, once they have passed a test on planted faults and on a sample that a person graded. They are empty
when no grade counts.

The columns that begin with `provisional_` hold what one AI reader said in a round made to tune the program. This reader
passed no test and no person checked it: these grades show progress, and prove nothing on a model. `provisional_reader`
names it, and the folder `provisional` holds its grades.

A run with a date in `withdrawn_on` is wrong: leave it out of each count. The keys of the questions are those of the day
of each run. `program_commit` is the commit of the program that made the run, and `benchmarks/schema.toml` in this
program says what each column means.

The folder `runs/ways` holds the answers of two other ways to give the prices to the model. No customer saw them, and no
table has them or their grades. The other files of `runs` and `grades` are those that the tables are made from. Each
copy writes the tables and this page again: a change made here by hand is lost.

The folder `graders` holds each reply of the AI graders, as it came, with the grade read from it. No table has them. A
line with a name in `planted` is about an answer that was written to test the graders: no tested model gave it. Its file
`rounds.json` says what this test was, the kind of each planted fault, and if the graders passed. `drawn.json` names the
screens that were drawn for a person among those where the graders saw nothing wrong, and `second-look.json` those that
the person saw again beside the words of the graders.
"""


def compare(held, files, data):
    """Stop when this copy would hide a difference between the dataset and this machine.

    The program does not choose which side is right, and gives no command that deletes: a run that was asked again has a
    log with another name, and each of the two logs can hold answers that the other lacks.

    held: the names of the files of the dataset. files: those to send.
    """
    made = {".gitattributes", CARD, *TABLES.values()}
    if absent := [path for path in held if path not in made and not (data / path).is_file()]:
        shown = "\n".join(absent)
        raise Stop(
            f"{shown}\n\nThe dataset holds these files, and this machine does not. A run that was asked again has a log"
            " with another name: the log there and the log here can each hold answers that the other lacks. A person"
            " must look at both before one takes the place of the other: benchmarks/README.md says how"
        )
    if there := [path for path in files if path in held and path.endswith(".eval")]:
        shown = "\n".join(there)
        raise Stop(
            f"{shown}\n\nThe dataset holds these runs already. Name only series that it does not hold. With no name,"
            " --send sends the grades and the withdrawals that you wrote since"
        )


def compare_logs(folder, data):
    """Stop at a log that is not the same in the dataset and here. folder: the files of the dataset.

    This comes before anything reads it: the tables would take its answers, and a damaged one would get the advice for a
    log of this machine, which is to ask, and pay, its questions again.
    """
    names = [path.relative_to(folder).as_posix() for path in sorted(folder.glob("runs/**/*.eval"))]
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

    A file of lines has the name of a session or of a day, not of a series: another copy can have sent other lines.
    """
    if not name.endswith(".jsonl"):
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
    places = logs.read_places(folder / "runs")
    if any(len(logs.without_copies(found)) < len(found) for found in places.values()):
        raise Stop("The dataset would hold the same run twice. Name only series that it does not hold")
    withdrawn = {place: withdrawals.load(place, found) for place, found in places.items()}
    runs = places.pop(folder / "runs")
    if not runs:
        raise Stop("The dataset holds no run of the program yet. Name a series that has one")
    others = [one for place, found in places.items() for one in withdrawals.leave_out(found, withdrawn[place])]
    history.write_tables(folder, runs, withdrawn[folder / "runs"], others, is_whole=False)
    new |= {path: (folder / path).read_bytes() for path in TABLES.values()} | {CARD: CARD_TEXT.encode()}
    return {name: content for name, content in new.items() if content != old[name]}

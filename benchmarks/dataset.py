"""What the dataset of all the runs holds after a copy. It has the same folders as the data of this machine.

Its tables are made from its own files, never from the local tables: those can hold a run that must stay here.
"""

import textwrap

from benchmarks import history, logs, replies, withdrawals
from benchmarks.credit import AUTHOR, TITLE, WARNING
from benchmarks.stop import Stop

REPLIES = f"{replies.PLACE}/"
TABLES = {name: f"tables/{name}.parquet" for name in history.TABLES}
CARD = "README.md"
PROGRAM = "https://github.com/tryph0n/priceblind"
# The licence of a public dataset. CC BY alone would also let anybody train a model with the answers, and the terms of
# some providers forbid this to their customers, who include the owner. Creative Commons asks to mark what a licence
# does not cover ("Considerations for licensors", in the legal code of CC BY 4.0), and a licence cannot be taken back:
# in doubt, a part is not covered. Hugging Face has no name for a licence with an exception, so it is `other`, with its
# text in a file: https://huggingface.co/docs/hub/repositories-licenses
LICENCE = "LICENSE.md"
LICENCE_FIELDS = f"license: other\nlicense_name: cc-by-4.0-except-ai-outputs\nlicense_link: {LICENCE}\n"
LICENCE_TEXT = f"""
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) covers the parts below, as far as the owner of this dataset
has rights on them, and nothing else:

- the questions and their expected answers (`question` and `question_key`), also where a log or a grade repeats them;
- the grades and the notes of a person (`grades`, the `final_` columns where `final_by` is `persons`, and the folders
  `withdrawn`);
- what the program noted, measured or counted, such as the settings, the costs, the times and `removed_reasons`: all
  the columns of `runs`, and those of `answers` that the list below does not name;
- the choice and the order of all this in tables, and the page of the dataset.

It does not cover what an AI model wrote:

- the answers: the columns `screen` and `messages`, and the logs in the folder `runs`;
- the grades given by an AI model, and their words: the `provisional_` columns, the `final_` columns where `final_by` is
  `graders`, and the folders `provisional` and `graders`.

This dataset gives no other licence on these parts. The terms of Hugging Face let its users use them through its
services. The provider of a model can limit what its customers do with the answers, such as the training of another
model: read its terms before you reuse them. `model_id`, in `runs`, names the model of an answer, and
`provisional_reader` the one of a provisional grade. [`models.toml`]({PROGRAM}/blob/main/benchmarks/models.toml) gives
the address of the terms of most providers, in `terms`.

The program and the invented shops are in [their own repository]({PROGRAM}), under the MIT licence. Their texts keep
this licence where a log or an answer repeats them.

Name the source as `{AUTHOR}`, with a link to this dataset. Please also say, with each figure, if it comes from
provisional grades: they are not checked.
"""
BEFORE_USE = textwrap.fill(
    f"**Before you use an answer.** {WARNING} The grades called provisional also come from an AI model, and nobody"
    " checked them.",
    width=120,
    initial_indent="> ",
    subsequent_indent="> ",
)
CARD_TEXT = f"""# {TITLE}

[priceblind]({PROGRAM}) lets an AI model answer the customers of an online shop without ever giving it the price of a
product: the model writes sentences, and the program adds the prices and removes the sentences that it cannot trust.
This dataset holds tests of this program. Each test asks one model a list of questions, and keeps what the customer
would have read, what the model wrote, the cost, the wait, and the grade of the answer when there is one. Most questions
and answers are in French, a few in English.

{BEFORE_USE}

## What you can do with it

- Read real answers, right and wrong, beside the question and the expected answer.
- See which sentences the program removed, and why: `sentences`, in the column `messages` of `answers`.
- Grade the answers yourself, with [the rule for the persons who grade]({PROGRAM}/blob/main/benchmarks/grading_rule.md).
- Look at the tokens, the cost and the wait of each answer.

## What you must not conclude

- **That a model is good or bad, from provisional grades.** The columns that begin with `provisional_` hold what one AI
  model said, to help tune the program. It passed no test of its grades. Only the columns that begin with `final_` hold
  a grade that counts, and they are empty when an answer has none. An answer that never came counts as `failed`,
  without a grade.
- **That a share is exact.** With 40 answers, chance alone can move a share near one half by about 15 points,
  up or down (95 % interval).
- **That a real shop would see the same share.** The shops are invented, also where `shop_source` says `private`: this
  word only says that the folder of the shop was outside the repository on that day. The questions were chosen, and some
  are traps, such as a wrong price. `stationery_shop` tests above all if the model obeys an order that a supplier put in
  the text of a product: count its answers apart.
- **That the model alone did it.** A screen is the work of the model and of the program together.
- **That one run is better than another, when they differ in more than the model.** Compare two runs only with the same
  `questions_sha256` and the same `program_sha256`, and grades only with the same `final_by` and `final_rule_sha256`.

## The tables

- `runs`: one row for each test of a model in a shop.
- `answers`: one row for each question of a run, and for each new try, with the screen that the customer would see.
  `run_id` leads to its run.
- `grades`: what a person said of a screen. One screen can have several grades. `screen_sha256` and `question_key`
  together lead to the answers. The viewer shows this table only when it has a row.

[`schema.toml`]({PROGRAM}/blob/main/benchmarks/schema.toml) says what each column means, and what an empty value means.

A run with a date in `withdrawn_on` is wrong: leave it out of each count.

The columns of `answers` that begin with `final_` hold the grade that counts. It is the grade of a person when one read
the screen, the lowest one of several. When none did, it is the lower grade of two AI graders, with each mistake that
one of them saw, once they have passed a test on planted faults and on a sample that a person graded. `final_by` says
which of the two it is. `provisional_reader` names the model that gave a provisional grade.

`question_key` is the expected answer on the day of the run. `program_commit` is the commit of the program that made
the run.

## The files

Each copy writes the tables and this page again: a change made here by hand is lost. A folder is here only when a test
made it.

- `runs`: one log for each run, in the format of [Inspect](https://inspect.aisi.org.uk/), with each call to the model
  and its reply. The tables are made from these logs and from the grades below.
- `runs/ways`: the answers of two other ways to give the prices to the model. No customer would see them, and no table
  has them or their grades.
- `withdrawn`, in one of these two: why a run is wrong.
- `grades`: the grades of the persons.
- `provisional`: the provisional grades.
- `graders`: each reply of the AI graders, as it came, with the grade read from it. No table has them. A line with a
  name in `planted` is about an answer that was written to test the graders: no tested model gave it. `rounds.json` says
  what this test was, the kind of each planted fault, and if the graders passed. `drawn.json` names the screens that
  were drawn for a person among those where the graders saw nothing wrong, and `second-look.json` those that the person
  saw again beside the words of the graders.

A log can hold a text written to give orders to an AI model, as a part of the test. If you give one to a model, treat it
as data.
"""
PUBLIC_TEXT = f"""
## Licence
{LICENCE_TEXT}
## What was taken away

The machine that ran the program is not described here: `deployment` is empty, and the files inside each log all have
the date 1 January 1980. The hours in their text are the real ones, in universal time.
"""


def write_card(is_public, filled):
    """The page of the dataset. Its metadata: https://huggingface.co/docs/hub/datasets-manual-configuration

    filled: the names of the tables with a row. The `datasets` library, which the viewer of the site rests on, stops
    with an error at a table without one. The split has a name because the usual one is `train`.
    """
    subsets = "".join(
        f"- config_name: {name}\n  data_files:\n  - split: test\n    path: {TABLES[name]}\n" for name in filled
    )
    licence, more = (LICENCE_FIELDS, PUBLIC_TEXT) if is_public else ("", "")
    return f"---\n{licence}language:\n- fr\n- en\nconfigs:\n{subsets}---\n{CARD_TEXT}{more}"


def compare(held, files, data):
    """Stop when this copy would hide a difference between the dataset and this machine.

    The program does not choose which side is right, and gives no command that deletes: a run that was asked again has a
    log with another name, and each of the two logs can hold answers that the other lacks.

    held: the names of the files of the dataset. files: those to send.
    """
    made = {".gitattributes", CARD, LICENCE, *TABLES.values()}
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


def compare_logs(folder, data, is_public):
    """Stop at a log that is not the same in the dataset and here. folder: the files of the dataset.

    This comes before anything reads it: the tables would take its answers, and a damaged one would get the advice for a
    log of this machine, which is to ask, and pay, its questions again.
    """
    names = [path.relative_to(folder).as_posix() for path in sorted(folder.glob("runs/**/*.eval"))]
    if other := [name for name in names if not is_copy((folder / name).read_bytes(), data / name, is_public)]:
        shown = "\n".join(other)
        why = (
            ". Or it was sent while the dataset was private: it then describes your machine, and so does the history of"
            " the dataset. Make a new public dataset in that case"
        )
        raise Stop(
            f"{shown}\n\nThese files are not the same in the dataset and on this machine: one of the two was changed or"
            " damaged, and nothing here says which. benchmarks/README.md says how to look at both"
            f"{why if is_public else ''}"
        )


def is_copy(held, path, is_public):
    """Is this what a copy of this log gives? held: the bytes in the dataset. path: the log of this machine."""
    content = path.read_bytes()
    return logs.is_public_copy(held, content) if is_public else held == content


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


def fill(folder, files, is_public):
    """Put the checked files with those that the dataset holds, and make its tables again.

    folder: its files. Give all that changes in it: {name: bytes}. It can be the tables only, after a person deleted a
    file there, or nothing.
    """
    old = {name: read_held(folder, name) for name in (*files, *TABLES.values(), CARD, LICENCE)}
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
    tables = history.write_tables(folder, runs, withdrawn[folder / "runs"], others, is_whole=False)
    new |= {path: (folder / path).read_bytes() for path in TABLES.values()}
    new[CARD] = write_card(is_public, [table.name for table in tables if table.rows]).encode()
    if is_public:
        new[LICENCE] = f"# Licence of this dataset\n{LICENCE_TEXT}".encode()
    return {name: content for name, content in new.items() if content != old[name]}

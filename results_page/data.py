"""Writes the data file of the page, from the tables and with the commit of the dataset that holds them.

    uv run --group bench python -m results_page.data --tables TABLES --commit HASH --out data.json

It needs no key and sends nothing. The file holds the rows and no figure: a visitor filters as they like, so the page
calculates. What does not depend on a filter is decided here, once: the rounds, who graded, which answer is right.
"""

import argparse
import json
import re
from collections import Counter

from benchmarks.figures import is_right_in_the_table
from benchmarks.recorder import is_unchecked
from benchmarks.stop import Stop, whole_path, write_whole
from results_page import rounds, tables

LOCAL = "local"
# The number of the form of data.json. Change it with each change of FIELDS: a page that reads another one says so.
FORMAT = 1
# Of a run, what the page shows as the tables give it. A value in JSON stays a text: a query can then look for it.
OF_A_RUN = (
    *("run_id", "series", "started_at", "log_file", "model_id", "model_asked", "model_options", "timeout"),
    *("provider", "host", "serving", "input_usd_per_mtok", "output_usd_per_mtok", "program_commit", "program_sha256"),
    *("shop_id", "shop_sha256", "shop_type", "shop_language", "shop_products", "questions", "questions_sha256"),
)
OF_AN_ANSWER = ("question_id", "attempt", "question_kind", "screen", "error", "cut", "cost_usd", "wait_seconds")
# All the fields of the file, {location: names}. The check of the site refuses any other one.
FIELDS = {
    "": ("format", "is_invented", "dataset_commit", "rounds", "runs", "left_out", "sources", "questions", "answers"),
    "rounds": ("key", "started_at", "program_sha256", "program_commits"),
    "runs": (*OF_A_RUN, "served", "round", "sources"),
    "left_out": (*OF_A_RUN, "reason"),
    "sources": ("key", "graded_by", "rule_sha256", "grader"),
    "questions": ("shop_id", "question", "question_key"),
    "answers": ("run", "question_index", *OF_AN_ANSWER, "removed_sentences", "is_shortened", "grades"),
    "answers.grades": ("source", "answered", "harm", "right", "graded_by"),
}


def main():
    given = read_command()
    try:
        data = make_data(*tables.load(given.tables), given.commit)
        write_whole(given.out, lambda draft: draft.write_text(write_json(data), encoding="utf-8"))
    except Stop as problem:
        raise SystemExit(f"{problem}\nNothing was written") from None
    print(f"{len(data['rounds'])} rounds, {len(data['runs'])} runs, {len(data['left_out'])} left out: {given.out}")


def read_command():
    parser = argparse.ArgumentParser(prog="python -m results_page.data", description=__doc__.partition("\n")[0])
    parser.add_argument(
        "--tables", type=whole_path, required=True, help="the folder of runs.parquet and answers.parquet"
    )
    parser.add_argument(
        "--commit",
        type=read_commit,
        required=True,
        help=f"the commit of the dataset, whole, or {LOCAL} for tables that are in no commit",
    )
    parser.add_argument("--out", type=whole_path, required=True, help="the file to write, in the place of an older one")
    return parser.parse_args()


def read_commit(text):
    """The commit that the page names, or None for tables that are in no commit."""
    if text != LOCAL and not re.fullmatch("[0-9a-f]{40}", text):
        raise argparse.ArgumentTypeError(f"give the 40 signs of a commit of the dataset, or {LOCAL}")
    return None if text == LOCAL else text


def write_json(data):
    return json.dumps(data, ensure_ascii=False, allow_nan=False, separators=(",", ":"), default=write_time)


def write_time(time):
    return time.isoformat()


def make_data(runs, answers, commit, is_invented=False):
    """The whole data file. runs, answers: rows of the tables, from `load` of tables.py.

    format: FORMAT. is_invented: true only for the rounds that `see` makes up: no site is published with it.
    dataset_commit: None when the tables are in no commit.
    rounds: the oldest first. A run gives the index of its round in this list, an answer that of its run and question.
    sources: who gave the grades, one line for each pair that never shares a figure. A grade gives its index.
    key: the name of a round or of a source in an address, where an index would move with each run that is added or left
    out. The key of a round is its first run: it changes when this run is left out, or when an older run of the same
    round is added. The key of a source says who gave the grades of a round: it changes when persons read a round that
    only the AI graders had read, or a later series of it, and when AI graders read a round that only persons had read.
    questions: a question is one line as long as its shop, its words and its expected answer stay the same.
    answers: one list for each column, all in the same order.
    left_out: the runs that no figure counts, with the reason. Their answers are not in the file.
    """
    of_run = {}
    for answer in answers:
        of_run.setdefault(answer["run_id"], []).append(answer)
    kept, left_out = [], []
    for run in sorted(runs, key=rounds.by_start):
        run = run | {"served": rounds.list_served(of_run.get(run["run_id"], ()))}
        reason = rounds.why_left_out(run)
        if reason:
            left_out.append(pick(run, OF_A_RUN) | {"reason": reason})
        else:
            kept.append(run)
    if not kept:
        raise Stop("No run can be shown: each one is unfinished, marked or withdrawn")
    sources, questions = Indexes(), Indexes()
    shown_runs, shown_rounds, rows = [], [], []
    for number, round_runs in enumerate(rounds.make_rounds(kept)):
        shown_rounds.append(
            {
                "key": round_runs[0]["run_id"],
                "started_at": round_runs[0]["started_at"],
                "program_sha256": round_runs[0]["program_sha256"],
                "program_commits": list(dict.fromkeys(run["program_commit"] for run in round_runs)),
            }
        )
        final = rounds.find_final_sources(answer for run in round_runs for answer in of_run.get(run["run_id"], ()))
        for run in round_runs:
            mine = of_run.get(run["run_id"], [])
            asked = number_questions(run["shop_id"], mine)
            some = [describe(answer, final, sources) for answer in mine]
            for answer, row in zip(mine, some, strict=True):
                rows.append(
                    row | {"run": len(shown_runs), "question_index": questions.find(asked[answer["question_id"]])}
                )
            graded_by = sorted({grade["source"] for row in some for grade in row["grades"]})
            shown_runs.append(pick(run, OF_A_RUN) | {"served": run["served"], "round": number, "sources": graded_by})
    return {
        "format": FORMAT,
        "is_invented": is_invented,
        "dataset_commit": commit,
        "rounds": shown_rounds,
        "runs": shown_runs,
        "left_out": left_out,
        "sources": [describe_source(*source) for source in sources.keys],
        "questions": [dict(zip(FIELDS["questions"], key[:3], strict=True)) for key in questions.keys],
        "answers": {name: [row[name] for row in rows] for name in FIELDS["answers"]},
    }


def describe_source(graded_by, rule, grader):
    return {
        "key": f"{graded_by}:{grader if graded_by == rounds.PROVISIONAL else rule}",
        "graded_by": graded_by,
        "rule_sha256": rule,
        "grader": grader,
    }


class Indexes:
    """Gives each new key the next index of a list, and an old one its own."""

    def __init__(self):
        self.keys = {}

    def find(self, key):
        return self.keys.setdefault(key, len(self.keys))


def pick(row, names):
    return {name: row[name] for name in names}


def number_questions(shop, answers):
    """{question_id: what makes it the same question in another run}, for one run.

    The number at the end is for a question that a shop asks twice in the same words, under two names.
    """
    seen, found = Counter(), {}
    for answer in answers:
        if answer["question_id"] not in found:
            words = shop, answer["question"], answer["question_key"]
            seen[words] += 1
            found[answer["question_id"]] = (*words, seen[words])
    return found


def describe(answer, final, sources):
    """An answer as the page needs it. removed_sentences: each sentence that the program took away, with the reason.

    is_shortened: did the program choose to take a sentence away? Not when the safety check failed: it then took all of
    them without a look, so this says nothing on its choice, and `count_rules` of benchmarks/figures.py says the same.
    final: from `find_final_sources` of rounds.py, for the round of this answer.
    grades: at most one that counts and one that is provisional. `right` is None when a full answer has a grader who
    did not say which faults it holds: nobody can call it right, or wrong.
    """
    grades = []
    if answer["final_answered"] is not None:
        rule = answer["final_rule_sha256"]
        source = sources.find((final[rule], rule, None))
        grades.append(read_grade(answer, "final", source) | {"graded_by": answer["final_by"]})
    if answer["provisional_answered"] is not None:
        source = sources.find((rounds.PROVISIONAL, None, answer["provisional_reader"]))
        grades.append(read_grade(answer, "provisional", source) | {"graded_by": rounds.PROVISIONAL})
    messages = json.loads(answer["messages"])
    removed_sentences = [
        [one["sentence"], one["removed"]] for message in messages for one in message["sentences"] if one["removed"]
    ]
    return pick(answer, OF_AN_ANSWER) | {
        "removed_sentences": removed_sentences,
        "is_shortened": bool(removed_sentences) and not is_unchecked({"messages": messages}),
        "grades": grades,
    }


def read_grade(answer, kind, source):
    grade = {"answered": answer[f"{kind}_answered"], "harm": answer[f"{kind}_harm"]}
    right = is_right_in_the_table(answer["error"], answer["cut"], grade)
    return {"source": source, **grade, "right": None if right and grade["harm"] is None else right}


if __name__ == "__main__":
    main()

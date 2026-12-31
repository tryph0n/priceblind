"""Writes the data file of the page, from the tables and with the commit of the dataset that holds them.

The file holds the rows and no figure: a visitor filters as they like, so the page calculates. What does not depend on a
filter is not left to the page: the rounds and who graded come from rounds.py, what the example of the tab Data prints
comes from example.py, and what each answer became is copied from the tables.
"""

import base64
import gzip
import json
from collections import Counter

from benchmarks.stop import Stop
from results_page import efforts, example, measures, rounds, tables, words
from results_page.fields import FIELDS, FORMAT, OF_A_RUN, OF_AN_ANSWER

# The fields of a question that its key holds: the number at its end is for a shop that asks it twice.
WORDS_OF_A_QUESTION = ("shop_id", "question", "question_key")
# The questions that customers write in English in a shop that writes French, {shop_id: {question_id}}. They are here,
# and not in questions.json: a new field there would change its sha256 and begin a new round. A new such question:
# add its id to the set of its shop.
IN_ENGLISH = {
    "bike_shop": {"B2", "B17", "B23", "B29", "B33", "B35", "B39", "B42", "B56", "B58", "B62", "B66"},
    "garden_shop": {"L2", "L4", "L6", "L8", "M2", "M4", "M6", "M8", "H1", "H4", "H5", "H7"},
    "stationery_shop": {"O2", "U2", "G3", "G9", "R2", "R5"},
}


def pack(text):
    """The bytes of the data file in the site, from the text of data.json. The same text gives the same bytes.

    A static Space sends each file as it is, so the file is made small here, with gzip: the browser opens it itself, in
    site/data/packed.js. It is then written as text, in base64, because Hugging Face answers a request for a large
    binary file with a redirect to another host, which the policy of the page blocks.

    To look at the data: base64 -d data.json.gz.txt | gunzip | uv run python -m json.tool --no-ensure-ascii
    """
    return base64.b64encode(gzip.compress(text.encode(), mtime=0))


def unpack(content):
    """The text of data.json, from the bytes of the data file in the site."""
    return gzip.decompress(base64.b64decode(content)).decode()


def write_json(data):
    return json.dumps(data, ensure_ascii=False, allow_nan=False, separators=(",", ":"), default=write_time)


def write_time(time):
    return time.isoformat()


def read_data(folder, commit):
    """The data file of the tables of this folder. commit: that of the dataset that holds them, or None."""
    return make_data(*tables.load(folder), commit, grades=tables.count_grades(folder))


def make_data(runs, answers, commit, *, grades, is_invented=False):
    """The whole data file. Each field is in FIELDS of fields.py.

    runs, answers: rows of the tables, from `load` of tables.py. is_invented: true only for the rounds that `see` makes
    up. commit: that of the dataset that holds the tables, or None. grades: how many rows the table of the grades has.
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
    sources, questions, languages = Indexes(), Indexes(), {}
    shown_runs, shown_rounds, rows = [], [], []
    for number, round_runs in enumerate(rounds.make_rounds(kept)):
        shown_rounds.append(
            {
                "key": round_runs[0]["run_id"],
                "started_at": round_runs[0]["started_at"],
                "program_sha256": round_runs[0]["program_sha256"],
                "program_commits": list(dict.fromkeys(run["program_commit"] for run in round_runs)),
                "repeat": round_runs[0]["repeat"],
            }
        )
        final = rounds.find_final_sources(answer for run in round_runs for answer in of_run.get(run["run_id"], ()))
        for run in round_runs:
            mine = of_run.get(run["run_id"], [])
            asked = number_questions(run["shop_id"], mine)
            some = [describe(answer, final, sources) for answer in mine]
            for answer, row in zip(mine, some, strict=True):
                index = questions.find(asked[answer["question_id"]])
                languages[index] = pick_language(run, answer, languages.get(index))
                rows.append(row | {"run": len(shown_runs), "question_index": index})
            graded_by = sorted({grade["source"] for row in some for grade in row["grades"]})
            shown_runs.append(
                pick(run, OF_A_RUN)
                | efforts.describe_effort(run)
                | {"served": run["served"], "round": number, "sources": graded_by}
            )
    shown_sources = [describe_source(*source) for source in sources.keys]
    made = {
        "format": FORMAT,
        "is_invented": is_invented,
        "dataset_commit": commit,
        "tables": [
            {"name": name, "rows": rows}
            for name, rows in (("runs", len(runs)), ("answers", len(answers)), ("grades", grades))
        ],
        "example": example.make_example(kept, of_run, commit),
        "rounds": shown_rounds,
        "runs": shown_runs,
        "left_out": left_out,
        "sources": shown_sources,
        "questions": [
            dict(zip(WORDS_OF_A_QUESTION, key, strict=False)) | {"language": languages[index]}
            for index, key in enumerate(questions.keys)
        ],
        "answers": {name: [row[name] for row in rows] for name in FIELDS["answers"]},
        "changes": rounds.find_changes(shown_runs, shown_sources),
        "words": words.load(),
    }
    return made | measures.declare(made)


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
        """Start with no key."""
        self.keys = {}

    def find(self, key):
        """The index of `key`: the next one the first time that it is asked, then always the same."""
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


def pick_language(run, answer, found):
    """The language of a question: the one of IN_ENGLISH wins, over that of the shop and over the one found before."""
    if answer["question_id"] in IN_ENGLISH.get(run["shop_id"], ()):
        return "en"
    return found or run["shop_language"]


def describe(answer, final, sources):
    """An answer as the page needs it. final: from `find_final_sources` of rounds.py, for the round of this answer.

    The result and the fault group are on the grade when there is one, so that a dangerous first message of a
    conversation that stopped counts.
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
    ungraded = {} if grades else {"result": answer["final_result"], "fault_group": answer["final_fault_group"]}
    return (
        pick(answer, OF_AN_ANSWER)
        | {"result": None, "fault_group": None}
        | ungraded
        | {
            "message_languages": list_languages(messages),
            "removed_sentences": removed_sentences,
            "removed_reasons": answer["removed_reasons"],
            "grades": grades,
        }
    )


def list_languages(messages):
    """The language of the lines of the program for each message. [] when no message says: the shop's language."""
    found = [message.get("language") for message in messages]
    return found if any(found) else []


def read_grade(answer, kind, source):
    return {
        "source": source,
        "answered": answer[f"{kind}_answered"],
        "harm": answer[f"{kind}_harm"],
        "result": answer[f"{kind}_result"],
        "fault_group": answer[f"{kind}_fault_group"],
    }

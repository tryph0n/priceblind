"""What a verdict rests on, and the only place that says if it still stands: the report and the calculator ask here.

A verdict is about one test: the limits that stood before its first question, its questions with their keys, the
grading rule, and all the runs of this model by this program. When one of them is another one now, or is left out, there
is no verdict, and there is a reason. A grade for another key or another rule is no grade: see `fits` of sheet.py.
"""

import hashlib
import json
import tomllib
from pathlib import Path

from benchmarks import advice, sheet
from benchmarks.stop import read

RULES = Path(__file__).with_name("advice.toml")
PROGRAM = Path(__file__).resolve().parents[1] / "priceblind"
# When one of these changes, two runs cannot be counted together. The prices can change: they are not an answer.
SAME_TEST = {
    "shop_files_sha256": "the files of the shop",
    "shop_sha256": "the products or the settings of the shop",
    "program_sha256": "the code of priceblind/",
    "protocol": "the plan of the test",
    "way_sha256": "the rules of this way to give the prices, in ways.py",
    "limits": "the limits in advice.toml",
    "deployment": "this machine or --country",
}
SAME_MODEL = {
    "host": "url",
    "model_asked": "name",
    "api": "api",
    "model_options": "options",
    "timeout": "timeout",
    "serving": "serving",
}
SAME_ROUND = ("shop_id", "program_sha256", *SAME_MODEL)  # what makes a second try, with the number of repeat
NEW_TEST = (
    "A new test needs a change that asks for one (docs/going-live.md, 'Which change asks for a new test') or, when"
    " no limit stopped the last one, only new questions"
)


def load_plan():
    """The first test, and the bills that are compared: (plan, month)."""

    def parse(path):
        rules = tomllib.loads(path.read_text(encoding="utf-8"))
        return rules["first_test"], rules["month"]

    return read(RULES, parse)


def describe_start(plan):
    """What a run writes down before its first question, so that nobody can move the limits after the answers."""
    return {
        "limits": describe_limits(plan),
        "grading_rule_sha256": sheet.hash_rule(),
        "filter_rule_sha256": hash_decision(plan, "filter"),
        "prices_rule_sha256": hash_decision(plan, "prices"),
        "graders_rule_sha256": hash_decision(plan, "graders"),
    }


def find_doubts(run, answers, plan, present):
    """Why these answers give no verdict today, not even a stop by a limit. Empty: they give one.

    present: {shop_id: {question: its line in questions.json}}, for the shops that were given to the command.
    """
    shop, doubts = run["shop_id"], []
    if run.get("limits") != describe_limits(plan):
        doubts.append("the limits in advice.toml are not those that stood when this test began")
    if shop not in present:
        doubts.append(f"the questions and the keys of {shop} can have changed: add --shops and its folder")
    elif gone := sorted({answer["question_id"] for answer in answers if answer["question"] not in present[shop]}):
        doubts.append(f"questions that changed since they were asked: {', '.join(gone)}")
    return doubts


def find_decision_doubts(runs, plan, name):
    """Why these runs do not give this decision today, "filter", "prices" or "graders". The verdict on their model does
    not depend on it.
    """
    if any(run.get(f"{name}_rule_sha256") != hash_decision(plan, name) for run in runs):
        return [
            f"the block first_test.{name} of advice.toml, wording included, is not the one that stood when a run of the"
            " test began: put it back"
        ]
    return []


def find_tries(run, questions, others):
    """What this program already asked this model in this shop: (runs with one of these questions, runs with none).

    Another program, other options or another number of repeat make another candidate. Other limits, files or another
    country do not: a repeat is compared with its round by `find_changes`, which sees them.
    """
    again, apart = [], []
    for other, answers in others:
        if answers and all(other.get(name) == run.get(name) for name in (*SAME_ROUND, "repeat")):
            known = any(answer["question"] in questions for answer in answers)
            (again if known else apart).append((other, answers))
    return again, apart


def split_repeats(runs):
    """Set the repeats apart, before anything counts the runs: (the runs of the rounds, the repeats).

    runs: [(run, answers), ...]. The verdict, the filter and the prices are worked out from the first list alone, so a
    repeat decides nothing, whether it was given to the command or only lies in the folder. Each list keeps the order
    of `runs`. A verdict that a repeat could change would let a second try replace a first one that failed.
    """
    rounds, repeats = [], []
    for found in runs:
        (repeats if found[0]["repeat"] else rounds).append(found)
    return rounds, repeats


def find_repeats(run, repeats, any_way=False):
    """The repeats of the round of this run: those of the same shop, test and model. repeats: from `split_repeats`.

    any_way: also those that gave the prices another way, which the rules of the way alone tell apart.
    """
    same = ("shop_id", *(SAME_TEST.keys() - {"way_sha256"} if any_way else SAME_TEST), *SAME_MODEL)
    return [found for found in repeats if all(found[0].get(name) == run.get(name) for name in same)]


def find_changes(run, facts, names=SAME_TEST | SAME_MODEL):
    """What is another one in these facts than in this run, in words. names: facts to compare, from this file."""
    return [words for name, words in names.items() if run.get(name) != facts[name]]


def group(runs, names):
    """The runs that have the same values for these names."""
    found = {}
    for run, answers in runs:
        same = json.dumps([run.get(name) for name in names], sort_keys=True)
        found.setdefault(same, []).append((run, answers))
    return list(found.values())


def name_series(runs):
    return sorted({run["series"] for run, _ in runs})


def recall(who, apart):
    """The rule on earlier tests with other questions. A person applies it: their keys can have left questions.json."""
    return (
        f"{who}, other questions by the same program in {', '.join(apart)}: if a limit stopped them, this verdict"
        " counts only after a change that asks for a new test"
    )


def settle(verdict, doubts, again):
    """The verdict of advice.py with why it is `refused`: a list, empty when it stands.

    again: the series left out where this program asked this model one of these questions. A stop by a limit stands
    without them, because a fault that was seen stays seen. A model cannot go on without them: a second try would
    replace the first one. A test that is not whole says it too, before somebody pays for the rest.
    """
    refused = list(doubts)
    if again:
        problem = (
            f"this program also asked this model some of these questions in {', '.join(again)}: give every run of the"
            f" test. {NEW_TEST}"
        )
        if verdict["passed"]:
            refused.append(problem)
        if verdict["passed"] is None:
            verdict = verdict | {"missing": [*verdict["missing"], problem]}
    if not refused:
        return verdict | {"refused": []}
    stops = {name: stop | {"holds": None} for name, stop in verdict["stops"].items()}
    return verdict | {"stops": stops, "passed": None, "refused": refused}


def list_changes(run):
    """What is another one now and does not stop a verdict. The report says it."""
    if run["program_sha256"] != hash_program():
        yield (
            "The code of priceblind/ has changed since: this result is about the program of that day."
            " This alone does not end it: 'Which change asks for a new test', in docs/going-live.md, says which"
            " change does."
        )
    if run.get("grading_rule_sha256") != sheet.hash_rule():
        yield "grading_rule.md has changed since the first question: only grades for the present one count."


def describe_basis(runs, answers):
    """What the calculator keeps beside published figures, to know later if they still stand."""
    return {
        "runs": [run["run_id"] for run in runs],
        "program_sha256": runs[0]["program_sha256"],
        "grading_rule_sha256": sheet.hash_rule(),
        "questions": " ".join(
            sorted({hash_question(answer["question"], answer["question_key"]) for answer in answers})
        ),
    }


def why_outdated(rests_on, questions, withdrawn=()):
    """Why published figures do not stand any more, for the present lines of questions.json. None: they stand.

    withdrawn: the numbers of the withdrawn runs.
    """
    if wrong := [run_id for run_id in rests_on["runs"] if run_id in withdrawn]:
        return f"a run of its test is withdrawn, {', '.join(wrong)}"
    if rests_on["grading_rule_sha256"] != sheet.hash_rule():
        return "its grades follow an older grading_rule.md"
    if not {*rests_on["questions"].split()} <= {hash_question(line["question"], line["key"]) for line in questions}:
        return "a question or a key of its test has changed"
    return None


def is_second_try(first, second):
    """If the same program gave these two results, and the second one leaves out runs of the first one."""
    return first["program_sha256"] == second["program_sha256"] and not {*first["runs"]} <= {*second["runs"]}


def hash_question(question, key):
    return hashlib.sha256(json.dumps([question, key]).encode()).hexdigest()[:8]


def describe_limits(plan):
    """All that a verdict depends on. Another title is not another limit."""
    return {
        "decided": str(plan["decided"]),
        "questions": plan["questions"],
        "kinds": plan.get("kinds", {}),
        "runs": plan["runs"],
        "stops": {
            name: {word: value for word, value in stop.items() if word != "title"} | {"of": advice.size_of(stop, plan)}
            for name, stop in plan["stops"].items()
        },
    }


def hash_decision(plan, name):
    """All that its table says, wording included. A hash: the limits are published, this is not."""
    return hashlib.sha256(json.dumps(plan.get(name), sort_keys=True).encode()).hexdigest()


def hash_program():
    content = hashlib.sha256()
    for path in sorted(PROGRAM.glob("*.py")):
        content.update(f"{path.name}\0{hashlib.sha256(path.read_bytes()).hexdigest()}\n".encode())
    return content.hexdigest()

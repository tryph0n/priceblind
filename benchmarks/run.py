"""Asks each question of each shop to each model, through the whole program. Guide: benchmarks/README.md

uv run --env-file FILE --group bench python -m benchmarks.run SERIES --models NAME ... --country FR
"""

import argparse
import itertools
import math
import os
import platform
import re
import shlex
import sys
from pathlib import Path

from benchmarks import basis, logs, models, schema, shops, ways, withdrawals
from benchmarks.recorder import Budget, Recorder
from benchmarks.repository import git
from benchmarks.stop import Stop, note_interrupt, say

CODE = ("priceblind", "benchmarks")


def main():
    given = read_command()
    try:
        tests = prepare(given)
    except Stop as problem:
        raise SystemExit(str(problem)) from None
    say_what_is_left(tests, given.limit)
    budget = Budget(given.limit)
    try:
        with note_interrupt() as reasons:
            for test in tests:
                ask_the_rest(*test, budget, reasons)
    except Stop as problem:
        raise SystemExit(f"{problem}.\nNot finished. The same command asks only what is left") from None
    if given.repeat:
        print(
            f"All is asked. This is repeat {given.repeat}: it gives no verdict, and nobody has to read it, so no sheet"
            " of a reader. The AI graders (benchmarks.graders) and the provisional grades (benchmarks.provisional)"
            " grade it"
        )
        return
    print(
        "All is asked. Next, before the report, which shows results: uv run --group bench python -m benchmarks.grade"
        f" {shlex.join(repeat_folders(given))} --reader 1"
    )


def read_command():
    parser = argparse.ArgumentParser(prog="python -m benchmarks.run", description=__doc__.partition("\n")[0])
    parser.add_argument(
        "series",
        type=series,
        help="name of the test, for example 2027-06-morning. The same name again asks what is left, a conversation from"
        " its first message",
    )
    parser.add_argument("--models", nargs="+", required=True, metavar="NAME", help="blocks of benchmarks/models.toml")
    parser.add_argument("--shops", nargs="+", default=[shops.GARDEN], metavar="FOLDER")
    parser.add_argument(
        "--ways",
        nargs="+",
        default=[ways.BLIND],
        choices=ways.WAYS,
        help="how the AI gets the prices, to compare the program with two others: blind, the program, by default",
    )
    parser.add_argument(
        "--repeat",
        type=repeat,
        default=0,
        metavar="N",
        help="ask a round again on purpose, to see how much a model drifts: 1 for the first time, 2 for the next."
        " 0, the round itself, by default. It needs the round, with nothing changed since",
    )
    parser.add_argument("--limit", type=dollars, default=1.0, help="dollars that this command can spend, 1 by default")
    parser.add_argument("--country", type=country, required=True, help="where this machine is: FR, DE... (ISO 3166-1)")
    parser.add_argument("--runs", type=Path, default=logs.RUNS, help=f"where the results go, {logs.RUNS} by default")
    return parser.parse_args()


def repeat_folders(given):
    """The words with which benchmarks.grade finds this series, and the keys of these shops."""
    yield given.series
    if given.shops != [shops.GARDEN]:
        yield from ["--shops", *given.shops]
    if given.runs != logs.RUNS:
        yield from ["--runs", str(given.runs)]


def series(text):
    if not re.fullmatch(r"\w[\w.-]*", text):
        raise argparse.ArgumentTypeError("letters, digits, '-', '_' and '.' only: it is the name of a folder")
    if text.lower() in (withdrawals.PLACE, ways.PLACE):  # some systems give one folder for both writings
        raise argparse.ArgumentTypeError(f"{text} is a folder of runs that are left out: give another name")
    return text


def repeat(text):
    if not re.fullmatch(r"\d+", text):
        raise argparse.ArgumentTypeError("a whole number, 0 or more: 1 for the first repeat of a round")
    return int(text)


def dollars(text):
    if not 0 < (limit := float(text)) < math.inf:
        raise argparse.ArgumentTypeError("a number of dollars above 0")
    return limit


def country(text):
    if not re.fullmatch("[A-Z]{2}", text):
        raise argparse.ArgumentTypeError("two capital letters, such as FR")
    return text


def prepare(given):
    """What is left to ask, way after way. Everything is checked here, before the first call of the first model."""
    settings = models.load()
    blocks = {name: models.choose(settings, name) for name in dict.fromkeys(given.models)}
    connected = {name: models.connect(name, block) for name, block in blocks.items()}
    plan, _ = basis.load_plan()
    program = describe_program() | basis.describe_start(plan)
    program |= {"deployment": describe_machine(given.country), "stops": []}
    if problem := logs.mark(program):
        print(f"MARKED, not to be published: {problem}")
    refuse_series_of_another_number(given)
    chosen, tests = shops.load(given.shops), []
    for shop in chosen:
        if unknown := [f"{name} ({words})" for name, words in shops.ABOUT.items() if not shop.facts[name]]:
            print(
                f"{shop.id}: no later comparison will know {' and '.join(unknown)}. To say it, write"
                f" {shop.path / 'about.json'} before the first run of a test: all its runs need the same files"
            )
    for way in dict.fromkeys(given.ways):
        folder = ways.locate(given.runs.expanduser().resolve(), way) / given.series
        before = {(run["model"], run["shop_id"]): (run, answers) for run, answers in logs.read_series(folder)}
        everyone = logs.read_others(folder.parent, [folder])
        withdrawn = withdrawals.load(folder.parent, [*everyone, *before.values()])
        others = withdrawals.leave_out(everyone, withdrawn)  # another run can take the place of a wrong one
        for shop, (name, block) in itertools.product(chosen, blocks.items()):
            questions = ways.choose_questions(way, shop.questions)
            facts = program | shop.facts | describe_model(name, block, settings)
            facts |= {"way": way, "way_sha256": ways.hash_way(way), "repeat": given.repeat}
            run, answers = before.get((name, shop.id), (None, []))
            if run and run["run_id"] in withdrawn:
                raise Stop(
                    f"{name} in {shop.id}: the run of this series is withdrawn. To ask another one in its place, give"
                    " another name of series, then name it with benchmarks.history --withdraw and --replaced-by. To"
                    f" take the withdrawal back, delete {withdrawals.locate(folder.parent, run['run_id'])}, then type"
                    " this command again"
                )
            if given.repeat:
                refuse_repeat(facts, everyone, withdrawn)
            tried = [*others, (run, answers)] if answers else others
            refuse_second_try(facts, questions, tried, plan["runs"] if answers else plan["runs"] - 1)
            if run:
                facts = go_on(run, facts)
            schema.check_facts(facts, f"{name} in models.toml, or {shop.path / 'about.json'}")
            tests.append((folder, shop, questions, connected[name], facts, answers))
    return tests


def refuse_series_of_another_number(given):
    """A series belongs to one round: every run of its name, of any model, shop and way, has this number."""
    for way, place in zip(ways.WAYS, ways.list_places(given.runs.expanduser().resolve()), strict=True):
        for run, _ in logs.read_series(place / given.series):
            if run["repeat"] != given.repeat:
                raise Stop(
                    f"{given.series} holds a run of {run['model']} in {run['shop_id']}"
                    f"{'' if way == ways.BLIND else f', prices {way}'} that is {name_round(run['repeat'])}, and this"
                    f" command asks {name_round(given.repeat)}. A series belongs to one round: give another name of"
                    " series"
                )


def name_who(facts):
    """The model, the shop and, when it is not the program, the way to give the prices."""
    return f"{facts['model']} in {facts['shop_id']}" + (
        "" if facts["way"] == ways.BLIND else f", prices {facts['way']}"
    )


def name_round(number):
    return "the round" if number == 0 else f"repeat {number}"


def refuse_repeat(facts, everyone, withdrawn):
    """A repeat shows a drift only on the test of its round: stop at a number that has no round to compare with.

    everyone: the runs of this way in the folder, withdrawn ones too. withdrawn: from `load` of withdrawals.py.
    The model is its block of models.toml, whatever the program and the options of this run: the next check names
    what changed.
    """
    who, number = name_who(facts), facts["repeat"]
    before, mine = name_round(number - 1), (facts["model"], facts["shop_id"])
    asked = [
        (run, answers)
        for run, answers in everyone
        if (run["model"], run["shop_id"]) == mine and run["repeat"] == number - 1
    ]
    counted = [run for run, _ in withdrawals.leave_out(asked, withdrawn) if run["finished"]]
    first = (
        "ask the round of this model in this shop first, without --repeat and in another series"
        if number == 1
        else f"ask {before} first, in another series"
    )
    if not asked:
        never = f"{who}: repeat {number} needs {before}, and this model was never asked it in this shop"
        raise Stop(f"{never}. {first.capitalize()}")
    if not counted:
        gone = [run["series"] for run, _ in asked if run["run_id"] in withdrawn]
        stopped = [run["series"] for run, _ in asked if not run["finished"]]
        raise Stop(
            f"{who}: repeat {number} needs a finished run of {before} that is not withdrawn. Withdrawn:"
            f" {', '.join(gone) or 'none'}. Not finished: {', '.join(stopped) or 'none'}. Finish a run with its own"
            f" command, or: {first}"
        )
    changes = [basis.find_changes(run, facts) for run in counted]
    if all(changes):
        last, changed = max(
            zip(counted, changes, strict=True), key=lambda found: (found[0]["started_at"], found[0]["log_file"])
        )
        new = f", a new test ({basis.NEW_TEST})" if number == 1 else ""
        raise Stop(
            f"{who}: {', '.join(changed)} changed since {before}, in {last['series']}: with a change, a difference"
            f" would not show a drift. {say_put_back(changed, last, before)}. Or ask {before} again with the present"
            f" program and settings, in another series{new}"
        )


def say_put_back(changed, run, before):
    """What to do to ask as this run did. changed: from `find_changes` of basis.py. before: what this run is called."""
    machine = basis.SAME_TEST["deployment"]
    put_back, commit = [], run["program_commit"] or "none: the run is marked"
    if machine in changed:
        put_back.append(f"use the machine and the --country of {before}")
    if rest := [words for words in changed if words != machine]:
        put_back.append(f"put {', '.join(rest)} back: the commit of {before} is {commit}")
    return "; ".join(put_back).capitalize()


def refuse_second_try(facts, questions, tried, most):
    """Nobody pays for a run after which no model goes on: the report would say it too late, see `settle` of basis.py.

    tried: the runs of the folder. most: how many of them can be of this test.
    """
    again, apart = basis.find_tries(facts, {line["question"] for line in questions}, tried)
    who, begun = name_who(facts), [run for run, _ in again]
    series = ", ".join(basis.name_series(again))
    choice = f"{basis.NEW_TEST}. For a trial, give another folder to --runs"
    changed = {words for run in begun for words in basis.find_changes(run, facts, basis.SAME_TEST)}
    if changed:
        raise Stop(
            f"{who}: {', '.join(sorted(changed))} changed since this program asked it some of these questions, in"
            f" {series}. No model goes on after a second try: put the change back. {choice}"
        )
    if len({run["run_id"] for run in begun}) > most:
        raise Stop(
            f"{who}: this program began all the runs of the test already, in {series}. No model goes on after one more:"
            " finish one of these if it stopped, or, if the conditions of one were wrong, withdraw it with"
            f" benchmarks.history --withdraw. {choice}"
        )
    if apart:
        print(basis.recall(who, basis.name_series(apart)))


def go_on(run, facts):
    """The facts of a run that began earlier: the prices and the commit stay those of its first day."""
    if changed := basis.find_changes(run, facts):
        raise Stop(
            f"{facts['model']} in {facts['shop_id']}: {', '.join(changed)} changed since this series began, so old and"
            f" new answers cannot be counted together. {say_put_back(changed, run, 'this series')}. Then type this"
            " command again. Or give another name of series, which asks all the questions again"
        )
    first = {name: value for name, value in run.items() if name in facts}
    return facts | first | {"changed_files": sorted({*run["changed_files"], *facts["changed_files"]})}


def name_test(shop, facts):
    return f"{facts['label']}, {shop.id}" + ("" if facts["way"] == ways.BLIND else f", prices {facts['way']}")


def say_what_is_left(tests, limit):
    """Before the first call, because each one is paid. A conversation is one question here, and several calls."""
    left = [
        (name_test(shop, facts), len(logs.list_tries(questions, answers)) - len(answers))
        for _, shop, questions, _, facts, answers in tests
    ]
    for name, count in left:
        if count:
            print(f"{name}: questions to ask: {count}")
    print(f"Questions to ask in all: {sum(count for _, count in left)}, for ${limit:g} at most")


def ask_the_rest(folder, shop, questions, block, facts, answers, budget, reasons):
    title = name_test(shop, facts)
    total = len(logs.list_tries(questions, answers))
    terminal = sys.stdout  # taken before Inspect starts: it puts another one there, which shows nothing in a terminal
    if len(answers) == total:
        print(f"{title}: all {len(questions)} questions are answered already")
    replied, done = any(a["input_tokens"] for a in answers), len(answers)
    recorder = Recorder(shop.open(block), budget, replied, ways.WAYS[facts["way"]])

    def ask(*messages):
        nonlocal done
        if reasons:
            raise Stop(reasons[0])
        record = recorder.ask(*messages)
        done += 1
        problem = f", no answer: {record['error']}" if record["error"] else ""
        shown = f"{title}: {done} of {total}, {record['wait_seconds']:.1f} s, ${budget.spent:.4f} in all{problem}"
        if not say(shown, terminal):
            reasons.append("Stopped, because nobody reads what this command prints any more")
        return record

    answers = logs.ask_all(folder, facts, questions, ask)
    errors = {(a["question_id"], a["attempt"]): a["error"] or "the safety check failed" for a in answers}
    tries = [(line["id"], attempt) for line, attempt in logs.list_tries(questions, answers)]
    if cut := [errors[name, attempt - 1] for name, attempt in tries if (name, attempt) not in errors]:
        print(
            f"{title}: questions without an answer: {len(cut)} ({'; '.join(dict.fromkeys(cut))})."
            " The same command asks them again, a conversation from its first message. If the same error comes back,"
            " look at it before you ask once more: each try is paid. The figures of the model count the first try"
        )


def describe_model(name, block, settings):
    return {
        "model": name,
        "label": block["label"],
        "model_id": block["model_id"],
        "model_asked": block["name"],
        "api": models.find_api(block),
        "model_options": block["options"],
        "model_pinned": block.get("pinned", False),
        "timeout": block.get("timeout"),
        "provider": block["provider"],
        "provider_terms": block.get("terms"),
        "host": models.host(block),
        "serving": block.get("serving"),
        "price_seen_on": settings["prices_read"],
        **models.prices(block),
    }


def describe_program():
    """Which code gives the answers. No commit: nobody can find it again, so the run is marked."""
    commit, *inside = (git("rev-parse", "HEAD", "--show-prefix") or "none").split()
    known = commit != "none" and not inside  # inside: a copy of this folder in another repository
    changed = git("status", "--porcelain", "--no-renames", "--", *CODE) if known else ""
    return {
        "program_commit": commit if known else None,
        "program_sha256": basis.hash_program(),
        "changed_files": [line[3:] for line in changed.splitlines()],
    }


def describe_machine(country):
    memory = os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") if hasattr(os, "sysconf") else None
    return {
        "system": platform.system(),
        "machine": platform.machine(),
        "cores": os.cpu_count(),
        "memory_gb": memory and round(memory / 1e9),
        "country": country,
    }


if __name__ == "__main__":
    main()

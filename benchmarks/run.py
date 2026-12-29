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
        others = logs.read_others(folder.parent, [folder])
        withdrawn = withdrawals.load(folder.parent, [*others, *before.values()])
        others = withdrawals.leave_out(others, withdrawn)  # another run can take the place of a wrong one
        for shop, (name, block) in itertools.product(chosen, blocks.items()):
            questions = ways.choose_questions(way, shop.questions)
            facts = program | shop.facts | describe_model(name, block, settings)
            facts |= {"way": way, "way_sha256": ways.hash_way(way)}
            run, answers = before.get((name, shop.id), (None, []))
            if run and run["run_id"] in withdrawn:
                raise Stop(f"{name} in {shop.id}: the run of this series is withdrawn. Give another name of series")
            tried = [*others, (run, answers)] if answers else others
            refuse_second_try(facts, questions, tried, plan["runs"] if answers else plan["runs"] - 1)
            if run:
                facts = go_on(run, facts)
            schema.check_facts(facts, f"{name} in models.toml, or {shop.path / 'about.json'}")
            tests.append((folder, shop, questions, connected[name], facts, answers))
    return tests


def refuse_second_try(facts, questions, tried, most):
    """Nobody pays for a run after which no model goes on: the report would say it too late, see `settle` of basis.py.

    tried: the runs of the folder. most: how many of them can be of this test.
    """
    again, apart = basis.find_tries(facts, {line["question"] for line in questions}, tried)
    who, begun = f"{facts['model']} in {facts['shop_id']}", [run for run, _ in again]
    series = ", ".join(basis.name_series(again))
    choice = f"{basis.NEW_TEST}. For a trial, give another folder to --runs"
    changed = {words for name, words in basis.SAME_TEST.items() for run in begun if run.get(name) != facts[name]}
    if changed:
        raise Stop(
            f"{who}: {', '.join(sorted(changed))} changed since this program asked it some of these questions, in"
            f" {series}. No model goes on after a second try: put the change back. {choice}"
        )
    if len({run["run_id"] for run in begun}) > most:
        raise Stop(
            f"{who}: this program began all the runs of the test already, in {series}. No model goes on after one more:"
            f" finish one of these if it stopped. {choice}"
        )
    if apart:
        print(basis.recall(who, basis.name_series(apart)))


def go_on(run, facts):
    """The facts of a run that began earlier: the prices and the commit stay those of its first day."""
    same = basis.SAME_TEST | basis.SAME_MODEL
    if changed := [words for name, words in same.items() if run.get(name) != facts[name]]:
        raise Stop(
            f"{facts['model']} in {facts['shop_id']}: {', '.join(changed)} changed since this series began, so old and"
            " new answers cannot be counted together. Give another name of series"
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

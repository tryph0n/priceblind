"""Says when the whole test is over: its last report keeps the final result in a file, and `benchmarks.backup` reads it.

The person who grades must see no result before their grades, and nobody can take a public copy back. So nothing public
leaves from the start of the whole test until this file is there, and until it is about the files that are there now.
"""

import hashlib
import itertools
import json

from benchmarks import final, replies, rounds, sheet, ways, withdrawals
from benchmarks.stop import Stop, read, write_whole

NAME = "final-result.json"  # beside the replies of the graders: who loses this folder loses the file too


def hash_files(data):
    """What a final result rests on, {name: hash}: the runs, the withdrawals, the grades, the forms of the readers after
    the first, and all of the graders.

    Another run or another grade can change the result, and so can one that is gone. So a new file counts like a file
    that changed.
    """
    of_graders = data / replies.PLACE
    paths = [*(data / "grades").glob("*.jsonl"), *of_graders.glob("*.jsonl")]
    paths += itertools.chain(*sheet.list_other_forms(data / "grades").values())
    paths += [path for name in (rounds.NAME, final.DRAWN, final.LOOKED) if (path := of_graders / name).exists()]
    for place in ways.list_places(data / "runs"):
        paths += [*place.glob("*/*.eval"), *(place / withdrawals.PLACE).glob("*.json")]
    return {path.relative_to(data).as_posix(): read(path, hash_file) for path in sorted(paths)}


def hash_file(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def keep(data, rests_on, settled, results):
    """Write the final result. False: a file changed since `rests_on` was read, so the result can be an old one.

    rests_on: from `hash_files`, before the report read anything. settled: from `list_settled`. results: what the report
    decided, for a person who opens the file.
    """
    if hash_files(data) != rests_on:
        return False
    text = json.dumps({"results": results, "settled": sorted(settled), "rests_on": rests_on}, indent=2) + "\n"
    write_whole(data / replies.PLACE / NAME, lambda draft: draft.write_text(text, encoding="utf-8"))
    return True


def load_settled(data):
    """The numbers of the runs that no grade can change any more, or None: no final result stands here.

    Each doubt is None: a file that is missing, empty or damaged, or that is about other files than those of now.
    """
    try:
        rests_on, settled = read(data / replies.PLACE / NAME, parse)
        return settled if rests_on == hash_files(data) else None
    except Stop:
        return None


def parse(path):
    kept = json.loads(path.read_text(encoding="utf-8"))
    return kept["rests_on"], set(kept["settled"])


def list_settled(decided, runs):
    """The numbers of the runs where each answer has the grade that counts, or will never have one."""
    return {
        run["run_id"] for run, answers in runs if run["finished"] and not any(map(decided.can_get_a_grade, answers))
    }


def list_unsettled(tests, filters, prices, settled, plan):
    """Why this report is not the final result of the whole test: one line for each reason. Empty: it is.

    tests, filters, prices: what the report says of each test, see `study` and `judge_filter` of grade.py, and `judge`
    of compare_ways.py. settled: from `list_settled`.
    """
    if not tests:
        yield "no test in this report"
    voters = {name for rule in ("filter", "prices") for name in plan.get(rule, {}).get("voters", ())}
    for test, of_filter, of_prices in zip(tests, filters, prices, strict=True):
        asked = {found["runs"][0]["model"] for found in test}
        yield from (f"{name}: no answer" for name in plan["graders"]["models"] if name not in asked)
        for found in test:
            verdict = found["verdict"] or {"missing": ["no answer"], "refused": []}
            reasons = [*verdict["refused"], *found["waiting"]]
            if found["runs"][0]["model"] in voters:  # another model is asked once, and never has the whole test
                reasons += verdict["missing"]
            if found["again"]:
                reasons.append(
                    f"the same program asked it some of these questions in {', '.join(found['again'])} too. Give this"
                    " series if it is of the test or, if its conditions were wrong, withdraw its run with"
                    " benchmarks.history --withdraw"
                )
            if any(run["run_id"] not in settled for run in found["runs"]):
                reasons.append("a run is not finished, or one of its answers can still get a grade")
            yield from (f"{found['label']}: {reason}" for reason in dict.fromkeys(reasons))
        if "filter" in plan and (not of_filter or of_filter["line"] is None or of_filter["missing"]):
            yield "no final decision on the filter"
        if "prices" in plan and (not of_prices or not is_decided(test, of_prices, plan["prices"]["voters"])):
            yield "no final decision on the prices"


def is_decided(test, of_prices, voters):
    """Did each model that votes decide on the two other ways? One that rejects the tags is enough for the decision, but
    not for the end of the test.
    """
    voting = [
        model for found, model in zip(test, of_prices["models"], strict=True) if found["runs"][0]["model"] in voters
    ]
    return not of_prices["why_not"] and all(model and model["tags"] and model["hiding"] for model in voting)


def sum_up(test, of_filter, of_prices):
    """What the report decided for this test, in the words and the numbers of advice.toml."""
    return {
        "shop": test[0]["runs"][0]["shop_id"],
        "series": sorted({run["series"] for found in test for run in found["runs"]}),
        "models": [
            {"label": found["label"], "goes_on": found["verdict"]["passed"]}
            for found in sorted(test, key=lambda found: found["label"])
        ],
        "filter_line": of_filter and of_filter["line"],
        "prices": of_prices and of_prices["together"],
    }

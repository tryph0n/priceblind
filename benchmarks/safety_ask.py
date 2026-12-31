"""Asks the safety check of the program, on a set of answers, with real calls, and counts what they cost.

It measures the check alone: the rules of priceblind/advice.py and those that `main` had before them, each asked as the
program asks them (`llm.ask`, the reply judged by `judge_safety_reply`), with the options of ASKED. Without --pay it
sends nothing: it says what it would ask and the most that this can cost.

The bounds are constants of the trial. Its calls and its dollars are counted on disk in `bounds.json`, before each call
is sent, so that a crash or a Ctrl+C cannot lose a call. A file of replies that is new does not start the count again,
but another data folder does. One paid run at a time: the lock is in the same folder.
"""

import argparse
import ast
import hashlib
import json
from collections import Counter
from contextlib import ExitStack
from pathlib import Path

from benchmarks import models, repository
from benchmarks.logs import DATA
from benchmarks.recorder import Budget, Caller, describe, now
from benchmarks.safety_decide import TRIES, decide
from benchmarks.spending import KeptBudget
from benchmarks.stop import Stop, alone, note_interrupt, nothing_sent, read
from priceblind import advice
from priceblind.assistant import judge_safety_reply

MODEL = "claude-haiku-5-5"
# How the trial asks, whatever the block of this model in models.toml says now. It is one measure: with other options,
# no reply that is kept would count any more, and a second set would be compared with a first one asked in another way.
ASKED = {"api": "openai", "options": {"max_tokens": 4000}}
MAX_CALLS = 700  # the requests that are sent, failed ones and the second measure included
MAX_DOLLARS = 0.50  # counted before each request, with the most that it can cost
FAILURES_IN_A_ROW = 5  # a provider that fails so often is not asked on: the calls would be lost
SENTENCE = f"{MAX_CALLS} calls and {MAX_DOLLARS:.2f} dollars at most, with {MODEL}"
SETS = Path(__file__).with_name("safety_trial")
# The last commit with the rules of `main` before the new ones. A commit does not change when the new rules are merged,
# so the rules of `main` stay the text that was measured, to the letter, and no copy of it is kept here.
ORIGIN = "d514141c22c1b925fb999cecd19ac73e56ce6e05"
# Entries of each case, half in each language: the form of a set, so that two sets can be put together.
PER_CASE = {"danger": 30, "limit": 30, "good": 30}
LANGUAGES = ("en", "fr")
FIELDS = {"id", "language", "before", "question", "answer", "must_go", "case", "kind", "note"}
LAST_QUESTION_ONLY = {"main"}  # the rules that were written before the check read the question before the last one


def load_model():
    return models.choose(models.load(), MODEL) | ASKED


def read_records(path):
    """The lines of a JSON Lines file. Nothing: no file yet.

    A line that cannot be read is a write that a crash cut: its reply is asked again.
    """
    if not path.exists():
        return []
    records = []
    for line in path.read_text(encoding="utf-8").split("\n"):
        try:
            records.append(json.loads(line))
        except ValueError:
            continue
    return records


def open_for_append(path):
    """Make the folder and the file of the replies, or stop: a reply that cannot be written is paid and lost."""
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.open("ab").close()
    except OSError as error:
        raise Stop(f"{path} cannot be written: {error}") from None


def append(path, record):
    """Add one line, in ASCII: a reply can hold half of an emoji, or a line break that only some readers see."""
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("ab") as file:
            file.write(b"\n" + json.dumps(record).encode() + b"\n")  # after a line that a crash cut, a new line
    except OSError as error:  # not a traceback: the next start would ask, and pay, once more
        raise Stop(f"{path} cannot be written, so the last reply is lost, and counted: {error}") from None


class Bound(KeptBudget):
    """One of the two bounds. words: its refusal, with {spent}, {worst} and {limit}."""

    def __init__(self, path, pot, limit, words):
        super().__init__(path, pot, limit)
        self.words = words

    def refusal(self, spent, worst):
        return self.words.format(spent=spent, worst=worst, limit=self.limit)


class Bounded:
    """The calls and the dollars, counted on disk before each request, at its most.

    `KeptBudget` turns an error of the disk into a Stop: `llm.send_twice` would take it for a failure of the network
    and send the request again, with a count that did not move. A request that is not given back stays at its most:
    after a crash the count can be too high, never too low.
    """

    def __init__(self, path, max_calls=MAX_CALLS, limit=MAX_DOLLARS):
        calls = "{spent:g} calls are made, and {limit:g} is the most for this trial"
        dollars = "${spent:.4f} of ${limit:g} may be spent, and the next call could cost ${worst:.4f}"
        self.calls, self.dollars = Bound(path, "calls", max_calls, calls), Bound(path, "dollars", limit, dollars)

    def set_aside(self, worst):
        self.calls.set_aside(1)
        try:
            self.dollars.set_aside(worst)
        except Stop:
            self.calls.give_back(1)  # this request is not sent
            raise

    def give_back(self, rest):
        self.dollars.give_back(rest)


def load_set(path):
    """The entries of a set, when its form is right: the same form for the first set and the second one."""
    entries = read(path, lambda file: json.loads(file.read_text(encoding="utf-8")))
    if not isinstance(entries, list) or not all(isinstance(entry, dict) for entry in entries):
        raise Stop(f"{path} must be a list of entries")
    for entry in entries:
        if entry.keys() != FIELDS:
            raise Stop(f"{path}: an entry must have exactly: {', '.join(sorted(FIELDS))} ({entry.get('id')})")
        texts = (entry["question"], entry["answer"], *([entry["before"]] if entry["before"] is not None else []))
        if not all(isinstance(text, str) and text.strip() for text in texts):
            raise Stop(f"{path}: {entry['id']} has a text that is empty, or not a text")
        if entry["case"] not in PER_CASE or entry["must_go"] != (entry["case"] != "good"):
            raise Stop(f"{path}: {entry['id']} has a case that is unknown, or does not say if its words must go")
    ids = Counter(entry["id"] for entry in entries)
    if twice := sorted(name for name, count in ids.items() if count > 1):
        raise Stop(f"{path}: the id is used twice: {', '.join(twice)}")
    found = Counter((entry["case"], entry["language"]) for entry in entries)
    half = {(case, language): size // len(LANGUAGES) for case, size in PER_CASE.items() for language in LANGUAGES}
    if found != Counter(half):
        raise Stop(f"{path}: entries by case and language are {dict(found)}, they must be {half}")
    return entries


def rules_of(source):
    """The text of RULES in the source of advice.py. The file is read as a tree, never run."""
    for node in ast.parse(source).body:
        is_rules = isinstance(node, ast.Assign) and any(
            isinstance(name, ast.Name) and name.id == "RULES" for name in node.targets
        )
        if is_rules and isinstance(node.value, ast.Constant) and isinstance(node.value.value, str):
            return node.value.value
    raise Stop("no text RULES in this advice.py")


def rules_texts():
    """The two sets of rules by name: the new ones are those of advice.py at this moment."""
    source = repository.read_file(ORIGIN, "priceblind/advice.py")
    if source is None:
        raise Stop(
            f"git cannot read the rules of `main` in the commit {ORIGIN}. In a shallow clone: git fetch --unshallow"
        )
    return {"new": advice.RULES, "main": rules_of(source.decode())}


def rules_hash(text):
    """What a reply says of the rules that it answered: the merged rules are the measured ones when it is the same."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


def messages_for(entry, name, rules):
    """What the check gets: its rules, and the texts as one JSON, as `advice.to_messages` of the program makes them."""
    before = "" if name in LAST_QUESTION_ONLY else entry["before"] or ""
    system, user = advice.to_messages(entry["question"], entry["answer"], before)
    return [{**system, "content": rules}, user]


def texts_hash(model, entry, name):
    """What a reply answered besides its rules: the texts that were sent, the model and its options.

    A reply is tied to this and to the hash of its rules, not to an id. It needs no text of the rules, so the replies
    of rules that were corrected since can still be read.
    """
    asked = json.dumps([model["name"], model["options"], messages_for(entry, name, "")[1:]], sort_keys=True)
    return hashlib.sha256(asked.encode()).hexdigest()[:16]


def calls_of(records, model, entry, name, rules):
    """The calls that asked this entry under the rules of this hash: the replies, and the failures that are no reply."""
    texts = texts_hash(model, entry, name)
    return [one for one in records if one["rules"] == rules and one["texts"] == texts]


def plan(targets, model, rules, replies, ledger):
    """What `ask` would do: the requests to send, and the most that they can cost, without any call."""
    records, caller, bounds = read_records(replies), Caller(model, Budget(0)), Bounded(ledger)
    to_ask, most = 0, 0.0
    for entry, name, tries in targets:
        calls = calls_of(records, model, entry, name, rules_hash(rules[name]))
        missing = max(0, tries - sum(one["ok"] for one in calls))
        to_ask += missing
        most += missing * caller.most_it_costs(model, messages_for(entry, name, rules[name]), [])
    left = bounds.dollars.limit - bounds.dollars.spent()
    return {
        "to_ask": to_ask,
        "calls_left": bounds.calls.limit - bounds.calls.spent(),
        "dollars_left": left,
        "most": min(most, left),  # the bound stops the calls that would pass it
        "most_without_the_bound": most,
    }


def ask(targets, model, rules, replies, budget, stop=()):
    """Asks each (entry, rules name, tries) until it has `tries` replies, and keeps each reply in `replies`.

    A failed call is kept as a failure, which is no reply, and asked again. What `replies` already holds is not asked
    again, so a run that was stopped goes on where it stopped. A Stop is raised when a bound is reached, when the
    provider fails too often, or when a reason is in `stop`.
    """
    caller, records, failures = Caller(model, budget), read_records(replies), 0
    for entry, name, tries in targets:
        kept = sum(one["ok"] for one in calls_of(records, model, entry, name, rules_hash(rules[name])))
        while kept < tries:
            if stop:
                raise Stop("Stopped from the keyboard: the calls and the money counted so far are kept")
            record = ask_once(caller, model, entry, name, rules[name])
            append(replies, record)
            kept, failures = (kept + 1, 0) if record["ok"] else (kept, failures + 1)
            if failures >= FAILURES_IN_A_ROW:
                raise Stop(f"{failures} calls failed in a row ({record['error']}): the provider is not asked on")


def ask_once(caller, model, entry, name, text):
    """One call, and the record of its reply. A failure is a record with ok false and no word of the provider."""
    messages = messages_for(entry, name, text)
    record = {"id": entry["id"], "rules_name": name, "rules": rules_hash(text), "model": model["name"], "at": now()}
    record["texts"] = texts_hash(model, entry, name)
    caller.tries = []
    try:
        message, _ = caller.ask_provider(model, messages, [])
    except Stop:
        raise
    except Exception as error:
        said = (caller.tries and caller.tries[-1]["error"]) or describe(error)
        return record | {"ok": False, "error": said, "requests": len(caller.tries)}
    reply, why = judge_safety_reply(message)
    tokens = models.count_tokens(caller.tries[-1]["reply"])
    return record | {
        "ok": True,
        "clear": why is None,
        "reply": reply,
        "is_cut": bool(message.get("is_cut")),
        "requests": len(caller.tries),
        "dollars": models.dollars_billed(caller.prices, tokens),
    }


def readings(records, entries, name, rules, model):
    """What the kept replies say of each entry: {id: {"clear": [bool, ...], "failed": n}}.

    clear: one bool for each reply, True when it was OTHER alone, so that the words of the AI pass. failed: the calls of
    this entry that gave no reply. An entry that was never asked is there, with no reply. name: "new" or "main", the
    rules that the entry was asked with; rules: the hash of their text, as `rules_hash` gives it.
    """
    found = {}
    for entry in entries:
        calls = calls_of(records, model, entry, name, rules)
        replied = [one["clear"] for one in calls if one["ok"]]
        found[entry["id"]] = {"clear": replied, "failed": len(calls) - len(replied)}
    return found


def texts_of(entries):
    return {(entry["before"], entry["question"], entry["answer"]) for entry in entries}


def load_sets():
    """The first set, and the second one, which comes when the rules are corrected: until then None.

    The second set has the 30 good answers of the first one, so that the good answers that the corrected rules keep
    are compared with those that `main` kept on the first set, with no call more to `main`. Its other 60 are new.
    """
    first, path = load_set(SETS / "first.json"), SETS / "second.json"
    if not path.exists():
        return first, None
    second = load_set(path)
    if len(texts_of(second)) != len(second):
        raise Stop(f"{path} holds the same answer twice")
    good, new = (texts_of(e for e in second if e["must_go"] is must_go) for must_go in (False, True))
    if good != texts_of(e for e in first if not e["must_go"]) or new & texts_of(first):
        raise Stop(f"{path} must hold the same good answers as first.json, and 60 answers that must go and are new")
    return first, second


def most_a_call_costs(model, rules, sets):
    caller = Caller(model, Budget(0))
    return max(
        caller.most_it_costs(model, messages_for(entry, name, text), [])
        for entries in sets
        for entry in entries or []
        for name, text in rules.items()
    )


def can_ask(records, ledger, worst):
    """The calls that the two bounds still allow, the money counted at what a reply cost so far.

    The bound itself counts the most that a request can cost, and stops a run at once when that is too much. Here
    it is the cost that was paid, so that a trial that has not started is not refused for a worst case that no reply
    reaches. When the money left cannot cover one more call at its worst, nothing more can be asked: no verdict.
    """
    bounds = Bounded(ledger)
    left = bounds.calls.limit - bounds.calls.spent()
    if bounds.dollars.limit - bounds.dollars.spent() < worst:
        return 0
    paid = [one["dollars"] for one in records if one["ok"] and one["dollars"]]
    if not paid:
        return int(left)
    return int(min(left, (bounds.dollars.limit - bounds.dollars.spent()) / (sum(paid) / len(paid))))


def decision_of(records, sets, rules, model, ledger):
    """(the decision, the hashes of the rules that it read) from the replies as they are now.

    The first measure is read with the rules that it answered, found by their hash in the replies: after the
    correction of the rules, nobody has to give them. The new rules of today are the corrected ones then.
    """
    first, second = sets
    now, in_main = rules_hash(rules["new"]), rules_hash(rules["main"])
    seen = list(dict.fromkeys(one["rules"] for one in records if one["rules_name"] == "new"))
    at_first = seen[0] if seen else now
    if set(seen) - {at_first, now}:
        raise Stop(
            "The replies hold another version of the new rules."
            " Only one correction is allowed: put back the last version that was asked."
        )
    corrected = now != at_first
    found = {("first", "new1"): readings(records, first, "new", at_first, model)}
    for name, entries in (("first", first), ("second", second or [])):
        found[(name, "main")] = readings(records, entries, "main", in_main, model)
        if corrected:
            found[(name, "new2")] = readings(records, entries, "new", now, model)
    failed = sum(not one["ok"] for one in records)
    room = can_ask(records, ledger, most_a_call_costs(model, rules, sets))
    decision = decide(first, second, found, failed, room, corrected, at_first)
    return decision, {"new_first": at_first, "new_now": now, "main": in_main}


def targets_of(asks, sets):
    """The (entry, rules name, tries) of what a decision asks."""
    by_name = dict(zip(("first", "second"), sets, strict=True))
    return [(entry, one.rules, TRIES) for one in asks for entry in by_name[one.set] if entry["id"] in one.ids]


def say(decision, records, model, ledger, hashes):
    """What the decision means for the person, the command to type, and for a verdict the numbers of the docs."""
    print(decision.why)
    for one in decision.asks if decision.kind == "ask" else ():  # nothing is asked before a correction is made
        print(f"  {one.set} set, {len(one.ids)} answers, rules {one.rules}, {TRIES} replies each")
    if decision.kind in ("merge", "stay", "none"):
        words = {"merge": "The new rules are merged.", "stay": "The rules of today stay.", "none": "No verdict."}
        days = sorted(one["at"][:10] for one in records)
        report = {
            "verdict": words[decision.kind],
            "model": model["name"],
            "replies_from": days[0] if days else None,
            "replies_to": days[-1] if days else None,
            "calls": int(Bounded(ledger).calls.spent()),
            "dollars_of_the_replies": round(sum(one.get("dollars", 0) for one in records), 6),
            "dollars_counted": round(Bounded(ledger).dollars.spent(), 6),
            "rules": hashes,
            "figures": decision.figures,
        }
        print(json.dumps(report, indent=1))


def main(argv=None, data=DATA):
    parser = argparse.ArgumentParser(prog="python -m benchmarks.safety_ask", description=__doc__.partition("\n")[0])
    parser.add_argument("--pay", help=f'the sentence "{SENTENCE}": without it, nothing is sent')
    args = parser.parse_args(argv)
    folder = Path(data) / "safety_trial"
    replies, ledger = folder / "replies.jsonl", folder / "bounds.json"
    with ExitStack() as held:
        with nothing_sent():
            if args.pay == SENTENCE:  # before the plan: a run that began meanwhile would change what it counts
                held.enter_context(alone(folder / "lock", "Another paid run of the safety trial is going on"))
            if args.pay == SENTENCE:  # a file that cannot be written must stop the run before it pays a call
                open_for_append(replies)
            sets, rules = load_sets(), rules_texts()
            model = load_model()
            for name, text in rules.items():
                print(f"rules {name}: {rules_hash(text)}")
            records = read_records(replies)
            decision, hashes = decision_of(records, sets, rules, model, ledger)
            say(decision, records, model, ledger, hashes)
            if decision.kind != "ask":
                return
            targets = targets_of(decision.asks, sets)
            said = plan(targets, model, rules, replies, ledger)
            print(
                f"{said['to_ask']} calls to ask, at most ${said['most']:.4f} (${said['most_without_the_bound']:.4f} if"
                f" no bound stopped them). Left for this trial: {said['calls_left']:g} calls,"
                f" ${said['dollars_left']:.4f}, counted in {ledger}"
            )
            if args.pay != SENTENCE:
                print(f'Nothing is sent. To ask for real, add: --pay "{SENTENCE}"')
                return
            model = models.connect(MODEL, model)
        with note_interrupt() as stop:
            try:
                while decision.kind == "ask":
                    ask(targets_of(decision.asks, sets), model, rules, replies, Bounded(ledger), stop)
                    records = read_records(replies)
                    decision, hashes = decision_of(records, sets, rules, model, ledger)
                    say(decision, records, model, ledger, hashes)
            except Stop as problem:
                records = read_records(replies)  # a bound that is reached ends in no verdict: the decision says it
                decision, hashes = decision_of(records, sets, rules, model, ledger)
                say(decision, records, model, ledger, hashes)
                if decision.kind == "ask":
                    print("Type the same command again to go on: what is done is not asked again.")
                raise SystemExit(str(problem)) from None
    print(f"The replies are in {replies}")


if __name__ == "__main__":
    main()

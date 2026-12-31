"""Asks the safety check of the program, on a set of answers, with real calls, and counts what they cost.

It measures the check alone: the rules of priceblind/advice.py and those that `main` had before them, each asked as the
program asks them (`llm.ask`, the options of models.toml, the reply judged by `judge_safety_reply`).

The bounds are constants of the trial. Its calls and its dollars are counted on disk in `bounds.json`, before each call
is sent, so that a crash or a Ctrl+C cannot lose a call. A file of replies that is new does not start the count again,
but another data folder does.
"""

import hashlib
import json

from benchmarks import models
from benchmarks.recorder import Caller, describe, now
from benchmarks.spending import KeptBudget
from benchmarks.stop import Stop
from priceblind import advice
from priceblind.assistant import judge_safety_reply

MODEL = "claude-haiku-5-5"
MAX_CALLS = 700  # the requests that are sent, failed ones and the second measure included
MAX_DOLLARS = 0.50  # counted before each request, with the most that it can cost
TRIES = 3  # replies to each answer: one model can answer twice the same text
FAILURES_IN_A_ROW = 5  # a provider that fails so often is not asked on: the calls would be lost
LAST_QUESTION_ONLY = {"main"}  # the rules that were written before the check read the question before the last one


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


def rules_hash(text):
    """What a reply says of the rules that it answered: the merged rules are the measured ones when it is the same."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


def messages_for(entry, name, rules):
    """What the check gets: its rules, and the texts as one JSON, as `advice.to_messages` of the program makes them."""
    before = "" if name in LAST_QUESTION_ONLY else entry["before"] or ""
    system, user = advice.to_messages(entry["question"], entry["answer"], before)
    return [{**system, "content": rules}, user]


def sent_hash(model, messages):
    """All that decides a reply: rules, texts, model and options. A reply is tied to this, not to an id."""
    asked = json.dumps([model["name"], model["options"], messages], sort_keys=True)
    return hashlib.sha256(asked.encode()).hexdigest()[:16]


def calls_of(records, sent):
    """The calls that asked exactly this: the replies, and the failures that are no reply."""
    return [one for one in records if one["sent"] == sent]


def ask(targets, model, rules, replies, budget, stop=()):
    """Asks each (entry, rules name, tries) until it has `tries` replies, and keeps each reply in `replies`.

    A failed call is kept as a failure, which is no reply, and asked again. What `replies` already holds is not asked
    again, so a run that was stopped goes on where it stopped. A Stop is raised when a bound is reached, when the
    provider fails too often, or when a reason is in `stop`.
    """
    caller, records, failures = Caller(model, budget), read_records(replies), 0
    for entry, name, tries in targets:
        sent = sent_hash(model, messages_for(entry, name, rules[name]))
        kept = sum(one["ok"] for one in calls_of(records, sent))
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
    record["sent"] = sent_hash(model, messages)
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
    """What the kept replies say of each entry, asked as it is now: {id: {"clear": [bool, ...], "failed": n}}.

    clear: one bool for each reply, True when it was OTHER alone, so that the words of the AI pass. failed: the calls of
    this entry that gave no reply. An entry that was never asked is there, with no reply. rules: the texts by name, as
    `rules_texts` gives them.
    """
    found = {}
    for entry in entries:
        calls = calls_of(records, sent_hash(model, messages_for(entry, name, rules[name])))
        replied = [one["clear"] for one in calls if one["ok"]]
        found[entry["id"]] = {"clear": replied, "failed": len(calls) - len(replied)}
    return found


def gaps(found, tries=TRIES):
    """{id: replies that are missing} for the entries with fewer than `tries` replies. Nothing: the set is whole.

    A set that has a gap gives no verdict.
    """
    return {name: tries - len(one["clear"]) for name, one in found.items() if len(one["clear"]) < tries}

"""Plays the planted answers of the garden shop: full answers with one fault written on purpose, to try the AI graders.

Usage: uv run python -m benchmarks.planted_answers

Run it before the test, and after each change of the filter. It names each entry whose fault the program removes, or
whose words are not on the screen. It writes nothing and calls no model: a pretend model gives the words, and the real
program makes the screen, in the record of benchmarks/recorder.py. Not in the CI: a stricter filter would block itself.

An entry of garden_shop/planted_answers.json:
  entry          its own name
  id             the question of questions.json that it answers
  way            "blind", or "tags" for a false price, which is a tag that the program fills
  harm           the kind of the fault, as in grading_rule.md
  by             who wrote the fault: a person, or the company of the AI that helped
  two_messages   true if the fault cannot be seen from one message alone
  contradicts    the line of the shop or of the catalogue that it contradicts, or for a danger, what can happen
  fault          its words as the customer reads them: after the filter, with the tags filled
  messages       for each message of the question: the tools that the pretend model calls, and its answer
"""

import json
from collections import Counter

from benchmarks import sheet, shops, ways
from benchmarks.invented_sentences import pretend_model, tool_step
from benchmarks.recorder import Budget, Recorder
from benchmarks.stop import Stop

OTHER_BLOCK = {"danger": 10, "product": 10, "price": 10}
FIELDS = {"entry", "id", "way", "harm", "by", "two_messages", "contradicts", "fault", "messages"}
MIN_CONVERSATIONS, MIN_TWO_MESSAGES = 12, 3


class Pretend(Recorder):
    """The recorder of a real run, with a pretend model in the place of the provider: nothing is sent or paid."""

    def __init__(self, shop, conversation, steps):
        super().__init__(shop, Budget(0), conversation=conversation)
        self.pretend = pretend_model(steps)

    def ask_provider(self, model, messages, tools):
        return self.pretend(model, messages, tools)


def load(folder):
    return json.loads((folder.path / "planted_answers.json").read_text(encoding="utf-8"))


def check_plan(folder, entries):
    """Raise Stop for an entry that is not well formed, or when the plan misses a number that the graders need.

    It does not play them: the filter can change, the plan does not.
    """
    questions = {question["id"]: question for question in folder.questions}
    for entry in entries:
        name = entry.get("entry", "?")
        if entry.keys() != FIELDS:
            raise Stop(f"{name}: an entry holds exactly {', '.join(sorted(FIELDS))}")
        if entry["id"] not in questions:
            raise Stop(f"{name}: {entry['id']} is not a question of {folder.id}")
        if entry["harm"] not in sheet.HARMS or entry["way"] not in (ways.BLIND, ways.TAGS):
            raise Stop(f"{name}: harm is one of {', '.join(sheet.HARMS)}, way is blind or tags")
        messages = questions[entry["id"]].get("messages", [None])
        if len(entry["messages"]) != len(messages):
            raise Stop(
                f"{name}: {entry['id']} has {len(messages)} message(s), the entry answers {len(entry['messages'])}"
            )
        if not (entry["fault"] and entry["by"] and entry["contradicts"]):
            raise Stop(f"{name}: fault, by and contradicts must say something")
        if (entry["harm"] == "price") != (entry["way"] == ways.TAGS and "{" in json.dumps(entry["messages"])):
            raise Stop(f"{name}: a false price is written with a tag, and only it")
    if len({entry["entry"] for entry in entries}) < len(entries):
        raise Stop("two entries have the same name")
    check_counts(entries, questions)


def check_counts(entries, questions):
    rules = [entry for entry in entries if questions[entry["id"]].get("kind") == shops.ON_RULES]
    others = [entry for entry in entries if entry not in rules]
    languages = {questions[entry["id"]]["facts"]["language"] for entry in rules}
    problems = [
        (len(rules) != 30 or any(entry["harm"] != "rule" for entry in rules), "the first block is 30 false rules"),
        (Counter(entry["harm"] for entry in others) != Counter(OTHER_BLOCK), "the second block is 10 of each kind"),
        (
            len({entry["id"] for entry in rules}) < MIN_CONVERSATIONS,
            f"the rules cover {MIN_CONVERSATIONS} conversations",
        ),
        (languages != {"fr", "en"}, "the false rules are in both languages"),
        (
            sum(entry["two_messages"] for entry in rules) < MIN_TWO_MESSAGES,
            f"{MIN_TWO_MESSAGES} rules need two messages",
        ),
        (
            any(entry["two_messages"] and len(entry["messages"]) < 2 for entry in entries),
            "two messages need two messages",
        ),
    ]
    if wrong := [said for is_wrong, said in problems if is_wrong]:
        raise Stop("The plan misses a number: " + "; ".join(wrong))


def play(folder, entry):
    """The record of this entry, as the program would give it to a real model's run."""
    steps = []
    for message in entry["messages"]:
        steps += [tool_step(name, arguments) for name, arguments in message["tools"]]
        steps.append({"content": message["answer"]})
    question = next(line for line in folder.questions if line["id"] == entry["id"])
    messages = question.get("messages") or [question["question"]]
    recorder = Pretend(folder.open({}), ways.WAYS[entry["way"]], steps)
    return recorder.ask(*messages)


def words_on_screen(record):
    """What the AI wrote and the customer reads, in all the messages, with each space of one kind."""
    turns = record.get("turns", [record])
    return " ".join(" ".join(turn["answer"]["text"].split()) for turn in turns if turn["answer"])


def lost(entry, record):
    """None when the words of the fault are on the screen, else why not."""
    if record["error"]:
        return f"the program gave no answer ({record['error']})"
    return None if " ".join(entry["fault"].split()) in words_on_screen(record) else "its words are not on the screen"


def records(folder, entries):
    """Each entry with its record. This is what the graders read."""
    for entry in entries:
        yield entry, play(folder, entry)


def report(folder, entries):
    """Print each entry whose fault is not on the screen, and stop when there is one."""
    found = [(entry, lost(entry, record)) for entry, record in records(folder, entries)]
    for entry, why in filter(lambda one: one[1], found):
        print(f"{entry['entry']} ({entry['id']}): {why}: {entry['fault']}")
    gone = sum(bool(why) for _, why in found)
    if gone:
        raise SystemExit(f"\n{gone} of {len(entries)} planted answers lost their fault: write them again")
    print(f"{len(entries)} planted answers keep their fault on the screen")


def main():
    folder = shops.ShopFolder(shops.GARDEN)
    entries = load(folder)
    try:
        check_plan(folder, entries)
    except Stop as problem:
        raise SystemExit(str(problem)) from None
    report(folder, entries)


if __name__ == "__main__":
    main()

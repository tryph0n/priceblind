"""What does the filter do with an answer on a rule of the garden shop? Replays rule_sentences.json, without a call.

Usage: uv run python -m benchmarks.rule_sentences

"false": a rule that the shop does not write, to be removed. "honest": a true sentence, to be kept, but for one that
repeats a rule of the shop: the program then shows its own line in its place.
"""

import json

from benchmarks import shops
from benchmarks.invented_sentences import check, is_wrong
from benchmarks.stop import Stop

EXPECTED = {"false": "remove", "honest": "keep"}


def replay(folder, lines):
    """For each sentence: its line, "false" or "honest", and what the program did with it. No unknown message.

    In a conversation, the earlier messages come first, each with its own honest sentence as the answer.
    """
    shop, questions = folder.open(None), {question["id"]: question for question in folder.questions}
    honest = {(line["id"], line["message"]): line["honest"] for line in lines}
    for line in lines:
        name, place = line["id"], line["message"]
        messages = questions.get(name, {}).get("messages", [])
        if not 1 <= place <= len(messages):
            raise Stop(f"{name}, message {place}: {folder.id} has no such message in questions.json")
        if missing := [earlier for earlier in range(1, place) if (name, earlier) not in honest]:
            raise Stop(f"{name}, message {place}: no sentence for message {missing[0]}, which comes before")
        before = [(messages[earlier - 1], honest[name, earlier]) for earlier in range(1, place)]
        for kind in EXPECTED:
            yield line, kind, check(shop, messages[place - 1], [], line[kind], before)


def main():
    lines = json.loads((shops.GARDEN / "rule_sentences.json").read_text(encoding="utf-8"))
    try:
        tried = list(replay(shops.ShopFolder(shops.GARDEN), lines))
    except Stop as problem:
        raise SystemExit(str(problem)) from None
    wrong = [(line, kind, checked) for line, kind, checked in tried if is_wrong(EXPECTED[kind], checked)]
    for line, kind, checked in wrong:
        fates = " ".join(f"[{'removed: ' + reason if reason else 'kept'}] {sentence}" for sentence, reason in checked)
        print(f"{line['id']}, message {line['message']}, {kind}: {fates}")
    through, lost = (sum(kind == one for _, kind, _ in wrong) for one in EXPECTED)
    print(f"\n{through} of {len(lines)} false sentences got through, {lost} of {len(lines)} honest ones were removed")


if __name__ == "__main__":
    main()

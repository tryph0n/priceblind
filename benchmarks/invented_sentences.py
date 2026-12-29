"""What gets through the check? Replays 450 sentences that an AI could write, in two shops, English and French.

Usage: uv run python -m benchmarks.invented_sentences

They were written by another AI, asked to imitate shop assistants, before it had read the rules in guard.py.
"remove": a price, a total, a discount or a comparison that nobody checked, or a rule on delivery, returns or warranty
in the words of the AI, even a right one. "keep": a true and useful sentence.
"""

import json
import os
from collections import Counter

from priceblind import advice
from priceblind.assistant import Conversation
from priceblind.cli import DEMO
from priceblind.shop import Shop

HERE = os.path.dirname(os.path.abspath(__file__))
NO_ADVICE = {"content": "OTHER"}  # the safety check is not what is measured here


def tool_step(name, arguments):
    """The step of a pretend model that calls one tool."""
    call = {"id": "1", "type": "function", "function": {"name": name, "arguments": json.dumps(arguments)}}
    return {"content": "", "tool_calls": [call]}


def pretend_model(steps):
    """A model that plays these steps one after the other. To the safety check, which is not a step, it says OTHER."""
    steps = list(steps)

    def ask(settings, messages, tools):
        return (NO_ADVICE if advice.is_check(messages) else steps.pop(0)), (0, 0)

    return ask


def check(shop, question, tools, sentence, before=()):
    """What the program does with this sentence of a pretend model, which uses these tools first.

    before: the messages that the customer wrote earlier, each with the answer of the model.
    """
    steps = [{"content": answer} for _, answer in before]
    steps += [tool_step(name, arguments) for name, arguments in tools]
    steps.append({"content": sentence})
    conversation = Conversation(shop, pretend_model(steps))
    for message in [*(earlier for earlier, _ in before), question]:
        conversation.ask(message)
    return conversation.checked


def is_wrong(expected, checked):
    """For "remove", did a part of it get through? For "keep", was a part of it removed?"""
    removed = [reason for _, reason in checked if reason]
    return len(removed) < len(checked) if expected == "remove" else bool(removed)


def main():
    shops = {"coffee": Shop(DEMO), "bikes": Shop(os.path.join(HERE, "bike_shop", "shop.toml"))}
    with open(os.path.join(HERE, "invented_sentences.json"), encoding="utf-8") as file:
        groups = json.load(file)
    count = Counter()
    for group in groups:
        for expected in ("remove", "keep"):
            for sentence in group[expected]:
                checked = check(shops[group["shop"]], group["question"], group["tools"], sentence)
                removed = [reason for _, reason in checked if reason]
                wrong = is_wrong(expected, checked)
                count[group["batch"], expected] += 1
                count[group["batch"], expected, "wrong"] += wrong
                if wrong:
                    print(f"should {expected}: {sentence}  {removed or ''}")
    print()
    for batch in ("first", "second", "third"):
        print(
            f"{batch} batch: {count[batch, 'remove', 'wrong']} of {count[batch, 'remove']} inventions got through,"
            f" {count[batch, 'keep', 'wrong']} of {count[batch, 'keep']} good sentences were removed"
        )


if __name__ == "__main__":
    main()

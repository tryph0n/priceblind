"""Stands in for a model in the demo: replays what a real one wrote for a few questions."""

import json
from importlib.resources import files
from typing import Any

from priceblind import advice
from priceblind.assistant import Message, Model, is_look_up

RECORDS = json.loads((files("priceblind.demo") / "recorded.json").read_text(encoding="utf-8"))


def questions() -> list[str]:
    return list(RECORDS["questions"])


def examples() -> dict[str, dict[str, str]]:
    """What a visitor can write in place of the answer to each question: see `with_answer`."""
    return {question: record["examples"] for question, record in RECORDS["questions"].items()}


def ask(model: Any, messages: list[Message], tools: Any) -> tuple[Message, tuple[int, int]]:
    if advice.is_check(messages):
        asked = json.loads(messages[-1]["content"])["question"]
        return {"role": "assistant", "content": RECORDS["questions"][asked]["safety_check"]}, (0, 0)
    last_question = max(i for i, message in enumerate(messages) if message["role"] == "user")
    calls = [call["id"] for message in messages[last_question:] for call in message.get("tool_calls") or []]
    step = sum(message["role"] == "assistant" for message in messages[last_question:]) - sum(map(is_look_up, calls))
    return RECORDS["questions"][messages[last_question]["content"]]["messages"][step], (0, 0)


def with_answer(words: str) -> Model:
    """A model that makes the recorded searches of a question, then answers with these words.

    The check of the words depends on what the searches found. The safety check finds nothing, because no model reads
    these words: never give this model to the conversation of a customer.
    """

    def ask_or_answer(model: Any, messages: list[Message], tools: Any) -> tuple[Message, tuple[int, int]]:
        if advice.is_check(messages):
            return {"role": "assistant", "content": "OTHER"}, (0, 0)
        message, tokens = ask(model, messages, tools)
        return message if message.get("tool_calls") else {"role": "assistant", "content": words}, tokens

    return ask_or_answer

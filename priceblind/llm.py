"""The only file that talks to a model. Any provider with an OpenAI-style address works."""

import http.client
import json
import os
import re
import time
import urllib.error
import urllib.request
from typing import Any

LONGEST_PAUSE = 5  # seconds: a customer is waiting


def ask(
    model: dict[str, Any], messages: list[dict[str, Any]], tools: list[dict[str, Any]]
) -> tuple[dict[str, Any], tuple[int, int]]:
    """Send the conversation, return the model's message and the number of tokens (read, written)."""
    try:
        return read_answer(send(model, messages, tools))
    except (OSError, http.client.HTTPException) as error:
        pause = pause_before_retry(error)
        if pause is None:
            raise
    time.sleep(pause)
    return read_answer(send(model, messages, tools))


def pause_before_retry(error: Exception) -> float | None:
    """Seconds to wait before the only other try, or None when it would be useless or too long for a customer."""
    if isinstance(error, urllib.error.HTTPError):
        if error.code != 429 and error.code < 500:
            return None  # a wrong key or a wrong setting will not get better
        asked = re.fullmatch(r"\d+(\.\d+)?", error.headers.get("Retry-After") or "")
        pause = float(asked[0]) if asked else 1
        return pause if pause <= LONGEST_PAUSE else None
    if isinstance(error, TimeoutError) or isinstance(getattr(error, "reason", None), TimeoutError):
        return None  # the customer has already waited for a minute
    return 1


def read_answer(body: dict[str, Any]) -> tuple[dict[str, Any], tuple[int, int]]:
    message, usage = body["choices"][0]["message"], body.get("usage") or {}
    if isinstance(message.get("content"), list):  # some providers cut the text in pieces
        message["content"] = "".join(part.get("text", "") for part in message["content"])
    return message, (usage.get("prompt_tokens") or 0, usage.get("completion_tokens") or 0)


def send(model: dict[str, Any], messages: list[dict[str, Any]], tools: list[dict[str, Any]]) -> dict[str, Any]:
    """Send the conversation, return the whole answer of the provider."""
    key = os.environ.get(model.get("key_env", ""), "").strip()
    # Without a limit, a small model can loop and write for minutes.
    content = {
        "model": model["name"],
        "messages": messages,
        "tools": tools,
        **model.get("options", {"max_tokens": 600}),
    }
    request = urllib.request.Request(
        model["url"].rstrip("/") + "/chat/completions",
        data=json.dumps(content).encode(),
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {key}"},
    )
    with urllib.request.urlopen(request, timeout=model.get("timeout", 60)) as response:
        answer: dict[str, Any] = json.load(response)
        return answer

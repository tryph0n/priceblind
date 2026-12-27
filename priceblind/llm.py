"""The only file that talks to a model. Any provider with an OpenAI-style address works."""

import http.client
import json
import logging
import os
import re
import time
import urllib.error
import urllib.request
from collections.abc import Callable
from typing import Any

LONGEST_PAUSE = 5  # seconds: a customer is waiting

log = logging.getLogger(__name__)


Send = Callable[[dict[str, Any], list[dict[str, Any]], list[dict[str, Any]]], dict[str, Any]]


def ask(
    model: dict[str, Any], messages: list[dict[str, Any]], tools: list[dict[str, Any]], one_try: Send | None = None
) -> tuple[dict[str, Any], tuple[int, int]]:
    """Send the conversation, return the model's message and the number of tokens (read, written).

    benchmarks/ gives its own `one_try`, around `send`: it records each request, also one that fails and is sent again.
    """
    try:
        body = send_twice(one_try or send, model, messages, tools)
    except urllib.error.HTTPError as error:
        log.warning("The provider refused: %s, %s", error.code, error_codes(read_body(error)))
        # Its reason phrase is free text, like the body: only the standard one goes to a log or a screen (RFC 9112, 4).
        error.msg = http.client.responses.get(error.code, "")
        raise
    if not body.get("choices"):  # "no credit" can come with a status of 200
        log.warning("The provider sent no answer: %s", error_codes(json.dumps(body)))
        raise ValueError("the provider sent no answer")
    if body["choices"][0].get("finish_reason") == "length":
        log.warning("The answer of the model was cut at max_tokens, see the options of [model]")
    return read_answer(body)


def read_body(error: urllib.error.HTTPError) -> str:
    """Nothing when the connection stops before the end: this problem must not hide the first one."""
    try:
        return error.read().decode(errors="replace")
    except (OSError, http.client.HTTPException):
        return ""


def error_codes(said: str) -> str:
    """'invalid_api_key' in the error of a provider. Never its sentences: some send back the key or the words of the
    customer, cut, masked or encoded, so that no search finds them all."""
    try:
        body = json.loads(said)
    except ValueError:
        return "no code"  # a web page, for example
    if isinstance(body, list) and body:
        body = body[0]  # Google
    error = body.get("error") or body if isinstance(body, dict) else {}
    codes = [str(error.get(name) or "") for name in ("status", "type", "code")] if isinstance(error, dict) else []
    return " ".join(code for code in codes if re.fullmatch(r"[\w.-]{1,50}", code)) or "no code"


def send_twice(
    one_try: Send, model: dict[str, Any], messages: list[dict[str, Any]], tools: list[dict[str, Any]]
) -> dict[str, Any]:
    """A passing problem gets one other try."""
    try:
        return one_try(model, messages, tools)
    except (OSError, http.client.HTTPException) as error:
        pause = pause_before_retry(error)
        if pause is None:
            raise
    time.sleep(pause)
    return one_try(model, messages, tools)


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
    read, written = usage.get("prompt_tokens") or 0, usage.get("completion_tokens") or 0
    # Grok counts the tokens of its hidden reasoning in the total only.
    return message, (read, max(written, (usage.get("total_tokens") or 0) - read))


def read_key(model: dict[str, Any]) -> str:
    """The key of the model. One that was badly copied stops here: http.client would write it in its error."""
    name = model.get("key_env", "")
    key = os.environ.get(name, "").strip()
    if re.search(r"[^!-~]", key):
        raise ValueError(
            f"The environment variable {name} has a space, a line break or a special character inside:"
            " copy the key of your model again."
        )
    return key


def send(model: dict[str, Any], messages: list[dict[str, Any]], tools: list[dict[str, Any]]) -> dict[str, Any]:
    """Send the conversation, return the whole answer of the provider."""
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
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {read_key(model)}"},
    )
    with urllib.request.urlopen(request, timeout=model.get("timeout", 60)) as response:
        answer: dict[str, Any] = json.load(response)
        return answer

"""The only file that talks to a model, and the only one that knows how a provider speaks.

The rest of the program writes and reads one form of messages, tools, answers and tokens: the one of an OpenAI-style
address, which most providers have. Another way to speak has its line in `WAYS`, which translates to this form and back.
"""

import http.client
import io
import itertools
import json
import logging
import os
import re
import threading
import time
import urllib.error
import urllib.request
from collections.abc import Callable
from concurrent.futures import Future
from typing import Any, NamedTuple

LONGEST_PAUSE = 5  # seconds: a customer is waiting
# Seconds for one question, all its calls together, when [model] has no `timeout`. It must stay below the limits of the
# service and of the proxy in docs/setup.md: else the customer reads their error, and the shop still pays.
TIMEOUT = 90
# When [model] has no `options`. Without a limit of tokens, a small model can loop and write for minutes.
OPTIONS = {"max_tokens": 600}
LIMITS = ("max_tokens", "max_completion_tokens")  # the two names of this limit: each provider has its own
# What the program writes in each request. An option with one of these names would replace it.
WRITTEN = ("model", "messages", "system", "tools")
# In a message of the model that calls tools: all that the provider sent, when it wants it back unchanged with the
# results. Its thinking is in it, so nobody else reads it, and `forget_as_given` removes it at the end of the question.
AS_GIVEN = "as_given"
# How the result of a tool starts when the tool failed or the call was wrong. A way that has a mark for it reads this.
FAILED = "error: "
# The version of the Messages API of Anthropic: the last one, as it advises, and the one of its examples. A version
# keeps its form of requests and answers (https://platform.claude.com/docs/en/api/versioning).
ANTHROPIC_VERSION = "2026-10-21"
TOO_LATE = "the model did not finish its answer in time, see `timeout` in the [model] section"

log = logging.getLogger(__name__)


Send = Callable[[dict[str, Any], list[dict[str, Any]], list[dict[str, Any]]], dict[str, Any]]


def deadline(model: dict[str, Any] | None) -> float:
    """The moment when it is too late to answer, on the clock of `time.monotonic`."""
    return time.monotonic() + (model or {}).get("timeout", TIMEOUT)


def time_left(end: float) -> float:
    """Seconds before this moment. When there are none, a TimeoutError: nothing more may start."""
    left = end - time.monotonic()
    if left <= 0:
        raise TimeoutError(TOO_LATE)
    return left


def ask(
    model: dict[str, Any], messages: list[dict[str, Any]], tools: list[dict[str, Any]], one_try: Send | None = None
) -> tuple[dict[str, Any], tuple[int, int]]:
    """Send the conversation, return the model's message and the number of tokens (read, written).

    `is_cut` in the message: the model reached its limit of tokens and did not finish.

    The `timeout` of the model covers it all: both tries, and the pause between them.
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
    is_cut = body["choices"][0].get("finish_reason") == "length"
    if is_cut:
        log.warning("The answer of the model was cut at max_tokens, see the options of [model]")
    message, tokens = read_answer(body)
    return {**message, "is_cut": is_cut}, tokens


def read_body(error: urllib.error.HTTPError) -> str:
    """What the provider says with its error. `send` keeps it in memory, so the next reader finds it too."""
    body = error.read().decode(errors="replace")
    error.seek(0)
    return body


def error_codes(said: str) -> str:
    """'invalid_api_key' in the error of a provider. Never its sentences: some send back the key or the words of the
    customer, cut, masked or encoded, so that no search finds them all."""
    try:
        body = json.loads(said)
    except ValueError:
        return "no code"  # a web page, for example
    if isinstance(body, list) and body:
        body = body[0]  # Google
    if isinstance(body, dict) and not body.get("error") and isinstance(body.get("errors"), list) and body["errors"]:
        body = body["errors"][0]  # Cloudflare
    error = body.get("error") or body if isinstance(body, dict) else {}
    codes = [str(error.get(name) or "") for name in ("status", "type", "code")] if isinstance(error, dict) else []
    return " ".join(code for code in codes if re.fullmatch(r"[\w.-]{1,50}", code)) or "no code"


def send_twice(
    one_try: Send, model: dict[str, Any], messages: list[dict[str, Any]], tools: list[dict[str, Any]]
) -> dict[str, Any]:
    """A passing problem gets one other try, in the time that is left."""
    end = deadline(model)
    try:
        return one_try(model, messages, tools)
    except (OSError, http.client.HTTPException) as error:
        pause = pause_before_retry(error)
        if pause is None or pause >= end - time.monotonic():
            raise
    time.sleep(pause)
    return one_try({**model, "timeout": time_left(end)}, messages, tools)


def pause_before_retry(error: Exception) -> float | None:
    """Seconds to wait before the only other try, or None when it would be useless or too long for a customer."""
    if isinstance(error, urllib.error.HTTPError):
        if error.code != 429 and error.code < 500:
            return None  # a wrong key or a wrong setting will not get better
        asked = re.fullmatch(r"\d+(\.\d+)?", error.headers.get("Retry-After") or "")
        pause = float(asked[0]) if asked else 1
        return pause if pause <= LONGEST_PAUSE else None
    if isinstance(error, TimeoutError):
        return None  # the customer has already waited too long
    return 1


def read_answer(body: dict[str, Any]) -> tuple[dict[str, Any], tuple[int, int]]:
    message, usage = body["choices"][0]["message"], body.get("usage") or {}
    if isinstance(message.get("content"), list):  # some providers cut the text in pieces
        message["content"] = "".join(part.get("text", "") for part in message["content"])
    read, written = usage.get("prompt_tokens") or 0, usage.get("completion_tokens") or 0
    # Grok counts the tokens of its hidden reasoning in the total only.
    return message, (read, max(written, (usage.get("total_tokens") or 0) - read))


def longest_answer(model: dict[str, Any]) -> int | None:
    """The limit of tokens that is sent with each question. None: nothing stops the model but the time."""
    options = model.get("options", OPTIONS)
    limits = [options[name] for name in way_of(model).limits if type(options.get(name)) is int and options[name] > 0]
    return max(limits, default=None)


def lacks_its_limit(model: dict[str, Any]) -> bool:
    """Whether the provider will refuse each question, because it asks for a limit of tokens and gets none."""
    return way_of(model).needs_limit and longest_answer(model) is None


def forget_as_given(messages: list[dict[str, Any]]) -> None:
    """Remove what only the calls of one question need: see `AS_GIVEN`."""
    for message in messages:
        message.pop(AS_GIVEN, None)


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
    """Send the conversation, return the whole answer of the provider, in the form of an OpenAI-style address.

    A TimeoutError after `timeout` seconds.
    """
    end, way = deadline(model), way_of(model)
    content = {"model": model["name"], **way.write_messages(messages), **model.get("options", OPTIONS)}
    if tools:  # some providers refuse an empty list
        content["tools"] = [way.write_tool(tool) for tool in tools]
    request = urllib.request.Request(
        model["url"].rstrip("/") + way.path,
        data=json.dumps(content).encode(),
        headers={"Content-Type": "application/json", **way.write_key(read_key(model))},
    )
    return way.read_body(json.loads(stop_waiting_at(end, lambda: fetch(request, end))))


def to_anthropic_messages(messages: list[dict[str, Any]]) -> dict[str, Any]:
    """The rules apart, and the results of all the calls of one message together in the next one.

    https://platform.claude.com/docs/en/api/messages/create
    """
    written: list[dict[str, Any]] = []
    for role, group in itertools.groupby(messages, key=lambda message: message["role"]):
        if role == "tool":
            written.append({"role": "user", "content": [to_result(message) for message in group]})
        elif role == "assistant":
            written += [{"role": role, "content": message.get(AS_GIVEN) or to_blocks(message)} for message in group]
        elif role != "system":
            written += [{"role": role, "content": message["content"]} for message in group]
    rules = "\n\n".join(message["content"] for message in messages if message["role"] == "system")
    return {**({"system": rules} if rules else {}), "messages": written}


def to_result(message: dict[str, Any]) -> dict[str, Any]:
    """https://platform.claude.com/docs/en/agents-and-tools/tool-use/handle-tool-calls"""
    result = {"type": "tool_result", "tool_use_id": message["tool_call_id"], "content": message["content"]}
    failed = message["content"].startswith(f'"{FAILED}')  # the content is JSON, and a failure is a text in it
    return {**result, "is_error": True} if failed else result


def to_blocks(message: dict[str, Any]) -> list[dict[str, Any]]:
    """What the assistant said and called, without its thinking: a message of an old question, or a call of the program.

    An answer is kept after the filter, so the thinking that came with it no longer fits, and the provider would refuse
    it. It accepts messages without any.
    """
    text = message.get("content") or ""
    return [
        *([{"type": "text", "text": text}] if text.strip() else []),  # an empty one is refused
        *(
            {
                "type": "tool_use",
                "id": call["id"],
                "name": call["function"]["name"],
                "input": read_arguments(call["function"]["arguments"]),
            }
            for call in message.get("tool_calls") or []
        ),
    ]


def read_arguments(written: str) -> dict[str, Any]:
    """The arguments of a call as an object. Those of a call that was cut are lost: its result already said so."""
    try:
        arguments = json.loads(written)
    except ValueError:
        return {}
    return arguments if isinstance(arguments, dict) else {}


def to_anthropic_tool(tool: dict[str, Any]) -> dict[str, Any]:
    function = tool["function"]
    return {
        "name": function["name"],
        "description": function["description"],
        "input_schema": function["parameters"],
    }


def from_anthropic(body: dict[str, Any]) -> dict[str, Any]:
    """An answer of the Messages API in the form of the other providers.

    Its thinking goes nowhere but in `AS_GIVEN`: not in the text, and not in a log.
    """
    blocks, reason = body.get("content"), body.get("stop_reason") or ""
    if not isinstance(blocks, list):
        return body  # an error: `ask` logs its codes
    if reason in ("refusal", "schema_enforcement_failed"):  # what came before the stop is not an answer
        why = {"type": reason, "code": (body.get("stop_details") or {}).get("category")}
        log.warning("The provider stopped the answer: %s", error_codes(json.dumps(why)))
        blocks = []
    message: dict[str, Any] = {
        "role": "assistant",
        "content": "\n".join(block["text"] for block in blocks if block["type"] == "text"),
    }
    calls = [to_call(block) for block in blocks if block["type"] == "tool_use"]
    if calls:
        message |= {"tool_calls": calls, AS_GIVEN: blocks}
        if FINISHED.get(reason) == "length" and blocks[-1]["type"] == "tool_use":
            # The provider closes the arguments that the limit cut. Open again, they are refused as elsewhere: the model
            # reads an error, and no search is made with half of its words.
            calls[-1]["function"]["arguments"] = calls[-1]["function"]["arguments"][:-1]
    return {
        "id": body.get("id"),
        "model": body.get("model"),
        "choices": [{"index": 0, "message": message, "finish_reason": FINISHED.get(reason, reason)}],
        "usage": from_anthropic_usage(body.get("usage") or {}),
    }


def to_call(block: dict[str, Any]) -> dict[str, Any]:
    arguments = json.dumps(block["input"], ensure_ascii=False)
    return {"id": block["id"], "type": "function", "function": {"name": block["name"], "arguments": arguments}}


def from_anthropic_usage(usage: dict[str, Any]) -> dict[str, Any]:
    """`input_tokens` leaves out what a cache wrote or gave, and the provider bills the three."""
    fresh, saved, reused = (
        usage.get(name) or 0 for name in ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens")
    )
    return {
        "prompt_tokens": fresh + saved + reused,
        "completion_tokens": usage.get("output_tokens") or 0,  # with all the thinking
        "prompt_tokens_details": {"cached_tokens": reused, "cache_write_tokens": saved},
    }


# Why the Messages API stopped, in the words of the other providers. Another reason stays as it is.
FINISHED = {
    "end_turn": "stop",
    "stop_sequence": "stop",
    "tool_use": "tool_calls",
    "max_tokens": "length",
    "model_context_window_exceeded": "length",
    "refusal": "content_filter",
}


class Way(NamedTuple):
    """How a kind of provider speaks."""

    path: str  # after the `url` of the model
    limits: tuple[str, ...]  # the names that it knows for the limit of tokens
    needs_limit: bool  # it refuses a request without one
    write_key: Callable[[str], dict[str, str]]
    write_messages: Callable[[list[dict[str, Any]]], dict[str, Any]]
    write_tool: Callable[[dict[str, Any]], dict[str, Any]]
    read_body: Callable[[dict[str, Any]], dict[str, Any]]


# The values of `api` in [model].
WAYS = {
    "openai": Way(
        path="/chat/completions",
        limits=LIMITS,
        needs_limit=False,
        write_key=lambda key: {"Authorization": f"Bearer {key}"},
        write_messages=lambda messages: {"messages": messages},
        write_tool=lambda tool: tool,
        read_body=lambda body: body,
    ),
    "anthropic": Way(
        path="/messages",
        limits=("max_tokens",),
        needs_limit=True,
        write_key=lambda key: {"x-api-key": key, "anthropic-version": ANTHROPIC_VERSION},
        write_messages=to_anthropic_messages,
        write_tool=to_anthropic_tool,
        read_body=from_anthropic,
    ),
}


def way_of(model: dict[str, Any]) -> Way:
    """Never guessed from the address: a provider can have both."""
    return WAYS[model.get("api", "openai")]


def stop_waiting_at(end: float, work: Callable[[], bytes]) -> bytes:
    """Do this work in a thread of its own, and leave it there when it is late.

    The timeout of urllib is not enough: it starts again with each piece of data, and the search for the address of the
    provider has none. A pool of threads would keep the program from stopping before the late ones end.
    """
    result: Future[bytes] = Future()

    def run() -> None:
        try:
            result.set_result(work())
        except Exception as error:
            result.set_exception(error)

    threading.Thread(target=run, daemon=True).start()
    try:
        return result.result(time_left(end))
    except TimeoutError:
        raise TimeoutError(TOO_LATE) from None


def fetch(request: urllib.request.Request, end: float) -> bytes:
    try:
        with urllib.request.urlopen(request, timeout=time_left(end)) as response:
            return read_all(response, end)
    except urllib.error.HTTPError as error:
        try:
            with error:
                body = read_all(error.fp, end)
        except (OSError, http.client.HTTPException):
            body = b""  # the connection stopped before the end: this problem must not hide the first one
        raise urllib.error.HTTPError(error.url, error.code, error.msg, error.headers, io.BytesIO(body)) from None
    except urllib.error.URLError as error:  # urllib hides in it what stopped the connection
        if isinstance(error.reason, TimeoutError):
            raise error.reason from None
        raise


def read_all(response: Any, end: float) -> bytes:
    """Read piece by piece, so that a late thread ends with the next piece, and not with the last one."""
    pieces = []
    while piece := response.read1():
        pieces.append(piece)
        time_left(end)
    if response.length:  # `read1` does not say that the connection stopped before the end
        raise http.client.IncompleteRead(b"".join(pieces), response.length)
    return b"".join(pieces)

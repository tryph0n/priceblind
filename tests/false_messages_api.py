"""A false provider on this machine that speaks the Messages API of Anthropic. No AI, no network, no cost."""

import json
import re
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

from priceblind import advice

KEY = "test-key-1234"
THOUGHTS = ("thinking", "redacted_thinking")
# The fields of a request in https://platform.claude.com/docs/en/api/messages/create, without temperature, top_p and
# top_k: the version below refuses them (https://platform.claude.com/docs/en/api/versioning).
FIELDS = {"model", "max_tokens", "messages", "system", "tools", "tool_choice", "thinking", "output_config"} | {
    *("stop_sequences", "cache_control", "metadata", "service_tier", "inference_geo", "container", "stream")
}
EFFORTS = ("low", "medium", "high", "xhigh", "max")  # .../docs/en/build-with-claude/effort


def refused(headers, sent, replies):
    """What the documentation rules out in this request. Read on 2026-12-31.

    Args:
        headers: Those of the request.
        sent: Its body.
        replies: For each answer already given, what it answered to (see `before`) and its blocks.
    """
    if (headers["anthropic-version"], headers["content-type"]) != ("2026-10-21", "application/json"):
        yield "headers"
    yield from sent.keys() - FIELDS
    if not sent.get("model") or type(sent.get("max_tokens")) is not int or sent["max_tokens"] < 1:
        yield "model or max_tokens"
    if sent.get("output_config", {}).get("effort", "medium") not in EFFORTS:
        yield "effort"
    if "system" in sent and not sent["system"].strip():
        yield "empty system"
    for tool in sent.get("tools", []):
        if tool.keys() != {"name", "description", "input_schema"} or tool["input_schema"]["type"] != "object":
            yield "form of a tool"
    if sent["messages"][-1]["role"] != "user":
        yield "the last message is not from the user"
    waiting = []  # the calls of the message before
    for number, message in enumerate(sent["messages"]):
        content, is_user = message["content"], message["role"] == "user"
        blocks = [{"type": "text", "text": content}] if isinstance(content, str) else content
        if message.keys() != {"role", "content"} or message["role"] not in ("user", "assistant") or not blocks:
            yield "form of a message"
        if waiting != [block.get("tool_use_id") for block in blocks[: len(waiting)]]:
            yield "a call without its result in the next message"
        if any(block["type"] == "tool_result" for block in blocks[len(waiting) :]):
            yield "a result without its call"
        if any(block["type"] == "text" and not block["text"].strip() for block in blocks):
            yield "empty text"
        if is_user and any(block["type"] in (*THOUGHTS, "tool_use") for block in blocks):
            yield "a block of the assistant in a message of the user"
        calls = [block for block in blocks if block["type"] == "tool_use"]
        if any(not re.fullmatch(r"[\w-]+", call["id"], re.ASCII) or type(call["input"]) is not dict for call in calls):
            yield "form of a call"
        if any(block["type"] in THOUGHTS for block in blocks) and (before(sent, number), blocks) not in replies:
            yield "thinking that was changed, moved, cut, or that follows other messages than the first time"
        waiting = [call["id"] for call in calls]


def before(sent, number):
    """What a thinking block is tied to: the rules, the tools and each message before its own."""
    return json.dumps([sent.get("system"), sent.get("tools"), sent["messages"][:number]])


class MessagesApi(HTTPServer):
    """Plays a list of steps, one for each request but for the safety checks, which all get `check`.

    A step is a list of blocks, or a dictionary with what differs from a usual answer. `status` in it is the status of
    an error, and `headers` its headers. None: no answer before the server stops.

    `sent` and `checks` keep the requests, as text.
    """

    def __init__(self):
        super().__init__(("127.0.0.1", 0), Handler)
        self.steps, self.sent, self.checks, self.replies, self.stopped = [], [], [], [], threading.Event()
        self.check = [text("OTHER")]
        self.url = f"http://127.0.0.1:{self.server_port}/v1"


class Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        body = self.rfile.read(int(self.headers["Content-Length"])).decode()
        sent, is_check = json.loads(body), json.loads(body).get("system") == advice.RULES
        (self.server.checks if is_check else self.server.sent).append(body)
        if self.path != "/v1/messages":
            return self.refuse(404, "not_found_error", self.path)
        if self.headers["x-api-key"] != KEY:
            return self.refuse(401, "authentication_error", f"invalid x-api-key {self.headers['x-api-key']}")
        if problems := list(refused(self.headers, sent, self.server.replies)):
            return self.refuse(400, "invalid_request_error", ", ".join(problems))
        step = self.server.check if is_check else self.server.steps.pop(0)
        if step is None:
            return self.server.stopped.wait(60)
        given = {"content": step} if isinstance(step, list) else step
        if "status" in given:
            return self.refuse(given["status"], given["error"], f"Ann, {KEY}", given.get("headers", {}))
        self.server.replies.append((before(sent, len(sent["messages"])), given["content"]))
        calls_a_tool = any(block["type"] == "tool_use" for block in given["content"])
        return self.reply(
            200,
            {
                "id": "msg_1",
                "type": "message",
                "role": "assistant",
                "model": sent["model"],
                "stop_reason": "tool_use" if calls_a_tool else "end_turn",
                "stop_sequence": None,
                "usage": {"input_tokens": 1000, "output_tokens": 50},
                **given,
            },
        )

    def refuse(self, status, kind, message, headers=None):
        said = {"type": "error", "error": {"type": kind, "message": message}, "request_id": "req_1"}
        self.reply(status, said, headers)

    def reply(self, status, body, headers=None):
        self.send_response(status)
        for name, value in (headers or {}).items():
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(json.dumps(body).encode())

    def log_message(self, *_):
        pass


def text(words):
    return {"type": "text", "text": words}


def thinking(words, signature):
    return {"type": "thinking", "thinking": words, "signature": signature}


def call(call_id, name, **arguments):
    return {"type": "tool_use", "id": call_id, "name": name, "input": arguments}

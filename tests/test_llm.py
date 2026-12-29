import http.client
import io
import json
import re
import socket
import threading
import time
import urllib.error
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest

from priceblind import llm

ANSWER = {"choices": [{"message": {"content": "Hi."}}]}
BODY = json.dumps(ANSWER).encode()


def refusal(code, **headers):
    return urllib.error.HTTPError("https://example.com", code, "", headers, io.BytesIO())


def head(status, length):
    return f"HTTP/1.1 {status} \r\nContent-Length: {length}\r\n\r\n".encode()


@pytest.fixture
def provider():
    """Start a provider on this machine, which sends these pieces of an answer with a pause before each one.

    Return its settings, and what tells that somebody closed the connection before the last piece.
    """
    servers = []

    def start(*pieces, pause=0.0):
        left = threading.Event()

        class Provider(BaseHTTPRequestHandler):
            def do_POST(self):
                self.rfile.read(int(self.headers["Content-Length"]))
                try:
                    for piece in pieces:
                        time.sleep(pause)
                        self.wfile.write(piece)
                except OSError:
                    left.set()

            def log_message(self, *line):
                pass

        servers.append(HTTPServer(("127.0.0.1", 0), Provider))
        threading.Thread(target=servers[-1].serve_forever, args=(0.01,), daemon=True).start()
        return {"url": f"http://127.0.0.1:{servers[-1].server_port}", "name": "test"}, left

    yield start
    for server in servers:
        server.shutdown()
        server.server_close()


@pytest.fixture
def ask(monkeypatch):
    """Call a provider that gives these answers in order. Return the text and the pauses."""

    def run(*answers, model=None):
        left, pauses = list(answers), []

        def send(*request):
            answer = left.pop(0)
            if isinstance(answer, Exception):
                raise answer
            return answer

        monkeypatch.setattr(llm, "send", send)
        monkeypatch.setattr(llm.time, "sleep", pauses.append)
        return llm.ask(model or {}, [], [])[0]["content"], pauses

    return run


@pytest.mark.parametrize(
    "error, pause",
    [
        (refusal(429), 1),
        (refusal(429, **{"Retry-After": "2.5"}), 2.5),
        (refusal(503), 1),
        (urllib.error.URLError(ConnectionRefusedError()), 1),
        (ConnectionResetError(), 1),
    ],
)
def test_a_passing_problem_is_tried_again_once(ask, error, pause):
    assert ask(error, ANSWER) == ("Hi.", [pause])
    with pytest.raises(type(error)):
        ask(error, error, ANSWER)


def test_who_sends_the_requests_itself_sees_each_try(monkeypatch):
    replies, seen = [refusal(503), ANSWER], []

    def one_try(*request):
        seen.append(request)
        if isinstance(reply := replies.pop(0), Exception):
            raise reply
        return reply

    monkeypatch.setattr(llm.time, "sleep", lambda seconds: None)
    model = {"name": "test", "timeout": 60}
    assert llm.ask(model, ["question"], ["tool"], one_try)[0]["content"] == "Hi."
    [first, second] = seen
    assert first == (model, ["question"], ["tool"])
    assert second == ({"name": "test", "timeout": second[0]["timeout"]}, ["question"], ["tool"])
    assert 0 < second[0]["timeout"] < 60  # what the first try left


def test_a_try_that_would_start_too_late_is_not_sent(ask):
    with pytest.raises(urllib.error.HTTPError):  # and not the answer of the second try
        ask(refusal(429, **{"Retry-After": "3"}), ANSWER, model={"timeout": 2})


@pytest.mark.parametrize(
    "pieces",
    [
        [*(bytes([byte]) for byte in head(200, len(BODY))), *(bytes([byte]) for byte in BODY)],
        [head(200, len(BODY)), *(bytes([byte]) for byte in BODY)],
    ],
    ids=["from its first line", "from its body"],
)
def test_an_answer_that_comes_byte_after_byte_is_stopped_at_the_limit(provider, pieces):
    model, left = provider(*pieces, pause=0.02)  # without a limit, the whole answer comes after one or two seconds
    with pytest.raises(TimeoutError, match=r"see `timeout` in the \[model\] section"):
        llm.send(model | {"timeout": 0.2}, [], [])
    assert left.wait(10)  # the connection does not stay open behind the customer


def test_the_search_for_the_address_of_the_provider_is_stopped_at_the_limit(monkeypatch):
    end = threading.Event()
    monkeypatch.setattr(socket, "getaddrinfo", lambda *address, **options: end.wait(10) and [])
    with pytest.raises(TimeoutError):
        llm.send({"url": "http://localhost:1", "name": "test", "timeout": 0.1}, [], [])
    end.set()


def test_a_connection_that_is_too_slow_gives_the_same_error_as_a_slow_answer(monkeypatch):
    def too_slow(*address, **options):
        raise TimeoutError("timed out")

    monkeypatch.setattr(socket, "getaddrinfo", too_slow)  # called by urllib, which raises an URLError
    with pytest.raises(TimeoutError, match=r"see `timeout` in the \[model\] section"):
        llm.send({"url": "http://localhost:1", "name": "test"}, [], [])


def test_an_answer_in_pieces_is_read_whole(provider):
    model, _ = provider(head(200, len(BODY)), BODY[:9], BODY[9:], pause=0.01)
    assert llm.send(model, [], []) == ANSWER


def test_an_answer_cut_before_its_end_is_an_error_that_is_tried_again(provider):
    model, _ = provider(head(200, len(BODY) + 1), BODY)
    with pytest.raises(http.client.IncompleteRead) as raised:
        llm.send(model, [], [])
    assert llm.pause_before_retry(raised.value) == 1


def test_a_question_ends_before_the_service_and_the_proxy_of_the_guide_give_up():
    guide = (Path(__file__).resolve().parents[1] / "docs/setup.md").read_text(encoding="utf-8")
    limits = re.findall(r"^\s*(?:TimeoutStopSec=|proxy_read_timeout )(\d+)", guide, re.M)
    assert len(limits) == 2 and min(map(int, limits)) > llm.TIMEOUT


@pytest.mark.parametrize(
    "error",
    [refusal(401), refusal(429, **{"Retry-After": "60"}), TimeoutError()],
)
def test_a_lasting_problem_is_not(ask, error):
    with pytest.raises(type(error)):
        ask(error, ANSWER)


@pytest.mark.parametrize(
    "status, body, code",
    [
        (400, '{"error": {"message": "Bad request: Ann", "type": "invalid_request_error"}}', "invalid_request_error"),
        (400, '[{"error": {"message": "Bad request: Ann", "status": "INVALID_ARGUMENT"}}]', "INVALID_ARGUMENT"),
        (429, '{"errors": [{"message": "No neurons left for Ann", "code": 3036}], "success": false}', "3036"),
        (400, '{"error": {"code": "invalid_model"}, "errors": ["Bad request: Ann"]}', "invalid_model"),
        (200, '{"error": {"message": "No credit left for Ann", "code": 402}}', "402"),
        (400, '{"error": {"code": "bad request: Ann"}}', "no code"),
        (502, "<html>Ann</html>", "no code"),
    ],
    ids=["object", "list", "list of errors", "object and list", "status 200", "a sentence as a code", "web page"],
)
def test_the_error_of_the_provider_is_logged_without_the_words_of_the_customer(ask, caplog, status, body, code):
    if status == 200:
        answers = [json.loads(body)]
    else:  # twice: a 502 is tried again
        answers = [
            urllib.error.HTTPError("https://example.com", status, "Bad key of Ann", {}, io.BytesIO(body.encode()))
            for _ in range(2)
        ]
    with pytest.raises((urllib.error.HTTPError, ValueError)) as raised:
        ask(*answers)
    assert code in caplog.text and "Ann" not in caplog.text
    assert "Ann" not in str(raised.value)  # `chat` shows it on the screen


@pytest.mark.parametrize("sent, code", [(0, "invalid_api_key"), (1, "no code")], ids=["whole", "cut"])
def test_a_refusal_keeps_its_status_also_when_its_body_is_cut(provider, caplog, sent, code):
    body = b'{"error": {"code": "invalid_api_key"}}'
    model, _ = provider(head(401, len(body) + sent), body)
    with pytest.raises(urllib.error.HTTPError):
        llm.ask(model, [], [])
    assert f"401, {code}" in caplog.text


@pytest.mark.parametrize("key", ["sk-1\n4242", "sk-1 4242", "sk-14242’"], ids=["line break", "space", "quote"])
def test_a_key_that_was_badly_copied_is_not_shown(monkeypatch, key):
    monkeypatch.setenv("TEST_KEY", key)
    with pytest.raises(ValueError, match="variable TEST_KEY has a space") as raised:
        llm.send({"url": "http://localhost:1", "name": "test", "key_env": "TEST_KEY"}, [], [])
    assert "4242" not in str(raised.value)


def test_the_spaces_around_a_key_do_not_count(monkeypatch):
    monkeypatch.setenv("TEST_KEY", " sk-1\n")
    assert llm.read_key({"key_env": "TEST_KEY"}) == "sk-1"


@pytest.mark.parametrize("total, written", [({}, 5), ({"total_tokens": 45}, 35)], ids=["no total", "hidden tokens"])
def test_hidden_tokens_are_counted(total, written):
    body = {**ANSWER, "usage": {"prompt_tokens": 10, "completion_tokens": 5, **total}}
    assert llm.read_answer(body)[1] == (10, written)


def test_an_answer_that_was_cut_is_logged(ask, caplog):
    assert ask({"choices": [{"message": {"content": "Hi."}, "finish_reason": "length"}]}) == ("Hi.", [])
    assert "max_tokens" in caplog.text

import http.client
import io
import json
import urllib.error

import pytest

from priceblind import llm

ANSWER = {"choices": [{"message": {"content": "Hi."}}]}


def refusal(code, **headers):
    return urllib.error.HTTPError("https://example.com", code, "", headers, io.BytesIO())


class Body(io.BytesIO):
    """The body of an error: a text, or the problem that stops its reading."""

    def __init__(self, content):
        self.problem = content if isinstance(content, Exception) else None
        super().__init__(b"" if self.problem else content.encode())

    def read(self, size=-1):
        if self.problem:
            raise self.problem
        return super().read(size)


@pytest.fixture
def ask(monkeypatch):
    """Call a provider that gives these answers in order. Return the text and the pauses."""

    def run(*answers):
        left, pauses = list(answers), []

        def send(*request):
            answer = left.pop(0)
            if isinstance(answer, Exception):
                raise answer
            return answer

        monkeypatch.setattr(llm, "send", send)
        monkeypatch.setattr(llm.time, "sleep", pauses.append)
        return llm.ask({}, [], [])[0]["content"], pauses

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
    assert llm.ask({"name": "test"}, ["question"], ["tool"], one_try)[0]["content"] == "Hi."
    assert seen == [({"name": "test"}, ["question"], ["tool"])] * 2


@pytest.mark.parametrize(
    "error",
    [refusal(401), refusal(429, **{"Retry-After": "60"}), TimeoutError(), urllib.error.URLError(TimeoutError())],
)
def test_a_lasting_problem_is_not(ask, error):
    with pytest.raises(type(error)):
        ask(error, ANSWER)


@pytest.mark.parametrize(
    "status, body, code",
    [
        (400, '{"error": {"message": "Bad request: Ann", "type": "invalid_request_error"}}', "invalid_request_error"),
        (400, '[{"error": {"message": "Bad request: Ann", "status": "INVALID_ARGUMENT"}}]', "INVALID_ARGUMENT"),
        (200, '{"error": {"message": "No credit left for Ann", "code": 402}}', "402"),
        (400, '{"error": {"code": "bad request: Ann"}}', "no code"),
        (502, "<html>Ann</html>", "no code"),
        (400, ConnectionResetError(), "400"),
        (400, http.client.IncompleteRead(b""), "400"),
    ],
    ids=["object", "list", "status 200", "a sentence as a code", "web page", "connection cut", "body cut"],
)
def test_the_error_of_the_provider_is_logged_without_the_words_of_the_customer(ask, caplog, status, body, code):
    if status == 200:
        answers = [json.loads(body)]
    else:  # twice: a 502 is tried again
        answers = [
            urllib.error.HTTPError("https://example.com", status, "Bad key of Ann", {}, Body(body)) for _ in range(2)
        ]
    with pytest.raises((urllib.error.HTTPError, ValueError)) as raised:
        ask(*answers)
    assert code in caplog.text and "Ann" not in caplog.text
    assert "Ann" not in str(raised.value)  # `chat` shows it on the screen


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

import io
import urllib.error

import pytest

from priceblind import llm

ANSWER = {"choices": [{"message": {"content": "Hi."}}]}


def refusal(code, **headers):
    return urllib.error.HTTPError("https://example.com", code, "", headers, io.BytesIO())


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


@pytest.mark.parametrize(
    "error",
    [refusal(401), refusal(429, **{"Retry-After": "60"}), TimeoutError(), urllib.error.URLError(TimeoutError())],
)
def test_a_lasting_problem_is_not(ask, error):
    with pytest.raises(type(error)):
        ask(error, ANSWER)

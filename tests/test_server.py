import asyncio
import json

import pytest
from conftest import ScriptedModel
from fastapi import HTTPException, Request
from fastapi.testclient import TestClient

from priceblind import server
from priceblind.assistant import Conversation
from priceblind.server import App, web_app


@pytest.fixture
def post(shop):
    """A function that posts a question to the server, answered by a scripted model."""
    models = []
    app = App(shop, lambda: Conversation(shop, models[-1]))

    def run(body, *steps, headers=None):
        models.append(ScriptedModel(*steps))
        content = body if isinstance(body, (str, bytes)) else json.dumps(body)
        response = TestClient(web_app(app)).post("/ask", content=content, headers=headers)
        return response.status_code, response.json() if response.status_code == 200 else None

    return run


def test_an_answer_and_its_follow_up(post):
    status, first = post({"question": "A corded drill 600 W?"}, "Yes.", "Still yes.")
    assert status == 200 and first["products"][0]["title"] == "Corded drill"
    assert "back_room" not in first and "checked" not in first
    _, second = post({"question": "Sure?", "conversation": first["conversation"]})
    assert second["text"] == "Still yes."


def test_a_failing_model_still_gives_a_reply(post, caplog):
    assert post({"question": "Hello"})[1]["text"].startswith("The assistant is not available")
    assert "Traceback" in caplog.text  # the owner can find out why


def test_a_failing_model_does_not_erase_the_conversation(shop):
    model = ScriptedModel("Hi.", ("search_products", {"words": "drill"}))  # then nothing more to play: an error
    app = App(shop, lambda: Conversation(shop, model))
    first = app.ask("Hello")
    messages = app.conversations[first["conversation"]][0].messages
    before = list(messages)
    assert app.ask("A drill?", first["conversation"])["conversation"] == first["conversation"]
    assert messages == before
    model.steps.append("Here.")
    assert app.ask("A drill?", first["conversation"])["text"] == "Here."


def test_a_busy_conversation_answers_at_once(shop):
    shop.settings["max_questions_per_day"] = 2
    replies = []

    def model(settings, messages, tools):
        if not replies:  # the visitor asks again before the first answer
            replies.append(app.ask("Hurry up!", *app.conversations))
        return {"content": "Hi."}, (0, 0)

    app = App(shop, lambda: Conversation(shop, model))
    first = app.ask("Hello")
    assert first["text"] == "Hi." and replies[0]["text"].startswith("The assistant is not available")
    assert replies[0]["conversation"] == first["conversation"]
    assert app.ask("Again", first["conversation"])["text"] == "Hi."  # free, and only the second question of the day


def test_the_daily_limit_protects_the_bill(shop, post):
    shop.settings["max_questions_per_day"] = 1
    assert post({"question": "Hello"}, "Hi.")[1]["text"] == "Hi."
    assert post({"question": "Hello"}, "Hi.")[1]["text"].startswith("The assistant is not available")


@pytest.mark.parametrize(
    "body", ["", "[]", "{}", '{"question": ""}', '{"question": "a", "conversation": 3}', "[" * 9000]
)
def test_nonsense_is_refused(post, body):
    assert post(body)[0] == 400


def test_a_request_that_is_too_long_is_refused(post):
    assert post({"question": "a" * 9000}, "Hi.")[0] == 200
    assert post({"question": "a" * 10_000}, "Hi.")[0] == 413


def test_a_request_that_never_ends_is_dropped(monkeypatch):
    monkeypatch.setattr(server, "MAX_WAIT", 0.01)

    async def receive():
        await asyncio.sleep(60)

    with pytest.raises(HTTPException, match="408"):
        asyncio.run(server.read_question(Request({"type": "http"}, receive)))


def test_other_sites_cannot_spend_the_budget(shop, post):
    shop.settings["site"] = "https://shop.example"
    assert post({"question": "Hello"}, "Hi.", headers={"Origin": "https://evil.example"})[0] == 403
    assert post({"question": "Hello"}, "Hi.", headers={"Origin": "https://shop.example"})[0] == 200


def test_only_the_site_of_the_shop_can_read_the_answers(shop):
    shop.settings["site"] = "https://Shop.example/"
    client = TestClient(web_app(App(shop)))
    before_a_question = {"Access-Control-Request-Method": "POST", "Access-Control-Request-Headers": "content-type"}
    for site, allowed in (("https://shop.example", "https://shop.example"), ("https://evil.example", None)):
        for response in (
            client.options("/ask", headers={"Origin": site, **before_a_question}),
            client.get("/settings", headers={"Origin": site}),
        ):
            assert response.headers.get("Access-Control-Allow-Origin") == allowed


def test_only_the_demo_shows_the_back_room(shop):
    pages = ("/chat.js", "/settings", "/", "/icons/cup.svg", "/docs", "/openapi.json")
    for demo, expected in ((True, [200, 200, 200, 200, 404, 404]), (False, [200, 200, 404, 404, 404, 404])):
        client = TestClient(web_app(App(shop, demo=demo)))
        assert [client.get(page).status_code for page in pages] == expected


def test_half_an_emoji_does_not_stop_the_answer(post):
    """A model that reaches its limit of tokens can stop in the middle of a character."""
    assert post({"question": "Hello"}, "Hi \ud83d")[0] == 200

import asyncio
import json
import threading
import urllib.error
from datetime import date
from types import SimpleNamespace

import pytest
from conftest import ScriptedModel
from fastapi import HTTPException, Request
from fastapi.testclient import TestClient

from priceblind import advice, server
from priceblind.assistant import Conversation
from priceblind.server import App, web_app
from priceblind.shop import Shop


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


def test_a_failing_model_still_gives_a_reply_and_the_contact_of_the_shop(shop, post, caplog):
    shop.contact = "Call us."
    _, answer = post({"question": "Hello"})
    assert (answer["text"], answer["contact"]) == (shop.labels["error"], "Call us.")
    assert "Traceback" in caplog.text  # the owner can find out why


def test_a_refusal_of_the_provider_is_logged_without_its_words(shop, caplog):
    def model(settings, messages, tools):
        raise urllib.error.HTTPError("https://example.com", 401, "Bad key of Ann", {}, None)

    App(shop, lambda: Conversation(shop, model)).ask("Hello")
    assert "HTTPError" in caplog.text and "Ann" not in caplog.text


def test_a_failing_model_does_not_erase_the_conversation(shop):
    model = ScriptedModel("Hi.", ("search_products", {"words": "drill"}))  # then nothing more to play: an error
    app = App(shop, lambda: Conversation(shop, model))
    first = app.ask("Hello")
    messages = app.conversations[first["conversation"]].conversation.messages
    before = list(messages)
    assert app.ask("A drill?", first["conversation"])["conversation"] == first["conversation"]
    assert messages == before
    model.steps.append("Here.")
    assert app.ask("A drill?", first["conversation"])["text"] == "Here."


def test_a_busy_conversation_answers_at_once(shop):
    """The visitor asks again at the last moment: when the answer is written, and not yet checked."""
    shop.settings["max_questions_per_day"], shop.contact = 2, "Call us."
    replies = []

    def model(settings, messages, tools):
        if not advice.is_check(messages):
            return {"content": "Hi."}, (0, 0)
        if not replies:
            replies.append(app.ask("Hurry up!", *app.conversations))
        return {"content": "OTHER"}, (0, 0)

    app = App(shop, lambda: Conversation(shop, model))
    first = app.ask("Hello")
    assert first["text"] == "Hi." and replies[0]["text"].startswith("I am still answering")
    assert replies[0]["conversation"] == first["conversation"] and not replies[0]["contact"]  # the answer is coming
    assert app.ask("Again", first["conversation"])["text"] == "Hi."  # free, and only the second question of the day


def test_a_conversation_is_forgotten_one_hour_after_its_last_answer(shop):
    now = [1000.0]
    app = App(shop, lambda: Conversation(shop, ScriptedModel("Hi.")))
    app.clock = lambda: now[0]
    quiet, active = app.ask("Hello")["conversation"], app.ask("Hello")["conversation"]
    now[0] += server.MAX_AGE - 1
    app.ask("Still there?", active)  # the hour of this one starts again, though the answer is a failure for the model
    app.forget_old()
    assert set(app.conversations) == {quiet, active}
    now[0] += 1
    app.forget_old()
    assert set(app.conversations) == {active}
    now[0] += server.MAX_AGE
    app.forget_old()
    assert not app.conversations


def test_the_server_forgets_a_conversation_with_no_new_question(shop, monkeypatch):
    app = App(shop, lambda: Conversation(shop, ScriptedModel("Hi.")))
    app.ask("Hello")
    app.clock = lambda: float("inf")
    forget_old, cleaned = app.forget_old, threading.Event()
    monkeypatch.setattr(app, "forget_old", lambda: (forget_old(), cleaned.set()))
    monkeypatch.setattr(server.time, "sleep", lambda seconds: None)  # the minute between two clean-ups
    monkeypatch.setattr(server.uvicorn.Server, "run", lambda self, sockets: cleaned.wait(5))
    server.serve(app, None)
    assert not app.conversations


def test_a_conversation_being_answered_is_not_forgotten(shop):
    now = [1000.0]
    seen = []

    def model(settings, messages, tools):
        now[0] += 2 * server.MAX_AGE  # the answer takes longer than the hour
        app.forget_old()
        seen.append(len(app.conversations))
        return {"content": "Hi."}, (0, 0)

    app = App(shop, lambda: Conversation(shop, model))
    app.clock = lambda: now[0]
    first = app.ask("Hello")
    assert seen[0] == 1 and list(app.conversations) == [first["conversation"]]
    now[0] += server.MAX_AGE - 1
    app.forget_old()
    assert list(app.conversations) == [first["conversation"]]  # the hour starts at the end of the answer


def test_the_daily_limit_protects_the_bill_until_the_next_day(shop, monkeypatch):
    calendar = SimpleNamespace(today=lambda: date(2026, 1, 31))
    monkeypatch.setattr(server, "date", calendar)
    shop.settings["max_questions_per_day"] = 1
    app = App(shop, lambda: Conversation(shop, ScriptedModel("Hi.")))
    assert [app.ask("Hello")["text"] for _ in range(2)] == ["Hi.", shop.labels["error"]]
    calendar.today = lambda: date(2026, 2, 1)
    assert [app.ask("Hello")["text"] for _ in range(2)] == ["Hi.", shop.labels["error"]]


def test_a_conversation_closes_after_its_limit_of_questions(shop, monkeypatch):
    monkeypatch.setattr(server, "MAX_QUESTIONS", 2)
    shop.contact = "Call us."
    model = ScriptedModel("Hi.", "Hi again.", "One too many.")
    app = App(shop, lambda: Conversation(shop, model))
    conversation = app.ask("Hello")["conversation"]
    answers = [app.ask("Hello", conversation) for _ in range(2)]
    assert [(answer["text"], answer["contact"]) for answer in answers] == [
        ("Hi again.", ""),
        (shop.labels["error"], "Call us."),
    ]
    assert len(model.sent) == 2


def test_a_shop_without_a_daily_limit_still_gets_one(shop):
    shop.contact = "Call us."
    app = App(shop, lambda: Conversation(shop, ScriptedModel("Hi.")))
    app.questions_today = 1000
    answer = app.ask("Hello")
    assert (answer["text"], answer["contact"]) == (shop.labels["error"], "Call us.")


def test_the_daily_limit_is_logged_once(shop, caplog):
    shop.settings["max_questions_per_day"] = 1
    app = App(shop, lambda: Conversation(shop, ScriptedModel("Hi.")))
    for _ in range(3):
        app.ask("Hello")
    assert caplog.text.count("max_questions_per_day") == 1


@pytest.mark.parametrize(
    "body", ["", "[]", "{}", '{"question": ""}', '{"question": "a", "conversation": 3}', "[" * 9000]
)
def test_nonsense_is_refused(post, body):
    assert post(body)[0] == 400


@pytest.mark.parametrize(
    "sent, found",
    [
        ({"product": " A2 "}, True),
        ({"product": "a" * 100}, True),
        ({"product": "a" * 101}, False),
        ({"product": "no such id"}, False),
        ({"product": 42}, False),
        ({"product": None}, False),
        ({}, False),
    ],
    ids=["an id", "the longest", "too long", "unknown", "a number", "null", "an old chat box"],
)
def test_only_a_good_id_of_the_page_reaches_the_conversation_and_no_id_is_refused(open_shop, caplog, sent, found):
    caplog.set_level("DEBUG", "priceblind")
    rows = "".join(f"{i},Corded drill\n" for i in ("A2", "a" * 100, "a" * 101, "42"))
    shop, model = open_shop(f"id,title\n{rows}"), ScriptedModel("Hello.")
    app = App(shop, lambda: Conversation(shop, model))
    response = TestClient(web_app(app)).post("/ask", json={"question": "Is this one heavy?", **sent})
    assert (response.status_code, response.json()["text"]) == (200, "Hello.")
    assert ("Corded drill" in model.sent[0]) == found
    assert str(sent.get("product")).strip() not in model.sent[0] + caplog.text  # words of a stranger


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


def test_a_chat_box_hidden_by_a_wrong_site_is_told_in_the_log(shop, caplog):
    """The box reads /settings before it appears, so nobody can ask a question that would be refused and logged."""
    shop.settings["site"] = "https://www.shop.example"
    client = TestClient(web_app(App(shop)))
    origins = ({}, {"Origin": "https://www.shop.example"}, {"Origin": "https://shop.example"})
    assert [client.get("/settings", headers=origin).status_code for origin in origins] == [200, 200, 403]
    assert "'https://shop.example': `site` is https://www.shop.example" in caplog.text


@pytest.mark.parametrize(
    "lines, language, send, contact, delivers_to",
    [
        ("", "en", "Send", "", ""),
        (
            'language = "fr"\ncontact = "Appelez-nous."\ndelivers_to = "France métropolitaine"\n',
            "fr",
            "Envoyer",
            "Appelez-nous.",
            "France métropolitaine",
        ),
    ],
    ids=["by default", "French"],
)
def test_the_chat_box_gets_its_texts_from_the_settings_of_the_shop(
    shop, tmp_path, lines, language, send, contact, delivers_to
):
    file = tmp_path / "shop.toml"
    file.write_text(lines + file.read_text(encoding="utf-8"), encoding="utf-8")
    sent = TestClient(web_app(App(Shop(file)))).get("/settings").json()
    assert (sent["language"], sent["labels"]["send"], sent["contact"]) == (language, send, contact)
    assert sent["delivers_to"] == delivers_to


@pytest.mark.parametrize(
    "sent, status",
    [("{etag}", 304), ("W/{etag}", 304), (None, 200)],
    ids=["same file", "weak form, after a proxy that compresses", "first visit"],
)
def test_a_page_that_has_the_chat_box_is_not_sent_it_again(shop, sent, status):
    shop.settings["site"] = "https://www.shop.example"
    client = TestClient(web_app(App(shop)))
    etag = client.get("/chat.js").headers["ETag"]
    headers = {"Origin": "https://www.shop.example"}
    if sent:
        headers["If-None-Match"] = sent.format(etag=etag)
    response = client.get("/chat.js", headers=headers)
    assert response.status_code == status
    # the 304 keeps what lets the other site use the file, and the rule that makes the page ask again
    assert response.headers["Cache-Control"] == "no-cache" and response.headers["ETag"] == etag
    assert response.headers["Access-Control-Allow-Origin"] == "https://www.shop.example"
    assert (response.content == b"") == (status == 304)


def test_an_updated_chat_box_is_sent_to_a_page_that_has_the_old_one(shop, tmp_path, monkeypatch):
    (tmp_path / "web").mkdir()
    monkeypatch.setattr(server, "HERE", tmp_path)
    tags = []
    for script in ("// one", "// two"):
        (tmp_path / "web" / "chat.js").write_text(script, encoding="utf-8")
        tags.append(TestClient(web_app(App(shop))).get("/chat.js").headers["ETag"])
    assert tags[0] != tags[1]
    old = TestClient(web_app(App(shop))).get("/chat.js", headers={"If-None-Match": tags[0]})
    assert (old.status_code, old.text) == (200, "// two")


def test_only_the_demo_shows_the_back_room(shop):
    pages = ("/chat.js", "/settings", "/", "/icons/cup.svg", "/docs", "/openapi.json")
    for demo, expected in ((True, [200, 200, 200, 200, 404, 404]), (False, [200, 200, 404, 404, 404, 404])):
        client = TestClient(web_app(App(shop, demo=demo)))
        assert [client.get(page).status_code for page in pages] == expected


def test_half_an_emoji_does_not_stop_the_answer(post):
    """A model that reaches its limit of tokens can stop in the middle of a character."""
    assert post({"question": "Hello"}, "Hi \ud83d")[0] == 200

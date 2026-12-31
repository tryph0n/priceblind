"""The web server: the chat box for a shop page, and a demo page that also shows the back room.

One process: the conversations and the count of the day live in its memory. Put it behind a web server that adds
HTTPS and a limit on requests: see docs/setup.md.
"""

import asyncio
import hashlib
import http.client
import json
import logging
import secrets
import socket
import threading
import time
import urllib.error
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Annotated, Any, TypeVar

import uvicorn
from fastapi import Depends, FastAPI, HTTPException, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, BeforeValidator, StringConstraints, ValidationError
from starlette.datastructures import Headers
from starlette.requests import ClientDisconnect

from priceblind.assistant import Conversation, is_look_up
from priceblind.shop import Shop

HERE = Path(__file__).parent
MAX_CONVERSATIONS = 500
MAX_AGE = 60 * 60  # seconds since the last answer, then the conversation is forgotten: web/chat.js has the same hour
MAX_QUESTIONS = 30  # per conversation
MAX_MEMORY = 100_000  # characters per conversation: all of it is sent, and paid, again at each question
MAX_LENGTH = 500  # characters per question
MAX_ID = 100  # characters in the id of a product. Google takes 50 at most, but nothing checks it in a file
MAX_BODY = 10_000  # bytes per request
MAX_WAIT = 30  # seconds to send a request
CLOSE = {"Connection": "close"}  # after a refusal: the rest of the request is not read

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class Trial:
    """The visitor writes what an AI could answer, and sees what the program does with it.

    Only the demo with recorded answers gives one to `App`. Without it, the address does not exist: no safety check is
    made on these words, so a shop must never have it.
    """

    new_conversation: Callable[[str], Conversation]  # its model answers with the words of the visitor
    examples: dict[str, dict[str, str]]  # for each question that he can choose: a false or right answer to start from


@dataclass
class Talk:
    """A conversation that the server keeps, with what it needs to answer one question at a time and to forget it."""

    conversation: Conversation
    busy: threading.Lock
    last_answer: float  # monotonic time: the end of the last answer, or the start before any


class App:
    """The state shared by all visitors."""

    def __init__(
        self,
        shop: Shop,
        new_conversation: Callable[[], Conversation] | None = None,
        suggestions: Sequence[str] = (),
        demo: bool = False,
        trial: Trial | None = None,
    ) -> None:
        self.shop, self.demo, self.suggestions, self.trial = shop, demo, suggestions, trial
        self.new_conversation = new_conversation or (lambda: Conversation(shop))
        self.conversations: dict[str, Talk] = {}
        self.clock = time.monotonic  # a test sets it
        self.today, self.questions_today = date.today(), 0
        self.lock = threading.Lock()  # for the conversations and the count of the day

    def ask(self, question: str, conversation_id: str | None = None, product: str = "") -> dict[str, Any]:
        with self.lock:
            if not self.may_ask():
                return self.sorry()
            if conversation_id is None or conversation_id not in self.conversations:
                conversation_id = self.start_conversation()
            talk = self.conversations[conversation_id]
            conversation, busy = talk.conversation, talk.busy
            # One question at a time in a conversation. Waiting here would keep a thread from the other visitors.
            if not busy.acquire(blocking=False):
                self.questions_today -= 1  # nothing is sent to the model
                busy_now = {"text": self.shop.labels["busy"], "contact": "", "conversation": conversation_id}
                return {**self.sorry(), **busy_now}
        try:
            if is_full(conversation):
                return self.sorry()
            return {**self.answer(conversation, question, product), "conversation": conversation_id}
        finally:
            talk.last_answer = self.clock()  # also after a failure: the words are still in the memory
            busy.release()

    def try_words(self, trial: Trial, question: str, words: str) -> dict[str, Any]:
        """The answer to this question if the model writes these words, in a conversation that is not kept."""
        with self.lock:
            if not self.may_ask():
                return self.sorry()
        return self.answer(trial.new_conversation(words), question)

    def answer(self, conversation: Conversation, question: str, product: str = "") -> dict[str, Any]:
        """What the visitor gets, whatever happens to the model. In the demo, with the back room."""
        try:
            answer = conversation.ask(question[:MAX_LENGTH], product)
            if self.demo:
                answer["back_room"] = {
                    **back_room(conversation.messages),
                    "checked": conversation.checked,
                    "safety_check": [message["content"] for message in conversation.safety_check],
                    "is_recorded": self.shop.model is None,  # the page then says that no model did the check
                }
            return answer
        except Exception as error:  # the model is unreachable or answered nonsense: the visitor must get a reply
            # A traceback ends with the words of the provider, which can hold the key: llm.py logged its codes.
            from_provider = isinstance(error, (urllib.error.HTTPError, http.client.HTTPException))
            log.error("No answer from the model: %s", type(error).__name__, exc_info=not from_provider)
            return self.sorry()

    def sorry(self) -> dict[str, Any]:
        return {
            "text": self.shop.labels["error"],
            "products": [],
            "total": "",
            "delivery": [],
            "info": [],
            "contact": self.shop.contact,
        }

    def may_ask(self) -> bool:
        """Count the questions of the day. The limit protects the bill."""
        if self.today != date.today():
            self.today, self.questions_today = date.today(), 0
        self.questions_today += 1
        limit = self.shop.settings.get("max_questions_per_day", 1000)
        if self.questions_today == limit + 1:  # once a day, not for each visitor
            log.warning("No more answers today: max_questions_per_day (%s) is reached", limit)
        return self.questions_today <= limit

    def start_conversation(self) -> str:
        conversation_id = secrets.token_urlsafe(16)
        self.conversations[conversation_id] = Talk(self.new_conversation(), threading.Lock(), self.clock())
        if len(self.conversations) > MAX_CONVERSATIONS:
            del self.conversations[next(iter(self.conversations))]  # the oldest one
        return conversation_id

    def forget_old(self) -> None:
        """Forget each conversation whose last answer is one hour old, so that the words of a customer do not stay in
        a quiet shop. A conversation that is being answered stays: its hour starts when the answer ends."""
        with self.lock:
            now = self.clock()
            for conversation_id, talk in list(self.conversations.items()):
                if not talk.busy.locked() and now - talk.last_answer >= MAX_AGE:
                    del self.conversations[conversation_id]


def is_full(conversation: Conversation) -> bool:
    asked = sum(message["role"] == "user" for message in conversation.messages)
    return asked >= MAX_QUESTIONS or sum(len(message["content"]) for message in conversation.messages) > MAX_MEMORY


def back_room(messages: list[dict[str, Any]]) -> dict[str, Any]:
    """What was exchanged with the AI for the last question, in order."""
    last_question = max(i for i, message in enumerate(messages) if message["role"] == "user")
    exchanges: list[dict[str, Any]] = []
    for message in messages[last_question:]:
        for call in message.get("tool_calls") or []:
            author, function = "program" if is_look_up(call["id"]) else "ai", call["function"]
            exchanges.append({"from": author, "tool": function["name"], "arguments": function["arguments"]})
        if message["role"] == "tool":
            exchanges.append({"from": "program", "result": json.loads(message["content"])})
    return {"question": messages[last_question]["content"], "exchanges": exchanges}


def product_id(sent: Any) -> str:
    """The id that the page gives, or "": a mistake in the page must not cost the customer his answer."""
    sent = sent.strip() if isinstance(sent, str) else ""
    return sent if len(sent) <= MAX_ID else ""


class Question(BaseModel):
    question: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
    conversation: str | None = None
    product: Annotated[str, BeforeValidator(product_id)] = ""


class Attempt(BaseModel):
    question: str
    words: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=MAX_LENGTH)]


Form = TypeVar("Form", bound=BaseModel)


async def read(request: Request, form: type[Form]) -> Form:
    """Read piece by piece, so that a request too long or too slow is dropped before it takes memory or a thread."""
    body = b""
    try:
        async with asyncio.timeout(MAX_WAIT):
            async for piece in request.stream():
                body += piece
                if len(body) > MAX_BODY:
                    raise HTTPException(413, headers=CLOSE)
        return form.model_validate_json(body)
    except TimeoutError:
        raise HTTPException(408, headers=CLOSE) from None
    except (ClientDisconnect, ValidationError):
        raise HTTPException(400) from None


async def read_question(request: Request) -> Question:
    return await read(request, Question)


async def read_attempt(request: Request) -> Attempt:
    return await read(request, Attempt)


def to_response(answer: dict[str, Any]) -> Response:
    """json.dumps writes ASCII only: a model can cut an emoji in two, and half an emoji does not exist in UTF-8."""
    return Response(json.dumps(answer), media_type="application/json")


def web_app(app: App) -> FastAPI:
    """The addresses. /ask waits for the AI, so it is a plain function, run in a thread. The others answer at once."""
    site, trial = app.shop.settings.get("site", "").rstrip("/").lower(), app.trial
    chat_js = (HERE / "web" / "chat.js").read_text(encoding="utf-8")
    web = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    if site:  # the only other site whose pages may use this server
        web.add_middleware(CORSMiddleware, allow_origins=[site], allow_methods=["POST"])

    async def refuse_other_sites(request: Request) -> None:
        """Without this, the page of any site could spend the budget of the shop."""
        origin, host = request.headers.get("origin", "").lower(), request.headers.get("host", "").lower()
        if origin and origin != site and not origin.endswith("//" + host):
            log.warning("Refused a request from %r: `site` is %s in the settings file", origin, site or "not set")
            raise HTTPException(403, headers=CLOSE)

    @web.post("/ask", dependencies=[Depends(refuse_other_sites)])
    def ask(asked: Annotated[Question, Depends(read_question)]) -> Response:
        return to_response(app.ask(asked.question, asked.conversation, asked.product))

    @web.get("/settings", dependencies=[Depends(refuse_other_sites)])  # else a wrong `site` hides the box in silence
    async def settings() -> dict[str, Any]:
        return {
            "shop": app.shop.name,
            "language": app.shop.language,
            "labels": app.shop.labels,
            "delivers_to": app.shop.delivers_to,  # in the heading of an answer in another language, it keeps its own
            "contact": app.shop.contact,  # the box shows it when this program does not answer any more
            "suggestions": app.suggestions,
            "free_text": app.shop.model is not None,
            **({"trial": {"examples": trial.examples, "max_length": MAX_LENGTH}} if trial else {}),
        }

    if trial:

        @web.post("/try", dependencies=[Depends(refuse_other_sites)])
        def try_words(attempt: Annotated[Attempt, Depends(read_attempt)]) -> Response:
            if attempt.question not in trial.examples:  # nothing is recorded for it
                raise HTTPException(400)
            return to_response(app.try_words(trial, attempt.question, attempt.words))

    chat_js_headers = {"ETag": f'"{hashlib.sha256(chat_js.encode()).hexdigest()[:32]}"', "Cache-Control": "no-cache"}
    # Not FileResponse nor StaticFiles: they wait for a free thread. The library only decides on the 304.
    freshness = StaticFiles(directory=HERE / "web")

    @web.get("/chat.js")
    async def chat_box(request: Request) -> Response:
        """no-cache: the page asks each time, and a 304 saves the download while the file is the same."""
        if freshness.is_not_modified(Headers(chat_js_headers), request.headers):
            return Response(status_code=304, headers=chat_js_headers)
        return Response(chat_js, media_type="text/javascript", headers=chat_js_headers)

    if app.demo:
        for folder in ("icons", "fonts"):
            web.mount(f"/{folder}", StaticFiles(directory=HERE / "demo" / folder))

        @web.get("/")
        async def demo_page() -> FileResponse:
            return FileResponse(HERE / "web" / "demo.html")

    return web


def forget_each_minute(app: App) -> None:
    while True:
        time.sleep(60)
        app.forget_old()


def serve(app: App, listener: socket.socket) -> None:
    """Answer until Ctrl+C or SIGTERM. The answers in progress are finished first."""
    config = uvicorn.Config(web_app(app), log_config=None, log_level="warning", access_log=False, lifespan="off")
    # A second Ctrl+C cuts the answers in progress: this is wanted, no need for a long traceback.
    logging.getLogger("uvicorn.error").addFilter(lambda record: "CancelledError" not in str(record.exc_info))
    # A daemon thread: stopping the program does not wait for it.
    threading.Thread(target=forget_each_minute, args=(app,), daemon=True).start()
    uvicorn.Server(config).run(sockets=[listener])

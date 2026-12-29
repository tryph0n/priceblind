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
import urllib.error
from collections.abc import Callable, Sequence
from datetime import date
from pathlib import Path
from typing import Annotated, Any

import uvicorn
from fastapi import Depends, FastAPI, HTTPException, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, BeforeValidator, StringConstraints, ValidationError
from starlette.datastructures import Headers
from starlette.requests import ClientDisconnect

from priceblind.assistant import LOOK_UP, PAGE, Conversation
from priceblind.shop import Shop

HERE = Path(__file__).parent
MAX_CONVERSATIONS = 500
MAX_QUESTIONS = 30  # per conversation
MAX_MEMORY = 100_000  # characters per conversation: all of it is sent, and paid, again at each question
MAX_LENGTH = 500  # characters per question
MAX_ID = 100  # characters in the id of a product. Google takes 50 at most, but nothing checks it in a file
MAX_BODY = 10_000  # bytes per request
MAX_WAIT = 30  # seconds to send a request
CLOSE = {"Connection": "close"}  # after a refusal: the rest of the request is not read

log = logging.getLogger(__name__)


class App:
    """The state shared by all visitors."""

    def __init__(
        self,
        shop: Shop,
        new_conversation: Callable[[], Conversation] | None = None,
        suggestions: Sequence[str] = (),
        demo: bool = False,
    ) -> None:
        self.shop, self.demo, self.suggestions = shop, demo, suggestions
        self.new_conversation = new_conversation or (lambda: Conversation(shop))
        self.conversations: dict[str, tuple[Conversation, threading.Lock]] = {}
        self.today, self.questions_today = date.today(), 0
        self.lock = threading.Lock()  # for the conversations and the count of the day

    def ask(self, question: str, conversation_id: str | None = None, product: str = "") -> dict[str, Any]:
        sorry = {
            "text": self.shop.labels["error"],
            "products": [],
            "total": "",
            "delivery": [],
            "info": [],
            "contact": self.shop.contact,
        }
        with self.lock:
            if not self.may_ask():
                return sorry
            if conversation_id is None or conversation_id not in self.conversations:
                conversation_id = self.start_conversation()
            conversation, busy = self.conversations[conversation_id]
            # One question at a time in a conversation. Waiting here would keep a thread from the other visitors.
            if not busy.acquire(blocking=False):
                self.questions_today -= 1  # nothing is sent to the model
                return {**sorry, "text": self.shop.labels["busy"], "contact": "", "conversation": conversation_id}
        try:
            if is_full(conversation):
                return sorry
            answer = conversation.ask(question[:MAX_LENGTH], product)
            if self.demo:
                answer["back_room"] = {
                    **back_room(conversation.messages),
                    "checked": conversation.checked,
                    "safety_check": [message["content"] for message in conversation.safety_check],
                    "is_recorded": self.shop.model is None,  # the page then says that no model did the check
                }
            return {**answer, "conversation": conversation_id}
        except Exception as error:  # the model is unreachable or answered nonsense: the visitor must get a reply
            # A traceback ends with the words of the provider, which can hold the key: llm.py logged its codes.
            from_provider = isinstance(error, (urllib.error.HTTPError, http.client.HTTPException))
            log.error("No answer from the model: %s", type(error).__name__, exc_info=not from_provider)
            return {**sorry, "conversation": conversation_id}
        finally:
            busy.release()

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
        self.conversations[conversation_id] = (self.new_conversation(), threading.Lock())
        if len(self.conversations) > MAX_CONVERSATIONS:
            del self.conversations[next(iter(self.conversations))]  # the oldest one
        return conversation_id


def is_full(conversation: Conversation) -> bool:
    asked = sum(message["role"] == "user" for message in conversation.messages)
    return asked >= MAX_QUESTIONS or sum(len(message["content"]) for message in conversation.messages) > MAX_MEMORY


def back_room(messages: list[dict[str, Any]]) -> dict[str, Any]:
    """What was exchanged with the AI for the last question, in order."""
    last_question = max(i for i, message in enumerate(messages) if message["role"] == "user")
    exchanges: list[dict[str, Any]] = []
    for message in messages[last_question:]:
        for call in message.get("tool_calls") or []:
            author, function = "program" if call["id"] in (LOOK_UP, PAGE) else "ai", call["function"]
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


async def read_question(request: Request) -> Question:
    """Read piece by piece, so that a request too long or too slow is dropped before it takes memory or a thread."""
    body = b""
    try:
        async with asyncio.timeout(MAX_WAIT):
            async for piece in request.stream():
                body += piece
                if len(body) > MAX_BODY:
                    raise HTTPException(413, headers=CLOSE)
        return Question.model_validate_json(body)
    except TimeoutError:
        raise HTTPException(408, headers=CLOSE) from None
    except (ClientDisconnect, ValidationError):
        raise HTTPException(400) from None


def web_app(app: App) -> FastAPI:
    """The addresses. /ask waits for the AI, so it is a plain function, run in a thread. The others answer at once."""
    site = app.shop.settings.get("site", "").rstrip("/").lower()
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
        answer = app.ask(asked.question, asked.conversation, asked.product)
        # json.dumps writes ASCII only: a model can cut an emoji in two, and half an emoji does not exist in UTF-8.
        return Response(json.dumps(answer), media_type="application/json")

    @web.get("/settings", dependencies=[Depends(refuse_other_sites)])  # else a wrong `site` hides the box in silence
    async def settings() -> dict[str, Any]:
        return {
            "shop": app.shop.name,
            "language": app.shop.settings.get("language", "en"),
            "labels": app.shop.labels,
            "contact": app.shop.contact,  # the box shows it when this program does not answer any more
            "suggestions": app.suggestions,
            "free_text": app.shop.model is not None,
        }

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


def serve(app: App, listener: socket.socket) -> None:
    """Answer until Ctrl+C or SIGTERM. The answers in progress are finished first."""
    config = uvicorn.Config(web_app(app), log_config=None, log_level="warning", access_log=False, lifespan="off")
    # A second Ctrl+C cuts the answers in progress: this is wanted, no need for a long traceback.
    logging.getLogger("uvicorn.error").addFilter(lambda record: "CancelledError" not in str(record.exc_info))
    uvicorn.Server(config).run(sockets=[listener])

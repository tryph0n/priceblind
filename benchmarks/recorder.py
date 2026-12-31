"""Asks a question through the whole program, and keeps what cannot be found again later.

It keeps facts, not figures: a count or a cost that these facts give is made by the module that reads the log. It never
keeps the thinking of a model, because a log can be published.
"""

import copy
import http.client
import json
import re
import time
import urllib.error
from datetime import UTC, datetime

from benchmarks import models
from benchmarks.stop import Stop
from priceblind import advice, llm
from priceblind.assistant import Conversation
from priceblind.catalog import is_web_link
from priceblind.safety import to_lines

# Not the fault of the model, and the next question would meet it too.
TO_PUT_RIGHT = {
    401: "the key is refused, check {key}",
    402: "the account has no credit left",
    404: "this address or this name of model does not exist, check the block in {file}",
    429: "the provider is too busy, or the account has no credit left",
}
# How Anthropic says that the account can pay no more, whatever the status: the first two come with 400, as a wrong
# request does. Read on 2026-12-31 in https://platform.claude.com/docs/en/api/rate-limits (Setting your own spend limit)
# and https://platform.claude.com/docs/en/about-claude/api-credits-for-subscribers (When credits run out).
OUT_OF_CREDIT = (
    "You have reached your specified API usage limits",
    "You have reached your specified workspace API usage limits",
    "Your credit balance is too low to access the Anthropic API",
)
EMPTY = "empty reply"  # a result of the model. Any other error: no answer came
AFTER_THE_STATUS = (json.JSONDecodeError, UnicodeDecodeError, http.client.IncompleteRead)  # a web page, a cut reply


def is_unanswered(answer):
    """Did a failure, of the provider or of the program, leave no answer, or one that lost its words because its safety
    check failed? An empty answer is a result of the model.
    """
    return answer["error"] not in (None, EMPTY) or is_unchecked(answer)


def is_unchecked(answer):
    """Did its safety check fail? The customer then reads no word of the AI, whatever it wrote."""
    return any(
        one["removed"] == advice.NOT_CHECKED
        for message in answer.get("messages", [])
        for one in message.get("sentences", [])
    )


class Budget:
    """The dollars that a command can spend. The longest answer is set aside before each call, not after."""

    def __init__(self, limit):
        self.limit, self.spent = limit, 0.0

    def set_aside(self, worst):
        if self.spent + worst > self.limit:
            raise Stop(
                f"${self.spent:.4f} of ${self.limit:g} may be spent, and the next call could cost ${worst:.4f}."
                " Raise --limit"
            )
        self.spent += worst

    def give_back(self, rest):
        self.spent -= rest


class Watched(Conversation):
    """The program forgets a question once it is answered. This is where it hands over what it knew."""

    turn = None

    def write_log(self, answer, turn, seconds):
        self.turn = turn


class Caller:
    """Calls one model inside a budget, and keeps each try.

    replied: this model has already given an answer, so its key, its name and its options are right.
    """

    file = "models.toml"  # where the block of this model is, for the person who must correct it

    def __init__(self, model, budget, replied=False):
        self.model, self.budget, self.replied = model, budget, replied
        self.prices, self.tries = models.prices(model), []

    def ask_provider(self, model, messages, tools):
        try:
            answer = llm.ask(model, messages, tools, self.one_try)
        except Stop:
            raise
        except Exception as error:
            if problem := self.to_put_right(error):
                raise Stop(f"{models.host(model)}: {problem}") from None
            raise
        if not models.count_tokens(self.tries[-1]["reply"]):
            raise Stop(f"{models.host(model)} gives no number of tokens, so the cost cannot be known")
        self.replied = True
        return answer

    def most_it_costs(self, model, messages, tools):
        """The most that one request can cost, in dollars: what is set aside before it is sent."""
        # A token is at least one byte. The options count too: they can hold the form of the answer.
        sent = len(json.dumps([messages, tools, model["options"]], ensure_ascii=False).encode())
        return models.dollars(self.prices, sent, llm.longest_answer(model))

    def one_try(self, model, messages, tools):
        worst = self.most_it_costs(model, messages, tools)
        self.budget.set_aside(worst)
        this = {"started_at": now(), "seconds": 0, "status": None, "error": None, "sent": len(messages), "reply": None}
        this["is_safety_check"] = advice.is_check(messages)
        self.tries.append(this)
        started = time.monotonic()
        try:
            reply = llm.send(model, messages, tools)
        except urllib.error.HTTPError as error:
            body = llm.read_body(error)
            this |= {"status": error.code, "error": f"HTTP {error.code}, {llm.error_codes(body)}"}
            if error.code < 500:  # nobody bills a refusal. Behind a gateway that gave up, a model can have answered
                self.budget.give_back(worst)
            raise
        except Exception as error:  # the provider may bill an answer that came too late: nothing is given back
            this |= {"status": 200 if isinstance(error, AFTER_THE_STATUS) else None, "error": describe(error)}
            raise
        finally:
            this["seconds"] = round(time.monotonic() - started, 3)
        this["status"], tokens = 200, models.count_tokens(reply)
        if tokens:
            self.budget.give_back(worst - models.dollars(self.prices, tokens["input_tokens"], tokens["output_tokens"]))
        if isinstance(reply, dict) and reply.get("choices"):
            this["reply"] = copy.deepcopy(reply)  # the program still needs, in its own, what this copy forgets
            llm.forget_as_given([choice["message"] for choice in this["reply"]["choices"]])
        else:  # its words are not kept: they can hold a part of the key
            this["error"] = f"no answer in the reply, {llm.error_codes(json.dumps(reply))}"
            this["reply"] = {"model": reply.get("model"), "usage": reply["usage"]} if tokens else None
        return reply

    def to_put_right(self, error):
        """In plain words, a problem that the person can solve. None: the customer got no answer, and this counts."""
        said = self.tries[-1]["error"]
        if isinstance(error, urllib.error.HTTPError) and error.code in TO_PUT_RIGHT:
            key = self.model.get("key_env") or f"key_env in {self.file}"
            words = TO_PUT_RIGHT[error.code].format(key=key, file=self.file)
            return f"{words} ({said})"
        if isinstance(error, urllib.error.HTTPError) and any(one in llm.read_body(error) for one in OUT_OF_CREDIT):
            return f"the credit of the account, or the spending limit that you set there, is used up ({said})"
        if isinstance(error, urllib.error.URLError) and not isinstance(error, urllib.error.HTTPError):
            return f"no connection ({said})"
        refused = isinstance(error, urllib.error.HTTPError) and error.code < 500
        no_choices = isinstance(error, ValueError) and self.tries[-1]["status"] == 200
        # One provider refuses a key with the status 400, another says with the status 200 that no credit is left.
        if (refused or no_choices) and not self.replied:
            return f"the first question is refused, check the key, the credit, the name and the options ({said})"
        return None


class Recorder(Caller):
    """One model in one shop. Each question, or list of messages, starts a new conversation.

    replied: see `Caller`, for an answer in this run.
    conversation: the program, or another one to compare with it (ways.py).
    """

    def __init__(self, shop, budget, replied=False, conversation=Watched):
        super().__init__(shop.model, budget, replied)
        self.shop, self.conversation, self.messages, self.stopped = shop, conversation, [], None

    def ask(self, *messages):
        """The record of one question, or of a conversation of several messages.

        A failed answer is a result too: only a Stop leaves the question unanswered. But the next messages of its
        conversation are not asked, because a customer writes them after reading an answer.
        """
        self.tries, self.stopped, turns = [], None, []
        conversation = self.conversation(self.shop, self.ask_model)
        for message in messages:
            turns.append(self.ask_one(conversation, message))
            if not turns[-1]["answer"]:
                break
        return turns[0] if len(messages) == 1 else join(messages, turns)

    def ask_one(self, conversation, message):
        self.messages, before = [], len(self.tries)
        answer, error, started = None, None, time.monotonic()
        try:
            answer = conversation.ask(message)
            if self.stopped:  # during the safety check: the program goes on without it, a test must not
                raise self.stopped
        except Stop as stop:
            raise Stop(f"{stop}{self.say_paid()}") from None
        except Exception as problem:  # as in server.py: whatever happened, the customer reads "not available"
            calls = self.tries[before:]
            error = (calls and calls[-1]["error"]) or describe(problem)
        seconds = time.monotonic() - started
        if answer:
            answer["checked"] = conversation.checked  # each sentence of the model, those removed too
            error = None if conversation.checked else EMPTY
        return {
            "screen": "" if error else screen(answer),
            "error": error,
            "wait_seconds": round(seconds, 3),
            "answer": answer,
            "why": reasons(answer, conversation.turn) if answer else {},
            "messages": self.messages,
            "calls": self.tries[before:],
        }

    def say_paid(self):
        """The question that a stop cuts is asked again, so no answer will hold what its first calls cost.

        The same for a conversation: its earlier messages are asked again too.
        """
        counts = [tokens for one in self.tries if (tokens := models.count_tokens(one["reply"]))]
        cost = sum(models.dollars_billed(self.prices, tokens) for tokens in counts)
        return f". Paid for the question that was cut, and in no answer: ${cost:.4f}" if counts else ""

    def ask_model(self, model, messages, tools):
        """What the program calls in place of `llm.ask`, around it."""
        if not advice.is_check(messages):  # it is no part of the conversation, and its call is in the tries
            self.messages = copy.deepcopy(messages)
            llm.forget_as_given(self.messages)
        try:
            return self.ask_provider(model, messages, tools)
        except Stop as stop:
            self.stopped = stop
            raise


def join(messages, turns):
    """The record of a conversation: one screen to grade, and the record of each message that was asked, in `turns`.

    The wait is the longest one: the customer waits for each answer, not for their sum.
    """
    errors = [turn["error"] for turn in turns if turn["error"]]
    parts = [
        f"[customer] {message}\n{turn['screen'] or '[no answer]'}"
        for message, turn in zip(messages, turns, strict=False)  # after a failure, the next ones were not asked
    ]
    return {
        "screen": "\n\n".join(parts) if any(turn["screen"] for turn in turns) else "",
        "error": errors[-1] if errors else None,  # a failure is the last one: it says more than an empty reply
        "wait_seconds": max(turn["wait_seconds"] for turn in turns),
        "turns": turns,
    }


def now():
    return datetime.now(UTC).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def describe(error):
    """'TimeoutError'. Never the text of an error: it can hold the words of the provider."""
    reason = getattr(error, "reason", None)
    return type(reason if isinstance(reason, Exception) else error).__name__


def reasons(answer, turn):
    """Why each card is on the screen. "first found": the model chose nothing, so a right card there is luck."""
    lists = {"cited": turn.cited, "ranked": turn.order, "total": [product.id for product in turn.totalled]}
    return {
        card["id"]: ", ".join(why for why, ids in lists.items() if card["id"] in ids) or "first found"
        for card in answer["products"]
    }


def screen(answer):
    """What the customer reads, as a text. The spaces inside a price become plain ones, which a person can type."""
    lines = [answer["text"]]
    for p in answer["products"]:
        stock = ". ".join(filter(None, (p["availability"], p["versions_in_stock"], p["compared_with"])))
        link = [p["link"]] if is_web_link(p["link"]) else []  # the title is this link in the box
        lines += [f"  [card] {' | '.join([p['title'], p['price'], stock, p['note'], *link])}"]
        lines += [f"  [safety] {line}" for line in to_lines(p["safety_texts"])]
    lines += [f"  [total] {answer['total']}"] if answer["total"] else []
    lines += [f"  [delivery] {answer['headings']['delivery']}"] if answer["delivery"] else []
    lines += [f"  [delivery] {d['carrier']} | {d['cost']} | {d['days']}" for d in answer["delivery"]]
    lines += [f"  [shop] {line}" for line in [*answer["info"], answer["contact"]] if line]
    return with_plain_spaces("\n".join(lines))


def with_plain_spaces(text):
    return re.sub("[\u00a0\u202f]", " ", text)

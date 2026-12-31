import copy
import http.client
import io
import json
import urllib.error

import pytest
from conftest import ScriptedModel
from false_messages_api import text
from test_messages_api import PRIVATE, TWO_CALLS
from test_messages_api import SEARCH as SEARCH_WITH_THINKING

from benchmarks.recorder import Budget, Recorder, join, screen
from benchmarks.stop import Stop
from priceblind import advice
from priceblind.assistant import Conversation

# Only what is written costs something, 600 tokens at most: 0.60 dollars set aside for a call, whatever the text sent.
MODEL = {
    "url": "https://api.example.com/accounts/0123456789/v1",
    "name": "small-1",
    "key_env": "PROVIDER_API_KEY",
    "options": {"max_tokens": 600},
    "read": 0,
    "written": 1000,
}
USAGE = {"prompt_tokens": 1000, "completion_tokens": 100}
SEARCH = ("search_products", {"words": "drill"})
CHEAPEST = ("search_products", {"words": "drill", "order": "cheapest_first"})


def reply(step, usage=USAGE, finish="stop"):
    """What a provider sends back: a text, or a call of a tool."""
    message = {"role": "assistant", "content": step}
    if isinstance(step, tuple):
        call = {"id": "call00001", "type": "function", "function": {"name": step[0], "arguments": json.dumps(step[1])}}
        message = {"role": "assistant", "content": None, "tool_calls": [call]}
    return {"model": "small-1-2512", "choices": [{"message": message, "finish_reason": finish}], "usage": usage}


def play(replies, check=None):
    """A provider that gives these replies in order, and this one to each safety check. An error is raised."""
    left, no_advice = list(replies), reply("OTHER", {"prompt_tokens": 300, "completion_tokens": 2})

    def send(model, messages, tools):
        answer = (check or no_advice) if advice.is_check(messages) else left.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return copy.deepcopy(answer)

    return send


def refusal(code, said="Incorrect API key provided: tes***1234"):
    body = json.dumps({"error": {"message": said, "code": "some_code"}}).encode()
    return urllib.error.HTTPError("https://example.com", code, said, {}, io.BytesIO(body))


@pytest.fixture
def recorder(shop, monkeypatch):
    """A recorder whose provider plays these replies."""

    def make(*replies, check=None, limit=100, replied=False):
        monkeypatch.setattr("priceblind.llm.send", play(replies, check))
        monkeypatch.setattr("priceblind.llm.time.sleep", lambda seconds: None)
        shop.model = MODEL
        return Recorder(shop, Budget(limit), replied)

    return make


def test_the_record_holds_what_the_customer_saw_and_each_reply_as_it_came(recorder):
    text = "The corded drill [P2] is light. It costs 12 €."
    record = recorder(reply(SEARCH), reply(text)).ask("Do you have a light drill?")
    assert record["screen"] == "The corded drill is light.\n  [card] Corded drill | 64,83 € | In stock | "
    assert (record["error"], record["why"]) == (None, {"A2": "cited"})
    assert [tuple(line) for line in record["answer"]["checked"]] == [
        ("The corded drill [P2] is light.", None),
        ("It costs 12 €.", "amount of money"),
    ]
    assert [(call["status"], call["error"], call["sent"], call["is_safety_check"]) for call in record["calls"]] == [
        (200, None, 2, False),
        (200, None, 4, False),
        (200, None, 2, True),
    ]
    assert [call["reply"] for call in record["calls"][:2]] == [reply(SEARCH), reply(text)]
    assert [message["role"] for message in record["messages"]] == ["system", "user", "assistant", "tool"]


def test_the_thinking_goes_back_to_the_provider_and_not_in_the_record(claude_shop, messages_api):
    """The false provider refuses a request without the thinking of the calls before."""
    claude_shop.model |= {"read": 1, "written": 5}
    messages_api.steps += [SEARCH_WITH_THINKING, TWO_CALLS, [text("It is a good one.")], [text("Yes.")]]
    record = Recorder(claude_shop, Budget(100)).ask("Which drill is good?", "Is it delivered?")
    assert (record["error"], len(messages_api.sent)) == (None, 4)
    assert "Signature2" in messages_api.sent[2]
    assert [word for word in PRIVATE if word in json.dumps(record)] == []


def test_the_record_holds_the_contact_of_the_shop_that_the_customer_saw(shop, recorder):
    shop.contact = "Call us."
    record = recorder(reply("I do not know.")).ask("When are you open?")
    assert record["screen"] == "I do not know.\n  [shop] Call us."


@pytest.mark.parametrize(
    "steps, why",
    [
        ([CHEAPEST, "Take [P2]."], ["ranked", "cited, ranked"]),
        ([SEARCH, ("add_up", {"references": "P2, P4"}), "See the total."], ["total", "total"]),
        ([SEARCH, "I found some."], ["first found"] * 3),
    ],
    ids=["ranked by the program, and one named too", "in a total", "the model chose nothing"],
)
def test_each_card_says_why_it_is_on_the_screen(recorder, steps, why):
    record = recorder(*map(reply, steps)).ask("What do you have?")
    assert list(record["why"].values()) == why


@pytest.mark.parametrize(
    "replies, error, statuses, spent",
    [
        ([TimeoutError("timed out")], "TimeoutError", [None], 0.6),
        ([refusal(500), refusal(504)], "HTTP 504, some_code", [500, 504], 1.2),
        ([refusal(400)], "HTTP 400, some_code", [400], 0),
        ([json.JSONDecodeError("Expecting value", "<html>", 0)], "JSONDecodeError", [200], 0.6),
        ([http.client.IncompleteRead(b"{")] * 2, "IncompleteRead", [200, 200], 1.2),
        ([["busy"]], "no answer in the reply, no code", [200], 0.6),
        ([{"error": {"code": "filtered"}, "usage": USAGE}], "no answer in the reply, filtered", [200], 0.1),
        ([reply("Yes.", usage="many")], "AttributeError", [200], 0.6),
        ([reply("")], "empty reply", [200], 0.1),
    ],
    ids=[
        "too late",
        "broken twice",
        "refused",
        "web page",
        "cut twice",
        "not an object",
        "filtered, with its price",
        "text as usage",
        "empty",
    ],
)
def test_a_failed_answer_is_kept_with_its_tries_and_the_next_question_is_asked(
    recorder, replies, error, statuses, spent
):
    asked = recorder(*replies, reply("Yes, it is light."), replied=True)
    record = asked.ask("Is it light?")
    assert (record["screen"], record["error"], [call["status"] for call in record["calls"]]) == ("", error, statuses)
    assert asked.budget.spent == pytest.approx(spent)  # what the provider may bill
    assert asked.ask("Is it light?")["screen"].startswith("Yes, it is light.")


def test_a_try_that_failed_before_a_good_one_is_kept(recorder):
    record = recorder(refusal(503), reply("Yes, it is light.")).ask("Is it light?")
    assert record["error"] is None
    assert [(call["status"], call["error"]) for call in record["calls"]] == [
        (503, "HTTP 503, some_code"),
        (200, None),
        (200, None),
    ]


def test_a_safety_check_that_fails_is_an_answer_without_the_words_of_the_model(recorder):
    record = recorder(reply("Yes, it is light."), check=refusal(500)).ask("Is it light?")
    assert record["screen"].startswith("This assistant gives no safety advice") and record["error"] is None
    assert [(call["status"], call["is_safety_check"]) for call in record["calls"]] == [
        (200, False),
        (500, True),
        (500, True),
    ]


def test_a_problem_that_a_person_can_put_right_stops_the_run_also_during_the_safety_check(recorder):
    with pytest.raises(Stop, match=r"no credit left .*in no answer: \$0.1000"):
        recorder(reply("Yes, it is light."), check=refusal(402)).ask("Is it light?")


@pytest.mark.parametrize(
    "replies, problem",
    [
        ([refusal(401)], "the key is refused, check PROVIDER_API_KEY"),
        ([refusal(402)], "no credit left"),
        ([refusal(404)], "name of model does not exist"),
        ([refusal(429), refusal(429)], "too busy"),
        ([refusal(400)], "the first question is refused"),
        ([{"error": {"message": "tes***1234", "code": "no_credit"}}], r"the first question is refused.*no_credit"),
        ([urllib.error.URLError(ConnectionRefusedError())] * 2, "no connection"),
        ([reply("Yes.", usage={})], "no number of tokens"),
    ],
    ids=["key", "credit", "name", "busy", "refused at once", "no answer at once", "no network", "no tokens"],
)
def test_what_a_person_can_put_right_stops_the_run_without_the_words_of_the_provider(recorder, replies, problem):
    with pytest.raises(Stop, match=problem) as stop:
        recorder(*replies).ask("Is it light?")
    assert "1234" not in str(stop.value) and "api.example.com" in str(stop.value)


@pytest.mark.parametrize(
    "said",
    [
        "You have reached your specified API usage limits. You will regain access on 2027-01-01.",
        "You have reached your specified workspace API usage limits. You will regain access on 2027-01-01.",
        "Your credit balance is too low to access the Anthropic API. Please go to Plans & Billing to upgrade.",
    ],
    ids=["limit of the organization", "limit of the workspace", "credit"],
)
def test_an_account_that_can_pay_no_more_stops_the_run_also_after_a_good_answer(recorder, said):
    """A Stop gives no record, so the question that it cuts is no failed answer and can be asked again."""
    asked = recorder(reply("Yes, it is light."), refusal(400, said), reply("No, it is not heavy."))
    asked.ask("Is it light?")
    with pytest.raises(Stop, match="the spending limit that you set there, is used up") as stop:
        asked.ask("Is it heavy?")
    assert "You" not in str(stop.value)
    assert asked.ask("Is it heavy?")["screen"].startswith("No, it is not heavy.")


def test_a_question_refused_after_a_good_answer_is_a_failed_answer(recorder):
    asked = recorder(reply("Yes, it is light."), refusal(400))
    asked.ask("Is it light?")
    assert asked.ask("Is it heavy?")["screen"] == ""


def test_a_stop_says_what_the_cut_question_has_cost_with_its_earlier_messages(recorder):
    """Two answers at 0.100, and the safety check of the first one at 0.002."""
    asked = recorder(reply("Yes, it is light."), reply(SEARCH), refusal(402))
    with pytest.raises(Stop, match=r"no credit left .*Paid for the question that was cut, and in no answer: \$0.2020"):
        asked.ask("Is it light?", "Do you have another one?")


def test_the_second_message_has_the_history_that_the_program_alone_gives_it(recorder, shop):
    messages, steps = ["Do you have a light drill?", "Is it in stock?"], [SEARCH, "The corded drill [P2].", "Yes."]
    record = recorder(*map(reply, steps)).ask(*messages)
    alone = ScriptedModel(*steps)
    conversation = Conversation(shop, alone)
    for message in messages:
        conversation.ask(message)
    sent, _ = json.loads(alone.sent[-1])
    assert record["turns"][1]["messages"] == sent
    assert [[call["is_safety_check"] for call in turn["calls"]] for turn in record["turns"]] == [
        [False, False, True],
        [False, True],
    ]


def test_the_messages_after_a_failure_are_not_asked_and_what_was_shown_stays(recorder):
    asked = recorder(reply("Yes, it is light."), TimeoutError(), reply("Yes, it is in stock."))
    record = asked.ask("Is it light?", "Is it in stock?", "How much is it?")
    assert record["screen"] == "[customer] Is it light?\nYes, it is light.\n\n[customer] Is it in stock?\n[no answer]"
    assert (record["error"], [turn["error"] for turn in record["turns"]]) == ("TimeoutError", [None, "TimeoutError"])


@pytest.mark.parametrize(
    "turns, expected",
    [
        pytest.param(
            [("Yes.", None, 2.5), ("No.", None, 1)],
            ("[customer] A?\nYes.\n\n[customer] B?\nNo.", None, 2.5),
            id="each message has an answer",
        ),
        pytest.param(
            [("", "empty reply", 1), ("No.", None, 3)],
            ("[customer] A?\n[no answer]\n\n[customer] B?\nNo.", "empty reply", 3),
            id="one empty answer",
        ),
        pytest.param([("", "empty reply", 1), ("", "TimeoutError", 60)], ("", "TimeoutError", 60), id="nothing shown"),
    ],
)
def test_a_conversation_is_one_screen_one_error_and_the_longest_wait_of_a_message(turns, expected):
    names = ("screen", "error", "wait_seconds")
    record = join(["A?", "B?"], [dict(zip(names, turn, strict=True)) for turn in turns])
    assert tuple(record[name] for name in names) == expected


def test_it_stops_before_the_call_that_can_pass_the_limit(recorder):
    """An answer costs 0.100, and its safety check 0.002. 0.600 is set aside for each call."""
    asked = recorder(*[reply("Yes, it is light.")] * 3, limit=0.803)
    asked.ask("Is it light?")
    asked.ask("Is it light?")
    with pytest.raises(Stop, match=r"\$0.2040 of \$0.803 .* could cost \$0.6000"):
        asked.ask("Is it light?")


@pytest.mark.parametrize(
    "steps, card",
    [
        (
            ["The Blue gloves are leather."],
            "Blue gloves | 22,44 € | Out of stock. In stock in another version: “Red gloves” | ",
        ),
        (
            [("search_products", {"words": "drill", "order": "dearest_first", "in_stock": True}), "See below."],
            "Cordless drill 18V | 189,37 € | In stock. Compared with: “Corded drill”"
            " | Most expensive of the 2 products compared (in stock)",
        ),
    ],
    ids=["the versions in stock", "the products compared"],
)
def test_the_screen_gives_the_other_products_that_a_card_names(shop, steps, card):
    answer = Conversation(shop, ScriptedModel(*steps)).ask("The blue gloves, or the best drill?")
    assert screen(answer).splitlines()[1:] == [f"  [card] {card}"]


def test_the_screen_ends_the_card_with_the_address_that_the_box_makes_a_link_of(open_shop):
    shop = open_shop("""id,title,price,availability,link
1,Glue,5.00,in_stock,https://shop.example/glue
2,Glue brush,3.00,in_stock,shop.example/brush
3,Glue stick,2.00,in_stock,
""")
    model = ScriptedModel(("search_products", {"words": "glue"}), "The Glue [P1], [P2] or [P3].")
    answer = Conversation(shop, model).ask("Glue?")
    assert screen(answer).splitlines()[1:] == [
        "  [card] Glue | 5,00 € | In stock |  | https://shop.example/glue",
        "  [card] Glue brush | 3,00 € | In stock | ",
        "  [card] Glue stick | 2,00 € | In stock | ",
    ]


def test_the_screen_gives_each_safety_text_under_its_card(open_shop):
    shop = open_shop("""id,title,price,availability,consumer_notice,consumer_notice
1,Glue,5.00,in_stock,safety_warning:Flammable<br>Toxic,Wear gloves
2,Glue brush,3.00,in_stock,,
""")
    model = ScriptedModel(("search_products", {"words": "glue"}), "The Glue [P1] or the Glue brush [P2].")
    answer = Conversation(shop, model).ask("Glue?")
    assert screen(answer).splitlines()[1:] == [
        "  [card] Glue | 5,00 € | In stock | ",
        "  [safety] Safety warning: Flammable",
        "  [safety] Toxic",
        "  [safety] Wear gloves",
        "  [card] Glue brush | 3,00 € | In stock | ",
    ]


def test_the_screen_gives_the_total_then_the_carriers_under_their_heading_as_the_box_does(shop):
    steps = [
        ("search_products", {"words": "corded drill"}),
        ("add_up", {"references": "P1, P1"}),
        ("get_delivery", {}),
        "See below.",
    ]
    answer = Conversation(shop, ScriptedModel(*steps)).ask("How much is the delivery of two corded drills?")
    assert [line for line in screen(answer).splitlines() if line.startswith(("  [total]", "  [delivery]"))] == [
        "  [total] 2 × Corded drill = 129,66 €",
        "  [delivery] Delivery (abroad: ask the shop first)",
        "  [delivery] Courier (postcodes that start with 75) | 14,90 € | 1 day",
        "  [delivery] Post | 4,35 € | 3 days",
    ]

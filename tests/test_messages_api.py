"""The Messages API of Anthropic behind `llm.ask`, against a false provider that refuses what its documentation does."""

import json

import pytest
from false_messages_api import KEY, call, text, thinking

from benchmarks.models import count_tokens
from priceblind import advice, llm
from priceblind.assistant import Conversation
from priceblind.server import App

HIDDEN = {"type": "redacted_thinking", "data": "Hidden42"}
SEARCH = [
    thinking("Secret plan one.", "Signature1"),
    HIDDEN,
    text("Let me look."),
    call("toolu_1", "search_products", words="drill"),
]
TWO_CALLS = [
    thinking("Secret plan two.", "Signature2"),
    call("toolu_2", "get_product", reference="P1"),
    call("toolu_3", "get_delivery"),
]
PRIVATE = ["Secret plan", "Signature", "Hidden42"]
QUESTION = [{"role": "user", "content": "Hello"}]


def assistant_messages(request):
    return [message["content"] for message in json.loads(request)["messages"] if message["role"] == "assistant"]


def test_a_question_with_two_rounds_of_tools_sends_the_effort_each_time_and_the_blocks_as_they_came(
    claude_shop, messages_api
):
    """The program makes the first search itself, with no thinking: the customer names the product."""
    claude_shop.model["options"]["output_config"]["effort"] = "high"
    messages_api.steps += [SEARCH, TWO_CALLS, [thinking("Secret plan three.", "Signature3"), text("It is a good one.")]]
    answer = Conversation(claude_shop).ask("Is the cordless drill 18V good?")
    assert "It is a good one." in answer["text"]
    assert [json.loads(sent)["output_config"] for sent in messages_api.sent] == [{"effort": "high"}] * 3
    of_the_program, *of_the_model = assistant_messages(messages_api.sent[-1])
    assert [block["type"] for block in of_the_program] == ["tool_use"]
    assert of_the_model == [SEARCH, TWO_CALLS] and "is_error" not in messages_api.sent[-1]


def test_the_thinking_ends_with_its_question_and_reaches_neither_the_customer_nor_a_log(
    claude_shop, messages_api, tmp_path, caplog
):
    """The first answer loses a sentence, so its thinking no longer fits the conversation: the provider would refuse."""
    caplog.set_level("DEBUG")
    claude_shop.log = tmp_path / "log.jsonl"
    removed = "It costs 12 €."
    last = [thinking("Secret plan four.", "Signature4"), text(f"It has two batteries. {removed}")]
    messages_api.steps += [SEARCH, last, TWO_CALLS, [text("Yes.")]]
    conversation = Conversation(claude_shop)
    first = conversation.ask("Which drill is good?")
    second = conversation.ask("Is it delivered?")
    assert "It has two batteries." in first["text"] and len(messages_api.sent) == 4
    assert [word for word in [*PRIVATE, removed] if word in messages_api.sent[2]] == []
    seen = json.dumps([first, second, conversation.messages, conversation.checked]) + claude_shop.log.read_text()
    assert [word for word in PRIVATE if word in seen + caplog.text] == []


@pytest.mark.parametrize(
    "step, line",
    [
        ({"status": 401, "error": "authentication_error"}, "refused: 401, authentication_error"),
        (
            {"status": 429, "error": "rate_limit_error", "headers": {"Retry-After": "60"}},
            "refused: 429, rate_limit_error",
        ),
        (None, "did not finish its answer in time"),
    ],
    ids=["a wrong key", "a limit of the provider", "a silence"],
)
def test_a_provider_that_does_not_answer_gives_the_usual_error_text(claude_shop, messages_api, caplog, step, line):
    claude_shop.model["timeout"] = 0.5
    messages_api.steps.append(step)
    answer = App(claude_shop, lambda: Conversation(claude_shop)).ask("Hello")
    assert answer["text"] == claude_shop.labels["error"]
    assert line in caplog.text and KEY not in caplog.text and "Ann" not in caplog.text


@pytest.mark.parametrize(
    "step, line",
    [
        ([], "wrote no answer"),
        ({"content": [thinking("Secret plan.", "S")], "stop_reason": "max_tokens"}, "cut at max_tokens"),
        (
            {
                "content": [text("Mix the two")],
                "stop_reason": "refusal",
                "stop_details": {"type": "refusal", "category": "cyber", "explanation": "Ann asked."},
            },
            "stopped the answer: refusal cyber",
        ),
    ],
    ids=["nothing", "cut during the thinking", "a refusal in the middle of a sentence"],
)
def test_an_answer_without_words_gives_the_text_of_the_program(claude_shop, messages_api, caplog, step, line):
    messages_api.steps.append(step)
    answer = App(claude_shop, lambda: Conversation(claude_shop)).ask("Hello")
    assert answer["text"] == claude_shop.labels["nothing"]
    assert line in caplog.text and KEY not in caplog.text and "Ann" not in caplog.text


def test_a_safety_check_that_the_provider_refuses_removes_the_words(claude_shop, messages_api):
    messages_api.steps.append([text("It has two batteries.")])
    messages_api.check = {"content": [text("OTHER")], "stop_reason": "refusal", "stop_details": None}
    conversation = Conversation(claude_shop)
    assert "batteries" not in conversation.ask("Which drill is good?")["text"]
    assert conversation.checked == [("It has two batteries.", advice.POSSIBLE)]


@pytest.mark.parametrize(
    "reason, is_cut",
    [("end_turn", False), ("pause_turn", False), ("max_tokens", True), ("model_context_window_exceeded", True)],
)
def test_the_blocks_of_text_are_one_text_and_a_limit_says_that_it_is_cut(claude_shop, messages_api, reason, is_cut):
    messages_api.steps.append({"content": [text("One."), text("Two.")], "stop_reason": reason})
    message, _ = llm.ask(claude_shop.model, QUESTION, [])
    assert message == {"role": "assistant", "content": "One.\nTwo.", "is_cut": is_cut}


def test_a_call_that_the_limit_cut_is_not_run(claude_shop, messages_api):
    """The model reads an error, and its call goes back as it came."""
    cut = [call("toolu_1", "search_products", words="dri")]
    messages_api.steps += [{"content": cut, "stop_reason": "max_tokens"}, [text("Here.")]]
    Conversation(claude_shop).ask("Something to make holes?")
    *_, called, result = json.loads(messages_api.sent[-1])["messages"]
    assert called["content"] == cut
    assert result["content"][0]["is_error"] is True


@pytest.mark.parametrize(
    "usage, counted",
    [
        ({"cache_creation_input_tokens": 200, "cache_read_input_tokens": 3000}, (3300, 50, 3000, 200)),
        ({"cache_creation_input_tokens": None, "cache_read_input_tokens": None}, (100, 50, 0, 0)),
    ],
    ids=["with a cache", "without a cache"],
)
def test_the_tokens_of_a_cache_are_counted_as_the_provider_bills_them(claude_shop, messages_api, usage, counted):
    step = {"content": [text("Hi.")], "usage": {"input_tokens": 100, "output_tokens": 50, **usage}}
    messages_api.steps += [step, step]
    _, tokens = llm.ask(claude_shop.model, QUESTION, [])
    in_the_benchmark = count_tokens(llm.send(claude_shop.model, QUESTION, []))
    assert tokens == counted[:2]
    assert tuple(in_the_benchmark.values()) == counted

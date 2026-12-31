import pytest

from benchmarks import models
from benchmarks.stop import Stop

BLOCK = {
    "label": "Small (Provider)",
    "model_id": "maker/small",
    "provider": "Provider",
    "url": "https://api.example.com/accounts/0123456789/v1",
    "name": "small-1",
    "key_env": "PROVIDER_API_KEY",
    "options": {"max_tokens": 600},
    "read": 1.0,
    "written": 4.0,
}


@pytest.mark.parametrize(
    "change, problem",
    [
        ({"model_id": None}, "needs: model_id"),
        ({"cache_reads": 0.1}, "names that mean nothing here: cache_reads"),
        ({"read": "0.10"}, "read must be a number"),
        ({"api": "claude"}, "api must be one of openai, anthropic"),
        ({"timeout": 0}, "timeout must be a number of seconds without quotes, more than 0"),
        ({"options": {"max_tokens": 600, "messages": []}}, "options must be"),
        ({"options": {}}, "options must hold max_tokens"),
        ({"options": {"max_tokens": "600"}}, "a whole number above 0 without quotes"),
        ({"options": {"max_completion_tokens": -1}}, "a whole number above 0"),
        ({"api": "anthropic", "options": {"max_completion_tokens": 600}}, "options must hold max_tokens, a whole"),
        ({"url": "api.example.com/v1"}, "url must start with"),
        ({"url": "https://api.example.com/{account}/v1"}, "braces hold the name of a variable"),
        ({"url": "https://{ACCOUNT}.example.com/v1"}, "the name of a machine"),
        ({"key_env": "sk-abc123"}, "key_env must be the name of a variable"),
        ({"key_env": None}, "say what it is, for example serving ="),
    ],
    ids=[
        "missing",
        "unknown",
        "price as text",
        "a form of requests that nobody knows",
        "no time to answer",
        "an option that replaces the conversation",
        "no limit",
        "limit as text",
        "a limit that lowers the cost set aside",
        "a limit that this form of requests does not know",
        "no scheme",
        "not a variable",
        "variable in the name of the machine",
        "key in the file",
        "own machine not described",
    ],
)
def test_a_mistake_in_a_block_is_named_before_any_call_and_a_key_is_not_repeated(change, problem):
    block = {name: value for name, value in (BLOCK | change).items() if value is not None}
    with pytest.raises(Stop, match=problem) as refusal:
        models.check_block("small", block)
    assert "abc123" not in str(refusal.value)


def test_an_id_in_the_address_comes_from_the_environment_and_a_wrong_one_is_not_repeated(monkeypatch):
    block = BLOCK | {"url": "https://api.example.com/accounts/{EXAMPLE_ACCOUNT}/v1"}
    monkeypatch.setenv("PROVIDER_API_KEY", "test-key-1234")
    monkeypatch.setenv("EXAMPLE_ACCOUNT", " 0123456789abcdef\n")
    assert models.connect("small", block)["url"] == "https://api.example.com/accounts/0123456789abcdef/v1"
    monkeypatch.setenv("EXAMPLE_ACCOUNT", "0123456789abcdef/v1?")
    with pytest.raises(Stop, match="EXAMPLE_ACCOUNT must hold only letters, digits") as refusal:
        models.connect("small", block)
    assert "0123456789" not in str(refusal.value)


def reply(usage):
    return {"choices": [{"message": {"content": "Yes."}}], "usage": usage}


@pytest.mark.parametrize(
    "usage, counts",
    [
        ({"prompt_tokens": 1000, "completion_tokens": 50}, (1000, 50, None, None)),
        ({"prompt_tokens": 1000, "completion_tokens": 10, "total_tokens": 1050}, (1000, 50, None, None)),
        (
            {
                "prompt_tokens": 1000,
                "completion_tokens": 50,
                "prompt_tokens_details": {"cached_tokens": 600, "cache_write_tokens": 300},
            },
            (1000, 50, 600, 300),
        ),
        ({}, None),
        ("many", None),
        ({"prompt_tokens": 1000, "completion_tokens": 50, "prompt_tokens_details": {"cached_tokens": "600"}}, None),
    ],
    ids=["plain", "hidden words in the total only", "cache", "nothing", "text", "text in the cache"],
)
def test_the_tokens_of_a_reply(usage, counts):
    found = models.count_tokens(reply(usage))
    assert (tuple(found.values()) if found else None) == counts


def test_the_blocks_of_haiku_differ_by_their_written_effort_and_nothing_else():
    """Else a cut answer, a price or a time limit would look like the work of the effort."""
    blocks = [block for block in models.load()["models"].values() if block["model_id"] == "anthropic/claude-haiku-5-5"]
    labels = {block.pop("label") for block in blocks}
    efforts = [block["options"].pop("output_config") for block in blocks]
    assert efforts == [{"effort": "medium"}, {"effort": "high"}, {"effort": "xhigh"}] and len(labels) == 3
    assert blocks == [blocks[0]] * 3


def test_the_cost_with_and_without_the_cache():
    prices = models.prices(BLOCK | {"cache_read": 0.1, "cache_write": 1.25})
    # 600 kept at 0.1, 300 written to the cache at 1.25, 100 new at 1, 50 written at 4
    tokens = {"input_tokens": 1000, "output_tokens": 50, "cache_read_tokens": 600, "cache_write_tokens": 300}
    assert models.dollars_billed(prices, tokens) == pytest.approx(0.000735)
    # 1,000 read at the dearest price of a first reading, 50 written
    assert models.dollars(prices, 1000, 50) == pytest.approx(0.00145)


def test_without_a_price_for_the_cache_a_token_costs_what_a_new_one_does():
    tokens = {"input_tokens": 1000, "output_tokens": 50, "cache_read_tokens": 600, "cache_write_tokens": 300}
    assert models.dollars_billed(models.prices(BLOCK), tokens) == pytest.approx(0.0012)


@pytest.mark.parametrize("day", ['"June"', "1798243200"], ids=["a text", "a number"])
def test_the_day_of_the_prices_must_be_a_date(tmp_path, monkeypatch, day):
    monkeypatch.setattr(models, "SETTINGS", tmp_path / "models.toml")
    models.SETTINGS.write_text(f"prices_read = {day}\ndollars_for_a_euro = 1.25\n[models]\n", encoding="utf-8")
    with pytest.raises(Stop, match="prices_read must be a date without quotes"):
        models.load()


@pytest.mark.parametrize(
    ("options", "effort", "others"),
    [
        pytest.param(
            {"max_tokens": 9, "output_config": {"effort": "high"}},
            "high",
            {"max_tokens": 9},
            id="the form of Anthropic",
        ),
        pytest.param(
            {"output_config": {"effort": "low", "x": 1}},
            "low",
            {"output_config": {"x": 1}},
            id="beside another setting",
        ),
        pytest.param({"reasoning_effort": "none"}, "none", {}, id="the form of OpenAI, none is a value"),
        pytest.param({"max_tokens": 9}, None, {"max_tokens": 9}, id="not set"),
    ],
)
def test_the_effort_of_a_run_is_told_from_its_other_options_in_the_form_of_each_provider(options, effort, others):
    assert models.split_effort(options) == (effort, others)

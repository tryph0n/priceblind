"""The models of models.toml: what each block must hold, and what a reply costs."""

import datetime
import json
import os
import re
import tomllib
from pathlib import Path
from urllib.parse import urlsplit

from benchmarks.stop import Stop, read
from priceblind import llm
from priceblind.shop import KNOWN_SETTINGS, is_number

SETTINGS = Path(__file__).with_name("models.toml")
NEEDED = {"label", "model_id", "provider", "url", "name", "options", "read", "written"}
OPTIONAL = {"api", "key_env", "timeout", "cache_read", "cache_write", "terms", "serving", "pinned"}
# In a log, these names are read months later, without models.toml. In that file, a person writes the short ones.
PRICES = {
    "input_usd_per_mtok": "read",
    "output_usd_per_mtok": "written",
    "cache_read_usd_per_mtok": "cache_read",
    "cache_write_usd_per_mtok": "cache_write",
}
# How the program speaks to a provider when nothing says it: in a block, as in a shop.toml, and in a run or a table that
# is older than this setting.
DEFAULT_API = "openai"
VARIABLE = r"\{([A-Z][A-Z0-9_]*)\}"  # in a url, in place of what must not be in a public file
TOKENS = ("input_tokens", "output_tokens", "cache_read_tokens", "cache_write_tokens")


def load():
    """The content of models.toml. All the blocks are checked: a mistake must not wait for the first paid call."""
    settings = read(SETTINGS, lambda path: tomllib.loads(path.read_text(encoding="utf-8")))
    if missing := {"prices_read", "dollars_for_a_euro", "models"} - settings.keys():
        raise Stop(f"{SETTINGS} needs: {', '.join(sorted(missing))}")
    if type(settings["prices_read"]) is not datetime.date:
        raise Stop(f"{SETTINGS}: prices_read must be a date without quotes, such as 2026-12-26")
    settings = write_dates(settings)
    for name, block in settings["models"].items():
        check_block(name, block)
    return settings


def write_dates(settings):
    """The same settings with each date as text, as it is in a call, in a log and on the page."""
    return json.loads(json.dumps(settings, default=str))


def choose(settings, name):
    if name not in settings["models"]:
        raise Stop(f"{name} is not in models.toml, which has: {', '.join(settings['models'])}")
    return settings["models"][name]


def check_block(name, block, file=SETTINGS.name):
    """file: the name of the settings that hold this block, for the person who must correct it."""
    if missing := NEEDED - block.keys():
        raise Stop(f"{name}, in {file}, needs: {', '.join(sorted(missing))}")
    if unknown := block.keys() - NEEDED - OPTIONAL:
        raise Stop(f"{name}, in {file}, has names that mean nothing here: {', '.join(sorted(unknown))}")
    if wrong := [field for field in PRICES.values() if field in block and not is_number(block[field])]:
        raise Stop(f"{name}, in {file}: {', '.join(wrong)} must be a number without quotes")
    for field in ("api", "timeout", "options"):  # the same rules as in a shop.toml, where these lines are copied
        is_right, rule = KNOWN_SETTINGS["model"][field]
        if field in block and not is_right(block[field]):
            raise Stop(f"{name}, in {file}: {field} must be {rule}")
    if not llm.longest_answer(block):
        raise Stop(
            f"{name}, in {file}: options must hold {' or '.join(llm.way_of(block).limits)}, a whole number above 0"
            " without quotes, to limit the cost"
        )
    if not re.fullmatch(rf"https?://[^/\s{{}}]+(/([^\s{{}}]|{VARIABLE})*)?", block["url"]):
        raise Stop(
            f"{name}, in {file}: url must start with http:// or https:// and the name of a machine. After it,"
            " braces hold the name of a variable, for example {CLOUDFLARE_ACCOUNT_ID}"
        )
    if not re.fullmatch(r"([A-Z][A-Z0-9_]*)?", block.get("key_env", "")):  # not repeated here: it may be the key
        raise Stop(f"{name}, in {file}: key_env must be the name of a variable such as MISTRAL_API_KEY, not the key")
    if not block.get("key_env") and not block.get("serving"):
        raise Stop(
            f"{name}, in {file}: a model without a key runs on a machine of yours. Its answers depend on it, so"
            ' say what it is, for example serving = { engine = "vLLM 0.11", precision = "FP8", hardware = "1 x L4" }'
        )


def connect(name, block):
    """The block for the calls only: its key is there and its url is whole. This url goes in no log and no message."""
    if variable := block.get("key_env"):
        read_variable(name, variable)
    try:
        llm.read_key(block)
    except ValueError as error:
        raise Stop(f"{name}: {error}") from None
    return block | {"url": re.sub(VARIABLE, lambda found: read_part(name, found[1]), block["url"])}


def read_variable(name, variable):
    if value := os.environ.get(variable, "").strip():
        return value
    raise Stop(
        f"{name}: {variable} is not set. Write the line {variable}=... in a file outside this repository that only"
        " you can read, then begin your command with: uv run --env-file FILE --group bench"
    )


def read_part(name, variable):
    """A part of an address, such as the ID of an account. A wrong one is not repeated: it can be the key."""
    value = read_variable(name, variable)
    if not re.fullmatch(r"[A-Za-z0-9_.-]+", value):
        raise Stop(f"{name}: {variable} must hold only letters, digits, '-', '_' and '.', as the ID of an account does")
    return value


def find_api(block):
    """How the program speaks to the provider, as a shop.toml says it, also for a block that does not."""
    return block.get("api", DEFAULT_API)


def split_effort(options):
    """(the effort that a run asked of its model, as `medium` or `none`, and its other options).

    options: those of the model, as `options` of models.toml. The effort is None when the run did not set one. Each
    provider has its own place for it: only this function knows them.
    """
    # Anthropic: https://platform.claude.com/docs/en/build-with-claude/effort
    # OpenAI, and those that copy its API: https://developers.openai.com/api/docs/guides/reasoning
    others = dict(options)
    config = dict(others.pop("output_config", {}))
    effort = config.pop("effort", None) or others.pop("reasoning_effort", None)
    return effort, others | ({"output_config": config} if config else {})


def host(block):
    """The name of the machine only: the rest of an address can hold the ID of an account."""
    return urlsplit(block["url"]).hostname


def prices(block):
    """Dollars for a million tokens. None: the provider lists no such price."""
    return {name: block.get(field) for name, field in PRICES.items()}


def count_tokens(reply):
    """The tokens of a reply, hidden reasoning and cache included, also without an answer. None: it does not say them.

    The cache is part of the tokens read. None there: the provider does not say. The names are those of OpenAI
    (developers.openai.com/api/reference, chat completions), which some others follow.
    """
    try:
        read, written = llm.read_answer({"choices": [{"message": {}}], "usage": reply["usage"]})[1]
        details = reply["usage"].get("prompt_tokens_details") or {}
        counts = (read, written, details.get("cached_tokens"), details.get("cache_write_tokens"))
    except (LookupError, TypeError, AttributeError):
        return None
    known = [count for count in counts if count is not None]
    if not read or not all(isinstance(count, int) and count >= 0 for count in known):
        return None
    return dict(zip(TOKENS, counts, strict=True))


def dollars(prices, read, written):
    """The cost without any help of a cache: in a small shop, it is empty at most conversations.

    Some providers keep each text for the next call and bill that more than a plain reading: it is counted so each time.
    """
    each_read = max(prices["input_usd_per_mtok"], prices["cache_write_usd_per_mtok"] or 0)
    return (read * each_read + written * prices["output_usd_per_mtok"]) / 1e6


def dollars_billed(prices, tokens):
    """The cost with the cache as it was. Where a provider lists no price for it, a token costs what a new one does."""

    def price(name):
        return prices["input_usd_per_mtok"] if prices[name] is None else prices[name]

    kept, written_to_cache = tokens["cache_read_tokens"] or 0, tokens["cache_write_tokens"] or 0
    return (
        (tokens["input_tokens"] - kept - written_to_cache) * prices["input_usd_per_mtok"]
        + kept * price("cache_read_usd_per_mtok")
        + written_to_cache * price("cache_write_usd_per_mtok")
        + tokens["output_tokens"] * prices["output_usd_per_mtok"]
    ) / 1e6

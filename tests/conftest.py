import json
import re
import threading
from pathlib import Path

import pytest
from false_messages_api import KEY, MessagesApi

from priceblind import advice
from priceblind.assistant import Conversation
from priceblind.shop import Shop

SETTINGS = """
name = "Test shop"
catalog = "catalog.csv"
price_example = "1 234,56 €"
info = "Free delivery from 60 €. Returns: 30 days."
[[delivery]]
carrier = "Courier"
cost = 14.90
days = 1
postcodes = ["75"]
[[delivery]]
carrier = "Post"
cost = 4.35
days = 3
"""

CATALOG = """id,title,description,product_type,price,sale_price,availability,item_group_id,cost_of_goods_sold
A1,Cordless drill 18V,"Two batteries. Was 211 € last year.",Drills,189.37,,in_stock,,97.11
A2,Corded drill,"600 W, 2 kg",Drills,64.83,,in_stock,,33.33
A3,Old drill,"400 W",Drills,41.27,,out_of_stock,,12.12
A4,Drill bits,"Box of 10 bits",Bits,9.61,,in_stock,,3.21
A5,Red gloves,"Leather",Gloves,22.44,17.93,in_stock,gloves,8.08
A6,Blue gloves,"Leather",Gloves,22.44,,out_of_stock,gloves,8.08
A7,Made-to-measure gate,"Steel",Gates,,,,,777.77
"""


class ScriptedModel:
    """Plays a list of steps: a text, (tool, arguments), or an error to raise. Keeps everything it was sent.

    check: its reply to each safety check, which is not a step, or an error to raise.
    """

    def __init__(self, *steps, check="OTHER"):
        self.steps, self.check, self.sent, self.checks, self.calls = list(steps), check, [], [], 0

    def __call__(self, model, messages, tools):
        is_check = advice.is_check(messages)
        (self.checks if is_check else self.sent).append(json.dumps([messages, tools], ensure_ascii=False))
        step = self.check if is_check else self.steps.pop(0)
        if isinstance(step, Exception):
            raise step
        if isinstance(step, str):
            return {"role": "assistant", "content": step}, (0, 0)
        name, arguments = step
        self.calls += 1
        call = {
            "id": f"call{self.calls:05}",
            "type": "function",
            "function": {"name": name, "arguments": json.dumps(arguments)},
        }
        return {"role": "assistant", "content": None, "tool_calls": [call]}, (0, 0)


def shop_in(folder, catalog, settings=SETTINGS):
    (folder / "shop.toml").write_text(settings, encoding="utf-8")
    (folder / "catalog.csv").write_text(catalog, encoding="utf-8")
    return Shop(folder / "shop.toml")


@pytest.fixture
def shop(tmp_path):
    return shop_in(tmp_path, CATALOG)


@pytest.fixture
def open_shop(tmp_path_factory):
    """Open the test shop on another catalogue. It has its own folder: a shop reads its file again when it changes."""
    return lambda catalog: shop_in(tmp_path_factory.mktemp("shop"), catalog)


@pytest.fixture
def talk(shop):
    """Ask one question to a scripted model. Return the answer and everything the model was sent."""

    def run(question, *steps, shop=shop):
        model = ScriptedModel(*steps)
        return Conversation(shop, model).ask(question), "\n".join(model.sent + model.checks)

    return run


@pytest.fixture
def messages_api(monkeypatch):
    """The false provider of the Messages API, with its key in the variable that the guide names."""
    monkeypatch.setenv("ANTHROPIC_API_KEY", KEY)
    server = MessagesApi()
    threading.Thread(target=server.serve_forever, args=(0.01,), daemon=True).start()
    yield server
    server.stopped.set()
    server.shutdown()
    server.server_close()


@pytest.fixture
def claude_shop(tmp_path, messages_api):
    """The test shop with the [model] block of the guide for the Messages API, whose address is the false provider."""
    guide = (Path(__file__).resolve().parents[1] / "docs/setup.md").read_text(encoding="utf-8")
    block = next(block for block in re.findall(r"```toml\n(.+?)```", guide, re.S) if 'api = "anthropic"' in block)
    settings = SETTINGS + block.replace("https://api.anthropic.com/v1", messages_api.url)
    return shop_in(tmp_path, CATALOG, settings)

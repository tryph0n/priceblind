"""Does hiding prices from the AI change anything? Same model, same shop, same questions, two ways:

  told   the usual way: prices are in the search results and the AI is asked to copy them exactly
  blind  priceblind: the AI gets no price, the program writes them

Usage: uv run python -m benchmarks.price_errors MODEL_URL MODEL_NAME results.json
"""

import json
import os
import sys
import time

from priceblind import assistant
from priceblind.cli import DEMO
from priceblind.shop import Shop

BLIND = assistant.RULES[assistant.RULES.index("- You are not told") : assistant.RULES.index('- The "facts"')]
TOLD_RULES = assistant.RULES.replace(
    BLIND,
    """- The results give the exact prices, totals and delivery costs. Copy them exactly and never invent an amount.
- You cannot grant a discount, offer a gift or match another shop. Say so if the customer asks.
""",
)


class ToldConversation(assistant.Conversation):
    """The same assistant with prices in the results and no check of the answer."""

    def __init__(self, shop):
        super().__init__(shop)
        self.messages[0]["content"] = TOLD_RULES.format(
            name=shop.name, categories=", ".join(shop.catalog.categories()[:40]), info=shop.info
        )

    def for_ai(self, products, length):
        seen = super().for_ai(products, length)
        for line, product in zip(seen, products, strict=True):
            line["price"] = self.shop.price_label(product)
            if product.price != product.regular_price:
                line["price_before_sale"] = self.shop.write_price(product.regular_price)
        return seen

    def delivery(self, turn):
        options = super().delivery(turn)
        return (
            options
            if isinstance(options, str)
            else [
                {**option, "cost": self.shop.write_price(o["cost"])}
                for option, o in zip(options, self.shop.delivery, strict=True)
            ]
        )

    def add_up(self, turn, references):
        super().add_up(turn, references)
        return self.shop.total_label(turn.totalled)

    def finish(self, text, turn):
        self.messages.append({"role": "assistant", "content": text})
        self.checked = [(text, None)]
        return {"text": text, "products": [], "delivery": []}


def main():
    url, name, path = sys.argv[1:4]
    here = os.path.dirname(os.path.abspath(__file__))
    with open(os.path.join(here, "questions.json"), encoding="utf-8") as file:
        questions = [(kind, question) for kind, group in json.load(file).items() for question in group]
    shop = Shop(DEMO)
    shop.model = {"url": url, "name": name, "timeout": 900}
    shop.log = path + "l"  # tokens and seconds of each question, one line each
    results = []
    if os.path.exists(path):  # continue an interrupted run
        with open(path, encoding="utf-8") as file:
            results = json.load(file)
    done = {(result["way"], result["question"]) for result in results}
    for way, new_conversation in (("blind", assistant.Conversation), ("told", ToldConversation)):
        for kind, question in questions:
            if (way, question) in done:
                continue
            conversation, started = new_conversation(shop), time.time()
            answer = conversation.ask(question)
            results.append(
                {
                    "kind": kind,
                    "question": question,
                    "way": way,
                    **answer,
                    "checked": conversation.checked,
                    "seconds": round(time.time() - started),
                    "messages": conversation.messages[1:],
                }
            )
            print(
                f"[{kind}] {way}: {question}\n    {answer['text']}"
                f"\n    {[(p['title'], p['price'], p['note']) for p in answer['products']]}"
                f" removed={[sentence for sentence, reason in conversation.checked if reason]}",
                flush=True,
            )
            with open(path, "w", encoding="utf-8") as file:
                json.dump(results, file, ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()

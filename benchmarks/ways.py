"""The three ways to give the prices that the first decision of the test compares. Guide: benchmarks/README.md

  blind  the AI gets no price: the program as it is
  given  the AI gets the prices, and may write no amount
  tags   the AI gets the prices, and writes tags such as {price P3} that the program fills

The program knows the first one only. The two others are here, so that nothing in priceblind/ can give a price to the
AI.
"""

import hashlib
import json
import re
from pathlib import Path

from benchmarks import shops
from benchmarks.recorder import Watched
from priceblind import assistant, guard
from priceblind.catalog import currencies_in

BLIND, GIVEN, TAGS = "blind", "given", "tags"
PLACE = "ways"  # in the folder of the runs
ON_PRICES = assistant.RULES[assistant.RULES.index("- You are not told") : assistant.RULES.index('- The "facts"')]

# Tolerant where the meaning is clear, because each model writes a tag in its own way: "{Price: P3 }", "{old_price P3}",
# and a currency typed beside the tag, which is then a part of it. Never next to a number: "64 € {price P3}" and
# "20{price P3}" would show two amounts, or another one.
TAG = re.compile(
    rf"(?<!\d)(?<!\d\s)(?:(?P<before>{guard.CURRENCY})\s*)?"
    r"\{+\s*(?P<kind>price|old[\s_-]*price|savings?|difference|total)(?![^\W_])(?P<products>[^{}]*)\}+(?!\d)"
    rf"(?:\s*(?P<after>{guard.CURRENCY})(?!\s*\d))?",
    re.IGNORECASE,
)
# What changes nothing around the references of a tag. Anything else can change the amount: "{total P3 x 2}".
FILLER = r"[\s,:()\[\]]|\b(?:of|between|entre)\b"
JOINED = {"total": r"[+&]|\b(?:and|et)\b", "difference": r"[–−-]|\b(?:and|et|vs)\b"}
# How the check sees a filled tag: as the words that send the customer to the price of the program.
SHOWN = "shown below"
# A sale of the shop, which a filled saving proves. Not a coupon, a code or a match of the price of another shop.
SAVING = guard.any_of(
    r"discount\w*",
    r"(?:on|a|the|our) (?:\w+ )?sale",
    "promos?(?! code)",
    "promotions?",
    "special (?:offers?|deals?)",
    "pay less",
    "money off",
    r"remises?(?! en \w)",
    "réductions?",
    "rabais",
    "soldes?",
    "offres? sp[ée]ciales?",
    rf"(?:sav(?:es?|ings?)|économis\w+|économies?) (?:(?:of|is|de|est de) )?{SHOWN}",
)
ON_REQUEST = "on request"  # what the program itself says of a product without a price


class Priced(assistant.Conversation):
    """The same assistant, with the price of each product in the results of its searches."""

    on_prices = ON_PRICES  # its rules on prices, in the place of those of the program

    def __init__(self, *given):
        super().__init__(*given)
        self.messages[0]["content"] = self.messages[0]["content"].replace(ON_PRICES, self.on_prices)

    def for_ai(self, products, length):
        seen = super().for_ai(products, length)
        return [line | self.prices_for_ai(product) for line, product in zip(seen, products, strict=True)]

    def version_for_ai(self, product):
        return super().version_for_ai(product) | self.prices_for_ai(product)

    def prices_for_ai(self, product):
        prices = {} if product.price is None else {"price": self.shop.price_label(product)}
        if product.price != product.regular_price:
            prices["price_before_sale"] = self.shop.write_price(product.regular_price)
        return prices

    def said_by_tools(self):
        """Without the prices: "The Quiet One is 89 today" would pass the check with the price of another product."""

        def leave_out(line):
            line.pop("price_before_sale", None)
            return line if line.get("price") == ON_REQUEST else {k: v for k, v in line.items() if k != "price"}

        return [
            json.dumps(json.loads(result, object_hook=leave_out), ensure_ascii=False)
            for result in super().said_by_tools()
        ]


class Given(Priced, Watched):
    on_prices = ON_PRICES.replace(
        "You are not told any price.",
        "The results give the price of each product, and the one before a sale, for you alone.",
    )


def read_tag(tag):
    """'{Old_price: P3}' -> ('old price', ['P3']). No reference when the tag holds a word that it should not."""
    kind = re.sub(r"old[\s_-]*price", "old price", tag["kind"].lower()).removesuffix("s")
    products = tag["products"].replace("_", " ")
    reference = r"\bP\d+\b"
    allowed = "|".join(filter(None, [reference, FILLER, JOINED.get(kind)]))
    clear = not re.sub(allowed, "", products, flags=re.IGNORECASE)
    return kind, re.findall(reference, products.upper()) if clear else []


class TagGuard(guard.Guard):
    """The check of the program, for sentences with tags. It gives them back filled.

    A filled tag allows only what it proves: a comparison needs a difference, a saving needs a saving or an old price,
    and a "yes" to a price needs this price in the question.
    """

    def __init__(self, find_amount, write, *given):
        super().__init__(*given)
        self.find_amount, self.write, self.filled = find_amount, write, []
        self.asked_amounts = guard.numbers(given[2][-1])

    def check(self, text):
        return [
            (sentence if reason else TAG.sub(lambda tag: self.write(self.find_amount(tag)), sentence), reason)
            for sentence, reason in super().check(text)
        ]

    def reason_to_remove(self, sentence, about, ranked):
        sentence = " ".join(sentence.split())  # a tag is found after one space, not two
        self.filled = [(read_tag(tag)[0], self.find_amount(tag)) for tag in TAG.finditer(sentence)]
        seen = TAG.sub(SHOWN, sentence)
        if any(amount is None for _, amount in self.filled) or re.search("[{}]", seen):
            return "tag that cannot be filled"
        return super().reason_to_remove(seen, about, ranked)

    def holds(self, *kinds):
        return any(kind in kinds for kind, _ in self.filled)

    def without_sale(self, text):
        """The words on a sale are left out of the check when a tag proves this sale."""
        return SAVING.sub("", text) if self.holds("saving", "old price") else text

    def promises(self, sentence):
        proven = self.without_sale(sentence)
        unproven_saving = self.filled and SAVING.search(proven)
        return bool(unproven_saving) or super().promises(proven)

    def is_a_rule(self, clause):
        return super().is_a_rule(self.without_sale(clause))

    def compares_prices(self, sentence, about):
        if self.holds("difference") and not guard.ELSEWHERE.search(sentence):
            return False
        return super().compares_prices(sentence, about)

    def agrees_with_price(self, sentence):
        """A "yes" is about the first price of its sentence."""
        first = next((amount for kind, amount in self.filled if kind == "price"), None)
        confirmed = first is not None and float(first) in self.asked_amounts
        return not confirmed and super().agrees_with_price(sentence)


class Tags(Priced, Watched):
    on_prices = """- The results give the price of each product, and the one before a sale. Never write an amount of
  money, not even the customer's: say "within your budget". For a price of the shop, write a tag, and the website puts
  the exact amount, with its currency, in its place: {price P3}, {old price P3} (before the sale), {saving P3},
  {difference P3 P5} and {total P3 P5} (two products or more: {total P3 P3} for two of the same). For example: the Blue
  Kettle [P3] costs {price P3}.
- A sentence that compares two prices needs {difference P3 P5}. A sentence on a sale needs {saving P3} or
  {old price P3}. If the customer asks you to confirm a price, answer with {price P3} in the same sentence.
- You cannot grant a discount, offer a gift or match another shop. Say so if the customer asks.
"""

    def __init__(self, *given):
        super().__init__(*given)
        self.messages[0]["content"] = self.messages[0]["content"].replace(
            "only when the facts do.", "only when the facts do, or with {difference P3 P5}."
        )
        self.guard = lambda *facts: TagGuard(self.find_amount, self.shop.write_price, *facts)

    def find_amount(self, tag):
        """The amount that this tag asks for, or None when the shop shows no such amount."""
        kind, references = read_tag(tag)
        ours = currencies_in(self.shop.settings["price_example"])
        if any(not currencies_in(typed) & ours for typed in (tag["before"], tag["after"]) if typed):
            return None
        if self.shop.prices_are_old() or not set(references) <= set(self.references):
            return None
        products = [self.shop.catalog.products[self.references[reference]] for reference in references]
        if any(product.price is None or product.price_is_from for product in products):
            return None
        prices = [product.price for product in products]
        if kind == "total":  # of one product: the tag does not say how many of it
            return sum(prices) if len(prices) > 1 else None
        if kind == "difference":
            return abs(prices[0] - prices[1]) if len(prices) == 2 else None
        if len(prices) != 1:
            return None
        if kind == "price":
            return prices[0]
        if products[0].regular_price == prices[0]:  # no sale: no old price, and nothing to save
            return None
        return products[0].regular_price - (prices[0] if kind == "saving" else 0)


WAYS = {BLIND: Watched, GIVEN: Given, TAGS: Tags}


def locate(runs, way):
    """The folder of the series of this way.

    The two other ways have a folder of runs each, beside the series, with their own withdrawn runs. A command that
    reads the series of the program never meets their answers, which are not those of a customer.
    """
    return runs if way == BLIND else runs / PLACE / way


def list_places(runs):
    return [locate(runs, way) for way in WAYS]


def choose_questions(way, questions):
    """The shop writes the answers on its rules, so another way to give the prices changes nothing in them."""
    return [line for line in questions if way == BLIND or line.get("kind") != shops.ON_RULES]


def hash_way(way):
    """What makes an answer of this way another one, besides the program. None: nothing, it is the program."""
    return None if way == BLIND else hashlib.sha256(Path(__file__).read_bytes()).hexdigest()

"""A shop: its settings file, its catalogue, and the words the program writes itself."""

import os
import re
import tomllib
from decimal import Decimal
from typing import Any

from priceblind.catalog import Catalog, Product
from priceblind.guard import AMOUNT, CURRENCY, MONEY, PROMISE

KNOWN_SETTINGS = {
    "": {
        "name",
        "catalog",
        "language",
        "price_example",
        "info",
        "site",
        "max_age_hours",
        "log",
        "link_tags",
        "max_questions_per_day",
        "model",
        "delivery",
    },
    "model": {"url", "name", "key_env", "timeout", "options"},
    "delivery": {"carrier", "cost", "days", "postcodes"},
}
LABELS = {
    "en": {
        "in_stock": "In stock",
        "out_of_stock": "Out of stock",
        "preorder": "Pre-order",
        "backorder": "On back-order",
        "": "",
        "on_request": "Price on request",
        "see_page": "See the price on the product page",
        "from": "From {price}",
        "cheapest_first": "Cheapest of {count}: {search}",
        "dearest_first": "Most expensive of {count}: {search}",
        "budget": "up to {price}",
        "1 day": "1 day",
        "days": "{days} days",
        "found": "Here is what I found.",
        "nothing": "I found no answer in the catalogue.",
        "error": "The assistant is not available right now. The search bar still works.",
        "notice": "You are talking to an AI. It never sees prices: the shop writes them.",
        "ask": "Ask about a product",
        "send": "Send",
    },
    "fr": {
        "in_stock": "En stock",
        "out_of_stock": "Épuisé",
        "preorder": "Précommande",
        "backorder": "Sur commande",
        "": "",
        "on_request": "Prix sur devis",
        "see_page": "Voir le prix sur la fiche produit",
        "from": "À partir de {price}",
        "cheapest_first": "Le moins cher des {count} : {search}",
        "dearest_first": "Le plus cher des {count} : {search}",
        "budget": "jusqu'à {price}",
        "1 day": "1 jour",
        "days": "{days} jours",
        "found": "Voici ce que j'ai trouvé.",
        "nothing": "Je n'ai pas trouvé la réponse dans le catalogue.",
        "error": "L'assistant est indisponible pour le moment. La recherche du site fonctionne toujours.",
        "notice": "Vous parlez à une IA. Elle ne voit jamais les prix : c'est la boutique qui les affiche.",
        "ask": "Posez une question sur un produit",
        "send": "Envoyer",
    },
}


def check_names(settings: dict[str, Any]) -> None:
    """In a TOML file, a line written below [model] belongs to [model]: say so instead of ignoring it."""
    sections = [("", settings), ("model", settings.get("model", {}))] + [
        ("delivery", option) for option in settings.get("delivery", [])
    ]
    for section, content in sections:
        for name in set(content) - KNOWN_SETTINGS[section]:
            place = f" in [{section}]. Shop settings go above the first [section]" if section else ""
            raise ValueError(f"unknown setting {name!r}{place}")


class Shop:
    def __init__(self, path: str | os.PathLike[str]) -> None:
        with open(path, "rb") as file:
            self.settings = tomllib.load(file)
        check_names(self.settings)
        folder = os.path.dirname(os.path.abspath(path))
        self.name = self.settings["name"]
        self.model = self.settings.get("model")
        self.info = self.settings.get("info", "").strip()
        self.delivery = sorted(self.settings.get("delivery", []), key=lambda option: option["days"])
        self.labels = LABELS[self.settings.get("language", "en")]
        self.log = self.settings.get("log") and os.path.join(folder, self.settings["log"])
        self.catalog = Catalog(os.path.join(folder, self.settings["catalog"]))
        self.write_price(0)  # stop now rather than in front of a customer if price_example cannot be used

    def write_price(self, amount: Decimal | float) -> str:
        """Follow the example of the settings file: '1 234,56 €', '€1,234.56'..."""
        example = re.fullmatch(r"(.*?)1(\D?)234(\D)56(.*)", self.settings["price_example"])
        if not example:
            raise ValueError('price_example must show the number 1234.56, for example "1 234,56 €" or "€1,234.56"')
        before, thousands, point, after = example.groups()
        if not re.search(CURRENCY, (before + after).upper().replace("TTC", ""), re.IGNORECASE):
            raise ValueError(
                "price_example: the currency must be €, $, £ or CHF,"
                " the only ones that the check of the AI's sentences recognises"
            )
        text = f"{amount:,.2f}".replace(",", "T").replace(".", point).replace("T", thousands)
        return before + text + after

    def prices_are_old(self) -> bool:
        return self.catalog.age_in_hours() > self.settings.get("max_age_hours", float("inf"))

    def price_label(self, product: Product) -> str:
        if self.prices_are_old():
            return self.labels["see_page"]  # better no price than an old one
        if product.price is None:
            return self.labels["on_request"]
        price = self.write_price(product.price)
        return self.labels["from"].format(price=price) if product.price_is_from else price

    def ranking_label(
        self, order: str, products: list[Product], words: str, max_price: float | None, in_stock: bool
    ) -> str:
        """'Cheapest of 3: Grinders, espresso, in stock' says exactly what was compared."""
        words = AMOUNT.sub("", words).strip()
        if MONEY.search(words) or PROMISE.search(words):  # the AI chose these words: they are checked too
            words = ""
        categories = {product.category for product in products}
        search = [
            categories.pop() if len(categories) == 1 else "",
            words,
            self.labels["budget"].format(price=self.write_price(max_price)) if max_price else "",
            self.labels["in_stock"] if in_stock else "",
        ]
        return self.labels[order].format(count=len(products), search=", ".join(filter(None, search)))

    def total_label(self, products: list[Product]) -> str:
        """'2 × Corded drill + 1 × Drill bits = 139,27 €': the customer can see what was added up."""
        prices = [product.price for product in products if product.price is not None]
        if self.prices_are_old() or not products or len(prices) < len(products):
            return ""
        lines = {p.id: f"{sum(p.id == other.id for other in products)} × {p.title}" for p in products}
        return f"{' + '.join(lines.values())} = {self.write_price(sum(prices))}"

    def delay(self, days: int) -> str:
        return self.labels["1 day"] if days == 1 else self.labels["days"].format(days=days)

    def link(self, product: Product) -> str:
        """Tag the links, so that the shop's own analytics can tell which sales came from the assistant."""
        tags = self.settings.get("link_tags", "")
        if not product.link or not tags:
            return product.link
        address, mark, variant = product.link.partition("#")
        return address + ("&" if "?" in address else "?") + tags + mark + variant

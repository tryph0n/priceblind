"""A shop: its settings file, its catalogue, and the words the program writes itself."""

import copy
import itertools
import os
import re
import tomllib
from collections import Counter
from collections.abc import Callable
from decimal import Decimal
from typing import Any
from urllib.parse import unquote_plus

from priceblind import llm
from priceblind.catalog import CURRENCY, Catalog, Product, currencies_in, to_price
from priceblind.guard import only_amount
from priceblind.safety import TYPES

LABELS = {
    "en": {
        "in_stock": "In stock",
        "out_of_stock": "Out of stock",
        "preorder": "Pre-order",
        "backorder": "On back-order",
        "versions_in_stock": "In stock in another version: {names}",
        "compared_with": "Compared with: {names}",
        "name": "“{name}”",
        "1 more name": "{names} and 1 more",
        "more_names": "{names} and {count} more",
        "unknown": "",
        "": "",
        "on_request": "Price on request",
        "see_page": "See the price on the product page",
        "from": "From {price}",
        "price": "The price of “{title}” is {price}.",
        "price_above": "The price of “{title}” is {price}, more than the {asked} of your question.",
        "price_below": "The price of “{title}” is {price}, less than the {asked} of your question.",
        "cheapest_first": "Cheapest of the {count} products compared",
        "dearest_first": "Most expensive of the {count} products compared",
        "budget": "up to {price}",
        "only_in_stock": "in stock",
        "1 day": "1 day",
        "days": "{days} days",
        "delivery": "Delivery ({place})",
        "any_place": "abroad: ask the shop first",
        "area": "postcodes that start with {postcodes}",
        "safety": "Warnings and safety information",
        "safety_warning": "Safety warning",
        "prop_65": "California Proposition 65 warning",
        "legal_disclaimer": "Legal disclaimer",
        "read": "{kinds}: read the text",
        "hide": "{kinds}: hide the text",
        "found": "Here is what I found.",
        "nothing": "I found no answer in the catalogue.",
        "no_rule": "I have no information from the shop on this point.",
        "discount": "This assistant cannot give a discount or a promo code.",
        "no_advice": "This assistant gives no safety advice and does not say if a product suits a person.",
        "text_is_below": "The safety text of the shop is below, under its product.",
        "text_of_page": "The safety text of the shop for the product of this page is below.",
        "read_page": "Please read the product page.",
        "ask_shop": "You can ask the shop: its contact details are below.",
        "name_product": "Name a product to see it here.",
        "name_another": "If your product is not below, name it.",
        "busy": "I am still answering your last question. Ask again in a moment.",
        "error": "The assistant is not available right now.",
        "ai": "You are talking to an AI.",  # not a setting: the customer must always read it
        "sensitive": "Do not write sensitive data, such as your health.",  # not a setting either
        "notice": "The shop writes the prices, not the AI.",  # the rest of the first sentence: `notice` replaces it
        "ask": "Ask about a product",
        "send": "Send",
        "waiting": "Looking in the catalogue…",
        "erase": "Erase the conversation",
        "assistant": "AI assistant",
        "customer": "You",
    },
    "fr": {
        "in_stock": "En stock",
        "out_of_stock": "Épuisé",
        "preorder": "Précommande",
        "backorder": "Sur commande",
        "versions_in_stock": "En stock dans une autre version\u00a0: {names}",
        "compared_with": "Comparé avec\u00a0: {names}",
        "name": "«\u00a0{name}\u00a0»",
        "1 more name": "{names} et 1 autre",
        "more_names": "{names} et {count} autres",
        "unknown": "",
        "": "",
        "on_request": "Prix sur devis",
        "see_page": "Voir le prix sur la fiche produit",
        "from": "À partir de {price}",
        "price": "Le prix de «\u00a0{title}\u00a0» est de {price}.",
        "price_above": "Le prix de «\u00a0{title}\u00a0» est de {price}, soit plus que les {asked} de votre question.",
        "price_below": "Le prix de «\u00a0{title}\u00a0» est de {price}, soit moins que les {asked} de votre question.",
        "cheapest_first": "Le moins cher des {count} produits comparés",
        "dearest_first": "Le plus cher des {count} produits comparés",
        "budget": "jusqu’à {price}",
        "only_in_stock": "en stock",
        "1 day": "1 jour",
        "days": "{days} jours",
        "delivery": "Livraison ({place})",
        "any_place": "à l’étranger\u00a0: demandez d’abord à la boutique",
        "area": "codes postaux qui commencent par {postcodes}",
        "safety": "Avertissements et informations de sécurité",
        "safety_warning": "Avertissement de sécurité",
        "prop_65": "Avertissement Proposition 65 (Californie)",
        "legal_disclaimer": "Mention légale",
        "read": "{kinds}\u00a0: lire le texte",
        "hide": "{kinds}\u00a0: masquer le texte",
        "found": "Voici ce que j’ai trouvé.",
        "nothing": "Je n’ai pas trouvé la réponse dans le catalogue.",
        "no_rule": "Je n’ai pas d’information de la boutique sur ce point.",
        "discount": "Cet assistant ne peut accorder ni remise ni code promo.",
        "no_advice": "Cet assistant ne donne pas de conseil de sécurité et ne dit pas si un produit convient à une"
        " personne.",
        "text_is_below": "Le texte de sécurité de la boutique est ci-dessous, sous le produit concerné.",
        "text_of_page": "Le texte de sécurité de la boutique pour le produit de cette page est ci-dessous.",
        "read_page": "Consultez la fiche produit.",
        "ask_shop": "Vous pouvez demander à la boutique\u00a0: ses coordonnées sont ci-dessous.",
        "name_product": "Nommez un produit pour le voir ici.",
        "name_another": "Si votre produit n’est pas ci-dessous, nommez-le.",
        "busy": "Je réponds encore à votre dernière question. Réessayez dans un instant.",
        "error": "L’assistant est indisponible pour le moment.",
        "ai": "Vous parlez à une IA.",
        "sensitive": "N’écrivez pas de données sensibles, comme votre santé.",
        "notice": "C’est la boutique qui affiche les prix, pas l’IA.",
        "ask": "Posez une question",
        "send": "Envoyer",
        "waiting": "Je cherche dans le catalogue…",
        "erase": "Effacer la conversation",
        "assistant": "Assistant IA",
        "customer": "Vous",
    },
}

# characters of a list of names under a product, with their quotation marks: about five lines on a small phone
ROOM = 160


def is_number(value: Any) -> bool:
    """A price, a delay or a limit. For Python, true is a number too. TOML also accepts inf and nan."""
    return isinstance(value, int | float) and not isinstance(value, bool) and 0 <= value < float("inf")


def day_numbers(value: Any) -> list[int]:
    """3 -> [3], "3-5" or "3 to 5" -> [3, 5]. Empty when it is not a delay."""
    if isinstance(value, int) and is_number(value):
        return [value]
    found = re.fullmatch(r"\s*(\d+)\s*(?:[-\u2013]|to|à)\s*(\d+)\s*", str(value))
    days = [int(found[1]), int(found[2])] if found else []
    return days if days and days[0] < days[1] else []


def is_list_of(kind: type, value: Any) -> bool:
    return isinstance(value, list) and all(isinstance(item, kind) for item in value)


def is_like(pattern: str, value: Any) -> bool:
    return isinstance(value, str) and re.fullmatch(pattern, value, re.ASCII | re.IGNORECASE) is not None


Rule = tuple[Callable[[Any], bool], str]  # what a value must be: for the program, then in words
TEXT: Rule = (lambda value: isinstance(value, str), "a text between quotes")
NUMBER: Rule = (is_number, "a number without quotes, 0 or more")
# "HT", "hors taxes", "exc. VAT", "exclusive of VAT", "ex GST", "before tax", "+ 20% VAT", "(VAT excluded)".
# Not "incl. VAT, excl. shipping", nor "+ tax": the usual way to show a price in the USA and Canada.
WITHOUT_TAX = re.compile(
    r"(?<![a-z])h\.?t(?:va)?(?![a-z])"
    r"|(?:\+|(?<![a-z])plus)[\W\d]*(?:vat|tva)"
    r"|(?<![a-z])(?:hors|sans|avant|exc\w*|ex|without|before)[\W\d]*(?:of )?(?:vat|tva|gst|tax)"
    r"|(?:vat|tva|gst|tax\w*)\s+exc\w*\W*$",
    re.IGNORECASE,
)
KNOWN_SETTINGS: dict[str, dict[str, Rule]] = {
    "": {
        "name": TEXT,
        "catalog": (  # in a text between quotes, TOML reads the \b of "C:\boutique" as a control character
            lambda value: isinstance(value, str) and value.isprintable(),
            'a path between quotes, written with /, like "C:/shop/products.csv"',
        ),
        "language": (lambda value: value in list(LABELS), f"one of {', '.join(LABELS)}"),
        "price_example": (
            lambda value: isinstance(value, str) and not WITHOUT_TAX.search(value),
            'a text between quotes that shows a price with VAT included, like "1 234,56 €"',
        ),
        "info": TEXT,
        "contact": TEXT,
        "delivers_to": TEXT,
        "site": (
            lambda value: value == "" or is_like(r"https?://[\w.-]+(:\d+)?/?", value),
            'like "https://www.your-shop.com", without a page'
            " (a name with accents: its form in xn--, as the browser sends it)",
        ),
        "max_age_hours": NUMBER,
        "log": TEXT,
        "link_tags": TEXT,
        "notice": (
            lambda value: isinstance(value, str) and value.strip() != "",
            "a text between quotes, not empty: what follows the words that say it is an AI",
        ),
        "max_questions_per_day": NUMBER,
        "model": (lambda value: isinstance(value, dict), "a section that starts with [model]"),
        "delivery": (
            lambda value: is_list_of(dict, value),
            "one or more sections that start with [[delivery]], with two brackets",
        ),
    },
    "model": {
        "url": (lambda value: is_like(r"https?://\S+", value), "an address that starts with http:// or https://"),
        "name": TEXT,
        "api": (lambda value: value in list(llm.WAYS), f"one of {', '.join(llm.WAYS)}"),
        "key_env": TEXT,
        "timeout": (
            lambda value: is_number(value) and value > 0,
            "a number of seconds without quotes, more than 0",
        ),
        "options": (
            lambda value: isinstance(value, dict) and not value.keys() & set(llm.WRITTEN),
            "names and values, like { max_tokens = 600 }, but not what the program writes itself"
            f" ({', '.join(llm.WRITTEN)})",
        ),
    },
    "delivery": {
        "carrier": TEXT,
        "cost": (is_number, "a number without quotes, 0 or more (0 for a free delivery)"),
        "days": (
            lambda value: day_numbers(value) != [],
            'a whole number, like 3, or two between quotes, the smaller one first, like "3-5"',
        ),
        "postcodes": (lambda value: value != [] and is_list_of(str, value), 'a list of texts, like ["690"]'),
    },
}
REQUIRED = {
    "": ("name", "catalog", "price_example"),
    "model": ("url", "name"),
    "delivery": ("carrier", "cost", "days"),
}


def read_settings(path: str | os.PathLike[str]) -> dict[str, Any]:
    """The first file that a merchant writes: each usual mistake is told with its line and what to write."""
    with open(path, "rb") as file:
        content = file.read()
    try:
        return tomllib.loads(content.decode("utf-8-sig"))  # Notepad can add a mark at the start of the file
    except UnicodeDecodeError as error:
        line = content.count(b"\n", 0, error.start) + 1
        raise ValueError(f"{path}, line {line}: a letter is not in UTF-8. Save the file again as UTF-8") from None
    except tomllib.TOMLDecodeError as error:
        raise ValueError(
            f"{path}: {error}. Write a number with a point and no sign, like 4.90,"
            ' a text between straight quotes, like "Post", a path with /, like "C:/shop/products.csv",'
            " and each setting only once"
        ) from None


def check_settings(settings: dict[str, Any]) -> None:
    """Refuse at the start what would mislead a customer, fail at each question, or keep the chat box invisible."""
    check_section("", settings)  # first: after it, [model] and [[delivery]] can be read
    sections = [("model", settings["model"])] if "model" in settings else []
    sections += [("delivery", option) for option in settings.get("delivery", [])]
    for section, content in sections:
        check_section(section, content)
    for section, content in [("", settings), *sections]:  # last: a setting can be missing because it is misplaced
        for name in REQUIRED[section]:
            if name not in content:
                raise ValueError(f"{name!r} is missing {f'in [{section}]' if section else 'at the top of the file'}")
    if "model" in settings and llm.lacks_its_limit(settings["model"]):
        raise ValueError(
            "options in [model] must hold max_tokens, a whole number above 0: this api refuses each question without it"
        )


def check_section(section: str, content: dict[str, Any]) -> None:
    """In a TOML file, a line written below [model] belongs to [model]: say so instead of ignoring it."""
    for name, value in content.items():
        if name not in KNOWN_SETTINGS[section]:
            place = f" in [{section}]. Shop settings go above the first [section]" if section else ""
            raise ValueError(f"unknown setting {name!r}{place}. Accepted here: {', '.join(KNOWN_SETTINGS[section])}")
        is_right, words = KNOWN_SETTINGS[section][name]
        if not is_right(value):
            raise ValueError(f"{name} must be {words}, not {value!r}")


def query_name(piece: str) -> str:
    """The name of a parameter of a link, decoded as a server reads it: 'utm%5Fsource=a' and 'utm_source' are one name.

    The case counts: in a URL, UTM_SOURCE is another parameter.
    """
    return unquote_plus(piece.partition("=")[0])


def one_line(text: str) -> str:
    return re.sub(r"\s*[\r\n]\s*", " ", text.strip())


class Shop:
    def __init__(self, path: str | os.PathLike[str]) -> None:
        self.settings = read_settings(path)
        check_settings(self.settings)
        folder = os.path.dirname(os.path.abspath(path))
        self.name = self.settings["name"]
        self.model = self.settings.get("model")
        self.info = self.settings.get("info", "").strip()
        self.contact = one_line(self.settings.get("contact", ""))  # for the customers only, never for the AI
        self.delivery = sorted(self.settings.get("delivery", []), key=lambda option: day_numbers(option["days"]))
        for option in self.delivery:
            if isinstance(option["days"], str):  # the same text for the customer and for the AI
                option["days"] = "-".join(map(str, day_numbers(option["days"])))
        self.delivers_to = self.settings.get("delivers_to", "").strip()
        self.language = self.settings.get("language", "en")
        self.labels = self.labels_in(self.language)
        self.log = self.settings.get("log") and os.path.join(folder, self.settings["log"])
        self.catalog = Catalog(os.path.join(folder, self.settings["catalog"]), self.settings["price_example"])
        self.write_price(0)  # stop now rather than in front of a customer if price_example cannot be used

    def labels_in(self, language: str) -> dict[str, str]:
        """The words of the program in this language. Those of the merchant inside them stay as he wrote them."""
        labels = LABELS[language]
        place = self.delivers_to or labels["any_place"]
        return {
            **labels,
            "delivery": labels["delivery"].format(place=place),
            "notice": f"{labels['ai']} {labels['sensitive']} {one_line(self.settings.get('notice', labels['notice']))}",
        }

    def speaking(self, language: str) -> "Shop":
        """The same shop, with the same catalogue, whose lines are in this language.

        One shop serves all the conversations at the same time, so its own labels never change for a question.
        """
        if language == self.language:
            return self
        other = copy.copy(self)
        other.language, other.labels = language, self.labels_in(language)
        return other

    @property
    def readable(self) -> str:
        """The settings that a customer reads: the name, the text, the contact line and the carriers.

        An address written here comes from the shop, so the AI may repeat it.
        """
        return " ".join([self.name, self.info, self.contact, *(option["carrier"] for option in self.delivery)])

    @property
    def headings(self) -> dict[str, str]:
        """The headings of an answer. The answer holds them, so that each screen that shows it writes the same ones."""
        return {name: self.labels[name] for name in ("delivery", "safety", "read", "hide", *TYPES)}

    def write_price(self, amount: Decimal | float) -> str:
        """Follow the example of the settings file: '1 234,56 €', '€1,234.56'..."""
        example = re.fullmatch(r"(.*?)1(\D?)234(\D)56(.*)", self.settings["price_example"])
        if not example:
            raise ValueError('price_example must show the number 1234.56, for example "1 234,56 €" or "€1,234.56"')
        before, thousands, point, after = example.groups()
        if not re.search("[€$£]|EUR|USD|DOLLAR|GBP|CHF", (before + after).upper()):
            raise ValueError(
                "price_example: the currency must be €, $, £ or CHF,"
                " the only ones that the check of the AI's sentences recognises"
            )
        # No line break inside the number, nor between it and its currency. Unicode CLDR wants U+202F between the
        # thousands in French, but Python stops with an error when it prints it to a file on Windows (cp1252), so
        # U+00A0 is used there too.
        thousands = re.sub(r"\s", "\u00a0", thousands)
        before = re.sub(rf"({CURRENCY})\s+$", "\\1\u00a0", before, flags=re.IGNORECASE)
        after = re.sub(rf"^\s+(?=[A-Z]{{0,2}}\$|{CURRENCY}|DOLLAR)", "\u00a0", after, flags=re.IGNORECASE)
        return before + f"{amount:,.2f}".replace(",", "T").replace(".", point).replace("T", thousands) + after

    def prices_are_old(self) -> bool:
        return self.catalog.age_in_hours() > self.settings.get("max_age_hours", float("inf"))

    def price_label(self, product: Product) -> str:
        if product.price is None:  # first: the product page shows no price either
            return self.labels["on_request"]
        if self.prices_are_old():
            return self.labels["see_page"]  # better no price than an old one
        price = self.write_price(product.price)
        return self.labels["from"].format(price=price) if product.price_is_from else price

    def safety_texts(self, product: Product) -> list[dict[str, str]]:
        """What the merchant wrote, for the customer: the kind of each text ("" when there is none), then its words."""
        return [
            {"kind": self.labels[type] if type in TYPES else type.replace("_", " "), "text": text}
            for type, text in product.safety_texts
        ]

    def versions_in_stock(self, product: Product) -> str:
        """'In stock in another version: “L”, “XL”' for a product that is sold out, or "".

        It shows no price: it could be another one, and the card of that version gives it.
        """
        if product.availability != "out_of_stock":
            return ""
        others = [  # an empty availability is not a fact to write
            other
            for other in self.catalog.variants(product)
            if other.availability == "in_stock" and other.title.casefold() != product.title.casefold()
        ]
        if not others:
            return ""
        own = product.title.split(", ")
        titles = [other.title.split(", ") for other in others]
        titles.sort(key=lambda title: len({*title} & {*own}), reverse=True)  # the nearest first: same size, same colour
        # "Gloves, red, L" is "L" under "Gloves, red, S". Only whole parts go: "light" does not name a light blue mug.
        parts = zip(*(title[:-1] for title in (own, *titles)), strict=False)
        common = len(list(itertools.takewhile(lambda part: len(set(part)) == 1, parts)))
        names = list(dict.fromkeys(", ".join(title[common:]) for title in titles))
        return self.labels["versions_in_stock"].format(names=self.list_names(names))

    def compared_with(self, others: list[Product]) -> str:
        """'Compared with: “Corded drill”, “Cordless drill 18V”' for the first product of a ranking.

        others: the rest of the ranking, in its order, so the nearest price comes first.
        """
        return self.labels["compared_with"].format(names=self.list_names([other.title for other in others]))

    def list_names(self, names: list[str]) -> str:
        """'“Mug”, 2 × “Cup” and 12 more', in the order given: a full list is too long for a card.

        The first name is always there, however long. Each product counts, also when several have the same name.
        """
        counts = Counter(names)
        fit = sum(length <= ROOM for length in itertools.accumulate(len(name) + 6 for name in counts)) or 1
        shown = list(counts.items())[:fit]
        quoted = [(self.labels["name"].format(name=name), count) for name, count in shown]
        written = ", ".join(f"{count} × {name}" if count > 1 else name for name, count in quoted)
        more = len(names) - sum(count for _, count in shown)
        if not more:
            return written
        return self.labels["1 more name" if more == 1 else "more_names"].format(names=written, count=more)

    def price_answer(self, product: Product, price: Decimal, question: str) -> str:
        """'The price of “Corded drill” is 64,83 €, less than the 99,00 € of your question.'

        It answers neither yes nor no, so it is true also when the amount is a budget. Nothing when it is not sure that
        the amount can be compared with this price.
        """
        asked = self.amount_in(question, product)
        if asked is None:
            return ""
        label = "price" if asked == price else "price_above" if price > asked else "price_below"
        return self.labels[label].format(
            title=product.title, price=self.write_price(price), asked=self.write_price(asked)
        )

    def amount_in(self, question: str, product: Product) -> Decimal | None:
        """The only amount of the question, in the currency of the shop and with VAT, like the price of this product."""
        found = only_amount(question, f"{product.name} {product.description}")
        if not found or WITHOUT_TAX.search(question):
            return None
        number, around = found
        # "$" may stand for the dollars of many countries: the file of products can tell which.
        ours = currencies_in(self.settings["price_example"]).intersection(*map(currencies_in, product.currencies))
        if not ours or not ours <= currencies_in(around):
            return None
        try:
            return to_price(number, "the question")
        except ValueError:  # "1,299 €" may be one euro thirty
            return None

    def ranking_label(self, order: str, count: int, max_price: float | None, in_stock: bool) -> str:
        """'Cheapest of the 3 products compared (up to 100,00 €, in stock)'.

        It holds only what the program did. The words of the search come from the AI, and no safety check reads this
        label: "nut-free bar" above a nut bar can hurt. A category would say that all of it was compared.
        """
        limits = [
            self.labels["budget"].format(price=self.write_price(max_price)) if max_price else "",
            self.labels["only_in_stock"] if in_stock else "",
        ]
        written = ", ".join(filter(None, limits))
        return self.labels[order].format(count=count) + (f" ({written})" if written else "")

    def total_label(self, products: list[Product]) -> str:
        """'2 × Corded drill + 1 × Drill bits = 139,27 €': the customer can see what was added up."""
        prices = [product.price for product in products if product.price is not None]
        if self.prices_are_old() or not products or len(prices) < len(products):
            return ""
        lines = {p.id: f"{sum(p.id == other.id for other in products)} × {p.title}" for p in products}
        return f"{' + '.join(lines.values())} = {self.write_price(sum(prices))}"

    def delay(self, days: int | str) -> str:
        return self.labels["1 day"] if days == 1 else self.labels["days"].format(days=days)

    def carrier_label(self, option: dict[str, Any]) -> str:
        """'Courier (postcodes that start with 75)': the customer sees if it is for him, and gives no postcode."""
        if "postcodes" not in option:
            return option["carrier"]
        return f"{option['carrier']} ({self.labels['area'].format(postcodes=', '.join(option['postcodes']))})"

    def link(self, product: Product) -> str:
        """Tag the links, so that the shop's own analytics can tell which sales came from the assistant."""
        tags = self.settings.get("link_tags", "")
        if not product.link or not tags:
            return product.link
        address, mark, variant = product.link.partition("#")
        address, _, query = address.partition("?")
        tagged = {query_name(piece) for piece in tags.split("&") if piece}
        # The other parameters stay as written: order, repeats, empty values, percent-encoding.
        kept = [piece for piece in query.split("&") if query_name(piece) not in tagged] if query else []
        return address + "?" + "&".join([*kept, tags]) + mark + variant

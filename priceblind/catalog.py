"""Read a product feed and search it.

The column names are those of Google Shopping feeds, because most shops already have one. We add one: `price_is_from`.
Any other column of the file (purchase price, margin, supplier...) is never loaded.
"""

import csv
import html
import io
import itertools
import json
import logging
import os
import re
import sqlite3
import threading
import time
import xml.etree.ElementTree as ElementTree
from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal

DETAILS = ("brand", "mpn", "color", "size", "material")  # added to the description, so they can be searched
AVAILABILITY = ("in_stock", "out_of_stock", "preorder", "backorder")
csv.field_size_limit(10**7)
SMALL_WORDS = set(
    "a an and at by for from in of on or that the to with "  # noqa: SIM905 (a list would take forty lines)
    "au aux avec dans de des du en et la le les ou par pour sans sur un une".split()
)

log = logging.getLogger(__name__)


@dataclass
class Product:
    id: str
    title: str
    description: str
    category: str
    availability: str
    link: str
    image: str
    group: str
    regular_price: Decimal | None
    sale_price: Decimal | None
    sale_dates: tuple[datetime, datetime] | None
    price_is_from: bool  # the lowest price of several versions
    currencies: set[str]  # as written in the file

    @property
    def price(self) -> Decimal | None:
        """The price right now. A sale starts and stops by itself, even if the feed is not refreshed."""
        if self.sale_price is None:
            return self.regular_price
        if self.sale_dates and not self.sale_dates[0] <= datetime.now(UTC) <= self.sale_dates[1]:
            return self.regular_price
        return self.sale_price


# --- Reading the file ---


def read_rows(path: str) -> list[dict[str, str]]:
    """Return the products of a feed as dictionaries, whatever the file type."""
    extension = os.path.splitext(path)[1].lower()
    if extension == ".xml":
        return read_xml(path)
    if extension == ".tsv":
        return read_mysql_export(path)
    if extension in (".csv", ".txt"):
        return read_csv(path)
    raise ValueError(f"{path}: expected a .csv, .tsv, .txt or .xml file")


def read_xml(path: str) -> list[dict[str, str]]:
    """RSS or Atom feed: one <item> or <entry> per product."""
    rows = []
    for _, element in ElementTree.iterparse(path):
        if local_name(element) in ("item", "entry"):
            rows.append({local_name(child): child.text or child.get("href") or "" for child in element})
            element.clear()
    return rows


def local_name(element: ElementTree.Element) -> str:
    return element.tag.rpartition("}")[2]


def read_csv(path: str) -> list[dict[str, str]]:
    with open(path, "rb") as file:
        content = file.read()
    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = content.decode("cp1252")  # what Excel writes on many Windows computers
        if re.search("Ã[©¨ª«®´¹»§€\u00a0]", text):  # "CafÃ©"
            raise ValueError(f"{path}: damaged UTF-8 text, probably a letter cut in two") from None
    refuse_if_cut(path, text)
    separator = max("\t;,", key=text.partition("\n")[0].count)
    rows = list(csv.DictReader(io.StringIO(text, newline=""), delimiter=separator, strict=True))
    if separator == "\t" and any("\t" in str(value) for row in rows for value in row.values()):
        raise ValueError(f"{path}: a tab inside a value, a quote may be missing")
    return rows


def refuse_if_cut(path: str, text: str) -> None:
    """2089.37 cut after three characters is a valid price: 208."""
    if not text.endswith("\n"):
        raise ValueError(
            f"{path}: no line break at the end, the export may be cut. If the file is complete, add one: echo >> FILE"
        )


def read_mysql_export(path: str) -> list[dict[str, str]]:
    r"""What `mysql --batch` writes: tabs between columns, \n and \t inside them, NULL for nothing."""
    escapes = {"\\n": "\n", "\\t": "\t", "\\0": "", "\\\\": "\\"}

    def decode(value: str) -> str:
        return "" if value == "NULL" else re.sub(r"\\[nt0\\]", lambda match: escapes[match[0]], value)

    with open(path, encoding="utf-8-sig", newline="\n") as file:
        content = file.read()
    refuse_if_cut(path, content)
    lines = [line.rstrip("\r").split("\t") for line in content.split("\n") if line.strip()]
    return [dict(itertools.zip_longest(lines[0], map(decode, line))) for line in lines[1:]]


def to_price(text: str, where: str) -> Decimal | None:
    """'15.00 EUR', '15,00' or '1 299,00 €' -> Decimal. An unclear price is refused, never guessed."""
    if not text:
        return None
    text = re.sub(r"(?<=\d)[ \u00a0\u202f](?=\d{3}(?!\d))", "", text)
    match = re.fullmatch(r"(\d+(?:[.,]\d{1,2}|\.\d\d00+)?)\s*(?:[A-Z]{3}|€|\$|£)?", text)
    if not match:  # '1,299' could be one euro thirty or one thousand three hundred
        raise ValueError(f"{where}: cannot read the price {text!r}. Write it like 1299.90")
    price = Decimal(match[1].replace(",", "."))
    return price or None  # a price of zero is almost always a mistake: shown as "on request"


def to_dates(text: str, where: str) -> tuple[datetime, datetime] | None:
    """'2026-01-01T00:00+0100/2026-01-31T23:59+0100' -> (start, end)"""
    if not text:
        return None
    try:
        start, end = (part.strip() for part in text.split("/"))
        if len(end) == 10:
            end += "T23:59:59"  # a sale until the 31st includes the 31st
        # astimezone: without an offset, it is the clock of this server
        return datetime.fromisoformat(start).astimezone(), datetime.fromisoformat(end).astimezone()
    except ValueError:
        raise ValueError(
            f"{where}: cannot read the sale dates {text!r}. Write them like 2026-01-01/2026-01-31"
        ) from None


def plain(text: str) -> str:
    """Shops often store HTML: keep the words only."""
    return " ".join(html.unescape(re.sub(r"<[a-zA-Z/!][^>]*>", " ", html.unescape(text))).split())


def to_product(row: dict[str, str], number: int) -> Product:
    if None in row or None in row.values():
        raise ValueError(f"product {number}: too many or too few columns, the line may be cut")
    row = {name.strip().lower().replace(" ", "_"): value.strip() for name, value in row.items()}
    where = f"product {number} ({row.get('id') or 'no id'})"
    if not row.get("id") or not row.get("title"):
        raise ValueError(f"{where}: 'id' and 'title' are required")
    if "\n" in row["title"]:
        raise ValueError(f"{where}: line break in the title, a quote may be missing")
    title = plain(row["title"])
    for name in ("color", "size", "material"):  # three cards called "Work gloves" would not help anyone
        if row.get(name) and not re.search(rf"(?<!\w){re.escape(plain(row[name]))}(?!\w)", title, re.IGNORECASE):
            title += f", {plain(row[name])}"
    details = [f"{name.capitalize()}: {plain(row[name])}." for name in DETAILS if row.get(name)]
    availability = row.get("availability", "").lower().replace(" ", "_")
    return Product(
        id=row["id"],
        title=title,
        description=" ".join([plain(row.get("description", "")), *details]).strip(),
        category=plain(row.get("product_type") or row.get("google_product_category") or ""),
        availability=availability if availability in AVAILABILITY else "",
        link=row.get("link", ""),
        image=row.get("image_link", ""),
        group=row.get("item_group_id") or row["id"],
        regular_price=to_price(row.get("price", ""), where),
        sale_price=to_price(row.get("sale_price", ""), where),
        sale_dates=to_dates(row.get("sale_price_effective_date", ""), where),
        price_is_from=row.get("price_is_from", "").lower() not in ("", "no", "non", "n", "false", "faux", "0"),
        currencies=set(re.findall(r"[A-Z]{3}|[€$£]", row.get("price", "") + row.get("sale_price", ""))),
    )


def load(path: str) -> tuple[dict[str, Product], list[str]]:
    """Return (products, problems). A few bad lines are left out and reported; more than one in ten means a bad file."""
    products: dict[str, Product] = {}
    problems: list[str] = []
    rows = [row for row in read_rows(path) if any(row.values())]
    for number, row in enumerate(rows, start=1):
        try:
            product = to_product(row, number)
            if product.id in products:
                raise ValueError(f"product {number} ({product.id}): this id appears more than once")
            products[product.id] = product
        except ValueError as error:
            problems.append(str(error))
    if not products or len(problems) > len(rows) / 10:
        raise ValueError(f"{path}: {len(problems)} bad lines out of {len(rows)}. {' / '.join(problems[:3])}")
    currencies = {currency for product in products.values() for currency in product.currencies}
    if len(currencies) > 1:
        raise ValueError(f"{path}: prices in several currencies ({', '.join(sorted(currencies))})")
    return products, problems


# --- Searching ---


class Catalog:
    def __init__(self, path: str) -> None:
        self.path = path
        self.lock = threading.Lock()  # the products and their index are replaced together, never during a search
        self.loading = threading.Lock()  # one thread loads the new file, the others go on with the previous one
        self.modified: float | None = None
        self.products: dict[str, Product] = {}
        self.last_error = ""
        self.refresh()

    def refresh(self) -> None:
        """Load the file again when it has been replaced. The previous one stays if the new one is broken or missing."""
        if not self.loading.acquire(blocking=False):
            return
        try:
            modified = os.path.getmtime(self.path)
            if modified != self.modified:
                self.modified = modified  # noted first: a broken file is read only once
                self.replace(modified)
        except (ValueError, OSError, csv.Error, ElementTree.ParseError) as error:
            if not self.products:
                raise
            if str(error) != self.last_error:  # say it once, not at every search
                self.last_error = str(error)
                log.warning("New catalogue ignored, the previous one stays: %s", error)
        finally:
            self.loading.release()

    def replace(self, modified: float) -> None:
        """The long part comes first, without the lock: the searches go on meanwhile."""
        products, problems = load(self.path)
        if problems:
            log.warning("%s: %d line(s) left out. %s", self.path, len(problems), problems[0])
        index = make_index(products.values())
        group_sizes = Counter(p.group for p in products.values())
        with self.lock:
            self.products, self.problems, self.index = products, problems, index
            self.group_sizes, self.loaded, self.last_error = group_sizes, modified, ""

    def age_in_hours(self) -> float:
        return (time.time() - self.loaded) / 3600

    def categories(self) -> list[str]:
        """Most common categories first."""
        return [name for name, _ in Counter(p.category for p in self.products.values() if p.category).most_common()]

    def variants(self, product: Product) -> list[Product]:
        return [other for other in self.products.values() if other.group == product.group]

    def search(
        self,
        words: str = "",
        category: str = "",
        max_price: float | None = None,
        in_stock: bool = False,
        order: str = "best_match",
    ) -> tuple[list[Product], bool]:
        """Return (products, exact). `exact` is False when these are only the nearest products, not what was asked."""
        terms = important_words(words)
        self.refresh()
        with self.lock:
            found = self._match(terms, " OR ") if terms else list(self.products.values())
            complete = self._match(terms, " AND ") if terms else found
        exact = bool(complete)
        best = complete or found
        in_category = [p for p in best if category.lower() in p.category.lower()]
        if order != "best_match" and terms and best:
            # The cheapest result for "grinder" would be a pack of grinder cleaning tablets. So, when sorting by price,
            # keep the products that have every word, in the category that was asked or else in that of the best match.
            found = in_category if category and in_category else [p for p in best if p.category == best[0].category]
        elif category and in_category:
            found = [p for p in found if category.lower() in p.category.lower()]
        elif category:
            # A wrong category, or words in another language than the catalogue, must not make the shop look empty.
            exact = exact and bool(terms)
            found = found or [p for p in self.products.values() if category.lower() in p.category.lower()]

        products = [
            p
            for p in found
            if (not max_price or (p.price is not None and p.price <= Decimal(str(max_price))))
            and (not in_stock or p.availability in ("in_stock", ""))
        ]
        if exact and terms and not {p.id for p in products} & {p.id for p in complete}:
            # What was asked exists, but beyond the budget or out of stock: do not pass off something else.
            products = []
        if order != "best_match":
            priced = [p for p in products if p.price is not None]
            priced.sort(key=lambda p: p.price or 0, reverse=order == "dearest_first")
            products = priced or products
        one_per_group: dict[str, Product] = {}
        for product in products:
            one_per_group.setdefault(product.group, product)
        return list(one_per_group.values()), exact

    def named_in(self, text: str) -> list[Product]:
        """Products that the text names: three words of the title, or two if one of them is rare in the shop.
        "Espresso grinder" is a kind of product, not a name."""
        words = important_words(text)
        self.refresh()
        named: dict[str, Product] = {}
        with self.lock:
            for candidate in self._match(words, " OR ", "title")[:10] if words else []:
                title = {word.rstrip("s") for word in important_words(candidate.title)}
                common = [word for word in words if word.rstrip("s") in title]
                if len(common) < 2:
                    continue
                rarest = min(len({p.group for p in self._match([word], "", "title")}) for word in common)
                same_words = self._match(common, " AND ", "title")
                if (rarest <= 2 or len(common) > 2) and len({p.group for p in same_words}) <= 2:
                    named.update({product.id: product for product in same_words})
        return list(named.values())[:3]

    def _match(self, words: list[str], operator: str, columns: str = "title category description") -> list[Product]:
        """Best match first. A word in the title counts five times more than in the description."""
        expression = f"{{{columns}}} : (" + operator.join(f'"{word}"' for word in words) + ")"
        best_first = "SELECT id FROM products WHERE products MATCH ? ORDER BY bm25(products, 0, 5, 3, 1)"
        # All the ids come in one row. Row by row, each one would wait for its turn while a thread loads a new file.
        row = self.index.execute(f"SELECT json_group_array(id) FROM ({best_first})", [expression]).fetchone()
        return [self.products[product_id] for product_id in json.loads(row[0])]


def make_index(products: Iterable[Product]) -> sqlite3.Connection:
    index = sqlite3.connect(":memory:", check_same_thread=False)
    index.execute(
        "CREATE VIRTUAL TABLE products USING fts5(id UNINDEXED, title, category, description,"
        " tokenize='porter unicode61 remove_diacritics 2')"
    )
    index.executemany(
        "INSERT INTO products VALUES (?, ?, ?, ?)",
        [(p.id, spaced(p.title), p.category, spaced(p.description)) for p in products],
    )
    return index


def important_words(text: str) -> list[str]:
    text = re.sub(r"\b(?:l|d|j|qu|n|s|c|m)['’]", " ", spaced(text).lower())  # l'aspirateur
    return list(dict.fromkeys(word for word in re.findall(r"\w+", text) if word not in SMALL_WORDS))


def spaced(text: str) -> str:
    """ "58mm" and "58 mm" must find each other."""
    return re.sub(r"(?<![^\W\d])(\d+)(mm|cm|ml|cl|kg|g|l|m|w|v|ah|bar|inch|in)\b", r"\1 \2", text, flags=re.IGNORECASE)

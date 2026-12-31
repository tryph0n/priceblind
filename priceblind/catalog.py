"""Read a product feed and search it.

The column names are those of Google Shopping feeds, because most shops already have one. We add one: `price_is_from`.
Any other column of the file (purchase price, margin, supplier...) is never loaded.
"""

import csv
import functools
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
from typing import Any, NamedTuple
from xml.sax.saxutils import quoteattr

from priceblind.addresses import without_addresses
from priceblind.barcode import find_barcodes, normal_form
from priceblind.safety import SAFETY_COLUMN, SafetyText, as_valid_csv, read_safety_texts
from priceblind.visible import visible

DETAILS = ("brand", "mpn", "color", "size", "material")  # added to the description, so they can be searched
COLUMNS = (
    "id",
    "title",
    "description",
    "product_type",
    "google_product_category",  # when there is no product_type
    "price",
    "sale_price",
    "sale_price_effective_date",
    "price_is_from",
    "availability",
    "link",
    "image_link",
    "item_group_id",
    "gtin",
    *DETAILS,
    SAFETY_COLUMN,
)
AVAILABILITY = ("in_stock", "out_of_stock", "preorder", "backorder")
DOLLARS = set(  # written with $, also as R$, C$ or T$ (Unicode CLDR 49)
    "USD ARS AUD BBD BMD BND BRL BSD BZD CAD CLP COP CUP DOP FJD GYD HKD JMD KYD LRD MXN NAD NIO NZD SBD SGD "  # noqa: SIM905
    "SRD TOP TTD TWD UYU XCD".split()
)
CODES = "|".join(DOLLARS | {"EUR", "GBP", "CHF"})
SIGNS = {  # the first one found in a text gives its currency
    "€": {"EUR"},
    "£": {"GBP"},
    r"(?<![A-Z])US\s*\$|\$\s*US(?![A-Z])": {"USD"},
    r"(?<![A-Z])CA\s*\$|\$\s*CA(?![A-Z])": {"CAD"},
    r"(?<![A-Z])A\$": {"AUD"},
    r"(?<![A-Z])C\$": {"CAD", "NIO"},
    r"\$|DOLLAR": DOLLARS,
    "EURO": {"EUR"},  # last: "$10, delivery in Europe"
}
# No other word next to a number: "15.00 NET" is a price without tax, and "DES 4000" means "from 4000".
CURRENCY = rf"(?:[€$£]|{CODES})"
NUMBER = (  # with both signs, the last one can only be the decimal point: '1,299.00', '1.299,00'
    r"(\d+(?:[.,]\d{1,2}|\.\d\d00+)?|\d{1,3}(?:(?:,\d{3})+\.|(?:\.\d{3})+,)\d{1,2})"
)
PRICE = re.compile(rf"(?:{NUMBER}\s*{CURRENCY}?|{CURRENCY}\s*{NUMBER})(?:\s*TTC)?")  # TTC: tax included, in French
csv.field_size_limit(10**7)
SMALL_WORDS = set(
    "a an and at by for from in of on or that the to with "  # noqa: SIM905 (a list would take forty lines)
    "au aux avec dans de des du en et la le les ou par pour sans sur un une".split()
)

# No search can leave out a product, and the AI must know it. The search ignores "sans", a small word, and looks for the
# others in the text of the products.
NEGATIONS = {"sans", "zéro", "non", "without", "zero", "free", "no", "not"}

# l'aspirateur, men's, I'm, L'Équipe: the letter next to the apostrophe is neither a word to search for nor a size
CONTRACTION = re.compile(r"\b(?:(?:l|d|j|qu|n|s|c|m)['’]|['’](?:s|m|d|t|ll|re|ve)\b)", re.IGNORECASE)

log = logging.getLogger(__name__)


def is_web_link(link: str) -> bool:
    """Does the chat box make a link of this address? Not of "shop.example/p1"."""
    return link.startswith(("https://", "http://", "//"))


@dataclass
class Product:
    id: str
    title: str  # for the screen, as the merchant wrote it. The program and the AI read `name`
    description: str  # no screen shows it, nor the category: see `to_read`
    category: str
    availability: str  # one of the four above, "" when the file says nothing, "unknown" when it says something else
    stock: str  # the availability, as written in the file
    link: str
    image: str
    group: str
    has_own_group: bool  # the file gives no item_group_id: its id stands for it
    regular_price: Decimal | None
    sale_price: Decimal | None
    sale_dates: tuple[datetime, datetime] | None
    price_is_from: bool  # the lowest price of several versions
    currencies: set[str]  # as written in the file
    safety_texts: list[SafetyText]  # for the customer only: neither the search nor the AI reads them
    has_empty_safety_text: bool  # a type and no text: the text was lost before this file
    gtin: str  # the barcode as `barcode.normal_form` writes it, "" when the file gives none or one that is no GTIN
    bad_gtin: str  # the `gtin` of the file when it is no barcode: no number, a length or a check digit that no GTIN has

    @functools.cached_property  # a total reads the names of the whole shop
    def name(self) -> str:
        """The title without the characters that show nothing."""
        return without_invisible(self.title)

    @property
    def sale_is_wrong(self) -> bool:
        """A sale price needs a normal price above it. Google: "The product sale price should be less than the price
        for the product" (https://support.google.com/merchants/answer/6324471)."""
        return self.sale_price is not None and (self.regular_price is None or self.sale_price > self.regular_price)

    @property
    def has_web_link(self) -> bool:
        """The chat box makes a link of it, as `isWeb` of chat.js says: not of "shop.example/p1"."""
        return is_web_link(self.link)

    @property
    def sellable(self) -> bool:
        """Can be delivered now: an empty availability counts as in stock."""
        return self.availability in ("in_stock", "")

    @property
    def price(self) -> Decimal | None:
        """The price right now. A sale starts and stops by itself, even if the feed is not refreshed."""
        if self.sale_price is None or self.sale_is_wrong:
            return self.regular_price
        if self.sale_dates and not self.sale_dates[0] <= datetime.now(UTC) <= self.sale_dates[1]:
            return self.regular_price
        return self.sale_price


# One product, see `to_row`, and True when a safety text ends its line: a line break without quotes can have cut it.
Row = tuple[dict[str, Any], bool]


def read_rows(path: str) -> list[Row]:
    """Return the products of a feed as dictionaries, whatever the file type: see `to_row`."""
    if not os.path.getsize(path):  # not a file that was cut: there is nothing in it
        return []
    extension = os.path.splitext(path)[1].lower()
    if extension == ".xml":
        return [(row, False) for row in read_xml(path)]
    if extension not in (".csv", ".tsv", ".txt"):
        raise ValueError(f"{path}: expected a .csv, .tsv, .txt or .xml file")
    text = read_text(path)
    # `mysql --batch` never writes a quote before the first name. The feed modules that use quotes put them there too.
    if extension == ".tsv" and not text.startswith('"'):
        return read_mysql_export(path, text)
    return read_csv(path, text)


def read_xml(path: str) -> list[dict[str, Any]]:
    """RSS or Atom feed: one <item> or <entry> per product."""
    rows = []
    try:
        for _, element in ElementTree.iterparse(path):
            if local_name(element) in ("item", "entry"):
                rows.append(to_row((local_name(child), text_of(child)) for child in element))
                element.clear()
    except ElementTree.ParseError as error:
        raise ValueError(f"{path}: broken XML, {error}. The export may be cut, or hold & instead of &amp;") from None
    except RecursionError:  # `inner` calls itself for each level
        raise ValueError(f"{path}: a text has too many tags inside each other") from None
    return rows


def local_name(element: ElementTree.Element) -> str:
    return element.tag.rpartition("}")[2]


def text_of(element: ElementTree.Element) -> str | tuple[str, str]:
    """The text of an element. For a safety text with a type, both: written into one text, a type can lose its signs."""
    name = column_name(local_name(element))
    if name == "description":
        return inner(element)
    if name != SAFETY_COLUMN:
        return element.text or element.get("href") or ""
    type, text = "", element.text or ""
    for child in element:  # <g:notice_type> and <g:notice_message>, or the tags of a text that is alone
        if column_name(local_name(child)) == "notice_type":
            type = inner(child)
        else:
            text += inner(child) if column_name(local_name(child)) == "notice_message" else with_tags(child)
        text += child.tail or ""
    return (type, text) if type.strip() else text


def inner(element: ElementTree.Element) -> str:
    """The text of an element, with the HTML tags that the feed did not escape."""
    return (element.text or "") + "".join(with_tags(child) + (child.tail or "") for child in element)


def with_tags(element: ElementTree.Element) -> str:
    name = local_name(element)
    attributes = "".join(f" {key.rpartition('}')[2]}={quoteattr(value)}" for key, value in element.items())
    return f"<{name}{attributes}>{inner(element)}</{name}>"


def to_row(cells: Iterable[tuple[str | None, str | tuple[str, str] | None]]) -> dict[str, Any]:
    """The cells of one product, with the names of COLUMNS.

    All are texts, except SAFETY_COLUMN: a product can have several, so it is a list of those that hold something. None
    as a name or as a value: the line has more cells than the file has columns, or fewer.
    """
    row: dict[Any, Any] = {}
    for written, value in cells:
        name = None if written is None else column_name(written)
        if name != SAFETY_COLUMN:
            row[name] = value
        elif value is None:  # a line too short: it keeps the texts that it has, so it is not taken for an empty line
            row[None] = None
        else:
            row[name] = [*row.get(name, []), *([value] if "".join(value).strip() else [])]
    return row


def read_text(path: str) -> str:
    with open(path, "rb") as file:
        content = file.read()
    try:
        # The first two bytes announce UTF-16: it is what Excel writes under the name "Unicode text".
        text = content.decode("utf-16" if content[:2] in (b"\xff\xfe", b"\xfe\xff") else "utf-8-sig")
    except UnicodeDecodeError:
        text = content.decode("cp1252", errors="replace")  # what Excel writes on many Windows computers
        if re.search("Ã[©¨ª«®´¹»§€\u00a0]|[\ufffd\0]", text):  # "CafÃ©", a letter of no Windows file, a binary file
            raise ValueError(
                f"{path}: damaged letters, or not a text file. Save it again in the format CSV UTF-8"
            ) from None
    refuse_if_cut(path, text)
    return text


def read_csv(path: str, text: str) -> list[Row]:
    header = text.partition("\n")[0]
    separator = max("\t;,", key=header.count)
    if SAFETY_COLUMN in column_name(header):
        text = as_valid_csv(path, text, separator)
    reader = csv.reader(io.StringIO(text, newline=""), delimiter=separator, strict=True)
    lines: list[list[str]] = []
    read = 0  # the lines of the file before the row that is being read
    try:
        for line in reader:
            lines.append(line)
            if column := swallows_a_product(lines[0], line, separator):
                raise ValueError(
                    f"{path}, line {read + 1}: the value of {column!r} seems to hold the start of another product, its"
                    " closing quote may be missing. If this text is complete, add a line break at its end"
                )
            read = reader.line_num
    except csv.Error as error:  # the reader sees a missing quote only at the next one, or at the end of the file
        raise ValueError(
            f"{path}, line {read + 1}: {error}. Inside a value between quotes, a quote is written twice"
        ) from None
    names, *lines = lines
    refuse_if_repeated(path, names)
    lines = [line for line in lines if line]
    if separator == "\t" and any("\t" in cell for line in lines for cell in line):
        raise ValueError(f"{path}: a tab inside a value, a quote may be missing")
    return to_rows(names, lines)


def swallows_a_product(names: list[str], line: list[str], separator: str) -> str:
    """The column whose value holds the start of another product, or "".

    When a closing quote is missing, the next lone quote, like that of Lid 12", closes the value. For RFC 4180, the file
    is then valid, and a purchase price can be a part of a description. Such a value ends with the first cells of a
    product, after a line that ends with the last cells of another one. The lines of a table of sizes can have as many
    separators, so one of these cells must also be something that such a table does not hold.
    """
    for place, value in enumerate(line):
        if "\n" not in value:
            continue
        *_, before, last = value.split("\n")
        first = last.split(separator)
        rest = before.rstrip("\r").rsplit(separator, len(names) - len(first))[1:]
        if len(first) != place + 1 or len(first) + len(rest) != len(names):
            continue
        if any(is_unmistakable(column_name(name), cell) for name, cell in zip(names, first + rest, strict=True)):
            return column_name(names[place])
    return ""


def is_unmistakable(name: str, cell: str) -> bool:
    """A price with decimals or its currency, a stock status or an address, in its column. "38" can be a size."""
    if name in ("price", "sale_price"):
        return bool(match_price(cell) and re.search(rf"[.,]\d|{CURRENCY}", cell))
    if name == "availability":
        return cell.lower().replace(" ", "_") in AVAILABILITY
    return name in ("link", "image_link") and cell.startswith(("https://", "http://"))


def to_rows(names: list[str], lines: list[list[str]]) -> list[Row]:
    is_last = bool(names) and column_name(names[-1]) == SAFETY_COLUMN
    return [(to_row(itertools.zip_longest(names, line)), is_last and bool(line[-1].strip())) for line in lines]


def refuse_if_cut(path: str, text: str) -> None:
    """2089.37 cut after three characters is a valid price: 208."""
    if not text.endswith("\n"):
        raise ValueError(
            f"{path}: no line break at the end, the export may be cut. If the file is complete, add one: echo >> FILE"
        )


def refuse_if_repeated(path: str, names: Iterable[str]) -> None:
    """With two columns 'price', nothing says which one is right. Google asks for one column for each safety text."""
    for name, count in Counter(map(column_name, names)).items():
        if count > 1 and name in COLUMNS and name != SAFETY_COLUMN:
            raise ValueError(f"{path}: {count} columns are called {name!r}. Keep only the right one")


def read_mysql_export(path: str, text: str) -> list[Row]:
    r"""What `mysql --batch` writes: tabs between columns, \n and \t inside them, NULL for nothing."""
    escapes = {"\\n": "\n", "\\t": "\t", "\\0": "", "\\\\": "\\"}

    def decode(value: str) -> str:
        return "" if value == "NULL" else re.sub(r"\\[nt0\\]", lambda match: escapes[match[0]], value)

    lines = [line.rstrip("\r").split("\t") for line in text.split("\n") if line.strip()]
    names = lines[0] if lines else []
    refuse_if_repeated(path, names)
    return to_rows(names, [[decode(value) for value in line] for line in lines[1:]])


def match_price(text: str) -> re.Match[str] | None:
    return PRICE.fullmatch(re.sub(r"(?<=\d)[ \u00a0\u202f](?=\d{3}(?!\d))", "", text))


def to_price(text: str, where: str) -> Decimal | None:
    """'15.00 EUR', '€15,00', '1 299,00 €' or '1,299.00' -> Decimal. An unclear price is refused, never guessed."""
    if not text:
        return None
    match = match_price(text)
    if not match:  # '1,299' could be one euro thirty or one thousand three hundred
        raise ValueError(
            f"{where}: cannot read the price {text!r}. Write the final price like 1299.90, in €, $, £ or CHF"
        )
    price = Decimal(re.sub(r"[.,](?=.*[.,])", "", match[1] or match[2]).replace(",", "."))
    return price or None  # a price of zero is almost always a mistake: shown as "on request"


def to_dates(text: str, where: str) -> tuple[datetime, datetime] | None:
    """'2026-01-01T00:00+0100/2026-01-31T23:59+0100' -> (start, end)"""
    if not text:
        return None
    try:
        start, end = (part.strip() for part in text.split("/"))
        if len(end) == 10:
            end += "T23:59:59"  # a sale until the 31st includes the 31st
        return in_utc_by_default(start), in_utc_by_default(end)
    except ValueError:
        raise ValueError(
            f"{where}: cannot read the sale dates {text!r}. Write them like 2026-01-01/2026-01-31"
        ) from None


def in_utc_by_default(date: str) -> datetime:
    """The specification of Google feeds: "If you don't include a timezone, we default to the UTC timezone"
    (https://support.google.com/merchants/answer/6324460)."""
    parsed = datetime.fromisoformat(date)
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=UTC)


# The shortcodes of WordPress page builders (WPBakery, Divi, Avada...): [vc_row css="..."], [/vc_row], [et_pb_text /].
# What tells a code from normal text such as "[2 pieces]" or "[optional]": an underscore in its name, the "/" of a
# closing code, or a value between quotes, which WordPress can turn into ”6″ or, in French, into » 6″. So a bare "[row]"
# stays. A code holds no square bracket (https://developer.wordpress.org/apis/shortcode/). The text between an opening
# and a closing code is the content of the page: it stays.
SHORTCODE = re.compile(r"""\[(?=/|[a-z][a-z0-9]*_|[^\[\]]*=\s?["'“”‘’«»])/?[a-z][\w-]*(?:\s[^\[\]]*)?/?\]""")
HIDDEN_TEXT = re.compile(r"<(style|script)\b[^>]*>.*?(?:</\1\s*>|\Z)", re.DOTALL | re.IGNORECASE)  # code, not words


def plain(text: str) -> str:
    """Shops often store HTML or page builder codes: keep the words only."""
    # The codes go first, because a bracket in a value is written &#91;. Then those that were themselves escaped.
    text = SHORTCODE.sub(" ", HIDDEN_TEXT.sub(" ", html.unescape(SHORTCODE.sub(" ", text))))
    return " ".join(html.unescape(re.sub(r"<[a-zA-Z/!][^>]*>", " ", text)).split())


def without_invisible(text: str) -> str:
    """Without the characters that show nothing, nor the second space that one of them can leave."""
    return " ".join(visible(text).split())


def to_read(text: str) -> str:
    """A description or a category, which no screen shows, as the search and the AI read it.

    It is the same text for both: the AI gives back a category that it read, and the search must find its products.
    It holds no web or e-mail address: an AI that never read one does not repeat it.
    """
    return without_invisible(without_addresses(visible(plain(text))))


def currencies_in(text: str) -> set[str]:
    """'1 234,56 euros' -> {'EUR'}, '$10 CAD' or 'CA$10' -> {'CAD'}, but '$10' may stand for USD, CAD, AUD..."""
    text = text.upper()
    codes = re.findall(rf"(?<![A-Z])(?:{CODES})(?![A-Z])", text)  # whole words: "dollARS" is not ARS
    if codes and not re.search("[€£]", text):  # "€10 per cup" is not in CUP
        return set(codes)
    return next((meant for sign, meant in SIGNS.items() if re.search(sign, text)), set())


def column_name(name: str) -> str:
    return name.strip().lower().replace(" ", "_")


def to_product(row: dict[str, Any], number: int) -> Product:
    if None in row or None in row.values():
        raise ValueError(f"product {number}: too many or too few columns, the line may be cut")
    notices = row.get(SAFETY_COLUMN, [])
    row = {name: value.strip() for name, value in row.items() if name in COLUMNS and name != SAFETY_COLUMN}
    where = f"product {number} ({row.get('id') or 'no id'})"
    title = plain(row.get("title", ""))
    if not row.get("id") or not without_invisible(title):
        raise ValueError(f"{where}: 'id' and 'title' are required")
    if "\n" in row["title"]:
        raise ValueError(f"{where}: line break in the title, a quote may be missing")
    for name in ("color", "size", "material"):  # three cards called "Work gloves" would not help anyone
        # Compared without the letters of a contraction: the "s" of "Men's" and the "L" of "L'Équipe" are not a size.
        value = plain(row.get(name, ""))
        written = re.escape(CONTRACTION.sub(" ", value))
        if value and not re.search(rf"(?<!\w){written}(?!\w)", CONTRACTION.sub(" ", title), re.IGNORECASE):
            title += f", {value}"
    details = [f"{name.capitalize()}: {to_read(row[name])}." for name in DETAILS if row.get(name)]
    stock = row.get("availability", "")
    availability = stock.lower().replace(" ", "_")
    try:
        safety_texts = [one for notice in notices for one in read_safety_texts(notice)]
    except ValueError as error:
        raise ValueError(f"{where}: {error}") from None
    return Product(
        id=row["id"],
        title=title,
        description=" ".join([to_read(row.get("description", "")), *details]).strip(),
        category=to_read(row.get("product_type") or row.get("google_product_category") or ""),
        availability=availability if availability in ("", *AVAILABILITY) else "unknown",
        stock=stock,
        link=row.get("link", ""),
        image=row.get("image_link", ""),
        group=row.get("item_group_id") or row["id"],
        has_own_group=not row.get("item_group_id"),
        regular_price=to_price(row.get("price", ""), where),
        sale_price=to_price(row.get("sale_price", ""), where),
        sale_dates=to_dates(row.get("sale_price_effective_date", ""), where),
        price_is_from=row.get("price_is_from", "").lower() not in ("", "no", "non", "n", "false", "faux", "0"),
        currencies=set(re.findall(CURRENCY, row.get("price", "") + row.get("sale_price", ""))),
        safety_texts=[one for one in safety_texts if one.text],
        has_empty_safety_text=any(not one.text for one in safety_texts),
        gtin=(gtin := normal_form(row.get("gtin", ""))),
        bad_gtin="" if gtin else row.get("gtin", ""),
    )


def causes(problems: list[str]) -> list[str]:
    """One text for each different cause, with its count and its first line: "2 x product 5 (A1): ...".

    The product and the quoted value are not part of the cause.
    """
    first: dict[str, str] = {}
    counts: Counter[str] = Counter()
    for problem in problems:
        cause = re.sub(r"^product \d+(?: \(.*?\))?: ", "", problem, flags=re.DOTALL)
        cause = re.sub(r"""(['"]).*?\1""", "...", cause)
        first.setdefault(cause, problem)
        counts[cause] += 1
    return [f"{count} x {first[cause]}" for cause, count in counts.most_common()]


class Feed(NamedTuple):
    """What was read in a file."""

    products: dict[str, Product]
    problems: list[str]  # the lines left out, and why
    columns: list[str]  # all of them, also the ones that the program ignores


def count_with_safety_text(products: Iterable[Product]) -> int:
    return sum(bool(product.safety_texts) for product in products)


def load(path: str) -> Feed:
    """A few bad lines are left out and reported; more than one in ten means a bad file."""
    products: dict[str, Product] = {}
    problems: list[str] = []
    rows = [(row, can_be_cut) for row, can_be_cut in read_rows(path) if any(row.values())]
    columns = [name for name in dict.fromkeys(name for row, _ in rows for name in row) if name]
    if not rows:
        raise ValueError(
            f"{path}: no product found. A table needs one line per product below the names of the columns,"
            " and an XML file one <item> or <entry> per product"
        )
    if not {"id", "title"} <= set(columns):
        raise ValueError(
            f"{path}: the columns 'id' and 'title' are required. Columns found: {', '.join(columns)}."
            " In a table, the first line must hold the names of the columns"
        )
    faulty = 0  # without the right products left out before a faulty line: they say nothing against the file
    before = ""  # the product of the line before, when its safety text can be cut
    for number, (row, can_be_cut) in enumerate(rows, start=1):
        try:
            product = to_product(row, number)
            if product.id in products:
                raise ValueError(f"product {number} ({product.id}): this id appears more than once")
            products[product.id] = product
            before = product.id if can_be_cut else ""
        except ValueError as error:
            if products.pop(before, None):
                problems.append(
                    f"product {number - 1} ({before}): a line break may cut the safety text, because the next line is"
                    " left out too. Correct that line, or write the whole text between quotes"
                )
            problems.append(str(error))
            faulty += 1
    if not products or faulty > len(rows) / 10:
        raise ValueError(f"{path}: {faulty} bad lines out of {len(rows)}. {' / '.join(problems[:3])}")
    currencies = {currency for product in products.values() for currency in product.currencies}
    if currencies and not set.intersection(*map(currencies_in, currencies)):
        raise ValueError(f"{path}: prices in several currencies ({', '.join(sorted(currencies))})")
    return Feed(products, problems, columns)


def category_levels(text: str) -> tuple[str, ...]:
    """The levels of a category as Merchant Center writes them ("Gloves > Winter"), without capitals or spaces."""
    return tuple(level for level in (level.strip() for level in text.casefold().split(">")) if level)


class Categories:
    """The categories of a catalogue, read once at the load, so that a search compares each different one once."""

    def __init__(self, names: Iterable[str] = ()) -> None:
        self.levels = {name: category_levels(name) for name in set(names) if name}
        # Each category and each one above it: "Gloves" exists when only "Gloves > Winter" does.
        self.known = {path[:size] for path in self.levels.values() for size in range(1, len(path) + 1)}

    def named(self, asked: str) -> tuple[set[str], bool]:
        """The categories that the asked one means, and whether the catalogue has it.

        When the catalogue has it, these are it and those under it ("Gloves" and "Gloves > Winter", not "Children's
        gloves"). Else any category that holds the text.
        """
        wanted = category_levels(asked)
        if wanted in self.known:
            return {name for name, path in self.levels.items() if path[: len(wanted)] == wanted}, True
        return {name for name in self.levels if asked.lower() in name.lower()}, False


class Catalog:
    def __init__(self, path: str, price_example: str = "") -> None:
        self.path, self.price_example = path, price_example  # a file in another currency is refused
        self.lock = threading.Lock()  # the products and their index are replaced together, never during a search
        self.loading = threading.Lock()  # one thread loads the new file, the others go on with the previous one
        self.modified: float | None = None
        self.products: dict[str, Product] = {}
        self.category_tree = Categories()
        self.barcodes: dict[str, list[Product]] = {}  # the normal form of each `gtin` -> its products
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
        except (ValueError, OSError) as error:
            if not self.products:
                raise
            if str(error) != self.last_error:  # say it once, not at every search
                self.last_error = str(error)
                log.warning("New catalogue ignored, the previous one stays: %s", error)
        finally:
            self.loading.release()

    def replace(self, modified: float) -> None:
        """The long part comes first, without the lock: the searches go on meanwhile."""
        products, problems, columns = load(self.path)
        shown = currencies_in(self.price_example)
        for currency in {currency for product in products.values() for currency in product.currencies}:
            if shown and not shown & currencies_in(currency):
                raise ValueError(
                    f"{self.path}: the prices are in {currency}, but price_example shows {self.price_example}"
                )
        if problems:
            log.warning("%s: %d line(s) left out. %s", self.path, len(problems), "; ".join(causes(problems)))
        if len(products) < len(self.products):
            log.warning(
                "%s: %d products, the previous file had %d. The new file is used: a shop can remove products",
                self.path,
                len(products),
                len(self.products),
            )
        before, now = count_with_safety_text(self.products.values()), count_with_safety_text(products.values())
        if now < before:
            log.warning(
                "%s: %d product(s) with a safety text, the previous file had %d. Does the export still write %s?",
                self.path,
                now,
                before,
                SAFETY_COLUMN,
            )
        bad_gtins = [product for product in products.values() if product.bad_gtin]
        if bad_gtins:
            log.warning(
                "%s: %d product(s) with a gtin that is no barcode, so it is ignored (first: %s, %r). "
                "A GTIN has 8, 12, 13 or 14 digits and a right check digit",
                self.path,
                len(bad_gtins),
                bad_gtins[0].id,
                bad_gtins[0].bad_gtin[:40],
            )
        index = make_index(products.values())
        barcodes: dict[str, list[Product]] = {}
        for product in products.values():
            if product.gtin:
                barcodes.setdefault(product.gtin, []).append(product)
        categories = Categories(p.category for p in products.values())
        group_sizes = Counter(p.group for p in products.values())
        with self.lock:
            self.products, self.problems, self.columns, self.index = products, problems, columns, index
            self.barcodes, self.category_tree = barcodes, categories
            self.group_sizes, self.loaded, self.last_error = group_sizes, modified, ""

    def age_in_hours(self) -> float:
        return (time.time() - self.loaded) / 3600

    def categories(self) -> list[str]:
        """Most common categories first."""
        return [name for name, _ in Counter(p.category for p in self.products.values() if p.category).most_common()]

    def variants(self, product: Product) -> list[Product]:
        return [other for other in self.products.values() if other.group == product.group]

    def on_page(self, product_id: str) -> Product | None:
        """The product of a page of the shop, from its id or its item_group_id, or None.

        A page of a group does not say which version the customer looks at: this is the first one in stock, or the first
        one when none is.
        """
        self.refresh()
        products = self.products
        if product_id in products:
            return products[product_id]
        versions = [product for product in products.values() if product.group == product_id]
        return next((version for version in versions if version.sellable), versions[0] if versions else None)

    def mistaken_for_versions(self) -> list[tuple[Product, Product]]:
        """The products whose id is the item_group_id of products with another title, each with one of these.

        "Gloves" beside "Gloves, M" is the same title: a feed can give the parent of its versions without a group.
        """
        found = []
        for product in self.products.values():
            if not product.has_own_group or self.group_sizes[product.id] == 1:
                continue
            name = set(important_words(product.title.partition(", ")[0]))
            others = [other for other in self.variants(product) if other is not product]
            if not any(name <= set(important_words(other.title)) for other in others):
                found.append((product, others[0]))
        return found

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
        if not category_levels(category):
            category = ""
        self.refresh()
        with self.lock:
            every_product, categories = list(self.products.values()), self.category_tree
            found = self._match(terms, " OR ") if terms else every_product
            complete = self._match(terms, " AND ") if terms else found
        words_found = bool(complete)
        best = complete or found
        named, category_exists = categories.named(category) if category else (set(), False)
        in_category = [p for p in best if p.category in named]
        nearest_only = category_exists and not in_category
        if order != "best_match" and terms and best:
            # The cheapest result for "grinder" would be a pack of grinder cleaning tablets. So, when sorting by price,
            # keep the products that have every word, in the category that was asked or else in that of the best match.
            found = in_category if category and in_category else [p for p in best if p.category == best[0].category]
        elif category and in_category:
            found = [p for p in found if p.category in named]
        elif category:
            # A wrong category, or words in another language than the catalogue, must not make the shop look empty.
            words_found = words_found and bool(terms)
            found = found or [p for p in every_product if p.category in named]

        products = [
            p
            for p in found
            if (not max_price or (p.price is not None and p.price <= Decimal(str(max_price))))
            and (not in_stock or p.sellable)
        ]
        if words_found and terms and not {p.id for p in products} & {p.id for p in complete}:
            # What was asked exists, but beyond the budget or out of stock: do not pass off something else.
            products = []
        if order != "best_match":
            priced = [p for p in products if p.price is not None]
            priced.sort(key=lambda p: p.price or 0, reverse=order == "dearest_first")
            products = priced or products
        one_per_group: dict[str, Product] = {}
        for product in products:
            one_per_group.setdefault(product.group, product)
        # A category that exists and holds no match gives the nearest products, never an exact result.
        return list(one_per_group.values()), words_found and not nearest_only

    def with_barcode(self, text: str) -> list[Product]:
        """The products whose `gtin` is written in the text, each version by its own barcode, in the order of the text.

        Only the numbers of this catalogue count. A barcode that two products share gives both: the file says they are
        the same item, and the program does not choose. A barcode of a version gives this version, not the first one
        of its group.
        """
        self.refresh()
        barcodes = self.barcodes
        found = {product.id: product for _, _, key in find_barcodes(text, barcodes) for product in barcodes[key]}
        return list(found.values())

    def named_in(self, text: str) -> list[Product]:
        """Products that the text names: three words of the title, or two if one of them is rare in the shop.
        "Espresso grinder" is a kind of product, not a name.

        "One" is often a pronoun: it counts only when the text holds it after the same word as in the title. For a title
        that starts with "One", it never counts. So "Is this one quiet?" and "the red one" do not name "Quiet One
        grinder", and "Is this one touch-sensitive?" does not name "One Touch opener", which "the One Touch opener"
        names by its other words. Limits: "a quiet one" still names the first, "this one" a "This One lamp", and
        "the first one" a "First One bottle". "This One Touch" alone names no "One Touch opener".
        """
        words, pairs = important_words(text), side_words(text)
        self.refresh()
        named: dict[str, Product] = {}
        with self.lock:
            for candidate in self._match(words, " OR ", "title")[:10] if words else []:
                title = {word.rstrip("s") for word in important_words(candidate.title)}
                if not any(pair[1] == "one" and pair in pairs for pair in side_words(candidate.title)):
                    title.discard("one")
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
        [(p.id, comparable(p.title), comparable(p.category), comparable(p.description)) for p in products],
    )
    return index


def all_words(text: str) -> list[str]:
    return re.findall(r"\w+", CONTRACTION.sub(" ", comparable(text).lower()))


def important_words(text: str) -> list[str]:
    return list(dict.fromkeys(word for word in all_words(text) if word not in SMALL_WORDS))


def side_words(text: str) -> list[tuple[str, str]]:
    """Each word with the next one: "Quiet One grinder" gives (quiet, one) and (one, grinder)."""
    return list(itertools.pairwise(word.rstrip("s") for word in all_words(text)))


def denying_words(text: str) -> list[str]:
    """The words that ask to leave a product out, which no search can do."""
    return [word for word in dict.fromkeys(re.findall(r"\w+", text.lower())) if word in NEGATIONS]


def comparable(text: str) -> str:
    """What the stemmer of SQLite, made for English, does not see: "58mm" and "58 mm", or the French plurals in -x."""
    text = visible(text)
    # The letters come first and what precedes them last: four times faster on the descriptions of a large shop.
    text = re.sub(r"aux\b(?<=\w[^\Wey]aux)", "al", text, flags=re.IGNORECASE)  # animaux -> animal
    text = re.sub(r"x\b(?<=[aeo]ux)", "", text, flags=re.IGNORECASE)  # couteaux, tuyaux, bijoux, jeux
    return re.sub(r"(?<![^\W\d])(\d)(mm|cm|ml|cl|kg|g|l|m|w|v|ah|bar|inch|in)\b", r"\1 \2", text, flags=re.IGNORECASE)

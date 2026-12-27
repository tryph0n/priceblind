"""The safety texts of a product, as the merchant wrote them: for the customer word for word, never for the AI.

They come from the column `consumer_notice`, in the forms of Google (https://support.google.com/merchants/answer/17224374).
Half a warning can say the opposite of the whole one: a text that may be cut is refused, and what this file does not
understand is shown as it is.
"""

import html
import re
from html.entities import html5
from typing import NamedTuple

SAFETY_COLUMN = "consumer_notice"
TYPES = ("safety_warning", "prop_65", "legal_disclaimer")

# safety_warning:"Keep away from fire", or several with commas between them. A quote in a text is written twice.
QUOTED = r'"[^"]*(?:""[^"]*)*"'
IN_QUOTES = rf'"?(\w+)"?\s*:\s*({QUOTED})'
SEVERAL = re.compile(rf"{IN_QUOTES}(?:\s*,\s*{IN_QUOTES})*")
OPENED = re.compile(r'"?(\w+)"?\s*:\s*"')
# Without quotes, only a type of Google is a type: in "Warning: hot surface", the first word is a part of the text.
OF_GOOGLE = "(?i:safety_warning|prop_?65|legal_disclaimer)"
WITHOUT_QUOTES = re.compile(rf'"?({OF_GOOGLE})"?\s*:(.*)', re.DOTALL)

# The tags that only change the look or the line. Any other one stays in the text: without its tags,
# 10<sup>3</sup> would read 103, and a crossed-out sentence would look true.
ATTRIBUTES = r"(?:\s+[\w:-]+\s*=[^<>]*)?\s*/?>"  # with a "=": "a <b and c> d" holds no tag
NEW_LINE = re.compile(rf"</?(?:br|p|div|ul|ol|li|h[1-6]){ATTRIBUTES}", re.IGNORECASE)
# A link that LINK cannot read stays too: its address would be lost.
UNREAD_LINK = r"a\s(?:[^<>]*\s)?href\s*="
LOOK = re.compile(rf"</?(?!{UNREAD_LINK})(?:a|b|strong|i|em|u|span|font|small|big){ATTRIBUTES}", re.IGNORECASE)
ATTRIBUTE = r"""\s+([\w:-]+)(?:\s*=\s*("[^"]*"|'[^']*'|[^\s"'<>]+))?"""
LINK = re.compile(rf"<a((?:{ATTRIBUTE})+)\s*>(?P<text>(?:(?!<a\s).)*?)</a\s*>", re.DOTALL | re.IGNORECASE)
ENTITY = re.compile(r"&(?:#\d+|#x[\da-f]+|\w+);", re.IGNORECASE)


class SafetyText(NamedTuple):
    type: str  # one of TYPES, another word as the merchant wrote it, or "" when the text is alone
    text: str  # "" when the merchant wrote a type and no text


def as_valid_csv(path: str, text: str, separator: str) -> str:
    """Write each cell like "safety_warning":"Hot, very", the form of Google, as one cell of a valid CSV.

    Such a text ends on its line. When it does not, nothing says where it ends, so the file is refused.
    All the other cells stay as they are.
    """
    type = rf'(?:"\w+"|{OF_GOOGLE}) *: *+'
    notice = notices = rf'{type}"[^"\r\n]*+(?:""[^"\r\n]*+)*+"'
    if separator != ",":  # a comma between two notices can be the one between two columns
        notices += f"(?: *, *{notice})*"
    # After the notices comes any other valid cell: a notice inside it is a part of its text.
    whole = rf'(?:({notices}|{type}[^"{separator}\r\n]*+)|{QUOTED}) *(?=[{separator}\r\n])'

    def write(found: re.Match[str]) -> str:
        if found["cut"]:
            line = text.count("\n", 0, found.start()) + 1
            raise ValueError(
                f"{path}, line {line}: the text after {found['cut'][:-1].strip()} has no closing quote on this line,"
                " or a quote inside it is not written twice. Write a safety text on one line like"
                ' "safety_warning":"Hot surface", or, for a text of several lines, save the file from a spreadsheet'
            )
        return '"' + found[1].replace('"', '""') + '"' if found[1] else found[0]

    return re.sub(rf'(?<![^{separator}\r\n])(?:{whole}|(?:{notice} *, *)*(?P<cut>{type}"))', write, text)


def read_safety_texts(value: str | tuple[str, str]) -> list[SafetyText]:
    """What one cell of the column holds, or the type and the text of an XML feed, which gives them apart.

    A text that may be cut raises a ValueError.
    """
    found = [value] if isinstance(value, tuple) else split_types(value.strip())
    texts = [SafetyText(to_type(words(type)), words(text)) for type, text in found]
    return [one for one in texts if one.type or one.text]


def split_types(cell: str) -> list[tuple[str, str]]:
    if SEVERAL.fullmatch(cell):
        return [(type, text[1:-1].replace('""', '"')) for type, text in re.findall(IN_QUOTES, cell)]
    opened = OPENED.match(cell)
    # After an unknown type, an even number of quotes can be those of a text alone: 'Warning: "hot" surface'.
    if opened and (to_type(opened[1]) in TYPES or cell.count('"') % 2):
        raise ValueError(
            "the safety text may be cut, a quote is missing or a quote inside it is not written twice."
            ' Write it like safety_warning:"Hot surface"'
        )
    if typed := WITHOUT_QUOTES.fullmatch(cell):
        # Google Sheets: "Escape colons (:) that are part of a sub-attribute value with a backslash (\)"
        # (https://support.google.com/merchants/answer/12158053). The same for a comma and a backslash.
        return [(typed[1], re.sub(r"\\([\\:,])", r"\1", typed[2]))]
    return [("", cell)]


def to_type(written: str) -> str:
    """Google writes prop_65, Prop_65 and prop65."""
    type = re.sub("^prop65$", "prop_65", re.sub(r"[\s-]+", "_", written.lower()))
    return type if type in TYPES else written


def words(text: str) -> str:
    """Each word and each line of a text, without the HTML around them."""
    text = LINK.sub(with_address, ENTITY.sub(decode, text))
    text = LOOK.sub("", NEW_LINE.sub("\n", text))
    # A no-break space inside a line stays: French puts one before ":" and "!".
    lines = (re.sub(r"[ \t]+", " ", line).strip() for line in text.splitlines())
    return "\n".join(filter(None, lines))


def decode(entity: re.Match[str]) -> str:
    """'&eacute;' -> 'é'. Without its ";", it is no entity here: '&region=eu' in an address is not '®ion=eu'."""
    return html.unescape(entity[0]) if entity[0][1] == "#" or entity[0][1:] in html5 else entity[0]


def to_lines(shown: list[dict[str, str]]) -> list[str]:
    """The safety texts of a card, for a screen that shows plain text."""
    return [line for one in shown for line in ": ".join(filter(None, (one["kind"], one["text"]))).split("\n")]


def with_address(link: re.Match[str]) -> str:
    """'<a href="https://example.com/fire">Read this</a>' -> 'Read this (https://example.com/fire)'"""
    addresses = [value for name, value in re.findall(ATTRIBUTE, link[1]) if name.lower() == "href"]
    if not addresses:
        return link[0]
    address, text = addresses[0], link["text"]
    if address[:1] in ('"', "'"):
        address = address[1:-1].strip()
    bare = re.sub(r"^(?:https?://|mailto:|tel:)|/$", "", address)
    return text if bare.lower() in text.lower() else f"{text} ({address})"

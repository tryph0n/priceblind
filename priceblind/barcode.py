"""Barcodes: the one normal form of a GTIN, and where a text holds the barcodes of the catalogue.

The guard (what reaches the AI) and the search (which product the customer holds) both read this module: a barcode is
the same number for both, whatever the way it is typed.

The GS1 General Specifications give the shape: a GTIN has 8, 12, 13 or 14 digits (section 2.1), the last one is a check
digit (section 7.9), and a shorter GTIN is the same number with zeros at the front. EAN-13 and ISBN-13 are GTIN-13, and
UPC-A is GTIN-12.
"""

import re
from collections.abc import Container, Sequence

from priceblind.visible import SPACE

GTIN_LENGTHS = (8, 12, 13, 14)
UPC_WITHOUT_ITS_ZERO = 11  # the first digit of a UPC-A stands apart on the package, and people forget a "0" there
# The longest run of whole numbers, with one space, hyphen, point or comma between two of them. "18" is not in the run
# of "4006381333931 18V". A run starts neither inside a number ("1,4111") nor after a "+" or a part of a card
# ("Visa4111 111111111111"); a size before it ("M8 4006381333931") is no such part.
RUN = re.compile(rf"(?<![\w+])(?<!\d[.,])(?<!\d{{3}}(?:{SPACE}|-))\d++(?!\w)(?:(?:{SPACE}|[.,-])\d++(?!\w))*+")
KIND = re.compile(rf"\b(?:EAN|GTIN|ISBN)(?:{SPACE}|-)?(?:8|12|13|14)\b", re.IGNORECASE)  # "EAN 13": 13 is no quantity


def normal_form(written: str) -> str:
    """The key of a barcode written in a feed: its digits without the zeros at the front, or "" if it is not a GTIN.

    "" for an empty text, a text that is not a number, a length that no GTIN has, a wrong check digit (a few phone
    numbers and card numbers have a GTIN length) and a number of zeros only.
    """
    digits = re.sub(rf"{SPACE}|-", "", written)
    if not (digits.isascii() and digits.isdecimal() and len(digits) in GTIN_LENGTHS):
        return ""
    # Weights 3 and 1 from the right of the digits that come before the check digit.
    weighted = sum(int(digit) * (3 if place % 2 == 0 else 1) for place, digit in enumerate(reversed(digits[:-1])))
    if (10 - weighted % 10) % 10 != int(digits[-1]):
        return ""
    return digits.lstrip("0")


def find_barcodes(
    text: str, known: Container[str], numbers: Sequence[tuple[int, int]] = ()
) -> list[tuple[int, int, str]]:
    """The barcodes of the text that are in `known`, the normal forms of the catalogue: (start, end, normal form).

    A run of digits counts as a whole: "4111 1111 1111 1111,12" is a card, also when the catalogue holds
    "411111111111". So a run is one barcode, whatever the spaces inside, or `blocks`, or it gives none.

    numbers: where the text holds a card or a phone number, (start, end). A run that is only a part of one gives none:
    "+45 96385074" is a phone number, whatever the catalogue holds.
    """
    places = []
    for run in RUN.finditer(text):
        if any(
            begin < run.end() and run.start() < end and (begin < run.start() or run.end() < end)
            for begin, end in numbers
        ):
            continue
        digits = re.sub(rf"{SPACE}|-", "", run[0])
        key = digits.lstrip("0")
        without_its_zero = len(run[0]) == len(key) == UPC_WITHOUT_ITS_ZERO
        if key in known and (len(digits) in GTIN_LENGTHS or without_its_zero):
            places.append((run.start(), run.end(), key))
        else:
            places += blocks(run, known)
    return places


def blocks(run: re.Match[str], known: Container[str]) -> list[tuple[int, int, str]]:
    """The barcodes of a run of several numbers, each in one block, or none when one of the numbers is not explained.

    Beside a barcode, a small number is a size or a quantity ("EAN 13 3017620422003", "3017620422003 2 pots"): one or
    two digits, no zero in front (as in a phone number), and no other one next to it. A longer one, or two of them,
    could be the rest of a card. So could a GTIN-8: two of them have the 16 digits of a card.
    """
    places, after_small = [], False
    for number in re.finditer(r"\d+", run[0]):
        written = number[0]
        key = written.lstrip("0")
        small = len(written) <= 2 and written == key
        if small and not after_small:
            after_small = True
        elif len(written) in GTIN_LENGTHS and len(written) != min(GTIN_LENGTHS) and key in known:
            places.append((run.start() + number.start(), run.start() + number.end(), key))
            after_small = False
        else:
            return []
    return places


def without_barcodes(text: str, known: Container[str]) -> str:
    """The text without the barcodes that are in `known`, nor the names of their kind: the figures that stay count."""
    places = find_barcodes(text, known)
    if not places:
        return text
    parts, last = [], 0
    for begin, end, _ in places:
        parts.append(text[last:begin])
        last = end
    return KIND.sub("", " | ".join([*parts, text[last:]]))  # a sign, so that the figures around do not join


def hide_but_barcodes(text: str, known: Container[str], patterns: Sequence[tuple[re.Pattern[str], str]]) -> str:
    """Each pattern replaced by its label, but for the barcodes of the catalogue: they stay as they were written."""
    numbers = [number.span() for pattern, _ in patterns for number in pattern.finditer(text)]
    places = find_barcodes(text, known, numbers) if numbers else []
    # One sign that the text does not hold stands in the place of each barcode: no pattern reads it.
    sign = next(chr(code) for code in range(0xE000, 0xF900) if chr(code) not in text)
    kept = [text[begin:end] for begin, end, _ in places]
    parts, last = [], 0
    for begin, end, _ in places:
        parts += [text[last:begin], sign]
        last = end
    masked = "".join([*parts, text[last:]])
    for pattern, label in patterns:
        masked = pattern.sub(label, masked)
    return "".join(piece + written for piece, written in zip(masked.split(sign), [*kept, ""], strict=True))

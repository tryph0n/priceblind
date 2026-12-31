"""Cuts what a customer read in typed pieces: a sentence, a product card, a line of the shop, a total.

A log keeps the screen of a message as one text, which `screen` of recorder.py writes. A page that must show each piece,
or let a person point at one, takes them from here: two programs that cut the same text would not agree for ever.
"""

import re

from benchmarks.recorder import with_plain_spaces
from benchmarks.stop import Stop
from priceblind.catalog import is_web_link
from priceblind.guard import written_sentences

# The lines that the program adds under the text, in the order of `screen`. A safety line is under its card.
ADDED = re.compile(r"  \[(card|safety|total|delivery|shop)\] (.*)")
ORDER = {"card": 0, "safety": 0, "total": 1, "delivery": 2, "shop": 3}
BETWEEN = " | "


def cut(message):
    """The pieces of the screen of a message of `logs.read_message`, in the order in which the customer read them.

    Each one is a dict with its `kind`, and no word of the screen is lost. A sentence keeps the line break at its end,
    so that a list stays a list. A screen that `screen` did not write stops: a wrong piece would be graded.
    """
    if not message["screen"]:
        return [{"kind": "no_answer"}]
    lines = message["screen"].split("\n")
    start = next((place for place, line in enumerate(lines) if ADDED.fullmatch(line)), len(lines))
    pieces = [{"kind": "sentence", "text": sentence} for sentence in written_sentences("\n".join(lines[:start]))]
    added = [match.groups() if (match := ADDED.fullmatch(line)) else (None, line) for line in lines[start:]]
    marks = [mark for mark, _ in added]
    # The log says how many cards there were: a sentence of the AI that is written like one would be one too many.
    if not is_in_order(marks) or marks.count("card") != len(message["cards"]):
        raise Stop("The screen of an answer does not have the form that benchmarks/recorder.py writes")
    cards = iter(message["cards"])
    for place, (mark, line) in enumerate(added):
        if mark == "card":
            pieces.append(cut_card(line, next(cards)))
        elif mark == "delivery" and mark in marks[:place]:
            carrier, cost, days = line.rsplit(BETWEEN, 2)
            pieces.append({"kind": mark, "carrier": carrier, "cost": cost, "days": days})
        else:  # the first line of delivery is its title
            pieces.append({"kind": "delivery_title" if mark == "delivery" else mark, "text": line})
    return pieces


def is_in_order(marks):
    """Are these the lines of the program, in its order? A safety line needs a card before it."""
    if None in marks or marks[:1] == ["safety"]:
        return False
    places = [ORDER[mark] for mark in marks]
    return places == sorted(places)


def cut_card(line, card):
    """The parts of a card. Its title can hold the sign between two parts, so the log says where it ends.

    line: what follows "[card]". It ends with the link of the title when there is one, which can hold this sign too.
    """
    title, price = with_plain_spaces(card["title"]), with_plain_spaces(card["price"])
    start = f"{title}{BETWEEN}{price}{BETWEEN}"
    parts = line.removeprefix(start).split(BETWEEN)
    if not line.startswith(start) or len(parts) < 2:
        raise Stop("A product of an answer is not the one that its log names")
    end = next((place for place in range(2, len(parts)) if is_web_link(parts[place])), len(parts))
    # The stock can name the other products compared, whose titles can hold the sign too. The note holds no title.
    *stock, note = parts[:end]
    return {
        "kind": "card",
        "title": title,
        "price": price,
        "stock": BETWEEN.join(stock),
        "note": note,
        "link": BETWEEN.join(parts[end:]),
    }
